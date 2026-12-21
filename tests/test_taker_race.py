"""Was the bot in time for the shares?

Common timeline: the bot sees the book at 1000 ms (exchange clock), sends at
1010, its order lands at 1060 (50 ms leg) and is matched at 1210 after the
150 ms taker delay.
"""

from decimal import Decimal

from helpers import ASK, BID, UP, exchange, level, snapshot, tick, trade
from polysim.engine import ERR_HELD, make_order
from polysim.units import to_u


def run(ex, *events, end=4000):
    for ev in events:
        ex.on_feed(ev)
    ex.on_feed(tick(end))


def buy(ex, size="50", price="0.50", bot="a", order_type="FAK", seen=1000, send=1010):
    ex.account(bot).deposit(Decimal("1000"))
    return ex.submit(make_order(bot, UP, "BUY", price, size, order_type=order_type, seen_ts=seen, send_ts=send))


def race(ex, order):
    return next(r for r in ex.sink.of_type("race") if r["order_id"] == order.order_id)


def test_timeline_legs():
    ex = exchange()
    ex.on_feed(snapshot(1000, asks=[("0.50", "100")]))
    o = buy(ex)
    run(ex)
    r = race(ex, o)
    assert (r["arrival_ts"], r["match_ts"]) == (1060, 1210)
    assert r["order_leg_ms"] == 50 and r["taker_delay_ms"] == 150 and r["race_window_ms"] == 210


def test_won_when_nobody_else_takes_it():
    ex = exchange()
    ex.on_feed(snapshot(1000, asks=[("0.50", "100")]))
    o = buy(ex)
    run(ex)
    r = race(ex, o)
    assert r["outcome"] == "WON"
    assert r["filled_u"] == to_u("50")
    assert r["required_lead_ms"] == 0
    assert r["slack_ms"] == 2000  # nobody took the level within the horizon
    assert ex.account("a").positions_u[UP] == to_u("50")
    assert ex.account("a").fees_paid == Decimal("0.62500")


def test_lost_to_a_faster_taker():
    ex = exchange()
    ex.on_feed(snapshot(1000, asks=[("0.50", "100")]))
    o = buy(ex)
    run(ex, trade(1100, "0.50", "100"), level(1100, ASK, "0.50", "0"))
    r = race(ex, o)
    assert r["outcome"] == "LOST"
    assert r["filled_u"] == 0
    assert r["lost_to_trades_u"] == to_u("100") and r["lost_to_cancels_u"] == 0
    # the shares were there until 1099, so the bot needed to match 111 ms earlier
    assert r["required_lead_ms"] == 111
    assert r["competitor_trades"][0]["ms_before_match"] == 110
    assert r["fill_curve"]["-100"] == 0 and r["fill_curve"]["-50"] == 0
    assert "-250" not in r["fill_curve"]  # before the bot saw the book


def test_trade_print_arriving_after_book_update_is_still_a_trade():
    ex = exchange()
    ex.on_feed(snapshot(1000, asks=[("0.50", "100")]))
    o = buy(ex)
    run(ex, level(1100, ASK, "0.50", "0"), trade(1101, "0.50", "100"))
    r = race(ex, o)
    assert r["lost_to_trades_u"] == to_u("100") and r["lost_to_cancels_u"] == 0


def test_lost_to_a_maker_pulling_the_quote():
    ex = exchange()
    ex.on_feed(snapshot(1000, asks=[("0.50", "100")]))
    o = buy(ex)
    run(ex, level(1150, ASK, "0.50", "0"))
    r = race(ex, o)
    assert r["outcome"] == "LOST"
    assert r["lost_to_cancels_u"] == to_u("100") and r["lost_to_trades_u"] == 0
    assert r["required_lead_ms"] == 61


def test_partial_when_a_competitor_takes_most_of_it():
    ex = exchange()
    ex.on_feed(snapshot(1000, asks=[("0.50", "100")]))
    o = buy(ex, size="50")
    run(ex, trade(1100, "0.50", "70"), level(1100, ASK, "0.50", "30"))
    r = race(ex, o)
    assert r["outcome"] == "PARTIAL"
    assert r["filled_u"] == to_u("30")
    assert r["required_lead_ms"] == 111


def test_same_millisecond_goes_against_the_bot():
    ex = exchange()
    ex.on_feed(snapshot(1000, asks=[("0.50", "100")]))
    o = buy(ex)
    run(ex, trade(1210, "0.50", "100"), level(1210, ASK, "0.50", "0"))
    assert race(ex, o)["outcome"] == "LOST"


def test_slippage_to_next_level():
    ex = exchange()
    ex.on_feed(snapshot(1000, asks=[("0.50", "40"), ("0.51", "100")]))
    o = buy(ex, size="50", price="0.51")
    run(ex)
    r = race(ex, o)
    assert r["outcome"] == "WON"
    assert r["avg_fill_price_u"] == round((to_u("0.50") * 40 + to_u("0.51") * 10) / 50)
    assert r["slippage_u"] > 0


def test_two_bots_cannot_take_the_same_shares():
    ex = exchange()
    ex.on_feed(snapshot(1000, asks=[("0.50", "100")]))
    a = buy(ex, size="60", bot="a", send=1010)
    b = buy(ex, size="60", bot="b", send=1060)  # matches 50 ms after a
    run(ex)
    ra, rb = race(ex, a), race(ex, b)
    assert ra["filled_u"] == to_u("60") and ra["outcome"] == "WON"
    assert rb["filled_u"] == to_u("40") and rb["lost_to_bots_u"] == to_u("60")


def test_real_trades_after_a_paper_take_consume_the_rest_first():
    ex = exchange()
    ex.on_feed(snapshot(1000, asks=[("0.50", "100")]))
    a = buy(ex, size="60", bot="a", send=1010)  # matches 1210
    # a real taker buys 50 at 1250: in the paper world it gets the last 40
    b = buy(ex, size="10", bot="b", send=1150, seen=1140)  # matches 1350
    run(ex, trade(1250, "0.50", "50"), level(1250, ASK, "0.50", "50"))
    assert race(ex, a)["filled_u"] == to_u("60")
    assert race(ex, b)["filled_u"] == 0


def test_new_liquidity_after_paper_take_is_available():
    ex = exchange()
    ex.on_feed(snapshot(1000, asks=[("0.50", "100")]))
    a = buy(ex, size="60", bot="a")
    # b sees the refilled level and is marketable on arrival (1460), matches 1610
    b = buy(ex, size="70", bot="b", send=1410, seen=1400)
    run(ex, trade(1250, "0.50", "100"), level(1250, ASK, "0.50", "0"), level(1400, ASK, "0.50", "80"))
    assert race(ex, a)["filled_u"] == to_u("60")
    assert race(ex, b)["filled_u"] == to_u("70")


def test_slack_measures_how_much_later_still_works():
    ex = exchange()
    ex.on_feed(snapshot(1000, asks=[("0.50", "100")]))
    o = buy(ex, size="50")
    run(ex, trade(1290, "0.50", "100"), level(1290, ASK, "0.50", "0"))
    r = race(ex, o)
    # In the paper world the bot took 50 at 1210, so the real trade at 1290
    # leaves nothing; the bot would have lost had it been 80 ms later.
    assert r["outcome"] == "WON" and r["slack_ms"] == 80


def test_fok_all_or_nothing():
    ex = exchange()
    ex.on_feed(snapshot(1000, asks=[("0.50", "100")]))
    o = buy(ex, size="80", order_type="FOK")
    run(ex, trade(1100, "0.50", "40"), level(1100, ASK, "0.50", "60"))
    assert race(ex, o)["filled_u"] == 0
    assert o.status == "cancelled" and o.filled_u == 0
    assert ex.account("a").reserved_cash == 0


def test_gtc_remainder_rests_behind_existing_bids():
    ex = exchange()
    ex.on_feed(snapshot(1000, bids=[("0.49", "200")], asks=[("0.50", "30")]))
    o = buy(ex, size="50", price="0.50", order_type="GTC")
    run(ex, end=1600)
    assert o.filled_u == to_u("30") and o.status == "live"
    assert o.queue_ahead_u == 0  # it is the only bid at 0.50


def test_held_order_cannot_be_cancelled():
    ex = exchange()
    ex.on_feed(snapshot(1000, asks=[("0.50", "100")]))
    o = buy(ex, order_type="GTC")
    ex.on_feed(tick(1320))  # order arrived at 1060 and is held until 1210
    assert o.status == "held"
    assert ex.cancel("a", o.order_id, 1100) == ERR_HELD
    run(ex)
    assert o.status == "matched"


def test_book_snapshot_after_a_trade_counts_as_trade_not_cancel():
    # NEX sends a full book after every trade instead of a price_change
    ex = exchange()
    ex.on_feed(snapshot(1000, asks=[("0.50", "100")]))
    o = buy(ex)
    run(ex, trade(1100, "0.50", "100"), snapshot(1100, asks=[("0.51", "40")]))
    r = race(ex, o)
    assert r["outcome"] == "LOST" and r["lost_to_trades_u"] == to_u("100") and r["lost_to_cancels_u"] == 0


def test_up_and_down_bots_compete_for_the_same_mirrored_liquidity():
    from helpers import DOWN
    ex = exchange()
    # One real order: an Up ask at 0.52 is the same order as a Down bid at 0.48
    ex.on_feed(snapshot(1000, asks=[("0.52", "100")]))
    ex.on_feed(snapshot(1000, bids=[("0.48", "100")], asset=DOWN))
    a = buy(ex, size="60", price="0.52", bot="a")  # matches 1210
    ex.account("b").positions_u[DOWN] = to_u("100")
    b = ex.submit(make_order("b", DOWN, "SELL", "0.48", "60", order_type="FAK", seen_ts=1040, send_ts=1050))  # 1250
    run(ex)
    assert race(ex, a)["filled_u"] == to_u("60")
    rb = race(ex, b)
    assert rb["filled_u"] == to_u("40") and rb["lost_to_bots_u"] == to_u("60") and rb["outcome"] == "PARTIAL"


def test_duplicate_sequenced_update_is_dropped():
    from polysim.events import LevelUpdate
    ex = exchange()
    ex.on_feed(snapshot(1000, asks=[("0.50", "100")]))
    ex.on_feed(LevelUpdate(asset=UP, ts=1001, ingest=10_001, side=ASK, price_u=to_u("0.50"), size_u=to_u("90"), epoch="e", seq=7))
    ex.on_feed(LevelUpdate(asset=UP, ts=1002, ingest=10_002, side=ASK, price_u=to_u("0.50"), size_u=to_u("80"), epoch="e", seq=7))
    assert ex.hist.level(UP, ASK, to_u("0.50")).current() == to_u("90")
    ex.on_feed(LevelUpdate(asset=UP, ts=1003, ingest=10_003, side=ASK, price_u=to_u("0.50"), size_u=to_u("70"), epoch="e", seq=9))
    assert ex.hist.gaps == [(UP, 1003)]


def test_trade_print_removes_shares_before_the_late_book_arrives():
    # Measured 13 Dec: the after-trade book is stamped ~110 ms after the print.
    ex = exchange()
    ex.on_feed(snapshot(1000, asks=[("0.50", "100")]))
    o = buy(ex)  # matches 1210
    run(ex, trade(1150, "0.50", "100", "BUY"), snapshot(1260, asks=[]))
    r = race(ex, o)
    assert r["outcome"] == "LOST" and r["lost_to_trades_u"] == to_u("100")
    assert r["required_lead_ms"] == 61  # still there at 1149


def test_trade_printed_only_on_the_other_token_still_takes_the_shares():
    from helpers import DOWN
    ex = exchange()
    ex.on_feed(snapshot(1000, asks=[("0.52", "100")]))
    ex.on_feed(snapshot(1000, bids=[("0.48", "100")], asset=DOWN))
    o = buy(ex, price="0.52")
    # someone sells 100 Down into the 0.48 bids = the same orders as the Up 0.52 asks
    run(ex, trade(1150, "0.48", "100", "SELL", asset=DOWN))
    r = race(ex, o)
    assert r["outcome"] == "LOST" and r["competitor_trades"][0]["price_u"] == to_u("0.52")


def test_a_trade_printed_on_both_tokens_counts_once():
    from helpers import DOWN
    ex = exchange()
    ex.on_feed(snapshot(1000, asks=[("0.52", "100")]))
    ex.on_feed(snapshot(1000, bids=[("0.48", "100")], asset=DOWN))
    o = buy(ex, price="0.52")
    run(ex, trade(1150, "0.52", "40", "BUY"), trade(1151, "0.48", "40", "SELL", asset=DOWN))
    r = race(ex, o)
    assert r["filled_u"] == to_u("50") and r["lost_to_trades_u"] == to_u("40")
    assert len(r["competitor_trades"]) == 1


def test_pruned_history_gives_the_same_answers():
    from helpers import exchange as mk

    def scenario(keep):
        ex = mk(history_keep_ms=keep)
        ex.on_feed(snapshot(1000, asks=[("0.50", "100"), ("0.51", "100")]))
        for t in range(1100, 400_000, 1000):  # six minutes of a churning level
            ex.on_feed(level(t, ASK, "0.51", str(100 + t % 7)))
        o = buy(ex, size="150", price="0.51", seen=399_000, send=399_010)
        run(ex, end=410_000)
        return o.filled_u, len(ex.hist.level(UP, ASK, to_u("0.51")).changes)

    full, pruned = scenario(None), scenario(120_000)
    assert full[0] == pruned[0] == to_u("150")
    assert pruned[1] < full[1] / 2


def test_a_long_run_keeps_no_empty_queues_and_only_recent_fills():
    """``process`` walks every queue up to 100 times a second: a market that is done must leave none behind."""
    ex = exchange(history_keep_ms=30_000)
    ex.on_feed(snapshot(1000, asks=[("0.50", "100")]))
    o = buy(ex)
    assert ex._queues
    run(ex)
    assert o.filled_u == to_u("50") and not ex._queues
    assert ex.fill_counts["a"] == 1 and len(ex.fills) == 1
    ex.on_feed(tick(4000 + 700_000))  # eleven minutes later
    ex.on_feed(tick(4000 + 800_000))
    assert ex.fills == [] and ex.fill_counts["a"] == 1  # still counted
    assert ex.account("a").reserved_cash == 0


def test_a_spend_order_releases_exactly_what_its_fills_left_over():
    ex = exchange()
    ex.on_feed(snapshot(1000, asks=[("0.333", "10"), ("0.34", "7"), ("0.35", "100")]))
    ex.account("a").deposit(Decimal("1000"))
    o = make_order("a", UP, "BUY", "0.34", "30", order_type="FAK", seen_ts=1000, send_ts=1010)
    o.amount_u = to_u("20")  # 10 x 0.333 + 7 x 0.34 = 5.71 fill, the rest of the budget goes back
    ex.submit(o)
    run(ex)
    acc = ex.account("a")
    assert o.filled_u == to_u("17") and o.fill_cost == Decimal("5.71")
    assert acc.reserved_cash == 0 and acc.cash == Decimal("1000") - Decimal("5.71") - acc.fees_paid
