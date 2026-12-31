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
    # send 1 + leg 20 + delay 100 (real clock: 100 ms since 18 Dec 2026) + guard 100 (+ feed step) + leg back 20
    assert 240 <= waited <= 450
    assert lp.ex.account("b").cash < Decimal("95")


def test_a_bot_can_start_with_a_deposit_of_its_own(tmp_path):
    from types import SimpleNamespace
    bots = {b: SimpleNamespace(p={"deposit": d}) for b, d in (("h9", 0.0), ("h12", 20), ("h13", 50), ("broke", 50))}
    lp = LivePaper(tmp_path, ["5m"], bots, Decimal("1000"), record=False, owned={"h13": Decimal("61.5"), "broke": Decimal("0")})
    lp.archive.close()
    assert {b: lp.ex.account(b).cash for b in bots} == {"h9": 1000, "h12": 20, "h13": Decimal("61.5"), "broke": 0}  # an old balance goes on, also an empty one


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


def test_price_ticks_wait_for_a_late_market_feed(tmp_path):
    from polysim.events import LevelUpdate, PriceTick
    from polysim.livepaper import LivePaper
    lp = LivePaper(tmp_path, ["5m"], {}, Decimal("100"), record=False)
    now = [10_000]
    lp.clock = type("C", (), {"now": property(lambda self: now[0])})()
    got = []
    real = lp._on_events

    def spy(evs):
        got.extend(type(e).__name__ for e in evs)
        real(evs)
    lp._on_events = spy
    lp.venue.deliver = lambda ev: None
    lp.ex.on_feed = lambda ev, process=False: None
    lp._process_soon = lambda: None
    lp.mkt_ts = 9_980  # feed on time
    lp._on_price([PriceTick(asset="btcusd", ts=9_900, source="binance", price="1")])
    assert got == ["PriceTick"]
    lp.mkt_ts = 7_000  # feed 3 s late: the tick waits
    lp._on_price([PriceTick(asset="btcusd", ts=9_950, source="binance", price="2")])
    assert got == ["PriceTick"]
    lp._on_events([LevelUpdate(asset="A", ts=9_000, price_u=1, size_u=1, side=0)])
    assert got == ["PriceTick", "LevelUpdate"]  # 9.0 s: not yet
    lp._on_events([LevelUpdate(asset="A", ts=9_960, price_u=1, size_u=1, side=0)])
    assert got == ["PriceTick", "LevelUpdate", "LevelUpdate", "PriceTick"]
    lp._on_price([PriceTick(asset="btcusd", ts=9_990, source="binance", price="3")])
    now[0] = 30_000  # never caught up: released after hold_max_ms
    lp._release()
    assert got[-1] == "PriceTick"


def test_the_price_to_beat_of_running_windows_is_asked_for_at_the_start(tmp_path):
    import time

    lp = LivePaper(tmp_path, ["5m", "1h"], {}, Decimal("100"), record=False)
    got, asked = [], []
    lp._on_price = got.extend
    hour = int(time.time()) // 3600 * 3600

    def fetch(slug):
        asked.append(slug)
        if len(asked) == 1:
            raise OSError("no network yet")
        known = "1h" in slug or len(asked) > 3  # the 5-minute number is not out in the first rounds
        return {"slug": slug, "eventMetadata": {"priceToBeat": 88123.5} if known else {}}

    asyncio.run(asyncio.wait_for(lp._running_windows(fetch, every_s=0.01), 5))
    lp.archive.close()
    assert sorted(ev.asset.split("-")[2] for ev in got) == ["1h", "5m"]
    assert {ev.price_to_beat for ev in got} == {"88123.5"}
    assert f"btc-updown-1h-{hour}" in asked
