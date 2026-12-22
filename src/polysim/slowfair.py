"""Fair prices for slow Bitcoin/Ether markets: "above $K at noon", "between", "will it hit $K", hourly to daily Up/Down.

Two questions, answered from the spot price, the time left and a volatility forecast:

* ``p_above``: the chance that the price is above K at time T;
* ``p_touch``: the chance that it touches K at any moment before T.

The forecast is a sum of log volatilities over the last hour, 6 hours, day,
week and month (weights per horizon, fitted on two years of minute candles)
times the week's rhythm: how lively each half hour of the week usually is,
in New York time, because that is what the week follows when the clocks
change. The chances come from how often moves of that many forecast standard
deviations really happened, both directions averaged, so no trend is assumed.
Tables: ``slowtab.py`` (made by analysis-data ``analysis/1221-night/slow/mktab.py``).

Out of sample (Nov-Dec 2026) trades that were 5c or more against this price
lost 2.5c a share after fees, trades 2c or more with it gained about 1c, with
Bitcoin's direction hedged out. See docs/slow-markets.md.
"""

from __future__ import annotations

import math
from bisect import bisect_right
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from .slowtab import HORIZONS, STEP, TABLES, WINDOWS

NY = ZoneInfo("America/New_York")
WEEK = 336  # half hours


def half_hour(ts: float) -> int:
    """Half hour of the week in New York time; 0 is Monday 00:00."""
    d = datetime.fromtimestamp(ts, NY)
    return d.weekday() * 48 + d.hour * 2 + d.minute // 30


class SlowFair:
    """Minute closes in, chances out. ``add`` must get every minute in order (gaps are filled flat)."""

    KEEP = WINDOWS[-1] + 10

    def __init__(self, coin: str) -> None:
        t = TABLES[coin]
        self.season: list[float] = t["season"]
        self.b: list[list[float]] = t["b"]
        self.above: list[list[float]] = t["above"]
        self.touch: list[list[float]] = t["touch"]
        self.last_ts: int | None = None  # start of the newest minute
        self.last_close = 0.0
        self.cum: list[float] = [0.0]  # running sum of squared minute returns over the week's rhythm
        self._cell: tuple[int, int] = (-1, 0)  # (half-hour block, its cell)
        self._feat: tuple[int, list[float]] | None = None
        self._ahead: dict[tuple[int, int], float] = {}

    @property
    def minutes(self) -> int:
        return len(self.cum) - 1

    @property
    def ready(self) -> bool:
        """Enough history for every window."""
        return self.minutes >= WINDOWS[-1]

    def _cell_at(self, ts: float) -> int:
        block = int(ts // 1800)
        if block != self._cell[0]:
            self._cell = (block, half_hour(ts))
        return self._cell[1]

    def add(self, ts: int, close: float) -> None:
        """One finished minute candle (start time in seconds, close)."""
        ts = int(ts) // 60 * 60
        if self.last_ts is None:
            self.last_ts, self.last_close = ts, close
            return
        if ts <= self.last_ts:
            return
        gap = (ts - self.last_ts) // 60
        for k in range(1, min(gap, self.KEEP)):  # missing minutes count as no move
            self.cum.append(self.cum[-1])
        r = math.log(close / self.last_close)
        self.cum.append(self.cum[-1] + r * r / self.season[self._cell_at(ts)])
        self.last_ts, self.last_close = ts, close
        self._feat = None
        if len(self.cum) > 2 * self.KEEP:
            self.cum = self.cum[-self.KEEP:]

    def _features(self) -> list[float]:
        n = len(self.cum) - 1
        if self._feat is None or self._feat[0] != self.last_ts:
            self._feat = (self.last_ts, [math.log(max((self.cum[n] - self.cum[max(0, n - w)]) / min(w, n), 1e-16)) for w in WINDOWS])
        return self._feat[1]

    def season_ahead(self, now: float, end: float) -> float:
        """Sum over the minutes from ``now`` to ``end`` of the week's rhythm."""
        a, e = int(now // 60), max(int(math.ceil(end / 60)), int(now // 60) + 1)
        key = (a, e)
        hit = self._ahead.get(key)
        if hit is None:
            s, m = 0.0, a
            while m < e:
                stop = min((m // 30 + 1) * 30, e)
                s += (stop - m) * self.season[half_hour(m * 60)]
                m = stop
            if len(self._ahead) > 512:
                self._ahead.clear()
            hit = self._ahead[key] = s
        return hit

    @staticmethod
    def _between(minutes: float, hs: list[int]) -> tuple[int, int, float]:
        """Neighbouring horizons and the weight of the second, by log time."""
        if minutes <= hs[0]:
            return 0, 0, 0.0
        if minutes >= hs[-1]:
            return len(hs) - 1, len(hs) - 1, 0.0
        i = bisect_right(hs, minutes) - 1
        return i, i + 1, math.log(minutes / hs[i]) / math.log(hs[i + 1] / hs[i])

    def sd(self, now: float, end: float) -> float:
        """Forecast standard deviation of the log move from ``now`` to ``end`` (the unit of the tables)."""
        m = max((end - now) / 60, 1.0)
        f = self._features()
        i, j, w = self._between(m, HORIZONS["vol"])
        lv = [self.b[k][0] + sum(c * x for c, x in zip(self.b[k][1:], f)) for k in (i, j)]
        whole = math.ceil(m)
        return math.sqrt(math.exp(lv[0] * (1 - w) + lv[1] * w) * self.season_ahead(now, now + whole * 60) * m / whole)

    def _tail(self, table: list[list[float]], z: float, minutes: float) -> float:
        i, j, w = self._between(max(minutes, 1.0), HORIZONS["tail"])
        x = min(z / STEP, len(table[0]) - 1.001)
        k = int(x)
        g = x - k
        val = [table[r][k] * (1 - g) + table[r][k + 1] * g for r in (i, j)]
        return val[0] * (1 - w) + val[1] * w

    def p_above(self, now: float, end: float, k: float, spot: float) -> float:
        if k <= 0:
            return 1.0
        z = math.log(k / spot) / self.sd(now, end)
        p = self._tail(self.above, abs(z), (end - now) / 60)
        return p if z >= 0 else 1 - p

    def p_touch(self, now: float, end: float, k: float, up: bool, spot: float) -> float:
        z = (math.log(k / spot) if up else math.log(spot / k)) / self.sd(now, end)
        return 1.0 if z <= 0 else self._tail(self.touch, z, (end - now) / 60)


def utc(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d %H:%M")


__all__ = ["SlowFair", "half_hour", "utc"]
