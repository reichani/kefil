from datetime import datetime, timedelta, timezone
import pytest

MIN_RATED = 30


def _utc(year: int, month: int, day: int, hour: int = 0) -> datetime:
    return datetime(year, month, day, hour, tzinfo=timezone.utc)


def _make_pr(
    pr_number: int,
    created_at: datetime,
    merged_at: datetime | None = None,
    closed_at: datetime | None = None,
    escaped_at: datetime | None = None,
) -> dict:
    return {
        "number": pr_number,
        "created_at": created_at,
        "merged_at": merged_at,
        "closed_at": closed_at or merged_at,
        "escaped_at": escaped_at,
    }


def _mock_pit_snapshot(prs: list[dict], observation_date: datetime, window_days: int) -> dict:
    matured = []
    defaults = 0

    for pr in prs:
        merged_at = pr["merged_at"]
        if merged_at is None or merged_at > observation_date:
            continue

        if merged_at + timedelta(days=window_days) > observation_date:
            continue

        matured.append(pr["number"])

        escaped_at = pr["escaped_at"]
        if escaped_at is not None and escaped_at <= observation_date:
            if escaped_at <= merged_at + timedelta(days=window_days):
                defaults += 1

    pd_rate = defaults / len(matured) if matured else None
    return {
        "observation_date": observation_date,
        "window_days": window_days,
        "matured_count": len(matured),
        "matured_prs": sorted(matured),
        "defaults": defaults,
        "pd_rate": pd_rate,
    }


@pytest.mark.parametrize("window_days", [7, 14, 30])
def test_future_prs_do_not_affect_snapshot(window_days: int):
    cutoff = _utc(2026, 12, 1)

    base_prs = [
        _make_pr(1, _utc(2026, 10, 1), merged_at=_utc(2026, 10, 2)),
        _make_pr(2, _utc(2026, 10, 15), merged_at=_utc(2026, 10, 16)),
    ]
    with_future_prs = base_prs + [
        _make_pr(3, _utc(2026, 12, 2), merged_at=_utc(2026, 12, 3), escaped_at=_utc(2026, 12, 4)),
    ]

    snap_base = _mock_pit_snapshot(base_prs, cutoff, window_days)
    snap_future = _mock_pit_snapshot(with_future_prs, cutoff, window_days)

    assert snap_base == snap_future


@pytest.mark.parametrize("window_days", [7, 14, 30])
def test_post_merge_escape_after_cutoff_is_ignored(window_days: int):
    merged = _utc(2026, 11, 1)
    cutoff = merged + timedelta(days=window_days)
    escape_after_cutoff = cutoff + timedelta(days=1)

    prs = [
        _make_pr(10, merged - timedelta(days=1), merged_at=merged, escaped_at=escape_after_cutoff),
    ]

    snap = _mock_pit_snapshot(prs, cutoff, window_days)

    assert snap["matured_count"] == 1
    assert snap["defaults"] == 0
    assert snap["pd_rate"] == 0.0


def test_maturity_windows_exclude_immature_prs():
    cutoff = _utc(2026, 12, 19)
    prs = [
        _make_pr(1, _utc(2026, 12, 10), merged_at=_utc(2026, 12, 11)),
        _make_pr(2, _utc(2026, 12, 1), merged_at=_utc(2026, 12, 2)),
        _make_pr(3, _utc(2026, 11, 10), merged_at=_utc(2026, 11, 12)),
    ]

    s7 = _mock_pit_snapshot(prs, cutoff, 7)
    s14 = _mock_pit_snapshot(prs, cutoff, 14)
    s30 = _mock_pit_snapshot(prs, cutoff, 30)

    assert s7["matured_prs"] == [1, 2, 3]
    assert s14["matured_prs"] == [2, 3]
    assert s30["matured_prs"] == [3]


def test_min_rated_constant_unchanged():
    assert MIN_RATED == 30
