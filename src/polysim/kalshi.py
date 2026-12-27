"""What Kalshi, the larger market for the weather of US cities, says about the same days.

Kalshi asks for the highest and lowest temperature of the day's climate report, which counts every minute, Polymarket for
those of the airport's hourly reports. So Kalshi's answer lies a little further out, by a difference that is known for every
airport. Its public prices need no account.
"""

from __future__ import annotations

import json
import logging
import math
import re
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import urlencode

from .slow import fetch

API = "https://api.elections.kalshi.com/trade-api/v2"
MONTHS = {m: i for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split(), 1)}
# airport, the day's highest temperature (or its lowest) -> Kalshi's series
SERIES = {
    ("KATL", True): "KXHIGHTATL", ("KAUS", True): "KXHIGHAUS", ("KDAL", True): "KXHIGHTDAL", ("KDEN", True): "KXHIGHDEN",
    ("KHOU", True): "KXHIGHTHOU", ("KLAX", True): "KXHIGHLAX", ("KLGA", True): "KXHIGHNY", ("KMIA", True): "KXHIGHMIA",
    ("KORD", True): "KXHIGHCHI", ("KSEA", True): "KXHIGHTSEA", ("KSFO", True): "KXHIGHTSFO",
    ("KAUS", False): "KXLOWTAUS", ("KDEN", False): "KXLOWTDEN", ("KHOU", False): "KXLOWTHOU", ("KLAX", False): "KXLOWTLAX",
    ("KLGA", False): "KXLOWTNYC", ("KMIA", False): "KXLOWTMIA", ("KSEA", False): "KXLOWTSEA",
}
FIND_S, LEARN_S, STALE_S = 1800.0, 7200.0, 300.0
PAUSE_S = 0.25  # before every request: some fifteen in a row were too many for it

log = logging.getLogger("polysim.kalshi")


@dataclass(frozen=True)
class Strike:
    """One of Kalshi's yes/no markets: does the temperature end between ``lo`` and ``hi``, in degrees F?"""

    ticker: str
    lo: float
    hi: float

    @classmethod
    def read(cls, m: dict) -> "Strike":
        kind, lo, hi = m["strike_type"], m.get("floor_strike"), m.get("cap_strike")
        return cls(m["ticker"], -math.inf if kind.startswith("less") else lo + (0.5 if kind.startswith("greater") else -0.5),
                   math.inf if kind.startswith("greater") else hi + (-0.5 if kind.startswith("less") else 0.5))


def day_of(event: str) -> date | None:
    """KXHIGHMIA-26DEC27 -> 27 December 2026."""
    x = re.search(r"-(\d\d)([A-Z]{3})(\d\d)$", event)
    return date(2000 + int(x[1]), MONTHS[x[2]], int(x[3])) if x and x[2] in MONTHS else None


def normal(x: float) -> float:
    return 0.5 * math.erfc(-x / math.sqrt(2))


def fit(strikes: list[Strike], weights: list[float]) -> tuple[float, float]:
    """Mean and spread of the normal distribution whose chances come nearest to ``weights`` (that add up to 1)."""
    def miss(mean: float, spread: float) -> float:
        return -sum(w * math.log(max(normal((s.hi - mean) / spread) - normal((s.lo - mean) / spread), 1e-4)) for s, w in zip(strikes, weights) if w > 0)

    middles = [s.hi - 1 if s.lo == -math.inf else s.lo + 1 if s.hi == math.inf else (s.lo + s.hi) / 2 for s in strikes]
    mean, spread, step, factor = sum(w * x for w, x in zip(weights, middles)), 2.0, 1.0, 1.4
    best = miss(mean, spread)
    while step > 0.04:
        found = min((miss(m, s), m, s) for m, s in ((mean - step, spread), (mean + step, spread), (mean, max(spread / factor, 0.3)), (mean, min(spread * factor, 9.0))))
        if found[0] < best - 1e-9:
            best, mean, spread = found
        else:
            step, factor = step / 2, math.sqrt(factor)
    return mean, spread


class Kalshi:
    """Its prices for the days that Polymarket asks about, and by how much its results differ from the airports' reports."""

    def __init__(self, folder: Path, get=fetch, sleep=time.sleep) -> None:
        self.path, self.get, self.sleep = folder / "kalshi.json", get, sleep
        self.strikes: dict[tuple[str, date], list[Strike]] = {}  # series, day -> coldest first
        self.quotes: dict[str, tuple[float, float]] = {}  # ticker -> bid and offer for Yes
        self.asked: dict[tuple[str, date], float] = {}  # when they were read
        self.next_find: dict[str, float] = {}
        self.next_learn = 0.0
        # series -> day -> its result less the highest (lowest) of the reports, degrees C
        self.differences: dict[str, dict[str, float]] = json.loads(self.path.read_text()) if self.path.exists() else {}

    def markets(self, **query) -> list[dict]:
        self.sleep(PAUSE_S)
        return self.get(f"{API}/markets?{urlencode(query)}").get("markets") or []

    def note(self, m: dict, now: float) -> None:
        self.quotes[m["ticker"]] = float(m.get("yes_bid_dollars") or 0), float(m.get("yes_ask_dollars") or 1)

    def find(self, series: str, now: float) -> None:
        """The open days of a series, with their prices."""
        found: dict[date, list[Strike]] = {}
        for m in self.markets(series_ticker=series, status="open", limit=200):
            if d := day_of(m["event_ticker"]):
                found.setdefault(d, []).append(Strike.read(m))
                self.note(m, now)
        for key in [k for k in self.strikes if k[0] == series]:
            del self.strikes[key]
        for d, x in found.items():
            x.sort(key=lambda s: s.lo)
            if x[0].lo == -math.inf and x[-1].hi == math.inf and all(a.hi == b.lo for a, b in zip(x, x[1:])):
                self.strikes[series, d], self.asked[series, d] = x, now
            else:
                log.warning("%s %s: its ranges leave gaps: left out", series, d)

    def update(self, now: float, wanted: Iterable[tuple[str, date]]) -> None:
        """New prices for these series and days. When Kalshi doesn't answer, the old ones stay until they are too old."""
        wanted = sorted(set(wanted))
        try:
            for series in sorted({s for s, _ in wanted}):
                if now >= self.next_find.get(series, 0.0):
                    self.find(series, now)
                    self.next_find[series] = now + FIND_S
            days = [k for k in wanted if k in self.strikes and self.asked[k] < now]
            tickers = [s.ticker for k in days for s in self.strikes[k]]
            for i in range(0, len(tickers), 100):
                for m in self.markets(tickers=",".join(tickers[i:i + 100]), limit=200):
                    self.note(m, now)
            self.asked |= dict.fromkeys(days, now)
        except (OSError, ValueError, KeyError, TypeError) as e:
            log.warning("%s %s", type(e).__name__, str(e)[:160])

    def learn(self, now: float, extreme: Callable[[str, bool, date], float | None]) -> None:
        """Compare its results with the reports' highest or lowest (degrees C, None: not complete) of days that are over."""
        if now < self.next_learn:
            return
        self.next_learn = now + LEARN_S
        for (station, high), series in SERIES.items():
            known = self.differences.setdefault(series, {})
            try:
                for m in self.markets(series_ticker=series, status="settled", limit=30):
                    d = day_of(m["event_ticker"])
                    if d and str(d) not in known and m.get("expiration_value") and (x := extreme(station, high, d)) is not None:
                        known[str(d)] = round((float(m["expiration_value"]) - 32) / 1.8 - x, 2)
            except (OSError, ValueError, KeyError, TypeError) as e:
                log.warning("%s: %s %s", series, type(e).__name__, str(e)[:160])
                self.next_learn = now + 600
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.differences, separators=(",", ":")))
        tmp.replace(self.path)

    def difference(self, series: str) -> tuple[float, float] | None:
        """Mean and scatter of its result less the reports' own, degrees C. A day with a broken thermometer counts as 3 degrees."""
        x = [min(max(v, -3.0), 3.0) for v in self.differences.get(series, {}).values()]
        if len(x) < 5:
            return None
        mean = sum(x) / len(x)
        return mean, min(max(math.sqrt(sum((v - mean) ** 2 for v in x) / (len(x) - 1)), 0.25), 1.6)

    def width(self, station: str, high: bool, day: date) -> float:
        """The spreads of all its ranges of a day together, in dollars: usually 0.08, far more in a market's first hours."""
        return sum(ask - bid for bid, ask in (self.quotes[s.ticker] for s in self.strikes.get((SERIES.get((station, high)), day), ())))

    def expects(self, station: str, high: bool, day: date, now: float) -> tuple[float, float] | None:
        """What its prices say about the highest (lowest) of the airport's reports of the day: mean and spread, degrees C."""
        key = SERIES.get((station, high)), day
        strikes, off = self.strikes.get(key), self.difference(key[0])
        if not strikes or not off or now - self.asked[key] > STALE_S:
            return None
        middles = [bid + 0.02 if ask - bid > 0.3 else (bid + ask) / 2 for bid, ask in (self.quotes[s.ticker] for s in strikes)]
        if not 0.6 < (total := sum(middles)) < 1.7:
            return None
        mean, spread = fit(strikes, [m / total for m in middles])
        return (mean - 32) / 1.8 - off[0], math.hypot(spread / 1.8, off[1])


__all__ = ["Kalshi", "SERIES", "Strike", "day_of", "fit"]
