"""Paper bots for slow crypto markets (BTC, ETH, SOL, XRP): "above $K at noon", "between $K1 and $K2", the daily Up/Down,
strikes at every full hour and "will it hit $K".

    polysim-slow --out data/paper-slow --bot v1 --bot v2 --param v2.exit_edge=0

Every day Polymarket opens eleven strikes and eleven buckets per coin for the
price at noon New York time (Binance's one-minute close), a week ahead. Prices
move slowly, takers pay a quarter of a cent at most, and nothing here is won
by speed: the bot looks twice a minute, compares each ask with the fair price of ``slowfair.py``
(last three hours: ``minutes.py``) and buys when it is cheap enough. Markets in
their last three hours whose end is still open (with resting orders: from as
early as the bot trades) are watched all the time, over websockets
(``slowfeed.py``), or asked for every 2 seconds when those are down.

What it lives from (real trades of 1 Nov - 20 Dec, see docs/slow-markets.md):
buyers of long shots pay too much, so favourites at 60-95 cents are 2-3 % too
cheap days before the end and about 5 % in the last two hours. In the last
three hours either side can be 4 cents or more off, and comes back: bought
there and sold at the fair price it made 6 % a buy. Days ahead the gain is
small next to the luck of where Bitcoin goes, so those bots keep their total
exposure (dollars gained or lost per 1 % move) near zero by buying on both
sides of the price. What stays is the risk of big moves in either direction.

Paper fills: an order is decided on one book and filled ``delay_s`` later on a
newly fetched one, never dearer than the ask it saw (``sweep``: than what
the edge allows). All bots see the whole
book. Resting orders are filled by real trades only (``slowrest.py``). How long offers well under the fair price last is logged as ``gap``
rows. One process, one telemetry file that continues over restarts:
positions and cash are read back from it.
"""

from __future__ import annotations

import argparse
import gzip
import json
import logging
import math
import re
import time
import urllib.request
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from statistics import NormalDist
from zoneinfo import ZoneInfo

from .guard import EXCHANGE, EXCHANGE_HELP, STILL_OPEN, GuardFile
from .leadtab import MOVE
from .minutes import LeadFair
from .official import fetch_results
from .recorder import GAMMA
from .slowfair import SlowFair
from .slowfeed import Book, SlowFeed
from .slowrest import MIN_SHARES, SAME_MS, Desk, Hit, Print
from .taken import Levels, Once
from .telemetry import JsonlSink
from .windows import LENGTHS, window_start

CLOB = "https://clob.polymarket.com"
BINANCE = ("https://data-api.binance.vision", "https://api.binance.com")
COINS = {"btc": ("bitcoin", "BTCUSDT"), "eth": ("ethereum", "ETHUSDT"), "sol": ("solana", "SOLUSDT"),
         "xrp": ("xrp", "XRPUSDT")}
DISCOVER_S = 1800
NEAR_H, NEAR_EVERY_S, FEED_EVERY_S = 3.0, 2.0, 0.25  # markets this close to their end are looked at this often (with a feed)
FAR_FAIR_S = 1.0  # bots with resting orders have their markets watched earlier; before NEAR_H the fair price is this old at most
NEAR_FAIR, FAR_FAIR = 0.02, 0.05  # ... while either side still has this chance (before NEAR_H: this one)
GAP_EDGE, GAP_PRICES = 0.03, (0.05, 0.95)  # log offers this far under the fair price
LATER_S = (1, 5, 30)  # log what a bought share is worth this long after the buy
TAPE_S, TAPE_FAR_S = 5.0, 30.0  # keep the prices of the watched markets this often, before NEAR_H this often
TAPE_WRITE_S = 60.0  # and write them this often
AFTER_GAP_S = (0.5, 1, 5, 30, 300)  # log an offer's fair price, bid and ask this long after it turned cheap
SHORT = {k: LENGTHS[k] for k in ("5m", "15m", "1h", "4h")}  # Up/Down windows by length
MARKS_S = 600  # log every market's fair price, bid and ask this often
SETTLE_AFTER_S = 180  # ask for results this long after a market's end
EARLY_S = 600.0  # "hit" markets can be decided long before it: ask for those we hold this often
REST_PRICES = (0.05, 0.93)  # no resting bids outside
MOVE_S = 5.0  # how old a market's exposure may be for the limits of resting bids
USUAL_S, USUAL_LOOKS, USUAL_SKIP_S = 300.0, 60, 3.0  # our usual gap to the market: over these last seconds, in this many looks, without the newest
USUAL_LEAST, USUAL_WIDE = 6, 0.08  # from this many looks on, only at books not wider than this
BUSY_S, BUSY_TRADES = 300.0, 20  # a market with more trades than this in the last seconds is a busy one (busy_edge)
COIN_S, COIN_SLACK_S = 5.0, 5.0  # coin_min looks at the coin's price this long ago, or this much longer at most
LEAD_MIN = 1e-5  # a smaller lead of the futures than this (0.1 basis points) changes nothing
NEW_YORK = ZoneInfo("America/New_York")
NORMAL = NormalDist()

log = logging.getLogger("polysim.slow")


def fetch(url: str, body=None, timeout: float = 15.0):
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(),
                                 headers={"User-Agent": "polysim-slow", "Accept-Encoding": "gzip",
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
        return json.loads(gzip.decompress(raw) if r.headers.get("Content-Encoding") == "gzip" else raw)


def on_curve(p: float) -> float:
    """Where a chance sits on the normal curve."""
    return NORMAL.inv_cdf(min(max(p, 0.0005), 0.9995))


# ------------------------------------------------------------------ markets
@dataclass
class Market:
    slug: str
    condition: str
    event: str
    coin: str
    lo: float  # Yes pays when the closing price is above lo ...
    hi: float  # ... and not above hi
    end: float
    yes: str
    no: str
    fee_rate: float
    kind: str = "noon"  # "noon" (strikes and the daily window), "strikes" (at every full hour), "hit", "5m", "15m", "1h" or "4h" windows
    avg_s: float = 0.0  # the final price is an average over this many seconds
    touch: int = 0  # "hit": Yes pays as soon as the price has been at lo, coming from below (1) or from above (-1)


def dollars(text: str) -> list[float]:
    out = []
    for a, k in re.findall(r"\$\s?([\d,]*\.?\d+)\s?([kKmM]?)\b", text):
        out.append(float(a.replace(",", "")) * {"": 1.0, "k": 1e3, "m": 1e6}[k.lower()])
    return out


def shares_of(m: dict, names: list[str]) -> dict | None:
    """Tokens and fee of an open two-sided Gamma market whose sides are called ``names``, as arguments for Market."""
    ids, outs = (json.loads(x) if isinstance(x, str) else x or [] for x in (m.get("clobTokenIds"), m.get("outcomes")))
    if m.get("closed") or len(ids) != 2 or outs != names:
        return None
    fee = m.get("feeSchedule") or {}
    return {"slug": m.get("slug", ""), "condition": m.get("conditionId", ""), "yes": str(ids[0]), "no": str(ids[1]),
            "fee_rate": float(fee.get("rate", 0.05)) if m.get("feesEnabled", True) else 0.0}


def parse_market(m: dict, event: str) -> Market | None:
    """A Gamma market as strikes, or None when it is not one of ours."""
    q = (m.get("question") or "").lower()
    coin = next((c for c, (name, _) in COINS.items() if f"price of {name} " in q), None)
    k = dollars(q)
    if coin is None or not k or " on " not in q or "noon" not in (m.get("description") or "").lower():
        return None
    if " above $" in q:
        lo, hi = k[0], math.inf
    elif " between $" in q and len(k) == 2:
        lo, hi = k
    elif " less than $" in q:
        lo, hi = 0.0, k[0]
    elif " greater than $" in q:
        lo, hi = k[0], math.inf
    else:
        return None
    got = shares_of(m, ["Yes", "No"])
    if got is None or not m.get("endDate"):
        return None
    return Market(event=event, coin=coin, lo=lo, hi=hi,
                  end=datetime.fromisoformat(m["endDate"].replace("Z", "+00:00")).timestamp(), **got)


def parse_hit(m: dict, event: str) -> Market | None:
    """A "Will Bitcoin reach (hit, dip to) $K ...?" market: Yes as soon as one of Binance's minute candles has touched K."""
    q = (m.get("question") or "").lower()
    x = re.fullmatch(rf"will ({'|'.join(name for name, _ in COINS.values())}) (reach|hit|dip to) \$[^$]*\?", q)
    if x is None or "binance 1 minute candle" not in (m.get("description") or "").lower() or not m.get("endDate"):
        return None
    got = shares_of(m, ["Yes", "No"])
    return got and Market(event=event, coin=next(c for c, (name, _) in COINS.items() if name == x[1]), lo=dollars(q)[0], hi=math.inf,
                          end=datetime.fromisoformat(m["endDate"].replace("Z", "+00:00")).timestamp(), kind="hit",
                          touch=-1 if x[2] == "dip to" else 1, **got)


def discover(get=fetch, hits: bool = False) -> dict[str, Market]:
    """The open markets by slug; ``hits``: also the "hit" markets."""
    out: dict[str, Market] = {}
    for off in range(0, 2000, 100):
        events = get(f"{GAMMA}/events?closed=false&tag_slug=crypto-prices&limit=100&offset={off}")
        for e in events:
            for m in e.get("markets") or []:
                got = parse_market(m, e.get("slug", "")) or (parse_hit(m, e.get("slug", "")) if hits else None)
                if got is not None:
                    out[got.slug] = got
        if len(events) < 100:
            break
    return out


def up_down(slug: str, coin: str, lo: float, end: float, get=fetch, kind: str = "noon", avg_s: float = 0.0) -> Market | None:
    """An open Up/Down window as an "above" market with the strike ``lo``."""
    events = get(f"{GAMMA}/events?slug={slug}")
    for m in (events[0].get("markets") or []) if events else []:
        got = shares_of(m, ["Up", "Down"])
        if got is not None:
            return Market(event=events[0].get("slug", ""), coin=coin, lo=lo, hi=math.inf, end=float(end), kind=kind,
                          avg_s=avg_s, **got)
    return None


def daily_window(coin: str, now: float, spot: "Spot", get=fetch) -> Market | None:
    """The running daily Up/Down window (noon to noon in New York) as an "above" market. Its price to beat is
    Chainlink's average over the minute before the start; the strike here is Binance's for the same minute, so that it
    compares with the prices we have."""
    noon = datetime.fromtimestamp(now, NEW_YORK).replace(hour=12, minute=0, second=0, microsecond=0)
    if noon.timestamp() > now:
        noon = (noon - timedelta(days=1)).replace(hour=12)
    start = int(noon.timestamp())
    return up_down(f"{coin}-updown-1d-{start}", coin, spot.average_before(start), (noon + timedelta(days=1)).timestamp(), get)


def short_window(coin: str, kind: str, now: float, spot: "Spot", get=fetch) -> Market | None:
    """The running window of this length, the same way."""
    start = window_start(now, SHORT[kind])
    return up_down(f"{coin}-updown-{kind}-{start}", coin, spot.average_before(start), start + SHORT[kind], get, kind, 60.0)


def hour_strikes(coin: str, end: int, get=fetch) -> list[Market]:
    """The strikes that end at a full hour ("Bitcoin above 45,800 on December 21, 10PM ET?"). They open about two hours
    earlier and settle on the close of Binance's candle of that hour."""
    d = datetime.fromtimestamp(end, NEW_YORK)
    slug = f"{COINS[coin][0]}-above-on-{d:%B}-{d.day}-{d.year}-{d.hour % 12 or 12}{d:%p}-et".lower()
    out = []
    for e in get(f"{GAMMA}/events?slug={slug}"):
        for m in e.get("markets") or []:
            k, got = re.search(r" above \$?([\d,]*\.?\d+) on ", m.get("question") or ""), shares_of(m, ["Yes", "No"])
            if k and got:
                out.append(Market(event=slug, coin=coin, lo=float(k[1].replace(",", "")), hi=math.inf, end=float(end),
                                  kind="strikes", **got))
    return out


# ------------------------------------------------------------------- prices
class Spot:
    """Binance minute candles of one coin, and the fair prices made from them."""

    def __init__(self, coin: str, get=fetch) -> None:
        self.coin, self.symbol, self.get = coin, COINS[coin][1], get
        self.fair = LeadFair(coin)
        self.price = 0.0
        self.at = 0.0  # when the price was fetched

    def _klines(self, query: str, interval: str = "1m") -> list:
        err: Exception | None = None
        for host in BINANCE:
            try:
                return self.get(f"{host}/api/v3/klines?symbol={self.symbol}&interval={interval}&{query}")
            except (OSError, ValueError) as e:
                err = e
        raise err  # type: ignore[misc]

    def load(self, now: float) -> None:
        """Catch up on finished minutes: a month of them at the start."""
        first = int(now) // 60 * 60 - (SlowFair.KEEP - 5) * 60
        ts = first if self.fair.last_ts is None else self.fair.last_ts + 60
        while ts < now - 60:
            rows = self._klines(f"startTime={ts * 1000}&limit=1000")
            done = [r for r in rows if r[0] / 1000 + 60 <= now]
            for r in done:
                self.fair.add(int(r[0] // 1000), float(r[4]))
            if not done or len(rows) < 1000:
                break
            ts = int(done[-1][0] // 1000) + 60
        self.fair.refresh()

    def update(self, now: float) -> None:
        if self.fair.last_ts is None or now - self.fair.last_ts > 600:
            self.load(now)
        rows = self._klines("limit=12")
        for r in rows:
            if r[0] / 1000 + 60 <= now:
                self.fair.add(int(r[0] // 1000), float(r[4]))
        self.fair.refresh()
        self.price, self.at = float(rows[-1][4]), now

    def average_before(self, ts: int) -> float:
        """The average price of the 60 seconds before ``ts``."""
        rows = self._klines(f"startTime={(ts - 60) * 1000}&limit=60", "1s")
        return sum(float(r[4]) for r in rows) / len(rows)

    def p_yes(self, m: Market, now: float, spot: float | None = None) -> float:
        s = spot or self.price
        if m.touch:
            return self.fair.p_touch(now, m.end, m.lo, m.touch > 0, s)
        end = m.end - m.avg_s * 2 / 3  # an average over the last minute is worth a price 40 s before the end
        p = self.fair.p_above(now, end, m.lo, s)
        return p if math.isinf(m.hi) else max(0.0, p - self.fair.p_above(now, end, m.hi, s))

    def early(self, m: Market, now: float) -> bool:
        """Whether the fair price comes from the model for more than twelve hours; the one for later says a cent or two more or less."""
        return not m.touch and (m.end - now) / 60 > MOVE[-1]

    def exposure(self, m: Market, now: float) -> float:
        """What one Yes share gains, in dollars, when the coin rises by 1 %."""
        e = 0.002
        return (self.p_yes(m, now, self.price * (1 + e)) - self.p_yes(m, now, self.price * (1 - e))) / (2 * e) * 0.01


# -------------------------------------------------------------------- books
def side_levels(book: Book | None, side: str) -> Levels:
    """(price, size) of one side, best first."""
    return getattr(book, side) if book else []


def fetch_books(tokens: list[str], get=fetch, chunk: int = 200) -> dict[str, Book]:
    out: dict[str, Book] = {}
    for i in range(0, len(tokens), chunk):
        for b in get(f"{CLOB}/books", [{"token_id": t} for t in tokens[i:i + chunk]]):
            out[str(b.get("asset_id"))] = Book.read(b)
    return out


def undone(buys: dict, key: str) -> None:
    """One buy less in a bot's count (key -> how many, when the last one): a row ``void`` takes back a trade that could not
    have happened (docs/stops.md), a buy by the opposite sale and the other way round. Both leave one buy too many here."""
    n, at = buys.pop(key)
    if n > 1:
        buys[key] = (n - 1, at)


def fee_of(p: float, rate: float) -> float:
    return rate * p * (1.0 - p)


def dearest(fair: float, edge: float, rate: float, top: float) -> float:
    """The highest whole-cent price, up to ``top``, that is still ``edge`` under the fair price after the fee."""
    c = int(min(fair, top) * 100 + 1e-9)
    while c > 0 and fair - c / 100 - fee_of(c / 100, rate) < edge - 1e-9:
        c -= 1
    return c / 100


# --------------------------------------------------------------------- bots
@dataclass
class Position:
    market: Market
    yes: bool
    shares: float
    cost: float  # paid, fees included
    last: tuple[float, float] | None = None  # what a share would fetch and was worth at the last look with a price

    @property
    def token(self) -> str:
        return self.market.yes if self.yes else self.market.no


@dataclass
class SlowBot(Once):
    """One set of rules with its own demo balance."""

    bot_id: str
    p: dict
    cash: float = 0.0
    held: dict[str, Position] = field(default_factory=dict)  # token -> position
    traded: dict[str, tuple[int, float]] = field(default_factory=dict)  # market -> (buys so far, time of the last one)
    limits: dict[str, tuple[float, float, list[str], float, float, float]] = field(default_factory=dict)  # kind -> hours left, coins, prices, edge (by_kind)

    defaults = {
        "bankroll": 1000.0,
        "edge_min": 0.02,  # fair price minus ask minus fee, per share
        "busy_edge": 0.0,  # ... while the market is busy, or not watched for long enough to know (0: edge_min there too)
        "spread_max": 0.0,  # only while buyers and sellers are at most this far apart, in dollars (0: any)
        "coin_min": -9.0,  # what the coin's last seconds must have added to the fair price, in dollars a share:
        # -0.01 = no buy when it just fell by a cent or more (the market is right then), 0.01 = only gaps the coin just opened
        "futures": 0.0,  # move the coin's price by this share of its futures' lead (SlowFeed.lead) before working out the fair price
        "usual": 0.0,  # take this share of our usual gap to the market (last 5 minutes) out of the fair price first
        "usual_s": 0.0,  # ... of these last seconds instead, and no trade where it is not known yet
        "usual_curve": 0.0,  # 1: measure it on the normal curve in "hit" markets, where we are far off: in cents it changes with the price
        "min_price": 0.60,
        "max_price": 0.95,
        "min_hours": 24.0,  # time left
        "max_hours": 168.0,
        # other hours for some kinds of market, and if wanted other coins, another lowest price (0.5: only the side that leads),
        # highest price and edge_min: "1h:0.07:0.83:btc+eth,4h:0.13:3:btc:0.5,strikes:0.07:1.9:btc+eth:0.05:0.3:0.04"
        "by_kind": "",
        "usd": 20.0,  # per buy
        "usd_top": 0.0,  # above usd: the stake grows with the edge, usd at edge_min up to this much
        "bet_kelly": 0.0,  # above 0: a side of a market gets this part of the full Kelly stake for its gap (of all the bot owns, at most usd) ...
        "top_up": 20.0,  # ... and more whenever the gap of the moment asks for at least so many dollars more than it already holds
        "max_buys": 1.0,  # per market, counting sold ones
        "side_usd": 0.0,  # most dollars held of one side of a market (0: usd times max_buys)
        "rebuy_min": 10.0,  # minutes between two buys in one market
        "max_end_usd": 160.0,  # into one coin's markets of one day
        "all_end_usd": 0.0,  # into the markets of all coins that end together: coins that move together are one bet (0: no limit)
        "max_exposure": 2.0,  # dollars per 1 % move of a coin, over all open positions
        "grow": 0.0,  # 1: all these dollars move with its balance (they are meant for the bankroll), so it bets a fixed share and never runs dry
        "min_order": 0.0,  # 1: a small account; a buy under the exchange's smallest order (5 shares) is made that large if the cash is there
        "wait_s": 0.0,  # an offer must have been GAP_EDGE too cheap for this long: not just our price being late
        "sweep": 0.0,  # 1: buy through the book for as long as edge_min holds; 0: only at the best ask it saw
        "exit_edge": -1.0,  # sell when the bid, less the fee, is this much over the fair price (-1: hold to the end)
        "rest_buy": 0.0,  # keep a resting bid this far under the fair price on both sides, near the market's end (0: none)
        "rest_sell": -1.0,  # keep what is held on offer this much over the fair price (-1: not)
        "rest_kinds": "",  # resting orders only in these kinds of market (empty: in all of the bot's)
        "watch": 0.0,  # 1: watch its markets all the time from max_hours on (0: only near their end, or where orders rest)
        "coins": "btc,eth",
        # noon: strikes and the daily window, which end at noon; strikes: those at every full hour; hit: will it touch $K; 5m, 15m, 1h, 4h: Up/Down windows
        "kinds": "noon",
    }

    @classmethod
    def make(cls, bot_id: str, **kw) -> "SlowBot":
        p = dict(cls.defaults)
        for k, v in kw.items():
            if k not in p:
                raise ValueError(f"{bot_id}: unknown parameter {k!r} (known: {', '.join(p)})")
            p[k] = str(v) if isinstance(p[k], str) else float(v)
        bot = cls(bot_id, p, cash=p["bankroll"])
        for x in filter(None, p["by_kind"].split(",")):
            kind, lo, hi, *more = x.split(":")
            prices = [float(v) for v in more[1:]] + [p["min_price"], p["max_price"], p["edge_min"]][len(more[1:]):]
            bot.limits[kind] = (float(lo), float(hi), more[0].split("+") if more else p["coins"].split(","), *prices)
            if not set(bot.coins(kind)) <= set(p["coins"].split(",")):
                raise ValueError(f"{bot_id}: by_kind names a coin that is not in coins")
        return bot

    def hours(self, kind: str) -> tuple[float, float]:
        """How much time may be left, at least and at most."""
        return self.limits[kind][:2] if kind in self.limits else (self.p["min_hours"], self.p["max_hours"])

    def coins(self, kind: str) -> list[str]:
        return self.limits[kind][2] if kind in self.limits else self.p["coins"].split(",")

    def prices(self, kind: str) -> tuple[float, float, float]:
        """The lowest and the highest price it buys at, and by how much that has to be under the fair price."""
        return self.limits[kind][3:] if kind in self.limits else (self.p["min_price"], self.p["max_price"], self.p["edge_min"])

    def follows(self, m: Market, now: float) -> bool:
        """Whether this bot needs the market's prices now."""
        return m.yes in self.held or m.no in self.held or self.trades(m) and m.end - now <= self.hours(m.kind)[1] * 3600

    def trades(self, m: Market) -> bool:
        return m.kind in self.p["kinds"].split(",") and m.coin in self.coins(m.kind)

    def sized(self, name: str) -> float:
        """A setting in dollars; with ``grow`` in step with the balance (cash and what the open shares cost)."""
        if not self.p["grow"]:
            return self.p[name]
        return self.p[name] * max(self.cash + sum(x.cost for x in self.held.values()), 0.0) / self.p["bankroll"]

    def stake(self, edge: float, least: float | None = None) -> float:
        """Dollars for a buy with this edge (``least``: the smallest it buys with, edge_min unless by_kind says otherwise)."""
        usd, top = self.sized("usd"), self.sized("usd_top")
        return min(usd * max(edge / (least or self.p["edge_min"]), 1.0), top) if top > usd else usd

    def missing(self, o: dict) -> float:
        """With ``bet_kelly``: the dollars that the gap of this offer asks for beyond what the side already holds, 0 if that is
        too little to buy. A market is only ever bought on one side."""
        m, cost = o["market"], o["fair"] - o["edge"]  # what a share costs, fee included
        mine, other = (m.yes, m.no) if o["yes"] else (m.no, m.yes)
        if other in self.held:
            return 0.0
        owns = self.cash + sum(x.cost for x in self.held.values())
        have = self.held[mine].cost if mine in self.held else 0.0
        usd = min(self.p["usd"], self.p["bet_kelly"] * owns * o["edge"] / max(1.0 - cost, 0.01)) - have
        return usd if usd >= max(self.p["top_up"] if have else 0.0, MIN_SHARES * o["ask"]) else 0.0

    @property
    def looks_back(self) -> tuple[float, bool]:
        """How it measures the usual gap: over how many seconds, and whether on the normal curve in "hit" markets."""
        return self.p["usual_s"] or USUAL_S, bool(self.p["usual_curve"])

    def own(self, fair: dict[str, float], usual: dict[tuple[float, bool], dict[str, float]]) -> dict[str, float]:
        """The fair prices this bot goes by, less its share of the usual gaps (``usual``: by how they are measured, by market)."""
        share, gaps = self.p["usual"], usual.get(self.looks_back, {})
        if not share:
            return fair
        return {k: min(max(f - share * gaps.get(k, 0.0), 0.001), 0.999) for k, f in fair.items() if k in gaps or not self.p["usual_s"]}

    def side_room(self, token: str) -> float:
        """Dollars that may still be put into this side of a market."""
        most = self.sized("side_usd") or self.sized("usd") * self.p["max_buys"]
        return most - (self.held[token].cost if token in self.held else 0.0)

    def exposure(self, coin: str, now: float, spots: dict[str, Spot]) -> float:
        return sum((1 if x.yes else -1) * x.shares * spots[coin].exposure(x.market, now)
                   for x in self.held.values() if x.market.coin == coin and x.market.end > now)

    def by_end(self) -> dict[tuple[str, float], float]:
        """Dollars in the markets of one coin and one end."""
        out: dict[tuple[str, float], float] = {}
        for x in self.held.values():
            key = (x.market.coin, x.market.end)
            out[key] = out.get(key, 0.0) + x.cost
        return out

    def end_room(self, m: Market, spent: dict[tuple[str, float], float]) -> float:
        """How many more dollars may go into the markets that end with this one, by what ``by_end`` says is in them."""
        room, most = self.sized("max_end_usd") - spent.get((m.coin, m.end), 0.0), self.sized("all_end_usd")
        return min(room, most - sum(v for (_, end), v in spent.items() if end == m.end)) if most else room

    @property
    def rests(self) -> bool:
        return self.p["rest_buy"] > 0 or self.p["rest_sell"] > -1

    def rests_in(self, kind: str) -> bool:
        return self.rests and kind in (self.p["rest_kinds"] or self.p["kinds"]).split(",")

    def quotes(self, now: float, markets: dict[str, Market], books: dict[str, Book], fair: dict[str, float],
               move) -> dict[str, dict[tuple[bool, bool], tuple[float, float]]]:
        """Where its resting orders should lie: market -> (Yes, buy) -> price, shares. ``move``: a market's dollars per 1 % move."""
        p, out = self.p, {}
        cents = lambda x: math.floor(x * 100 + 1e-6) / 100
        if p["rest_buy"] > 0:
            net, spent = {c: 0.0 for c in p["coins"].split(",")}, self.by_end()
            for x in self.held.values():
                net[x.market.coin] = net.get(x.market.coin, 0.0) + move(x.market) * (1 if x.yes else -1) * x.shares
            for m in markets.values():
                soonest, latest = self.hours(m.kind)
                if not self.trades(m) or m.slug not in fair or not self.rests_in(m.kind) or not soonest <= (m.end - now) / 3600 <= latest:
                    continue
                for yes in (True, False):
                    tok = m.yes if yes else m.no
                    price = cents((fair[m.slug] if yes else 1.0 - fair[m.slug]) - p["rest_buy"])
                    asks = side_levels(books.get(tok), "asks")
                    if asks:
                        price = min(price, cents(asks[0][0] - 0.01))  # it must rest, not take
                    if not REST_PRICES[0] <= price <= REST_PRICES[1]:
                        continue
                    usd = min(self.sized("usd"), self.side_room(tok), self.end_room(m, spent), self.cash)
                    after = net[m.coin] + move(m) * (1 if yes else -1) * usd / price
                    if abs(after) <= self.sized("max_exposure") or abs(after) < abs(net[m.coin]):
                        out.setdefault(m.slug, {})[yes, True] = (price, usd / price)
        if p["rest_sell"] > -1:
            for tok, x in self.held.items():
                if x.market.slug not in markets or x.market.slug not in fair or not self.rests_in(x.market.kind):
                    continue
                price = -cents(-(fair[x.market.slug] if x.yes else 1.0 - fair[x.market.slug]) - p["rest_sell"])
                bids = side_levels(books.get(tok), "bids")
                if bids:
                    price = max(price, -cents(-bids[0][0] - 0.01))
                if price <= 0.99:
                    out.setdefault(x.market.slug, {})[x.yes, False] = (price, x.shares)
        return out

    def wants(self, now: float, markets: dict[str, Market], books: dict[str, Book], spots: dict[str, Spot],
              fair: dict[str, float], since: dict[tuple[str, bool], float], trades: dict[str, int] | None = None,
              coin=lambda m: None) -> list[dict]:
        """The orders of this look, best edge first, within every limit.

        ``since``: how long each cheap offer has been there; ``trades``: each market's trades lately, if known;
        ``coin``: what the coin's last seconds did to a market's fair price of Yes, None if not known."""
        p, found = self.p, []
        coins = set(p["coins"].split(","))
        for m in markets.values():
            left = (m.end - now) / 3600
            n, last = self.traded.get(m.slug, (0, -math.inf))
            soonest, latest = self.hours(m.kind)
            if not self.trades(m) or m.slug not in fair or not soonest <= left <= latest:
                continue
            if n >= p["max_buys"] or now - last < p["rebuy_min"] * 60:
                continue
            lowest, highest, least = self.prices(m.kind)
            need = max(least, p["busy_edge"] if (trades or {}).get(m.slug, math.inf) > BUSY_TRADES else 0.0)
            for yes in (True, False):
                asks = self.left(m, yes, True, side_levels(books.get(m.yes if yes else m.no), "asks"))
                if not asks:
                    continue
                ask = asks[0][0]
                f = fair[m.slug] if yes else 1.0 - fair[m.slug]
                edge = f - ask - fee_of(ask, m.fee_rate)
                if now - since.get((m.slug, yes), now) < p["wait_s"]:
                    continue
                if edge >= need and lowest <= ask <= highest:
                    bids = side_levels(books.get(m.yes if yes else m.no), "bids") if p["spread_max"] else []
                    if p["spread_max"] and (not bids or ask - bids[0][0] > p["spread_max"] + 1e-9):
                        continue
                    if p["coin_min"] > -1 and ((d := coin(m)) is None or (d if yes else -d) < p["coin_min"]):
                        continue
                    limit = max(ask, dearest(f, need, m.fee_rate, highest)) if p["sweep"] else ask
                    if sum(n for price, n in asks if price <= limit + 1e-9) < MIN_SHARES:
                        continue  # crumbs are left lying
                    found.append({"market": m, "yes": yes, "ask": ask, "limit": limit, "fair": f, "edge": edge, "least": least, "left_h": left})
        found.sort(key=lambda o: -o["edge"])
        out, cash, by_end = [], self.cash, self.by_end()
        net = {c: self.exposure(c, now, spots) for c in coins}
        for o in found:
            m, usd = o["market"], self.stake(o["edge"], o["least"])
            if self.p["bet_kelly"]:
                usd = min(self.missing(o), self.end_room(m, by_end), cash)
                if usd < MIN_SHARES * o["ask"]:
                    continue
            elif self.p["side_usd"]:
                usd = min(usd, self.side_room(m.yes if o["yes"] else m.no))
                if usd < MIN_SHARES * o["ask"]:
                    continue
            if self.p["min_order"]:
                usd = max(usd, math.ceil(100 * MIN_SHARES * o["limit"] * 1.001) / 100)
            if any(q["market"].slug == m.slug for q in out) or cash < usd or usd > self.end_room(m, by_end):
                continue
            d = spots[m.coin].exposure(m, now) * (1 if o["yes"] else -1) * usd / o["ask"]
            after = net[m.coin] + d
            if abs(after) > self.sized("max_exposure") and abs(after) >= abs(net[m.coin]):
                continue
            net[m.coin], cash = after, cash - usd
            by_end[m.coin, m.end] = by_end.get((m.coin, m.end), 0.0) + usd
            out.append({**o, "usd": usd, "exposure": d, "exposure_after": after})
        return out

    def exits(self, now: float, books: dict[str, Book], fair: dict[str, float]) -> list[dict]:
        if self.p["exit_edge"] <= -1:
            return []
        out = []
        for x in self.held.values():
            bids = self.left(x.market, x.yes, False, side_levels(books.get(x.token), "bids"))
            if x.market.end - now < 60 or x.market.slug not in fair or x.shares < MIN_SHARES:
                continue
            if not bids or bids[0][1] < MIN_SHARES:  # nobody, or only a crumb of an order
                continue
            bid = bids[0][0]
            f = fair[x.market.slug] if x.yes else 1.0 - fair[x.market.slug]
            edge = bid - fee_of(bid, x.market.fee_rate) - f
            if edge >= self.p["exit_edge"]:
                out.append({"position": x, "bid": bid, "fair": f, "edge": edge})
        return out


# ------------------------------------------------------------------ service
class SlowPaper:
    def __init__(self, out: Path, bots: list[SlowBot], delay_s: float = 1.0, get=fetch, results=fetch_results,
                 clock=time.time, sleep=time.sleep, feed: SlowFeed | None = None, look_s: float = FEED_EVERY_S,
                 guard: GuardFile = GuardFile(None)) -> None:
        self.bots, self.feed, self.look_s, self.guard = {b.bot_id: b for b in bots}, feed, look_s, guard
        self.delay_s, self.get, self.results, self.clock, self.sleep = delay_s, get, results, clock, sleep
        self.markets: dict[str, Market] = {}
        self.next_discover = self.next_windows = self.next_settle = self.next_early = self.next_marks = 0.0
        self.fair: dict[str, float] = {}  # market -> its fair price at the last look
        self.gaps: dict[tuple[str, bool], dict] = {}  # offers well under the fair price: (market, Yes) -> its log row so far
        self.cheap: list[dict] = []  # the same rows until their last look, AFTER_GAP_S after the start
        self.bought: list[dict] = []  # buys whose fair price is still to be logged some seconds later
        self.tape: list[str] = []  # lines of books-<day>.jsonl.gz not written yet
        self.next_tape = self.next_write = 0.0
        self.desk = Desk(delay_s)
        # coin, kind -> from how many hours before its end on a market is watched all the time
        self.watch_h = {(c, k): max([NEAR_H] + [b.hours(k)[1] for b in bots if (b.rests_in(k) or b.p["watch"])
                                                and k in b.p["kinds"].split(",") and c in b.coins(k)])
                        for c in COINS for k in ("noon", "strikes", "hit", *SHORT)}
        self.priced: dict[str, tuple[float, float]] = {}  # market -> when worked out, its fair price
        self.moves: dict[str, tuple[float, float]] = {}  # market -> when worked out, its dollars per 1 % move
        # market, how far to look back, early price model -> time, our fair price less the middle of the book
        self.past: dict[tuple[str, float, bool, bool], deque[tuple[float, float]]] = {}
        self.deals: dict[str, tuple[float, deque[int]]] = {}  # market -> since when its trades are counted, exchange ms of the last ones
        self.ticks: dict[str, deque[tuple[float, float]]] = {}  # coin -> time, price of the last looks
        self.leads: dict[str, float] = {}  # coin -> how far its futures are ahead of its price (natural logarithm)
        self.n, self.out = 0, out
        path = out / "telemetry.jsonl"
        self.restore(path)
        coins = {c for b in bots for c in b.p["coins"].split(",")} | {x.market.coin for b in bots for x in b.held.values()}
        self.spots: dict[str, Spot] = {c: Spot(c, get) for c in COINS if c in coins}
        self.sink = JsonlSink(path)
        start = int(clock() * 1000)
        for b in bots:
            self.write({"type": "bot_run", "bot_id": b.bot_id, "strategy": "V-slow-value", "params": b.p, "start": start})

    def write(self, row: dict) -> None:
        self.sink.write({"mode": "paper-live", "ts": int(self.clock() * 1000), **row})
        self.sink.flush()

    def restore(self, path: Path) -> None:
        """Positions and cash from the rows of earlier runs."""
        if not path.exists():
            return
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue  # the last line of a killed process
                if r["type"] == "fill":  # also of a bot that was taken out: a number is used once
                    self.n = max(self.n, int(r["trade_id"].rsplit("-", 1)[-1]))
                b = self.bots.get(r.get("bot_id"))
                if b is None:
                    continue
                if r["type"] == "fill":
                    m = Market(**r["market_info"])
                    m.hi = math.inf if m.hi is None else m.hi  # JSON has no infinity
                    self._book(b, m, r["asset"] == m.yes, r["side"] == "BUY", r["size_u"] / 1e6, r["price_u"] / 1e6,
                               float(r["fee"]), r["ts"] / 1000, r["liquidity"] == "maker")
                    if r.get("source") == "void":
                        undone(b.traded, m.slug)
                elif r["type"] == "settlement":
                    b.cash += float(r["payout"])
                    b.held.pop(r["asset"], None)
                elif r["type"] == "correction":
                    b.cash += r["usd"]

    def _book(self, b: SlowBot, m: Market, yes: bool, buy: bool, shares: float, price: float, fee: float, at: float,
              rested: bool = False) -> None:
        tok = m.yes if yes else m.no
        x = b.held.get(tok)
        if buy:
            b.cash -= shares * price + fee
            if rested:
                b.had.setdefault(tok, {})  # somebody sold to us: that was none of the offers
            else:
                b.traded[m.slug] = (b.traded.get(m.slug, (0, 0.0))[0] + 1, at)
            if x is None:
                x = b.held[tok] = Position(m, yes, 0.0, 0.0)
            x.shares, x.cost = x.shares + shares, x.cost + shares * price + fee
        else:
            b.cash += shares * price - fee
            if x is not None:
                x.cost *= max(0.0, 1 - shares / x.shares) if x.shares else 0.0
                x.shares -= shares
                if x.shares < 0.01:
                    del b.held[tok]

    def _fill(self, b: SlowBot, m: Market, yes: bool, buy: bool, book: Book | None, limit: float, usd: float = 0.0,
              shares: float = 0.0, **why) -> None:
        """Fill or kill what the new book offers at the limit or better, level by level."""
        got = paid = 0.0
        levels = b.left(m, yes, buy, side_levels(book, "asks" if buy else "bids"))
        for level, size in levels:
            if (level > limit + 1e-9) if buy else (level < limit - 1e-9):
                break
            take = min(size, (usd - paid) / level if buy else shares - got)
            if take <= 1e-9:
                break
            got, paid = got + take, paid + take * level
        price = paid / got if got else limit
        got = math.floor(got * 100 + 1e-6) / 100
        info = {"bot_id": b.bot_id, "asset": m.yes if yes else m.no, "market": m.condition, "slug": m.slug,
                "side": "BUY" if buy else "SELL", "limit": limit, **why}
        if got < MIN_SHARES:
            self.write({"type": "missed", **info, "offered": round(got, 2)})
            return
        b.take(m, yes, buy, levels, got)
        self._filled(b, m, yes, buy, got, price, round(fee_of(price, m.fee_rate) * got, 5), "taker", "book", info)

    def _filled(self, b: SlowBot, m: Market, yes: bool, buy: bool, got: float, price: float, fee: float, liquidity: str,
                source: str, info: dict) -> None:
        self.n += 1
        self._book(b, m, yes, buy, got, price, fee, self.clock(), liquidity == "maker")
        if buy and m.end - self.clock() <= self.watch_h[m.coin, m.kind] * 3600:
            self.bought.append({"trade_id": f"s-{self.n}", "bot_id": b.bot_id, "slug": m.slug, "yes": yes, "at": self.clock(),
                                "paid": round(price + fee / got, 4), "fair": []})
        self.write({"type": "fill", "trade_id": f"s-{self.n}", "order_id": f"slow-{self.n}", **info,
                    "liquidity": liquidity, "price_u": round(price * 1e6), "size_u": round(got * 1e6), "source": source,
                    "fee": str(fee), "fee_equivalent": "0", "market_info": m.__dict__, "cash": round(b.cash, 2)})

    def usual(self, now: float, live: dict[str, Market], books: dict[str, Book],
              fair: dict[str, float], closed: bool = False) -> dict[tuple[float, bool], dict[str, float]]:
        """How far our fair price of Yes has been over the middle of the book lately: how it is measured -> market -> gap.
        While nobody can trade (``closed``) the books stand still, and the gap says nothing."""
        out: dict[tuple[float, bool], dict[str, float]] = {b.looks_back: {} for b in self.bots.values() if b.p["usual"]}
        for (length, curve), known in out.items():
            for k, m in live.items():
                bend = curve and m.touch != 0
                past = self.past.setdefault((k, length, bend, self.spots[m.coin].early(m, now)), deque())
                book = books.get(m.yes)
                if not closed and (not past or now - past[-1][0] >= length / USUAL_LOOKS) and book and book.bids and book.asks:
                    bid, ask = book.bids[0][0], book.asks[0][0]
                    if ask - bid <= USUAL_WIDE + 1e-9:
                        mid = (bid + ask) / 2
                        past.append((now, on_curve(fair[k]) - on_curve(mid) if bend else fair[k] - mid))
                while past and past[0][0] < now - length:
                    past.popleft()
                gaps = [g for at, g in past if at <= now - USUAL_SKIP_S]
                if len(gaps) >= USUAL_LEAST:
                    gap = sum(gaps) / len(gaps)
                    known[k] = fair[k] - NORMAL.cdf(on_curve(fair[k]) - gap) if bend else gap
        return out

    def count(self, live: dict[str, Market], prints: list[Print], now: float) -> dict[str, int]:
        """How many trades each market had in the last BUSY_S seconds, if it was watched that long (or is busy already)."""
        where = {t: k for k, m in live.items() for t in (m.yes, m.no)}
        self.deals = {k: v for k, v in self.deals.items() if k in self.markets}
        for k in live:
            self.deals.setdefault(k, (now, deque()))
        for _, ms, token, _, _ in prints:
            if token in where:
                times = self.deals[where[token]][1]
                if not times or abs(ms - times[-1]) > SAME_MS:  # one order's fills, and their twins on the other token, count once
                    times.append(ms)
        out = {}
        for k, (start, times) in self.deals.items():
            while times and times[0] < (now - BUSY_S) * 1000:
                times.popleft()
            if now - start >= BUSY_S or len(times) > BUSY_TRADES:
                out[k] = len(times)
        return out

    def ahead(self, now: float, live: dict[str, Market], fair: dict[str, float], share: float) -> dict[str, float]:
        """The fair prices with each coin's price moved by this share of its futures' lead, in markets near their end."""
        moved = {c: s.price * math.exp(share * lead) for c, s in self.spots.items() if abs(lead := self.leads.get(c, 0.0)) >= LEAD_MIN}
        if not share or not moved:
            return fair
        return {k: self.spots[m.coin].p_yes(m, now, moved[m.coin]) if m.coin in moved and 0 < m.end - now <= NEAR_H * 3600 else fair[k]
                for k, m in live.items()}

    def lead_bp(self, coin: str) -> float:
        """How far the coin's futures are ahead of its price, in hundredths of a percent, for the logs."""
        return round(1e4 * self.leads.get(coin, 0.0), 2)

    def coin_move(self, m: Market, now: float) -> float | None:
        """What the coin's last COIN_S seconds did to the fair price of Yes; None if its price then is not known."""
        old = next((p for at, p in reversed(self.ticks.get(m.coin, ())) if at <= now - COIN_S), None)
        return None if old is None or m.end <= now else self.spots[m.coin].p_yes(m, now) - self.spots[m.coin].p_yes(m, now, old)

    def tend(self, now: float, live: dict[str, Market], books: dict[str, Book], fair: dict[str, float],
             own, prints: list[Print]) -> None:
        """The resting orders: what hit them since the last look, and where they go now (``own``: the fair prices a bot goes by)."""
        def levels(slug: str, yes: bool, buy: bool) -> Levels:
            return side_levels(books.get(live[slug].yes if yes else live[slug].no), "bids" if buy else "asks")

        def offered(bot_id: str, slug: str, yes: bool, buy: bool) -> Levels:  # what an order of this bot can still trade with
            return self.bots[bot_id].left(live[slug], yes, buy, levels(slug, yes, not buy))

        there = lambda slug, yes, buy, price: sum(size for p, size in levels(slug, yes, buy) if abs(p - price) < 1e-6)
        self.desk.keep(live)
        hits = self.desk.traded(prints, {t: (k, t == m.yes) for k, m in live.items() for t in (m.yes, m.no)}, there)
        mine = {b.bot_id: own(b) for b in self.bots.values() if b.rests}
        goes_by = lambda bot_id, slug: mine[bot_id].get(slug, fair[slug])  # not known yet: the plain fair price
        for k in live:
            hits += self.desk.passed(now, k, lambda bot_id: goes_by(bot_id, k), lambda yes, buy: next(iter(levels(k, yes, buy)), None),
                                     lambda bot_id, yes, buy: next(iter(offered(bot_id, k, yes, buy)), None), there)
        for h in hits:
            if h.cause == "crossed":
                self.bots[h.bot_id].take(live[h.slug], h.yes, h.buy, offered(h.bot_id, h.slug, h.yes, h.buy), h.shares)
            self._rested(h, live[h.slug], goes_by(h.bot_id, h.slug))

        def move(m: Market) -> float:
            at, value = self.moves.get(m.slug, (0.0, 0.0))
            if now - at > MOVE_S:
                at, value = self.moves[m.slug] = now, self.spots[m.coin].exposure(m, now) if m.end > now else 0.0
            return value

        for b in self.bots.values():
            if b.rests:
                want = b.quotes(now, live, books, mine[b.bot_id], move)
                for k in live:
                    if k in want or k in self.desk.orders:
                        self.desk.place(now, b.bot_id, k, want.get(k, {}), b.p["rebuy_min"] * 60)

    def _rested(self, h: Hit, m: Market, fair: float) -> None:
        """Book a fill of a resting order."""
        b, tok = self.bots[h.bot_id], m.yes if h.yes else m.no
        shares = min(h.shares, max(b.cash, 0.0) / h.price if h.buy else b.held[tok].shares if tok in b.held else 0.0)
        if shares >= 0.01:
            f = fair if h.yes else 1.0 - fair
            self._filled(b, m, h.yes, h.buy, shares, h.price, 0.0, "maker", h.cause,
                         {"bot_id": b.bot_id, "asset": tok, "market": m.condition, "slug": m.slug, "side": "BUY" if h.buy else "SELL",
                          "limit": h.price, "fair": round(f, 4), "edge": round((f - h.price) * (1 if h.buy else -1), 4),
                          "left_h": round((m.end - self.clock()) / 3600, 2), "spot": self.spots[m.coin].price})

    def settle(self, now: float) -> None:
        early = now >= self.next_early
        self.next_early = now + EARLY_S if early else self.next_early
        due = sorted({t for b in self.bots.values() for t, x in b.held.items()
                      if now > x.market.end + SETTLE_AFTER_S or early and x.market.touch})
        if not due:
            return
        got = self.results(due)
        for b in self.bots.values():
            for tok in [t for t in b.held if t in got]:
                market, won, _ = got[tok]
                x = b.held.pop(tok)
                b.cash += x.shares if won else 0.0
                self.write({"type": "settlement", "bot_id": b.bot_id, "asset": tok, "market": market, "slug": x.market.slug,
                            "winner": won, "payout": str(round(x.shares, 6) if won else 0.0), "cost": round(x.cost, 4)})

    def find(self, now: float) -> None:
        """New markets: those of the days ahead every half hour, the short ones at every quarter of an hour (5m: every five minutes)."""
        if now >= self.next_discover:
            found = discover(self.get, any("hit" in b.p["kinds"].split(",") for b in self.bots.values()))
            for c, s in self.spots.items():
                m = daily_window(c, now, s, self.get)
                if m is not None:
                    found[m.slug] = m
            found.update((k, m) for k, m in self.markets.items() if m.kind not in ("noon", "hit") and m.end > now)
            self.markets, self.next_discover = found, now + DISCOVER_S
            self.moves.clear()
            self.priced.clear()
            self.past = {key: x for key, x in self.past.items() if key[0] in found}
        if now >= self.next_windows:
            every = 300 if any("5m" in b.p["kinds"].split(",") for b in self.bots.values()) else 900
            self.next_windows = now // every * every + every + 5
            have = {(m.coin, m.kind, m.end) for m in self.markets.values()}
            for c, k in sorted({(c, k) for b in self.bots.values() for k in b.p["kinds"].split(",") if k not in ("noon", "hit")
                                for c in b.coins(k)}):
                step = 3600 if k == "strikes" else SHORT[k]
                end = window_start(now, step) + step
                for end in (end, end + step) if k == "strikes" else (end,):  # the next hour's strikes are listed by now
                    if (c, k, end) in have:
                        continue
                    got = hour_strikes(c, end, self.get) if k == "strikes" else [short_window(c, k, now, self.spots[c], self.get)]
                    self.markets.update((m.slug, m) for m in got if m is not None)
                    if not any(got):
                        self.next_windows = now + 60  # not listed yet

    def followed(self, now: float, near: bool = False) -> dict[str, Market]:
        """The markets some bot needs now (``near``: of those that end within NEAR_H hours, or earlier with resting orders, and
        are not decided yet)."""
        held = {x.market.slug for b in self.bots.values() for x in b.held.values()} if near else set()
        latest = lambda m: self.watch_h[m.coin, m.kind] * 3600 if near else math.inf
        odds = lambda m: NEAR_FAIR if m.end - now <= NEAR_H * 3600 else FAR_FAIR
        return {k: m for k, m in self.markets.items()
                if 60 < m.end - now < latest(m) and any(b.follows(m, now) for b in self.bots.values())
                and (not near or k in held or odds(m) <= self.fair.get(k, 0.5) <= 1 - odds(m))}

    def look(self, near: bool = False) -> None:
        """One round: prices, books, decisions, fills. ``near``: only the markets that end within NEAR_H hours.
        While nobody can trade it only watches: no orders, and none of ours in the book. Before a stop the bots only sell."""
        now, why = self.clock(), self.guard.why()
        closed = bool(why)
        if not near:
            self.find(now)
        live = self.followed(now, near)
        coins = [c for c in self.spots if not near or any(m.coin == c for m in live.values())]
        watched = bool(near and self.feed and self.feed.alive())
        if watched:
            books = {t: b for m in live.values() for t in (m.yes, m.no) if (b := self.feed.book(t))}
            live = {k: m for k, m in live.items() if m.yes in books and m.no in books}
            for c in coins:
                self.spots[c].price = self.feed.price(c)
        else:
            with ThreadPoolExecutor(4) as pool:
                list(pool.map(lambda c: self.spots[c].update(now), coins))
            books = fetch_books([t for m in live.values() for t in (m.yes, m.no)], self.get)
        now = self.clock()
        for b in self.bots.values():
            b.watch(books)
        self.leads = {c: self.feed.lead(c, self.spots[c].price) for c in coins} if self.feed and self.feed.alive() else {}
        for c in coins:
            ticks = self.ticks.setdefault(c, deque())
            ticks.append((now, self.spots[c].price))
            while ticks[0][0] < now - COIN_S - COIN_SLACK_S:
                ticks.popleft()
        fair = {}
        for k, m in live.items():
            at, f = self.priced.get(k, (0.0, 0.0))
            if self.spots[m.coin].fair.ready and (not near or m.end - now <= NEAR_H * 3600 or now - at >= FAR_FAIR_S):
                at, f = self.priced[k] = now, self.spots[m.coin].p_yes(m, now)
            if at:
                fair[k] = f
        live = {k: m for k, m in live.items() if k in fair}
        ahead = {share: self.ahead(now, live, fair, share) for share in {b.p["futures"] for b in self.bots.values()}}
        own = lambda b: b.own(ahead[b.p["futures"]], usual)
        self.fair = {**self.fair, **fair} if near else fair
        if self.feed and not near:
            self.feed.follow({t for m in self.followed(now, near=True).values() for t in (m.yes, m.no)})
        self.watch_gaps(now, {} if closed else live, books, fair)
        if now >= self.next_marks and not near:
            self.next_marks = now + MARKS_S
            self.marks(now, live, books, fair)
        self.look_back(now)
        if near and now >= self.next_tape:
            self.next_tape = now + TAPE_S
            self.keep_books(now, live, books, fair)
        usual, trades, moved = self.usual(now, live, books, fair, closed), {}, {}
        if watched:
            prints = self.feed.new_prints()
            trades = self.count(live, prints, now)
            if closed:
                self.desk.clear()
            elif any(b.rests for b in self.bots.values()):
                self.tend(now, live, books, fair, own, prints)
        elif near:  # blind: no resting orders, and nobody knows how busy a market is
            self.desk.clear()
            self.deals.clear()

        def coin(m: Market) -> float | None:
            if m.slug not in moved:
                moved[m.slug] = self.coin_move(m, now)
            return moved[m.slug]

        since = {k: g["from"] for k, g in self.gaps.items()}
        bots = self.bots.values()
        todo = [(b, o) for b in bots for o in b.wants(now, live, books, self.spots, own(b), since, trades, coin)] if not closed else []
        out = [(b, o) for b in bots for o in b.exits(now, books, own(b))] if not closed or why in STILL_OPEN else []
        if todo or out:
            self.sleep(self.delay_s)
            toks = {(o["market"].yes if o["yes"] else o["market"].no) for _, o in todo} | {o["position"].token for _, o in out}
            books = fetch_books(sorted(toks), self.get)  # asked for, also with a feed: what the exchange itself says now
            for b, o in todo:
                m = o["market"]
                d = coin(m)
                self._fill(b, m, o["yes"], True, books.get(m.yes if o["yes"] else m.no), o["limit"], usd=o["usd"],
                           trades=trades.get(m.slug), coin_moved=None if d is None else round(d if o["yes"] else -d, 4),
                           fair=round(o["fair"], 4), edge=round(o["edge"], 4), left_h=round(o["left_h"], 2),
                           spot=self.spots[m.coin].price, lead=self.lead_bp(m.coin), exposure=round(o["exposure"], 3),
                           exposure_after=round(o["exposure_after"], 3))
            for b, o in out:
                x = o["position"]
                self._fill(b, x.market, x.yes, False, books.get(x.token), o["bid"], shares=x.shares, fair=round(o["fair"], 4),
                           edge=round(o["edge"], 4), spot=self.spots[x.market.coin].price, lead=self.lead_bp(x.market.coin))
        if now >= self.next_settle:
            self.next_settle = now + 60
            self.settle(now)

    def look_back(self, now: float) -> None:
        """What bought shares were worth LATER_S seconds after the buy: a price that was only late shows at once."""
        for x in self.bought:
            f = self.fair.get(x["slug"])
            if f is not None and now - x["at"] >= LATER_S[len(x["fair"])]:
                x["fair"].append(round(f if x["yes"] else 1.0 - f, 4))
        for x in [x for x in self.bought if len(x["fair"]) == len(LATER_S) or now - x["at"] > 120]:
            self.bought.remove(x)
            self.write({"type": "later", **x, "at": round(x["at"], 1), "after_s": LATER_S})

    def watch_gaps(self, now: float, live: dict[str, Market], books: dict[str, Book], fair: dict[str, float]) -> None:
        """One row for each offer well under the fair price near a market's end, with what became of it: written some minutes later."""
        seen = set()
        for k, m in live.items():
            if m.end - now > NEAR_H * 3600:
                continue
            for yes in (True, False):
                asks = side_levels(books.get(m.yes if yes else m.no), "asks")
                f = fair[k] if yes else 1.0 - fair[k]
                if not asks or not GAP_PRICES[0] <= asks[0][0] <= GAP_PRICES[1]:
                    continue
                ask, edge = asks[0][0], f - asks[0][0] - fee_of(asks[0][0], m.fee_rate)
                if edge < GAP_EDGE:
                    continue
                seen.add((k, yes))
                top = dearest(f, GAP_EDGE, m.fee_rate, GAP_PRICES[1])
                usd = sum(p * size for p, size in asks if p <= top + 1e-9)
                if (k, yes) not in self.gaps:
                    g = {"slug": k, "yes": yes, "from": round(now, 1), "ask": ask, "fair": round(f, 4),
                         "left_h": round((m.end - now) / 3600, 3), "usd": round(usd, 2), "edge": round(edge, 4),
                         "lead": self.lead_bp(m.coin), "edge_top": 0.0, "usd_top": 0.0, "looks": 0, "lasted": None, "after": [],
                         "token": m.yes if yes else m.no}
                    self.gaps[k, yes] = g
                    self.cheap.append(g)
                g = self.gaps[k, yes]
                g["edge_top"], g["usd_top"] = max(g["edge_top"], round(edge, 4)), max(g["usd_top"], round(usd, 2))
                g["looks"] += 1
        for key in [x for x in self.gaps if x not in seen]:
            g = self.gaps.pop(key)
            g["lasted"] = round(now - g["from"], 1)
        top_of = lambda tok, side: next(iter(side_levels(books.get(tok), side)), (None,))[0]
        for g in self.cheap:
            f = self.fair.get(g["slug"])
            if f is not None and len(g["after"]) < len(AFTER_GAP_S) and now - g["from"] >= AFTER_GAP_S[len(g["after"])]:
                g["after"].append([round(f if g["yes"] else 1.0 - f, 4), top_of(g["token"], "bids"), top_of(g["token"], "asks")])
        for g in [g for g in self.cheap if g["lasted"] is not None
                  and (len(g["after"]) == len(AFTER_GAP_S) or now - g["from"] > AFTER_GAP_S[-1] + 60)]:
            self.cheap.remove(g)
            self.write({"type": "gap", **{k: v for k, v in g.items() if k != "token"}, "after_s": AFTER_GAP_S})

    def keep_books(self, now: float, live: dict[str, Market], books: dict[str, Book], fair: dict[str, float]) -> None:
        """Our fair price, the best bid and the best offer (price, dollars) of every market near its end: a tape to test rules on.

        ``books-<day>.jsonl.gz``: [time, {coin: price}, {market: [fair price of Yes, bid, dollars, ask, dollars]},
        {coin: how far its futures are ahead, in hundredths of a percent}]."""
        row = {}
        for k, m in live.items():
            if m.end - now > NEAR_H * 3600 and now % TAPE_FAR_S >= TAPE_S:
                continue
            book = books.get(m.yes)
            row[k] = [round(fair[k], 4)] + [x for side in ("bids", "asks") for p, size in (side_levels(book, side) or [(None, 0)])[:1]
                                            for x in (p, round((p or 0) * size, 1))]
        self.tape.append(json.dumps([round(now, 2), {c: s.price for c, s in self.spots.items()}, row, {c: self.lead_bp(c) for c in self.leads}],
                                    separators=(",", ":")))
        if now >= self.next_write:
            self.next_write = now + TAPE_WRITE_S
            with open(self.out / f"books-{time.strftime('%Y%m%d', time.gmtime(now))}.jsonl.gz", "ab") as f:
                f.write(gzip.compress(("\n".join(self.tape) + "\n").encode()))  # one complete piece at a time: safe to stop at any moment
            self.tape.clear()

    def marks(self, now: float, live: dict[str, Market], books: dict[str, Book], fair: dict[str, float]) -> None:
        """Every market's fair price, bid and ask, and what each bot's open shares are worth."""
        top = lambda tok, side: next(iter(side_levels(books.get(tok), side)), (None,))[0]
        self.write({"type": "marks", "spot": {c: s.price for c, s in self.spots.items()},
                    "markets": {k: [round(fair[k], 4), top(m.yes, "bids"), top(m.yes, "asks")] for k, m in live.items()}})
        for b in self.bots.values():
            value = fairly = 0.0
            for x in b.held.values():
                f, bid = fair.get(x.market.slug), top(x.token, "bids")
                if f is not None:
                    at_fair = f if x.yes else 1 - f
                    x.last = (at_fair if bid is None else bid, at_fair)
                # between a market's end and its result there is no price: the last one stays, or the chart would fall to what was paid
                a_share, at_fair = x.last or (x.cost / x.shares,) * 2
                value += x.shares * a_share
                fairly += x.shares * at_fair
            self.write({"type": "open_value", "bot_id": b.bot_id, "value": round(value, 2), "fair": round(fairly, 2),
                        "cost": round(sum(x.cost for x in b.held.values()), 2), "cash": round(b.cash, 2),
                        "exposure": {c: round(b.exposure(c, now, self.spots), 2) for c in self.spots},
                        **({"order_changes": self.desk.changes.get(b.bot_id, 0)} if b.rests else {})})

    def status(self) -> str:
        now = self.clock()
        return " | ".join(f"{b.bot_id} cash {b.cash:.0f}, {len(b.held)} open, exposure " + " ".join(
            f"{c} {b.exposure(c, now, self.spots):+.1f}" for c in self.spots) for b in self.bots.values())

    def run(self, every_s: float = 30.0) -> None:
        next_status, wait = 0.0, every_s
        while True:
            t0 = self.clock()
            try:
                self.look()
                wait = every_s
                if t0 >= next_status:
                    next_status = t0 + 900
                    log.info("%d markets | %s", len(self.markets), self.status())
                while self.followed(self.clock(), near=True):
                    pause = self.look_s if self.feed and self.feed.alive() else NEAR_EVERY_S
                    if self.clock() + pause >= t0 + every_s:
                        break
                    self.sleep(pause)
                    self.look(near=True)
            except OSError as e:  # network trouble: try again, slower
                wait = min(2 * wait, 300.0)
                log.warning("%s: %s; next look in %.0f s", type(e).__name__, str(e)[:200], wait)
            except Exception:  # an odd answer must not stop the bots for good
                wait = min(2 * wait, 300.0)
                log.exception("next look in %.0f s", wait)
            self.sleep(max(1.0, wait - (self.clock() - t0)))


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Paper bots for slow crypto markets")
    ap.add_argument("--bot", action="append", required=True, help="bot id")
    ap.add_argument("--param", action="append", default=[], help="bot parameter: id.key=value")
    ap.add_argument("--out", default="data/paper-slow")
    ap.add_argument("--every", type=float, default=30.0, help="seconds between looks")
    ap.add_argument("--delay", type=float, default=1.0, help="seconds between a decision and its fill")
    ap.add_argument("--look", type=float, default=FEED_EVERY_S, help="seconds between looks at the markets watched live")
    ap.add_argument("--no-feed", action="store_true", help="ask for books and prices instead of watching them live")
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
    sp = SlowPaper(Path(args.out), [SlowBot.make(b, **k) for b, k in kw.items()], args.delay, look_s=args.look, guard=GuardFile(args.exchange))
    if not args.no_feed:
        sp.feed = SlowFeed({c: s.symbol for c, s in sp.spots.items()}, Path(args.out)).start()
    sp.run(args.every)


__all__ = ["Market", "SlowBot", "SlowPaper", "Spot", "discover", "main", "parse_market"]
