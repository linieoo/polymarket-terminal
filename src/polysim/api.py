"""The trading API a bot codes against.

Bots place and cancel orders with the same methods, keyword arguments and
answers as the official SDK ``polymarket-client`` (``AsyncSecureClient``,
checked against 0.23.0), so one bot runs unchanged on paper or live:

    resp = await ctx.client.place_limit_order(token_id=up, price="0.52", size="10", side="BUY")
    if resp.ok:                      # AcceptedOrder: order_id, status, making/taking_amount
        ...
    else:                            # RejectedOrder: code, message (e.g. code "canceled")
        ...

A rejection the exchange answers with HTTP 400 (tick, size, balance, FOK/FAK
not filled, post-only crossing, ...) raises ``RequestRejectedError``, as the
SDK does, and so does one with HTTP 503 while trading has stopped. Live, an
order can also end without an answer: ``not_placed`` tells these cases apart.
Check ``resp.ok`` rather than ``isinstance``: paper answers are plain
dataclasses with the SDK's attribute names, not the SDK's pydantic models.

``PaperClient`` sends everything through a ``PaperVenue`` (simulated exchange
plus a clock); the answers arrive at the modelled time: decision time at the
exchange plus the network leg back. Live trading uses the SDK client itself
and is off unless switched on by hand (see ``live.py``).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import ROUND_DOWN, Decimal
from typing import TYPE_CHECKING, Any

from .orders import BUY, SELL, Order
from .units import MICRO, from_u, to_u

if TYPE_CHECKING:  # pragma: no cover
    from .runner import BotContext, PaperVenue

try:  # use the SDK's own exception classes when it is installed
    from polymarket.errors import (InsufficientAllowanceError, InsufficientLiquidityError, RateLimitError,
                                   RequestRejectedError, SigningError, UserInputError)
except Exception:  # pragma: no cover - exercised when the SDK is absent
    class PolymarketError(Exception):
        pass

    class UserInputError(PolymarketError):  # type: ignore[no-redef]
        pass

    class InsufficientLiquidityError(PolymarketError):  # type: ignore[no-redef]
        pass

    class InsufficientAllowanceError(PolymarketError):  # type: ignore[no-redef]
        pass

    class SigningError(PolymarketError):  # type: ignore[no-redef]
        pass

    class RateLimitError(PolymarketError):  # type: ignore[no-redef]
        def __init__(self, message: str, *, retry_after: float | None = None, rate_limit: Any = None) -> None:
            super().__init__(message)
            self.retry_after = retry_after
            self.rate_limit = rate_limit

    class RequestRejectedError(PolymarketError):  # type: ignore[no-redef]
        def __init__(self, message: str, *, status: int, code: str | None = None,
                     retry_after: float | None = None, restriction: Any = None) -> None:
            super().__init__(message)
            self.status = status
            self.code = code
            self.retry_after = retry_after
            self.restriction = restriction


# ---------------------------------------------------------------- answers
@dataclass(frozen=True)
class AcceptedOrder:
    order_id: str
    status: str  # "live", "matched" ("delayed" only for taker delays of 1 s or more)
    making_amount: Decimal
    taking_amount: Decimal
    trade_ids: tuple[str, ...] = ()
    transactions_hashes: tuple[str, ...] = ()  # always empty on NEX
    ok: bool = True


@dataclass(frozen=True)
class RejectedOrder:
    code: str  # SDK OrderResponseErrorCode, e.g. "canceled"
    message: str
    ok: bool = False


@dataclass(frozen=True)
class CancelOrdersResponse:
    canceled: tuple[str, ...]
    not_canceled: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class OpenOrder:
    id: str
    condition_id: str
    asset_id: str
    owner: str
    maker_address: str
    side: str
    price: Decimal
    original_size: Decimal
    size_matched: Decimal
    outcome: str
    order_type: str
    status: str
    created_at: datetime
    expires_at: datetime | None = None
    associate_trades: tuple[str, ...] = ()

    @property
    def market(self) -> str:
        return self.condition_id

    @property
    def token_id(self) -> str:
        return self.asset_id


@dataclass(frozen=True)
class BalanceAllowance:
    balance: int  # base units (6 decimals)
    allowances: dict[str, int] = field(default_factory=dict)


# SDK: polymarket/models/clob/order_response.py _ERROR_MSG_TO_CODE
_CODES = {
    "the market is not yet ready to process new orders": "market_not_ready",
    "invalid nonce": "invalid_nonce",
    "invalid expiration": "invalid_expiration",
    "invalid post-only order: order crosses book": "post_only_would_cross",
    "post-only mode: only post-only orders and cancels are allowed": "post_only_mode",
    "order couldn't be fully filled. FOK orders are fully filled or killed.": "fok_not_filled",
    "no orders found to match with FAK order. FAK orders are partially filled or killed if no match is found.":
        "fak_not_filled",
}


def error_code(message: str) -> str | None:
    if message in _CODES:
        return _CODES[message]
    if "not enough balance / allowance" in message:
        return "not_enough_balance"
    return None


BEFORE_SENDING = (UserInputError, InsufficientLiquidityError, InsufficientAllowanceError, SigningError)
# docs resources/error-codes (checked 2026-12-31): an HTTP 500 after which nothing was placed
SAFE_500 = "order timed out"


def not_placed(e: Exception) -> bool:
    """Whether an order that ended in ``e`` certainly did not reach the book: it never left, or the exchange
    refused it. After anything else (no answer, a lost connection, an HTTP 5xx that doesn't say) it may have
    been filled, and a second one would buy twice."""
    if isinstance(e, RequestRejectedError):
        return e.status < 500 or getattr(e, "restriction", None) is not None or SAFE_500 in str(e).lower()
    return isinstance(e, (*BEFORE_SENDING, RateLimitError))


def answer_from_reply(reply: dict) -> AcceptedOrder | RejectedOrder:
    """Turn an engine ``order_reply`` into what the SDK returns, raising
    ``RequestRejectedError`` for an HTTP 400."""
    if reply["http_status"] != 200:
        raise RequestRejectedError(reply["error"], status=reply["http_status"], code=error_code(reply["error"]),
                                   restriction="cancel_only" if reply["http_status"] == 503 else None)
    if reply["status"] in ("live", "matched", "delayed"):
        return AcceptedOrder(order_id=reply["order_id"], status=reply["status"],
                             making_amount=Decimal(reply["making_amount"]),
                             taking_amount=Decimal(reply["taking_amount"]),
                             trade_ids=tuple(reply["trade_ids"]))
    return RejectedOrder(code="canceled", message="Order canceled at placement")


def _dec(name: str, value: Any) -> Decimal:
    try:
        d = Decimal(str(value))
    except Exception as e:
        raise UserInputError(f"{name} must be a number, got {value!r}.") from e
    if not d.is_finite() or d <= 0:
        raise UserInputError(f"{name} must be positive, got {value!r}.")
    return d


def _on_grid(name: str, price: Decimal, tick_u: int) -> Decimal:
    """The SDK checks every price a caller gives against the market's step before signing, the worst price of a market
    order too: it refuses 0.934 while the step is 0.01, it does not round (0.23.0 and 0.24.0, orders/context.py)."""
    if price * MICRO % tick_u or not tick_u <= to_u(price) <= MICRO - tick_u:
        raise UserInputError(f"{name} {price} is not on the tick grid {from_u(tick_u)}.")
    return price


def _asset(asset_id: str | None, token_id: str | None) -> str:
    if asset_id and token_id and asset_id != token_id:
        raise UserInputError("asset_id and token_id differ.")
    a = asset_id or token_id
    if not a:
        raise UserInputError("asset_id is required.")
    return str(a)


class _OpenOrders:
    """``async for o in client.list_open_orders(...)`` like the SDK's paginator."""

    def __init__(self, client: PaperClient, **filters: Any) -> None:
        self.client = client
        self.filters = filters

    def __aiter__(self):
        return self._gen()

    async def _gen(self):
        for o in await self.client._open_orders(**self.filters):
            yield o


class PaperClient:
    """The order methods of ``AsyncSecureClient``, on the paper exchange."""

    def __init__(self, venue: PaperVenue, ctx: BotContext) -> None:
        self.venue = venue
        self.ctx = ctx

    # ------------------------------------------------------------ orders
    async def place_limit_order(self, *, asset_id: str | None = None, token_id: str | None = None,
                                price: Any, size: Any, side: str, post_only: bool = False,
                                expiration: int | None = None, builder_code: str | None = None):
        asset = _asset(asset_id, token_id)
        if side not in (BUY, SELL):
            raise UserInputError(f"side must be 'BUY' or 'SELL', got {side!r}.")
        p, s = _dec("price", price), _dec("size", size)
        _on_grid("price", p, self.venue.ex.rules_for(asset, self.venue.now_ms()).tick_u)
        o = self._order(asset, side, to_u(p), to_u(s), "GTD" if expiration else "GTC", post_only, expiration)
        return await self.venue.send_order(self.ctx, o)

    async def place_market_order(self, *, asset_id: str | None = None, token_id: str | None = None,
                                 side: str, amount: Any = None, shares: Any = None, max_spend: Any = None,
                                 max_price: Any = None, min_price: Any = None, order_type: str = "FAK",
                                 builder_code: str | None = None):
        asset = _asset(asset_id, token_id)
        if side not in (BUY, SELL):
            raise UserInputError(f"side must be 'BUY' or 'SELL', got {side!r}.")
        if order_type not in ("FAK", "FOK"):
            raise UserInputError(f"order_type must be 'FAK' or 'FOK', got {order_type!r}.")
        rules = self.venue.ex.rules_for(asset, self.venue.now_ms())
        if side == BUY:
            if amount is None or shares is not None or min_price is not None:
                raise UserInputError("BUY market orders take amount (and optional max_spend, max_price).")
            amt = _dec("amount", amount).quantize(Decimal("0.01"), rounding=ROUND_DOWN)  # sub-cent dropped
            if max_price is not None:
                price = _on_grid("max_price", _dec("max_price", max_price), rules.tick_u)
            else:  # the SDK reads the book first: one more round trip
                price = await self._price_from_book(asset, side, amt, order_type)
            if max_spend is not None:  # all-in target with the taker fee
                rate = rules.fee.rate
                amt = min(amt, (_dec("max_spend", max_spend) / (1 + rate * (1 - price)))
                          .quantize(Decimal("0.01"), rounding=ROUND_DOWN))
            price_u = _floor_tick(to_u(price), rules.tick_u)
            # size_u: the shares the budget buys at the worst price (fills at better prices buy more)
            o = self._order(asset, BUY, price_u, to_u(amt) * MICRO // price_u, order_type)
            o.amount_u = to_u(amt)
        else:
            if shares is None or amount is not None or max_spend is not None or max_price is not None:
                raise UserInputError("SELL market orders take shares (and optional min_price).")
            n = _dec("shares", shares)
            price = _on_grid("min_price", _dec("min_price", min_price), rules.tick_u) if min_price is not None else \
                await self._price_from_book(asset, side, n, order_type)
            o = self._order(asset, SELL, _ceil_tick(to_u(price), rules.tick_u), to_u(n), order_type)
        return await self.venue.send_order(self.ctx, o)

    async def cancel_order(self, *, order_id: str) -> CancelOrdersResponse:
        return await self.venue.send_cancel(self.ctx, [order_id])

    async def cancel_orders(self, *, order_ids: list[str]) -> CancelOrdersResponse:
        return await self.venue.send_cancel(self.ctx, list(order_ids))

    async def cancel_all(self) -> CancelOrdersResponse:
        return await self.venue.send_cancel(self.ctx, None)

    # ------------------------------------------------------------- reads
    def list_open_orders(self, *, asset_id: str | None = None, token_id: str | None = None,
                         id: str | None = None, market: str | None = None) -> _OpenOrders:
        return _OpenOrders(self, asset=asset_id or token_id, id=id, market=market)

    async def get_order(self, *, order_id: str) -> OpenOrder:
        await self.venue.round_trip()
        o = self.venue.ex.orders.get(order_id)
        if o is None or o.bot_id != self.ctx.bot_id:
            raise RequestRejectedError("order not found", status=404)
        return self.venue.open_order_view(o)

    async def get_balance_allowance(self, *, asset_type: str, asset_id: str | None = None,
                                    token_id: str | None = None) -> BalanceAllowance:
        await self.venue.round_trip()
        acc = self.venue.ex.account(self.ctx.bot_id)
        if asset_type == "COLLATERAL":
            return BalanceAllowance(balance=int(acc.cash * MICRO))
        return BalanceAllowance(balance=acc.positions_u.get(_asset(asset_id, token_id), 0))

    # ----------------------------------------------------------- helpers
    def _order(self, asset: str, side: str, price_u: int, size_u: int, order_type: str,
               post_only: bool = False, expiration: int | None = None) -> Order:
        return Order(order_id="", bot_id=self.ctx.bot_id, asset=asset, side=side, price_u=price_u, size_u=size_u,
                     order_type=order_type, post_only=post_only, expiration_s=expiration)

    async def _open_orders(self, asset: str | None, id: str | None, market: str | None) -> list[OpenOrder]:
        await self.venue.round_trip()
        out = []
        for o in self.venue.ex.open_orders(self.ctx.bot_id):
            if o.status != "live" or (asset and o.asset != asset) or (id and o.order_id != id) or \
                    (market and o.market != market):
                continue
            out.append(self.venue.open_order_view(o))
        return out

    async def _price_from_book(self, asset: str, side: str, target: Decimal, order_type: str) -> Decimal:
        """The SDK's market price: walk the REST book (asks for a BUY, by
        notional; bids for a SELL, by shares) to the level that covers the
        target; FOK raises if the book is too thin, FAK takes the worst level."""
        levels = await self.venue.rest_book(asset, "SELL" if side == BUY else "BUY")  # best first
        if not levels:
            raise InsufficientLiquidityError("No resting liquidity.")
        cum = Decimal(0)
        for p, s in levels:
            cum += from_u(s) * from_u(p) if side == BUY else from_u(s)
            if cum >= target:
                return from_u(p)
        if order_type == "FOK":
            raise InsufficientLiquidityError("Insufficient liquidity for full fill.")
        return from_u(levels[-1][0])


def _floor_tick(price_u: int, tick_u: int) -> int:
    return max(tick_u, price_u // tick_u * tick_u)


def _ceil_tick(price_u: int, tick_u: int) -> int:
    return min(MICRO - tick_u, -(-price_u // tick_u) * tick_u)


def open_order_view(o: Order, outcome: str = "", owner: str = "paper") -> OpenOrder:
    return OpenOrder(id=o.order_id, condition_id=o.market, asset_id=o.asset, owner=owner, maker_address=owner,
                     side=o.side, price=from_u(o.price_u), original_size=from_u(o.size_u),
                     size_matched=from_u(o.filled_u), outcome=outcome, order_type=o.order_type,
                     status="LIVE" if o.status == "live" else o.status.upper(),
                     created_at=datetime.fromtimestamp(o.arrival_ts / 1000, tz=timezone.utc),
                     expires_at=datetime.fromtimestamp(o.expiration_s, tz=timezone.utc) if o.expiration_s else None)


__all__ = ["AcceptedOrder", "RejectedOrder", "CancelOrdersResponse", "OpenOrder", "BalanceAllowance",
           "PaperClient", "RateLimitError", "RequestRejectedError", "InsufficientLiquidityError", "UserInputError",
           "BEFORE_SENDING", "answer_from_reply", "error_code", "not_placed", "open_order_view"]
