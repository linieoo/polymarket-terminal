"""Paper bots that do what the experts do: wallets that keep winning in questions which take days, not seconds.

    polysim-experts-record --out data/paper-experts --open
    polysim-experts --out data/paper-experts --every 15 --bot e1 --param e1.due_max_d=30

Polymarket publishes every trade with the wallet behind it. ``polysim-experts-record`` keeps for every wallet what it won in
questions that are over (a timer runs it every few hours). ``polysim-experts`` reads all new buys as they come in. When one of
the wallets with a good record buys something, the bots buy the same, if it is still offered at about the expert's price.

Numbers and the tests behind them: docs/experts.md. Paper fills: decided on one book, filled ``delay_s`` later on a newly
fetched one, never dearer than the limit. One process, one telemetry file that continues over restarts.
"""

from __future__ import annotations

import argparse
import gzip
import json
import logging
import math
import sqlite3
import time
from bisect import bisect_left
from collections import defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode

from .desk import Desk, Holding, Order, affordable, read_args
from .official import fetch_results
from .slow import GAMMA, MIN_SHARES, fee_of, fetch, fetch_books, side_levels
from .slowfeed import Book
from .taken import Once, first_price

HOUR, DAY = 3600.0, 86400.0
TRADES = "https://data-api.polymarket.com/v2/trades"
SMALLEST_USD = 20.0  # smaller buys are not followed
LOW, HIGH = 0.03, 0.95  # ... nor are prices outside of this
SETTLE_S, VALUES_S, VIEWS_S, EXPERTS_S, EXITS_S = 1200.0, 600.0, 300.0, 1800.0, 60.0

# The kinds of questions, by Polymarket's tags; the first that fits. Everything that races (sport, coins, weather) is left out.
KINDS = {
    "charts": {"billboard", "spotify", "music", "charts", "streaming", "grammys"},
    "tv": {"netflix", "tv", "television", "youtube", "mrbeast", "tiktok", "podcast", "reality-tv"},
    "films": {"movies", "box-office", "rotten-tomatoes", "oscars"},
    "tweets": {"tweets-markets"},
    "mentions": {"mentions", "mention-markets"},
    "rankings": {"ai-rankings", "app-store", "ai", "openai", "tech", "big-tech", "steam", "video-games"},
    "polls": {"approvals", "polls"},
    "economy": {"economy", "economic-indicators", "inflation", "gas", "shipping", "fed", "global-rates", "economic-policy", "finance", "business", "earnings", "ipos"},
    "elections": {"elections"},
    "world": {"geopolitics", "world", "middle-east", "ukraine"},
    "politics": {"politics", "trump", "legal"},
    "culture": {"pop-culture", "culture", "celebrities", "awards"},
}
SEARCHED = sorted(set().union(*KINDS.values()) - {"grammys", "reality-tv", "oscars", "polls"} | {"science", "space", "health", "elon-musk"})
RACES = {"sports", "esports", "games", "soccer", "nba", "nfl", "mlb", "nhl", "tennis", "golf", "ufc", "boxing", "f1", "cricket", "chess", "basketball", "football",
         "hockey", "crypto-prices", "up-or-down", "daily-temperature", "weather", "hit-price", "stocks", "multi-strikes", "commodities", "forex"}
VOLUME = (2_000, 400_000)  # the record is made of questions with so many dollars traded
UNKNOWN_END = 4102444800.0  # 2100: some questions have no date

log = logging.getLogger("polysim.experts")


# ---------------------------------------------------------------- questions
@dataclass
class Question:
    """One market of Polymarket. Its two answers are called yes and no here, whatever their names are."""

    slug: str
    condition: str
    event: str
    kind: str
    name: str
    end: float
    yes: str
    no: str
    fee_rate: float
    volume: float  # dollars traded in its event when we asked


def at(iso: str | None) -> float:
    """Gamma writes 2026-12-27T15:00:00Z and 2026-12-27 15:00:00.5+00."""
    return datetime.fromisoformat(iso.replace(" ", "T").replace("Z", "+00")).timestamp() if iso else UNKNOWN_END


def listed(v) -> list:
    """Gamma packs some lists into a text."""
    return json.loads(v) if isinstance(v, str) else v or []


def kind_of(e: dict) -> str | None:
    """The kind of an event, None when it is none of ours."""
    tags = {t.get("slug") if isinstance(t, dict) else t for t in e.get("tags") or []}
    if tags & RACES or not tags.intersection(SEARCHED):
        return None
    return next((k for k, v in KINDS.items() if tags & v), "other")


def rate_of(m: dict) -> float:
    return float((m.get("feeSchedule") or {}).get("rate") or 0.0) if m.get("feesEnabled") else 0.0


def read_event(e: dict) -> list[Question]:
    """The open markets of a Gamma event, none when it is none of ours."""
    kind, out = kind_of(e), []
    for m in e.get("markets") or [] if kind else ():
        ids = listed(m.get("clobTokenIds"))
        if not m.get("closed") and len(ids) == 2:
            out.append(Question(m.get("slug", ""), m.get("conditionId", ""), e["slug"], kind, m.get("groupItemTitle") or m.get("question") or "", at(e.get("endDate")),
                                str(ids[0]), str(ids[1]), rate_of(m), float(e.get("volume") or 0)))
    return out


# ------------------------------------------------------------------- trades
def wallet_of(x: dict) -> int:
    """The first twelve hex digits of the address."""
    return int(x["proxy_wallet"][2:14], 16)


def pages(get, n: int, **query) -> Iterator[list[dict]]:
    """Up to ``n`` pages of 1,000 trades, newest first."""
    cursor = {}
    for _ in range(n):
        r = get(f"{TRADES}?{urlencode({**query, 'limit': 1000, **cursor})}")
        yield r["data"] or []
        page = r.get("pagination") or {}
        if not page.get("has_more") or not page.get("next_cursor"):
            return
        cursor = {"cursor": page["next_cursor"]}


@dataclass(slots=True)
class Trade:
    """What a taker did in one market, told as a buy: who sells Yes at 40c goes for No at 60c."""

    market: str
    side: int  # 0: the first answer
    price: float
    shares: float
    at: int
    wallet: int
    bought: bool  # False: it was a sale of the other side


def read_trades(rows: Iterable[dict], tokens: dict[str, tuple[str, int]]) -> list[Trade]:
    """``tokens``: token -> its market, which answer it is."""
    out = []
    for x in rows:
        if x.get("token_id") in tokens:
            market, side = tokens[x["token_id"]]
            buy, p = x["side"] == "BUY", float(x["price"])
            out.append(Trade(market, side if buy else 1 - side, p if buy else 1 - p, float(x["size"]), int(x["timestamp"]), wallet_of(x), buy))
    return out


# --------------------------------------------------------------- the record
WAIT_S, WINDOW_S, WORSE = 300, DAY, 0.03  # who follows: buys five minutes to a day after, at most 3c dearer
STAKE_USD, STAKE_SHARES = 20.0, 200.0


def results(trades: list[Trade], markets: dict[str, tuple[float, float]]) -> dict[int, list[float | None]]:
    """What every wallet made of an event that is over: its profit; its profit had it put $20 on every side it bought; the profit
    of somebody who bought the same later. ``markets``: market -> what the first answer paid (1 or 0), fee rate."""
    trades = sorted((t for t in trades if t.market in markets and 0.001 <= t.price <= 0.999 and t.shares * t.price > 0.01), key=lambda t: t.at)
    out: dict[int, list[float | None]] = {}
    sides: dict[tuple[str, int], list[Trade]] = defaultdict(list)
    first: dict[tuple[str, int, int], Trade] = {}

    def gain(t: Trade) -> float:  # a share's
        won, rate = markets[t.market]
        return (won if t.side == 0 else 1 - won) - t.price - fee_of(t.price, max(rate, 0.01))

    def staked(t: Trade) -> float:
        return min(STAKE_USD / t.price, STAKE_SHARES) * gain(t)

    for t in trades:
        out.setdefault(t.wallet, [0.0, None, None])[0] += t.shares * gain(t)
        sides[t.market, t.side].append(t)
        if t.bought and t.shares * t.price >= SMALLEST_USD and LOW <= t.price <= HIGH:
            first.setdefault((t.market, t.side, t.wallet), t)
    for (market, side, wallet), t in first.items():
        mine, others = out[wallet], sides[market, side]
        mine[1] = (mine[1] or 0.0) + staked(t)
        for x in others[bisect_left(others, t.at + WAIT_S, key=lambda x: x.at):]:
            if x.at >= t.at + WINDOW_S:
                break
            if x.wallet != wallet and LOW <= x.price <= min(t.price + WORSE + 1e-6, HIGH):
                mine[2] = (mine[2] or 0.0) + staked(x)
                break
    return out


def mark(n: float, total: float, squares: float, least: float) -> float:
    """How surely a wallet wins: the t value of its results in ``n`` questions, between -2 and 4, 0 for fewer than three."""
    if n < 3:
        return 0.0
    mean = total / n
    return min(max(mean / math.sqrt(max(squares / n - mean * mean, least)) * math.sqrt(n), -2.0), 4.0)


class Record:
    """An SQLite file with the sums each wallet's marks are made of, and the events they come from."""

    def __init__(self, path: Path) -> None:
        self.db = sqlite3.connect(path, timeout=60)
        self.db.execute("CREATE TABLE IF NOT EXISTS event (id INTEGER PRIMARY KEY, closed REAL)")
        self.db.execute("CREATE TABLE IF NOT EXISTS wallet (id INTEGER PRIMARY KEY, n INTEGER, own REAL, own2 REAL, staked_n INTEGER, staked REAL, staked2 REAL,"
                        " later_n INTEGER, later REAL, later2 REAL)")

    def add(self, event: int, closed: float, rows: dict[int, list[float | None]]) -> None:
        with self.db:
            self.db.execute("INSERT INTO event VALUES (?, ?)", (event, closed))
            names = ("n", "own", "own2", "staked_n", "staked", "staked2", "later_n", "later", "later2")
            self.db.executemany(f"INSERT INTO wallet VALUES (?{', ?' * 9}) ON CONFLICT (id) DO UPDATE SET {', '.join(f'{c} = {c} + excluded.{c}' for c in names)}",
                                [(w, *(v for x in r for v in ((0, 0.0, 0.0) if x is None else (1, x, x * x)))) for w, r in rows.items()])

    def events(self) -> set[int]:
        return {x for x, in self.db.execute("SELECT id FROM event")}

    def experts(self, skill: float, least: float) -> dict[int, tuple[float, int]]:
        """wallet -> its skill, the mean of its three marks, and its number of finished questions."""
        out = {}
        for w, n, a, aa, m, b, bb, k, c, cc in self.db.execute("SELECT * FROM wallet WHERE n >= ?", (least,)):
            s = (mark(n, a, aa, 1e-6) + mark(m, b, bb, 1.0) + mark(k, c, cc, 1.0)) / 3
            if s >= skill:
                out[w] = (round(s, 3), n)
        return out


def finished(e: dict) -> dict[str, tuple[float, float]]:
    """market -> what its first answer paid, fee rate; markets without a clear result are left out."""
    out = {}
    for m in e.get("markets") or []:
        pays = [float(x) for x in listed(m.get("outcomePrices"))]
        if m.get("closed") and len(listed(m.get("clobTokenIds"))) == 2 and sorted(pays) == [0.0, 1.0]:
            out[m["conditionId"]] = (pays[0], rate_of(m))
    return out


def tokens_of(e: dict) -> dict[str, tuple[str, int]]:
    return {str(t): (m["conditionId"], i) for m in e.get("markets") or [] for i, t in enumerate(listed(m.get("clobTokenIds"))) if m.get("conditionId")}


def search(get, since: float | None = None) -> Iterator[tuple[int, dict]]:
    """Our events one by one: those that were closed after ``since``, or the open ones. They are large, so none is kept.
    Page by page with a cursor: ``offset`` ends at 2,000 (error 422), and three days of finance hold more events than that."""
    seen = set()
    for tag in SEARCHED:
        q = {"tag_slug": tag, "limit": 100, **({"closed": "true", "order": "closedTime", "ascending": "false"} if since else {"closed": "false", "order": "id", "ascending": "true"})}
        for _ in range(200):
            page = get(f"{GAMMA}/events/keyset?{urlencode(q)}")
            rows, q["after_cursor"] = page.get("events") or [], page.get("next_cursor")
            last = not rows or not q["after_cursor"] or since and min(at(e.get("closedTime")) for e in rows) < since
            while rows:
                e = rows.pop()
                if int(e["id"]) not in seen and kind_of(e) and (not since or at(e.get("closedTime")) >= since):
                    seen.add(int(e["id"]))
                    yield int(e["id"]), e
            if last:
                break


def record(out: Path, days: float = 3.0, open_too: bool = False, get=fetch, clock=time.time, sleep=time.sleep) -> None:
    """Add the events that were closed in the last ``days`` to the record. ``open_too``: also look for what the experts have bought
    so far in the open ones, once before the bots start or after they stood still for long."""
    def slowly(url: str, body=None):
        sleep(0.15)
        for wait in (5, 15, 45):
            try:
                return get(url, body)
            except (OSError, ValueError) as e:
                log.warning("%s: %s %s", url[:120], type(e).__name__, str(e)[:120])
                sleep(wait)
        return get(url, body)

    out.mkdir(parents=True, exist_ok=True)
    r, n = Record(out / "record.db"), 0
    known = r.events()
    for i, e in search(slowly, clock() - days * DAY):
        if i not in known and VOLUME[0] <= float(e.get("volume") or 0) <= VOLUME[1] and (markets := finished(e)):
            rows = [x for page in pages(slowly, 12, event_id=i) for x in page]
            r.add(i, at(e.get("closedTime")), results(read_trades(rows, tokens_of(e)), markets))
            n += 1
    experts = r.experts(1.0, 5)
    log.info("%d new events, %d in all; %d wallets with skill 1 or more", n, len(known) + n, len(experts))
    if open_too:
        path = out / "signals.jsonl"
        heard, n = Signals(path), 0
        before = heard.count
        for i, e in search(slowly):
            if (questions := read_event(e)) and questions[0].volume >= VOLUME[0]:
                rows = [x for page in pages(slowly, 5, event_id=i, side="BUY", filter_type="CASH", filter_amount=SMALLEST_USD) for x in page]
                heard.add(reversed(rows), experts, questions)
                n += 1
                if n % 200 == 0:
                    log.info("%d open events so far, %d buys of experts there", n, heard.count)
        log.info("%d open events, %d buys of experts there, %d of them new", n, heard.count, heard.count - before)


def record_main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="What every wallet won in questions that are over")
    ap.add_argument("--out", default="data/paper-experts")
    ap.add_argument("--days", type=float, default=3.0, help="look at the events that were closed in the last days")
    ap.add_argument("--open", action="store_true", help="also collect the experts' buys in all open events")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    record(Path(args.out), args.days, args.open)


# ----------------------------------------------------------------- signals
@dataclass(slots=True)
class Signal:
    """An expert's first buy of one side of a market."""

    wallet: int
    price: float
    usd: float
    at: float
    skill: float
    n: int  # finished questions it is known from


class Signals:
    """What the experts have bought in the open markets, kept in a file."""

    def __init__(self, path: Path, now: float = 0.0) -> None:
        self.path, self.count = path, 0
        self.of: dict[str, list[Signal]] = {}  # token -> its buyers
        self.where: dict[str, tuple[Question, bool]] = {}  # token -> its market, whether it is the yes
        if path.exists():
            with open(path, encoding="utf-8") as fh:
                for line in fh:
                    try:
                        r = json.loads(line)
                    except ValueError:
                        continue  # the last line of a killed process
                    self._keep(Question(**r["question"]), r["yes"], Signal(*r["signal"]))
        self.forget(now)

    def _keep(self, q: Question, yes: bool, s: Signal) -> bool:
        token = q.yes if yes else q.no
        if any(x.wallet == s.wallet for x in self.of.get(token, ())):
            return False
        self.where |= {q.yes: (q, True), q.no: (q, False)}
        self.of.setdefault(token, []).append(s)
        self.count += 1
        return True

    def add(self, rows: Iterable[dict], experts: dict[int, tuple[float, int]], questions: list[Question]) -> list[tuple[Question, bool, Signal]]:
        """The new signals among these buys, oldest first."""
        tokens, new = {t: (q, yes) for q in questions for t, yes in ((q.yes, True), (q.no, False))}, []
        for x in rows:
            price, w = float(x["price"]), wallet_of(x)
            if w in experts and x["token_id"] in tokens and x["side"] == "BUY" and LOW <= price <= HIGH and price * float(x["size"]) >= SMALLEST_USD:
                (q, yes), (skill, n) = tokens[x["token_id"]], experts[w]
                s = Signal(w, round(price, 4), round(price * float(x["size"]), 2), float(x["timestamp"]), skill, n)
                if self._keep(q, yes, s):
                    new.append((q, yes, s))
        if new:
            with open(self.path, "a", encoding="utf-8") as fh:
                for q, yes, s in new:
                    fh.write(json.dumps({"yes": yes, "signal": [s.wallet, s.price, s.usd, s.at, s.skill, s.n], "question": asdict(q)}, separators=(",", ":")) + "\n")
        return new

    def forget(self, now: float) -> None:
        """Drop the markets that are long over."""
        for t in [t for t, (q, _) in self.where.items() if q.end + 10 * DAY < now and max((s.at for s in self.of.get(q.yes, []) + self.of.get(q.no, [])), default=0.0) + 10 * DAY < now]:
            self.count -= len(self.of.pop(t, ()))
            del self.where[t]


class Feed:
    """All buys of $20 and more on Polymarket as they come in. The list is up to 20 seconds old."""

    def __init__(self, get=fetch, since: float = 0.0, most: int = 40) -> None:
        self.get, self.last, self.most = get, since, most
        self.seen: dict[tuple, float] = {}

    def new(self, late_s: float = 120.0) -> list[dict]:
        """Oldest first. Goes back page by page until it meets what it has seen, on the first call to ``since`` or ``most`` pages."""
        found = {}
        for rows in pages(self.get, self.most if self.last else 1, side="BUY", filter_type="CASH", filter_amount=SMALLEST_USD):
            for x in rows:
                key = (x["transaction_hash"], x["token_id"], x["proxy_wallet"], x["size"])
                if key not in self.seen and x["timestamp"] >= self.last - late_s:
                    found[key] = x
            if not rows or rows[-1]["timestamp"] < self.last - late_s:
                break
        if found:
            self.last = max(self.last, max(x["timestamp"] for x in found.values()))
            self.seen = {k: t for k, t in self.seen.items() if t >= self.last - 2 * late_s} | {k: x["timestamp"] for k, x in found.items()}
        return sorted(found.values(), key=lambda x: x["timestamp"])


# --------------------------------------------------------------------- bots
@dataclass
class ExpertBot(Once):
    """One set of rules with its own demo balance."""

    bot_id: str
    p: dict
    cash: float = 0.0
    held: dict[str, Holding] = field(default_factory=dict)  # token -> holding
    buys: dict[str, tuple[int, float]] = field(default_factory=dict)  # token -> buys so far, time of the last one (kept by Desk)

    defaults = {
        "bankroll": 1000.0,
        "kinds": "",  # only these kinds of questions (empty: all)
        "skill": 2.0,  # it follows wallets whose skill is at least this ...
        "least": 10.0,  # ... from at least so many finished questions
        "worse": 0.03,  # it pays at most this much more than the expert did
        "fallen": 0.10,  # not when it costs this much less than the expert paid: then the news has changed (1: any price)
        "window_h": 24.0,  # so many hours after the expert's buy
        "against": 0.0,  # not when more than so many experts have bought the other side
        "cost_min": LOW,  # prices it buys at
        "cost_max": HIGH,
        "due_max_d": 0.0,  # only questions that end within so many days (0: all)
        "volume_min": 0.0,  # only events with so many dollars traded
        "volume_max": float(VOLUME[1]),
        "usd": 20.0,  # at most this much on one side of one market, in as many pieces as it takes
        "max_shares": 200.0,  # ... and at most so many shares: long shots would be thousands
        "event_usd": 100.0,  # at most this much in one event
        "sell_h": 0.0,  # sell so many hours after the buy (0: hold to the end) ...
        "spread": 0.03,  # ... once bid and offer are no further apart than this
        "gain": 0.0,  # sell as soon as the bid less the fee is this much over the price paid (0: don't)
    }

    @classmethod
    def make(cls, bot_id: str, **kw) -> "ExpertBot":
        if unknown := set(kw) - set(cls.defaults):
            raise ValueError(f"{bot_id}: unknown {', '.join(sorted(unknown))} (known: {', '.join(cls.defaults)})")
        p = {k: type(v)(kw.get(k, v)) for k, v in cls.defaults.items()}
        if odd := set(p["kinds"].split(",")) - {"", "other", *KINDS}:
            raise ValueError(f"{bot_id}: unknown kinds {', '.join(sorted(odd))} (known: {', '.join(KINDS)}, other)")
        return cls(bot_id, p, cash=p["bankroll"])

    def trusts(self, s: Signal) -> bool:
        return s.skill >= self.p["skill"] and s.n >= self.p["least"]

    def follows(self, now: float, token: str, signals: Signals) -> list[Signal]:
        """The experts' buys of this token that it would still copy."""
        p, (q, yes) = self.p, signals.where[token]
        if p["kinds"] and q.kind not in p["kinds"].split(",") or not p["volume_min"] <= q.volume <= p["volume_max"] or 0 < p["due_max_d"] * DAY < q.end - now:
            return []
        since = now - p["window_h"] * HOUR if token not in self.buys or token in self.held else max(now - p["window_h"] * HOUR, self.buys[token][1])  # sold: only a newer one
        good = [s for s in signals.of.get(token, ()) if s.at > since and self.trusts(s)]
        return good if good and sum(map(self.trusts, signals.of.get(q.no if yes else q.yes, ()))) <= p["against"] else []

    def wants(self, now: float, tokens: list[str], signals: Signals, books: dict[str, Book]) -> list[Order]:
        p, out, spent = self.p, [], defaultdict(float)
        for x in self.held.values():
            spent[x.bucket.event] += x.cost
        for token in tokens:
            if not (good := self.follows(now, token, signals)):
                continue
            there = side_levels(books.get(token), "asks")
            if not there or there[0][0] < p["cost_min"] - 1e-9:
                continue  # offered for next to nothing: lost by now, whatever stands behind that offer
            if not (good := [s for s in good if there[0][0] > s.price - p["fallen"] - 1e-9]):
                continue
            q, yes = signals.where[token]
            best = max(good, key=lambda s: s.price)
            offers = [(price, size) for price, size in self.left(q, yes, True, there) if p["cost_min"] <= price <= min(best.price + p["worse"], p["cost_max"]) + 1e-9]
            if not offers:
                continue
            x, cost = self.held.get(token) or Holding(q, yes), offers[0][0] + fee_of(offers[0][0], q.fee_rate)
            usd = min(p["usd"] - x.cost, (p["max_shares"] - x.shares) * cost, p["event_usd"] - spent[q.event])
            if usd >= MIN_SHARES * cost:
                spent[q.event] += usd
                out.append(Order(q, yes, True, offers[-1][0], usd=usd, why={"edge": best.price + p["worse"] - offers[0][0], "ask": offers[0][0], "expert": best.price, "wallet": best.wallet,
                                                                            "skill": best.skill, "experts": len(good), "age_h": (now - best.at) / HOUR, "due_h": (q.end - now) / HOUR,
                                                                            "offered_usd": sum(price * size for price, size in offers)}))
        return affordable(out, self.cash)

    def exits(self, now: float, books: dict[str, Book]) -> list[Order]:
        p, out = self.p, []
        for token, x in self.held.items():
            bids, asks = (side_levels(books.get(token), side) for side in ("bids", "asks"))
            bid = first_price(self.left(x.bucket, x.yes, False, bids), MIN_SHARES)
            if x.shares < MIN_SHARES or bid is None:
                continue
            paid, held_h = x.cost / x.shares, (now - x.since) / HOUR
            up = bid - fee_of(bid, x.bucket.fee_rate) - paid
            if 0 < p["gain"] <= up + 1e-9 or 0 < p["sell_h"] <= held_h and asks and asks[0][0] - bid <= p["spread"] + 1e-9:
                out.append(Order(x.bucket, x.yes, False, bid, shares=x.shares, why={"up": up, "held_h": held_h}))
        return out

    @property
    def sells(self) -> bool:
        return self.p["gain"] > 0 or self.p["sell_h"] > 0


# ------------------------------------------------------------------ service
class ExpertPaper(Desk):
    market, strategy, name, letter = Question, "E-experts", "experts", "e"

    def __init__(self, out: Path, bots: list[ExpertBot], delay_s: float = 1.0, get=fetch, results=fetch_results, clock=time.time, sleep=time.sleep) -> None:
        self.out = out
        self.signals = Signals(out / "signals.jsonl", clock())
        newest = max((s.at for x in self.signals.of.values() for s in x), default=0.0)
        self.feed = Feed(get, newest)
        self.experts: dict[int, tuple[float, int]] = {}
        self.events: dict[str, tuple[float, list[Question]]] = {}  # event -> when we asked for it, its open markets
        self.next_experts = self.next_settle = self.next_values = self.next_views = self.next_exits = 0.0
        super().__init__(out, bots, delay_s, get, results, clock, sleep)
        self.skill, self.least = (min(b.p[k] for b in bots) for k in ("skill", "least"))
        self.window_s = max(b.p["window_h"] for b in bots) * HOUR

    def listen(self, now: float) -> None:
        """New buys of experts."""
        if now >= self.next_experts:
            self.next_experts = now + EXPERTS_S
            self.experts = Record(self.out / "record.db").experts(min(self.skill, 1.0), min(self.least, 5))
            self.signals.forget(now)
            self.events = {k: v for k, v in self.events.items() if now - v[0] < DAY}
        by_event = defaultdict(list)
        for x in self.feed.new():
            if x.get("event_slug") and wallet_of(x) in self.experts:
                by_event[x["event_slug"]].append(x)
        ask = [k for k in by_event if k not in self.events or self.events[k][1] and now - self.events[k][0] > HOUR]
        for i in range(0, len(ask), 20):
            got = {e["slug"]: read_event(e) for e in self.get(f"{GAMMA}/events?{urlencode([('slug', k) for k in ask[i:i + 20]])}")}
            self.events |= {k: (now, got.get(k, [])) for k in ask[i:i + 20]}
        for k, rows in by_event.items():
            for q, yes, s in self.signals.add(rows, self.experts, self.events[k][1]):
                log.info("expert %012x (skill %.1f, %d questions) bought %s of %s, %s at %.3f for $%.0f", s.wallet, s.skill, s.n, "yes" if yes else "no", q.event, q.name[:40], s.price, s.usd)

    def look(self) -> None:
        """One round: new buys of experts, the books they concern, every bot's decisions, fills."""
        now = self.clock()
        self.listen(now)
        exits_due, values_due, views_due = now >= self.next_exits, now >= self.next_values, now >= self.next_views
        recent = [t for t, x in self.signals.of.items() if any(now - s.at < self.window_s for s in x)]
        fresh = recent if views_due else [t for t in recent if any(b.follows(now, t, self.signals) for b in self.bots.values())]
        held = {t for b in self.bots.values() if values_due or exits_due and b.sells for t in b.held}
        books = fetch_books(sorted(held | set(fresh)), self.get)
        now, todo = self.clock(), []
        for b in self.bots.values():
            todo += [(b, o) for o in b.wants(now, fresh, self.signals, books)]
            if exits_due and b.sells:
                todo += [(b, o) for o in b.exits(now, books)]
        self.trade(todo, books)
        if exits_due:
            self.next_exits = now + EXITS_S
        if views_due:  # for later tests: what could be had after each signal
            self.next_views = now + VIEWS_S
            top = lambda t, side: next(iter(side_levels(books.get(t), side)), None)
            with gzip.open(self.out / f"views-{datetime.fromtimestamp(now, timezone.utc):%Y%m%d}.jsonl.gz", "at") as f:
                f.write(json.dumps({"ts": round(now), "tops": {t: [top(t, "bids"), top(t, "asks")] for t in fresh}}, separators=(",", ":")) + "\n")
        if values_due:
            self.next_values = now + VALUES_S
            self.values()
        if now >= self.next_settle:
            self.next_settle = now + SETTLE_S
            self.settle(lambda q: True)  # many are decided long before their date

    def status(self) -> str:
        now = self.clock()
        ages = [now - s.at for x in self.signals.of.values() for s in x]
        return f"{len(self.experts)} experts, their buys in open markets: {len(ages)}, last day {sum(a < DAY for a in ages)}, last hour {sum(a < HOUR for a in ages)}"


def main(argv: list[str] | None = None) -> None:
    args, bots = read_args(argv, "Paper bots that buy what wallets with a good record buy", "data/paper-experts", ExpertBot.make)
    ExpertPaper(Path(args.out), bots).run(args.every, args.exchange)


__all__ = ["ExpertBot", "ExpertPaper", "Feed", "Question", "Record", "Signals", "main", "mark", "read_event", "record", "record_main", "results"]
