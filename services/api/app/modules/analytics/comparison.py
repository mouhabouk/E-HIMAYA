"""One way to compare periods (self-audit on duplication, item 5, Yamen 2026-12-04).

The decision window's comparison (``/window/compare``) hid the small counts while the analytics' «count and compare»
tab (``/analytics/sites/compare``) did not: the same figure (interventions per kind and gouvernorat between two
periods) showed two values on two pages. Both now go through these rules:

* a count between 1 and ``ANALYTICS_MIN_CELL`` - 1 is answered ``None`` (shown "<N"), zero stays zero;
* a change, a share or a rate is computed only on counts that are shown (never on a hidden count, which would give
  it away);
* a change is in percent of the first value.
"""

from collections.abc import Sequence

from app.core.config import get_settings


def min_cell() -> int:
    return get_settings().analytics_min_cell


def floor(n: int | None) -> int | None:
    """The count as every screen and export shows it: hidden (None) between 1 and the floor."""
    if n is None:
        return None
    return None if 0 < n < min_cell() else n


def change_pct(now: float | None, base: float | None) -> float | None:
    """The change from ``base`` to ``now`` in percent; none when either is hidden or the base is zero."""
    if now is None or base is None or not base:
        return None
    return round((now - base) * 100.0 / base, 1)


def share_pct(part: int | None, whole: int | None) -> float | None:
    if part is None or whole is None or not whole:
        return None
    return round(part * 100.0 / whole, 1)


def per_days(value: int | None, days: int, span: int = 30) -> float | None:
    return None if value is None else round(value * float(span) / days, 1)


def series(raw: Sequence[int], days: Sequence[int], totals: Sequence[int] | None = None) -> dict[str, list[object]]:
    """One line of a comparison over periods: the counts (floored), per 30 days, the change against the first
    period and, with the periods' totals, the share of each period."""
    counts = [floor(v) for v in raw]
    out: dict[str, list[object]] = {
        "counts": list(counts),
        "per_30_days": [per_days(v, d) for v, d in zip(counts, days, strict=True)],
        "change_pct": [None, *(change_pct(v, counts[0]) for v in counts[1:])],
    }
    if totals is not None:
        shown = [floor(t) for t in totals]
        out["share_pct"] = [share_pct(v, t) for v, t in zip(counts, shown, strict=True)]
    return out
