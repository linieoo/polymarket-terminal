"""Stops and delays of the exchange: who notices them, what the paper exchange refuses, what the bots do."""

import asyncio
import json
from types import SimpleNamespace

import pytest
from helpers import ASK, UP, exchange, level, snapshot, tick, trade

from polysim import guard
from polysim.api import (InsufficientLiquidityError, RateLimitError, RequestRejectedError, UserInputError,
                         not_placed)
from polysim.engine import ERR_STOPPED, make_order
from polysim.guard import AGAIN_MS, BEFORE_MS, OUTAGE_MS, QUIET_MS, Guard, GuardFile, Notice, Watch, notices_of

T = 1_798_700_000_000  # some time at the end of 2026, ms


def trading(since=T - 600_000, until=T, every=1000):
    """A guard that has heard trades every second."""
    g = Guard()
    for ts in range(since, until + 1, every):
        g.trade(ts)
    return g


# ----------------------------------------------------------- the verdict
def test_a_stop_shows_in_that_nobody_trades_and_the_start_afterwards_is_careful():
    g = trading()
    assert g.why(T) == g.why(T + QUIET_MS - 1) == ""
    assert g.why(T + QUIET_MS) == g.why(T + 900_000) == "exchange_stopped"
    back = T + 900_000
    g.trade(back)
    assert g.stops == [(T, back)]
    for ts in range(back, back + AGAIN_MS, 1000):
        g.trade(ts)
        assert g.why(ts) == "exchange_starting"
    g.trade(back + AGAIN_MS)
    assert g.why(back + AGAIN_MS) == ""
    g.trade(back - 50)  # a trade reported late changes nothing
    assert g.why(back + AGAIN_MS) == "" and len(g.stops) == 1


def test_one_trade_at_the_restart_does_not_make_two_stops_of_one():
    """As from 16 to 21 December: 48 s without a trade, one that slips through, then two minutes for resting orders only."""
    g = trading()
    g.trade(T + 48_000)
    assert g.why(T + 48_000) == "exchange_starting" and g.why(T + 70_000) == "exchange_stopped"
    g.trade(T + 168_000)
    assert g.stops == [(T, T + 168_000)] and g.why(T + 168_000) == "exchange_starting"
    for ts in range(T + 169_000, T + 600_000, 1000):
        g.trade(ts)
    g.trade(T + 700_000)
    assert len(g.stops) == 2  # a later one is another


def test_our_own_lost_connection_is_no_stop():
    g = Guard()
    assert g.why(T) == "exchange_unknown"  # nothing heard yet
    g = trading()
    g.cut(T + 200)
    assert g.why(T + 300) == g.why(T + 60_000) == "exchange_unknown"
    g.trade(T + 61_000)  # back after a minute: others traded all the while, we only didn't hear it
    assert g.stops == [] and g.why(T + 61_000) == "exchange_starting"


def test_late_messages_and_refusals_hold_the_bots_back():
    g = trading()
    assert g.why(T + 100, heard=T - 2900) == "" and g.why(T + 100, heard=T - 2901) == "exchange_late"
    for status, retry, wait in ((503, 120.0, 120_000), (425, None, AGAIN_MS), (429, 1.0, AGAIN_MS), (0, None, AGAIN_MS)):
        g = trading(until=T + 200_000)
        g.refused(T, status, retry)
        assert g.why(T + wait - 1) == "exchange_refuses" and g.why(T + wait) == "", status
    g = trading(until=T + 200_000)
    g.refused(T, 400)  # the order itself was wrong: says nothing about the exchange
    g.answered(T, 2900)
    assert g.why(T) == ""
    g.answered(T, 3100)
    assert g.why(T) == "exchange_refuses" and g.why(T + AGAIN_MS) == ""
    assert g.why(T, T + 3001) == "exchange_late"  # a message from the future: our own clock is wrong
    g.refused(T, 403)  # not from here: waiting does not help
    assert g.why(T + 10 * AGAIN_MS) == "exchange_refuses"


def test_an_announced_stop_counts_from_ten_minutes_before_until_it_is_over():
    start = T + 20 * 60_000
    g = trading(until=start + 30_000)
    g.notices = (Notice("Scheduled Downtime", start, start + 3_600_000),)
    assert g.why(start - BEFORE_MS - 1) == "" and g.why(start - BEFORE_MS) == "exchange_announced"
    assert g.why(start + 20_000) == "exchange_announced"  # late to begin with
    back = start + 11 * 60_000
    for ts in range(back, back + AGAIN_MS + 1, 1000):
        g.trade(ts)
    assert g.stops == [(start + 30_000, back)]
    assert g.why(back + AGAIN_MS) == ""  # over long before the announced end
    g = trading(until=start)
    g.notices = (Notice("Major outage", start - 1000, start + OUTAGE_MS, broken=True),)
    assert g.why(start - 1001) == "" and g.why(start) == "exchange_outage"


SUMMARY = {
    "activeIncidents": [
        {"id": "a", "name": "We are having issue with Polygon", "started": "2026-12-31T04:23:11.000Z", "status": "INVESTIGATING", "impact": "MAJOROUTAGE"},
        {"id": "b", "name": "Degraded email authentication", "started": "2026-12-31T04:00:00.000Z", "status": "MONITORING", "impact": "PARTIALOUTAGE",
         "lastUpdate": {"message": "We are looking into it"}},
        {"id": "c", "name": "Elevated errors", "started": "2026-12-31T04:10:00.000Z", "status": "IDENTIFIED", "impact": "DEGRADEDPERFORMANCE",
         "lastUpdate": {"message": "The exchange is entering cancel-only mode in 2 minutes"}},
        {"id": "d", "name": "Perpetuals are down", "started": "2026-12-31T04:10:00.000Z", "status": "IDENTIFIED", "impact": "MAJOROUTAGE"}],
    "activeMaintenances": [
        {"id": "e", "name": "Scheduled Downtime: Defi Prediction Markets Exchange", "start": "2026-12-31T15:00:00.000Z", "status": "NOTSTARTEDYET", "duration": "30"},
        {"id": "f", "name": "Scheduled maintenance for Perpetuals", "start": "2026-12-31T16:00:00.000Z", "status": "NOTSTARTEDYET", "duration": "60"},
        {"id": "g", "name": "CLOB maintenance (No downtime expected)", "start": "2026-12-31T17:00:00.000Z", "status": "NOTSTARTEDYET", "duration": "60"}]}


def test_what_the_status_page_says_about_trading():
    got = notices_of(SUMMARY)
    assert [(n.name.split()[0], n.broken) for n in got] == [("Scheduled", False), ("We", True), ("Elevated", True)]
    at = guard.when("2026-12-31T15:00:00.000Z")
    assert (got[0].start, got[0].end) == (at, at + 30 * 60_000)
    assert notices_of({"page": {"name": "Polymarket", "status": "UP"}}) == ()


# ------------------------------------------- the file for other programs
def test_the_recorder_writes_down_what_the_others_read(tmp_path):
    path, now = tmp_path / "exchange.json", [T / 1000]
    other = GuardFile(path, clock=lambda: now[0])
    assert other.why() == "exchange_unknown"  # no recorder yet
    page = [SUMMARY]

    def ask():
        if page[0] is None:
            raise OSError("down")
        return page[0]

    w = Watch(trading(), path, ask)
    w.look()
    assert w.write(T)["why"] == "" and other.why() == ""
    assert [n.name for n in guard.notices_in(path)] == [n.name for n in w.guard.notices] and len(w.guard.notices) == 3
    page[0] = None  # the page gives no answer: what it said still counts
    w.look()
    assert len(w.guard.notices) == 3
    now[0] += 31  # the recorder has died: nobody knows
    assert other.why() == "exchange_unknown"
    w.write(T + 31_000)
    assert other.why() == "exchange_stopped"
    w.guard.trade(T + 60_000)
    w.write(T + 60_000)
    row = json.loads(path.read_text())
    assert row["stops"] == [[T, T + 60_000, ""]] and row["since"] == T + 60_000
    again = Watch(Guard(), path, ask)  # after a restart it knows the old stops, but not yet whether the exchange is open
    assert again.write(T + 61_000)["stops"] == [[T, T + 60_000, ""]] and other.why() == "exchange_unknown"
    assert GuardFile(None).why() == ""  # no file named: trade on regardless


def test_a_stop_is_named_after_its_announcement(tmp_path):
    w = Watch(trading(), tmp_path / "x.json")
    w.guard.notices = (Notice("Scheduled Downtime", T + 120_000, T + 1_000_000),)
    w.guard.trade(T + 700_000)
    assert w.write(T + 700_000)["stops"] == [[T, T + 700_000, "Scheduled Downtime"]]


# --------------------------------------------------- the paper exchange
def taker(ex, at, **kw):
    """Seen and sent at ``at``; arrives 50 ms later and is matched 150 ms after that."""
    return ex.submit(make_order("a", UP, "BUY", "0.50", "50", seen_ts=at, send_ts=at, **kw))


def feed(ex, until, since=2000, every=500, **trades):
    """The feed moves on without a trade."""
    for ts in range(since, until + 1, every):
        ex.on_feed(tick(ts))


def halting(**kw):
    ex = exchange(halt_ms=15_000, **kw)
    ex.account("a").deposit(10_000)
    ex.on_feed(snapshot(1000, bids=[("0.40", "1000")], asks=[("0.50", "1000")]))
    ex.on_feed(trade(1000, "0.50", "5"))
    return ex


def replies(ex, o):
    return [r for r in ex.sink.of_type("order_reply") if r["client_order"] == o.order_id]


def test_orders_sent_into_a_stop_are_refused_although_the_book_shows_offers():
    ex = halting()
    early, late = taker(ex, 2000), taker(ex, 10_000)
    feed(ex, 6000)
    assert early.status == "matched"  # a pause of some seconds is usual: not waited for
    feed(ex, 15_500, since=6500)
    assert late.status not in ("matched", "rejected")  # nobody has traded for 14.5 s: wait and see
    feed(ex, 17_000, since=16_000)
    assert late.status == "rejected" and late.reject_reason == ERR_STOPPED
    (r,) = replies(ex, late)
    assert r["http_status"] == 503 and r["ts"] == 10_050
    last = taker(ex, 40_000)
    feed(ex, 41_000, since=17_500)
    assert last.status == "rejected"
    ex.on_feed(trade(42_000, "0.50", "5"))
    assert [(h["start"], h["end"]) for h in ex.sink.of_type("halt")] == [(1000, 42_000)]
    after = taker(ex, 42_100)
    ex.on_feed(trade(42_300, "0.50", "5"))
    feed(ex, 45_000, since=42_500)
    assert after.status == "matched"


def test_a_pause_that_was_none_lets_the_waiting_order_through():
    ex = halting()
    o = taker(ex, 8000)
    feed(ex, 12_000)
    assert o.status not in ("matched", "rejected")
    ex.on_feed(trade(12_100, "0.50", "5"))
    feed(ex, 14_000, since=12_500)
    assert o.status == "matched" and not ex.sink.of_type("halt")


def test_an_order_that_is_held_when_trading_stops_is_refused_too():
    ex = halting()
    o = taker(ex, 5900)  # arrives at 5950, five seconds after the last trade, and is held until 6100
    feed(ex, 17_000)
    assert o.status == "rejected" and o.reject_reason == ERR_STOPPED and replies(ex, o)[0]["ts"] == 6100


def test_nobody_trades_with_our_resting_order_in_a_stop():
    def fills(ex):
        bid = ex.submit(make_order("a", UP, "BUY", "0.45", "20", post_only=True, seen_ts=1000, send_ts=1000))
        feed(ex, 20_000)
        ex.on_feed(level(20_500, ASK, "0.44", "50"))  # an offer under our bid, out of a book that stands still
        feed(ex, 24_000, since=21_000)
        return bid.status, [f["extra"]["cause"] for f in ex.sink.of_type("fill")]

    ex = exchange()
    ex.account("a").deposit(10_000)
    ex.on_feed(snapshot(1000, bids=[("0.40", "100")], asks=[("0.50", "100")]))
    assert fills(ex) == ("matched", ["crossed"])
    assert fills(halting()) == ("live", [])


# -------------------------------------------------------------- the bots
W5 = 1_797_257_400


def lock_bot(**p):
    """A bot of the g family that holds 50 Up shares of a window whose leader has changed."""
    from polysim.runner import LocalBook
    from polysim.strategy import LockTaker
    from polysim.strategy.base import Window
    from polysim.strategy.fair import Fair

    now, why, logs, sent = [(W5 + 240) * 1000], [""], [], []
    b = LockTaker(**{"exit_z": -0.5, "features_ms": 0} | p)
    src = ["chainlink"]
    b.model = SimpleNamespace(ref=SimpleNamespace(primary="chainlink", last={"chainlink": (now[0] - 500, 1.0)}, price=lambda t: (94.0, src[0])))
    b.fair_for = lambda ctx, w: (Fair(p_up=0.2, mean=94.0, sd=10.0, k=100.0, secs_left=50), "official")
    w = Window(slug=f"btc-updown-5m-{W5}", series="5m", start_s=W5, end_s=W5 + 300, market_id="0x05", up="U", down="D")
    b.by_asset = {"U": w, "D": w}
    up = LocalBook()
    up.bids, up.asks, up.ts = {400_000: 100e6}, {420_000: 100e6}, now[0] - 100
    answer = [None]

    async def place(**kw):
        sent.append(kw)
        if isinstance(answer[0], Exception):
            raise answer[0]
        return answer[0]

    async def cancel_orders(order_ids):
        sent.append({"cancel": list(order_ids)})
        if isinstance(answer[0], Exception):
            raise answer[0]
        return SimpleNamespace(canceled=list(order_ids), not_canceled={})

    async def cancel_all():
        sent.append({"cancel": "all"})

    async def balance(**kw):
        return SimpleNamespace(balance=1_000_000_000)

    troubles = []
    ctx = SimpleNamespace(bot_id="g1", now_ms=lambda: now[0], book=lambda tok: up if tok == "U" else LocalBook(), tick=lambda tok: 0.01,
                          host_lag_ms=lambda: 0.0, closed=lambda: why[0], trouble=troubles.append,
                          log=lambda row_type, **f: logs.append((row_type, f)),
                          client=SimpleNamespace(place_market_order=place, place_limit_order=place, cancel_orders=cancel_orders,
                                                 cancel_all=cancel_all, get_balance_allowance=balance))

    def evaluate():
        now[0] += 1000
        up.ts = now[0] - 100
        b.model.ref.last["chainlink"] = (now[0] - 500, 1.0)
        asyncio.run(b._evaluate(ctx, w))

    return SimpleNamespace(bot=b, w=w, ctx=ctx, why=why, src=src, logs=logs, sent=sent, answer=answer, troubles=troubles, evaluate=evaluate)


SOLD = SimpleNamespace(ok=True, status="matched", making_amount=50, taking_amount=20, order_id="o1", message="")


def test_a_bot_waits_through_a_stop_and_takes_its_orders_back():
    x = lock_bot()
    x.w.spent_usd, x.bot.pos["U"] = 25.0, 50.0
    x.bot.orders = {"m1": {"token": "D", "price": 0.3, "size": 10.0, "matched": 0.0, "window": x.w.slug},
                    "m2": {"token": "D", "price": 0.3, "size": 10.0, "matched": 0.0, "window": "another"}}
    x.why[0], x.answer[0] = "exchange_stopped", OSError("no answer")
    x.evaluate()
    assert x.sent == [{"cancel": ["m1"]}] and "m1" in x.bot.orders  # the cancel got no answer: the order still counts
    x.answer[0] = None
    x.evaluate()
    assert len(x.sent) == 1  # asked for again only after some seconds
    for _ in range(5):
        x.evaluate()
    assert x.sent[1:] == [{"cancel": ["m1"]}] and set(x.bot.orders) == {"m2"}
    assert {f["reason"] for t, f in x.logs if t == "decision"} == {"exchange_stopped"}
    x.why[0], x.answer[0] = "", SOLD
    x.evaluate()
    assert x.sent[-1]["side"] == "SELL"  # open again: the rule goes on


def test_before_an_announced_stop_a_bot_still_sells_but_buys_nothing():
    x = lock_bot()
    x.why[0], x.answer[0] = "exchange_announced", SOLD
    x.evaluate()
    assert x.sent == []  # holds nothing
    x.w.spent_usd, x.bot.pos["U"] = 25.0, 50.0
    x.evaluate()
    assert [s["side"] for s in x.sent] == ["SELL"]


def test_no_bot_trades_on_a_price_that_has_gone_quiet():
    x = lock_bot()
    x.w.spent_usd, x.bot.pos["U"], x.src[0] = 25.0, 50.0, "chainlink-stale"
    x.evaluate()
    assert x.sent == [] and x.logs[-1][1]["reason"] == "price_stale"


def test_which_answers_leave_no_doubt():
    sure = [RequestRejectedError("not enough balance", status=400), RequestRejectedError("no orders found to match", status=400),
            RequestRejectedError("cancel-only", status=503, restriction="cancel_only"), RequestRejectedError("restarting", status=425),
            RequestRejectedError("order timed out", status=500), RateLimitError("slow down", retry_after=2.0),
            UserInputError("a price of 1.2"), InsufficientLiquidityError("empty book")]
    unknown = [RequestRejectedError("could not process order", status=500), RequestRejectedError("bad gateway", status=502),
               TimeoutError(), OSError("connection reset")]
    assert [not_placed(e) for e in sure] == [True] * len(sure) and [not_placed(e) for e in unknown] == [False] * len(unknown)


def test_after_a_missing_answer_nothing_is_bought_twice():
    x = lock_bot()
    buy = lambda: asyncio.run(x.bot.buy_now(x.ctx, x.w, "U", 50.0, 0.9, "d1"))
    x.answer[0] = TimeoutError("no answer")
    assert buy() is None and len(x.sent) == 1 and x.troubles == [x.answer[0]]
    assert x.logs[-1][1]["status"] == "unknown" and x.w.unknown
    x.answer[0] = SOLD
    assert buy() is None and len(x.sent) == 1 and x.logs[-1][1]["reason"] == "order_unknown"
    # it had gone through all the same: its trade reaches us and counts
    msg = {"event_type": "trade", "id": "t1", "asset_id": "U", "order_id": "0xlost", "side": "BUY", "size": "60", "price": "0.8",
           "fee": "0.1", "trader_side": "TAKER", "status": "MATCHED"}
    asyncio.run(x.bot.on_user_event(x.ctx, msg))
    assert x.bot.pos["U"] == 60 and x.w.spent_usd == pytest.approx(48) and x.w.buys == 1
    for status in ("MINED", "CONFIRMED"):  # the same trade on its way through the chain
        asyncio.run(x.bot.on_user_event(x.ctx, msg | {"status": status}))
    assert x.bot.pos["U"] == 60
    asyncio.run(x.bot.on_user_event(x.ctx, msg | {"status": "FAILED"}))  # the chain did not take it
    assert x.bot.pos["U"] == 0 and x.bot.cost["U"] == pytest.approx(0) and x.logs[-1][0] == "trade_failed"


def test_a_plain_refusal_is_no_reason_to_stop_buying():
    x = lock_bot()
    x.answer[0] = RequestRejectedError("no orders found to match with FAK order", status=400)
    assert asyncio.run(x.bot.buy_now(x.ctx, x.w, "U", 50.0, 0.9, "d1")) is None and not x.w.unknown
    x.answer[0] = UserInputError("price")
    asyncio.run(x.bot.buy_now(x.ctx, x.w, "U", 50.0, 0.9, "d2"))
    assert len(x.sent) == 2 and len(x.troubles) == 1  # what never left says nothing about the exchange


def test_a_resting_order_without_an_answer_is_taken_back_blindly():
    x = lock_bot()
    x.answer[0] = OSError("connection reset")
    assert asyncio.run(x.bot.bid(x.ctx, x.w, "U", 0.4, 10, "d1")) is None
    assert x.sent[-1] == {"cancel": "all"} and x.w.unknown


# ------------------------------------------------------------- live runs
def test_a_paper_run_waits_while_nobody_trades(tmp_path, monkeypatch):
    """Trades until 0.3 s, then only the book moves: the bot is told within half a second, and its order is refused."""
    from decimal import Decimal

    from polysim.config import SimSettings
    from polysim.events import BookSnapshot, LevelUpdate, TradePrint
    from polysim.latency import LatencyModel
    from polysim.livepaper import LivePaper
    from polysim.units import to_u

    monkeypatch.setattr(guard, "QUIET_MS", 400)
    monkeypatch.setattr(guard, "AGAIN_MS", 0)
    seen, answers = [], []

    class Bot:
        sent = False

        async def on_market_event(self, ctx, ev):
            if not seen or seen[-1] != ctx.closed():
                seen.append(ctx.closed())
            if ctx.closed() == "exchange_stopped" and not self.sent:
                self.sent = True
                try:
                    await ctx.client.place_market_order(token_id="A", side="BUY", amount="5", max_price="0.50")
                except RequestRejectedError as e:
                    answers.append((e.status, str(e)))
                    ctx.trouble(e)

    lp = LivePaper(tmp_path, ["5m"], {"b": Bot()}, Decimal("100"), record=False, latency=LatencyModel(fixed_ms=20),
                   settings=SimSettings(resolve_guard_ms=50, halt_ms=400, halt_soon_ms=200), guard=Guard())
    lp.ex.register_market("0xc", ("A", "B"))

    async def main():
        lp.loop = asyncio.get_running_loop()
        lp.clock.loop = lp.loop
        t0 = lp.clock.now
        lp._on_events([BookSnapshot(asset="A", ts=t0, ingest=1, bids=[], asks=[(to_u("0.50"), to_u("100"))])])
        for i in range(1, 24):
            await asyncio.sleep(0.05)
            t = lp.clock.now
            lp._on_events([LevelUpdate(asset="A", ts=t, ingest=2 * i, side="BUY", price_u=to_u("0.01"), size_u=to_u(str(10 + i)), epoch="e", seq=i)])
            if t - t0 < 300:
                lp._on_events([TradePrint(asset="A", ts=t, ingest=2 * i + 1, price_u=to_u("0.50"), size_u=to_u("5"), side="BUY")])
        await asyncio.sleep(0.1)

    asyncio.run(main())
    lp.archive.close()
    assert seen[:3] == ["exchange_unknown", "", "exchange_stopped"]
    assert answers == [(503, ERR_STOPPED)] and lp.venue.guard.until > 0
    assert lp.ex.account("b").cash == Decimal("100")


def test_the_recorder_listens_for_trades_in_every_window(tmp_path):
    import time

    from polysim.recorder import Recorder

    now = int(time.time() * 1000)
    rec = Recorder(tmp_path / "raw", ["5m"], write_files=False, watch=Watch(Guard(), tmp_path / "exchange.json"))
    rec._on_frame(json.dumps({"event_type": "price_change", "market": "0xc", "timestamp": str(now), "price_changes": []}), time.time_ns())
    assert rec.watch.guard.traded is None
    rec._on_frame(json.dumps([{"event_type": "last_trade_price", "asset_id": "A", "market": "0xc", "price": "0.5", "size": "5", "side": "BUY",
                               "timestamp": str(now)}]), time.time_ns())
    rec.archive.close()
    assert rec.watch.guard.traded == now and rec.watch.write(now)["why"] == "exchange_starting"
