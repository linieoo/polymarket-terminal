"""What the paper services for events with many ranges share (tweets.py, temps.py, twins.py, experts.py): orders filled on a newly
fetched book, holdings and cash that live in one telemetry file and survive restarts, results, and the loop around it all."""

from __future__ import annotations

import argparse
import json
import logging
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .official import fetch_results
from .slow import MIN_SHARES, fee_of, fetch, fetch_books, side_levels
from .slowfeed import Book
from .telemetry import JsonlSink

log = logging.getLogger("polysim.desk")


@dataclass
class Holding:
    bucket: object  # the market, a yes/no question with slug, condition, yes, no (tokens) and fee_rate
    yes: bool
    shares: float = 0.0
    cost: float = 0.0  # paid, fees included
    bid: float | None = None  # at the last look
    since: float = 0.0  # first buy


@dataclass
class Order:
    bucket: object
    yes: bool
    buy: bool
    limit: float
    usd: float = 0.0  # for a buy, fee included
    shares: float = 0.0  # for a sale
    why: dict = field(default_factory=dict)

    @property
    def token(self) -> str:
        return self.bucket.yes if self.yes else self.bucket.no


@dataclass
class Once:
    """A bot that buys each real offer only once: a paper trade leaves the offer where it is, so it has to remember what it took."""

    had: dict[str, dict[float, float]] = field(default_factory=dict, kw_only=True)  # token -> price -> shares it has bought of what is offered there

    def offers(self, token: str, book: Book | None) -> list[tuple[float, float]]:
        """What it can still buy, (price, shares), best first."""
        there = side_levels(book, "asks")
        if token not in self.had and token not in self.held:
            return there
        sizes = dict(there)
        self.had.setdefault(token, sizes)  # held, but nothing noted: the program was restarted, so all of it may be ours already
        had = self.had[token] = {price: min(n, sizes[price]) for price, n in self.had[token].items() if price in sizes}
        return [(price, size - had.get(price, 0.0)) for price, size in there if size - had.get(price, 0.0) > 0.01]

    def bought(self, token: str, offers: list[tuple[float, float]], shares: float) -> None:
        """Remember which of the ``offers`` these shares came from."""
        had = self.had.setdefault(token, {})
        for price, size in offers:
            had[price] = had.get(price, 0.0) + min(size, max(shares, 0.0))
            shares -= size


def first_price(levels: list[tuple[float, float]], shares: float) -> float | None:
    """The price down to which the ``levels`` (best first) take so many shares: the best one is often a crumb."""
    for price, size in levels:
        shares -= size
        if shares <= 1e-9:
            return price
    return None


def affordable(orders: list[Order], usd: float) -> list[Order]:
    """The orders with the largest edge that ``usd`` pays for."""
    out = []
    for o in sorted(orders, key=lambda o: -o.why["edge"]):
        if o.usd <= usd:
            out.append(o)
            usd -= o.usd
    return out


class Desk:
    """The paper account of all bots of one service. A bot has bot_id, p (its settings), cash, held (token -> Holding) and buys
    (token -> how many so far, time of the last one). What to do when is up to ``look`` of the service."""

    market: type  # the dataclass of one market
    strategy = name = letter = ""  # e.g. T-tweets, tweets, t

    def __init__(self, out: Path, bots: list, delay_s: float = 1.0, get=fetch, results=fetch_results, clock=time.time, sleep=time.sleep) -> None:
        self.bots = {b.bot_id: b for b in bots}
        self.delay_s, self.get, self.results, self.clock, self.sleep = delay_s, get, results, clock, sleep
        self.n = 0
        path = out / "telemetry.jsonl"
        self.restore(path)
        self.sink = JsonlSink(path)
        start = int(clock() * 1000)  # the same for all: the dashboard takes bots with an older start for stopped
        for b in bots:
            self.write({"type": "bot_run", "bot_id": b.bot_id, "strategy": self.strategy, "params": b.p, "start": start})

    def look(self) -> None:
        raise NotImplementedError

    def status(self) -> str:
        return ""

    def write(self, row: dict) -> None:
        self.sink.write({"mode": "paper-live", "ts": int(self.clock() * 1000), **row})
        self.sink.flush()

    def restore(self, path: Path) -> None:
        """Holdings and cash from the rows of earlier runs."""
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
                if b and r["type"] == "fill":
                    bucket = self.market(**r["market_info"])
                    self._book(b, bucket, r["asset"] == bucket.yes, r["side"] == "BUY", r["size_u"] / 1e6, r["price_u"] / 1e6, float(r["fee"]), r["ts"] / 1000)
                elif b and r["type"] == "settlement":
                    b.cash += float(r["payout"])
                    b.held.pop(r["asset"], None)

    def _book(self, b, bucket, yes: bool, buy: bool, shares: float, price: float, fee: float, at: float) -> None:
        token = bucket.yes if yes else bucket.no
        if buy:
            x = b.held.setdefault(token, Holding(bucket, yes, since=at))
            b.cash -= shares * price + fee
            b.buys[token] = (b.buys.get(token, (0, 0.0))[0] + 1, at)
            x.shares, x.cost = x.shares + shares, x.cost + shares * price + fee
        else:
            b.cash += shares * price - fee
            x = b.held[token]
            x.cost *= max(0.0, 1 - shares / x.shares)
            x.shares -= shares
            if x.shares < 0.01:
                del b.held[token]

    @staticmethod
    def levels(b, o: Order, book: Book | None) -> list[tuple[float, float]]:
        """What there is for this order at its limit or better, best first."""
        all_ = b.offers(o.token, book) if o.buy and isinstance(b, Once) else side_levels(book, "asks" if o.buy else "bids")
        return [(price, size) for price, size in all_ if ((price <= o.limit + 1e-9) if o.buy else (price >= o.limit - 1e-9))]

    def _fill(self, b, o: Order, book: Book | None) -> None:
        """What the new book offers at the limit or better, level by level; at least MIN_SHARES or nothing."""
        bucket, got, paid, fee, usd = o.bucket, 0.0, 0.0, 0.0, min(o.usd, b.cash)
        levels = self.levels(b, o, book)
        for price, size in levels:
            each = fee_of(price, bucket.fee_rate)
            take = min(size, (usd - paid - fee) / (price + each) if o.buy else o.shares - got)
            if take <= 1e-9:
                break
            got, paid, fee = got + take, paid + take * price, fee + take * each
        info = {"bot_id": b.bot_id, "asset": o.token, "market": bucket.condition, "slug": bucket.slug, "side": "BUY" if o.buy else "SELL",
                "limit": o.limit, **{k: round(v, 4) for k, v in o.why.items()}}
        if got < MIN_SHARES:
            self.write({"type": "missed", **info, "offered": round(got, 2)})
            return
        self.n += 1
        price, fee = paid / got, round(fee, 5)
        if o.buy and isinstance(b, Once):
            b.bought(o.token, levels, got)
        self._book(b, bucket, o.yes, o.buy, got, price, fee, self.clock())
        self.write({"type": "fill", "trade_id": f"{self.letter}-{self.n}", "order_id": f"{self.name}-{self.n}", **info, "liquidity": "taker", "price_u": round(price * 1e6),
                    "size_u": round(got * 1e6), "source": "book", "fee": str(fee), "fee_equivalent": "0", "market_info": asdict(bucket), "cash": round(b.cash, 2)})

    def trade(self, todo: list[tuple[object, Order]], books: dict[str, Book]) -> None:
        """Fill the orders decided on ``books`` on newly fetched ones, ``delay_s`` later."""
        todo = [(b, o) for b, o in todo if o.token not in books or sum(size for _, size in self.levels(b, o, books[o.token])) >= MIN_SHARES]  # crumbs are left lying
        if todo:
            self.sleep(self.delay_s)
            books |= fetch_books(sorted({o.token for _, o in todo}), self.get)
            for b, o in todo:
                self._fill(b, o, books.get(o.token))
        for b in self.bots.values():
            for t, x in b.held.items():
                x.bid = next(iter(side_levels(books.get(t), "bids")), (x.bid,))[0]

    def settle(self, over) -> None:
        """Results of what is held in the markets that ``over`` calls decided."""
        due = sorted({t for b in self.bots.values() for t, x in b.held.items() if over(x.bucket)})
        got = self.results(due) if due else {}
        for b in self.bots.values():
            for t in [t for t in b.held if t in got]:
                x, (market, won, _) = b.held.pop(t), got[t]
                b.cash += x.shares if won else 0.0
                self.write({"type": "settlement", "bot_id": b.bot_id, "asset": t, "market": market, "slug": x.bucket.slug, "winner": won,
                            "payout": str(round(x.shares, 6) if won else 0.0), "cost": round(x.cost, 4)})

    def values(self) -> None:
        """What each bot's holdings would fetch."""
        for b in self.bots.values():
            value = sum(x.shares * x.bid if x.bid is not None else x.cost for x in b.held.values())
            cost = sum(x.cost for x in b.held.values())
            self.write({"type": "open_value", "bot_id": b.bot_id, "value": round(value, 2), "cost": round(cost, 2), "cash": round(b.cash, 2)})

    def run(self, every_s: float = 60.0) -> None:
        next_status, wait = 0.0, every_s
        while True:
            t0 = self.clock()
            try:
                self.look()
                wait = every_s
                if t0 >= next_status:
                    next_status = t0 + 3600
                    log.info("%s | %s", self.status(), " | ".join(f"{b.bot_id} cash {b.cash:.0f}, {len(b.held)} open" for b in self.bots.values()))
            except OSError as e:  # network trouble: try again, slower
                wait = min(2 * wait, 600.0)
                log.warning("%s: %s; next look in %.0f s", type(e).__name__, str(e)[:200], wait)
            except Exception:  # an odd answer must not stop the bots for good
                wait = min(2 * wait, 600.0)
                log.exception("next look in %.0f s", wait)
            self.sleep(max(1.0, wait - (self.clock() - t0)))


def read_args(argv: list[str] | None, about: str, out: str, make) -> tuple[argparse.Namespace, list]:
    """--bot, --param, --out, --every, and the bots they describe."""
    ap = argparse.ArgumentParser(description=about)
    ap.add_argument("--bot", action="append", required=True, help="bot id; settings with --param ID.NAME=VALUE")
    ap.add_argument("--param", action="append", default=[], help="e.g. t2.weight=0.5")
    ap.add_argument("--out", default=out)
    ap.add_argument("--every", type=float, default=60.0, help="seconds between looks")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    kw: dict[str, dict] = {b: {} for b in args.bot}
    for s in args.param:
        head, _, v = s.partition("=")
        bid, _, k = head.partition(".")
        if bid not in kw:
            raise SystemExit(f"--param {s}: no bot {bid!r}")
        kw[bid][k] = v
    return args, [make(b, **k) for b, k in kw.items()]


__all__ = ["Desk", "Holding", "Once", "Order", "affordable", "read_args"]
