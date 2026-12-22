"""Async bots on the paper exchange, through the SDK-shaped client.

Archive: market A/B; a book at exchange 1000 received at 1040 (40 ms feed
delay). Legs are fixed at 50 ms each way, signing takes 1 ms.
"""

import asyncio
import json
from decimal import Decimal

import pytest

from polysim.api import RequestRejectedError, UserInputError
from polysim.config import SimSettings
from polysim.engine import SimExchange
from polysim.latency import LatencyModel
from polysim.runner import replay_bots
from polysim.telemetry import MemorySink

MARKET = {"slug": "btc-updown-5m-1", "conditionId": "0xc", "clobTokenIds": "[\"A\", \"B\"]",
          "outcomes": "[\"Up\", \"Down\"]"}


def frame(recv_ms, msg):
    return {"recv_ns": recv_ms * 1_000_000, "conn": 1, "raw": json.dumps(msg)}


def book(ts, bids=(), asks=(), asset="A"):
    return {"event_type": "book", "asset_id": asset, "market": "0xc", "timestamp": str(ts),
            "bids": [{"price": p, "size": s} for p, s in bids], "asks": [{"price": p, "size": s} for p, s in asks]}


def change(ts, price, size, side, asset="A"):
    return {"event_type": "price_change", "market": "0xc", "timestamp": str(ts),
            "price_changes": [{"asset_id": asset, "price": price, "size": size, "side": side, "hash": "h"}]}


def ltp(ts, price, size, side, asset="A"):
    return {"event_type": "last_trade_price", "asset_id": asset, "market": "0xc", "price": price, "size": size,
            "side": side, "timestamp": str(ts)}


def archive(tmp_path, frames):
    p = tmp_path / "market-20261214-12.jsonl"
    lines = [{"ctl": "market", "slug": MARKET["slug"], "market": MARKET}] + frames
    p.write_text("\n".join(json.dumps(x) for x in lines) + "\n")
    return [p]


def run(paths, bots, **kw):
    ex = SimExchange(SimSettings(), LatencyModel(fixed_ms=50), MemorySink(), mode="replay")
    return asyncio.run(replay_bots(paths, bots, ex=ex, **kw))


def clock_frames(start, end, step=100):
    """Harmless far-away level changes that keep the feed moving."""
    return [frame(t + 40, change(t, "0.01", str(1000 + t % 97), "BUY")) for t in range(start, end, step)]


def test_market_buy_answer_arrives_after_match_plus_the_leg_back(tmp_path):
    paths = archive(tmp_path, [frame(1040, book(1000, bids=[("0.48", "100")], asks=[("0.50", "100")]))]
                    + clock_frames(1100, 3000))
    log = []

    class Taker:
        async def on_market_event(self, ctx, ev):
            if ev.asset == "A" and ev.ts == 1000:
                t0 = ctx.now_ms()
                resp = await ctx.client.place_market_order(token_id="A", side="BUY", amount="10", max_price="0.55")
                log.append((t0, ctx.now_ms(), resp))

    ex = run(paths, {"t": Taker()})
    (t0, t1, resp), = log
    # received 1040, sent 1041, arrives 1091, matched 1241 (150 ms delay), answer 1291
    assert (t0, t1) == (1040, 1291)
    assert resp.ok and resp.status == "matched" and resp.taking_amount == Decimal("20")
    assert resp.making_amount == Decimal("10")
    (r,) = ex.sink.of_type("race")
    assert r["seen_ts"] == 1000 and r["feed_delay_ms"] == 40 and r["match_ts"] == 1241


def test_rejections_raise_like_the_sdk(tmp_path):
    paths = archive(tmp_path, [frame(1040, book(1000, asks=[("0.50", "100")]))] + clock_frames(1100, 3000))
    caught = {}

    class Bot:
        async def on_start(self, ctx):
            pass

        async def on_market_event(self, ctx, ev):
            if ev.ts != 1000:
                return
            try:
                await ctx.client.place_limit_order(token_id="A", price="0.505", size="10", side="BUY")
            except UserInputError as e:
                caught["tick"] = str(e)
            try:
                await ctx.client.place_limit_order(token_id="A", price="0.40", size="2", side="BUY")
            except RequestRejectedError as e:
                caught["size"] = (e.status, str(e), ctx.now_ms())
            try:  # no shares to sell
                await ctx.client.place_market_order(token_id="A", side="SELL", shares="10", min_price="0.40")
            except RequestRejectedError as e:
                caught["sell"] = (e.code, str(e))

    run(paths, {"b": Bot()})
    assert "tick grid" in caught["tick"]
    status, msg, t = caught["size"]
    assert status == 400 and msg.endswith("lower than the minimum: 5") and t == 1040 + 1 + 50 + 50
    assert caught["sell"] == ("not_enough_balance", "not enough balance / allowance: the balance is not enough "
                                                    "-> balance: 0, required amount: 10000000")


def test_market_orders_need_a_price_on_the_markets_step_like_in_the_sdk(tmp_path):
    step = {"event_type": "tick_size_change", "asset_id": "A", "market": "0xc", "old_tick_size": "0.01",
            "new_tick_size": "0.001", "timestamp": "1500"}
    paths = archive(tmp_path, [frame(1040, book(1000, bids=[("0.89", "100")], asks=[("0.94", "100")])), frame(1540, step),
                               frame(1640, change(1600, "0.934", "50", "SELL"))] + clock_frames(1700, 3000))
    seen = []

    class Bot:
        async def on_market_event(self, ctx, ev):
            if ev.ts in (1000, 1600):
                try:
                    r = await ctx.client.place_market_order(token_id="A", side="BUY", amount="10", max_price="0.934")
                    seen.append((ctx.tick("A"), r.status, str(r.making_amount / r.taking_amount)[:5]))
                except UserInputError as e:
                    seen.append((ctx.tick("A"), str(e)))

    run(paths, {"b": Bot()})
    assert seen == [(0.01, "max_price 0.934 is not on the tick grid 0.01."), (0.001, "matched", "0.934")]


def test_a_bot_exception_is_raised_after_the_run(tmp_path):
    paths = archive(tmp_path, [frame(1040, book(1000, asks=[("0.50", "30")]))] + clock_frames(1100, 1300))

    class Buggy:
        async def on_market_event(self, ctx, ev):
            raise ValueError("boom")

    with pytest.raises(RuntimeError, match="boom"):
        run(paths, {"x": Buggy()})


def test_fok_that_loses_the_race_comes_back_canceled(tmp_path):
    frames = [frame(1040, book(1000, asks=[("0.50", "30")])),
              frame(1140, change(1100, "0.50", "0", "SELL"))] + clock_frames(1200, 3000)
    paths = archive(tmp_path, frames)
    out = []

    class Bot:
        async def on_market_event(self, ctx, ev):
            if ev.ts == 1000:
                out.append(await ctx.client.place_market_order(token_id="A", side="BUY", amount="10",
                                                               max_price="0.50", order_type="FOK"))

    run(paths, {"b": Bot()})
    (resp,) = out
    assert not resp.ok and resp.code == "canceled"


def test_maker_gets_filled_and_hears_it_on_the_user_channel(tmp_path):
    frames = [frame(1040, book(1000, bids=[("0.45", "100")], asks=[("0.55", "100")]))] + clock_frames(1100, 1500) + [
        # someone sells 120 into the bids at 2000: the 100 ahead of us, then 20 of ours
        frame(2040, ltp(2000, "0.45", "120", "SELL")),
        frame(2041, change(2000, "0.45", "0", "BUY")),
    ] + clock_frames(2100, 4000)
    paths = archive(tmp_path, frames)
    seen = []

    class Maker:
        placed = None

        async def on_market_event(self, ctx, ev):
            if ev.ts == 1000:
                self.placed = await ctx.client.place_limit_order(token_id="A", price="0.45", size="20", side="BUY")
                orders = [o async for o in ctx.client.list_open_orders(token_id="A")]
                seen.append(("open", [(o.id, o.status, o.outcome) for o in orders]))

        async def on_user_event(self, ctx, msg):
            seen.append((msg["event_type"], msg.get("type") or msg.get("status"), ctx.now_ms()))

    m = Maker()
    run(paths, {"m": m})
    assert m.placed.ok and m.placed.status == "live"
    assert ("open", [(m.placed.order_id, "LIVE", "Up")]) in seen
    trades = [x for x in seen if x[0] == "trade"]
    assert trades and trades[0][1] == "MATCHED" and trades[0][2] == 2000 + 50  # user feed 50 ms


def test_cancel_and_balance(tmp_path):
    paths = archive(tmp_path, [frame(1040, book(1000, bids=[("0.45", "100")], asks=[("0.55", "100")]))]
                    + clock_frames(1100, 3000))
    out = {}

    class Bot:
        async def on_market_event(self, ctx, ev):
            if ev.ts != 1000:
                return
            r = await ctx.client.place_limit_order(token_id="A", price="0.40", size="10", side="BUY")
            out["cancel"] = await ctx.client.cancel_order(order_id=r.order_id)
            out["again"] = await ctx.client.cancel_order(order_id=r.order_id)
            out["bal"] = await ctx.client.get_balance_allowance(asset_type="COLLATERAL")
            await ctx.sleep(250)
            out["t"] = ctx.now_ms()

    run(paths, {"b": Bot()})
    assert out["cancel"].canceled and not out["cancel"].not_canceled
    assert out["again"].not_canceled
    assert out["bal"].balance == 1000 * 1_000_000


def test_two_bots_the_earlier_arrival_gets_the_shares(tmp_path):
    paths = archive(tmp_path, [frame(1040, book(1000, asks=[("0.50", "30")]))] + clock_frames(1100, 3000))
    got = {}

    class Fast:
        async def on_market_event(self, ctx, ev):
            if ev.ts == 1000:
                got["fast"] = await ctx.client.place_market_order(token_id="A", side="BUY", amount="15",
                                                                  max_price="0.50")

    class Slow:
        async def on_market_event(self, ctx, ev):
            if ev.ts == 1000:
                await ctx.sleep(5)  # thinks 5 ms longer
                try:
                    got["slow"] = await ctx.client.place_market_order(token_id="A", side="BUY", amount="15",
                                                                      max_price="0.50")
                except RequestRejectedError as e:
                    got["slow"] = e

    run(paths, {"fast": Fast(), "slow": Slow()})
    assert got["fast"].ok and got["fast"].taking_amount == Decimal("30")
    assert not getattr(got["slow"], "ok", False)


def test_a_bot_awaiting_something_else_is_reported(tmp_path):
    paths = archive(tmp_path, [frame(1040, book(1000, asks=[("0.50", "30")]))] + clock_frames(1100, 1300))

    class Bad:
        async def on_market_event(self, ctx, ev):
            await asyncio.Event().wait()  # never set: only a real-world event could end it

    with pytest.raises(RuntimeError, match="outside the paper venue"):
        run(paths, {"x": Bad()}, settle_timeout_s=0.2)


def test_replay_command_runs_the_example_bots(tmp_path, capsys):
    from polysim.replaycli import main
    start = 1797249600
    market = {**MARKET, "slug": f"btc-updown-5m-{start}"}
    t0 = start * 1000 + 1000
    frames = [frame(t0 + 40, book(t0, bids=[("0.48", "100")], asks=[("0.50", "100")]))]
    frames += [frame(t + 40, change(t, "0.47", str(100 + t % 13), "BUY")) for t in range(t0 + 100, t0 + 60_000, 100)]
    p = tmp_path / "market-20261214-12.jsonl"
    p.write_text("\n".join(json.dumps(x) for x in [{"ctl": "market", "slug": market["slug"], "market": market}] + frames))
    main([str(p), "--bot", "polysim.bots.examples:ProbeTaker", "--bot", "polysim.bots.examples:QuoteMaker=maker",
          "--feed-delay-ms", "20", "--out", str(tmp_path / "t.jsonl")])
    out = json.loads(capsys.readouterr().out)
    assert out["bots"]["ProbeTaker"]["telemetry"]["answer:matched"] == 2  # at 0 s and 30 s
    assert out["bots"]["maker"]["telemetry"]["answer:live"] >= 1
    assert (tmp_path / "t.jsonl").stat().st_size > 0


def test_price_ticks_reach_the_bot_when_received(tmp_path):
    paths = archive(tmp_path, [frame(1040, book(1000, asks=[("0.50", "100")]))] + clock_frames(1100, 3000))
    pp = tmp_path / "prices-20261214-12.jsonl"
    cb = {"type": "ticker", "product_id": "BTC-USD", "price": "101234.56", "time": "1970-01-01T00:00:01.500000Z",
          "last_size": "0.01"}
    bn = {"e": "aggTrade", "T": 1600, "p": "101230.10", "q": "0.2"}
    pp.write_text("\n".join(json.dumps(x) for x in [
        {"recv_ns": 1_520 * 1_000_000, "src": "coinbase", "raw": json.dumps(cb)},
        {"recv_ns": 1_650 * 1_000_000, "src": "binance", "raw": json.dumps(bn)}]) + "\n")
    seen = []

    class Bot:
        async def on_market_event(self, ctx, ev):
            if type(ev).__name__ == "PriceTick":
                seen.append((ev.source, ev.price, ev.ts, ctx.now_ms(), ctx.seen_ts))

    ex = SimExchange(SimSettings(), LatencyModel(fixed_ms=50), MemorySink(), mode="replay")
    asyncio.run(replay_bots(paths, {"b": Bot()}, ex=ex, price_paths=[pp]))
    assert seen[0][:4] == ("coinbase", "101234.56", 1500, 1520)
    assert seen[1][:4] == ("binance", "101230.10", 1600, 1650)
    assert seen[1][4] <= 1600  # price clocks don't move the exchange-time "seen"


def _prices(tmp_path, recv_ms_list):
    pp = tmp_path / "prices-20261214-12.jsonl"
    lines = []
    for t in recv_ms_list:
        cb = {"type": "ticker", "product_id": "BTC-USD", "price": "101234.56",
              "time": f"1970-01-01T00:00:{t // 1000:02d}.{t % 1000:03d}000Z", "last_size": "0.01"}
        lines.append({"recv_ns": t * 1_000_000, "src": "coinbase", "raw": json.dumps(cb)})
    pp.write_text("\n".join(json.dumps(x) for x in lines) + "\n")
    return [pp]


def test_a_lagging_recording_is_read_ahead_by_exchange_time(tmp_path):
    # The recording ran 30 s late: the ask at 0.10 was gone at exchange time 2000
    # (replaced by 0.20), but that only reached the recorder at 32000. A bot on a
    # 20 ms feed must see 0.20 at 3000, and the exchange must not sell it 0.10.
    lag = 30_000
    frames = [frame(1040, book(1000, asks=[("0.10", "100")])),
              frame(2000 + lag, change(2000, "0.10", "0", "SELL")),
              frame(2000 + lag, change(2000, "0.20", "100", "SELL"))]
    frames += [frame(t + lag, change(t, "0.01", str(1000 + t % 97), "BUY")) for t in range(2100, 20000, 100)]
    paths = archive(tmp_path, frames)
    seen = {}

    class Bot:
        async def on_market_event(self, ctx, ev):
            if type(ev).__name__ != "PriceTick" or seen:
                return
            seen["ask"] = ctx.book("A").best_ask
            try:
                resp = await ctx.client.place_market_order(token_id="A", side="BUY", amount="5", max_price="0.15")
                seen["ok"] = resp.ok
            except RequestRejectedError as e:
                seen["ok"] = False
                seen["err"] = str(e)

    ex = SimExchange(SimSettings(), LatencyModel(fixed_ms=50), MemorySink(), mode="replay")
    asyncio.run(replay_bots(paths, {"b": Bot()}, ex=ex, price_paths=_prices(tmp_path, [3000]), feed_delay_ms=20))
    assert seen["ask"] == 200_000
    assert seen["ok"] is False
    assert not ex.sink.of_type("fill")


def test_orders_arriving_in_a_feed_hole_are_refused_and_the_hole_is_logged(tmp_path):
    frames = [frame(1040, book(1000, asks=[("0.50", "100")]))] + clock_frames(1100, 3000) + [
        {"recv_ns": 3_050 * 1_000_000, "ctl": "disconnected", "conn": 1},
        {"recv_ns": 8_000 * 1_000_000, "ctl": "connected", "conn": 2},
        frame(8_040, book(8_000, asks=[("0.50", "100")]))] + clock_frames(8_100, 10_000)
    paths = archive(tmp_path, frames)
    out = []

    class Bot:
        async def on_market_event(self, ctx, ev):
            if ev.ts not in (2900, 8100):
                return
            if ev.ts == 2900:
                await ctx.sleep(1000)  # now 3940: the recording has nothing from 2900 to 8000
            try:
                resp = await ctx.client.place_market_order(token_id="A", side="BUY", amount="5", max_price="0.55")
                out.append((ev.ts, resp.ok, ""))
            except RequestRejectedError as e:
                out.append((ev.ts, False, str(e)))

    ex = run(paths, {"b": Bot()})
    assert out[0][0] == 2900 and not out[0][1] and "feed gap" in out[0][2]
    assert out[1][:2] == (8100, True)  # the next full book closed the hole
    (g,) = ex.sink.of_type("feed_gap")
    assert (g["slug"], g["start"], g["end"], g["kind"]) == ("btc-updown-5m-1", 2900, 8000, "disconnect")


def test_a_disconnect_after_the_window_closed_opens_no_hole(tmp_path):
    # btc-updown-5m-1 closes at 301 s; the link drops at 305 s and never sends its book again
    frames = [frame(1040, book(1000, asks=[("0.50", "100")]))] + clock_frames(1100, 304_000, step=1000) + [
        {"recv_ns": 305_000 * 1_000_000, "ctl": "disconnected", "conn": 1},
        {"recv_ns": 306_000 * 1_000_000, "ctl": "connected", "conn": 2}]
    ex = run(archive(tmp_path, frames), {})
    assert not ex.sink.of_type("feed_gap")


def test_isolated_bots_each_see_the_whole_book(tmp_path):
    paths = archive(tmp_path, [frame(1040, book(1000, asks=[("0.50", "30")]))] + clock_frames(1100, 3000))
    got = {}

    def taker(name, delay):
        class T:
            async def on_market_event(self, ctx, ev):
                if ev.ts == 1000:
                    await ctx.sleep(delay)
                    got[name] = await ctx.client.place_market_order(token_id="A", side="BUY", amount="15",
                                                                    max_price="0.50")
        return T()

    ex = SimExchange(SimSettings(isolated_bots=True), LatencyModel(fixed_ms=50), MemorySink(), mode="replay")
    asyncio.run(replay_bots(paths, {"fast": taker("fast", 0), "slow": taker("slow", 5)}, ex=ex))
    assert got["fast"].ok and got["slow"].ok
    assert got["fast"].taking_amount == got["slow"].taking_amount == Decimal("30")
    races = {r["bot_id"]: r for r in ex.sink.of_type("race")}
    assert races["slow"]["outcome"] == "WON" and races["slow"]["lost_to_bots_u"] == 0


def test_isolated_makers_queue_as_if_alone(tmp_path):
    frames = [frame(1040, book(1000, bids=[("0.45", "100")], asks=[("0.55", "100")]))] + clock_frames(1100, 1500) + [
        frame(2040, ltp(2000, "0.45", "120", "SELL")),
        frame(2041, change(2000, "0.45", "0", "BUY")),
    ] + clock_frames(2100, 4000)

    class Maker:
        async def on_market_event(self, ctx, ev):
            if ev.ts == 1000:
                await ctx.client.place_limit_order(token_id="A", price="0.45", size="20", side="BUY")

    def maker_fills(isolated):
        ex = SimExchange(SimSettings(isolated_bots=isolated), LatencyModel(fixed_ms=50), MemorySink(), mode="replay")
        asyncio.run(replay_bots(archive(tmp_path, frames), {"m1": Maker(), "m2": Maker()}, ex=ex))
        return {b: sum(f["size_u"] for f in ex.sink.of_type("fill") if f["bot_id"] == b) for b in ("m1", "m2")}

    # together: the 20 that got past the real queue fill the first paper order only
    assert sorted(maker_fills(False).values()) == [0, 20_000_000]
    # isolated: each bot is alone behind the real 100
    assert maker_fills(True) == {"m1": 20_000_000, "m2": 20_000_000}


def test_vary_expands_a_bot_into_one_per_combination():
    from polysim.replaycli import expand_variants
    out = expand_variants(["polysim.strategy.bots:LateTaker=a3", "polysim.strategy.bots:ChainArb=c3"],
                          ["a3.max_order_usd=20", "c3.lock_edge_min=0.02"],
                          ["a3.edge_min=0.01,0.03", "a3.only_last_s=60,90"])
    ids = [b for _, b, _ in out]
    assert ids == ["a3[edge_min=0.01,only_last_s=60]", "a3[edge_min=0.01,only_last_s=90]",
                   "a3[edge_min=0.03,only_last_s=60]", "a3[edge_min=0.03,only_last_s=90]", "c3"]
    assert out[3][2] == {"max_order_usd": "20", "edge_min": "0.03", "only_last_s": "90"}
    assert out[4][2] == {"lock_edge_min": "0.02"}


def test_venue_coalesces_level_updates_to_bot_handlers_but_not_the_view():
    from polysim.events import LevelUpdate
    from polysim.runner import PaperVenue
    calls = []

    class Bot:
        def on_market_event_sync(self, ctx, ev):
            calls.append(ev.price_u)
            return False

    class Clock:
        now = 1_000

    venue = PaperVenue.__new__(PaperVenue)
    venue.book_coalesce_ms = 20
    venue._book_sent = {}
    venue.now_ms = lambda: Clock.now

    class View:
        n = 0

        def received(self, ev, now):
            View.n += 1
    venue.view = View()
    ctx = type("C", (), {"view": venue.view})()
    venue._targets = lambda: [(None, ctx, Bot().on_market_event_sync, None)]
    for i in range(5):
        Clock.now = 1_000 + 7 * i
        venue.deliver(LevelUpdate(asset="A", ts=Clock.now, price_u=i, size_u=1, side=0))
    assert View.n == 5 and calls == [0, 3]
