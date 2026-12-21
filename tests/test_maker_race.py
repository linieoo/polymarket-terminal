"""Queue position, fills and cancel races for resting paper orders."""

from decimal import Decimal

from helpers import ASK, BID, DOWN, UP, exchange, level, resolved, snapshot, tick, trade
from polysim.engine import make_order
from polysim.units import to_u


def post(ex, price="0.49", size="50", bot="m", send=1050, post_only=True, side="BUY"):
    ex.account(bot).deposit(Decimal("1000"))
    return ex.submit(make_order(bot, UP, side, price, size, post_only=post_only, seen_ts=send - 10, send_ts=send))


def test_queue_ahead_is_eaten_before_we_fill():
    ex = exchange()
    ex.on_feed(snapshot(1000, bids=[("0.49", "200")], asks=[("0.51", "100")]))
    o = post(ex)  # arrives 1100 behind 200
    for ev in (trade(1200, "0.49", "150", "SELL"), level(1200, BID, "0.49", "50"),
               trade(1300, "0.49", "100", "SELL"), level(1300, BID, "0.49", "0"), tick(2000)):
        ex.on_feed(ev)
    assert o.queue_ahead_u == 0
    assert o.filled_u == to_u("50")
    f = [x for x in ex.fills if x.order_id == o.order_id][0]
    assert f.ts == 1300 and f.liquidity == "maker"
    assert f.extra["queue_ahead_before_u"] == to_u("50")


def test_orders_added_after_us_are_behind():
    ex = exchange()
    ex.on_feed(snapshot(1000, bids=[("0.49", "100")], asks=[("0.51", "100")]))
    o = post(ex)
    for ev in (level(1200, BID, "0.49", "400"),  # 300 joins behind
               trade(1300, "0.49", "120", "SELL"), level(1300, BID, "0.49", "280"), tick(2000)):
        ex.on_feed(ev)
    assert o.filled_u == to_u("20")


def test_pessimistic_cancels_come_from_behind():
    ex = exchange(queue_model="pessimistic")
    ex.on_feed(snapshot(1000, bids=[("0.49", "100")], asks=[("0.51", "100")]))
    o = post(ex)
    for ev in (level(1200, BID, "0.49", "300"), level(1300, BID, "0.49", "150"), tick(2000)):
        ex.on_feed(ev)
    assert o.queue_ahead_u == to_u("100") and o.behind_u == to_u("50")


def test_optimistic_cancels_come_from_ahead():
    ex = exchange(queue_model="optimistic")
    ex.on_feed(snapshot(1000, bids=[("0.49", "100")], asks=[("0.51", "100")]))
    o = post(ex)
    for ev in (level(1200, BID, "0.49", "300"), level(1300, BID, "0.49", "150"), tick(2000)):
        ex.on_feed(ev)
    assert o.queue_ahead_u == 0 and o.behind_u == to_u("150")


def test_trade_through_our_price_fills_us():
    ex = exchange()
    ex.on_feed(snapshot(1000, bids=[("0.48", "100")], asks=[("0.51", "100")]))
    o = post(ex, price="0.49")  # improves the best bid, queue empty
    for ev in (trade(1200, "0.48", "30", "SELL"), level(1200, BID, "0.48", "70"), tick(2000)):
        ex.on_feed(ev)
    assert o.filled_u == to_u("30")


def test_picked_off_before_cancel_lands():
    ex = exchange()
    ex.on_feed(snapshot(1000, bids=[("0.48", "100")], asks=[("0.51", "100")]))
    o = post(ex, price="0.49")
    ex.on_feed(tick(1150))
    ex.cancel("m", o.order_id, 1180)  # lands at 1230
    for ev in (trade(1220, "0.48", "100", "SELL"), level(1220, BID, "0.48", "0"), tick(2000)):
        ex.on_feed(ev)
    assert o.filled_u == to_u("50")
    assert o.status == "matched"


def test_cancel_in_time():
    ex = exchange()
    ex.on_feed(snapshot(1000, bids=[("0.48", "100")], asks=[("0.51", "100")]))
    o = post(ex, price="0.49")
    ex.on_feed(tick(1150))
    ex.cancel("m", o.order_id, 1180)  # lands at 1230
    for ev in (trade(1240, "0.48", "100", "SELL"), level(1240, BID, "0.48", "0"), tick(2000)):
        ex.on_feed(ev)
    assert o.filled_u == 0 and o.status == "cancelled"
    assert ex.account("m").reserved_cash == 0


def test_post_only_rejected_if_book_moved_into_us():
    ex = exchange()
    ex.on_feed(snapshot(1000, bids=[("0.48", "100")], asks=[("0.51", "100")]))
    ex.on_feed(level(1080, ASK, "0.49", "10"))  # before our 1100 arrival
    o = post(ex, price="0.49")
    ex.on_feed(tick(2000))
    assert o.status == "rejected" and "post-only" in o.reject_reason


def test_bot_taker_fills_bot_maker():
    ex = exchange()
    ex.on_feed(snapshot(1000, bids=[("0.48", "100")], asks=[("0.52", "100")]))
    ex.account("maker").positions_u[UP] = to_u("100")  # give it shares to sell
    mk = post(ex, price="0.51", side="SELL", post_only=True, bot="maker")
    ex.account("taker").deposit(Decimal("100"))
    tk = ex.submit(make_order("taker", UP, "BUY", "0.51", "20", order_type="FAK", seen_ts=1150, send_ts=1160))
    ex.on_feed(tick(4000))
    assert tk.filled_u == to_u("20")
    assert mk.filled_u == to_u("20")
    f = [x for x in ex.fills if x.order_id == tk.order_id][0]
    assert f.source == "bot" and f.counterparty_bot == "maker"


def test_self_trade_cancels_taker_remainder():
    ex = exchange()
    ex.on_feed(snapshot(1000, bids=[("0.48", "100")], asks=[("0.52", "100")]))
    ex.account("x").positions_u[UP] = to_u("100")
    mk = post(ex, price="0.51", side="SELL", bot="x")
    tk = ex.submit(make_order("x", UP, "BUY", "0.52", "20", order_type="GTC", seen_ts=1150, send_ts=1160))
    ex.on_feed(tick(4000))
    assert tk.filled_u == 0 and tk.status == "cancelled"
    assert mk.filled_u == 0


def test_settlement_pays_winners():
    ex = exchange()
    ex.on_feed(snapshot(1000, asks=[("0.50", "100")]))
    ex.account("a").deposit(Decimal("100"))
    ex.submit(make_order("a", UP, "BUY", "0.50", "10", order_type="FAK", seen_ts=1000, send_ts=1010))
    ex.on_feed(tick(4000))
    cash_before = ex.account("a").cash
    ex.on_feed(resolved(5000, UP))
    assert ex.account("a").cash == cash_before + Decimal(10)
    assert ex.account("a").positions_u[UP] == 0


def test_new_ask_crossing_a_paper_bid_fills_it_once():
    ex = exchange()
    ex.on_feed(snapshot(1000, bids=[("0.48", "100")], asks=[("0.51", "100")]))
    o = post(ex)  # bid 0.49, rests at 1100 as the best bid
    for ev in (level(1300, ASK, "0.49", "30"),  # would have matched our bid
               trade(1350, "0.49", "30"), level(1350, ASK, "0.49", "0"),  # someone lifts that ask
               tick(2000)):
        ex.on_feed(ev)
    assert o.filled_u == to_u("30")
    f = [x for x in ex.fills if x.order_id == o.order_id][0]
    # next to our bid that ask is marketable: the exchange holds it 150 ms first
    assert f.ts == 1450 and f.extra["cause"] == "crossed" and f.price_u == to_u("0.49")


def test_a_cancel_in_time_escapes_the_held_crossing_order():
    for sent, filled in ((1390, "0"), (1405, "30")):  # 50 ms leg: lands before / after 1450
        ex = exchange()
        ex.on_feed(snapshot(1000, bids=[("0.48", "100")], asks=[("0.51", "100")]))
        o = post(ex)
        ex.on_feed(level(1300, ASK, "0.49", "30"))
        ex.cancel("m", o.order_id, send_ts=sent)
        ex.on_feed(tick(2000))
        assert o.filled_u == to_u(filled)


def test_the_rest_of_a_taker_order_fills_at_once():
    ex = exchange()
    ex.on_feed(snapshot(1000, bids=[("0.48", "100")], asks=[("0.51", "100")]))
    o = post(ex)  # best bid 0.49
    # a seller goes through 0.48 (100 sold) and the rest of the order stays at 0.48
    for ev in (trade(1300, "0.48", "100", "SELL"), level(1300, BID, "0.48", "0"), level(1300, ASK, "0.48", "20"),
               tick(2000)):
        ex.on_feed(ev)
    fills = [x for x in ex.fills if x.order_id == o.order_id]
    assert {x.ts for x in fills} == {1300} and o.filled_u == to_u("50")


def test_an_order_placed_after_the_crossing_one_is_not_hit_by_it():
    ex = exchange()
    ex.on_feed(snapshot(1000, bids=[("0.45", "100")], asks=[("0.51", "100")]))
    ex.on_feed(level(1080, ASK, "0.49", "30"))
    ex.on_feed(level(1090, ASK, "0.49", "0"))  # gone before our bid arrives at 1100
    o = post(ex)
    ex.on_feed(tick(2000))
    assert o.status == "live" and o.filled_u == 0


def test_paper_makers_keep_time_priority_among_bots():
    ex = exchange()
    ex.on_feed(snapshot(1000, bids=[("0.49", "100")], asks=[("0.51", "100")]))
    a = post(ex, size="30", bot="a", send=1050)  # rests 1100 behind 100
    b = post(ex, size="40", bot="b", send=1150)  # rests 1200 behind 100 real + a
    for ev in (trade(1300, "0.49", "150", "SELL"), level(1300, BID, "0.49", "0"), tick(2000)):
        ex.on_feed(ev)
    # 150 sold: 100 real, then a's 30, then 20 for b
    assert a.filled_u == to_u("30")
    assert b.filled_u == to_u("20")


def test_queue_ahead_never_exceeds_displayed_size():
    ex = exchange(queue_model="pessimistic")
    ex.on_feed(snapshot(1000, bids=[("0.49", "100")], asks=[("0.51", "100")]))
    o = post(ex)
    for ev in (level(1200, BID, "0.49", "10"), tick(2000)):  # 90 cancelled, nobody behind us
        ex.on_feed(ev)
    assert o.queue_ahead_u == to_u("10")


def test_maker_queue_moves_on_trades_printed_on_the_other_token():
    ex = exchange()
    ex.on_feed(snapshot(1000, bids=[("0.49", "100")], asks=[("0.51", "100")]))
    ex.on_feed(snapshot(1000, bids=[("0.49", "100")], asks=[("0.51", "100")], asset=DOWN))
    o = post(ex)  # Up bid 0.49 behind 100 (= Down ask 0.51)
    # a Down buyer lifts 130 Down asks at 0.51: 100 real ahead of us, then 30 of ours
    for ev in (trade(1300, "0.51", "130", "BUY", asset=DOWN), tick(2000)):
        ex.on_feed(ev)
    assert o.filled_u == to_u("30")


def test_book_history_of_a_long_resolved_market_is_forgotten():
    ex = exchange()
    ex.on_feed(snapshot(1000, bids=[("0.49", "100")], asks=[("0.51", "100")]))
    ex.on_feed(trade(1200, "0.51", "10"))
    ex.on_feed(resolved(5000, UP))
    ex.on_feed(tick(300_000))
    assert any(k[0] in (UP, DOWN) for k in ex.hist.levels)
    m = ex.asset_market[UP]
    assert m.resolved and not m.forgotten
    ex.on_feed(tick(700_000))  # over ten minutes after the resolution
    assert m.forgotten
    assert not any(k[0] in (UP, DOWN) for k in ex.hist.levels)
    assert not ex.hist._applied_prints and UP not in ex.hist.trades
