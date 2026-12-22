"""Live order books and coin prices for polysim-slow, over two websockets in a thread of their own.

Near a market's end a bargain lasts seconds, so there the bots read these
books instead of asking for them again and again. The books come over the
recorder's connection (its subscriptions, sequence checks and reconnects) and
are kept in memory only; the prices are Binance's trades. Whenever either is
silent for a few seconds ``alive`` is False and the bots go back to asking.
"""

from __future__ import annotations

import asyncio
import logging
import threading
import time
from collections import deque
from pathlib import Path

from .events import BookSnapshot, LevelUpdate, TradePrint
from .fastjson import loads
from .feed import parse_data
from .recorder import Recorder
from .runner import LocalBook

PRICES = "wss://data-stream.binance.vision/stream?streams="
SILENT_S = 5.0
STATUS_S = 900

log = logging.getLogger("polysim.slowfeed")


class Book:
    """One token's offers, (price, size), best first."""

    __slots__ = ("bids", "asks")

    def __init__(self, bids, asks) -> None:
        self.bids: list[tuple[float, float]] = sorted(bids, reverse=True)
        self.asks: list[tuple[float, float]] = sorted(asks)

    @classmethod
    def read(cls, answer: dict) -> "Book":
        """From the exchange's /books answer."""
        return cls(*([(float(x["price"]), float(x["size"])) for x in answer.get(side) or []] for side in ("bids", "asks")))


class SlowFeed(Recorder):
    def __init__(self, symbols: dict[str, str], out: Path, clock=time.time) -> None:
        super().__init__(out, [], write_files=False)
        self.symbols, self.clock = symbols, clock  # coin -> Binance symbol
        self.want: set[str] = set()
        self.local: dict[str, LocalBook] = {}
        self.ready: dict[str, Book] = {}  # books handed out since their last change
        self.changes = 0
        self.trades: dict[str, float] = {}  # coin -> last trade's price
        self.prints: deque[tuple[float, int, str, float, float]] = deque(maxlen=50_000)  # trades in these markets, see slowrest.Print
        self.heard = {"books": 0.0, "prices": 0.0}  # when each socket last said something

    def start(self) -> "SlowFeed":
        threading.Thread(target=lambda: asyncio.run(self._main()), name="slow-feed", daemon=True).start()
        return self

    # ------------------------------------------------------- for the bots
    def follow(self, tokens: set[str]) -> None:
        """The tokens whose books are needed; new ones arrive within DISCOVER_S."""
        self.want = tokens

    def alive(self) -> bool:
        now = self.clock()
        return bool(self.local) and all(now - t < SILENT_S for t in self.heard.values()) and self.trades.keys() >= self.symbols.keys()

    def book(self, token: str) -> Book | None:
        b = self.local.get(token)
        if b is None or token in self.cursor.resyncing:
            return None
        ready = self.ready.get(token)
        if ready is None:
            changes = self.changes
            ready = Book(*([(p / 1e6, s / 1e6) for p, s in list(side.items())] for side in (b.bids, b.asks)))
            if changes == self.changes:  # nothing came in meanwhile
                self.ready[token] = ready
        return ready

    def price(self, coin: str) -> float:
        return self.trades[coin]

    def new_prints(self) -> list[tuple[float, int, str, float, float]]:
        """The trades since the last call."""
        return [self.prints.popleft() for _ in range(len(self.prints))]

    # ------------------------------------------------------------ sockets
    def discover(self) -> None:
        pass

    def wanted_assets(self) -> set[str]:
        return set(self.want)

    def _frame_stats(self, data, recv_ns: int) -> None:
        super()._frame_stats(data, recv_ns)
        self.heard["books"] = self.clock()
        for ev in parse_data(data):
            if isinstance(ev, BookSnapshot):
                b = self.local[ev.asset] = LocalBook()
                b.apply(ev)
                self._changed(ev.asset)
            elif isinstance(ev, LevelUpdate) and ev.asset in self.local:
                self.local[ev.asset].apply(ev)
                self._changed(ev.asset)
            elif isinstance(ev, TradePrint):
                self.prints.append((self.clock(), ev.ts, ev.asset, ev.price_u / 1e6, ev.size_u / 1e6))

    def _changed(self, token: str) -> None:
        self.changes += 1
        self.ready.pop(token, None)

    async def run_once(self) -> None:
        while not self.want:
            await asyncio.sleep(1.0)
        self.local = {}
        try:
            await super().run_once()
        finally:
            self.local = {}

    async def _status(self) -> None:
        while True:
            await asyncio.sleep(STATUS_S)
            log.info(self._status_line())

    def on_trade(self, frame: str | bytes) -> None:
        d = loads(frame)["data"]
        coin = next((c for c, s in self.symbols.items() if s == d["s"]), None)
        if coin is not None:
            self.trades[coin] = float(d["p"])
        self.heard["prices"] = self.clock()

    async def _prices(self) -> None:
        import websockets

        url, backoff = PRICES + "/".join(f"{s.lower()}@aggTrade" for s in self.symbols.values()), 1.0
        while True:
            started = time.monotonic()
            try:
                async with websockets.connect(url, max_size=None, ping_interval=20) as ws:
                    async for frame in ws:
                        self.on_trade(frame)
            except Exception as e:  # not CancelledError
                log.warning("prices ended: %s", e)
            backoff = 1.0 if time.monotonic() - started > 60 else min(backoff * 2, 30.0)
            await asyncio.sleep(backoff)

    async def _main(self) -> None:
        self.loop = asyncio.get_running_loop()
        await asyncio.gather(self._run_forever(), self._prices())


__all__ = ["Book", "SlowFeed"]
