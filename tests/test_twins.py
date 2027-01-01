"""Paper bots for the small questions that Kalshi asks too (twins.py)."""

import gzip
import json
from datetime import date, datetime, timezone

import pytest
from helpers import Says

from polysim.twins import KINDS, Board, Twin, TwinBot, TwinPaper, among, code, day_of, event_of, over, read_event, span

utc = lambda *a: datetime(*a, tzinfo=timezone.utc).timestamp()
NOW = utc(2026, 12, 27, 20)
RAIN, GAS = "where-will-it-rain-on-december-28-2026", "us-gas-price-on-december-28-2026"
SHIPS, FILM = "ship-traffic-through-the-suez-canal-week-of-december-28", "coyote-vs-acme-rotten-tomatoes-score-20261228"
CITIES = {"Boston, MA": 0.40, "New Orleans, LA": 0.70, "Reno, NV": 0.50}  # the middle of Polymarket's book
RANGES = {"<$3.1500": 0.02, "$3.1500-3.1599": 0.30, "$3.1600-3.1699": 0.60, "$3.1700+": 0.10}


class World:
    """Both exchanges, with a clock."""

    def __init__(self, now=NOW):
        self.now, self.down, self.half, self.size, self.bid, self.asked = now, False, 0.01, 30, 90, []
        self.rain = {"Boston": 0.55, "New Orleans": 0.71}  # what Kalshi says; it doesn't ask about Reno
        self.gas = {3.145: 0.99, 3.150: 0.97, 3.155: 0.85, 3.160: 0.50, 3.165: 0.15, 3.170: 0.03}
        self.closes = "2026-12-29T04:59:00Z"

    def clock(self):
        return self.now

    def sleep(self, s):
        self.now += s

    def kalshi(self, series):
        price = lambda p: {"yes_bid_dollars": f"{max(p - self.half, 0):.4f}", "yes_ask_dollars": f"{min(p + self.half, 1):.4f}", "close_time": self.closes}
        if series == "KXRAIN":
            return [{"event_ticker": "KXRAIN-26DEC28", "yes_sub_title": c, "strike_type": "structured", **price(p)} for c, p in self.rain.items()]
        return [{"event_ticker": "KXAAAGASD-26DEC28", "yes_sub_title": f"Above {x}", "strike_type": "greater", "floor_strike": x, **price(p)} for x, p in self.gas.items()]

    def event(self, slug, names, end):
        return {"slug": slug, "endDate": end, "markets": [
            {"slug": f"{slug[-20:]}-{i}", "conditionId": f"c{slug[:3]}{i}", "groupItemTitle": n, "clobTokenIds": json.dumps([f"y{n}", f"n{n}"]), "outcomes": '["Yes", "No"]',
             "feeSchedule": {"rate": 0.01 if slug == RAIN else 0.05}} for i, n in enumerate(names)]}

    def get(self, url, body=None):
        self.asked.append(url)
        if "kalshi" in url:
            if self.down:
                raise OSError("down")
            return {"markets": self.kalshi("KXRAIN" if "KXRAIN" in url else "KXAAAGASD")}
        if url.endswith("/books"):
            out = []
            for t in (b["token_id"] for b in body):
                mid = (CITIES | RANGES)[t[1:]]
                mid = mid if t[0] == "y" else 1 - mid
                out.append({"asset_id": t, "bids": [{"price": f"{mid - 0.01:.3f}", "size": f"{self.bid}"}], "asks": [{"price": f"{mid + 0.01:.3f}", "size": f"{self.size}"}, {"price": f"{mid + 0.02:.3f}", "size": "90"}]})
            return out
        return [self.event(RAIN, CITIES, "2026-12-29T19:00:00Z")] if "tag_slug=rain" in url else [
            self.event(GAS, RANGES, "2026-12-28T15:00:00Z"), self.event("will-gas-hit-5", ["Yes"], "2027-12-28T15:00:00Z")]


def hasty(bot_id, **kw):
    """A bot that buys what is cheap at first sight."""
    return TwinBot.make(bot_id, **{"wait_min": 0.0} | kw)


def paper(tmp_path, w, *bots):
    return TwinPaper(tmp_path, list(bots), get=w.get, results=lambda due: {}, clock=w.clock, sleep=w.sleep)


def test_the_same_day_on_both_exchanges():
    assert day_of(RAIN, NOW) == date(2026, 12, 28) and day_of("where-will-it-rain-on-december-31", utc(2027, 1, 2)) == date(2026, 12, 31)
    assert day_of("rain-in-spain", NOW) is None and code("KXRAIN", date(2026, 12, 8)) == "KXRAIN-26DEC08"
    x = read_event(World().event(GAS, RANGES, "2026-12-28T15:00:00Z"))
    assert [(t.lo, t.hi) for t in x] == [(None, 3.1499), (3.15, 3.1599), (3.16, 3.1699), (3.17, None)]
    assert {t.other for t in x} == {"KXAAAGASD-26DEC28"} and {t.fee_rate for t in x} == {0.05}
    x = read_event(World().event(SHIPS, ["195+", "1,200+"], "2027-01-04T04:59:00Z"))  # Kalshi names the week after its last day
    assert [(t.kind, t.lo, t.hi, t.other) for t in x] == [("ships", 195, None, "KXSUEZWEEKLY-27JAN03"), ("ships", 1200, None, "KXSUEZWEEKLY-27JAN03")]
    x = read_event(World().event("peak-daily-ship-traffic-through-the-strait-of-hormuz-week-of-december-21", ["9+"], "2026-12-28T04:59:00Z"))
    assert [(t.kind, t.lo, t.other) for t in x] == [("peak", 9, "KXHORMUZPEAK-26DEC27")]
    for other in ("will-gas-hit-5", "peak-daily-ship-traffic-through-the-bab-el-mandeb-strait-week-of-december-21", "ship-traffic-through-the-english-channel-week-of-december-21"):
        assert read_event({"slug": other, "endDate": "2027-12-28T15:00:00Z", "markets": [{}]}) == []


def test_a_film_is_known_by_its_name():
    x = read_event(World().event(FILM, ["85+", "90 or higher"], "2026-12-28T15:00:00Z"))
    assert [(t.kind, t.lo, t.hi, t.other) for t in x] == [("films", 85, None, "KXRT-coyotevsacme"), ("films", 90, None, "KXRT-coyotevsacme")]
    m = lambda above, ticker, film, close: {"event_ticker": ticker, "strike_type": "greater", "floor_strike": above, "yes_bid_dollars": "0.40", "yes_ask_dollars": "0.44",
                                            "close_time": close, "rules_primary": f"If {film} has a Tomatometer score of above {above} on Dec 28, 2026 at 10:00 AM ET, then …"}
    there = [m(a, "KXRT-COY", "Coyote vs. Acme", "2026-12-28T15:00:00Z") for a in (80, 84, 85, 90)] + [m(80, "KXRT-ZER", "ZERO A.D.: The Birth of Christ", "2026-12-28T15:00:00Z")]
    assert event_of(there[0]) == x[0].other and event_of(there[-1]) == "KXRT-zeroadthebirthofchrist"
    board = Board(lambda url: {"markets": there}, lambda s: None)
    board.update(NOW, ["KXRT"])
    assert board.chance(x[0], NOW).p == pytest.approx(0.42) and board.chance(x[0], NOW + 400) is None  # its prices are too old then
    there[:4] = [m(a, "KXRT-COY", "Coyote vs. Acme", "2027-01-04T15:00:00Z") for a in (80, 84, 85, 90)]
    board.update(NOW + 30, ["KXRT"])
    assert board.chance(x[0], NOW + 30).p == pytest.approx(0.42)  # not asked again so soon
    board.update(NOW + 60, ["KXRT"])
    assert board.chance(x[0], NOW + 60) is None  # it looks at the score a week later


def test_what_a_range_s_name_says():
    assert span("35-44", 1) == (35, 44) and span("9+", 1) == (9, None) and span("38.0-38.4", 0.1) == (38, 38.4) and span("<1,000", 1) == (None, 999)
    assert span("80 or higher", 1) == (80, None) and span("$3.3700+", 0.0001) == (3.37, None)
    assert span("soon", 1) is None and span("80", 1) is None


def test_the_curve_between_two_strikes():
    points = [(1.0, 0.9), (2.0, 0.5), (3.0, 0.1)]
    assert over(points, 0.5) == 0.9 and over(points, 3.5) == 0.1 and over(points, 2.0) == pytest.approx(0.5) and over(points, 1.0) == 0.9
    assert over(points, 2.5) == pytest.approx(0.2609, abs=0.001)  # halfway to the tenth percentile, not (0.5 + 0.1) / 2


def test_a_range_out_of_kalshi_s_strikes():
    w = World()
    c = among(w.kalshi("KXAAAGASD"), 3.16, 3.1699, 0.0001)
    assert c.p == pytest.approx(0.47, abs=0.01) and c.low < c.p < c.high and c.high - c.low == pytest.approx(0.04, abs=0.01)
    whole = [among(w.kalshi("KXAAAGASD"), *x, 0.0001).p for x in ((None, 3.1499), (3.15, 3.1599), (3.16, 3.1699), (3.17, None))]
    assert sum(whole) == pytest.approx(1, abs=0.001)
    assert among(w.kalshi("KXAAAGASD"), 3.18, None, 0.0001) is None  # beyond its strikes it says nothing
    empty = [m | {"yes_bid_dollars": "0.0000", "yes_ask_dollars": "1.0000"} if m["floor_strike"] == 3.155 else m for m in w.kalshi("KXAAAGASD")]
    assert among(empty, 3.16, 3.1699, 0.0001).p == pytest.approx(c.p, abs=0.01)  # a strike without orders is no strike
    assert among(empty, 3.155, 3.1699, 0.0001) is None and among(w.kalshi("KXAAAGASD"), 3.155, 3.1699, 0.0001)  # and what lies between two is not guessed


def test_bots_buy_what_is_cheap_against_kalshi(tmp_path):
    w = World()
    a, b = hasty("q1", kinds="rain"), hasty("q2", kinds="gas", edge_min=0.06)
    p = paper(tmp_path, w, a, b)
    p.look()
    # Boston's rain costs 41c and is worth 55c, New Orleans is priced alike, nobody says anything about Reno
    assert {(x.bucket.name, x.yes) for x in a.held.values()} == {("Boston, MA", True)} and a.cash == pytest.approx(980, abs=0.01)
    assert {(x.bucket.name, x.yes) for x in b.held.values()} <= {(n, s) for n in RANGES for s in (True, False)}
    rows = [json.loads(x) for x in (tmp_path / "telemetry.jsonl").read_text().splitlines()]
    assert [r["trade_id"] for r in rows if r["type"] == "fill"][0] == "q-1" and "series on Kalshi" in p.status()
    boston, _, reno = dict(json.loads(gzip.open(tmp_path / "views-20261227.jsonl.gz", "rt").readline())["views"])[RAIN]
    assert boston == ["Boston, MA", [0.55, 0.54, 0.56], [0.39, 90.0], [0.41, 30.0]] and reno[1] is None
    p.look()
    assert len(a.held) == 1 and a.cash == pytest.approx(980, abs=0.01)  # its $20 are spent
    again = paper(tmp_path, w, more := hasty("q1", kinds="rain", usd=100))
    assert more.cash == pytest.approx(a.cash, abs=0.001) and more.held.keys() == a.held.keys()
    again.look()
    assert more.cash == pytest.approx(a.cash, abs=0.001)  # it doesn't know any more which of the offers it has had: none of them again
    w.size = 60
    again.look()
    assert more.held["yBoston, MA"].shares == pytest.approx(a.held["yBoston, MA"].shares + 30)


def test_a_real_offer_is_bought_once(tmp_path):
    w = World()
    p = paper(tmp_path, w, a := hasty("q1", kinds="rain", usd=80, edge_min=0.13))
    p.look()  # 41c is 13c under the 55c less doubt and fee, 42c is not: 30 shares are offered
    assert a.held["yBoston, MA"].shares == pytest.approx(30)
    p.look()
    assert a.held["yBoston, MA"].shares == pytest.approx(30)  # the same 30 are still there, but they are ours already
    w.size = 50
    p.look()
    assert a.held["yBoston, MA"].shares == pytest.approx(50)  # 20 new ones
    w.size = 10
    p.look()
    w.size = 40
    p.look()
    assert a.held["yBoston, MA"].shares == pytest.approx(80)  # most of ours are gone, 30 more came


def test_when_not_to_buy(tmp_path):
    w = World()
    wide, sure, early, late = (hasty(f"q{i}", kinds="rain", **kw) for i, kw in enumerate((dict(wide=0.05), dict(sure=1, edge_min=0.1), dict(last_h=24), dict(stop_min=60 * 48)), 1))
    w.half = 0.05
    p = paper(tmp_path, w, wide, sure, early, late)
    p.look()
    assert not wide.held and not early.held and not late.held and not sure.held  # Kalshi's own bid is 50c: 9c over the offer, less the fee
    w.down, w.half = True, 0.01
    w.now += 310
    p.look()
    assert not any(b.held for b in p.bots.values())  # Kalshi doesn't answer: its old prices don't count
    w.down = False
    p.look()
    assert wide.held and sure.held and not early.held and not late.held
    w.closes = "2026-12-27T19:00:00Z"
    p.board.update(w.now + 60, ["KXRAIN"])
    assert p.board.chance(p.events[RAIN][0], w.now + 60) is None


def test_selling_at_the_fair_price(tmp_path):
    w = World()
    hold, sell = hasty("q1", kinds="rain"), hasty("q2", kinds="rain", exit_edge=0.0)
    p = paper(tmp_path, w, hold, sell)
    p.look()
    w.rain["Boston"] = 0.30
    w.now += 60
    p.look()
    assert "yBoston, MA" in hold.held and "yBoston, MA" not in sell.held and {"nBoston, MA"} <= hold.held.keys() & sell.held.keys()  # it is dry now


def test_a_real_bid_is_sold_into_once(tmp_path):
    w = World()
    p = paper(tmp_path, w, a := hasty("q8", kinds="rain", usd=80, edge_min=0.13, exit_edge=0.0))
    p.look()
    assert a.held["yBoston, MA"].shares == pytest.approx(30)
    w.rain["Boston"], w.bid = 0.30, 12
    w.now += 60
    p.look()
    assert a.held["yBoston, MA"].shares == pytest.approx(18)
    p.look()
    assert a.held["yBoston, MA"].shares == pytest.approx(18)  # the twelve are still bid for, but they were ours
    w.bid = 18
    p.look()
    assert a.held["yBoston, MA"].shares == pytest.approx(12)


def test_patience(tmp_path, monkeypatch):
    """When it begins to rain Polymarket knows at once and Kalshi's price is up to a minute old: what is cheap only then is the lost side."""
    w = World()
    w.rain = {"Boston": 0.40, "New Orleans": 0.71}
    now, calm = hasty("q1", kinds="rain"), TwinBot.make("q2", kinds="rain")
    p = paper(tmp_path, w, now, calm)

    def look(after):
        w.now += after
        p.look()

    look(0)
    assert not now.held and not calm.held and not calm.cheap  # both exchanges say the same
    monkeypatch.setitem(CITIES, "Boston, MA", 0.60)
    look(20)
    assert now.held.keys() == {"nBoston, MA"} and not calm.held and calm.cheap.keys() == {"nBoston, MA"}  # No at 41c, 60c by the old price
    w.rain["Boston"] = 0.95
    look(45)
    assert not calm.held and calm.cheap.keys() == {"yBoston, MA"}  # Kalshi has been read again: Yes is the cheap side
    look(60)
    assert not calm.held
    look(20)
    assert calm.held.keys() == {"yBoston, MA"}  # still there after more than a minute
    fills = [r for r in map(json.loads, (tmp_path / "telemetry.jsonl").read_text().splitlines()) if r["type"] == "fill"]
    assert [r["cheap_min"] for r in fills if r["bot_id"] == "q2"] == [pytest.approx(1.33, abs=0.05)]


def test_patience_starts_again(tmp_path):
    w = World()
    p = paper(tmp_path, w, calm := TwinBot.make("q1", kinds="rain"))
    p.look()
    assert calm.cheap.keys() == {"yBoston, MA"}  # 41c, 55c by Kalshi's price
    w.now += 60
    w.half = 0.06
    p.look()
    assert not calm.cheap  # Kalshi's bids and offers have drifted apart: that says nothing
    w.now += 60
    w.half = 0.01
    p.look()
    assert calm.cheap and not calm.held
    w.now += 80
    p.look()
    assert calm.held.keys() == {"yBoston, MA"}


def test_an_offer_nobody_can_take_is_not_cheap(tmp_path):
    w = World()
    p = paper(tmp_path, w, calm := TwinBot.make("q1", kinds="rain"), now := hasty("q2", kinds="rain", exit_edge=0.0))

    def look(why):
        p.guard, w.now = Says(why), w.now + 80
        p.look()

    for _ in range(3):
        look("exchange_stopped")
    assert not calm.cheap and not calm.held and not now.held
    look("")
    assert calm.cheap.keys() == {"yBoston, MA"} and not calm.held and now.held.keys() == {"yBoston, MA"}  # patience starts at the reopening
    look("")
    assert calm.held.keys() == {"yBoston, MA"}
    w.rain["Boston"] = 0.30
    look("exchange_stopped")
    assert now.held.keys() == {"yBoston, MA"}
    look("exchange_announced")
    assert not now.held  # before a stop it still sells, but it buys nothing: No would be cheap now


def test_a_correction_is_taken_off_the_balance_at_the_next_start(tmp_path):
    paper(tmp_path, World(), hasty("q1"))
    with open(tmp_path / "telemetry.jsonl", "a") as fh:
        fh.write(json.dumps({"type": "correction", "bot_id": "q1", "usd": -20.5, "ts": 1, "why": "nobody could trade"}) + "\n")
    paper(tmp_path, World(), again := hasty("q1"))
    assert again.cash == 979.5


def test_a_bot_s_settings():
    with pytest.raises(ValueError):
        TwinBot.make("q1", kinds="snow")
    with pytest.raises(ValueError):
        TwinBot.make("q1", colour="red")
    t = Twin("s", "c", "e", "rain", "Boston, MA", None, None, 0.0, "y", "n", 0.01, "KXRAIN-26DEC28")
    assert KINDS[t.kind].series(None) == "KXRAIN"
