# SPDX-License-Identifier: Apache-2.0
"""Advisory evidence from day one. Never an input to a rating or review gate."""
from __future__ import annotations

from bisect import bisect_left
from datetime import timedelta, timezone

from risk_engine import (MIN_RATED, MIN_WINDOW_DAYS, MIN_ATTRIBUTION_PCT,
                         MIN_CAUSE_LINKED_PCT, data_gaps, jeffreys)

PACE_DAYS = 28
MIN_PACE_OBSERVATIONS = 3
HORIZON_DAYS = 90


def quality_checks(q):
    """Measured data sufficiency, distinct from a channel's volume."""
    def share(part, total, minimum):
        return {"linked": part, "total": total, "minimum_pct": minimum,
                "met": None if total is None else total == 0 or part * 100 >= minimum * total}
    days = q.window_days if q else None
    return {"window": {"days": days, "minimum_days": MIN_WINDOW_DAYS,
                       "met": None if days is None else days >= MIN_WINDOW_DAYS},
            "attribution": share(q.units_attributed if q else None, q.units_total if q else None,
                                 MIN_ATTRIBUTION_PCT),
            "causes": share(q.fixes_linked if q else None, q.fixes_total if q else None,
                            MIN_CAUSE_LINKED_PCT)}


def readiness(collection, name, hold_back):
    """Counts and a conditional UTC eligibility date, not future performance.

    Known closures age into and out of the rolling window. If they cannot
    suffice, model future closures at the last 28 days' constant pace, only
    with at least three actual closures and a fully measured pace window.
    Predict no future quality, defects or merges; the existing gate still applies.
    """
    w = collection.window
    hold = timedelta(days=hold_back)
    now = w.end + hold
    period = now - w.start
    observed = sorted(x for x in collection.observations.get(name, ()) if x[0] <= now)
    dates = [x[0] for x in observed]
    c = collection.channels.get(name)
    mature = c.closed if c else 0
    pending = sum(t >= w.end for t in dates)
    caught = sum(x[1] for x in observed)
    escaped = sum(x[2] for x in observed)
    n = len(observed)
    estimate = jeffreys(caught + escaped, n) if n else None
    recent = len(dates) - bisect_left(dates, now - timedelta(days=PACE_DAYS))
    checks = quality_checks(collection.quality)
    gaps = data_gaps(collection.quality)
    complete = all(x["met"] is not None for x in checks.values())
    eta = basis = None
    reason = "eligible" if mature >= MIN_RATED and not gaps else "insufficient_pace"

    def count(at, times):
        return bisect_left(times, at - hold) - bisect_left(times, at - period)

    if gaps or not complete:
        reason = "quality_gaps" if gaps else "quality_unmeasured"
    elif mature < MIN_RATED:
        # Exact eligibility from existing closures (window end is exclusive).
        for t in dates[bisect_left(dates, w.end):]:
            at = t + hold + timedelta(microseconds=1)
            if count(at, dates) >= MIN_RATED:
                eta, basis = at.astimezone(timezone.utc).date().isoformat(), "known_closures"
                break
        if eta is None and recent >= MIN_PACE_OBSERVATIONS and period >= timedelta(days=PACE_DAYS):
            projected = dates + [now + timedelta(days=i * PACE_DAYS / recent)
                                 for i in range(1, HORIZON_DAYS * recent // PACE_DAYS + 1)]
            for d in range(1, HORIZON_DAYS + 1):
                at = now + timedelta(days=d)
                if count(at, projected) >= MIN_RATED:
                    eta, basis = at.astimezone(timezone.utc).date().isoformat(), "observed_pace"
                    break
            if eta is None:
                reason = "not_within_horizon"
        if eta is not None:
            reason = "conditional_forecast"

    return {"remaining_mature_prs": max(0, MIN_RATED - mature), "held_back_prs": pending,
            "observed_closed": n, "observed_caught": caught, "observed_escaped": escaped,
            "early_pd_fail_mean": round(estimate.mean, 4) if estimate else None,
            "early_pd_fail_up95": round(estimate.upper95, 4) if estimate else None,
            "recent_closed_28d": recent, "eligibility_eta_utc": eta,
            "eta_basis": basis, "eta_status": reason}


def describe(p, lang):
    """A compact, explicitly provisional signal; safe for Markdown table cells."""
    n, c, e = p["observed_closed"], p["observed_caught"], p["observed_escaped"]
    mean, upper = p["early_pd_fail_mean"], p["early_pd_fail_up95"]
    left, pending, eta = p["remaining_mature_prs"], p["held_back_prs"], p["eligibility_eta_utc"]
    if lang == "tr":
        signal = (f"Erken sinyal (geçici): {n} kapalı PR, {c} durdurulan, {e} sonradan düzeltilen; "
                  f"PD fail tahmini %{mean*100:.1f}, %95 üst sınır %{upper*100:.1f}." if n else
                  "Erken sinyal: henüz kapalı PR yok; tahmin yok.")
        forecast = (f"Koşullu tarih (UTC): {eta} ({'mevcut PR’lar' if p['eta_basis'] == 'known_closures' else 'son 28 günün temposu'})."
                    if eta else f"Tarih: {'veri yeterliliği eksik' if p['eta_status'].startswith('quality_') else 'henüz tahmin edilemiyor'}.")
        if p["eta_status"] == "eligible":
            forecast = "Hacim ve mevcut veri eşikleri sağlandı."
        return f"{signal} Ölçüme girmeyi bekleyen: {pending}; derece için gereken ek olgun PR: {left}. {forecast} Erken sinyal derece veya onay değildir."
    signal = (f"Early signal (provisional): {n} closed PRs, {c} stopped, {e} fixed later; "
              f"PD fail estimate {mean:.1%}, 95% upper bound {upper:.1%}." if n else
              "Early signal: no closed PRs yet; no estimate.")
    forecast = (f"Conditional date (UTC): {eta} ({'known closures' if p['eta_basis'] == 'known_closures' else 'last 28 days’ pace'})."
                if eta else f"Date: {'data sufficiency missing' if p['eta_status'].startswith('quality_') else 'not yet estimable'}.")
    if p["eta_status"] == "eligible":
        forecast = "Volume and current data thresholds met."
    return f"{signal} Held back: {pending}; more mature PRs needed: {left}. {forecast} Early signal is not a rating or approval."


def describe_quality(q, lang):
    """Actual denominators and policy thresholds; zeros are not evidence of coverage."""
    if q is None:
        return "Veri yeterliliği ölçülmedi." if lang == "tr" else "Data sufficiency not measured."
    def ratio(part, total):
        if total is None:
            return "—"
        if total == 0:
            return "0/0 (uygulanamaz)" if lang == "tr" else "0/0 (not applicable)"
        return f"{part}/{total} ({part/total:.0%})"
    author = ratio(q.units_attributed, q.units_total)
    causes = ratio(q.fixes_linked, q.fixes_total)
    days = q.window_days if q.window_days is not None else "—"
    if lang == "tr":
        return (f"Veri yeterliliği: {days} gün (en az {MIN_WINDOW_DAYS}); "
                f"atıf {author} (en az %{MIN_ATTRIBUTION_PCT}); neden bağlantısı {causes} (en az %{MIN_CAUSE_LINKED_PCT}).")
    return (f"Data sufficiency: {days} days (minimum {MIN_WINDOW_DAYS}); "
            f"attribution {author} (minimum {MIN_ATTRIBUTION_PCT}%); cause links {causes} (minimum {MIN_CAUSE_LINKED_PCT}%).")
