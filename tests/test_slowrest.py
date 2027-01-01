import json

import pytest
from helpers import Says

from polysim.slow import SlowBot
from polysim.slowfeed import Book
from polysim.slowrest import Desk, moves
from test_slow import END, Net, gamma, rows, service

TOKENS = {"Y": ("m", True), "N": ("m", False)}


def desk(price=0.40, shares=50.0, yes=True, buy=True, ahead=0.0):
    """One order, sent at 0 and in the book since 0.3."""
    d = Desk(0.3)
    d.place(0.0, "r", "m", {(yes, buy): (price, shares)}, 600)
    there = lambda *a: ahead
    trade = lambda at, token, p, size: [(h.price, h.shares, h.cause) for h in
                                        d.traded([(at, round(at * 1000), token, p, size)], TOKENS, there)]
    look = lambda at, fair, best=None, front=None: [(h.price, h.shares, h.cause) for h in d.passed(
        at, "m", lambda bot_id: fair, lambda y, b: front, lambda bot_id, y, b: best, there)]
    return d, trade, look


def test_a_trade_through_the_price_fills_once_the_order_has_arrived():
    d, trade, _ = desk()
    assert trade(0.2, "Y", 0.35, 10) == []
    assert trade(0.4, "Y", 0.41, 10) == [] and trade(0.5, "Y", 0.39, 10) == [(0.40, 10, "through")]
    assert trade(0.6, "N", 0.62, 15) == [(0.40, 15, "through")]  # No at 62c is Yes at 38c
    assert trade(0.63, "Y", 0.38, 15) == []  # the same trade, printed on the other token too
    assert trade(0.9, "Y", 0.38, 100) == [(0.40, 25, "through")] and trade(1.0, "Y", 0.38, 100) == []


def test_at_its_own_price_an_order_waits_behind_those_who_were_there():
    d, trade, _ = desk(ahead=30.0)
    assert trade(1, "Y", 0.40, 20) == [] and trade(2, "Y", 0.40, 20) == [(0.40, 10, "queue")]


def test_a_trade_meets_a_bots_best_order_first_and_is_shared():
    d = Desk(0.3)
    d.place(0.0, "r", "m", {(True, False): (0.52, 20.0), (False, True): (0.45, 50.0)}, 600)  # an offer of Yes at 52c is a bid for No at 48c
    d.place(0.0, "s", "m", {(False, True): (0.44, 50.0)}, 600)
    hits = d.traded([(1.0, 1000, "N", 0.40, 30.0)], TOKENS, lambda *a: 0.0)
    assert [(h.bot_id, h.yes, h.buy, h.price, h.shares) for h in hits] == [
        ("r", True, False, 0.52, 20.0), ("r", False, True, 0.45, 10.0), ("s", False, True, 0.44, 30.0)]


def test_sales_are_the_mirror_image():
    d, trade, look = desk(price=0.60, yes=False, buy=False)
    assert trade(1, "N", 0.59, 10) == [] and trade(2, "N", 0.62, 10) == [(0.60, 10, "through")]
    assert trade(3, "Y", 0.39, 10) == [(0.60, 10, "through")]
    assert look(4, 0.42) == [] and look(5, 0.39) == [(0.60, 30, "late")]  # No is worth 61c now


def test_an_order_that_comes_too_late_is_taken_whole():
    d, trade, look = desk()
    assert look(1, 0.45) == [] and look(2, 0.396) == []
    d.place(2.0, "r", "m", {}, 600)  # cancelled, but not yet gone
    assert look(2.2, 0.39) == [(0.40, 50, "late")]
    d, trade, look = desk()
    assert look(1, 0.45) == []
    d.place(2.0, "r", "m", {}, 600)
    assert look(2.3, 0.39) == [] and trade(2.4, "Y", 0.30, 10) == []


def test_an_order_is_late_only_against_the_price_its_own_bot_goes_by():
    d = Desk(0.3)
    d.place(0.0, "r", "m", {(True, True): (0.40, 50.0)}, 600)
    d.place(0.0, "s", "m", {(True, True): (0.40, 50.0)}, 600)
    assert [(h.bot_id, h.cause) for h in d.passed(1, "m", {"r": 0.45, "s": 0.34}.get, lambda y, b: None, lambda *a: None, lambda *a: 0.0)] == [("s", "late")]


def test_nobody_takes_a_late_order_while_better_ones_stand_in_front_of_it():
    _, _, look = desk()
    assert look(1, 0.34, best=(0.45, 9.0), front=(0.43, 20.0)) == []
    assert look(1.1, 0.34, best=(0.45, 9.0), front=(0.40, 20.0)) == [(0.40, 50, "late")]  # side by side with ours: all of them are taken
    _, _, look = desk(price=0.60, buy=False)
    assert look(1, 0.66, front=(0.57, 20.0)) == [] and look(1.1, 0.66, front=(0.62, 20.0)) == [(0.60, 50, "late")]


def test_an_offer_at_the_bid_would_have_traded_with_it_once():
    d, _, look = desk()
    assert look(1, 0.45, (0.41, 9.0)) == [] and look(2, 0.45, (0.40, 9.0)) == [(0.40, 9, "crossed")] and look(3, 0.45, (0.40, 9.0)) == []


def test_orders_follow_the_fair_price_with_few_messages():
    assert moves(0.40, 0.39, True) and not moves(0.40, 0.41, True) and moves(0.40, 0.42, True) and moves(0.0, 0.4, True)
    assert moves(0.60, 0.61, False) and not moves(0.60, 0.59, False) and moves(0.60, 0.58, False) and not moves(0.0, 0.0, True)


def test_a_bid_that_was_hit_is_made_whole_later():
    d, trade, look = desk()
    want = {(True, True): (0.40, 50.0)}
    r = d.orders["m"]["r", True, True]
    trade(1, "Y", 0.39, 20)
    d.place(1.1, "r", "m", want, 600)
    assert r.then is None and r.shares == 30
    trade(2, "Y", 0.39, 27)
    d.place(2.1, "r", "m", want, 600)  # 3 shares are too few for an order
    look(2.5, 0.45)
    assert r.price == 0
    d.place(603, "r", "m", want, 600)
    look(603.4, 0.45)
    assert (r.price, r.shares) == (0.40, 50.0)


class Feed:
    up, books, px, prints = True, {}, 47000.0, []

    def alive(self):
        return self.up

    def follow(self, tokens):
        pass

    def book(self, token):
        return self.books.get(token)

    def price(self, coin):
        return self.px

    def lead(self, coin, price):
        return 0.0

    def new_prints(self):
        out, self.prints = self.prints, []
        return out


def test_a_bot_that_rests_orders_on_both_sides_and_sells_above_the_fair_price(tmp_path):
    net, feed = Net([{"slug": "btc-above", "markets": [gamma("a", "Will the price of Bitcoin be above $47,000 on December 24?")]}]), Feed()
    net.t = END - 3600
    net.book("a-Y", 0.30, 0.70)
    net.book("a-N", 0.30, 0.70)
    feed.books = {t: Book([(0.30, 50.0)], [(0.70, 50.0)]) for t in ("a-Y", "a-N")}
    make = lambda: SlowBot.make("r", min_hours=0.2, max_hours=3, edge_min=1, max_exposure=99, rest_buy=0.05, rest_sell=0.02, max_buys=2)
    sp = service(tmp_path, net, make(), feed=feed, delay_s=0.3)

    def step(seconds, *prints):
        net.t += seconds
        feed.prints = [(net.t - 0.01, round(net.t * 1000), *p) for p in prints]
        sp.look(near=True)
        return {(yes, buy): r.price for (_, yes, buy), r in sp.desk.orders.get("a", {}).items() if r.price}

    sp.look()
    assert step(1) == {}  # on their way
    lie = step(1)
    f = sp.fair["a"]
    assert lie == {(True, True): pytest.approx(f - 0.05, abs=0.0101), (False, True): pytest.approx(1 - f - 0.05, abs=0.0101)}
    step(1, ("a-Y", 0.35, 12.0))
    (buy,) = rows(tmp_path, "fill")
    assert (buy["asset"], buy["side"], buy["size_u"], buy["liquidity"], buy["source"], buy["fee"]) == ("a-Y", "BUY", 12e6, "maker", "through", "0.0")
    assert buy["price_u"] == round(lie[True, True] * 1e6) and buy["edge"] == pytest.approx(0.05, abs=0.011)
    b = sp.bots["r"]
    assert b.cash == pytest.approx(1000 - 12 * lie[True, True]) and b.traded == {}
    ask = step(1)[True, False]
    assert ask == pytest.approx(sp.fair["a"] + 0.02, abs=0.0101)
    step(1, ("a-N", 0.40, 5.0))  # somebody sold No at 40c: bought Yes at 60c
    sale = rows(tmp_path, "fill")[1]
    assert (sale["asset"], sale["side"], sale["size_u"], sale["price_u"]) == ("a-Y", "SELL", 5e6, round(ask * 1e6))
    again = service(tmp_path, net, make(), feed=feed).bots["r"]
    assert again.cash == pytest.approx(b.cash) and again.held["a-Y"].shares == pytest.approx(7) and again.traded == {}
    sp.guard = Says("exchange_stopped")
    before = len(rows(tmp_path, "fill"))
    assert step(1, ("a-N", 0.40, 5.0)) == {} and not sp.desk.orders and len(rows(tmp_path, "fill")) == before  # nobody can trade: taken back
    sp.guard = Says()
    step(1)
    assert step(1) and sp.desk.orders
    feed.up = False
    sp.look(near=True)
    assert not sp.desk.orders  # blind: nothing may lie around


def test_a_bid_near_the_markets_price_is_not_taken_because_our_plain_price_is_lower(tmp_path):
    """v25 and v29 on 22 December: they go by the market's price of the last minutes, 10c over our plain one here."""
    net, feed = Net([{"slug": "btc-above", "markets": [gamma("a", "Will the price of Bitcoin be above $47,000 on December 24?")]}]), Feed()
    net.t = END - 3600
    sp = service(tmp_path, net, SlowBot.make("r", min_hours=0.2, max_hours=3, edge_min=1, max_exposure=99, rest_buy=0.05, usual=1), feed=feed, delay_s=0.3)
    for t in ("a-Y", "a-N"):
        net.book(t, 0.30, 0.70)
    sp.look()
    m = round(sp.fair["a"] + 0.10, 2)
    feed.books = {"a-Y": Book([(m - 0.01, 50.0)], [(m + 0.01, 50.0)]), "a-N": Book([(0.99 - m, 50.0)], [(1.01 - m, 50.0)])}
    for _ in range(90):
        net.t += 2
        sp.look(near=True)
    bid = sp.desk.orders["a"]["r", True, True].price
    assert bid == pytest.approx(m - 0.05, abs=0.0151) and bid > sp.fair["a"] + 0.02
    assert rows(tmp_path, "fill") == []


def test_an_offer_is_met_by_the_resting_bid_or_taken_but_not_both(tmp_path):
    net, feed = Net([{"slug": "btc-above", "markets": [gamma("a", "Will the price of Bitcoin be above $47,000 on December 24?")]}]), Feed()

    def show(*offers):
        feed.books = {"a-Y": Book([(0.30, 50.0)], [*offers, (0.70, 50.0)]), "a-N": Book([(0.30, 50.0)] + [(round(1 - p, 2), n) for p, n in offers], [(0.70, 50.0)])}
        net.books = {t: {side: [{"price": str(p), "size": str(n)} for p, n in getattr(b, side)] for side in ("bids", "asks")} for t, b in feed.books.items()}

    def start(name):
        net.t = END - 3600
        show()
        sp = service(tmp_path / name, net, SlowBot.make("r", min_hours=0.2, max_hours=3, min_price=0.2, edge_min=0.05, max_exposure=99, max_buys=9, rebuy_min=0, rest_buy=0.05),
                     feed=feed, delay_s=0.3)
        sp.look()

        def after(*seconds):
            for s in seconds:
                net.t += s
                sp.look(near=True)
            return [(r["source"], r["price_u"] / 1e6, r["size_u"] / 1e6) for r in rows(tmp_path / name, "fill") if r["asset"] == "a-Y"]
        return sp, after

    sp, after = start("bid first")
    assert after(1, 1) == []
    bid = sp.desk.orders["a"]["r", True, True].price
    show((0.35, 9.0))
    assert bid > 0.37 and after(1, 1, 1) == [("crossed", bid, 9.0)]
    show((0.35, 21.0))
    assert after(1, 1) == [("crossed", bid, 9.0), ("book", 0.35, 12.0)]  # twelve new ones
    sp, after = start("bid late")
    assert after(1) == []  # its bid is on its way
    show((0.35, 9.0))
    assert after(0.1, 1, 1) == [("book", 0.35, 9.0)]


def test_resting_bids_respect_the_offers_and_the_limits(tmp_path):
    net, feed = Net([{"slug": "btc-above", "markets": [gamma("a", "Will the price of Bitcoin be above $47,000 on December 24?")]}]), Feed()
    net.t = END - 3600
    for t in ("a-Y", "a-N"):
        net.book(t, 0.30, 0.70)
    feed.books = {"a-Y": Book([(0.30, 50.0)], [(0.43, 50.0)]), "a-N": Book([(0.57, 50.0)], [(0.70, 50.0)])}
    bots = [SlowBot.make("r", min_hours=0.2, max_hours=3, edge_min=1, max_exposure=99, rest_buy=0.05),
            SlowBot.make("small", min_hours=0.2, max_hours=3, edge_min=1, max_exposure=0.1, rest_buy=0.05)]
    sp = service(tmp_path, net, *bots, feed=feed, delay_s=0.3)
    sp.look()
    for _ in range(2):
        net.t += 1
        sp.look(near=True)
    assert {k: r.price for k, r in sp.desk.orders["a"].items() if r.price} == {
        ("r", True, True): 0.42, ("r", False, True): pytest.approx(1 - sp.fair["a"] - 0.05, abs=0.0101)}
    assert json.loads(open(tmp_path / "telemetry.jsonl").readline())["params"]["rest_buy"] == 0.05


def test_a_bot_with_resting_orders_has_its_markets_watched_from_its_first_hour_on(tmp_path):
    net, feed = Net([{"slug": "btc-above", "markets": [gamma("a", "Will the price of Bitcoin be above $47,000 on December 24?")]}]), Feed()
    net.t = END - 6 * 3600
    for t in ("a-Y", "a-N"):
        net.book(t, 0.30, 0.70)
    feed.books = {t: Book([(0.30, 50.0)], [(0.70, 50.0)]) for t in ("a-Y", "a-N")}
    taker, rester = SlowBot.make("t", min_hours=0.2, max_hours=12, edge_min=1), SlowBot.make("r", min_hours=0.2, max_hours=12, edge_min=1, rest_buy=0.05)
    sp = service(tmp_path / "t", net, taker, feed=feed)
    sp.look()
    assert not sp.followed(net.t, near=True)
    sp = service(tmp_path / "r", net, taker, rester, feed=feed)
    sp.look()
    assert set(sp.followed(net.t, near=True)) == {"a"}
    f = sp.fair["a"]
    for seconds, moved in ((0.3, False), (0.3, False), (0.6, True)):  # hours before the end the fair price is worked out once a second
        net.t += seconds
        feed.px = 47050.0
        sp.look(near=True)
        assert (sp.fair["a"] != f) == moved


def test_resting_orders_can_be_kept_to_some_kinds_of_market():
    from polysim.slow import Market, Position
    b = SlowBot.make("r", kinds="noon,1h", by_kind="1h:0.1:0.9", min_hours=0.2, max_hours=12, edge_min=1, max_exposure=99,
                     rest_buy=0.05, rest_sell=0.02, rest_kinds="noon", exit_edge=0)
    noon, hour = (Market(k, "0x", "ev", "btc", 47000.0, float("inf"), END, k + "-Y", k + "-N", 0.01, k) for k in ("noon", "1h"))
    now, fair = END - 1800, {"noon": 0.5, "1h": 0.5}
    book = lambda bid: Book([(bid, 50.0)], [(0.60, 50.0)])
    books = {t: book(0.40) for m in (noon, hour) for t in (m.yes, m.no)}
    assert set(b.quotes(now, {"noon": noon, "1h": hour}, books, fair, lambda m: 0.0)) == {"noon"}
    for m in (noon, hour):
        b.held[m.yes] = Position(m, True, 20.0, 8.0)
    sold = lambda bid: [o["position"].market.slug for o in b.exits(now, {t: book(bid) for t in books}, fair)]
    assert sold(0.50) == [] and sold(0.51) == ["noon", "1h"]


def test_no_more_than_side_usd_is_held_of_one_side_of_a_market():
    from polysim.slow import Market, Position
    kw = dict(kinds="noon", min_hours=0.2, max_hours=12, min_price=0.2, edge_min=0.04, max_exposure=999, max_end_usd=900,
              max_buys=5, rebuy_min=0, rest_buy=0.05)
    m = Market("a", "0x", "ev", "btc", 47000.0, float("inf"), END, "Y", "N", 0.01, "noon")
    now, books = END - 1800, {"Y": Book([(0.30, 500.0)], [(0.40, 500.0)]), "N": Book([(0.60, 500.0)], [(0.70, 500.0)])}
    spots = {"btc": type("S", (), {"exposure": lambda self, market, t: 0.0})()}

    def orders(held, **more):
        b = SlowBot.make("r", **kw, **more)
        if held:
            b.held["Y"], b.had["Y"] = Position(m, True, held / 0.40, held), {}
        buys = [round(o["usd"], 2) for o in b.wants(now, {"a": m}, books, spots, {"a": 0.5}, {})]
        price, shares = b.quotes(now, {"a": m}, books, {"a": 0.5}, lambda x: 0.0)["a"][True, True]
        return buys, round(price * shares, 2)

    assert orders(0) == ([20.0], 20.0) and orders(20) == ([20.0], 20.0)  # up to usd * max_buys
    assert orders(0, side_usd=20) == ([20.0], 20.0)
    assert orders(8, side_usd=20) == ([12.0], 12.0)
    assert orders(20, side_usd=20) == ([], 0.0)
