import gzip
import json
import math
from dataclasses import replace
from datetime import datetime, timezone

import pytest
from helpers import Says

from polysim.slow import Book, Market, Position, SlowBot, SlowPaper, dearest, dollars, parse_hit, parse_market, short_window
from polysim.slowfair import SlowFair, half_hour

NOW = 1797872400.0  # 21 Dec 2026 17:00 UTC, noon in New York
END = NOW + 3 * 86400


def gamma(slug, question, end=END, coin="Bitcoin", ids=None):
    return {"slug": slug, "conditionId": "0x" + slug, "question": question, "outcomes": '["Yes", "No"]',
            "clobTokenIds": json.dumps(ids or [f"{slug}-Y", f"{slug}-N"]), "feesEnabled": True,
            "feeSchedule": {"rate": 0.01, "takerOnly": True},
            "endDate": f"2026-12-{21 + round((end - NOW) / 86400)}T17:00:00Z",
            "description": 'Resolves "Yes" if the candle closing at 12:00 in the ET timezone (noon) closes higher'}


class Net:
    """Gamma, Binance and the order books, by hand."""

    def __init__(self, events):
        self.t = NOW
        self.events, self.books, self.price, self.posts = events, {}, {"BTCUSDT": 47000.0, "ETHUSDT": 1700.0}, 0
        self.by_slug = {}

    def get(self, url, body=None, timeout=0):
        if "gamma" in url:
            return self.by_slug.get(url.split("slug=")[1], []) if "?slug=" in url else self.events
        if "/klines" in url:
            q = dict(x.split("=") for x in url.split("?")[1].split("&"))
            n, last = int(q["limit"]), int(self.t) // 60 * 60
            if q["interval"] == "1s":  # a cent a second up to the price of now
                t0 = int(q["startTime"]) // 1000
                return [[t * 1000, 0, 0, 0, str(self.price[q["symbol"]] - (t0 + n - 1 - t) * 0.01)] for t in range(t0, t0 + n)]
            t0 = int(q["startTime"]) // 1000 if "startTime" in q else last - (n - 1) * 60
            px = self.price[q["symbol"]]
            # a quiet zigzag of 4 bp a minute, ending at the present price
            at = lambda t: str(px * (1.0004 if (last - t) // 60 % 2 else 1.0))
            return [[t * 1000, at(t - 60), 0, 0, at(t)] for t in range(t0, last + 1, 60)][:n]
        self.posts += 1
        return [{"asset_id": b["token_id"], **self.books[b["token_id"]]} for b in body if b["token_id"] in self.books]

    def book(self, tok, bid, ask, size=1000):
        self.books[tok] = {"bids": [{"price": str(bid), "size": str(size)}], "asks": [{"price": str(ask), "size": str(size)}]}


def service(tmp_path, net, *bots, **kw):
    return SlowPaper(tmp_path, list(bots), get=net.get, clock=lambda: net.t, sleep=lambda s: None, **kw)


def rows(tmp_path, kind):
    return [r for r in map(json.loads, open(tmp_path / "telemetry.jsonl")) if r["type"] == kind]


def test_markets_are_read_from_their_questions():
    assert dollars("between $36,000 and $38,500 on march 3") == [36000.0, 38500.0] and dollars("above $1.5m") == [1.5e6]
    m = parse_market(gamma("a", "Will the price of Bitcoin be above $46,000 on December 24?"), "ev")
    assert (m.coin, m.lo, m.hi, m.end, m.yes, m.no, m.fee_rate) == ("btc", 46000.0, math.inf, END, "a-Y", "a-N", 0.01)
    m = parse_market(gamma("b", "Will the price of Ethereum be between $1,600 and $1,700 on December 24?"), "ev")
    assert (m.coin, m.lo, m.hi) == ("eth", 1600.0, 1700.0)
    assert parse_market(gamma("c", "Will the price of Bitcoin be less than $36,000 on December 24?"), "ev").lo == 0.0
    assert parse_market(gamma("d", "Will Bitcoin reach $60,000 in December?"), "ev") is None
    assert parse_market(gamma("e", "Will the price of Dogecoin be above $0.09 on December 24?"), "ev") is None
    m = parse_market(gamma("f", "Will the price of XRP be between $0.80 and $0.90 on December 24?"), "ev")
    assert (m.coin, m.lo, m.hi) == ("xrp", 0.8, 0.9)


def test_fair_price_is_a_sane_chance():
    f = SlowFair("btc")
    for i in range(43400):
        f.add(NOW - (43400 - i) * 60, 47000.0 * (1.0005 if i % 2 else 1.0))
    assert f.ready
    day, week = NOW + 86400, NOW + 7 * 86400
    assert f.p_above(NOW, day, 47000 * 1.00025, 47000 * 1.00025) == pytest.approx(0.5, abs=0.01)
    up, down = f.p_above(NOW, day, 48000, 47000), f.p_above(NOW, day, 47000 ** 2 / 48000, 47000)
    assert up == pytest.approx(1 - down, abs=1e-9) and 0.02 < up < 0.5  # both directions alike
    assert f.p_above(NOW, week, 48000, 47000) > up  # more time, more chance
    assert f.p_touch(NOW, day, 48000, True, 47000) > up and f.p_touch(NOW, day, 46900, True, 47000) == 1.0
    assert f.p_above(NOW, day, 0.0, 47000) == 1.0
    assert half_hour(NOW) == 24 and half_hour(NOW + 86400 + 1800) == 48 + 25  # Monday noon, Tuesday 12:30


def test_a_cheap_favourite_is_bought_once_and_settled(tmp_path):
    net = Net([{"slug": "btc-above", "markets": [gamma("a", "Will the price of Bitcoin be above $44,000 on December 24?")]}])
    net.book("a-Y", 0.78, 0.80)
    net.book("a-N", 0.20, 0.22)
    sp = service(tmp_path, net, SlowBot.make("v1", max_exposure=50), results=lambda toks: {t: ["0xa", t == "a-Y", 5] for t in toks})
    sp.look()
    (f,) = rows(tmp_path, "fill")
    assert f["asset"] == "a-Y" and f["price_u"] == 800_000 and f["size_u"] == 25_000_000 and f["edge"] > 0.02
    assert float(f["fee"]) == pytest.approx(0.01 * 0.8 * 0.2 * 25) and sp.bots["v1"].cash == pytest.approx(980 - 0.04)
    net.t += 30
    sp.look()
    assert len(rows(tmp_path, "fill")) == 1  # one buy per market
    again = service(tmp_path, net, SlowBot.make("v1"), results=sp.results)  # a restart keeps what it holds
    assert again.bots["v1"].cash == pytest.approx(980 - 0.04) and again.bots["v1"].held["a-Y"].shares == 25
    assert again.bots["v1"].held["a-Y"].market.hi == math.inf and "a" in again.bots["v1"].traded
    assert service(tmp_path, net, SlowBot.make("v2"), results=sp.results).n == 1  # trade numbers go on when the bot is taken out
    net.t = END + 200
    again.look()
    (s,) = rows(tmp_path, "settlement")
    assert s["winner"] is True and s["payout"] == "25.0" and again.bots["v1"].cash == pytest.approx(1005 - 0.04)
    assert not again.bots["v1"].held


def test_open_shares_keep_their_last_price_until_the_result_is_there(tmp_path):
    net = Net([{"slug": "btc-above", "markets": [gamma("a", "Will the price of Bitcoin be above $44,000 on December 24?")]}])
    net.book("a-Y", 0.78, 0.80)
    net.book("a-N", 0.20, 0.22)
    known = {}
    sp = service(tmp_path, net, SlowBot.make("v1", max_exposure=50), results=lambda toks: known)
    sp.look()  # buys 25 shares for $20.04
    net.t = END - 700
    net.book("a-Y", 0.97, 0.99)
    net.price["BTCUSDT"] = 47500.0
    sp.look()
    assert rows(tmp_path, "open_value")[-1]["value"] == pytest.approx(25 * 0.97)
    net.t, net.books = END + 700, {}  # over, nobody trades any more, no result yet
    sp.look()
    assert rows(tmp_path, "open_value")[-1]["value"] == pytest.approx(25 * 0.97) and "a-Y" in sp.bots["v1"].held
    known["a-Y"] = ["0xa", True, 5]
    for net.t in (END + 1400, END + 2100):
        sp.look()
    assert rows(tmp_path, "settlement")[-1]["payout"] == "25.0" and rows(tmp_path, "open_value")[-1]["value"] == 0


def test_the_fill_uses_the_book_after_the_delay(tmp_path):
    net = Net([{"slug": "btc-above", "markets": [gamma("a", "Will the price of Bitcoin be above $44,000 on December 24?")]}])
    net.book("a-Y", 0.78, 0.80)
    net.book("a-N", 0.20, 0.22)
    sp = service(tmp_path, net, SlowBot.make("v1", max_exposure=50))
    sp.sleep = lambda s: net.book("a-Y", 0.80, 0.83)  # somebody else took it
    sp.look()
    assert not rows(tmp_path, "fill") and rows(tmp_path, "missed")[0]["limit"] == 0.8 and sp.bots["v1"].cash == 1000


def test_exposure_stays_near_zero_and_limits_hold(tmp_path):
    ms = [gamma(f"u{k}", f"Will the price of Bitcoin be above ${k},000 on December 24?") for k in (43, 44, 45)]
    ms += [gamma(f"o{k}", f"Will the price of Bitcoin be above ${k},000 on December 24?") for k in (49, 50, 51)]
    net = Net([{"slug": "btc-above", "markets": ms}])
    for m in ms:
        up = m["slug"][0] == "u"  # favourites on both sides of the price, all at 80c
        net.book(m["slug"] + "-Y", *((0.78, 0.80) if up else (0.20, 0.22)))
        net.book(m["slug"] + "-N", *((0.20, 0.22) if up else (0.78, 0.80)))
    free = service(tmp_path / "free", net, SlowBot.make("v", max_exposure=99, max_end_usd=1000, edge_min=-1))
    free.look()
    assert len(rows(tmp_path / "free", "fill")) == 6
    sp = service(tmp_path / "a", net, SlowBot.make("v", max_exposure=1.5, max_end_usd=1000, edge_min=-1))
    for _ in range(4):
        sp.look()
        net.t += 30
    got = rows(tmp_path / "a", "fill")
    assert all(abs(f["exposure_after"]) <= 1.5 for f in got) and {f["slug"][0] for f in got} == {"u", "o"}
    sp = service(tmp_path / "b", net, SlowBot.make("v", max_exposure=99, max_end_usd=40, edge_min=-1))
    sp.look()
    assert len(rows(tmp_path / "b", "fill")) == 2


def test_it_can_sell_when_the_market_pays_the_fair_price(tmp_path):
    net = Net([{"slug": "btc-above", "markets": [gamma("a", "Will the price of Bitcoin be above $44,000 on December 24?")]}])
    net.book("a-Y", 0.78, 0.80)
    net.book("a-N", 0.20, 0.22)
    sp = service(tmp_path, net, SlowBot.make("v2", max_exposure=50, exit_edge=0))
    sp.look()
    net.t += 30
    net.book("a-Y", 0.999, 1.0)
    sp.look()
    f = rows(tmp_path, "fill")
    assert [x["side"] for x in f] == ["BUY", "SELL"] and f[1]["price_u"] == 999_000 and not sp.bots["v2"].held
    assert sp.bots["v2"].cash == pytest.approx(1000 - 20 - 0.04 + 24.975 - 0.01 * 0.999 * 0.001 * 25, abs=1e-4)


def test_while_nobody_can_trade_it_only_watches_and_before_a_stop_it_only_sells(tmp_path):
    net = Net([{"slug": "btc-above", "markets": [gamma("a", "Will the price of Bitcoin be above $44,000 on December 24?")]}])
    dear = lambda: (net.book("a-Y", 0.78, 0.80), net.book("a-N", 0.20, 0.22))
    dear()
    sp = service(tmp_path, net, SlowBot.make("v2", max_exposure=50, exit_edge=0, max_buys=9, usual=1), guard=(says := Says("exchange_stopped")))
    sides = lambda: [f["side"] for f in rows(tmp_path, "fill")]

    def look(why):
        says.said, net.t = why, net.t + 30
        sp.look()

    look("exchange_stopped")
    assert sides() == [] and not any(sp.past.values())  # books that stand still say nothing about the usual gap
    look("exchange_announced")
    assert sides() == []
    look("")
    assert sides() == ["BUY"] and any(sp.past.values())
    net.book("a-Y", 0.999, 1.0)
    for why in ("exchange_stopped", "exchange_starting", "exchange_unknown"):
        look(why)
    assert sides() == ["BUY"]
    look("exchange_announced")
    assert sides() == ["BUY", "SELL"]
    dear()
    look("exchange_outage")
    assert sides() == ["BUY", "SELL"]


def test_a_correction_is_taken_off_the_balance_at_the_next_start(tmp_path):
    service(tmp_path, Net([]), SlowBot.make("v1"), SlowBot.make("v2"))
    with open(tmp_path / "telemetry.jsonl", "a") as fh:
        fh.write(json.dumps({"type": "correction", "bot_id": "v1", "usd": -80.5, "ts": 1, "why": "nobody could trade"}) + "\n")
    assert [b.cash for b in service(tmp_path, Net([]), SlowBot.make("v1"), SlowBot.make("v2")).bots.values()] == [919.5, 1000]


def test_it_sells_into_a_real_bid_only_once(tmp_path):
    """v26 on 29 December: 150 shares in 28 seconds, 30 times into the same bid for five."""
    net = Net([{"slug": "btc-above", "markets": [gamma("a", "Will the price of Bitcoin be above $44,000 on December 24?")]}])
    net.book("a-Y", 0.78, 0.80)
    net.book("a-N", 0.20, 0.22)
    sp = service(tmp_path, net, SlowBot.make("v26", max_exposure=99, exit_edge=0, usd=80))
    sp.look()
    sold = []
    for bid, size in ((0.999, 12), (0.999, 12), (0.999, 8), (0.999, 11), (0.999, 30), (0.50, 900), (0.999, 900)):
        net.t += 1
        net.book("a-Y", bid, 1.0, size)
        net.book("a-N", 0.0001, round(1 - bid, 4), size)
        sp.look()
        sold.append(round(100 - (sp.bots["v26"].held["a-Y"].shares if sp.bots["v26"].held else 0), 2))
    assert sold == [12, 12, 12, 12, 34, 34, 100]  # 3 new shares are no order; the 50c are too little, and then the old bids are gone
    assert not rows(tmp_path, "missed")


def test_in_the_last_two_hours_it_takes_every_offer_that_is_cheap_enough(tmp_path):
    assert dearest(0.90, 0.02, 0.01, 0.98) == 0.87 and dearest(0.999, 0.01, 0.01, 0.95) == 0.95
    net = Net([{"slug": "btc-above", "markets": [gamma("a", "Will the price of Bitcoin be above $46,900 on December 24?")]}])
    net.t = END - 3600
    kw = dict(min_hours=0.25, max_hours=2, max_price=0.98, usd=200, max_exposure=1000, max_end_usd=600)
    sp = service(tmp_path, net, SlowBot.make("v4", **kw), SlowBot.make("v4b", sweep=1, **kw))
    net.book("a-N", 0.05, 0.99)
    sp.look()
    m = sp.markets["a"]
    f = sp.spots["btc"].p_yes(m, net.t)
    assert 0.6 < f < 0.95 and not rows(tmp_path, "fill")
    top = dearest(f, 0.02, 0.01, 0.98)
    asks = [(top - 0.03, 50), (top - 0.01, 60), (top, 40), (round(top + 0.01, 2), 5000)]
    net.books["a-Y"] = {"bids": [], "asks": [{"price": f"{p:.2f}", "size": str(n)} for p, n in asks]}
    net.t += 30
    sp.look()
    got = {x["bot_id"]: x for x in rows(tmp_path, "fill")}
    assert got["v4"]["size_u"] == 50e6 and got["v4b"]["size_u"] == 150e6  # the best offer, and all three cheap ones
    assert got["v4b"]["price_u"] == round(sum(p * n for p, n in asks[:3]) / 150 * 1e6)
    assert got["v4b"]["left_h"] == pytest.approx(0.99, abs=0.01)


def test_the_stake_can_grow_with_the_gap(tmp_path):
    assert [SlowBot.make("a", edge_min=0.04, usd_top=60).stake(e) for e in (0.04, 0.08, 0.2)] == [20.0, 40.0, 60.0]
    assert SlowBot.make("b", edge_min=0.04).stake(0.2) == 20.0
    net = Net([{"slug": "btc-above", "markets": [gamma("a", "Will the price of Bitcoin be above $44,000 on December 24?")]}])
    net.book("a-Y", 0.68, 0.70)
    sp = service(tmp_path, net, SlowBot.make("v5s", max_exposure=50, usd_top=60))
    sp.look()
    (f,) = rows(tmp_path, "fill")
    assert f["edge"] > 0.06 and f["size_u"] / 1e6 * 0.7 == pytest.approx(60, abs=0.01)


def test_the_bet_can_follow_the_gap(tmp_path):
    b = SlowBot.make("v38", kinds="1h", min_hours=0.05, max_hours=0.67, min_price=0.5, max_price=0.97, edge_min=0.03, usd=250, bet_kelly=0.25,
                     max_buys=99, rebuy_min=0.1, sweep=1, max_exposure=999, max_end_usd=300, all_end_usd=300)
    sp = service(tmp_path, Net([]), b)
    sp.spots["btc"].update(NOW)
    m = Market("a", "0xa", "e", "btc", 47000.0, math.inf, NOW + 1800, "Y", "N", 0.0, kind="1h")

    def want(fair, ask, other=0.99):
        books = {"Y": Book([(ask - 0.02, 900.0)], [(ask, 900.0)]), "N": Book([(0.01, 900.0)], [(other, 900.0)])}
        return [(o["yes"], round(o["usd"], 2)) for o in b.wants(NOW, {"a": m}, books, sp.spots, {"a": fair}, {})]

    assert want(0.76, 0.70) == [(True, 50.0)]  # 6c on the 30c it can win, a quarter of that part of $1,000
    b.cash, b.held["Y"], b.had["Y"] = 950.0, Position(m, True, 71.4, 50.0), {}
    assert want(0.76, 0.70) == want(0.78, 0.70) == []  # it has what fits, or nearly
    assert want(0.80, 0.70) == [(True, 33.33)]
    assert want(0.30, 0.90, other=0.60) == []  # never the other side as well
    b.held["Y"].cost, b.cash = 240.0, 9000.0
    assert want(0.90, 0.70) == []  # at most usd on a side
    b.held.clear()
    b.p["all_end_usd"] = 100.0
    assert want(0.90, 0.70) == [(True, 100.0)]


def test_a_small_account_sends_the_smallest_order_and_grows(tmp_path):
    """v39, a rehearsal of v4b from $20: a fifth of the balance a buy, never under the exchange's five shares."""
    kw = dict(min_hours=0.25, max_hours=2, max_price=0.98, sweep=1, bankroll=20, grow=1, usd=4, max_end_usd=15, max_exposure=6)
    m = Market("a", "0xa", "e", "btc", 47000.0, math.inf, END, "Y", "N", 0.01)
    books, spots = {"Y": Book([], [(0.90, 900.0)]), "N": Book([], [(0.99, 900.0)])}, {"btc": type("S", (), {"exposure": lambda *a: 0.0})()}

    def buys(cash, **more):
        b = SlowBot.make("v39", **kw, **more)
        b.cash = cash
        return [round(o["usd"] / o["limit"], 2) for o in b.wants(END - 3600, {"a": m}, books, spots, {"a": 0.96}, {})]

    limit = dearest(0.96, 0.02, 0.01, 0.98)
    assert buys(20.0) == [pytest.approx(4 / limit, abs=0.01)] and 4 / limit < 5  # $4 at up to 93c or 94c: refused by the exchange
    (smallest,) = buys(20.0, min_order=1)
    assert 5 <= smallest < 5.02
    assert buys(60.0, min_order=1) == [pytest.approx(12 / limit, abs=0.01)]
    assert buys(4.0, min_order=1) == []  # not enough left for one


def test_the_strike_chance_changes_smoothly_into_the_last_hours():
    from polysim.minutes import LeadFair
    f = LeadFair("btc")
    for i in range(43400):
        f.add(NOW - (43400 - i) * 60, 47000.0 * (1.0005 if i % 2 else 1.0))
    f.refresh()
    near = f.p_above(NOW, NOW + 179 * 60, 47300, 47000)
    assert near == pytest.approx(f.p_above(NOW, NOW + 182 * 60, 47300, 47000), abs=0.03)
    assert f.p_above(NOW, NOW + 1800, 47300, 47000) < near < 0.5  # less time, less chance
    assert f.p_above(NOW, NOW + 1800, 47000 ** 2 / 47300, 47000) == pytest.approx(1 - f.p_above(NOW, NOW + 1800, 47300, 47000), abs=1e-9)
    assert f.sd_ahead(NOW, 0.25) == pytest.approx(f.sd_ahead(NOW, 1) / 2)  # the last minute counts second by second
    assert f.p_above(NOW, NOW + 15, 46980, 47000) > f.p_above(NOW, NOW + 60, 46980, 47000) > 0.5


def test_the_daily_up_down_window_is_traded_like_an_above_market(tmp_path):
    start = int(NOW)  # noon in New York
    net = Net([])
    net.by_slug[f"btc-updown-1d-{start}"] = [{"slug": f"btc-updown-1d-{start}", "markets": [
        {"slug": f"btc-updown-1d-{start}", "conditionId": "0xd", "outcomes": '["Up", "Down"]', "feesEnabled": True,
         "clobTokenIds": '["U", "D"]', "feeSchedule": {"rate": 0.01}}]}]
    net.t = NOW + 23 * 3600 + 60
    s = service(tmp_path, net, SlowBot.make("v4", min_hours=0.25, max_hours=2, max_price=0.98, max_exposure=10))
    s.look()
    m = s.markets[f"btc-updown-1d-{start}"]
    assert m.lo == pytest.approx(47000 - 0.295) and (m.end, m.yes, m.fee_rate) == (NOW + 86400, "U", 0.01)
    net.price["BTCUSDT"] = 47350.0  # 0.7 % above the strike an hour before the end of a quiet day
    net.book("U", 0.80, 0.82)
    net.book("D", 0.18, 0.20)
    net.t += 60
    s.look()
    (f,) = rows(tmp_path, "fill")
    assert (f["asset"], f["price_u"], f["slug"]) == ("U", 820000, m.slug)
    net.t = NOW + 86400 + 60
    s.next_discover = 0
    s.look()
    assert f"btc-updown-1d-{start + 86400}" not in s.markets  # the next window is not on Gamma yet


def test_hourly_windows_of_other_coins(tmp_path):
    def window(coin, start):
        slug = f"{coin}-updown-1h-{int(start)}"
        return slug, [{"slug": slug, "markets": [
            {"slug": slug, "conditionId": "0x" + slug, "outcomes": '["Up", "Down"]', "feesEnabled": True,
             "clobTokenIds": json.dumps([f"{coin}U{int(start)}", f"{coin}D{int(start)}"]), "feeSchedule": {"rate": 0.01}}]}]

    net = Net([])
    net.price |= {"SOLUSDT": 70.0}
    t0 = NOW + 3600
    net.t = t0 + 1200
    net.by_slug |= dict([window("eth", t0), window("sol", t0)])
    kw = dict(kinds="1h", min_hours=0.07, max_hours=0.83, min_price=0.3, max_price=0.9, edge_min=0.05, exit_edge=0,
              max_exposure=500)
    sp = service(tmp_path, net, SlowBot.make("v6", coins="eth,sol", **kw), SlowBot.make("v5"))
    sp.look()
    assert {(m.coin, m.kind, m.end, m.avg_s) for m in sp.markets.values()} == {(c, "1h", t0 + 3600, 60.0) for c in ("eth", "sol")}
    m = sp.markets[window("eth", t0)[0]]
    even, up = sp.spots["eth"].p_yes(m, net.t, m.lo), sp.spots["eth"].p_yes(m, net.t, m.lo * 1.001)
    assert even == pytest.approx(0.5) and 0.6 < up < 0.95
    net.price["ETHUSDT"] = m.lo * 1.001
    net.book(f"ethU{int(t0)}", up - 0.09, up - 0.08)
    net.book(f"ethD{int(t0)}", 1.08 - up, 1.09 - up)
    net.t += 30
    sp.look(near=True)
    (f,) = rows(tmp_path, "fill")
    assert (f["bot_id"], f["asset"], f["side"]) == ("v6", f"ethU{int(t0)}", "BUY")
    net.book(f"ethU{int(t0)}", up + 0.02, up + 0.03)
    net.t += 30
    sp.look(near=True)
    assert [x["side"] for x in rows(tmp_path, "fill")] == ["BUY", "SELL"]
    net.t = t0 + 3600 + 10  # the next hour: one of the two is listed, the other a minute later
    net.by_slug |= dict([window("eth", t0 + 3600)])
    sp.look()
    assert {k for k, m in sp.markets.items() if m.end > net.t} == {window("eth", t0 + 3600)[0]}
    net.by_slug |= dict([window("sol", t0 + 3600)])
    net.t += 70
    sp.look()
    assert {k for k, m in sp.markets.items() if m.end > net.t} == {window(c, t0 + 3600)[0] for c in ("eth", "sol")}


def test_other_coins_are_followed_only_by_bots_that_trade_them(tmp_path):
    net = Net([{"slug": "x", "markets": [
        gamma("s", "Will the price of Solana be above $65 on December 24?"),
        gamma("x", "Will the price of XRP be between $0.80 and $0.90 on December 24?"),
        gamma("b", "Will the price of Bitcoin be above $44,000 on December 24?")]}])
    net.price |= {"SOLUSDT": 70.0, "XRPUSDT": 0.85}
    for t in ("s", "x", "b"):
        net.book(t + "-Y", 0.79, 0.80)
        net.book(t + "-N", 0.20, 0.21)
    kw = dict(max_exposure=99, min_hours=0.25)
    sp = service(tmp_path, net, SlowBot.make("v1", **kw), SlowBot.make("v5", coins="sol,xrp", max_hours=3, **kw))
    sp.look()
    assert {(f["bot_id"], f["slug"]) for f in rows(tmp_path, "fill")} == {("v1", "b")}
    assert set(rows(tmp_path, "marks")[0]["markets"]) == {"b"}  # nobody asked for the others yet
    net.t = END - 7200
    sp.look()
    assert {(f["bot_id"], f["slug"]) for f in rows(tmp_path, "fill")} == {("v1", "b"), ("v5", "s"), ("v5", "x")}


def test_coins_that_move_together_are_one_bet(tmp_path):
    net = Net([{"slug": "x", "markets": [
        gamma("s", "Will the price of Solana be above $65 on December 24?"),
        gamma("e", "Will the price of Ethereum be above $1,000 on December 24?"),
        gamma("b", "Will the price of Bitcoin be above $44,000 on December 24?")]}])
    net.price |= {"SOLUSDT": 70.0}
    for t in ("s", "e", "b"):
        net.book(t + "-Y", 0.79, 0.80)
        net.book(t + "-N", 0.20, 0.21)
    net.t = END - 7200
    kw = dict(coins="btc,eth,sol", min_hours=0.25, max_hours=3, max_exposure=99, usd=20, max_end_usd=20, edge_min=-1, min_price=0.5)
    sp = service(tmp_path, net, SlowBot.make("v1", **kw), SlowBot.make("v5", all_end_usd=45, **kw))
    for _ in range(3):
        sp.look()
        net.t += 30
    count = lambda: {b: sum(f["bot_id"] == b for f in rows(tmp_path, "fill")) for b in ("v1", "v5")}
    assert count() == {"v1": 3, "v5": 2}  # $20 on each coin, but only $45 on all together
    sp = service(tmp_path, net, SlowBot.make("v1", **kw), SlowBot.make("v5", all_end_usd=45, **kw))
    sp.look()
    assert count() == {"v1": 3, "v5": 2}  # and it knows after a restart


def test_a_bots_bets_move_with_its_balance(tmp_path):
    b = SlowBot.make("v5", usd=20, usd_top=60, edge_min=0.04, side_usd=40, max_end_usd=100, all_end_usd=160, max_exposure=80, grow=1)
    still = SlowBot.make("v1", usd=20, usd_top=60, edge_min=0.04, side_usd=40, max_end_usd=100, all_end_usd=160, max_exposure=80)
    m = Market("m", "c", "e", "btc", 1.0, math.inf, END, "Y", "N", 0.01)
    assert [b.stake(0.04), b.stake(0.2), b.side_room("Y"), b.end_room(m, {}), b.sized("max_exposure")] == [20, 60, 40, 100, 80]
    b.cash = still.cash = 250.0  # what it lost shrinks its bets, so it never runs dry
    assert [b.stake(0.04), b.stake(0.2), b.side_room("Y"), b.end_room(m, {}), b.sized("max_exposure")] == [5, 15, 10, 25, 20]
    assert [still.stake(0.04), still.stake(0.2), still.side_room("Y"), still.end_room(m, {})] == [20, 60, 40, 100]
    b.held["Y"] = Position(m, True, 3000.0, 1750.0)  # open shares count at their cost
    assert b.stake(0.04) == 40 and b.end_room(m, {("eth", END): 300.0}) == 20  # of $320 on all coins that end together


def test_a_bot_may_buy_again_after_a_while_also_after_a_restart(tmp_path):
    net = Net([{"slug": "btc-above", "markets": [gamma("a", "Will the price of Bitcoin be above $44,000 on December 24?")]}])
    net.book("a-Y", 0.78, 0.80)
    net.book("a-N", 0.20, 0.22)
    make = lambda: [SlowBot.make("v1", max_exposure=99), SlowBot.make("v5", max_exposure=99, max_buys=2, rebuy_min=10)]
    sp = service(tmp_path, net, *make())
    count = lambda: {b: sum(f["bot_id"] == b for f in rows(tmp_path, "fill")) for b in ("v1", "v5")}
    sp.look()
    net.t += 300
    sp.look()
    assert count() == {"v1": 1, "v5": 1}
    sp = service(tmp_path, net, *make())
    sp.look()  # the restart remembers when the last buy was
    assert count() == {"v1": 1, "v5": 1}
    net.t += 330
    sp.look()  # but not how much of this offer was left to it
    assert count() == {"v1": 1, "v5": 1}
    net.book("a-Y", 0.78, 0.80, size=1100)
    sp.look()
    assert count() == {"v1": 1, "v5": 2} and sp.bots["v5"].held["a-Y"].shares == 50
    net.t += 900
    sp.look()
    assert count() == {"v1": 1, "v5": 2}


def test_markets_in_their_last_hours_are_looked_at_more_often(tmp_path):
    far = gamma("b", "Will the price of Bitcoin be above $44,000 on December 25?", end=END + 86400)
    net = Net([{"slug": "btc-above", "markets": [gamma("a", "Will the price of Bitcoin be above $47,000 on December 24?"), far]}])
    for t in ("a-Y", "a-N", "b-Y", "b-N"):
        net.book(t, 0.49, 0.51)
    asked, get = [], net.get

    def spy(url, body=None, timeout=0):
        if body:
            asked.append((net.t, sorted(b["token_id"] for b in body)))
        return get(url, body, timeout)

    class Stop(Exception):
        pass

    def sleep(s):
        net.t += s
        if net.t > start + 59:
            raise Stop

    def pace():
        asked.clear()
        sp = SlowPaper(tmp_path, [SlowBot.make("v1")], get=spy, clock=lambda: net.t, sleep=sleep)
        with pytest.raises(Stop):
            sp.run(30.0)
        return [(round(t - start), len(toks)) for t, toks in asked]

    start = net.t = END - 86400
    assert pace() == [(0, 4), (30, 4)]
    start = net.t = END - 3600
    assert pace() == [(t, 2 if t % 30 else 4) for t in range(0, 60, 2)]
    start, net.price["BTCUSDT"] = END - 3600, 50000.0  # decided: no hurry any more
    net.t = start
    assert pace() == [(0, 4), (30, 4)]


def test_how_long_a_cheap_offer_lasts_is_logged(tmp_path):
    net = Net([{"slug": "btc-above", "markets": [gamma("a", "Will the price of Bitcoin be above $47,000 on December 24?")]}])
    net.t = END - 3600
    sp = service(tmp_path, net, SlowBot.make("v5", min_hours=0.2, max_hours=3, max_exposure=0))  # too careful to buy
    net.book("a-Y", 0.40, 0.42, size=100)
    net.book("a-N", 0.57, 0.59)
    sp.look()
    f = sp.fair["a"]
    assert 0.46 < f < 0.54 and not rows(tmp_path, "gap")
    net.t += 2
    net.book("a-Y", 0.40, 0.41, size=300)
    sp.look(near=True)
    net.t += 2
    net.book("a-Y", 0.48, 0.52)
    for wait in (0, 2, 30, 300):  # the row waits for its last look back
        assert not rows(tmp_path, "gap")
        net.t += wait
        sp.look(near=True)
    (g,) = rows(tmp_path, "gap")
    assert (g["slug"], g["yes"], g["ask"], g["looks"], g["lasted"]) == ("a", True, 0.42, 2, 4.0)
    assert [(bid, ask) for _, bid, ask in g["after"]] == [(0.40, 0.41)] + [(0.48, 0.52)] * 4
    assert all(abs(fair - f) < 0.02 for fair, _, _ in g["after"]) and g["after_s"] == [0.5, 1, 5, 30, 300]
    assert (g["usd"], g["usd_top"]) == (42.0, 123.0) and g["edge_top"] > g["edge"] == pytest.approx(f - 0.42 - 0.0024, abs=1e-3)


def test_a_tape_of_the_markets_near_their_end(tmp_path):
    net = Net([{"slug": "btc-above", "markets": [gamma("a", "Will the price of Bitcoin be above $47,000 on December 24?")]}])
    net.t = END - 3600
    sp = service(tmp_path, net, SlowBot.make("v5", min_hours=0.2, max_hours=3, max_exposure=0))
    net.book("a-Y", 0.40, 0.42, size=100)
    net.book("a-N", 0.57, 0.59)
    sp.look()
    for _ in range(40):
        net.t += 2
        sp.look(near=True)
    (path,) = tmp_path.glob("books-*.jsonl.gz")
    tape = [json.loads(line) for line in gzip.open(path, "rt")]
    t, spot, markets, leads = tape[-1]
    assert leads == {}  # no feed, no futures
    assert len(tape) == 11 and tape[1][0] - tape[0][0] == 6 and set(spot) == {"btc", "eth"}
    assert markets["a"] == [round(sp.fair["a"], 4), 0.40, 40.0, 0.42, 42.0]


def test_strikes_at_every_full_hour(tmp_path):
    def event(name, hour, day, strikes):
        slug = f"{name.lower()}-above-on-december-{day}-2026-{hour.lower()}-et"
        return slug, [{"slug": slug, "markets": [
            {"slug": f"{slug}-{k}", "conditionId": f"0x{slug}{k}", "outcomes": '["Yes", "No"]', "feesEnabled": True,
             "question": f"{name} above {k:,} on December {day}, {hour} ET?", "feeSchedule": {"rate": 0.01},
             "clobTokenIds": json.dumps([f"{hour}{k}Y", f"{hour}{k}N"])} for k in strikes]}]

    net = Net([])
    net.t = NOW + 1200  # 12:20 in New York: the strikes of 1 PM are open, those of 2 PM too
    net.by_slug |= dict([event("Bitcoin", "1PM", 21, (46900, 47000)), event("Ethereum", "1PM", 21, (1700,))])
    sp = service(tmp_path, net, SlowBot.make("v8", kinds="strikes", min_hours=0.07, max_hours=1.9, min_price=0.3, edge_min=0.03,
                                             exit_edge=0, max_exposure=500, usd_top=60, sweep=1))
    sp.look()
    assert {(m.coin, m.kind, m.lo, m.end) for m in sp.markets.values()} == {
        ("btc", "strikes", 46900.0, NOW + 3600), ("btc", "strikes", 47000.0, NOW + 3600), ("eth", "strikes", 1700.0, NOW + 3600)}
    m = next(m for m in sp.markets.values() if m.lo == 46900)
    f = sp.spots["btc"].p_yes(m, net.t)
    net.books["1PM46900Y"] = {"bids": [], "asks": [{"price": f"{f - 0.12:.2f}", "size": "10"}, {"price": f"{f - 0.08:.2f}", "size": "900"}]}
    net.by_slug |= dict([event("Bitcoin", "2PM", 21, (47200,))])
    net.t += 61
    sp.look()
    assert {m.end for m in sp.markets.values()} == {NOW + 3600, NOW + 7200}
    (b,) = rows(tmp_path, "fill")
    assert (b["asset"], b["side"]) == ("1PM46900Y", "BUY") and b["price_u"] * b["size_u"] / 1e12 == pytest.approx(60, abs=0.1)
    net.book("1PM46900Y", f + 0.03, f + 0.05)
    net.t += 30
    sp.look(near=True)
    assert [x["side"] for x in rows(tmp_path, "fill")] == ["BUY", "SELL"]


def test_one_bot_with_other_hours_and_coins_per_kind_of_market():
    b = SlowBot.make("v9", kinds="noon,1h,strikes", coins="btc,eth,sol", min_hours=0.25, max_hours=3,
                     by_kind="1h:0.07:0.83:btc+eth,strikes:0.07:1.9:btc")
    assert [b.hours(k) for k in ("noon", "1h", "strikes")] == [(0.25, 3.0), (0.07, 0.83), (0.07, 1.9)]
    assert [b.coins(k) for k in ("noon", "1h", "strikes")] == [["btc", "eth", "sol"], ["btc", "eth"], ["btc"]]
    m = Market("s", "0x", "e", "btc", 47000.0, math.inf, NOW + 7200, "Y", "N", 0.01, kind="strikes")
    assert not b.follows(m, NOW) and b.follows(m, NOW + 600)
    assert not b.trades(replace(m, coin="eth")) and b.trades(replace(m, coin="eth", kind="1h"))
    with pytest.raises(ValueError):
        SlowBot.make("x", coins="btc", by_kind="1h:0.07:0.83:eth")
    assert not b.trades(replace(m, kind="4h")) and SlowBot.make("v7", kinds="4h").trades(replace(m, kind="4h"))


def test_a_bot_can_buy_only_the_side_that_leads_in_some_kinds_of_market(tmp_path):
    kw = dict(coins="btc", kinds="noon,strikes", min_hours=0.25, max_hours=3, min_price=0.5, max_price=0.95, edge_min=0.04, max_exposure=400)
    b = SlowBot.make("v34", by_kind="strikes:0.07:1.9:btc:0.05", **kw)
    assert [b.prices(k) for k in ("noon", "strikes")] == [(0.5, 0.95, 0.04), (0.05, 0.95, 0.04)]
    assert SlowBot.make("x", by_kind="strikes:0.07:1.9:btc", **kw).prices("strikes") == (0.5, 0.95, 0.04)
    sp = service(tmp_path, Net([]), b)
    sp.spots["btc"].update(NOW)
    m = Market("a", "0xa", "e", "btc", 47000.0, math.inf, NOW + 3600, "Y", "N", 0.01, kind="strikes")
    books = {"Y": Book([(0.14, 500.0)], [(0.15, 500.0)]), "N": Book([(0.85, 500.0)], [(0.86, 500.0)])}
    buys = lambda kind, fair, books: [(o["yes"], o["ask"]) for o in b.wants(NOW, {"a": replace(m, kind=kind)}, books, sp.spots, {"a": fair}, {})]
    assert buys("strikes", 0.25, books) == [(True, 0.15)] and buys("noon", 0.25, books) == []  # a long shot: only where they are wanted
    dear = {"Y": Book([(0.79, 500.0)], [(0.8, 500.0)]), "N": Book([(0.2, 500.0)], [(0.21, 500.0)])}
    assert buys("strikes", 0.87, dear) == buys("noon", 0.87, dear) == [(True, 0.8)]  # the side that leads: in both


def test_a_bot_can_ask_for_other_prices_and_gaps_in_each_kind_of_market(tmp_path):
    b = SlowBot.make("v37", coins="btc", kinds="1h,strikes", min_hours=0.067, max_hours=4, min_price=0.5, max_price=0.95, edge_min=0.05,
                     usd=20, usd_top=40, max_buys=5, sweep=1, max_exposure=400, max_end_usd=500,
                     by_kind="1h:0.067:0.83,strikes:0.067:1.9:btc:0.05:0.3:0.04")
    sp = service(tmp_path, Net([]), b)
    sp.spots["btc"].update(NOW)
    m = Market("a", "0xa", "e", "btc", 47000.0, math.inf, NOW + 2400, "Y", "N", 0.0, kind="strikes")

    def buys(kind, fair, ask):
        books = {"Y": Book([(ask - 0.01, 500.0)], [(ask, 500.0)]), "N": Book([(0.01, 500.0)], [(0.99, 500.0)])}
        return [(o["ask"], round(o["limit"], 2), round(o["usd"], 2)) for o in b.wants(NOW, {"a": replace(m, kind=kind)}, books, sp.spots, {"a": fair}, {})]

    assert buys("strikes", 0.25, 0.2) == [(0.2, 0.21, 25.0)]  # a long shot 5c under our price where 4c are enough: a quarter more
    assert buys("strikes", 0.23, 0.2) == [] and buys("strikes", 0.40, 0.31) == [] and buys("strikes", 0.8, 0.7) == []
    assert buys("strikes", 0.34, 0.25) == [(0.25, 0.3, 40.0)]  # never more than its highest price
    assert buys("1h", 0.76, 0.7) == [(0.7, 0.71, 24.0)] and buys("1h", 0.745, 0.7) == [] and buys("1h", 0.25, 0.2) == []


def test_four_hour_windows_follow_new_yorks_clock():
    asked = []
    spot = type("S", (), {"average_before": lambda self, t: 45000.0})()
    winter, summer = datetime(2026, 12, 21, 22, 30, tzinfo=timezone.utc), datetime(2026, 7, 21, 22, 30, tzinfo=timezone.utc)
    for now, start in ((winter, winter.replace(hour=21, minute=0)), (summer, summer.replace(hour=20, minute=0))):
        assert short_window("btc", "4h", now.timestamp(), spot, lambda url: asked.append(url) or []) is None
        assert asked[-1].endswith(f"slug=btc-updown-4h-{int(start.timestamp())}")


def test_an_offer_can_be_required_to_last_and_buys_are_looked_back_at(tmp_path):
    net = Net([{"slug": "btc-above", "markets": [gamma("a", "Will the price of Bitcoin be above $47,000 on December 24?")]}])
    net.t = END - 3600
    kw = dict(min_hours=0.2, max_hours=3, min_price=0.3, edge_min=0.04, max_exposure=500)
    sp = service(tmp_path, net, SlowBot.make("v9", **kw), SlowBot.make("v9s", wait_s=1, **kw))
    net.book("a-Y", 0.40, 0.42)
    net.book("a-N", 0.57, 0.59)
    sp.look()
    bought = lambda: [r["bot_id"] for r in rows(tmp_path, "fill")]
    assert bought() == ["v9"]
    net.t += 0.5
    sp.look(near=True)
    assert bought() == ["v9"]
    net.t += 0.6
    sp.look(near=True)
    assert bought() == ["v9", "v9s"]
    for dt in (4, 26, 3):
        net.t += dt
        sp.look(near=True)
    v9, v9s = rows(tmp_path, "later")
    assert (v9["bot_id"], v9["paid"], v9["after_s"]) == ("v9", 0.4224, [1, 5, 30]) and len(v9["fair"]) == len(v9s["fair"]) == 3
    assert all(f == pytest.approx(sp.fair["a"], abs=0.01) for f in v9["fair"] + v9s["fair"])


def test_a_new_quarter_hour_window_is_found_and_traded(tmp_path):
    def window(start):
        slug = f"xrp-updown-15m-{int(start)}"
        return slug, [{"slug": slug, "markets": [
            {"slug": slug, "conditionId": "0x" + slug, "outcomes": '["Up", "Down"]', "feesEnabled": True,
             "clobTokenIds": json.dumps([f"U{int(start)}", f"D{int(start)}"]), "feeSchedule": {"rate": 0.01}}]}]

    net = Net([])
    net.price |= {"XRPUSDT": 0.75}
    net.t = NOW + 600  # ten minutes into a window
    net.by_slug |= dict([window(NOW)])
    sp = service(tmp_path, net, SlowBot.make("v10", kinds="15m", coins="xrp", min_hours=0.025, max_hours=0.24, min_price=0.2,
                                             max_price=0.9, edge_min=0.04, exit_edge=0, max_exposure=2000))
    sp.look()
    m = sp.markets[window(NOW)[0]]
    assert (m.coin, m.kind, m.end, m.avg_s) == ("xrp", "15m", NOW + 900, 60.0)
    net.t = NOW + 906
    net.by_slug |= dict([window(NOW + 900)])
    sp.look()
    m = sp.markets[window(NOW + 900)[0]]
    net.book(f"U{int(NOW + 900)}", 0.39, 0.40)
    net.book(f"D{int(NOW + 900)}", 0.60, 0.61)
    net.t += 2
    sp.look(near=True)  # too early: more than 14.4 minutes left
    assert not rows(tmp_path, "fill")
    net.t += 60
    sp.look(near=True)
    (b,) = rows(tmp_path, "fill")
    assert b["asset"] == f"U{int(NOW + 900)}" and b["fair"] - b["edge"] == pytest.approx(0.4024, abs=1e-3)


def test_five_minute_windows_are_found_every_five_minutes(tmp_path):
    def window(start):
        slug = f"eth-updown-5m-{int(start)}"
        return slug, [{"slug": slug, "markets": [
            {"slug": slug, "conditionId": "0x" + slug, "outcomes": '["Up", "Down"]', "feesEnabled": True,
             "clobTokenIds": json.dumps([f"U{int(start)}", f"D{int(start)}"]), "feeSchedule": {"rate": 0.01}}]}]

    net = Net([])
    net.t = NOW + 100
    net.by_slug |= dict([window(NOW), window(NOW + 300)])
    sp = service(tmp_path, net, SlowBot.make("v20", kinds="5m", coins="eth", min_hours=0.028, max_hours=0.083, max_exposure=2000))
    sp.look()
    m = sp.markets[window(NOW)[0]]
    assert (m.coin, m.kind, m.end, m.avg_s) == ("eth", "5m", NOW + 300, 60.0) and window(NOW + 300)[0] not in sp.markets
    net.t = NOW + 306
    sp.look()
    assert sp.markets[window(NOW + 300)[0]].end == NOW + 600


def test_a_share_of_the_usual_gap_can_be_taken_out_of_the_fair_price(tmp_path):
    net = Net([{"slug": "btc-above", "markets": [gamma("a", "Will the price of Bitcoin be above $47,000 on December 24?")]}])
    net.t = END - 3600
    kw = dict(min_hours=0.2, max_hours=3, min_price=0.2, max_price=0.9, edge_min=0.03, max_exposure=99)
    sp = service(tmp_path, net, SlowBot.make("plain", **kw, max_buys=2, rebuy_min=0.7), SlowBot.make("half", **kw, usual=0.5))
    net.book("a-Y", 0.47, 0.48)  # nothing cheap: our price is close to 50c
    net.book("a-N", 0.52, 0.53)
    sp.look()
    f = sp.fair["a"]
    assert f == pytest.approx(0.50, abs=0.005) and not rows(tmp_path, "fill")

    def market(gap):
        """The middle of the market ``gap`` under our price of Yes, a cent wide."""
        net.book("a-Y", round(f - gap - 0.005, 3), round(f - gap + 0.005, 3))
        net.book("a-N", round(1 - f + gap - 0.005, 3), round(1 - f + gap + 0.005, 3))

    market(0.02)
    for _ in range(12):  # a minute with the market 2c lower than we
        net.t += 5
        sp.look(near=True)
    assert not rows(tmp_path, "fill")
    market(0.043)  # 3.6c under our price after the fee: with half of 2c taken out that is not enough
    net.t += 5
    sp.look(near=True)
    assert [r["bot_id"] for r in rows(tmp_path, "fill")] == ["plain"]
    market(0.053)
    net.t += 5
    sp.look(near=True)
    (first, second) = rows(tmp_path, "fill")
    assert second["bot_id"] == "half" and second["fair"] == pytest.approx(sp.fair["a"] - 0.011, abs=0.002)
    assert len(sp.past["a", 300.0, False, False]) == 15


class Feed:
    """The live feed, by hand: every book has 50 shares on both sides."""

    def __init__(self, px=47000.0):
        self.px, self.books, self.prints, self.up, self.ahead = px, {}, [], True, 0.0

    def quote(self, slug, bid, ask):
        """The market in Yes; No is its mirror."""
        from polysim.slowfeed import Book
        for tok, b, a in ((f"{slug}-Y", bid, ask), (f"{slug}-N", 1 - ask, 1 - bid)):
            self.books[tok] = Book([(round(b, 3), 50.0)], [(round(a, 3), 50.0)])

    def alive(self):
        return self.up

    def follow(self, tokens):
        self.wanted = tokens

    def book(self, token):
        return self.books.get(token)

    def price(self, coin):
        return self.px

    def lead(self, coin, price):
        return self.ahead

    def new_prints(self):
        out, self.prints = self.prints, []
        return out


def test_a_busy_market_needs_a_bigger_gap(tmp_path):
    net, feed = Net([{"slug": "btc-above", "markets": [gamma("a", "Will the price of Bitcoin be above $47,000 on December 24?")]}]), Feed()
    net.t = END - 3600
    kw = dict(min_hours=0.2, max_hours=3, min_price=0.2, max_price=0.9, max_exposure=999, max_buys=9, rebuy_min=0)
    sp = service(tmp_path, net, SlowBot.make("quiet", **kw, edge_min=0.02, busy_edge=0.04), feed=feed)

    def step(seconds, gap, trades=0):
        """Yes is offered ``gap`` under our fair price; that many trades came in since the last look, each printed on both tokens."""
        net.t += seconds
        net.book("a-Y", round(sp.fair["a"] - gap - 0.03, 3), round(sp.fair["a"] - gap, 3))
        net.book("a-N", 0.40, 0.70)
        feed.quote("a", sp.fair["a"] - gap - 0.03, sp.fair["a"] - gap)
        feed.prints = [(net.t, round(net.t * 1000) - 200 * i + j, t, 0.5, 9.0) for i in range(trades) for j, t in enumerate(("a-Y", "a-N"))]
        sp.look(near=True)
        return len(rows(tmp_path, "fill"))

    net.book("a-Y", 0.40, 0.70)
    net.book("a-N", 0.40, 0.70)
    sp.look()
    assert step(1, 0.03) == 0  # nobody knows yet how busy it is
    assert step(200, 0.03, trades=20) == 0
    assert step(101, 0.03) == 1 and rows(tmp_path, "fill")[0]["trades"] == 20  # watched for five minutes, 20 trades: quiet
    assert step(1, 0.03, trades=1) == 1  # one more
    assert step(1, 0.05) == 2
    assert step(300, 0.03) == 3  # five minutes without a trade
    feed.up = False
    step(1, 0.03)
    feed.up = True
    assert step(1, 0.03) == 3  # it was blind: the count starts again


def test_wide_books_can_be_left_out(tmp_path):
    net = Net([{"slug": "btc-above", "markets": [gamma("a", "Will the price of Bitcoin be above $47,000 on December 24?")]}])
    net.t = END - 3600
    kw = dict(min_hours=0.2, max_hours=3, min_price=0.2, max_price=0.9, max_exposure=999, max_buys=9, rebuy_min=0, edge_min=0.02)
    sp = service(tmp_path, net, SlowBot.make("any", **kw), SlowBot.make("tight", **kw, spread_max=0.02))

    def buyers(spread):
        """Who buys Yes when it is offered 5c under our fair price in a book this wide (0: nobody bids)."""
        net.t += 30
        ask = round(sp.fair["a"] - 0.05, 2)
        net.book("a-Y", round(ask - spread, 2), ask)
        if not spread:
            net.books["a-Y"]["bids"] = []
        n = len(rows(tmp_path, "fill"))
        sp.look()
        return {r["bot_id"] for r in rows(tmp_path, "fill")[n:]}

    net.book("a-Y", 0.10, 0.95)
    net.book("a-N", 0.10, 0.95)
    sp.look()
    assert buyers(0.02) == {"any", "tight"}
    assert buyers(0.03) == {"any"} == buyers(0)


def test_no_buy_right_after_the_coin_moved_against_it(tmp_path):
    net, feed = Net([{"slug": "btc-above", "markets": [gamma("a", "Will the price of Bitcoin be above $47,000 on December 24?")]}]), Feed()
    net.t = END - 3600
    kw = dict(min_hours=0.2, max_hours=3, min_price=0.2, max_price=0.9, max_exposure=99, edge_min=0.03)
    sp = service(tmp_path, net, SlowBot.make("any", **kw), SlowBot.make("calm", **kw, coin_min=-0.01), SlowBot.make("fresh", **kw, coin_min=0.01), feed=feed)
    net.book("a-Y", 0.40, 0.70)
    net.book("a-N", 0.40, 0.70)
    sp.look()

    def step(seconds, px, bid, ask):
        net.t += seconds
        feed.px = px
        feed.quote("a", bid, ask)
        net.book("a-Y", bid, ask)
        net.book("a-N", round(1 - ask, 3), round(1 - bid, 3))
        sp.look(near=True)
        return {r["bot_id"]: (r["asset"], r["coin_moved"]) for r in rows(tmp_path, "fill")}

    for _ in range(6):
        assert step(1, 47000.0, 0.48, 0.51) == {}
    got = step(1, 46960.0, 0.30, 0.33)  # the coin falls, the market falls further: only the careless one buys
    assert sp.fair["a"] > 0.38 and set(got) == {"any"} and got["any"][0] == "a-Y" and got["any"][1] < -0.02
    got = step(6, 46960.0, 0.30, 0.33)  # six seconds later it is still that cheap
    assert set(got) == {"any", "calm"} and got["calm"] == ("a-Y", 0.0)
    got = step(1, 47060.0, 0.40, 0.43)  # the coin jumps, the offer stays behind
    assert set(got) == {"any", "calm", "fresh"} and got["fresh"][0] == "a-Y" and got["fresh"][1] > 0.02


def hit(slug, question, end=END, says="High"):
    return {**gamma(slug, question, end), "description": f'"Yes" if any Binance 1 minute candle for BTC/USDT has a final {says} price equal to or ...'}


def test_hit_markets_are_read_from_their_questions():
    read = lambda q, **kw: parse_hit(hit("a", q, **kw), "ev")
    m = read("Will Bitcoin reach $54,000 on December 24?")
    assert (m.coin, m.kind, m.lo, m.touch, m.end) == ("btc", "hit", 54000.0, 1, END)
    m = read("Will Ethereum dip to $1,200 December 21-27?", says="Low")
    assert (m.coin, m.lo, m.touch) == ("eth", 1200.0, -1)
    assert read("Will Bitcoin hit $150k by December 31, 2026?").lo == 150_000 and read("Will XRP reach $1.00 on December 24?").coin == "xrp"
    assert read("Will Ethereum hit $1,000 or $3,000 first?") is None and read("Will the Bitcoin Volatility Index hit 80 in 2026?") is None
    assert parse_hit(gamma("a", "Will Bitcoin reach $54,000 on December 24?"), "ev") is None  # settles on something else
    assert parse_market(hit("a", "Will Bitcoin reach $54,000 on December 24?"), "ev") is None


def test_a_hit_market_is_worth_the_chance_of_a_touch_and_can_be_decided_early(tmp_path):
    net = Net([{"slug": "hit", "markets": [hit("up", "Will Bitcoin reach $47,200 on December 24?"), hit("down", "Will Bitcoin dip to $46,800 on December 24?")]}])
    net.book("up-Y", 0.50, 0.52)
    net.book("up-N", 0.48, 0.50)
    done = {}
    bot = lambda: SlowBot.make("v", kinds="hit", min_hours=0.1, max_hours=2000, min_price=0.1, max_exposure=999)
    sp = service(tmp_path, net, bot(), SlowBot.make("noon", min_price=0.1, max_exposure=999), results=lambda toks: {t: done[t] for t in toks if t in done})
    sp.look()
    assert sp.fair == {"up": pytest.approx(sp.spots["btc"].fair.p_touch(NOW, END, 47200, True, 47000)), "down": pytest.approx(sp.fair["up"], abs=0.01)}
    assert sp.fair["up"] > 0.7  # a price half a percent away, with three days to go
    (f,) = rows(tmp_path, "fill")
    assert (f["bot_id"], f["asset"], f["market_info"]["touch"]) == ("v", "up-Y", 1)
    done["up-Y"] = ["0xup", True, 5]  # touched and paid out two days before the end
    sp.events = net.events = []
    net.t += 300
    sp.look()
    assert not rows(tmp_path, "settlement")  # asked for every ten minutes only
    net.t += 301
    sp.look()
    assert rows(tmp_path, "settlement")[0]["winner"] is True and not sp.bots["v"].held
    assert service(tmp_path, net, bot()).bots["v"].cash == pytest.approx(sp.bots["v"].cash)


def test_far_ahead_only_gaps_that_just_opened_are_bought(tmp_path):
    net, feed = Net([{"slug": "btc-above", "markets": [gamma("a", "Will the price of Bitcoin be above $47,000 on December 24?")]}]), Feed()
    kw = dict(min_hours=3, max_hours=72, min_price=0.1, edge_min=0.02, max_exposure=999, max_buys=99, rebuy_min=0)
    sp = service(tmp_path, net, SlowBot.make("v23", **kw, usual=1, usual_s=3600, watch=1), feed=feed)

    def market(gap, seconds):
        """The middle of the market ``gap`` under our price of Yes, two cents wide; then a look, live if possible."""
        net.t += seconds
        f = sp.fair.get("a", 0.5)
        for name, ask in (("a-Y", f - gap + 0.01), ("a-N", 1 - f + gap + 0.01)):
            net.book(name, round(ask - 0.02, 3), round(ask, 3))
        feed.quote("a", f - gap - 0.01, f - gap + 0.01)
        sp.look(near=bool(sp.fair))

    net.t = END - 40 * 3600
    for _ in range(7):
        market(0.06, 61)  # 5c cheap by our price from the first minute on: not known yet whether that is usual here
    assert not rows(tmp_path, "fill") and len(sp.past["a", 3600.0, False, True]) == 7
    market(0.06, 61)
    assert not rows(tmp_path, "fill")  # it is
    market(0.10, 1)  # 4c more than usual, 3c of them after half the spread
    (f,) = rows(tmp_path, "fill")
    assert f["asset"] == "a-Y" and f["fair"] == pytest.approx(sp.fair["a"] - 0.06, abs=0.005) and f["edge"] == pytest.approx(0.027, abs=0.005)

    net.t = END - 11 * 3600  # the other price model from here on: the usual gap to it has to be learned first
    market(0.0, 1)
    market(0.10, 1)
    assert len(rows(tmp_path, "fill")) == 1 and ("a", 3600.0, False, False) in sp.past


def test_in_hit_markets_the_usual_gap_can_be_measured_on_the_normal_curve(tmp_path):
    from polysim.slowfeed import Book
    net = Net([{"slug": "x", "markets": [hit("up", "Will Bitcoin reach $54,000 on December 24?"),
                                         gamma("a", "Will the price of Bitcoin be above $47,000 on December 24?")]}])
    kw = dict(kinds="noon,hit", max_hours=2000, usual=1, usual_s=3600)
    cents, curve = SlowBot.make("cents", **kw), SlowBot.make("curve", **kw, usual_curve=1)
    sp = service(tmp_path, net, cents, curve)
    sp.look()
    books = {t: Book([(0.27, 50.0)], [(0.28, 50.0)]) for t in ("up-Y", "a-Y")}
    for _ in range(8):  # we say 44.5c, the market 27.5c, for eight minutes
        net.t += 61
        sp.usual(net.t, sp.markets, books, {"up": 0.445, "a": 0.445})
    fair = {"up": 0.30, "a": 0.30}  # the coin falls: what will the market say?
    usual = sp.usual(net.t + 1, sp.markets, books, fair)
    assert cents.own(fair, usual) == {"up": pytest.approx(0.13), "a": pytest.approx(0.13)}
    assert curve.own(fair, usual) == {"up": pytest.approx(0.163, abs=0.001), "a": pytest.approx(0.13)}  # it loses less than we do


def test_the_feed_keeps_books_and_prices_and_knows_when_it_is_blind(tmp_path):
    from polysim.slowfeed import SILENT_S, SlowFeed

    t = [1000.0]
    f = SlowFeed({"btc": "BTCUSDT", "eth": "ETHUSDT"}, tmp_path, clock=lambda: t[0])
    level = lambda seq, side, price, size: {"event_type": "price_change", "timestamp": "1", "price_changes": [
        {"asset_id": "Y", "side": side, "price": price, "size": size, "epoch": "e", "seq": seq}]}
    book = lambda seq: {"event_type": "book", "asset_id": "Y", "timestamp": "1", "epoch": "e", "seq": seq,
                        "bids": [{"price": "0.40", "size": "5"}, {"price": "0.41", "size": "7"}], "asks": [{"price": "0.45", "size": "9"}]}
    f._frame_stats([level(4, "SELL", "0.44", "3")], 0)
    assert f.book("Y") is None and not f.alive()  # changes without a book to change
    f._frame_stats([book(5), level(6, "SELL", "0.44", "3")], 0)
    f._frame_stats(level(7, "BUY", "0.41", "0"), 0)
    assert (f.book("Y").bids, f.book("Y").asks) == ([(0.40, 5.0)], [(0.44, 3.0), (0.45, 9.0)])
    f.on_trade('{"stream": "btcusdt@aggTrade", "data": {"s": "BTCUSDT", "p": "45800.10"}}')
    assert not f.alive()  # no Ether price yet
    f.on_trade('{"stream": "ethusdt@aggTrade", "data": {"s": "ETHUSDT", "p": "1500.5"}}')
    assert f.alive() and (f.price("btc"), f.price("eth")) == (45800.10, 1500.5)
    f._frame_stats(level(9, "SELL", "0.43", "3"), 0)  # number 8 is missing
    assert f.book("Y") is None
    f._frame_stats(book(10), 0)
    assert f.book("Y").asks == [(0.45, 9.0)]
    t[0] += SILENT_S + 1
    assert not f.alive()


def test_the_feed_knows_how_far_the_futures_are_ahead(tmp_path):
    from polysim.slowfeed import LEAD_LEAST, SILENT_S, SlowFeed

    t = [1000.0]
    f = SlowFeed({"btc": "BTCUSDT"}, tmp_path, clock=lambda: t[0])
    future = lambda price: f.on_future(json.dumps({"stream": "btcusdt@aggTrade", "data": {"s": "BTCUSDT", "p": str(price)}}))
    assert f.lead("btc", 50000.0) == 0  # nothing heard yet
    for i in range(LEAD_LEAST):
        future(49980)  # futures usually cost 4 basis points less
        assert f.lead("btc", 50000.0) == 0
        t[0] += 0.5
        f.lead("btc", 50000.0)  # twice a second changes nothing
        t[0] += 0.5
    future(49990)
    lead = f.lead("btc", 50000.0)
    assert lead == pytest.approx(2e-4 * LEAD_LEAST / (LEAD_LEAST + 1), rel=0.01)
    assert f.lead("btc", 50010.0) == pytest.approx(lead - 2e-4, abs=1e-6)  # the coin has followed
    t[0] += SILENT_S + 1
    assert f.lead("btc", 50000.0) == 0


def test_a_bot_can_go_by_the_futures_when_they_run_ahead(tmp_path):
    net, feed = Net([{"slug": "btc-above", "markets": [gamma("a", "Will the price of Bitcoin be above $47,000 on December 24?")]}]), Feed()
    net.t = END - 3600
    kw = dict(min_hours=0.2, max_hours=3, min_price=0.2, max_price=0.9, max_exposure=999, edge_min=0.04, max_buys=9, rebuy_min=0)
    sp = service(tmp_path, net, SlowBot.make("spot", **kw), SlowBot.make("ahead", **kw, futures=1), feed=feed)
    net.book("a-Y", 0.4, 0.6)
    net.book("a-N", 0.4, 0.6)
    sp.look()
    f = sp.fair["a"]
    feed.quote("a", f - 0.08, f - 0.05)
    net.book("a-Y", round(f - 0.08, 3), round(f - 0.05, 3))
    feed.ahead = -5e-4  # the futures have fallen by 5 basis points already: Yes only looks cheap
    sp.look(near=True)
    (b,) = rows(tmp_path, "fill")
    assert (b["bot_id"], b["asset"], b["lead"]) == ("spot", "a-Y", -5.0) and sp.fair["a"] == pytest.approx(f, abs=1e-3)
    net.t += 60
    feed.quote("a", f - 0.02, f)
    net.book("a-Y", round(f - 0.02, 3), round(f, 3))
    feed.ahead = 5e-4  # now they have risen: Yes is cheap although the coin's own price does not say so yet
    sp.look(near=True)
    assert [(b["bot_id"], b["asset"], b["lead"]) for b in rows(tmp_path, "fill")[1:]] == [("ahead", "a-Y", 5.0)]
    assert sp.ahead(net.t, {"a": sp.markets["a"]}, {"a": 0.5}, 0.0) == {"a": 0.5}


def test_with_a_feed_markets_near_their_end_are_watched_all_the_time(tmp_path):
    from polysim.slowfeed import Book

    net, feed = Net([{"slug": "btc-above", "markets": [gamma("a", "Will the price of Bitcoin be above $47,000 on December 24?")]}]), Feed()
    net.t = END - 3600
    net.book("a-Y", 0.48, 0.52)
    net.book("a-N", 0.48, 0.52)
    pauses = []
    sp = service(tmp_path, net, SlowBot.make("v5", min_hours=0.2, max_hours=3, min_price=0.3, edge_min=0.04, max_exposure=99), feed=feed)
    sp.sleep = pauses.append
    sp.look()
    assert feed.wanted == {"a-Y", "a-N"}
    asked = net.posts
    sp.look(near=True)  # the feed has no books yet: nothing to decide on, nothing asked
    feed.books = {"a-Y": Book([(0.48, 50.0)], [(0.52, 50.0)]), "a-N": Book([(0.48, 50.0)], [(0.52, 50.0)])}
    sp.look(near=True)
    assert net.posts == asked and not rows(tmp_path, "fill")
    feed.px = 47100.0  # the coin moves, the offer stays: bought at what the exchange says 0.3 s later
    sp.look(near=True)
    (b,) = rows(tmp_path, "fill")
    assert net.posts == asked + 1 and pauses == [sp.delay_s] and (b["asset"], b["price_u"], b["spot"]) == ("a-Y", 520000, 47100.0)
    feed.up = False
    sp.look(near=True)
    assert net.posts == asked + 2  # back to asking
