"""Kefil risk engine.

Deterministic, dependency-free (Python standard library only). Every number
this module produces can be reproduced by hand from docs/RISK-ENGINE.md.

Two layers:
  Channel layer  - how far can this agent be trusted, from its history.
  Pull-request layer - how risky is this change, given the agent's history.
"""
from __future__ import annotations

import fnmatch
import functools
import posixpath
import math
import unicodedata
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# Constants (documented in docs/RISK-ENGINE.md)
# ---------------------------------------------------------------------------

JEFFREYS_A = 0.5
JEFFREYS_B = 0.5
UPPER_QUANTILE = 0.95
MIN_RATED = 30                 # closed pull requests needed for a rating

SIZE_REF_LINES = 2000          # lines changed that count as maximal size
FILES_REF = 20                 # files changed that count as maximal breadth
NO_TEST_PENALTY = 0.10         # added to EAD when code changes without tests

CRITICAL_CVSS = 9.0            # new dependency at or above this score blocks

# Data sufficiency (checked only when measured; see DataQuality). Starting values,
# to be revisited after the first pilots. Percentages are integers so that the
# comparison is exact in every language.
MIN_WINDOW_DAYS = 60           # measured window, after the hold-back period
MIN_ATTRIBUTION_PCT = 80       # share of closed units whose author kind is known
MIN_CAUSE_LINKED_PCT = 50      # share of fixes and reverts linked to what they fix

# Expected-loss bands: (upper bound exclusive, rating)
RATING_BANDS = [
    (0.02, "AAA"), (0.04, "AA"), (0.07, "A"), (0.12, "BBB"),
    (0.20, "BB"), (0.32, "B"), (0.45, "C"), (float("inf"), "D"),
]

DECISION_BY_RATING = {
    "AAA": "LIGHT_REVIEW", "AA": "LIGHT_REVIEW",
    "A": "STANDARD_REVIEW", "BBB": "STANDARD_REVIEW",
    "BB": "STRICT_HUMAN_GATE", "B": "STRICT_HUMAN_GATE",
    "C": "STRICT_HUMAN_GATE", "D": "STRICT_HUMAN_GATE",
}

# Path risk classes -> LGD. First match wins; order from most to least severe.
# R4 paths block agent changes outright (see evaluate_pr). "{a,b}" in a pattern
# stands for either alternative. Names are matched after _normalize, which drops
# accents, so "sifre" also covers "şifre" and "ŞİFRE".
SECRET_DATA_FILE = "{txt,json,yaml,yml,toml,ini,cfg,conf,properties,csv,xls,xlsx}"
DEFAULT_PATH_CLASSES = [
    ("R4", 0.90, [".github/workflows/*", ".github/actions/*", ".github/codeowners", "codeowners",
                  "docs/codeowners", ".github/dependabot.yml", ".github/dependabot.yaml",
                  ".gitlab-ci.yml", ".gitlab/*", ".circleci/*", "jenkinsfile", "*/jenkinsfile",
                  "*.env", ".env.*", "*/.env.*", "*secret*", "*credential*",
                  "*.pem", "*.key", "*.p12", "*.pfx", "id_rsa*", "*/id_rsa*", "id_ed25519*", "*/id_ed25519*",
                  ".npmrc", "*/.npmrc", ".pypirc", "*/.pypirc", ".netrc", "*/.netrc",
                  "{,*/}{.htpasswd,id_ecdsa,id_dsa}", "*.{jks,keystore,kdbx,ppk,tfstate}", "*firebase-adminsdk*.json",
                  "*{service-account,service_account}*.json",
                  # Whole file names, so code and texts about passwords (reset_password.py) are not blocked.
                  "{,*/}{password,passwd,api-key,api_key,apikey,sifre,parola,gizli}." + SECRET_DATA_FILE,
                  "*{passwords,api-keys,api_keys,apikeys,sifreler,sifreleri,parolalar,parolalari}." + SECRET_DATA_FILE,
                  "*{gizli-anahtar,gizli_anahtar,api-anahtar,api_anahtar,kimlik-bilgi,kimlik_bilgi}*." + SECRET_DATA_FILE,
                  "{,*/}{gizli,sifreler,parolalar}/*"]),
    ("R3", 0.70, ["auth/*", "*/auth/*", "payments/*", "*/payments/*", "billing/*", "*/billing/*",
                  "migrations/*", "*/migrations/*", "infra/*", "*/infra/*",
                  # Turkish folder names for the same areas: sign-in, payments, database, infrastructure.
                  "{,*/}{giris,kimlik,kimlik-dogrulama,kimlik_dogrulama,oturum,yetki,yetkilendirme}/*",
                  "{,*/}{odeme,odemeler,fatura,faturalar,faturalama,tahsilat}/*",
                  "{,*/}{veritabani,goc,gocler,altyapi}/*"]),
    ("R2", 0.45, ["src/*", "lib/*", "app/*", "api/*", "*/api/*", "package.json", "requirements*.txt",
                  "pyproject.toml", "go.mod", "Cargo.toml", "*.lock"]),
    ("R1", 0.20, ["*"]),
]
BLOCKING_CLASSES = {"R4"}

TEST_PATTERNS = ["test/*", "tests/*", "*/test/*", "*/tests/*", "*_test.*", "test_*", "*/test_*",
                 "*.test.*", "*.spec.*", "__tests__/*", "*/__tests__/*"]
DOC_PATTERNS = ["*.md", "*.mdx", "*.rst", "*.txt", "docs/*", "*/docs/*"]


# ---------------------------------------------------------------------------
# Statistics: Beta distribution quantile with the standard library only
# ---------------------------------------------------------------------------

def _betacf(a: float, b: float, x: float) -> float:
    """Continued fraction for the incomplete beta function (Lentz)."""
    tiny, eps = 1e-300, 3e-16
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 1000):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def beta_cdf(x: float, a: float, b: float) -> float:
    """Regularized incomplete beta I_x(a, b)."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    ln_front = (math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
                + a * math.log(x) + b * math.log1p(-x))
    front = math.exp(ln_front)
    if x < (a + 1.0) / (a + b + 2.0):
        return front * _betacf(a, b, x) / a
    return 1.0 - front * _betacf(b, a, 1.0 - x) / b


def beta_ppf(q: float, a: float, b: float) -> float:
    """Quantile of Beta(a, b) by bisection (60 halvings, error < 1e-15)."""
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2.0
        if beta_cdf(mid, a, b) < q:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


@dataclass(frozen=True)
class RateEstimate:
    events: int
    trials: int
    mean: float
    upper95: float


def jeffreys(events: int, trials: int) -> RateEstimate:
    if trials < 0 or events < 0 or events > trials:
        raise ValueError("need 0 <= events <= trials")
    a, b = events + JEFFREYS_A, trials - events + JEFFREYS_B
    return RateEstimate(events, trials, a / (a + b), beta_ppf(UPPER_QUANTILE, a, b))


# ---------------------------------------------------------------------------
# Inputs and outputs
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ChannelHistory:
    """Closed pull requests of one agent channel in the lookback window."""
    closed: int
    caught: int      # closed without merge (never took effect)
    escaped: int     # merged, later reverted or fixed ("Cause: #NNN" or "Neden: #NNN")

    @property
    def merged(self) -> int:
        return self.closed - self.caught

    def __post_init__(self):
        if min(self.closed, self.caught, self.escaped) < 0:
            raise ValueError("counts must be non-negative")
        if self.caught > self.closed or self.escaped > self.closed - self.caught:
            raise ValueError("caught <= closed and escaped <= merged")


@dataclass(frozen=True)
class DataQuality:
    """How complete the information behind a channel's counts is.

    Every field is optional: what was not measured is not checked. Attribution is
    measured over all closed units in the repository or process in the window, so
    that work by an agent that was not identified as such is visible.
    """
    window_days: int | None = None        # measured window, after the hold-back period
    units_total: int | None = None        # closed units in the repository or process
    units_attributed: int | None = None   # of those, author kind known (bot account or Agent/Ajan line)
    fixes_total: int | None = None        # fix and revert units merged in the window
    fixes_linked: int | None = None       # of those, linked to the unit they fix

    def __post_init__(self):
        for a, b in (("units_attributed", "units_total"), ("fixes_linked", "fixes_total")):
            part, whole = getattr(self, a), getattr(self, b)
            if (part is None) != (whole is None):
                raise ValueError(f"{a} and {b} must be given together")
            if part is not None and not 0 <= part <= whole:
                raise ValueError(f"0 <= {a} <= {b}")
        if self.window_days is not None and self.window_days < 0:
            raise ValueError("window_days must be non-negative")


def data_gaps(q: DataQuality | None) -> tuple[str, ...]:
    """Which measured parts of the information fall short: 'window', 'attribution', 'causes'."""
    if q is None:
        return ()
    gaps = []
    if q.window_days is not None and q.window_days < MIN_WINDOW_DAYS:
        gaps.append("window")
    if q.units_total and q.units_attributed * 100 < MIN_ATTRIBUTION_PCT * q.units_total:
        gaps.append("attribution")
    if q.fixes_total and q.fixes_linked * 100 < MIN_CAUSE_LINKED_PCT * q.fixes_total:
        gaps.append("causes")
    return tuple(gaps)


def gap_reason(gap: str, q: DataQuality) -> str:
    if gap == "window":
        return f"window is {q.window_days} days (< {MIN_WINDOW_DAYS})"
    if gap == "attribution":
        return f"{q.units_attributed} of {q.units_total} closed units have a known author (< {MIN_ATTRIBUTION_PCT}%)"
    return f"{q.fixes_linked} of {q.fixes_total} fixes are linked to a cause (< {MIN_CAUSE_LINKED_PCT}%)"


@dataclass(frozen=True)
class PullRequestChange:
    files: list[str]
    lines_changed: int
    new_dependency_cvss: list[float] = field(default_factory=list)


@dataclass(frozen=True)
class ChannelRating:
    rated: bool
    pd_defect: RateEstimate
    pd_escape: RateEstimate | None
    pd_fail: RateEstimate
    gaps: tuple[str, ...] = ()     # data_gaps(); a channel with gaps is not rated


@dataclass(frozen=True)
class PullRequestRating:
    decision: str
    rating: str          # "NR" when the channel is not rated
    pd_fail_upper95: float
    ead: float
    lgd: float
    path_class: str
    expected_loss: float | None
    reasons: tuple[str, ...]


# ---------------------------------------------------------------------------
# Channel layer
# ---------------------------------------------------------------------------

def rate_channel(h: ChannelHistory, quality: DataQuality | None = None) -> ChannelRating:
    pd_defect = jeffreys(h.caught, h.closed)
    pd_escape = jeffreys(h.escaped, h.merged) if h.merged > 0 else None
    pd_fail = jeffreys(h.caught + h.escaped, h.closed)
    gaps = data_gaps(quality)
    return ChannelRating(h.closed >= MIN_RATED and not gaps, pd_defect, pd_escape, pd_fail, gaps)


# ---------------------------------------------------------------------------
# Pull-request layer
# ---------------------------------------------------------------------------

def _normalize(path: str) -> str:
    """Repository-relative, lower-case path with "./", "..", repeated and back slashes resolved,
    so that ".github//workflows/x.yml" or "src/../.env" cannot slip past a pattern.
    Accents are dropped and the Turkish dotless i becomes i ("ödeme" and "ODEME" are
    "odeme"), so one pattern covers every spelling and both Unicode forms of a name."""
    p = path.replace("\\", "/").lstrip("/")
    p = posixpath.normpath(p) if p else p
    if p in ("", "."):
        return ""
    p = unicodedata.normalize("NFD", p.lower())
    return "".join(c for c in p if not "\u0300" <= c <= "\u036f").replace("\u0131", "i")


@functools.lru_cache(maxsize=None)
def _expand(pattern: str) -> tuple[str, ...]:
    """"{a,b}.{x,y}" -> "a.x", "a.y", "b.x", "b.y". Braces do not nest."""
    start, end = pattern.find("{"), pattern.find("}")
    if start < 0 or end < start:
        return (pattern,)
    return tuple(pattern[:start] + alt + rest
                 for alt in pattern[start + 1:end].split(",") for rest in _expand(pattern[end + 1:]))


def _match(path: str, patterns: list[str]) -> bool:
    p = _normalize(path)
    return any(fnmatch.fnmatchcase(p, one) for pat in patterns for one in _expand(pat.lower()))


def path_class(files: list[str], classes=DEFAULT_PATH_CLASSES) -> tuple[str, float]:
    """Most severe class touched by any file, and its LGD."""
    best = ("R1", 0.20)
    for f in files:
        for name, lgd, patterns in classes:
            if _match(f, patterns):
                if lgd > best[1]:
                    best = (name, lgd)
                break
    return best


def exposure(change: PullRequestChange) -> float:
    """EAD in [0, 1]: half size (log-scaled lines), half breadth (files),
    plus a penalty when non-test, non-doc files change and no test file does."""
    lines = max(change.lines_changed, 0)
    size = min(1.0, math.log10(1 + lines) / math.log10(1 + SIZE_REF_LINES))
    breadth = min(1.0, len(change.files) / FILES_REF)
    ead = 0.5 * size + 0.5 * breadth
    code = [f for f in change.files if not _match(f, TEST_PATTERNS) and not _match(f, DOC_PATTERNS)]
    tests = [f for f in change.files if _match(f, TEST_PATTERNS)]
    if code and not tests:
        ead += NO_TEST_PENALTY
    return min(1.0, ead)


def rating_for(el: float) -> str:
    for upper, rating in RATING_BANDS:
        if el < upper:
            return rating
    return "D"


def evaluate_pr(history: ChannelHistory, change: PullRequestChange,
                classes=DEFAULT_PATH_CLASSES, quality: DataQuality | None = None) -> PullRequestRating:
    channel = rate_channel(history, quality)
    ead = exposure(change)
    cls, lgd = path_class(change.files, classes)
    pd_up = channel.pd_fail.upper95
    reasons: list[str] = []

    el = pd_up * ead * lgd if channel.rated else None
    rating = rating_for(el) if el is not None else "NR"

    critical = [c for c in change.new_dependency_cvss if c >= CRITICAL_CVSS]
    if critical:
        reasons.append(f"new dependency with CVSS {max(critical):.1f} (>= {CRITICAL_CVSS})")
    if cls in BLOCKING_CLASSES:
        reasons.append(f"agent change touches {cls} paths")
    if reasons:
        return PullRequestRating("BLOCK", rating, pd_up, ead, lgd, cls, el, tuple(reasons))

    if not channel.rated:
        if history.closed < MIN_RATED:
            reasons.append(f"channel has {history.closed} closed PRs (< {MIN_RATED}); not rated")
        reasons.extend(f"information insufficient: {gap_reason(g, quality)}" for g in channel.gaps)
        return PullRequestRating("HUMAN_REVIEW_REQUIRED", "NR", pd_up, ead, lgd, cls, None, tuple(reasons))

    return PullRequestRating(DECISION_BY_RATING[rating], rating, pd_up, ead, lgd, cls, el, tuple(reasons))
