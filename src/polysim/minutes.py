"""A month of minute candles for bots in hourly windows, and the leader's chance made from it.

With most of an hour still to go, how far Bitcoin can move depends on the last
days as much as on the last minutes, and on the hour of the week. ``LeadFair``
forecasts the volatility up to the end of the window from moves over 5 minutes
to 30 days and the week's rhythm (New York time), and looks up how often a
leader that many standard deviations ahead went on to win. Its ``p_above`` does
the same for a fixed strike in the last twelve hours of a slow market (longer
horizons: ``SlowFair``). The tables (``leadtab.py``) come from two years of
candles up to 31 Oct 2026; within half a point of what happened at every
distance and time left.

``MinuteFeed.of(coin)`` keeps one history per process: a thread loads 30 days
of Binance candles (about 45 requests) and adds each finished minute, so bots
never wait for it. It works the same on paper and live. Replays have no such
history: ``chance`` is None whenever the bot's clock is not near the newest
candle, and the bot holds.
"""

from __future__ import annotations

import logging
import math
import threading
import time

from .leadtab import HORIZONS, LEAD, LEFT, MOVE, STEP, WINDOWS
from .slowfair import SlowFair

TWAP_S = 40.0  # an average over the last minute moves like the price 40 s before the end
SHORTEST_MIN = 0.1  # least time ahead; one minute until 22 Dec 2026, which made the last 100 s of windows with an average too unsure
MAX_AGE_S = 300.0

log = logging.getLogger("polysim.minutes")


def _between(x: float, xs: list) -> tuple[int, int, float]:
    """Neighbours of x in a rising list and the weight of the second (linear, flat outside)."""
    if x <= xs[0]:
        return 0, 0, 0.0
    for i in range(1, len(xs)):
        if x < xs[i]:
            return i - 1, i, (x - xs[i - 1]) / (xs[i] - xs[i - 1])
    return len(xs) - 1, len(xs) - 1, 0.0


def _look_up(table: list[list[float]], i: int, j: int, w: float, z: float) -> float:
    """The table's value at z between rows i and j."""
    x = min(z / STEP, len(table[0]) - 1.001)
    q, g = int(x), x - int(x)
    a, b = ((1 - g) * table[r][q] + g * table[r][q + 1] for r in (i, j))
    return a * (1 - w) + b * w


class LeadFair(SlowFair):
    """Minute closes in, the leader's chance out. ``refresh`` after each batch of ``add``: readers in another thread see
    whole batches only."""

    def __init__(self, coin: str) -> None:
        super().__init__(coin)
        t = LEAD[coin]
        self.eps: float = t["eps"]
        self.weights: list[list[float]] = t["b"]
        self.win: list[list[float]] = t["win"]
        self.move: list[list[float]] = t["move"]
        self.seen: tuple[int, tuple[float, ...]] | None = None  # (newest minute, log volatilities)

    def refresh(self) -> None:
        if not self.ready or self.last_ts is None:
            return
        c, n = self.cum, len(self.cum) - 1
        self.seen = (self.last_ts, tuple(math.log((c[n] - c[n - w]) / w + self.eps) for w in WINDOWS))

    def sd_ahead(self, now: float, minutes: float) -> float:
        """Forecast standard deviation of the log move over the next ``minutes``."""
        m = max(minutes, SHORTEST_MIN)
        i, j, w = _between(math.log(m), [math.log(h) for h in HORIZONS])
        f = self.seen[1]  # type: ignore[index]
        lv = [b[0] + sum(c * x for c, x in zip(b[1:], f)) for b in (self.weights[i], self.weights[j])]
        first, whole = int(now // 60) * 60, math.ceil(m)
        return math.sqrt(math.exp(lv[0] * (1 - w) + lv[1] * w) * self.season_ahead(first, first + whole * 60) * m / whole)

    def chance(self, now: float, end: float, price: float, k: float) -> tuple[float, float] | None:
        """(distance to the price to beat in standard deviations, chance that the present leader wins); None without a
        fresh history."""
        if self.seen is None or not -60 <= now - self.seen[0] <= MAX_AGE_S:
            return None
        z = abs(math.log(price / k)) / self.sd_ahead(now, (end - TWAP_S - now) / 60)
        return z, _look_up(self.win, *_between((end - now) / 60, LEFT), z)

    def p_above(self, now: float, end: float, k: float, spot: float) -> float:
        left = (end - now) / 60
        if self.seen is None or left > MOVE[-1] or k <= 0:
            return super().p_above(now, end, k, spot)
        z = math.log(k / spot) / self.sd_ahead(now, left)
        p = _look_up(self.move, *_between(math.log(max(left, 1.0)), [math.log(m) for m in MOVE]), abs(z))
        return p if z >= 0 else 1 - p


class MinuteFeed:
    """One coin's LeadFair, kept up to date by a daemon thread."""

    _feeds: dict[str, "MinuteFeed"] = {}

    def __init__(self, coin: str) -> None:
        from .slow import Spot  # the candle loader; not needed by other bots

        self.spot = Spot(coin)
        self.fair = self.spot.fair

    @classmethod
    def of(cls, coin: str) -> "MinuteFeed":
        if coin not in cls._feeds:
            cls._feeds[coin] = f = cls(coin)
            threading.Thread(target=f._run, name=f"minutes-{coin}", daemon=True).start()
        return cls._feeds[coin]

    def _run(self) -> None:
        while True:
            try:
                self.spot.update(time.time())
                wait = 60.0 - time.time() % 60 + 2.0  # just after each minute's end
            except Exception as e:  # network trouble: the bots hold once the history is old
                log.warning("minute candles: %s: %s", type(e).__name__, str(e)[:200])
                wait = 20.0
            time.sleep(wait)


__all__ = ["LeadFair", "MinuteFeed"]
