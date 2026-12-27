"""Paper bots for the small questions that Kalshi asks too: will it rain in Boston today, what does petrol cost tomorrow?

    polysim-twins --out data/paper-twins --every 20 --bot q1 --param q1.kinds=rain --bot q3 --param q3.kinds=gas

Kalshi trades a hundred times more of them than Polymarket, and its price knows more: Polymarket's comes after it within
the hour, hardly ever the other way round. A bot takes Kalshi's price for the chance, buys what costs less on Polymarket,
fee included, and holds it to the end. Kalshi's public prices need no account.

Numbers and the tests behind them: docs/twins.md. Paper fills: decided on one book, filled ``delay_s`` later on a newly
fetched one, never dearer than the edge allows. One process, one telemetry file that continues over restarts.
"""

from __future__ import annotations

import gzip
import json
import logging
import math
import re
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import NormalDist
from urllib.parse import urlencode

from .desk import Desk, Holding, Order, affordable, read_args
from .kalshi import API, PAUSE_S
from .kalshi import MONTHS as SHORT
from .official import fetch_results
from .slow import GAMMA, MIN_SHARES, fee_of, fetch, fetch_books, side_levels
from .slowfeed import Book

HOUR, DAY = 3600.0, 86400.0
MONTHS = {m: i for i, m in enumerate(("january", "february", "march", "april", "may", "june", "july", "august", "september",
                                      "october", "november", "december"), 1)}
DISCOVER_S, SETTLE_S, VALUES_S, VIEWS_S, STALE_S = 600.0, 600.0, 600.0, 60.0, 120.0
NORMAL = NormalDist()

log = logging.getLogger("polysim.twins")


@dataclass(frozen=True)
class Kind:
    """A question that both exchanges repeat."""

    tag: str  # Polymarket's tag for its events
    slug: str  # how their names begin; its groups choose Kalshi's series
    series: Callable[[re.Match], str]
    tick: float = 0.0  # the step of the number that is asked for (0: names, not numbers)
    shift: int = 0  # days from the date in Polymarket's name to the one in Kalshi's


KINDS = {
    "rain": Kind("rain", r"where-will-it-rain-on-", lambda x: "KXRAIN"),
    "gas": Kind("gas", r"us-gas-price-on-", lambda x: "KXAAAGASD", 0.001),
}


# ------------------------------------------------------------------ markets
@dataclass
class Twin:
    """One yes/no market of Polymarket whose question Kalshi asks too."""

    slug: str
    condition: str
    event: str
    kind: str
    name: str
    lo: float | None  # Yes when the number is at least lo ...
    hi: float | None  # ... and at most hi; both None: a name
    end: float
    yes: str
    no: str
    fee_rate: float
    other: str  # Kalshi's event


def at(iso: str) -> float:
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()


def day_of(slug: str, end: float) -> date | None:
    """The date in an event's name. Without a year it is the one nearest to the event's end."""
    x = re.search(rf"-({'|'.join(MONTHS)})-(\d\d?)(?:-(20\d\d))?$", slug)
    if not x:
        return None
    last = datetime.fromtimestamp(end, timezone.utc).date()
    years = [int(x[3])] if x[3] else [last.year - 1, last.year, last.year + 1]
    return min((date(y, MONTHS[x[1]], int(x[2])) for y in years), key=lambda d: abs((d - last).days))


def code(series: str, day: date) -> str:
    """Kalshi's name for the event of a day: KXRAIN-26DEC08."""
    return f"{series}-{day:%y}{next(m for m, i in SHORT.items() if i == day.month)}{day:%d}"


def span(name: str, tick: float) -> tuple[float | None, float | None] | None:
    """The numbers that a range's name allows, in steps of ``tick``: "$3.4600-3.4699" is 3.460 to 3.469, "<$3.4600" up to 3.459."""
    n = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", name.replace(",", ""))]
    if len(n) == 1 and re.match(r"\s*<", name):
        return None, round(n[0] - tick, 6)
    if len(n) == 1 and name.rstrip().endswith("+"):
        return n[0], None
    return (n[0], round(math.floor(n[1] / tick + 1e-6) * tick, 6)) if len(n) == 2 and n[0] <= n[1] else None


def plain(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", name.lower()).strip()


def read_event(e: dict) -> list[Twin]:
    """The open markets of a Gamma event that Kalshi has too, or nothing when it is no question we understand."""
    slug = e.get("slug", "")
    kind, x = next(((k, x) for k, v in KINDS.items() if (x := re.match(v.slug, slug))), (None, None))
    if not kind or not e.get("endDate"):
        return []
    q, end = KINDS[kind], at(e["endDate"])
    if not (day := day_of(slug, end)):
        log.warning("%s: no date in its name: left out", slug)
        return []
    out = []
    for m in e.get("markets") or []:
        ids, sides = (json.loads(v) if isinstance(v, str) else v or [] for v in (m.get("clobTokenIds"), m.get("outcomes")))
        name = m.get("groupItemTitle") or ""
        ends = span(name, q.tick) if q.tick else (None, None)
        if m.get("closed") or len(ids) != 2 or sides != ["Yes", "No"]:
            continue
        if ends is None:
            log.warning("%s: %r is no range we can read: left out", slug, name)
            continue
        fee = float((m.get("feeSchedule") or {}).get("rate", 0.05)) if m.get("feesEnabled", True) else 0.0
        out.append(Twin(m.get("slug", ""), m.get("conditionId", ""), slug, kind, name, *ends, end, str(ids[0]), str(ids[1]), fee,
                        code(q.series(x), day + timedelta(days=q.shift))))
    return out


# ------------------------------------------------------------------- Kalshi
@dataclass(frozen=True)
class Chance:
    """What Kalshi's prices say about a Twin's Yes: by the middles of its bids and offers, and the least and the most they allow."""

    p: float
    low: float
    high: float


class Board:
    """Kalshi's open markets of the series that are needed."""

    def __init__(self, get=fetch, sleep=time.sleep) -> None:
        self.get, self.sleep = get, sleep
        self.events: dict[str, list[dict]] = {}  # event -> its markets
        self.asked: dict[str, float] = {}  # series -> when they were read

    def update(self, now: float, series: Iterable[str]) -> None:
        """New prices. When Kalshi doesn't answer, the old ones stay until they are too old."""
        for s in sorted(set(series)):
            try:
                self.sleep(PAUSE_S)
                found: dict[str, list[dict]] = {}
                for m in self.get(f"{API}/markets?{urlencode({'series_ticker': s, 'status': 'open', 'limit': 1000})}").get("markets") or []:
                    found.setdefault(m["event_ticker"], []).append(m)
            except (OSError, ValueError, KeyError, TypeError) as e:
                log.warning("%s: %s %s", s, type(e).__name__, str(e)[:160])
                continue
            self.events = {k: v for k, v in self.events.items() if k.split("-")[0] != s} | found
            self.asked[s] = now

    def chance(self, t: Twin, now: float) -> Chance | None:
        """None when it doesn't ask this, has closed, or was last heard of too long ago."""
        markets = [m for m in self.events.get(t.other, ()) if now < at(m["close_time"])]
        if not markets or now - self.asked.get(t.other.split("-")[0], -math.inf) > STALE_S:
            return None
        if not KINDS[t.kind].tick:
            found = [m for m in markets if plain(m.get("yes_sub_title") or "") == plain(t.name.split(",")[0])]
            return Chance(*quote(found[0])) if len(found) == 1 else None
        return among(markets, t.lo, t.hi, KINDS[t.kind].tick)


def quote(m: dict) -> tuple[float, float, float]:
    """Middle, bid and offer of a Kalshi market's Yes."""
    bid, ask = float(m.get("yes_bid_dollars") or 0), float(m.get("yes_ask_dollars") or 1)
    return (bid + ask) / 2, bid, ask


def over(points: list[tuple[float, float]], x: float) -> float:
    """The chance that a number ends over ``x``, from (threshold, chance to end over it) pairs, lowest threshold first. Between two
    of them it runs along the normal curve that goes through both."""
    if x <= points[0][0]:
        return points[0][1]
    for (a, p), (b, q) in zip(points, points[1:]):
        if x <= b:
            u, v = (NORMAL.inv_cdf(min(max(c, 0.004), 0.996)) for c in (p, q))
            return q if x == b else NORMAL.cdf(u + (v - u) * (x - a) / (b - a))
    return points[-1][1]


def among(markets: list[dict], lo: float | None, hi: float | None, tick: float) -> Chance | None:
    """The chance that a number ends from ``lo`` to ``hi``, from Kalshi's "above" markets. Thresholds lie half a step beside the numbers."""
    lines = sorted((float(m["floor_strike"]) + tick / 2, *quote(m)) for m in markets if m.get("strike_type") == "greater")
    a, b = None if lo is None else lo - tick / 2, None if hi is None else hi + tick / 2
    if len(lines) < 3 or a is not None and not lines[0][0] <= a <= lines[-1][0] or b is not None and not lines[0][0] <= b <= lines[-1][0]:
        return None

    def curve(i: int) -> list[tuple[float, float]]:
        best, out = 1.0, []
        for x in lines:  # the chance can't rise with the threshold
            best = min(best, x[i])
            out.append((x[0], best))
        return out

    middles, bids, offers = curve(1), curve(2), curve(3)
    of = lambda points, x, none: none if x is None else over(points, x)
    p = of(middles, a, 1.0) - of(middles, b, 0.0)
    return Chance(max(p, 0.0), max(of(bids, a, 1.0) - of(offers, b, 0.0), 0.0), min(of(offers, a, 1.0) - of(bids, b, 0.0), 1.0))


# --------------------------------------------------------------------- bots
@dataclass
class TwinBot:
    """One set of rules with its own demo balance."""

    bot_id: str
    p: dict
    cash: float = 0.0
    held: dict[str, Holding] = field(default_factory=dict)  # token -> holding
    buys: dict[str, tuple[int, float]] = field(default_factory=dict)  # token -> buys so far, time of the last one

    defaults = {
        "bankroll": 1000.0,
        "kinds": "rain,gas",  # the questions it trades (KINDS)
        "sides": "yes,no",
        "edge_min": 0.03,  # fair price less ask and fee, per share
        "edge_part": 0.0,  # ... and at least this part of what a share costs
        "sure": 0.0,  # 1: the fair price is what Kalshi's own bid allows, not the middle of its book
        "wide": 0.1,  # only while Kalshi's prices leave no more room than this
        "doubt": 0.02,  # how often the two settle the same question differently: a share is worth that part less
        "cost_min": 0.02,  # prices it buys at
        "cost_max": 0.97,
        "usd": 20.0,  # per buy
        "max_shares": 200.0,  # per buy: long shots would be thousands
        "event_usd": 100.0,  # at most this much in one event
        "max_buys": 1.0,  # of one side of one market
        "rebuy_h": 1.0,  # hours between two of them
        "stop_min": 5.0,  # no buys in the last minutes before Polymarket's market ends
        "exit_edge": -1.0,  # sell when the bid less the fee is this much over the fair price (-1: hold to the end)
    }

    @classmethod
    def make(cls, bot_id: str, **kw) -> "TwinBot":
        if unknown := set(kw) - set(cls.defaults):
            raise ValueError(f"{bot_id}: unknown {', '.join(sorted(unknown))} (known: {', '.join(cls.defaults)})")
        p = {k: type(v)(kw.get(k, v)) for k, v in cls.defaults.items()}
        if odd := set(p["kinds"].split(",")) - set(KINDS):
            raise ValueError(f"{bot_id}: unknown kinds {', '.join(sorted(odd))} (known: {', '.join(KINDS)})")
        return cls(bot_id, p, cash=p["bankroll"])

    def fair(self, c: Chance, yes: bool) -> float:
        """What a share of this side is worth."""
        p = c.p if not self.p["sure"] else c.low if yes else c.high
        return (p if yes else 1 - p) * (1 - self.p["doubt"])

    def wants(self, now: float, twins: list[Twin], chances: list[Chance | None], books: dict[str, Book]) -> list[Order]:
        """What to buy of one event."""
        p, out = self.p, []
        if twins[0].kind not in p["kinds"].split(",") or now > twins[0].end - 60 * p["stop_min"]:
            return []
        spent = sum(x.cost for x in self.held.values() if x.bucket.event == twins[0].event)
        for t, c in zip(twins, chances):
            if not c or c.high - c.low > p["wide"] + 1e-9:
                continue
            for yes in (True, False):
                token, f, (n, last) = t.yes if yes else t.no, self.fair(c, yes), self.buys.get(t.yes if yes else t.no, (0, -math.inf))
                good = [(x, size) for x, size in side_levels(books.get(token), "asks") if p["cost_min"] <= x <= p["cost_max"]
                        and f - (cost := x + fee_of(x, t.fee_rate)) >= max(p["edge_min"], p["edge_part"] * cost)]
                if good and ("yes" if yes else "no") in p["sides"].split(",") and n < p["max_buys"] and now - last >= p["rebuy_h"] * HOUR:
                    cost = good[0][0] + fee_of(good[0][0], t.fee_rate)
                    out.append(Order(t, yes, True, good[-1][0], usd=min(p["usd"], p["max_shares"] * cost), why={
                        "fair": f, "ask": good[0][0], "edge": f - cost, "left_h": (t.end - now) / HOUR, "offered_usd": sum(x * size for x, size in good)}))
        return affordable(out, p["event_usd"] - spent)

    def exits(self, now: float, twins: list[Twin], chances: list[Chance | None], books: dict[str, Book]) -> list[Order]:
        """What to sell of one event."""
        out = []
        for t, c in zip(twins, chances):
            for yes in (True, False):
                x = self.held.get(t.yes if yes else t.no)
                bids = side_levels(books.get(t.yes if yes else t.no), "bids") if x and x.shares >= MIN_SHARES and c and self.p["exit_edge"] > -1 else []
                if bids and (edge := bids[0][0] - fee_of(bids[0][0], t.fee_rate) - self.fair(c, yes)) >= self.p["exit_edge"]:
                    out.append(Order(t, yes, False, bids[0][0], shares=x.shares, why={"fair": self.fair(c, yes), "edge": edge, "held_h": (now - x.since) / HOUR}))
        return out


# ------------------------------------------------------------------ service
class TwinPaper(Desk):
    market, strategy, name, letter = Twin, "Q-twins", "twins", "q"

    def __init__(self, out: Path, bots: list[TwinBot], delay_s: float = 1.0, get=fetch, results=fetch_results, clock=time.time, sleep=time.sleep) -> None:
        self.out, self.board = out, Board(get, sleep)
        self.events: dict[str, list[Twin]] = {}
        self.next_discover = self.next_settle = self.next_values = self.next_views = 0.0
        super().__init__(out, bots, delay_s, get, results, clock, sleep)

    def find(self, now: float) -> None:
        kinds = {k for b in self.bots.values() for k in b.p["kinds"].split(",")}
        found = {}
        for tag in sorted({KINDS[k].tag for k in kinds}):
            for e in self.get(f"{GAMMA}/events?tag_slug={tag}&closed=false&limit=100"):
                if (got := read_event(e)) and got[0].kind in kinds:
                    found[e["slug"]] = got
        self.events, self.next_discover = found, now + DISCOVER_S

    def look(self) -> None:
        """One round: Kalshi's prices, the books, every bot's decisions, fills."""
        now = self.clock()
        if now >= self.next_discover:
            self.find(now)
        live = {k: v for k, v in self.events.items() if now < v[0].end}
        self.board.update(now, {v[0].other.split("-")[0] for v in live.values()})
        values_due, views_due = now >= self.next_values, now >= self.next_views
        said = {k: [self.board.chance(t, now) for t in v] for k, v in live.items()}
        held = {x.bucket.event for b in self.bots.values() for x in b.held.values()} if values_due else set()
        books = fetch_books([t for k, v in live.items() if k in held or any(said[k]) for x in v for t in (x.yes, x.no)], self.get)
        now, todo = self.clock(), []
        for b in self.bots.values():
            buys = []
            for k, v in live.items():
                buys += b.wants(now, v, said[k], books)
                todo += [(b, o) for o in b.exits(now, v, said[k], books)]
            todo += [(b, o) for o in affordable(buys, b.cash)]
        self.trade(todo, books)
        if views_due:  # for later tests: what Kalshi says, and what Polymarket offers
            self.next_views = now + VIEWS_S
            top = lambda token, side: next(iter(side_levels(books.get(token), side)), None)
            rows = [[k, [[t.name, c and [round(c.p, 4), round(c.low, 4), round(c.high, 4)], top(t.yes, "bids"), top(t.yes, "asks")] for t, c in zip(v, said[k])]]
                    for k, v in live.items() if any(said[k])]
            with gzip.open(self.out / f"views-{datetime.fromtimestamp(now, timezone.utc):%Y%m%d}.jsonl.gz", "at") as f:
                f.write(json.dumps({"ts": round(now), "views": rows}, separators=(",", ":")) + "\n")
        if values_due:
            self.next_values = now + VALUES_S
            self.values()
        if now >= self.next_settle:
            self.next_settle = now + SETTLE_S
            self.settle(lambda t: now > t.end + 600)

    def status(self) -> str:
        now = self.clock()
        return f"{len(self.events)} events, {sum(now - t < STALE_S for t in self.board.asked.values())} series on Kalshi"


def main(argv: list[str] | None = None) -> None:
    args, bots = read_args(argv, "Paper bots for the small questions that Kalshi asks too", "data/paper-twins", TwinBot.make)
    TwinPaper(Path(args.out), bots).run(args.every)


__all__ = ["Board", "Chance", "KINDS", "Kind", "Twin", "TwinBot", "TwinPaper", "among", "main", "read_event"]
