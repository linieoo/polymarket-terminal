import json
import signal
from urllib.parse import parse_qs, urlparse

import pytest
from helpers import Says

from polysim.rewards import RewardBot, RewardPaper, main, middle, pools, read_pool, score, share
from polysim.slowfeed import Book

NOW = 1797963600.0  # 22 Dec 2026 18:20 UTC
END = "2027-03-01T00:00:00Z"


def market(name, rate=10, v=3.5, least=20, volume=500, end=END, event=None):
    return {"condition_id": name, "question": f"Will {name} happen?", "market_slug": f"will-{name}", "event_slug": event or name, "end_date": end,
            "rewards_config": [{"rate_per_day": rate}], "rewards_max_spread": v, "rewards_min_size": least, "volume_24hr": volume,
            "tokens": [{"token_id": f"{name}-Y"}, {"token_id": f"{name}-N"}]}


class Net:
    """The exchange, by hand."""

    def __init__(self, *markets):
        self.t, self.markets, self.books, self.trades, self.results = NOW, list(markets), {}, [], {}
        self.sorts, self.pages = True, 0

    def get(self, url, body=None, timeout=0):
        if url.endswith("/books"):
            return [{"asset_id": b["token_id"], **self.books[b["token_id"]]} for b in body if b["token_id"] in self.books]
        q = {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}
        if "/rewards/markets/multi" in url:  # two a page
            self.pages += 1
            assert (q["order_by"], q["position"]) == ("rate_per_day", "DESC")
            ms = sorted(self.markets, key=lambda m: -sum(c["rate_per_day"] for c in m["rewards_config"])) if self.sorts else self.markets
            i = int(q.get("next_cursor", 0))
            return {"data": ms[i:i + 2], "next_cursor": str(i + 2) if i + 2 < len(ms) else "LTE="}
        if "gamma-api" in url:
            return [{"feesEnabled": True, "feeSchedule": {"rate": 0.04}}]
        assert "/v2/trades" in url
        wanted = q["condition"].split(",")
        return {"data": sorted((x for x in self.trades if x["condition_id"] in wanted), key=lambda x: -x["timestamp"]), "pagination": {"has_more": False}}

    def book(self, name, bids, asks):
        side = lambda levels: [{"price": str(p), "size": str(s)} for p, s in levels]
        self.books[f"{name}-Y"] = {"bids": side(bids), "asks": side(asks)}

    def trade(self, name, price, size, buys=True, yes=True, at=None):
        self.trades.append({"condition_id": name, "timestamp": int(at or self.t), "transaction_hash": f"0x{len(self.trades)}", "token_id": f"{name}-{'Y' if yes else 'N'}",
                            "outcome_index": 0 if yes else 1, "side": "BUY" if buys else "SELL", "price": price, "size": size})


def service(tmp_path, net, **p):
    """The bot after its first look, which only chooses the markets."""
    s = RewardPaper(tmp_path, [RewardBot.make("r1", **p)], get=net.get, results=lambda tokens: {t: net.results[t] for t in tokens if t in net.results}, clock=lambda: net.t, sleep=lambda s: None)
    s.look()
    return s


def rows(tmp_path, kind):
    return [r for r in map(json.loads, open(tmp_path / "telemetry.jsonl")) if r["type"] == kind]


def look(net, s, times=1):
    for _ in range(times):
        net.t += 60
        s.look()


# ------------------------------------------------------------- the formula
def test_score_falls_with_the_square_of_the_distance():
    assert score(0.50, 0.50, 0.03) == 1
    assert score(0.49, 0.50, 0.03) == pytest.approx((2 / 3) ** 2)
    assert score(0.52, 0.50, 0.03) == pytest.approx((1 / 3) ** 2)
    assert score(0.46, 0.50, 0.03) == 0


def test_share_of_the_pool():
    pool = read_pool(market("a", v=4, least=20))
    book = Book([(0.48, 100), (0.40, 1000)], [(0.52, 100)])
    # the same orders as those that are there: half of the pool
    assert share(pool, book, (0.48, 100), (0.52, 100)) == pytest.approx(0.5)
    # the smaller side counts, and one side alone a third
    assert share(pool, book, (0.48, 100), (0.52, 50)) == pytest.approx(50 / 150)
    assert share(pool, book, (0.48, 100), None) == pytest.approx((100 / 3) / (100 / 3 + 100))
    # orders under the smallest size and those too far away count nothing
    assert share(pool, book, (0.48, 10), (0.52, 10)) == 0
    assert share(pool, book, (0.45, 100), (0.55, 100)) == 0


def test_near_zero_and_one_both_sides_are_needed():
    pool = read_pool(market("a", v=4, least=20))
    book = Book([(0.04, 100)], [(0.06, 100)])
    assert share(pool, book, (0.04, 100), None) == 0
    assert share(pool, book, (0.04, 100), (0.06, 100)) == pytest.approx(0.5)


def test_small_orders_do_not_move_the_middle():
    assert middle(Book([(0.49, 5), (0.40, 50)], [(0.50, 50)]), 20) == pytest.approx(0.45)
    assert middle(Book([(0.49, 5)], [(0.50, 50)]), 20) is None


def test_the_list_is_read_only_as_far_as_it_pays():
    net = Net(*(market(f"m{i}", rate=r) for i, r in enumerate([0, 0, 5, 2, 0, 0, 0.3, 80, 0, 0])))
    got = pools(net.get, 0.5)
    assert {p.rate for p in got.values()} == {80, 5, 2, 0.3} and net.pages == 2
    net.sorts, net.pages = False, 0  # should the exchange stop sorting: read all of it
    assert {p.rate for p in pools(net.get, 0.5).values()} == {80, 5, 2, 0.3} and net.pages == 5


# --------------------------------------------------------------- the quotes
def test_quotes_the_markets_that_pay_most_for_a_small_order(tmp_path):
    net = Net(market("busy", rate=50, volume=1e6), market("rich", rate=20), market("poor", rate=2), market("soon", rate=90, end="2026-12-23T12:00:00Z"), market("big", rate=90, least=200),
              market("full", rate=20))
    for name in ("busy", "rich", "poor", "soon", "big"):
        net.book(name, [(0.48, 50)], [(0.52, 50)])
    net.book("full", [(0.49, 5000)], [(0.51, 5000)])
    s = service(tmp_path, net, markets=2)
    look(net, s)
    b = s.bots["r1"]
    assert list(b.chosen) == ["rich", "poor"] and b.chosen["rich"] == pytest.approx(10)
    q = b.quotes["rich"][-1]
    assert (q.bid.price, q.ask.price) == (0.48, 0.52)  # 40% of 3.5 cents behind 50, on whole cents
    assert (q.bid.shares, q.bid.ahead) == (50, 50)


def test_never_more_than_two_markets_of_an_event(tmp_path):
    net = Net(*(market(f"m{i}", event="same") for i in range(4)), market("other"))
    for m in net.markets:
        net.book(m["condition_id"], [(0.48, 50)], [(0.52, 50)])
    s = service(tmp_path, net)
    look(net, s)
    assert len(s.bots["r1"].chosen) == 3 and "other" in s.bots["r1"].chosen


def test_steps_of_a_tenth_of_a_cent(tmp_path):
    net = Net(market("a", v=2))
    net.book("a", [(0.482, 50)], [(0.5, 50)])
    s = service(tmp_path, net)
    look(net, s)
    q = s.bots["r1"].quotes["a"][-1]
    assert (q.bid.price, q.ask.price) == (0.483, 0.499)


def test_no_orders_where_nobody_else_quotes_near_the_middle(tmp_path):
    net = Net(market("empty", rate=500), market("a"))
    net.book("empty", [(0.30, 500)], [(0.70, 500)])
    net.book("a", [(0.47, 50)], [(0.53, 50)])
    s = service(tmp_path, net)
    look(net, s)
    b = s.bots["r1"]
    assert list(b.chosen) == ["a"] and b.quotes["a"][-1].bid.price == 0.48
    net.book("a", [(0.47, 5), (0.42, 50)], [(0.53, 50)])  # the big bid has gone: so do we
    look(net, s)
    assert b.quotes["a"][-1].bid is None and b.quotes["a"][-1].ask is None


def test_behind_the_orders_of_others(tmp_path):
    net = Net(market("a", v=5), market("thin", v=5))
    net.book("a", [(0.49, 30), (0.48, 60), (0.47, 40)], [(0.51, 200)])
    net.book("thin", [(0.49, 30)], [(0.51, 30)])
    s = service(tmp_path, net, cover=100, back=0.2)
    look(net, s)
    b = s.bots["r1"]
    assert list(b.chosen) == ["a"]
    q = b.quotes["a"][-1]
    assert (q.bid.price, q.bid.ahead, q.ask.price, q.ask.ahead) == (0.47, 40, 0.51, 200)  # 130 shares are hit before our bid


def test_only_old_markets_only_prices_near_zero_or_one(tmp_path):
    old, new, mid = market("old"), market("new"), market("mid")
    old["created_at"] = mid["created_at"] = "2026-12-20T00:00:00Z"
    new["created_at"] = "2026-12-22T17:12:05.123456Z"
    net = Net(old, new, mid)
    for name in ("old", "new"):
        net.book(name, [(0.06, 50)], [(0.09, 50)])
    net.book("mid", [(0.48, 50)], [(0.52, 50)])
    s = service(tmp_path, net, age_h=24, mid_min=0.03, mid_max=0.15)
    assert list(s.bots["r1"].chosen) == ["old"]
    s = service(tmp_path / "2", net, age_h=0, mid_min=0.03)
    assert set(s.bots["r1"].chosen) == {"old", "new", "mid"}
    s = service(tmp_path / "3", net, mid_min=0.03)
    assert set(s.bots["r1"].chosen) == {"old", "mid"}  # a market of today is left out unless a bot asks for it


def test_only_markets_with_a_wide_distance(tmp_path):
    net = Net(market("narrow", v=4.5), market("wide", v=5.5))
    for name in ("narrow", "wide"):
        net.book(name, [(0.48, 50)], [(0.52, 50)])
    assert list(service(tmp_path, net, v_min=0.055).bots["r1"].chosen) == ["wide"]


def test_one_balance_stands_behind_all_markets(tmp_path):
    net = Net(market("a", rate=30), market("b", rate=20), market("c", rate=10))
    for name in "abc":
        net.book(name, [(0.48, 50)], [(0.52, 50)])
    s = service(tmp_path, net, bankroll=60, jump=1)
    look(net, s)
    b = s.bots["r1"]
    assert all(b.quotes[c][-1].bid.shares == b.quotes[c][-1].ask.shares == 50 for c in "abc")  # $48 in each market, $144 together
    net.trade("a", 0.47, 50, buys=False, at=net.t + 30)
    look(net, s)
    assert b.cash == pytest.approx(36)
    assert [(b.quotes[c][-1].bid, b.quotes[c][-1].ask) for c in "bc"] == [(None, None)] * 2  # not enough for both sides any more
    assert b.quotes["a"][-1].bid.shares == 50 and b.quotes["a"][-1].ask.shares == 50  # $24 for the bid, the offer sells what we hold


def test_open_orders_bind_the_money(tmp_path):
    net = Net(market("a", rate=30), market("b", rate=20), market("c", rate=10))
    for name in "abc":
        net.book(name, [(0.48, 50)], [(0.52, 50)])
    s = service(tmp_path, net, bankroll=100, jump=1, bind=1)
    look(net, s)
    b = s.bots["r1"]
    q = {c: b.quotes[c][-1] for c in "abc"}
    assert all(q[c].bid.shares == q[c].ask.shares == 50 for c in "ab") and q["c"].bid is None and q["c"].ask is None  # $48 each
    net.trade("a", 0.47, 50, buys=False, at=net.t + 30)
    look(net, s)
    q = {c: b.quotes[c][-1] for c in "abc"}
    assert b.cash == pytest.approx(76) and q["a"].bid.shares == q["a"].ask.shares == 50  # $24 for the bid, the offer sells what we hold
    assert q["b"].bid.shares == 50 and q["c"].bid is None
    net.trade("b", 0.47, 50, buys=False, at=net.t + 30)
    net.trade("a", 0.47, 50, buys=False, at=net.t + 30)
    look(net, s)
    assert b.cash == pytest.approx(28) and b.quotes["a"][-1].bid is None  # the most it may hold
    assert b.quotes["b"][-1].bid.shares == 50 and b.quotes["b"][-1].ask.shares == 50
    net.trade("b", 0.47, 50, buys=False, at=net.t + 30)
    look(net, s)
    assert b.cash == pytest.approx(4)
    assert [(b.quotes[c][-1].bid, b.quotes[c][-1].ask and b.quotes[c][-1].ask.shares) for c in "abc"] == [(None, 50), (None, 50), (None, None)]


# --------------------------------------------------------------- the reward
def test_pay_is_our_share_of_the_pool_minute_by_minute(tmp_path):
    net = Net(market("a", rate=144))  # ten cents a minute
    net.book("a", [(0.48, 50)], [(0.52, 50)])
    s = service(tmp_path, net)
    look(net, s)
    assert s.bots["r1"].earned == {}  # orders just placed
    look(net, s, 10)
    assert s.bots["r1"].earned["a"] == pytest.approx(10 * 0.10 / 2)
    look(net, s, 50)
    paid = rows(tmp_path, "reward")
    assert len(paid) == 1 and paid[0]["usd"] == pytest.approx(s.bots["r1"].cash - 1000)
    assert paid[0]["markets"] == {"will-a": pytest.approx(paid[0]["usd"], abs=1e-4)}
    assert paid[0]["usd"] + s.bots["r1"].earned.get("a", 0) == pytest.approx(60 * 0.05)


def test_no_orders_and_no_pay_while_nobody_can_trade(tmp_path):
    net = Net(market("a", rate=144))
    net.book("a", [(0.48, 50)], [(0.52, 50)])
    s = service(tmp_path, net, jump=1)
    look(net, s, 3)
    b = s.bots["r1"]
    earned, stopped = b.earned["a"], net.t
    s.guard = Says("exchange_stopped")
    look(net, s)
    assert (b.quotes["a"][-1].bid, b.quotes["a"][-1].ask) == (None, None)
    net.book("a", [(0.40, 50)], [(0.46, 50)])  # an offer under our old bid, which nobody can take
    look(net, s)
    assert not rows(tmp_path, "fill")
    net.trade("a", 0.47, 10, buys=False, at=stopped - 10)  # reported late, from before the stop
    look(net, s)
    (fill,) = rows(tmp_path, "fill")
    assert fill["size_u"] == 10e6 and b.earned["a"] == earned
    s.guard = Says()
    look(net, s)
    assert b.quotes["a"][-1].bid and b.quotes["a"][-1].ask


def test_a_correction_is_taken_off_the_balance_at_the_next_start(tmp_path):
    net = Net(market("a"))
    net.book("a", [(0.48, 50)], [(0.52, 50)])
    service(tmp_path, net)
    with open(tmp_path / "telemetry.jsonl", "a") as fh:
        fh.write(json.dumps({"type": "correction", "bot_id": "r1", "usd": -1.5, "ts": 1, "why": "nobody could trade"}) + "\n")
    assert service(tmp_path, net).bots["r1"].cash == 998.5


def test_less_than_a_dollar_a_day_is_not_paid(tmp_path):
    net = Net(market("a", rate=2))
    net.book("a", [(0.48, 50)], [(0.52, 50)])
    s = service(tmp_path, net, pay_min=0.5)
    net.t = NOW - NOW % 86400 + 86400 - 1801  # half an hour before midnight UTC
    s.day = int(net.t // 86400)
    look(net, s, 40)
    paid = rows(tmp_path, "reward")
    assert paid[-1]["usd"] < 0 and paid[-1]["why"]
    assert s.bots["r1"].cash == pytest.approx(1000)


def test_no_pay_while_an_order_is_used_up(tmp_path):
    net = Net(market("a", rate=144))
    net.book("a", [(0.48, 50)], [(0.52, 50)])
    s = service(tmp_path, net)
    look(net, s)
    net.trade("a", 0.47, 500, buys=False, at=net.t + 30)  # our bid is gone, the offer alone counts a third
    look(net, s)
    assert s.bots["r1"].earned["a"] == pytest.approx(0.10 * (50 / 3) / (50 / 3 + 50))


# ---------------------------------------------------------------- the fills
def test_a_trade_beyond_our_price_fills_us(tmp_path):
    net = Net(market("a"))
    net.book("a", [(0.48, 50)], [(0.52, 50)])
    s = service(tmp_path, net)
    look(net, s)
    net.trade("a", 0.47, 30, buys=False, at=net.t + 30)
    look(net, s)
    f = rows(tmp_path, "fill")
    assert [(r["asset"], r["side"], r["price_u"], r["size_u"], r["source"]) for r in f] == [("a-Y", "BUY", 480_000, 30_000_000, "through")]
    assert s.bots["r1"].cash == pytest.approx(1000 - 30 * 0.48)


def test_a_trade_at_our_price_serves_those_before_us_first(tmp_path):
    net = Net(market("a"))
    net.book("a", [(0.48, 50)], [(0.52, 50)])
    s = service(tmp_path, net)
    look(net, s)
    net.trade("a", 0.52, 40, at=net.t + 30)  # 50 lay there before us
    look(net, s)
    assert rows(tmp_path, "fill") == []
    net.trade("a", 0.52, 30, at=net.t + 30)  # our place in the line has moved up: 10 before us
    look(net, s)
    f = rows(tmp_path, "fill")
    assert [(r["asset"], r["side"], r["price_u"], r["size_u"], r["source"]) for r in f] == [("a-N", "BUY", 480_000, 20_000_000, "queue")]


def test_trades_of_the_other_token_and_older_ones(tmp_path):
    net = Net(market("a"))
    net.book("a", [(0.48, 50)], [(0.52, 50)])
    s = service(tmp_path, net)
    net.trade("a", 0.40, 500, buys=False, at=NOW)  # before our orders
    look(net, s)
    look(net, s)
    assert rows(tmp_path, "fill") == []
    net.trade("a", 0.55, 50, yes=False, at=net.t + 30)  # buys No at 55 = sells Yes at 45
    look(net, s, 2)  # and is counted once
    f = rows(tmp_path, "fill")
    assert [(r["asset"], r["size_u"]) for r in f] == [("a-Y", 50_000_000)]


def test_a_real_order_that_reaches_our_price_trades_with_us(tmp_path):
    net = Net(market("a"))
    net.book("a", [(0.48, 50)], [(0.52, 50)])
    s = service(tmp_path, net)
    look(net, s)
    net.book("a", [(0.44, 50)], [(0.47, 20), (0.48, 5), (0.49, 100)])
    look(net, s)
    f = rows(tmp_path, "fill")
    assert [(r["asset"], r["size_u"], r["source"]) for r in f] == [("a-Y", 25_000_000, "crossed")]


def test_yes_in_hand_is_sold_before_no_is_bought_and_the_holding_is_limited(tmp_path):
    net = Net(market("a"))
    net.book("a", [(0.48, 50)], [(0.52, 50)])
    s = service(tmp_path, net, jump=1)
    look(net, s)
    for _ in range(4):
        net.trade("a", 0.47, 50, buys=False, at=net.t + 30)
        look(net, s)
    b = s.bots["r1"]
    assert b.signed("a") == 100 and b.quotes["a"][-1].bid is None and b.quotes["a"][-1].ask.shares == 50
    for _ in range(3):
        net.trade("a", 0.53, 500, at=net.t + 30)
        look(net, s)
    assert b.signed("a") == -50
    assert [r["side"] for r in rows(tmp_path, "fill")] == ["BUY", "BUY", "SELL", "SELL", "BUY"]
    assert b.cash == pytest.approx(1000 - 100 * 0.48 + 100 * 0.52 - 50 * 0.48)


def test_sells_a_fill_at_once(tmp_path):
    net = Net(market("a"), market("b"))
    for name in "ab":
        net.book(name, [(0.48, 50)], [(0.52, 50)])
    s = service(tmp_path, net, sell_min=0, most=1, jump=1)
    look(net, s)
    net.trade("a", 0.47, 30, buys=False, at=net.t + 30)
    net.trade("b", 0.53, 30, at=net.t + 30)
    net.book("a", [(0.46, 20), (0.44, 5), (0.40, 100)], [(0.52, 50)])
    net.book("b", [(0.48, 50)], [(0.53, 50)])
    look(net, s)
    f = [(r["asset"], r["side"], r["price_u"], r["size_u"], r["liquidity"], float(r["fee"])) for r in rows(tmp_path, "fill")]
    assert f == [("a-Y", "BUY", 480_000, 30_000_000, "maker", 0), ("b-N", "BUY", 480_000, 30_000_000, "maker", 0),
                 ("a-Y", "SELL", 460_000, 20_000_000, "taker", pytest.approx(20 * 0.04 * 0.46 * 0.54, abs=1e-5)),
                 ("a-Y", "SELL", 440_000, 5_000_000, "taker", pytest.approx(5 * 0.04 * 0.44 * 0.56, abs=1e-5)),  # at 40 cents it would lose more than five: the rest stays
                 ("b-N", "SELL", 470_000, 30_000_000, "taker", pytest.approx(30 * 0.04 * 0.47 * 0.53, abs=1e-5))]
    b = s.bots["r1"]
    assert b.signed("a") == 5 and b.signed("b") == 0
    s.sink.close()
    again = RewardPaper(tmp_path, [RewardBot.make("r1")], get=net.get, clock=lambda: net.t).bots["r1"]
    assert again.cash == pytest.approx(b.cash) and again.held["a"].since == pytest.approx(net.t, abs=0.01)


def test_sells_into_a_real_bid_only_once(tmp_path):
    net = Net(market("a"))
    net.book("a", [(0.48, 50)], [(0.52, 50)])
    s = service(tmp_path, net, sell_min=0, most=1, jump=1)
    look(net, s)
    net.trade("a", 0.47, 30, buys=False, at=net.t + 30)
    net.book("a", [(0.46, 8), (0.40, 100)], [(0.52, 50)])
    look(net, s)
    b = s.bots["r1"]
    assert b.signed("a") == 22
    look(net, s)
    assert b.signed("a") == 22  # the bid for eight is still there: it was ours
    net.book("a", [(0.46, 10), (0.40, 100)], [(0.52, 50)])
    look(net, s)
    assert b.signed("a") == 20


def test_open_shares_count_at_what_somebody_pays_for_them(tmp_path):
    net = Net(market("a"), market("b"))
    for name in "ab":
        net.book(name, [(0.48, 50)], [(0.52, 50)])
    s = service(tmp_path, net, most=1, jump=1)
    look(net, s)
    net.trade("a", 0.47, 30, buys=False, at=net.t + 30)
    net.trade("b", 0.53, 30, at=net.t + 30)
    look(net, s)
    assert s.bots["r1"].signed("a") == 30 and s.bots["r1"].signed("b") == -30
    net.book("a", [(0.44, 50)], [(0.52, 50)])
    net.book("b", [(0.48, 50)], [(0.55, 50)])
    look(net, s, 11)
    assert rows(tmp_path, "open_value")[-1]["value"] == pytest.approx(30 * 0.44 + 30 * 0.45)
    net.book("a", [], [(0.02, 50)])  # nobody wants Yes any more
    net.book("b", [], [])
    look(net, s, 11)
    assert rows(tmp_path, "open_value")[-1]["value"] == pytest.approx(30 * 0.48)  # no prices: what was paid for it


def test_waits_before_it_sells_and_offers_what_it_holds_closer_to_the_middle(tmp_path):
    net = Net(market("a", v=5))
    net.book("a", [(0.48, 50)], [(0.52, 50)])
    s = service(tmp_path, net, sell_min=5, out=0.2)
    look(net, s)
    net.trade("a", 0.47, 50, buys=False, at=net.t + 30)
    look(net, s)
    q = s.bots["r1"].quotes["a"][-1]
    assert (q.bid.price, q.ask.price) == (0.48, 0.51)
    look(net, s, 4)
    assert len(rows(tmp_path, "fill")) == 1
    look(net, s)
    assert [r["side"] for r in rows(tmp_path, "fill")] == ["BUY", "SELL"] and s.bots["r1"].held == {}


def test_sells_the_oldest_only_while_cash_is_short(tmp_path):
    net = Net(market("a"), market("b"), market("c"))
    for name in "abc":
        net.book(name, [(0.48, 50)], [(0.52, 50)])
    s = service(tmp_path, net, bankroll=100, sell_min=0, reserve=50, jump=1)
    look(net, s)
    for name in "ba":
        net.trade(name, 0.47, 50, buys=False, at=net.t + 30)
        look(net, s)
    b = s.bots["r1"]
    assert b.cash == pytest.approx(52) and b.held.keys() == {"a", "b"}
    net.trade("c", 0.47, 50, buys=False, at=net.t + 30)
    look(net, s)
    assert b.held.keys() == {"a", "c"} and b.cash == pytest.approx(52 - 0.04 * 0.48 * 0.52 * 50)  # b was bought first


def test_winds_down_without_new_orders(tmp_path):
    net = Net(market("a"), market("b"))
    for name in "ab":
        net.book(name, [(0.48, 50)], [(0.52, 50)])
    s = service(tmp_path, net)
    look(net, s)
    net.trade("a", 0.47, 50, buys=False, at=net.t + 30)
    look(net, s)
    s.sink.close()
    b = RewardBot.make("r1", markets=0, sell_min=0, sell_loss=0.1)
    net.book("a", [(0.48, 30), (0.30, 50)], [(0.52, 50)])
    s = RewardPaper(tmp_path, [b], get=net.get, results=lambda tokens: {}, clock=lambda: net.t)
    look(net, s)
    assert b.chosen == {} and b.signed("a") == 20  # 30 cents would be too large a loss
    look(net, s)
    q = b.quotes["a"][-1]
    assert (q.bid, q.ask.shares) == (None, 20) and not any(x[-1].bid or x[-1].ask for c, x in b.quotes.items() if c != "a")


def test_stays_away_after_a_jump(tmp_path):
    net = Net(market("a"))
    net.book("a", [(0.48, 50)], [(0.52, 50)])
    s = service(tmp_path, net)
    look(net, s)
    net.book("a", [(0.58, 50)], [(0.62, 50)])
    look(net, s)
    b = s.bots["r1"]
    assert b.quotes["a"][-1].bid is None and b.quotes["a"][-1].ask is None
    look(net, s, 50)
    assert b.quotes["a"][-1].bid is None
    look(net, s, 40)
    assert b.quotes["a"][-1].bid.price == 0.58


# ------------------------------------------------------ results and restarts
def test_result_and_restart(tmp_path):
    net = Net(market("a"))
    net.book("a", [(0.48, 50)], [(0.52, 50)])
    s = service(tmp_path, net)
    look(net, s)
    net.trade("a", 0.47, 50, buys=False, at=net.t + 30)
    look(net, s, 70)
    cash = s.bots["r1"].cash
    s.sink.close()
    cash += rows(tmp_path, "open_value")[-1]["not_booked"]
    net.markets = []  # the market no longer pays: only the offer that sells what we hold stays
    s = service(tmp_path, net)
    b = s.bots["r1"]
    assert (b.cash, b.signed("a"), s.n) == (pytest.approx(cash), 50, 1)
    assert b.held["a"].cost == pytest.approx(24) and b.held["a"].pool.v == pytest.approx(0.035)
    assert b.today == pytest.approx(sum(r["usd"] for r in rows(tmp_path, "reward")))
    look(net, s)
    assert b.quotes["a"][-1].bid is None and b.quotes["a"][-1].ask.shares == 50 and b.earned == {}
    net.results["a-Y"] = ["a", True, 0]
    look(net, s, 16)
    end = rows(tmp_path, "settlement")
    assert [(r["asset"], r["winner"], float(r["payout"]), r["cost"]) for r in end] == [("a-Y", True, 50, 24)]
    assert b.held == {} and b.cash == pytest.approx(cash + 50)


def test_a_market_without_a_book_and_a_failed_request(tmp_path):
    net = Net(market("a"), market("b"))
    net.book("a", [(0.48, 50)], [(0.52, 50)])
    s = service(tmp_path, net)
    look(net, s)
    net.books = {}
    look(net, s)
    assert not s.bots["r1"].quotes.get("a")
    waits = []

    def broken(url, body=None, timeout=0):
        raise OSError("no network")

    class Enough(Exception):
        pass

    def sleep(seconds):
        waits.append(seconds)
        if len(waits) == 3:
            raise Enough

    s.get, s.sleep = broken, sleep
    with pytest.raises(Enough):
        s.run()
    assert waits == [120, 240, 300]


def test_books_what_it_earned_when_it_is_stopped(tmp_path, monkeypatch):
    def run(self):
        self.bots["r1"].earned["a"] = 0.5
        signal.raise_signal(signal.SIGTERM)

    monkeypatch.setattr(RewardPaper, "run", run)
    before = signal.getsignal(signal.SIGTERM)
    try:
        with pytest.raises(SystemExit):
            main(["--out", str(tmp_path), "--bot", "r1"])
    finally:
        signal.signal(signal.SIGTERM, before)
    assert [r["usd"] for r in rows(tmp_path, "reward")] == [0.5]


def test_what_a_stopped_program_had_earned_is_written_once(tmp_path):
    net = Net(market("a"))
    net.book("a", [(0.48, 50)], [(0.52, 50)])
    s = service(tmp_path, net)
    look(net, s, 12)
    s.sink.close()
    was = rows(tmp_path, "open_value")[-1]["not_booked"]
    assert was > 0 and rows(tmp_path, "reward") == []
    for _ in range(3):
        again = RewardPaper(tmp_path, [RewardBot.make("r1")], get=net.get, clock=lambda: net.t)
        assert again.bots["r1"].cash == pytest.approx(1000 + was)
        again.sink.close()
    assert [r["usd"] for r in rows(tmp_path, "reward")] == [pytest.approx(was)]


def test_unknown_parameter():
    with pytest.raises(ValueError):
        RewardBot.make("r1", bakc=0.4)


def test_a_trade_just_before_a_market_is_left_still_counts(tmp_path):
    net = Net(market("a"))
    net.book("a", [(0.48, 50)], [(0.52, 50)])
    s = service(tmp_path, net)
    look(net, s, 29)
    net.markets = []
    net.trade("a", 0.47, 50, buys=False, at=net.t + 30)
    look(net, s)
    b = s.bots["r1"]
    assert b.chosen == {} and b.signed("a") == 50
    look(net, s)
    assert b.quotes["a"][-1].bid is None


def test_weather_is_left_to_the_weather_bots(tmp_path):
    net = Net(market("a"), market("b") | {"question": "Will the highest temperature in Paris be 6°C on December 26?"})
    for name in "ab":
        net.book(name, [(0.48, 50)], [(0.52, 50)])
    assert list(service(tmp_path, net).bots["r1"].chosen) == ["a"]


def test_leaves_out_what_somebody_will_say(tmp_path):
    net = Net(market("a"), market("b", rate=100) | {"question": 'Will Jensen Huang say "Blackwell" during his CES 2027 keynote?'})
    for name in "ab":
        net.book(name, [(0.48, 50)], [(0.52, 50)])
    assert list(service(tmp_path / "1", net).bots["r1"].chosen) == ["a"]
    assert list(service(tmp_path / "2", net, words=1).bots["r1"].chosen) == ["b", "a"]


def test_leaves_a_market_that_has_moved_far_since_yesterday(tmp_path):
    net = Net(market("a"), market("b") | {"one_day_price_change": -0.13}, market("c") | {"one_day_price_change": 0.12})
    for name in "abc":
        net.book(name, [(0.48, 50)], [(0.52, 50)])
    s = service(tmp_path, net)
    assert sorted(s.bots["r1"].chosen) == ["a", "c"]
    net.markets[2]["one_day_price_change"] = 0.2
    look(net, s, 10)
    assert sorted(s.bots["r1"].chosen) == ["a"]


# ---------------------------------------------------------- how often it looks
def test_a_bot_that_looks_more_often_gets_out_of_the_way(tmp_path):
    net = Net(market("a"))
    net.book("a", [(0.48, 50)], [(0.52, 50)])
    s = RewardPaper(tmp_path, [RewardBot.make("slow"), RewardBot.make("fast", look_s=15)], get=net.get, results=lambda tokens: {}, clock=lambda: net.t, sleep=lambda s: None)
    s.look()
    for _ in range(8):
        net.t += 15
        s.look()
    slow, fast = s.bots["slow"], s.bots["fast"]
    assert slow.quotes["a"][-1].ask.price == fast.quotes["a"][-1].ask.price == 0.52
    paid = slow.earned["a"]
    for step in (1, 2, 3):  # a cent every 15 seconds, the slow one stays where it is
        net.t += 15
        net.book("a", [(0.48 + step / 100, 50)], [(0.52 + step / 100, 50)])
        s.look()
        assert slow.quotes["a"][-1].ask.price == 0.52 and fast.quotes["a"][-1].ask.price == pytest.approx(0.52 + step / 100)
    assert slow.earned["a"] > paid  # and goes on earning
    assert rows(tmp_path, "fill") == []
    net.trade("a", 0.54, 50, at=net.t + 5)
    net.t += 15
    s.look()
    assert [r["bot_id"] for r in rows(tmp_path, "fill")] == ["slow"] and slow.quotes["a"][-1].ask.price == 0.55


def test_waits_as_long_as_the_fastest_bot(tmp_path):
    net, waits = Net(market("a")), []

    def sleep(sec):
        waits.append(sec)
        if len(waits) == 3:
            raise KeyboardInterrupt

    s = RewardPaper(tmp_path, [RewardBot.make("slow"), RewardBot.make("fast", look_s=15)], get=net.get, results=lambda tokens: {}, clock=lambda: net.t, sleep=sleep)
    with pytest.raises(KeyboardInterrupt):
        s.run()
    assert waits == [15, 15, 15]


# ------------------------------------------------------- the price after a fill
def test_follows_the_price_for_six_hours_after_a_fill(tmp_path):
    net = Net(market("a"))
    net.book("a", [(0.48, 50)], [(0.52, 50)])
    s = service(tmp_path, net, sell_min=0)
    look(net, s)
    net.trade("a", 0.47, 50, buys=False, at=net.t + 30)
    look(net, s)
    assert [r["side"] for r in rows(tmp_path, "fill")] == ["BUY", "SELL"]
    net.markets = []  # it pays nothing any more
    look(net, s, 15)
    assert not s.bots["r1"].chosen and not s.bots["r1"].held
    net.book("a", [(0.38, 50)], [(0.42, 50)])
    look(net, s, 5)
    net.book("a", [(0.28, 50)], [(0.32, 50)])
    look(net, s, 6 * 60)
    net.book("a", [(0.18, 50)], [(0.22, 50)])
    look(net, s, 5)
    seen = [r["m"]["a"] for r in map(json.loads, open(tmp_path / "middles.jsonl")) if "a" in r["m"]]
    assert seen == [0.5, 0.4, 0.3]


def test_a_market_is_over_on_the_day_its_question_names():
    from polysim.rewards import known_by, seconds
    end = seconds("2026-12-31T23:59:00Z")
    day = lambda s: seconds(s + "T05:00:00Z")  # midnight in New York
    assert known_by("Shipping targeted in Hormuz on December 26, 2026?", end) == day("2026-12-27")
    assert known_by("Will Ukraine target Moscow on December 27?", end) == day("2026-12-28")  # no year: the last one before the end
    assert known_by("Will it happen by February 28?", seconds("2027-03-02T00:00:00Z")) == day("2027-03-01")
    assert known_by("Neither on December 3 nor on December 9, 2026?", end) == day("2026-12-10")
    # nothing earlier than the listing's end, no day at all, no end
    assert known_by("Will Trump pardon Maxwell by December 31, 2026?", end) == end
    assert known_by("Will inflation be over 3% in December?", end) == end and known_by("By May 5?", float("inf")) == float("inf")
    assert known_by("By May 5, 2027?", float("inf")) == day("2027-05-06")
    assert known_by("Will he resign on June 31, 2026?", end) == end
