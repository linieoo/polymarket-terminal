"""Paper bots for the "Elon Musk # of tweets" markets, and Donald Trump's on Truth Social: a fair price from counting posts.

    polysim-tweets --out data/paper-tweets --bot t1 --bot t3 --param t3.exit_edge=0.05 --bot t6 --param t6.who=trump

Several times a week Polymarket asks how many posts one of them makes from noon to noon in New York, over two days or
seven, or in a month, in buckets of 20 to 40 posts. Its own counter (xtracker.polymarket.com) settles these markets.

The fair price of a bucket (``Pace``) needs nothing but his past posts: those counted so far, plus the usual number for
the hours left. That number is his pace of the last weeks (half as much weight every six days) times the share of a day
the hours left stand for (Musk posts six times as much at one in the morning as at five), and it is very uncertain,
because they post in bursts: a negative binomial distribution whose spread was measured on 16,700 and 7,300 posts.

No race: others trade one to three seconds after a post, and whoever comes five seconds after it earns nothing. The
counter shows a post up to five minutes late, so an offer that looks cheap may only be new to us. A bot therefore
buys what has been too cheap for half an hour while he was silent (and sells what has been too dear for as long), and
does nothing at all while the counter hangs.

Numbers and the tests behind them: docs/tweets.md. Paper fills: decided on one book, filled ``delay_s`` later on a newly
fetched one, never dearer than the edge allows. One process, one telemetry file that continues over restarts.
"""

from __future__ import annotations

import json
import logging
import math
import re
import time
from bisect import bisect_left
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from .desk import Desk, Holding, Order, read_args
from .official import fetch_results
from .slow import GAMMA, MIN_SHARES, fee_of, fetch, fetch_books, side_levels
from .slowfeed import Book
from .taken import Once

XTRACKER = "https://xtracker.polymarket.com/api"
HOUR, DAY = 3600.0, 86400.0
NEW_YORK = ZoneInfo("America/New_York")
MONTHS = {m: i for i, m in enumerate(("january", "february", "march", "april", "may", "june", "july", "august", "september",
                                      "october", "november", "december"), 1)}
CLOCK_D, KEEP_D = 60.0, 62.0  # the shares of the day's hours come from the posts of the last CLOCK_D days
FULL_S, DISCOVER_S, MARKS_S, SETTLE_S = 6 * HOUR, 1800.0, 600.0, 600.0
HANGS_S = 900.0  # the counter's last good sync is older than this: it may miss posts, no trades
SUM = (0.90, 1.15)  # the middles of a market's buckets add up to this, or some price is not a price

log = logging.getLogger("polysim.tweets")


@dataclass(frozen=True)
class Poster:
    """Somebody whose posts are counted, and how his number of posts behaves (measured on his posts alone, not on prices)."""

    slug: str  # how his markets' names begin
    handle: str
    network: str
    a_day: float  # posts on an ordinary day, only for a start without a past
    half_d: float  # his pace: the weight of a post halves every so many days
    rise: float  # the coming days bring this many times the pace so measured
    bursts: float  # spread of the number of posts: variance = mean + mean**2 * (bursts / days left + drift)
    drift: float


POSTERS = {
    "elon": Poster("elon-musk-of-tweets-", "elonmusk", "X", 45.0, 6.0, 1.03, 0.168, 0.042),
    "trump": Poster("donald-trump-of-truth-social-posts-", "realDonaldTrump", "TRUTH_SOCIAL", 22.0, 6.0, 1.03, 0.39, 0.162),
}

def at(iso: str | None) -> float:
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp() if iso else -math.inf


# ------------------------------------------------------------------ markets
@dataclass
class Bucket:
    """One yes/no market: does he make ``lo`` to ``hi`` posts from ``start`` to ``end``?"""

    slug: str
    condition: str
    event: str
    name: str
    lo: int
    hi: int | None  # None: no upper end
    start: float
    end: float
    yes: str
    no: str
    fee_rate: float
    who: str = "elon"


def window(slug: str) -> tuple[float, float] | None:
    """When the count of an event starts and ends: noon to noon for days, midnight to midnight for months, in New York."""
    month = "|".join(MONTHS)
    there = lambda y, m, d, h=0: datetime(y, m, d, h, tzinfo=NEW_YORK).timestamp()
    if x := re.search(rf"-({month})-(\d+)-({month})-(\d+)-(20\d\d)$", slug):
        a, b, year = MONTHS[x[1]], MONTHS[x[3]], int(x[5])
        return there(year - (a > b), a, int(x[2]), 12), there(year, b, int(x[4]), 12)
    if x := re.search(rf"-({month})-(20\d\d)$", slug):
        m, year = MONTHS[x[1]], int(x[2])
        return there(year, m, 1), there(year + m // 12, m % 12 + 1, 1)
    return None


def read_event(e: dict) -> list[Bucket]:
    """The open buckets of a Gamma event, or nothing when it is not a market we understand."""
    slug = e.get("slug", "")
    who = next((k for k, x in POSTERS.items() if slug.startswith(x.slug)), None)
    span = window(slug) if who else None
    if not span:
        return []
    if abs(at(e.get("endDate")) - span[1]) > 60:
        log.warning("%s ends at %s, not when its name says: left out", slug, e.get("endDate"))
        return []
    out = []
    for m in e.get("markets") or []:
        name = (m.get("groupItemTitle") or "").replace(",", "")
        ids, sides = (json.loads(x) if isinstance(x, str) else x or [] for x in (m.get("clobTokenIds"), m.get("outcomes")))
        lo, hi = ((0, int(x[1]) - 1) if (x := re.fullmatch(r"<(\d+)", name)) else (int(x[1]), None) if (x := re.fullmatch(r"(\d+)\+", name))
                  else (int(x[1]), int(x[2])) if (x := re.fullmatch(r"(\d+)-(\d+)", name)) else (None, None))
        if m.get("closed") or lo is None or len(ids) != 2 or sides != ["Yes", "No"]:
            continue
        fee = float((m.get("feeSchedule") or {}).get("rate", 0.01)) if m.get("feesEnabled", True) else 0.0
        out.append(Bucket(m.get("slug", ""), m.get("conditionId", ""), slug, name, lo, hi, *span, str(ids[0]), str(ids[1]), fee, who))
    return sorted(out, key=lambda b: b.lo)


# ------------------------------------------------------------- the fair price
class Pace:
    """How often he posts, from the times of his posts up to ``now``."""

    def __init__(self, posts: list[float], now: float, poster: Poster) -> None:
        self.poster = poster
        past = posts[bisect_left(posts, now - CLOCK_D * DAY):bisect_left(posts, now)]
        fade = math.log(2) / (poster.half_d * DAY)
        first = max(now - 8 * poster.half_d * DAY, past[0] if past else now)
        weight = (1 - math.exp(-fade * (now - first))) / fade / DAY
        # a little of an ordinary day, so that the first days are not taken for a pace
        self.a_day = (sum(math.exp(-fade * (now - t)) for t in past if t >= first) + 0.3 * poster.a_day) / (weight + 0.3)
        n = [1.0] * 24
        for t in past:
            n[datetime.fromtimestamp(t, NEW_YORK).hour] += 1
        n = [0.25 * n[h - 1] + 0.5 * n[h] + 0.25 * n[(h + 1) % 24] for h in range(24)]
        self.hours = [x / sum(n) for x in n]

    def days(self, a: float, b: float) -> float:
        """The time from a to b in days, each hour counted by how much he posts in it."""
        out = 0.0
        while a < b:
            e = min((a // HOUR + 1) * HOUR, b)
            out += self.hours[datetime.fromtimestamp(a, NEW_YORK).hour] * (e - a) / HOUR
            a = e
        return out

    def chances(self, now: float, seen: int, buckets: list[Bucket]) -> list[float]:
        """The chance of every bucket of one event when ``seen`` posts have been counted."""
        start, end = buckets[0].start, buckets[0].end
        x = max(self.days(max(now, start), end), 1e-4)
        mean = self.a_day * x * self.poster.rise
        r = 1 / (self.poster.bursts / x + self.poster.drift)
        p, stop, below = r * math.log(r / (r + mean)), int(mean + 12 * math.sqrt(mean + mean * mean / r)) + 60, [0.0]
        for k in range(stop):  # below[k]: chance of fewer than k more posts
            below.append(below[-1] + math.exp(math.lgamma(r + k) - math.lgamma(r) - math.lgamma(k + 1) + p + k * math.log(mean / (r + mean))))
        under = lambda n: below[min(max(n - seen, 0), stop)]
        return [(1.0 if b.hi is None else under(b.hi + 1)) - under(b.lo) for b in buckets]


class Counter:
    """His posts as the official counter shows them, and whether it is up to date."""

    def __init__(self, poster: Poster, get=fetch) -> None:
        self.poster, self.get, self.posts = poster, get, {}  # id -> when it was written
        self.times: list[float] = []
        self.next_full = 0.0
        self.new_at = self.synced = -math.inf  # when it last showed something new, and when it last read his page

    def update(self, now: float) -> None:
        """Ask for the last three days, now and then for everything. When there is no answer it counts as hanging, after a while."""
        full, him = now >= self.next_full, f"{XTRACKER}/users/{self.poster.handle}"
        day = datetime.fromtimestamp(now - (KEEP_D if full else 3) * DAY, timezone.utc)
        try:
            rows = self.get(f"{him}/posts?platform={self.poster.network}&startDate={day:%Y-%m-%d}")["data"]
            synced = self.get(him)["data"]["lastSync"]
        except (OSError, ValueError, KeyError, TypeError) as e:
            log.warning("counter of %s: %s %s", self.poster.handle, type(e).__name__, str(e)[:200])
            return
        new = {str(p["platformId"]): at(p["createdAt"]) for p in rows if str(p["platformId"]) not in self.posts}
        if new:
            self.new_at = now if self.posts else max(at(p["importedAt"]) for p in rows)
            self.posts = {k: t for k, t in (self.posts | new).items() if t > now - KEEP_D * DAY}
            self.times = sorted(self.posts.values())
        self.synced = at(synced)
        self.next_full = now + FULL_S if full else self.next_full

    def works(self, now: float) -> bool:
        return now - self.synced <= HANGS_S

    def seen(self, start: float, end: float) -> int:
        return bisect_left(self.times, end) - bisect_left(self.times, start)


# --------------------------------------------------------------------- bots
@dataclass
class TweetBot(Once):
    """One set of rules with its own demo balance."""

    bot_id: str
    p: dict
    cash: float = 0.0
    held: dict[str, Holding] = field(default_factory=dict)  # token -> holding
    buys: dict[str, tuple[int, float]] = field(default_factory=dict)  # token -> buys so far, time of the last one
    cheap: dict[str, float] = field(default_factory=dict)  # token -> since when it has been cheap enough at every look
    dear: dict[str, float] = field(default_factory=dict)  # token held -> since when somebody has paid enough for it at every look

    defaults = {
        "bankroll": 1000.0,
        "edge_min": 0.03,  # fair price less ask and fee, per share
        "edge_part": 0.0,  # ... and at least this part of what a share costs
        "weight": 1.0,  # the fair price is our count's by this much, the rest is the market's own price
        "who": "elon",  # whose markets: elon, trump or both
        "sides": "yes,no",
        "usd": 20.0,  # per buy
        "max_shares": 200.0,  # per buy: cheap buckets would be thousands
        "max_buys": 1.0,  # of one side of one bucket
        "rebuy_h": 12.0,  # hours between two of them
        "before_h": 36.0,  # from this many hours before the count starts
        "stop_h": 1.0,  # no buys in the last hours
        "wait_min": 30.0,  # it must have been cheap enough for this long (or dear enough, for a sale)
        "quiet_min": 20.0,  # and the counter must not have shown a new post for this long
        "exit_edge": -1.0,  # sell when the bid less the fee is this much over the fair price (-1: hold to the end)
    }

    @classmethod
    def make(cls, bot_id: str, **kw) -> "TweetBot":
        if unknown := set(kw) - set(cls.defaults):
            raise ValueError(f"{bot_id}: unknown {', '.join(sorted(unknown))} (known: {', '.join(cls.defaults)})")
        p = {k: type(v)(kw.get(k, v)) for k, v in cls.defaults.items()}
        return cls(bot_id, p, cash=p["bankroll"])

    def fair(self, ours: list[float], middles: list[float]) -> list[float]:
        w, total = self.p["weight"], sum(middles)
        return [w * f + (1 - w) * m / total for f, m in zip(ours, middles)]

    def need(self, cost: float) -> float:
        return max(self.p["edge_min"], self.p["edge_part"] * cost)

    def wants(self, now: float, buckets: list[Bucket], fair: list[float], books: dict[str, Book], quiet: bool) -> list[Order]:
        """What to buy of one event. ``quiet``: the counter works and shows no new post; otherwise nothing is bought, but it is
        still noted since when the offers have been cheap."""
        p, out, hours = self.p, [], (buckets[0].end - now) / HOUR
        if buckets[0].who not in p["who"].split(",") or hours < p["stop_h"] or now < buckets[0].start - p["before_h"] * HOUR:
            return []
        for b, f_yes in zip(buckets, fair):
            for yes in (True, False):
                token, f = (b.yes, f_yes) if yes else (b.no, 1 - f_yes)
                good = [(x, size) for x, size in self.left(b, yes, True, side_levels(books.get(token), "asks"))
                        if 0.001 < x < 0.995 and f - (c := x + fee_of(x, b.fee_rate)) >= self.need(c)]
                n, last = self.buys.get(token, (0, -math.inf))
                if not good or ("yes" if yes else "no") not in p["sides"].split(","):
                    self.cheap.pop(token, None)
                    continue
                since = self.cheap.setdefault(token, now)
                if quiet and now - since >= p["wait_min"] * 60 and n < p["max_buys"] and now - last >= p["rebuy_h"] * HOUR:
                    ask = good[0][0]
                    usd = min(p["usd"], p["max_shares"] * (ask + fee_of(ask, b.fee_rate)))
                    if usd <= self.cash - sum(o.usd for o in out):
                        out.append(Order(b, yes, True, good[-1][0], usd=usd, why={
                            "fair": f, "ask": ask, "edge": f - ask - fee_of(ask, b.fee_rate), "left_h": hours, "cheap_min": (now - since) / 60,
                            "offered_usd": sum(x * size for x, size in good)}))
        return out

    def exits(self, now: float, buckets: list[Bucket], fair: list[float], books: dict[str, Book], quiet: bool) -> list[Order]:
        """What to sell of one event, with the same patience: a price that has just jumped may know of a post that we don't."""
        out = []
        for b, f_yes in zip(buckets, fair):
            for yes in (True, False):
                token, f = (b.yes, f_yes) if yes else (b.no, 1 - f_yes)
                x = self.held.get(token)
                bids = self.left(b, yes, False, side_levels(books.get(token), "bids")) if x and self.p["exit_edge"] > -1 else []
                edge = bids[0][0] - fee_of(bids[0][0], b.fee_rate) - f if bids else -math.inf
                if edge < self.p["exit_edge"]:
                    self.dear.pop(token, None)
                    continue
                since = self.dear.setdefault(token, now)
                if quiet and now - since >= self.p["wait_min"] * 60 and x.shares >= MIN_SHARES:
                    out.append(Order(b, yes, False, bids[0][0], shares=x.shares, why={"fair": f, "edge": edge, "dear_min": (now - since) / 60}))
        return out


# ------------------------------------------------------------------ service
class TweetPaper(Desk):
    market, strategy, name, letter = Bucket, "T-tweets", "tweets", "t"

    def __init__(self, out: Path, bots: list[TweetBot], delay_s: float = 1.0, get=fetch, results=fetch_results, clock=time.time,
                 sleep=time.sleep) -> None:
        self.counters = {k: Counter(POSTERS[k], get) for k in POSTERS if any(k in b.p["who"].split(",") for b in bots)}
        self.events: dict[str, list[Bucket]] = {}
        self.next_discover = self.next_marks = self.next_settle = 0.0
        super().__init__(out, bots, delay_s, get, results, clock, sleep)

    def find(self, now: float) -> None:
        if now >= self.next_discover:
            found = {e["slug"]: got for e in self.get(f"{GAMMA}/events?tag_slug=tweets-markets&closed=false&limit=100") if (got := read_event(e)) and got[0].who in self.counters}
            self.events, self.next_discover = found, now + DISCOVER_S

    def look(self) -> None:
        """One round: the counter, the books, every bot's decisions, fills."""
        now = self.clock()
        self.find(now)
        for c in self.counters.values():
            c.update(now)
        live = {k: v for k, v in self.events.items() if now < v[0].end}
        books = fetch_books([t for v in live.values() for b in v for t in (b.yes, b.no)], self.get)
        now = self.clock()
        paces = {k: Pace(c.times, now, c.poster) for k, c in self.counters.items()}
        todo, marks = [], {}
        for slug, buckets in live.items():
            counter = self.counters[buckets[0].who]
            seen = counter.seen(buckets[0].start, min(now, buckets[0].end))
            ours = paces[buckets[0].who].chances(now, seen, buckets)
            tops = [[next(iter(side_levels(books.get(b.yes), side)), (None, 0.0)) for side in ("bids", "asks")] for b in buckets]
            marks[slug] = [seen, [[b.name, round(f, 4), bid, ask, round((ask or 0) * size, 1)] for b, f, ((bid, _), (ask, size)) in zip(buckets, ours, tops)]]
            # the market's own prices; a bucket the count has passed is worth nothing, whatever its empty book says
            middles = [0.0 if b.hi is not None and seen > b.hi else ((bid or 0.0) + (1.0 if ask is None else ask)) / 2 for b, ((bid, _), (ask, _)) in zip(buckets, tops)]
            priced = SUM[0] <= sum(middles) <= SUM[1]
            for b in self.bots.values():
                if not priced:
                    for t in (t for y in buckets for t in (y.yes, y.no)):
                        b.cheap.pop(t, None)
                        b.dear.pop(t, None)
                    continue
                fair, quiet = b.fair(ours, middles), counter.works(now) and now - counter.new_at >= b.p["quiet_min"] * 60
                todo += [(b, o) for o in b.wants(now, buckets, fair, books, quiet)]
                todo += [(b, o) for o in b.exits(now, buckets, fair, books, quiet)]
        self.trade(todo, books)
        if now >= self.next_marks:
            self.next_marks = now + MARKS_S
            self.marks(now, paces, marks)
        if now >= self.next_settle:
            self.next_settle = now + SETTLE_S
            # over: the time is up, or the count has passed the bucket (those are closed early)
            self.settle(lambda b: now > b.end or b.hi is not None and b.who in self.counters and self.counters[b.who].seen(b.start, b.end) > b.hi)

    def marks(self, now: float, paces: dict[str, Pace], markets: dict) -> None:
        """Every event's count, our prices and the market's, and what each bot's holdings would fetch."""
        self.write({"type": "marks", "counters": {k: {"a_day": round(paces[k].a_day, 1), "age_s": round(min(now - c.synced, 1e6))} for k, c in self.counters.items()}, "markets": markets})
        self.values()

    def status(self) -> str:
        return f"{len(self.events)} events, counters {', '.join(f'{self.clock() - c.synced:.0f}' for c in self.counters.values())} s old"


def main(argv: list[str] | None = None) -> None:
    args, bots = read_args(argv, "Paper bots for the post-count markets (Elon Musk, Donald Trump)", "data/paper-tweets", TweetBot.make)
    TweetPaper(Path(args.out), bots).run(args.every, args.exchange)


__all__ = ["Bucket", "Counter", "Pace", "POSTERS", "TweetBot", "TweetPaper", "main", "read_event", "window"]
