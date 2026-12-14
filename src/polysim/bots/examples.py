"""Two small bots that exercise the paper exchange end to end.

They are probes, not strategies: they show how a bot finds the live market,
reads its own book, places and cancels orders and hears about fills, and
they produce race reports and fills to check the simulator against.
"""

from __future__ import annotations


from ..api import RequestRejectedError
from ..units import from_u


def active_market(ctx, series: str = "btc-updown-5m") -> dict | None:
    """The market of ``series`` whose window contains the bot's clock."""
    now_s = ctx.now_ms() / 1000
    for m in ctx.markets.values():
        slug = m.get("slug", "")
        if not slug.startswith(series + "-"):
            continue
        start = int(slug.rsplit("-", 1)[1])
        length = 300 if series.endswith("5m") else 900
        if start <= now_s < start + length:
            return {**m, "start_s": start, "end_s": start + length}
    return None


class ProbeTaker:
    """Every ``every_ms``, buy ``amount`` pUSD of Up at the ask it sees, FAK."""

    def __init__(self, amount: str = "5", every_ms: int = 30_000, series: str = "btc-updown-5m") -> None:
        self.amount = amount
        self.every_ms = every_ms
        self.series = series
        self.next_ms = 0
        self.answers: list = []

    def accepts(self, ev) -> bool:  # only wake up for books and level changes
        return type(ev).__name__ in ("BookSnapshot", "LevelUpdate")

    async def on_market_event(self, ctx, ev) -> None:
        if ctx.now_ms() < self.next_ms:
            return
        m = active_market(ctx, self.series)
        if not m or ev.asset != m["tokens"][0]:
            return
        ask = ctx.book(ev.asset).best_ask
        if ask is None or not (20_000 <= ask <= 980_000):
            return
        self.next_ms = ctx.now_ms() + self.every_ms
        try:
            resp = await ctx.client.place_market_order(token_id=ev.asset, side="BUY", amount=self.amount,
                                                       max_price=str(from_u(ask)))
            self.answers.append(("ok" if resp.ok else resp.code, getattr(resp, "status", "")))
        except RequestRejectedError as e:
            self.answers.append(("rejected", str(e)[:60]))


class QuoteMaker:
    """Keep one 5-share bid on Up at the best bid; move it when the best bid
    moves 2 ticks away; stop 30 s before the window ends."""

    def __init__(self, size: str = "5", series: str = "btc-updown-5m") -> None:
        self.size = size
        self.series = series
        self.order_id: str | None = None
        self.price: int | None = None
        self.busy = False
        self.fills = 0

    def accepts(self, ev) -> bool:
        return type(ev).__name__ in ("BookSnapshot", "LevelUpdate")

    async def on_market_event(self, ctx, ev) -> None:
        if self.busy:
            return
        m = active_market(ctx, self.series)
        if not m or ev.asset != m["tokens"][0]:
            return
        self.busy = True
        try:
            closing = ctx.now_ms() >= (m["end_s"] - 30) * 1000
            bid = ctx.book(ev.asset).best_bid
            if self.order_id and (closing or bid is None or abs(bid - self.price) >= 20_000):
                await ctx.client.cancel_order(order_id=self.order_id)
                self.order_id = None
            if not self.order_id and not closing and bid is not None and 20_000 <= bid <= 950_000:
                resp = await ctx.client.place_limit_order(token_id=ev.asset, price=str(from_u(bid)),
                                                          size=self.size, side="BUY", post_only=True)
                if resp.ok and resp.status == "live":
                    self.order_id, self.price = resp.order_id, bid
        except RequestRejectedError:
            pass
        finally:
            self.busy = False

    async def on_user_event(self, ctx, msg) -> None:
        if msg["event_type"] == "trade":
            self.fills += 1
        elif msg["event_type"] == "order" and msg["id"] == self.order_id and msg["type"] == "CANCELLATION":
            self.order_id = None

    async def on_stop(self, ctx) -> None:
        if self.order_id:
            await ctx.client.cancel_all()


__all__ = ["ProbeTaker", "QuoteMaker", "active_market"]
