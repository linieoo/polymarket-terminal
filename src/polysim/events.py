"""Normalised feed events.

Every event carries two clocks:
- ``ts``: the exchange timestamp in milliseconds (from the message), and
- ``recv_ns``: when our host received it (UTC nanoseconds).
``ingest`` is a monotonic counter assigned by the recorder, used to order
events that share a millisecond.
"""

from __future__ import annotations

from dataclasses import dataclass, field

BID = "BUY"  # Polymarket names the bid side of a book level "BUY"
ASK = "SELL"


@dataclass(slots=True)
class FeedEvent:
    asset: str
    ts: int
    recv_ns: int = 0
    ingest: int = 0


@dataclass(slots=True)
class BookSnapshot(FeedEvent):
    bids: list[tuple[int, int]] = field(default_factory=list)  # (price_u, size_u)
    asks: list[tuple[int, int]] = field(default_factory=list)
    epoch: str | None = None  # NEX publisher UUID; None = unsequenced (subscribe snapshot, pre-NEX)
    seq: int | None = None  # latest level-change number the book includes
    tick_u: int = 0  # the market's price step, where the message names it (0: it doesn't)


@dataclass(slots=True)
class LevelUpdate(FeedEvent):
    """One entry of a ``price_change`` message: the new total size at a level."""

    side: str = BID  # BID or ASK
    price_u: int = 0
    size_u: int = 0
    epoch: str | None = None
    seq: int | None = None  # one counter per market, shared by both outcome tokens


@dataclass(slots=True)
class TradePrint(FeedEvent):
    """A ``last_trade_price`` message."""

    price_u: int = 0
    size_u: int = 0
    side: str = ""  # taker's side per the docs; the simulator does not need it


@dataclass(slots=True)
class TickSizeChange(FeedEvent):
    new_tick_u: int = 0


@dataclass(slots=True)
class MarketResolved(FeedEvent):
    winning_asset: str = ""


@dataclass(slots=True)
class PriceTick(FeedEvent):
    """A reference price (``asset`` is the symbol, e.g. "btcusd"), with the
    source's own timestamp in ``ts``. Bots see these; the exchange does not."""

    source: str = ""
    price: str = ""  # decimal string as sent
    size: str = ""


@dataclass(slots=True)
class WindowInfo(FeedEvent):
    """Official numbers of one Up/Down window from Gamma (``asset`` is the
    event slug, ``ts`` when we received them): the price to beat (Chainlink
    60 s TWAP at the start) and, once the window has ended, the final price
    (the TWAP at the end). Bots see these; the exchange does not."""

    price_to_beat: str = ""
    final_price: str = ""
    closed: bool = False
    backfill: bool = False  # fetched afterwards; ``ts`` is an assumed availability time
