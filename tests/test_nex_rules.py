"""NEX order rules (docs: nex/trading-reference, resources/error-codes).

Timeline as in test_taker_race: seen 1000, sent 1010, arrives 1060 (50 ms
leg), matched at 1210 after the 150 ms taker delay.
"""

from dataclasses import replace
from decimal import Decimal

from helpers import ASK, BID, UP, exchange, level, resolved, snapshot, tick
from polysim.engine import (ERR_CLEARED_HELD, ERR_EXPIRED_HELD, ERR_FAK, ERR_FOK, ERR_MARKET_CLOSED,
                            make_order)
from polysim.events import LevelUpdate, TickSizeChange
from polysim.units import to_u


def order(ex, side="BUY", price="0.50", size="50", bot="a", deposit="1000", **kw):
    if deposit:
        ex.account(bot).deposit(Decimal(deposit))
    kw.setdefault("seen_ts", 1000)
    kw.setdefault("send_ts", 1010)
    return ex.submit(make_order(bot, UP, side, price, size, **kw))


def replies(ex, o):
    return [r for r in ex.sink.of_type("order_reply") if r["client_order"] == o.order_id]


def test_static_rejections_use_the_clob_wording():
    ex = exchange()
    ex.on_feed(snapshot(1000, asks=[("0.50", "100")]))
    o = order(ex, price="0.505")
    assert o.reject_reason == f"order {o.order_id} is invalid. Price (0.505) breaks minimum tick size rule: 0.01"
    o = order(ex, size="4.5", deposit="")
    assert o.reject_reason == f"order {o.order_id} is invalid. Size (4.5) lower than the minimum: 5"
    o = order(ex, size="5000", deposit="")  # 2,500 pUSD with 1,000 in the account
    assert o.reject_reason == ("not enough balance / allowance: the balance is not enough -> "
                               "balance: 1000000000, required amount: 2500000000")
    (r,) = replies(ex, o)
    assert r["http_status"] == 400 and r["ts"] == 1060  # answered on arrival


def test_balance_error_counts_open_orders():
    ex = exchange()
    ex.on_feed(snapshot(1000, bids=[("0.40", "100")], asks=[("0.60", "100")]))
    order(ex, price="0.45", size="100", deposit="50")  # rests, reserves 45
    o = order(ex, price="0.45", size="20", deposit="")  # needs 9 more, 5 free
    assert o.reject_reason.endswith("balance: 50000000, required amount: 54000000")


def test_fok_that_cannot_fill_on_arrival_is_rejected():
    ex = exchange()
    ex.on_feed(snapshot(1000, asks=[("0.50", "30")]))
    o = order(ex, order_type="FOK")
    ex.on_feed(tick(3000))
    assert o.status == "rejected" and o.reject_reason == ERR_FOK
    (r,) = replies(ex, o)
    assert r["ts"] == 1060 and r["error"] == ERR_FOK


def test_fak_with_nothing_to_match_is_rejected():
    ex = exchange()
    ex.on_feed(snapshot(1000, asks=[("0.55", "30")]))
    o = order(ex, order_type="FAK")
    ex.on_feed(tick(3000))
    assert o.reject_reason == ERR_FAK


def test_held_fok_that_cannot_fill_at_release_is_canceled():
    ex = exchange()
    ex.on_feed(snapshot(1000, asks=[("0.50", "100")]))
    o = order(ex, order_type="FOK")
    ex.on_feed(level(1100, ASK, "0.50", "20"))  # others take 80 while we are held
    ex.on_feed(tick(3500))
    assert o.status == "cancelled" and o.filled_u == 0
    (r,) = replies(ex, o)
    assert (r["http_status"], r["status"], r["ts"]) == (200, "canceled", 1210)


def test_held_fak_that_finds_nothing_is_canceled():
    ex = exchange()
    ex.on_feed(snapshot(1000, asks=[("0.50", "100")]))
    o = order(ex, order_type="FAK")
    ex.on_feed(level(1100, ASK, "0.50", "0"))
    ex.on_feed(tick(3500))
    assert replies(ex, o)[0]["status"] == "canceled"


def test_remainder_below_minimum_size_is_canceled():
    ex = exchange()
    ex.on_feed(snapshot(1000, asks=[("0.50", "47")]))
    o = order(ex, order_type="GTC")  # 50 wanted, 47 there: 3 left < 5
    ex.on_feed(tick(3500))
    assert o.status == "matched" and o.filled_u == to_u("47")
    (r,) = replies(ex, o)
    assert r["status"] == "matched" and r["taking_amount"] == "47" and r["making_amount"] == "23.5"
    acc = ex.account("a")
    assert acc.reserved_cash == 0


def test_remainder_at_minimum_size_rests():
    ex = exchange()
    ex.on_feed(snapshot(1000, asks=[("0.50", "45")]))
    o = order(ex, order_type="GTC")
    ex.on_feed(tick(3500))
    assert o.status == "live" and o.remaining_u == to_u("5")
    assert replies(ex, o)[0]["status"] == "live"


def test_resting_remainder_under_a_cent_of_a_share_is_canceled():
    ex = exchange()
    ex.on_feed(snapshot(1000, bids=[("0.40", "100")], asks=[("0.60", "100")]))
    o = order(ex, price="0.45", size="10", order_type="GTC")  # rests at 1060, first in its level
    assert replies(ex, o) == []  # not answered before the feed reaches arrival + guard
    ex.on_feed(tick(1400))
    assert replies(ex, o)[0]["status"] == "live"
    # a seller hits our level for 9.995
    ex.on_feed(LevelUpdate(asset=UP, ts=1500, ingest=10**9, side=BID, price_u=to_u("0.45"), size_u=to_u("0.005")))
    from polysim.events import TradePrint
    ex.on_feed(TradePrint(asset=UP, ts=1500, ingest=10**9 + 1, price_u=to_u("0.45"), size_u=to_u("9.995"), side="SELL"))
    ex.on_feed(tick(2000))
    assert o.filled_u == to_u("9.995") and o.status == "matched"
    assert ex.account("a").reserved_cash == 0


def test_gtd_that_expires_while_held_is_rejected_with_the_nex_reason():
    ex = exchange()
    # With the 3-minute minimum this cannot happen on BTC markets; lift it to
    # test the path: effective expiry (expiration - 60 s) = 1000, after send.
    from dataclasses import replace
    m = ex.markets["cond-1"]
    m.rules = replace(m.rules, gtd_min_ahead_s=0)
    ex.on_feed(snapshot(1000, asks=[("0.50", "100")]))
    o = order(ex, order_type="GTD", expiration_s=61, send_ts=990, seen_ts=900)
    ex.on_feed(tick(3000))
    assert o.status == "rejected" and o.reject_reason == ERR_EXPIRED_HELD


def test_market_cleared_while_held_and_resting_orders_removed():
    ex = exchange()
    ex.on_feed(snapshot(1000, bids=[("0.40", "100")], asks=[("0.50", "100")]))
    rest = order(ex, bot="m", price="0.45", size="10", order_type="GTC", send_ts=900, seen_ts=900)
    ex.on_feed(tick(1100))
    held = order(ex, order_type="FAK")  # arrives 1060, held to 1210
    ex.process(1100)
    assert held.status == "held"
    ex.on_feed(resolved(1150))
    ex.process(5000)
    assert rest.status == "invalid" and ex.account("m").reserved_cash == 0
    assert held.status == "rejected" and held.reject_reason == ERR_CLEARED_HELD
    late = order(ex, send_ts=6000, seen_ts=6000)
    assert late.reject_reason == ERR_MARKET_CLOSED


def test_orders_after_market_close_time_are_rejected():
    ex = exchange()
    ex.register_market("cond-1", ("up-token", "down-token"), close_ts=1050)
    ex.on_feed(snapshot(1000, asks=[("0.50", "100")]))
    o = order(ex)
    assert o.reject_reason == ERR_MARKET_CLOSED


def test_market_buy_by_spend_walks_the_book_until_the_budget_is_used():
    ex = exchange()
    ex.on_feed(snapshot(1000, asks=[("0.50", "10"), ("0.52", "100")]))
    ex.account("a").deposit(Decimal("100"))
    o = make_order("a", UP, "BUY", "0.55", "0", order_type="FAK", seen_ts=1000, send_ts=1010)
    o.amount_u = to_u("20")
    o.size_u = to_u("20") * 1_000_000 // to_u("0.55")
    ex.submit(o)
    ex.on_feed(tick(3500))
    # 10 at 0.50 = 5 pUSD, then 15 pUSD / 0.52 = 28.846153 shares
    assert o.filled_u == to_u("10") + to_u("28.846153")
    assert o.status == "matched"
    (r,) = replies(ex, o)
    assert Decimal(r["making_amount"]) <= Decimal("20") and Decimal(r["making_amount"]) > Decimal("19.99")
    assert len(r["trade_ids"]) == 1  # one settlement group per match
    acc = ex.account("a")
    assert acc.reserved_cash == 0
    # the ledger keeps exact cost; the reply rounds each fill up to 6 decimals
    assert abs(acc.cash - (Decimal("100") - Decimal(r["making_amount"]) - acc.fees_paid)) < Decimal("0.000001")


def test_taker_delay_drops_to_100_ms_on_dec_18():
    ex = exchange()
    t0 = 1797606000000 + 10_000
    ex.on_feed(snapshot(t0, asks=[("0.50", "100")]))
    o = order(ex, seen_ts=t0, send_ts=t0 + 10)
    ex.on_feed(tick(t0 + 3000))
    assert o.match_ts == t0 + 60 + 100


def test_a_quiet_market_does_not_hold_back_another_market():
    ex = exchange()
    ex.register_market("cond-2", ("b-up", "b-down"))
    ex.on_feed(snapshot(1000, asks=[("0.50", "100")]))
    o = order(ex)
    # only the other market moves: our market's feed is still at 1000
    ex.on_feed(LevelUpdate(asset="b-up", ts=3000, ingest=10**8, side=BID, price_u=to_u("0.01"), size_u=to_u("5")))
    assert o.status == "pending"  # 1210 not yet covered by our own market (needs 1210 + 1 s guard... 250 here)
    ex.on_feed(LevelUpdate(asset="b-up", ts=7000, ingest=10**8 + 1, side=BID, price_u=to_u("0.01"), size_u=to_u("6")))
    assert o.status == "matched"  # whole feed 5 s past: the quiet market resolves


def test_the_price_step_is_learned_from_the_exchange_or_else_from_the_book():
    def step(ex, t):
        return ex.rules_for(UP, t).tick_u

    ex = exchange()  # nobody said anything: a price between whole cents gives the finer step away
    ex.on_feed(snapshot(1000, bids=[("0.89", "100")], asks=[("0.91", "100")]))
    ex.on_feed(level(1100, ASK, "0.905", "0"))  # an empty level says nothing
    assert step(ex, 1100) == 10_000
    ex.on_feed(level(1200, ASK, "0.905", "20"))
    assert step(ex, 1199) == 10_000 and step(ex, 1200) == 1_000
    ex = exchange()
    ex.on_feed(snapshot(1000, bids=[("0.89", "100")], asks=[("0.905", "100")]))
    assert step(ex, 1000) == 1_000
    ex = exchange()  # a book that names the step
    named = lambda ts, tick_u: ex.on_feed(replace(snapshot(ts, bids=[("0.50", "100")], asks=[("0.51", "100")]), tick_u=tick_u))
    named(1000, 10_000)
    named(1500, 1_000)
    assert step(ex, 1499) == 10_000 and step(ex, 1500) == 1_000
    ex.on_feed(TickSizeChange(asset=UP, ts=2000, new_tick_u=10_000))
    named(1900, 1_000)  # older than what the exchange said last
    ex.on_feed(level(2100, ASK, "0.905", "20"))  # what is left of an old order
    assert step(ex, 2000) == 10_000 and step(ex, 3000) == 10_000
