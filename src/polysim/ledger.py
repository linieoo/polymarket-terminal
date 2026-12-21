"""Per-bot demo accounts.

Every balance change is an entry. An account keeps its latest entries only
(a paper run lasts days); the full history is the telemetry's fills and
settlements, from which a rule change (fee rounding, rebate tiers) can be
replayed.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from decimal import Decimal

from .config import MAKER_TIERS, TAKER_TIERS, FeeSchedule
from .fees import fee_equivalent, taker_fee, tier_for, weighted_volume
from .orders import BUY, Fill
from .units import from_u, notional

ZERO = Decimal(0)


@dataclass
class LedgerEntry:
    ts: int
    kind: str  # deposit, reserve, release, fill, fee, rebate_accrual, settlement
    amount: Decimal  # pUSD change to the cash balance (0 for reserve/release)
    asset: str = ""
    shares_u: int = 0
    ref: str = ""
    note: str = ""


@dataclass
class Account:
    bot_id: str
    cash: Decimal = ZERO
    reserved_cash: Decimal = ZERO
    positions_u: dict[str, int] = field(default_factory=dict)
    reserved_shares_u: dict[str, int] = field(default_factory=dict)
    fees_paid: Decimal = ZERO
    maker_rebate_accrued: Decimal = ZERO
    taker_rebate_accrued: Decimal = ZERO
    rewards_accrued: Decimal = ZERO
    maker_wv_30d: Decimal = ZERO  # simplification: cumulative until a rolling window is added
    taker_wv_30d: Decimal = ZERO
    pinned_maker_tier: str | None = None
    pinned_taker_tier: str | None = None
    entries: deque[LedgerEntry] = field(default_factory=lambda: deque(maxlen=1000))

    # ------------------------------------------------------------- balances
    @property
    def free_cash(self) -> Decimal:
        return self.cash - self.reserved_cash

    def free_shares_u(self, asset: str) -> int:
        return self.positions_u.get(asset, 0) - self.reserved_shares_u.get(asset, 0)

    def deposit(self, amount: Decimal, ts: int = 0) -> None:
        self.cash += amount
        self.entries.append(LedgerEntry(ts, "deposit", amount))

    # ---------------------------------------------------------- reservations
    def can_reserve(self, side: str, asset: str, price_u: int, size_u: int) -> bool:
        if side == BUY:
            return self.free_cash >= notional(price_u, size_u)
        return self.free_shares_u(asset) >= size_u

    def reserve(self, side: str, asset: str, price_u: int, size_u: int, ref: str, ts: int) -> None:
        if side == BUY:
            amt = notional(price_u, size_u)
            self.reserved_cash += amt
            self.entries.append(LedgerEntry(ts, "reserve", ZERO, asset, 0, ref, str(amt)))
        else:
            self.reserved_shares_u[asset] = self.reserved_shares_u.get(asset, 0) + size_u
            self.entries.append(LedgerEntry(ts, "reserve", ZERO, asset, size_u, ref))

    def release(self, side: str, asset: str, price_u: int, size_u: int, ref: str, ts: int) -> None:
        if size_u <= 0:
            return
        if side == BUY:
            amt = notional(price_u, size_u)
            self.reserved_cash = max(ZERO, self.reserved_cash - amt)
            self.entries.append(LedgerEntry(ts, "release", ZERO, asset, 0, ref, str(amt)))
        else:
            self.reserved_shares_u[asset] = max(0, self.reserved_shares_u.get(asset, 0) - size_u)
            self.entries.append(LedgerEntry(ts, "release", ZERO, asset, size_u, ref))

    def release_cash(self, amount: Decimal, ref: str, ts: int) -> None:
        if amount <= 0:
            return
        self.reserved_cash = max(ZERO, self.reserved_cash - amount)
        self.entries.append(LedgerEntry(ts, "release", ZERO, "", 0, ref, str(amount)))

    # ----------------------------------------------------------------- fills
    def maker_tier_rate(self) -> Decimal:
        if self.pinned_maker_tier:
            return next(t.rate for t in MAKER_TIERS if t.name == self.pinned_maker_tier)
        return tier_for(self.maker_wv_30d, MAKER_TIERS).rate

    def taker_tier_rate(self) -> Decimal:
        if self.pinned_taker_tier:
            return next(t.rate for t in TAKER_TIERS if t.name == self.pinned_taker_tier)
        return tier_for(self.taker_wv_30d, TAKER_TIERS).rate

    def apply_fill(self, fill: Fill, limit_price_u: int, schedule: FeeSchedule, fee_in_pusd: bool = True) -> None:
        """Book a fill. The reservation was made at the order's limit price."""
        cost = notional(fill.price_u, fill.size_u)
        wv = weighted_volume(fill.size_u, fill.price_u)
        if fill.side == BUY:
            self.release(BUY, fill.asset, limit_price_u, fill.size_u, fill.order_id, fill.ts)
            self.cash -= cost
            self.positions_u[fill.asset] = self.positions_u.get(fill.asset, 0) + fill.size_u
            self.entries.append(LedgerEntry(fill.ts, "fill", -cost, fill.asset, fill.size_u, fill.trade_id))
        else:
            self.release("SELL", fill.asset, limit_price_u, fill.size_u, fill.order_id, fill.ts)
            self.cash += cost
            self.positions_u[fill.asset] = self.positions_u.get(fill.asset, 0) - fill.size_u
            self.entries.append(LedgerEntry(fill.ts, "fill", cost, fill.asset, -fill.size_u, fill.trade_id))

        if fill.liquidity == "taker":
            fee = taker_fee(fill.size_u, fill.price_u, schedule)
            fill.fee = str(fee)
            if fee:
                self.fees_paid += fee
                self.cash -= fee  # fee_in_pusd=False (fewer shares) is not modelled yet
                self.entries.append(LedgerEntry(fill.ts, "fee", -fee, fill.asset, 0, fill.trade_id))
                rate = self.taker_tier_rate()
                if rate:
                    r = fee * rate
                    self.taker_rebate_accrued += r
                    self.entries.append(LedgerEntry(fill.ts, "rebate_accrual", ZERO, fill.asset, 0, fill.trade_id, f"taker {r}"))
                self.taker_wv_30d += wv
        else:
            fe = fee_equivalent(fill.size_u, fill.price_u, schedule)
            fill.fee_equivalent = str(fe)
            if fe:
                rate = self.maker_tier_rate()
                if rate:
                    r = fe * rate
                    self.maker_rebate_accrued += r
                    self.entries.append(LedgerEntry(fill.ts, "rebate_accrual", ZERO, fill.asset, 0, fill.trade_id, f"maker {r}"))
                self.maker_wv_30d += wv

    def settle(self, asset: str, payout_per_share: Decimal, ts: int) -> Decimal:
        shares = self.positions_u.get(asset, 0)
        if shares == 0:
            return ZERO
        amt = from_u(shares) * payout_per_share
        self.cash += amt
        self.positions_u[asset] = 0
        self.entries.append(LedgerEntry(ts, "settlement", amt, asset, -shares, asset))
        return amt
