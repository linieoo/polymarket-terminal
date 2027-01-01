"""Paper bots that rest orders in small markets for Polymarket's liquidity rewards (``polysim-rewards``).

    polysim-rewards --out data/paper-rewards --bot r1 --bot r2 --param r2.back=0.7

Polymarket pays makers for orders that rest near the middle of a book. A market has a pool (``rate``, dollars a day), a
largest distance ``v`` from the middle and a smallest order that counts. Once a minute every order scores
((v - distance) / v)^2 x its shares. Of a maker's two sides the smaller one counts (one side alone a third, and nothing where
the middle is under 10c or over 90c). The pool is shared by score and paid at midnight UTC, from one dollar a day on
(docs.polymarket.com/programs/liquidity-rewards).

A bot looks once a minute (``look_s``), picks the markets where its small quote gets the most, and keeps a bid and an offer at
the same distance from the middle. The danger is what hits it: whoever trades with us may know more. It is worked out on the strict side:

- Pay: at every look, from the real book with our standing orders added. The others' score is the mean of their two sides.
- Fills: the orders of one look stand until the next one. A real trade beyond our price fills us first, up to its size. A
  trade at our price serves first what lay there before us. A real order that comes to our price or beyond trades with us.
- An offer that is hit while the bot holds no Yes buys No for a dollar less the price, as on the exchange.
- Money: one balance stands behind the orders of all markets at once, each market's two orders need no more than the cash.
  That is how the exchange works, as the payments show (docs/rewards.md, "One balance"). What is held is missing everywhere.
- No fees (makers pay none) and no maker rebates. A bot that sells its fills at once does it as a taker: at the real best
  bids, with the fee of the market.

One row a line in ``telemetry.jsonl``, which continues over restarts: ``fill``, ``settlement`` and ``open_value`` like the
slow bots, ``reward`` once an hour with what each market paid, ``quoting`` with the orders of the moment. ``middles.jsonl`` has a
row a look with every middle that changed, up to six hours after the last fill in a market: what a fill was worth later.
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import re
import signal
import sys
import time
import urllib.parse
from collections import deque
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path

from .guard import EXCHANGE, EXCHANGE_HELP, GuardFile
from .official import fetch_results
from .slow import CLOB, GAMMA, fee_of, fetch, fetch_books
from .slowfeed import Book
from .taken import Once
from .telemetry import JsonlSink

TRADES = "https://data-api.polymarket.com/v2/trades"
LOOK_S = 60.0  # the exchange takes its samples once a minute
TRADES_S = 60.0  # read the trades this often: they carry their time, so nothing is lost for bots that look more often
CHOOSE_S = 600.0  # look for better markets this often
STAY = 1.25
BOOK_S = 3600.0  # write what was earned this often
MARKS_S = 600.0
SETTLE_S = 900.0
AFTER_S = 6 * 3600.0  # follow the price this long after a fill
DELAY_S = 1.0  # an order needs this long to arrive, the old one is still there until then
ONE_SIDE = 3.0
MIDDLE = (0.10, 0.90)  # one side alone counts between these only
MIN_PAYOUT = 1.0  # dollars a day, all markets together
WEATHER = re.compile(r"temperature|precipitation|rainfall|snowfall|hurricane", re.I)  # left to the weather bots
WORDS = re.compile(r"\b(say|says|mention|mentions|mentioned)\b", re.I)  # "Will X say Y during Z?"
MONTHS = "january february march april may june july august september october november december".split()
DAY = re.compile(rf"\b(?:on|by|before|until|through) ({'|'.join(MONTHS)}) (\d{{1,2}})\b(?:,? (\d{{4}}))?", re.I)

log = logging.getLogger("polysim.rewards")


# --------------------------------------------------------------- the program
@dataclass(frozen=True)
class Pool:
    """A market that pays, with its terms."""

    condition: str
    yes: str
    no: str
    slug: str
    question: str
    event: str
    end: float
    rate: float  # dollars a day
    v: float  # largest distance from the middle, dollars
    least: float  # smallest order that counts, shares
    volume: float  # dollars in 24 hours
    created: float = 0.0  # when the market was made
    day: float = 0.0  # how far the price has moved within a day, dollars


def seconds(iso: str | None) -> float:
    if not iso:
        return math.inf
    s = iso.replace(" ", "T").replace("Z", "+00:00")
    t = datetime.fromisoformat(s + ":00" if s[-3] in "+-" else s)
    return (t if t.tzinfo else t.replace(tzinfo=timezone.utc)).timestamp()


def known_by(question: str, end: float) -> float:
    """When the answer is out at the latest: the listing's end, or the end of the last day that the question names (in New
    York). "Shipping targeted in Hormuz on December 26, 2026?" is listed until 31 December, and whoever sees the news on the
    26th takes our orders."""
    days = []
    last = time.gmtime(end).tm_year if math.isfinite(end) else None
    for month, day, year in DAY.findall(question):
        for y in [int(year)] if year else [last, last - 1] if last else []:
            try:
                t = datetime(y, MONTHS.index(month.lower()) + 1, int(day), 5, tzinfo=timezone.utc).timestamp() + 86400
            except ValueError:  # 31 June
                continue
            if year or t <= end + 86400:  # without a year: the last such day before the end
                days.append(t)
                break
    return min(end, max(days, default=end))


def read_pool(m: dict) -> Pool | None:
    rate = sum(float(c.get("rate_per_day") or 0) for c in m.get("rewards_config") or [])
    v, toks = float(m.get("rewards_max_spread") or 0) / 100, m.get("tokens") or []
    if rate <= 0 or v <= 0 or len(toks) != 2:
        return None
    asked = m.get("question") or ""
    return Pool(m["condition_id"], str(toks[0]["token_id"]), str(toks[1]["token_id"]), m.get("market_slug") or "", asked,
                m.get("event_slug") or "", known_by(asked, seconds(m.get("end_date"))), rate, v, float(m.get("rewards_min_size") or 0), float(m.get("volume_24hr") or 0),
                seconds(m["created_at"]) if m.get("created_at") else 0.0, abs(float(m.get("one_day_price_change") or 0)))


def pools(get=fetch, least: float = 0.0) -> dict[str, Pool]:
    """Every market that pays, down to ``least`` dollars a day. The best come first; the whole list holds more than 80,000
    markets, most of them without a reward."""
    out, cursor, last, in_order = {}, None, math.inf, True
    ask = {"page_size": 500, "order_by": "rate_per_day", "position": "DESC"}
    for _ in range(400):
        r = get(f"{CLOB}/rewards/markets/multi?" + urllib.parse.urlencode(ask | ({"next_cursor": cursor} if cursor else {})))
        found, cursor = [read_pool(m) for m in r.get("data") or []], r.get("next_cursor")
        out.update((p.condition, p) for p in found if p)
        for rate in (p.rate if p else 0.0 for p in found):
            in_order, last = in_order and rate <= last + 1e-9, rate
        if not found or not cursor or cursor == "LTE=" or in_order and out and last <= least:
            break
    return out


def best(book: Book, least: float) -> tuple[float, float] | None:
    """The best bid and offer that are big enough to count."""
    bid, ask = (next((p for p, size in side if size >= least), None) for side in (book.bids, book.asks))
    return None if bid is None or ask is None else (bid, ask)


def middle(book: Book, least: float) -> float | None:
    x = best(book, least)
    return x and (x[0] + x[1]) / 2


def score(price: float, mid: float, v: float) -> float:
    return max(0.0, (v - abs(price - mid)) / v) ** 2


def behind(side: list[tuple[float, float]], shares: float) -> float | None:
    """The best price with at least so many shares of others in front of whoever comes last."""
    for price, size in side:
        shares -= size
        if shares <= 1e-9:
            return price
    return None


def counts(bid: float, ask: float, mid: float) -> float:
    """What a maker's two sides are worth together."""
    low, high = min(bid, ask), max(bid, ask)
    return max(low, high / ONE_SIDE) if MIDDLE[0] <= mid <= MIDDLE[1] else low


def share(pool: Pool, book: Book, bid: tuple[float, float] | None, ask: tuple[float, float] | None) -> float:
    """Our part of the pool with these orders (price, shares) in this book."""
    mid = middle(book, pool.least)
    if mid is None:
        return 0.0
    mine = counts(*(score(o[0], mid, pool.v) * o[1] if o and o[1] >= pool.least else 0.0 for o in (bid, ask)), mid)
    rest = sum(score(p, mid, pool.v) * size for side in (book.bids, book.asks) for p, size in side if size >= pool.least) / 2
    return mine / (mine + rest) if mine else 0.0


# --------------------------------------------------------------------- bots
@dataclass
class Order:
    price: float  # of Yes
    shares: float
    ahead: float = 0.0  # shares that lay at this price before us


@dataclass
class Quote:
    """A bid and an offer that stand from ``at`` on until the next one."""

    at: float
    bid: Order | None = None
    ask: Order | None = None


@dataclass
class Holding:
    pool: Pool
    yes: bool
    shares: float
    cost: float
    since: float = 0.0  # the last time it bought

    @property
    def token(self) -> str:
        return self.pool.yes if self.yes else self.pool.no


@dataclass
class RewardBot(Once):
    bot_id: str
    p: dict
    cash: float
    held: dict[str, Holding] = field(default_factory=dict)  # condition -> what it holds there: Yes or No, never both
    quotes: dict[str, deque[Quote]] = field(default_factory=dict)  # condition -> its last quotes, the newest at the end
    chosen: dict[str, float] = field(default_factory=dict)  # condition -> dollars a day it should pay
    earned: dict[str, float] = field(default_factory=dict)  # condition -> dollars not written yet
    paused: dict[str, float] = field(default_factory=dict)  # condition -> no orders until then
    today: float = 0.0  # dollars of this UTC day in rows already
    looked: float = 0.0  # when it last placed its orders

    DEFAULTS = {
        "bankroll": 1000.0,
        "usd": 50.0,  # shares on each side: both sides together bind about as many dollars
        "back": 0.4,  # how far from the middle, as a part of the largest distance that counts
        "markets": 15,
        "look_s": 60.0,  # seconds between two looks: in between its orders stay where they are, whatever happens
        "most": 2.0,  # hold at most this many times ``usd`` shares of a side
        "out": -1.0,  # distance of the order that brings a holding down, as a part of the largest one; negative: like ``back``
        "sell_min": -1.0,  # so many minutes after a fill sell to the best bids, as a taker who pays the fee; negative: never
        "sell_loss": 0.05,  # unless a share would bring this much less than it cost
        "reserve": 1e9,  # and only while the bot has less cash than this, the oldest first
        "bind": 0.0,  # 1: the open orders of all markets together must be paid for; 0: the same cash stands behind every market
        "pay_min": 1.0,  # dollars a day a market should pay us
        "volume_max": 25_000.0,  # leave out busy markets: there others know more
        "mid_min": 0.10,  # and those close to a decision
        "mid_max": 0.50,  # only where the less likely side costs at most this
        "age_h": 24.0,  # only markets that are at least this old: on the first day the price is still being found, and whoever finds it takes our orders
        "words": 0.0,  # 1: also markets on what somebody will say. Whoever knows the script takes 20 to 40 cents from us at once
        "v_min": 0.0,  # only markets with at least this largest distance, in dollars: 0.055 leaves out most of sport, coins and stocks
        "cover": 0.0,  # at least this many shares of others are hit before us
        "gap": 2.0,  # others' best bid and offer are at most this many times the largest distance apart: both of them count
        "end_h": 96.0,  # hours to the end when chosen: in the last days news comes in ...
        "stop_h": 12.0,  # ... and when the last orders go
        "day_max": 0.12,  # leave out a market whose price has moved further than this since yesterday: something is going on there
        "jump": 0.04,  # the middle moved this much ...
        "jump_min": 30.0,  # ... in this many minutes: something has happened
        "pause_min": 60.0,  # so stay away this long
        "per_event": 2,
    }

    @classmethod
    def make(cls, bot_id: str, **kw) -> RewardBot:
        unknown = kw.keys() - cls.DEFAULTS.keys()
        if unknown:
            raise ValueError(f"{bot_id}: unknown parameters {sorted(unknown)}")
        p = {k: type(d)(kw.get(k, d)) for k, d in cls.DEFAULTS.items()}
        return cls(bot_id, p, p["bankroll"])

    def place(self, pool: Pool, book: Book, pos: float = 0.0) -> tuple[Order, Order] | None:
        """A bid and an offer around the middle, never through the other side. None while nobody else quotes near it: then
        the middle says little about the price, or the others know why they have gone. ``pos``: shares of Yes held (No: below zero)."""
        others = best(book, pool.least)
        if others is None or others[1] - others[0] > self.p["gap"] * pool.v + 1e-9:
            return None
        mid = sum(others) / 2
        tick = 0.001 if any(abs(p * 100 - round(p * 100)) > 1e-6 for p, _ in book.bids[:20] + book.asks[:20]) else 0.01
        near = self.p["out"] if self.p["out"] >= 0 else self.p["back"]
        bid = min(math.floor((mid - (near if pos < 0 else self.p["back"]) * pool.v) / tick + 1e-6) * tick, book.asks[0][0] - tick)
        ask = max(math.ceil((mid + (near if pos > 0 else self.p["back"]) * pool.v) / tick - 1e-6) * tick, book.bids[0][0] + tick)
        if self.p["cover"]:  # an order that brings a holding down needs no cover
            low, high = behind(book.bids, self.p["cover"]) if pos >= 0 else bid, behind(book.asks, self.p["cover"]) if pos <= 0 else ask
            if low is None or high is None:
                return None
            bid, ask = min(bid, low), max(ask, high)
        there = lambda side, price: sum(size for p, size in side if abs(p - price) < 1e-6)
        n = self.p["usd"]
        return (Order(round(bid, 4), n, there(book.bids, bid)), Order(round(ask, 4), n, there(book.asks, ask))) if bid > 0 and ask < 1 else None

    def wants(self, pool: Pool, now: float) -> bool:
        p = self.p
        return (not WEATHER.search(pool.question) and (p["words"] or not WORDS.search(pool.question)) and pool.rate >= p["pay_min"] / 2 and pool.least <= p["usd"] and pool.volume <= p["volume_max"] and pool.v >= p["v_min"] - 1e-9 and pool.day <= p["day_max"] + 1e-9
                and pool.end - now >= p["end_h"] * 3600 and now - pool.created >= p["age_h"] * 3600)

    def expects(self, pool: Pool, book: Book) -> float:
        """Dollars a day this market would pay for our quote; 0 where the middle is too close to a decision."""
        mid = middle(book, pool.least)
        o = None if mid is None or not self.p["mid_min"] <= min(mid, 1 - mid) <= self.p["mid_max"] else self.place(pool, book)
        return pool.rate * share(pool, book, *((x.price, x.shares) for x in o)) if o else 0.0

    def choose(self, all_pools: dict[str, Pool], books: dict[str, Book], now: float) -> None:
        """The markets that pay most now: what looks best pays half as much an hour later, when others have found it too. A market
        that the bot is in counts a quarter more, so that it doesn't run back and forth."""
        pay = {c: self.expects(x, books[x.yes]) for c, x in all_pools.items() if x.yes in books and self.wants(x, now)}
        worth = {c: usd * (STAY if c in self.chosen else 1.0) for c, usd in pay.items()
                 if (usd >= self.p["pay_min"] / 2 if c in self.chosen else usd >= self.p["pay_min"] and now >= self.paused.get(c, 0.0))}
        best_ones: dict[str, float] = {}
        events: dict[str, int] = {}
        for c in sorted(worth, key=lambda c: -worth[c]):
            if len(best_ones) >= self.p["markets"]:
                break
            e = all_pools[c].event
            if events.get(e, 0) < self.p["per_event"]:
                best_ones[c], events[e] = pay[c], events.get(e, 0) + 1
        self.chosen = best_ones

    def signed(self, condition: str) -> float:
        """Shares held: Yes counts up, No counts down."""
        x = self.held.get(condition)
        return 0.0 if x is None else x.shares if x.yes else -x.shares

    def quote(self, pool: Pool, book: Book, now: float) -> Quote:
        """Where the orders go now: both sides in a chosen market, otherwise only what brings the holding down."""
        q, pos = Quote(now + DELAY_S), self.signed(pool.condition)
        o = self.place(pool, book, pos)
        if o is None or now < self.paused.get(pool.condition, 0.0):
            return q
        most = self.p["most"] * self.p["usd"] if pool.condition in self.chosen and pool.end - now > self.p["stop_h"] * 3600 else 0.0
        last = self.quotes.get(pool.condition) or [q]
        for name, order, room in (("bid", o[0], most - pos), ("ask", o[1], most + pos)):
            order.shares = math.floor(min(order.shares, room) * 100 + 1e-6) / 100
            if order.shares < 1:
                continue
            was = getattr(last[-1], name)
            if was and was.price == order.price:  # it stays where it is, those behind us stay behind us
                order.ahead = min(order.ahead, was.ahead)
            setattr(q, name, order)
        return q

    def afford(self, q: Quote, pos: float, money: float) -> float:
        """What the exchange keeps back for these orders: their full price, except for shares we hold already. With less money at hand only those stay."""
        orders = [(name, o, o.shares - min(o.shares, max(held, 0.0)), price) for name, o, held, price in
                  (("bid", q.bid, -pos, q.bid and q.bid.price), ("ask", q.ask, pos, q.ask and 1.0 - q.ask.price)) if o]
        need = sum(new * price for _, _, new, price in orders)
        if need <= money:
            return need
        for name, o, new, _ in orders:
            o.shares = round(o.shares - new, 2)
            if o.shares < 1:
                setattr(q, name, None)
        return 0.0

    def withdraw(self, condition: str, now: float) -> None:
        """Takes its orders in a market back. They stay on record, because trades are reported up to three minutes late."""
        if (q := self.quotes.get(condition)) and (q[-1].bid or q[-1].ask):
            q.append(Quote(now, None, None))

    def due(self, now: float) -> bool:
        return now - self.looked >= self.p["look_s"] - 1

    def requote(self, pools: dict[str, Pool], books: dict[str, Book], now: float) -> None:
        """New orders everywhere, what we hold first, then the markets that pay most, as far as the money goes."""
        money, self.looked = self.cash, now
        for c in sorted(self.chosen.keys() | self.held.keys(), key=lambda c: -self.chosen.get(c, math.inf)):
            book = books.get(pools[c].yes) if c in pools else None
            if book and book.bids and book.asks:
                q = self.quote(pools[c], book, now)
                need = self.afford(q, self.signed(c), money)
                money -= need if self.p["bind"] else 0.0
                self.quotes.setdefault(c, deque(maxlen=max(4, math.ceil(240 / self.p["look_s"])))).append(q)  # trades are reported up to three minutes late


# ------------------------------------------------------------------ service
Trade = tuple[float, bool, float, float]  # exchange seconds, taker goes Yes, price of Yes, shares


class RewardPaper:
    def __init__(self, out: Path, bots: list[RewardBot], get=fetch, results=fetch_results, clock=time.time, sleep=time.sleep,
                 guard: GuardFile = GuardFile(None)) -> None:
        self.bots, self.guard = {b.bot_id: b for b in bots}, guard
        self.get, self.results, self.clock, self.sleep = get, results, clock, sleep
        self.pools: dict[str, Pool] = {}
        self.books: dict[str, Book] = {}
        self.mids: dict[str, deque[tuple[float, float]]] = {}  # condition -> time, middle of the last minutes
        self.follow: dict[str, float] = {}  # condition -> watch its price until then
        self.written: dict[str, float] = {}  # condition -> the middle in the last row that had one
        self.fees: dict[str, float] = {}  # condition -> what takers pay there
        self.seen: dict[tuple, float] = {}  # trades already used -> their time
        self.since = clock()
        self.last_look = self.last_choose = 0.0
        self.next_choose = self.next_marks = self.next_settle = 0.0
        self.next_book = clock() + BOOK_S
        self.n = 0
        self.day = int(clock() // 86400)
        path = out / "telemetry.jsonl"
        lost = self.restore(path)
        self.sink = JsonlSink(path)
        self.middles = JsonlSink(out / "middles.jsonl")
        start = int(clock() * 1000)
        for b in bots:
            self.write({"type": "bot_run", "bot_id": b.bot_id, "strategy": "R-rewards", "params": b.p, "start": start})
            if lost.get(b.bot_id):
                b.earned["before a stop"] = lost[b.bot_id]
                self.reward(b, False)

    def write(self, row: dict) -> None:
        self.sink.write({"mode": "paper-live", "ts": int(self.clock() * 1000), **row})
        self.sink.flush()

    def restore(self, path: Path) -> dict[str, float]:
        """Holdings and cash from the rows of earlier runs. Returns what was earned but never written, as the last ``open_value`` before a stop says."""
        lost: dict[str, float] = {}
        waiting: dict[str, float] = {}
        if not path.exists():
            return lost
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue  # the last line of a killed process
                if r["type"] == "fill":
                    self.n = max(self.n, int(r["trade_id"].rsplit("-", 1)[-1]))
                b = self.bots.get(r.get("bot_id"))
                if b is None:
                    continue
                if r["type"] == "fill":
                    pool = Pool(**{**r["market_info"], "end": r["market_info"]["end"] or math.inf})
                    self.pools.setdefault(pool.condition, pool)
                    self._book(b, pool, r["asset"] == pool.yes, r["side"] == "BUY", r["size_u"] / 1e6, r["price_u"] / 1e6, float(r["fee"]), r["ts"] / 1000)
                elif r["type"] == "settlement":
                    b.cash += float(r["payout"])
                    b.held.pop(r["market"], None)
                elif r["type"] == "correction":
                    b.cash += r["usd"]
                elif r["type"] == "reward":
                    b.cash += r["usd"]
                    if r["day"] == self.day:
                        b.today += r["usd"]
                    waiting.pop(b.bot_id, None)
                    if "before a stop" in r.get("markets", {}):
                        lost.pop(b.bot_id, None)
                elif r["type"] == "open_value":
                    waiting[b.bot_id] = r["not_booked"]
                elif r["type"] == "bot_run":
                    lost[b.bot_id] = lost.get(b.bot_id, 0.0) + waiting.pop(b.bot_id, 0.0)
        return {b: lost.get(b, 0.0) + waiting.get(b, 0.0) for b in self.bots}

    # -- what happened since the last look
    def trades(self, conditions: list[str]) -> dict[str, list[Trade]]:
        """New trades by market, oldest first."""
        out: dict[str, list[Trade]] = {}
        for i in range(0, len(conditions), 20):
            cursor = None
            for _ in range(5):
                r = self.get(f"{TRADES}?" + urllib.parse.urlencode({"condition": ",".join(conditions[i:i + 20]), "limit": 1000} | ({"cursor": cursor} if cursor else {})))
                rows = r.get("data") or []
                for x in rows:
                    at, key = float(x["timestamp"]), (x.get("transaction_hash"), x.get("token_id"), x.get("price"), x.get("size"))
                    if at < self.since - 180 or key in self.seen:
                        continue
                    self.seen[key] = at
                    first, price = int(x.get("outcome_index") or 0) == 0, float(x["price"])
                    out.setdefault(x["condition_id"], []).append((at, first == (x.get("side") == "BUY"), price if first else 1.0 - price, float(x["size"])))
                page = r.get("pagination") or {}
                cursor = page.get("next_cursor")
                if not rows or float(rows[-1]["timestamp"]) < self.since - 180 or not cursor or not page.get("has_more"):
                    break
        self.seen = {k: t for k, t in self.seen.items() if t > self.since - 600}
        return {c: sorted(x) for c, x in out.items()}

    def hits(self, b: RewardBot, pool: Pool, trades: list[Trade], book: Book | None) -> None:
        """What real trades and real orders did to a bot's standing orders."""
        quotes = b.quotes.get(pool.condition)
        if not quotes:
            return
        for at, up, price, size in trades:
            q = next((q for q in reversed(quotes) if q.at <= at), None)
            o = q and (q.ask if up else q.bid)
            if not o or o.shares <= 0:
                continue
            beyond = price - o.price if up else o.price - price
            if beyond < -1e-6:
                continue
            if beyond <= 1e-6:
                first = min(size, o.ahead)
                o.ahead, size = o.ahead - first, size - first
            self._hit(b, pool, not up, o, size, "through" if beyond > 1e-6 else "queue")
        q = quotes[-1]
        if book and q.at <= self.clock():
            for buy, o, other in ((True, q.bid, book.asks), (False, q.ask, book.bids)):
                if o and other and (o.price - other[0][0]) * (1 if buy else -1) > -1e-6:
                    self._hit(b, pool, buy, o, sum(size for p, size in other if (o.price - p) * (1 if buy else -1) > -1e-6), "crossed")

    def _hit(self, b: RewardBot, pool: Pool, buy: bool, o: Order, size: float, cause: str) -> None:
        """``buy``: our bid for Yes was hit. A holding of the other token is sold first."""
        got = math.floor(min(size, o.shares) * 100 + 1e-6) / 100
        o.shares -= got
        x = b.held.get(pool.condition)
        if got > 0 and x and x.yes != buy:
            n = min(got, x.shares)
            self._filled(b, pool, x.yes, False, n, o.price if x.yes else 1.0 - o.price, cause)
            got = round(got - n, 6)
        price = o.price if buy else 1.0 - o.price
        got = min(got, math.floor(max(b.cash, 0.0) / price * 100) / 100)
        if got >= 0.01:
            self._filled(b, pool, buy, True, got, price, cause)

    def fee(self, pool: Pool) -> float:
        """What a taker pays in this market, as the rate in rate x price x (1 - price). The dearest usual one while the exchange doesn't say."""
        if pool.condition not in self.fees:
            m = next(iter(self.get(f"{GAMMA}/markets?" + urllib.parse.urlencode({"clob_token_ids": pool.yes})) or []), None)
            if m is None:
                return 0.05
            self.fees[pool.condition] = float((m.get("feeSchedule") or {}).get("rate", 0.05)) if m.get("feesEnabled", True) else 0.0
        return self.fees[pool.condition]

    def sell(self, b: RewardBot, pool: Pool, book: Book, now: float) -> None:
        """What was bought goes to the best bids again, so that the money can stand in the book elsewhere. Not at any price."""
        x = b.held.get(pool.condition)
        if x is None or now - x.since < b.p["sell_min"] * 60:
            return
        rate, least = self.fee(pool), x.cost / x.shares - b.p["sell_loss"]
        for price, size in b.left(pool, x.yes, False, book.bids if x.yes else [(round(1.0 - p, 4), size) for p, size in book.asks]):
            got = math.floor(min(size, x.shares) * 100 + 1e-6) / 100
            if got < 0.01 or price - fee_of(price, rate) < least - 1e-9:
                break
            b.take(pool, x.yes, False, [(price, size)], got)
            self._filled(b, pool, x.yes, False, got, price, "sold", round(fee_of(price, rate) * got, 5))
            if pool.condition not in b.held:
                break

    def _filled(self, b: RewardBot, pool: Pool, yes: bool, buy: bool, shares: float, price: float, cause: str, fee: float | None = None) -> None:
        """``fee``: we were the taker."""
        self.n += 1
        self._book(b, pool, yes, buy, shares, price, fee or 0.0, self.clock())
        self.follow[pool.condition] = self.clock() + AFTER_S
        info = asdict(pool)
        self.write({"type": "fill", "trade_id": f"r-{self.n}", "order_id": f"reward-{self.n}", "bot_id": b.bot_id, "asset": pool.yes if yes else pool.no, "market": pool.condition,
                    "slug": pool.slug, "side": "BUY" if buy else "SELL", "limit": round(price, 4), "liquidity": "maker" if fee is None else "taker", "price_u": round(price * 1e6), "size_u": round(shares * 1e6),
                    "source": cause, "fee": str(fee or 0), "fee_equivalent": "0", "market_info": {**info, "end": None if math.isinf(pool.end) else pool.end}, "cash": round(b.cash, 2)})

    @staticmethod
    def _book(b: RewardBot, pool: Pool, yes: bool, buy: bool, shares: float, price: float, fee: float, at: float) -> None:
        x = b.held.get(pool.condition)
        b.cash -= fee
        if buy:
            b.cash -= shares * price
            if x is None:
                x = b.held[pool.condition] = Holding(pool, yes, 0.0, 0.0)
            x.shares, x.cost, x.since = x.shares + shares, x.cost + shares * price, at
        else:
            b.cash += shares * price
            if x is not None:
                x.cost *= max(0.0, 1 - shares / x.shares) if x.shares else 0.0
                x.shares -= shares
                if x.shares < 0.01:
                    del b.held[pool.condition]

    # -- one look
    def look(self) -> None:
        """While nobody can trade there are no orders of ours, no rewards and no sales; only trades from before still count."""
        now, closed = self.clock(), bool(self.guard.why())
        live = {c for b in self.bots.values() for c in b.chosen.keys() | b.held.keys()}
        live = sorted(c for c in live if c in self.pools)
        self.follow = {c: t for c, t in self.follow.items() if t > now and c in self.pools}
        self.books = fetch_books([self.pools[c].yes for c in live + sorted(self.follow.keys() - set(live))], self.get, chunk=100)
        self.record(now)
        read = now - self.since >= TRADES_S - 1
        trades = self.trades(live) if read else {}
        self.since = now if read else self.since
        for c in live:
            pool, book = self.pools[c], self.books.get(self.pools[c].yes)
            for b in self.bots.values():
                self.hits(b, pool, trades.get(c, []), None if closed else book)
            if closed:
                for b in self.bots.values():
                    b.withdraw(c, now)
                continue
            if not book or not book.bids or not book.asks:
                for b in self.bots.values():
                    b.quotes.pop(c, None)
                continue
            jumped = self.moved(pool, book, now)
            for b in self.bots.values():
                if c not in b.chosen and c not in b.held:
                    continue
                if jumped >= b.p["jump"] and b.due(now):
                    b.paused[c] = now + b.p["pause_min"] * 60
                self.pay(b, pool, book, now)
        for b in (b for b in self.bots.values() if b.due(now) and not closed):
            for x in sorted(b.held.values(), key=lambda x: x.since) if b.p["sell_min"] >= 0 else ():
                book = self.books.get(x.pool.yes)
                if b.cash < b.p["reserve"] and book and book.bids and book.asks:
                    self.sell(b, x.pool, book, now)
            b.requote(self.pools, self.books, now)
        self.last_look = now
        self.keep(now)
        if now >= self.next_choose and (read or not self.last_choose):  # last and after the trades, so that nothing is missed that happened to the orders of a market we leave
            self.next_choose, self.last_choose = now + CHOOSE_S, now
            self.find(now)
            self.next_marks = min(self.next_marks, now + LOOK_S)  # the new orders are on record a look later

    def find(self, now: float) -> None:
        paying = pools(self.get, min(b.p["pay_min"] for b in self.bots.values()) / 2)
        self.pools = {c: replace(x, rate=0.0) for c, x in self.pools.items()} | paying
        fresh = {c: x for c, x in paying.items() if any(b.wants(x, now) for b in self.bots.values())}
        books = fetch_books([x.yes for x in fresh.values()], self.get, chunk=100)
        for b in self.bots.values():
            b.choose(fresh, books, now)
            b.quotes = {c: q for c, q in b.quotes.items() if c in b.chosen or c in b.held}
        holding = {c for b in self.bots.values() for c in b.chosen.keys() | b.held.keys()} | self.follow.keys()
        self.pools = {c: x for c, x in self.pools.items() if c in holding}
        self.mids = {c: x for c, x in self.mids.items() if c in holding}
        log.info("%d markets pay, %d fit; %s", len(paying), len(fresh), " | ".join(f"{b.bot_id} {len(b.chosen)} markets, {sum(b.chosen.values()):.0f} dollars a day" for b in self.bots.values()))

    def record(self, now: float) -> None:
        """The middles that have changed since the last row."""
        new = {}
        for c in self.pools.keys() & (self.follow.keys() | {c for b in self.bots.values() for c in b.chosen.keys() | b.held.keys()}):
            book = self.books.get(self.pools[c].yes)
            mid = book and middle(book, self.pools[c].least)
            if mid and self.written.get(c) != round(mid, 4):
                new[c] = self.written[c] = round(mid, 4)
        self.middles.write({"ts": int(now * 1000), "m": new})
        self.middles.flush()

    def moved(self, pool: Pool, book: Book, now: float) -> float:
        """How far the middle has moved in the last minutes."""
        mid, past = middle(book, pool.least), self.mids.setdefault(pool.condition, deque())
        if mid is None:
            return 0.0
        past.append((now, mid))
        while past[0][0] < now - max(b.p["jump_min"] for b in self.bots.values()) * 60:
            past.popleft()
        return max(abs(mid - m) for _, m in past)

    def pay(self, b: RewardBot, pool: Pool, book: Book, now: float) -> None:
        """The sample of this minute, for the orders that have stood since the last look."""
        quotes = b.quotes.get(pool.condition)
        if not quotes or not self.last_look:
            return
        q = quotes[-1]
        got = pool.rate * min(now - self.last_look, 5 * LOOK_S) / 86400 * share(pool, book, *((o.price, o.shares) if o else None for o in (q.bid, q.ask)))
        if got > 0:
            b.earned[pool.condition] = b.earned.get(pool.condition, 0.0) + got

    def keep(self, now: float) -> None:
        """Rows that are written now and then."""
        day = int(now // 86400)
        if now >= self.next_book or day != self.day:
            self.next_book = now + BOOK_S
            for b in self.bots.values():
                self.reward(b, day != self.day)
            self.day = day
        if now >= self.next_marks:
            self.next_marks = now + MARKS_S
            self.marks()
        if now >= self.next_settle:
            self.next_settle = now + SETTLE_S
            self.settle()

    def reward(self, b: RewardBot, day_over: bool) -> None:
        def row(usd: float, **more) -> None:
            self.write({"type": "reward", "bot_id": b.bot_id, "usd": usd, "day": self.day, **more})
            b.cash, b.today = b.cash + usd, b.today + usd

        if b.earned:
            row(round(sum(b.earned.values()), 6), markets={self.pools[c].slug if c in self.pools else c: round(usd, 4) for c, usd in b.earned.items()})
            b.earned.clear()
        if day_over:
            if 0 < b.today < MIN_PAYOUT:
                row(-round(b.today, 6), why="under a dollar a day is not paid")
            b.today = 0.0

    def marks(self) -> None:
        for b in self.bots.values():
            value = 0.0
            for x in b.held.values():  # what they would fetch: who offers Yes at 53c pays 47c for No
                book = self.books.get(x.pool.yes)
                payers = (book.bids if x.yes else book.asks) if book else []
                if payers:
                    value += x.shares * (payers[0][0] if x.yes else 1.0 - payers[0][0])
                elif not book or not (book.bids or book.asks):  # no prices at all: what was paid
                    value += x.cost
            self.write({"type": "open_value", "bot_id": b.bot_id, "value": round(value, 2), "cost": round(sum(x.cost for x in b.held.values()), 2), "cash": round(b.cash, 2),
                        "not_booked": round(sum(b.earned.values()), 4), "pays_a_day": round(sum(b.chosen.values()), 2)})
            side = lambda o: [o.price, o.shares] if o else None
            self.write({"type": "quoting", "bot_id": b.bot_id, "markets": {self.pools[c].slug: [side(q[-1].bid), side(q[-1].ask), round(b.chosen.get(c, 0.0), 2), round(b.signed(c), 2)]
                                                                         for c, q in b.quotes.items() if q and c in self.pools}})

    def settle(self) -> None:
        due = sorted({x.token for b in self.bots.values() for x in b.held.values()})
        got = self.results(due) if due else {}
        for b in self.bots.values():
            for c in [c for c, x in b.held.items() if x.token in got]:
                x = b.held.pop(c)
                won = got[x.token][1]
                b.cash += x.shares if won else 0.0
                self.write({"type": "settlement", "bot_id": b.bot_id, "asset": x.token, "market": c, "slug": x.pool.slug, "winner": won,
                            "payout": str(round(x.shares, 6) if won else 0.0), "cost": round(x.cost, 4)})

    def run(self) -> None:
        wait = every_s = min(b.p["look_s"] for b in self.bots.values())
        while True:
            t0 = self.clock()
            try:
                self.look()
                wait = every_s
            except OSError as e:  # network trouble: try again, slower
                wait = min(2 * wait, 300.0)
                log.warning("%s: %s; next look in %.0f s", type(e).__name__, str(e)[:200], wait)
            except Exception:  # an odd answer must not stop the bots for good
                wait = min(2 * wait, 300.0)
                log.exception("next look in %.0f s", wait)
            self.sleep(max(1.0, wait - (self.clock() - t0)))


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Paper bots for liquidity rewards")
    ap.add_argument("--bot", action="append", required=True, help="bot id")
    ap.add_argument("--param", action="append", default=[], help="bot parameter: id.key=value")
    ap.add_argument("--out", default="data/paper-rewards")
    ap.add_argument("--exchange", default=EXCHANGE, help=EXCHANGE_HELP)
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    kw: dict[str, dict] = {b: {} for b in args.bot}
    for s in args.param:
        head, _, v = s.partition("=")
        bid, _, k = head.partition(".")
        if bid not in kw:
            raise SystemExit(f"--param {s}: no bot {bid!r}")
        kw[bid][k] = v
    paper = RewardPaper(Path(args.out), [RewardBot.make(b, **k) for b, k in kw.items()], guard=GuardFile(args.exchange))
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    try:
        paper.run()
    finally:  # what was earned since the last hourly row
        for b in paper.bots.values():
            paper.reward(b, False)


__all__ = ["Pool", "RewardBot", "RewardPaper", "main", "middle", "pools", "score", "share"]
