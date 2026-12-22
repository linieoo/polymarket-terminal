"""The Up/Down windows we follow: names, lengths and when they start."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

SERIES = {"5m": ("btc-updown-5m", 300), "15m": ("btc-updown-15m", 900),
          "1h": ("btc-updown-1h", 3600), "4h": ("btc-updown-4h", 14400)}
LENGTHS = {name: step for name, (_, step) in SERIES.items()}
NEW_YORK = ZoneInfo("America/New_York")


def window_start(now_s: float, step_s: int) -> int:
    """Start of the window running at ``now_s``. Windows follow New York's clock, which only shows
    for those longer than an hour: the 4-hour ones start there at 0, 4, 8, 12, 16 and 20."""
    now = int(now_s)
    ahead = 0
    if step_s > 3600:
        ahead = -int(datetime.fromtimestamp(now, NEW_YORK).utcoffset().total_seconds()) % step_s
    return (now - ahead) // step_s * step_s + ahead


def window_starts(now_s: float, step_s: int, ahead: int = 1) -> list[int]:
    cur = window_start(now_s, step_s)
    return [cur + i * step_s for i in range(ahead + 1)]


def slug_window(slug: str) -> tuple[int, int] | None:
    """(start, length) of a window's market from its slug (``btc-updown-5m-<start>``), else None."""
    head, _, start = slug.rpartition("-")
    length = LENGTHS.get(head.rsplit("-", 1)[-1])
    return (int(start), length) if length and start.isdigit() else None


__all__ = ["LENGTHS", "SERIES", "slug_window", "window_start", "window_starts"]
