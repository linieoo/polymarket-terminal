"""Order and fill records shared by the simulator, ledger and gateway."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

BUY = "BUY"
SELL = "SELL"


@dataclass
class Order:
    order_id: str
    bot_id: str
    asset: str
    side: str  # BUY or SELL (the order's side, not the book side)
    price_u: int  # limit price
    size_u: int  # shares
    order_type: str = "GTC"  # GTC, GTD, FOK, FAK
    post_only: bool = False
    expiration_s: int | None = None  # GTD, unix seconds as signed
    market: str = ""  # condition id
    # Market BUY by spend (SDK ``place_market_order(side="BUY", amount=...)``):
    # pUSD budget in micro units. ``price_u`` is then the worst price and
    # ``size_u`` the shares the budget buys at that price.
    amount_u: int | None = None

    # Timeline, all in exchange-clock milliseconds.
    seen_ts: int = 0  # latest exchange ts the bot had received when deciding
    seen_feed_delay_ms: int = 0  # receive time minus exchange ts of that event
    send_ts: int = 0  # bot's send time converted to exchange clock
    arrival_ts: int = 0  # when the matching engine receives it
    match_ts: int | None = None  # arrival + taker delay + processing (marketable only)

    status: str = "pending"  # pending, held, live, matched, cancelled, rejected, expired, invalid
    reject_reason: str = ""
    filled_u: int = 0
    spent_u: int = 0  # pUSD paid (BUY) or received (SELL) on fills, micro units, before fees
    fill_cost: Decimal = Decimal(0)  # exact price x size of its taker fills (what they released)
    trade_ids: list[str] = field(default_factory=list)  # settlement groups created at placement
    reply: dict | None = None  # the POST /order answer, once decided

    # Maker queue state (resting orders only)
    queue_ahead_u: int = 0
    behind_u: int = 0
    processed_until: tuple[int, int] = (0, 0)  # (ts, ingest) of last level change applied
    cancel_sent_ts: int | None = None
    cancel_arrival_ts: int | None = None
    rested_at: int | None = None

    @property
    def remaining_u(self) -> int:
        return self.size_u - self.filled_u

    @property
    def budget_left_u(self) -> int | None:
        return None if self.amount_u is None else self.amount_u - self.spent_u

    @property
    def making_amount(self) -> Decimal:
        """As in the order reply: what the order gave so far (pUSD for a BUY, shares for a SELL)."""
        u = self.spent_u if self.side == BUY else self.filled_u
        return Decimal(u) / 1_000_000

    @property
    def taking_amount(self) -> Decimal:
        u = self.filled_u if self.side == BUY else self.spent_u
        return Decimal(u) / 1_000_000

    @property
    def book_side_taken(self) -> str:
        """Book side a marketable order consumes."""
        return "SELL" if self.side == BUY else "BUY"

    @property
    def book_side_rests(self) -> str:
        """Book side a resting order joins (bids are named BUY)."""
        return self.side


@dataclass
class Fill:
    trade_id: str
    order_id: str
    bot_id: str
    asset: str
    side: str  # the order's side
    liquidity: str  # "taker" or "maker"
    price_u: int
    size_u: int
    ts: int  # exchange-clock ms
    source: str = "real"  # "real" book liquidity, or "bot" (another paper bot's order)
    counterparty_bot: str | None = None
    counterparty_order: str | None = None
    fee: str = "0"
    fee_equivalent: str = "0"
    extra: dict = field(default_factory=dict)
