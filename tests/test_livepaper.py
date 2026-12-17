"""Paper trading on the live feed, without a network: events are pushed in
as the websocket hook would, stamped with the current time."""

import asyncio
from decimal import Decimal

from polysim.config import SimSettings
from polysim.events import BookSnapshot, LevelUpdate
from polysim.latency import LatencyModel
from polysim.livepaper import LivePaper
from polysim.units import to_u


def test_live_paper_answers_an_order_once_the_feed_has_moved_on(tmp_path):
    got = []

    class Bot:
        async def on_market_event(self, ctx, ev):
            if isinstance(ev, BookSnapshot):
                t0 = ctx.now_ms()
                resp = await ctx.client.place_market_order(token_id="A", side="BUY", amount="5", max_price="0.50")
                got.append((resp, ctx.now_ms() - t0))

    lp = LivePaper(tmp_path, ["5m"], {"b": Bot()}, Decimal("100"), record=False,
                   settings=SimSettings(resolve_guard_ms=100), latency=LatencyModel(fixed_ms=20))
    lp.ex.register_market("0xc", ("A", "B"))

    async def main():
        lp.loop = asyncio.get_running_loop()
        lp.clock.loop = lp.loop
        now = lp.clock.now
        lp._on_events([BookSnapshot(asset="A", ts=now, ingest=1, bids=[], asks=[(to_u("0.50"), to_u("100"))])])
        for i in range(1, 12):  # the market keeps moving for ~0.55 s
            await asyncio.sleep(0.05)
            t = lp.clock.now
            lp._on_events([LevelUpdate(asset="A", ts=t, ingest=1 + i, side="BUY", price_u=to_u("0.01"),
                                       size_u=to_u(str(10 + i)), epoch="e", seq=i)])
        await asyncio.sleep(0.1)

    asyncio.run(main())
    lp.archive.close()
    (resp, waited), = got
    assert resp.ok and resp.status == "matched" and resp.taking_amount == Decimal("10")
    # send 1 + leg 20 + delay 150 + guard 100 (+ feed step) + leg back 20
    assert 290 <= waited <= 450
    assert lp.ex.account("b").cash < Decimal("95")


def test_frames_from_the_writer_thread_reach_the_bots_in_order(tmp_path):
    import json
    import threading
    import time

    seen = []

    class Bot:
        async def on_market_event(self, ctx, ev):
            seen.append(ev.size_u)

    lp = LivePaper(tmp_path, ["5m"], {"b": Bot()}, Decimal("100"), record=False, book_coalesce_ms=0)
    lp.ex.register_market("0xc", ("A", "B"))

    def frames():
        now = int(time.time() * 1000)
        for i in range(200):
            msg = {"event_type": "price_change", "market": "0xc", "timestamp": str(now),
                   "price_changes": [{"asset_id": "A", "price": "0.01", "size": str(i + 1), "side": "BUY"}]}
            lp._on_frame(json.dumps(msg), time.time_ns())

    async def main():
        lp.loop = asyncio.get_running_loop()
        lp.clock.loop = lp.loop
        th = threading.Thread(target=frames)
        th.start()
        while th.is_alive() or lp._pending:
            await asyncio.sleep(0.01)
        await asyncio.sleep(0.05)

    asyncio.run(main())
    lp.archive.close()
    assert seen == [to_u(str(i + 1)) for i in range(200)]
