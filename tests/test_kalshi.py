"""Kalshi's prices for the weather of US cities (kalshi.py), and the bots that follow them (temps.py)."""

import json
import math
import re
from datetime import date, datetime, timezone

import pytest

from polysim.kalshi import Kalshi, Strike, day_of, fit, normal
from polysim.temps import HOUR, Range, TempBot, TempPaper, between, read_event

utc = lambda *a: int(datetime(*a, tzinfo=timezone.utc).timestamp())
DAY = date(2026, 12, 27)
MIDNIGHT = utc(2026, 12, 27, 5)  # in Miami
ENDS = [(None, 75), (75, 76), (77, 78), (79, 80), (81, 82), (82, None)]  # as Kalshi writes them: below 75, 75 to 76, ..., above 82


def market(i, lo, hi, chance=None, day="26DEC27", value=""):
    kind = "less" if lo is None else "greater" if hi is None else "between"
    return {"ticker": f"KXHIGHMIA-{day}-{i}", "event_ticker": f"KXHIGHMIA-{day}", "strike_type": kind, "floor_strike": lo, "cap_strike": hi, "expiration_value": value,
            **({} if chance is None else {"yes_bid_dollars": f"{max(chance - 0.01, 0):.4f}", "yes_ask_dollars": f"{min(chance + 0.01, 1):.4f}"})}


class World:
    """Kalshi's and Polymarket's markets of one day in Miami, with a clock."""

    def __init__(self, now, mean=80.0, spread=1.5):
        self.now, self.mean, self.spread, self.down, self.asked = now, mean, spread, False, []
        self.yes = [0.01, 0.01, 0.02, 0.05, 0.12, 0.20, 0.30, 0.20, 0.06, 0.02, 0.01]

    def clock(self):
        return self.now

    def sleep(self, s):
        self.now += s

    def chances(self):
        s = [Strike.read(market(i, *e)) for i, e in enumerate(ENDS)]
        return [normal((x.hi - self.mean) / self.spread) - normal((x.lo - self.mean) / self.spread) for x in s]

    def get(self, url, body=None):
        self.asked.append(url)
        if "kalshi" in url:
            if self.down:
                raise OSError("down")
            if "KXHIGHMIA" not in url:
                return {"markets": []}
            if "status=settled" in url:
                return {"markets": [market(i, *e, day="26DEC26", value="81.00") for i, e in enumerate(ENDS)]}
            return {"markets": [market(i, *e, chance=c) for i, (e, c) in enumerate(zip(ENDS, self.chances()))]}
        if url.endswith("/books"):
            mid = lambda t: self.yes[int(t[1:])] if t[0] == "y" else 1 - self.yes[int(t[1:])]
            return [{"asset_id": t, "bids": [{"price": f"{mid(t) - 0.005:.3f}", "size": "500"}], "asks": [{"price": f"{mid(t) + 0.005:.3f}", "size": "500"}]}
                    for t in (b["token_id"] for b in body)]
        if "gamma" in url:
            names = ["65°F or below"] + [f"{n}°F to {n + 1}°F" for n in range(66, 84, 2)] + ["84°F or higher"]
            return [{"slug": f"highest-temperature-in-{city}-on-december-27-2026", "resolutionSource": f"https://aviationweather.gov/api/data/metar?ids={s}&hours=30", "markets": [
                {"slug": f"{s}{i}", "conditionId": f"c{i}", "groupItemTitle": n, "clobTokenIds": json.dumps([f"y{i}", f"n{i}"]), "outcomes": '["Yes", "No"]', "feeSchedule": {"rate": 0.01}}
                for i, n in enumerate(names)]} for city, s in (("miami", "KMIA"), ("nyc", "KLGA"))]
        assert "aviationweather" in url, url  # no weather model is asked
        back = int(re.search(r"hours=(\d+)", url)[1]) * 3600
        return [{"icaoId": "KMIA", "obsTime": t, "metarType": "METAR", "rawOb": "METAR KMIA 10SM CLR 21/M05 A3024 RMK AO2 T02110050"}
                for t in range(int(self.now) // 3600 * 3600 - back, int(self.now) - 300, 3600)]


def test_what_kalshi_asks():
    x = [Strike.read(market(i, *e)) for i, e in enumerate(ENDS)]
    assert [(s.lo, s.hi) for s in x] == [(-math.inf, 74.5), (74.5, 76.5), (76.5, 78.5), (78.5, 80.5), (80.5, 82.5), (82.5, math.inf)]
    assert day_of("KXHIGHMIA-26DEC27") == DAY and day_of("KXHIGHMIA") is None


@pytest.mark.parametrize("mean, spread", [(80.0, 1.5), (76.2, 3.0), (81.3, 0.8)])
def test_the_distribution_behind_its_prices(mean, spread):
    w = World(0, mean, spread)
    found = fit([Strike.read(market(i, *e)) for i, e in enumerate(ENDS)], w.chances())
    assert found == pytest.approx((mean, spread), abs=0.12)


def test_its_answer_is_moved_by_the_usual_difference(tmp_path):
    (tmp_path / "kalshi.json").write_text(json.dumps({"KXHIGHMIA": {f"2026-12-{d}": x for d, x in zip(range(10, 16), (0.0, 0.0, 0.5, 0.5, 1.0, 1.0))}}))
    w = World(MIDNIGHT)
    k = Kalshi(tmp_path, w.get)
    k.update(w.now, [("KXHIGHMIA", DAY)])
    mean, spread = k.expects("KMIA", True, DAY, w.now)
    assert mean == pytest.approx((80 - 32) / 1.8 - 0.5, abs=0.07) and spread == pytest.approx(math.hypot(1.5 / 1.8, 0.447), abs=0.07)
    assert k.expects("KMIA", False, DAY, w.now) is None and k.expects("EGLC", True, DAY, w.now) is None
    w.mean, w.now = 82.0, w.now + 20  # its prices move
    k.update(w.now, [("KXHIGHMIA", DAY)])
    assert k.expects("KMIA", True, DAY, w.now)[0] == pytest.approx((82 - 32) / 1.8 - 0.5, abs=0.07)
    w.down = True
    k.update(w.now + 60, [("KXHIGHMIA", DAY)])  # no answer: the old prices count for five minutes
    assert k.expects("KMIA", True, DAY, w.now + 60) and k.expects("KMIA", True, DAY, w.now + 400) is None


def test_the_difference_is_learned_from_days_that_are_over(tmp_path):
    w = World(MIDNIGHT)
    k = Kalshi(tmp_path, w.get)
    k.learn(w.now, lambda station, high, day: 27.0 if (station, high, day) == ("KMIA", True, date(2026, 12, 26)) else None)
    assert k.differences["KXHIGHMIA"] == {"2026-12-26": pytest.approx((81 - 32) / 1.8 - 27, abs=0.01)} and k.difference("KXHIGHMIA") is None  # one day is not enough
    assert Kalshi(tmp_path, w.get).differences["KXHIGHMIA"].keys() == {"2026-12-26"}


def test_a_bot_that_follows_kalshi(tmp_path):
    (tmp_path / "kalshi.json").write_text(json.dumps({s: {f"2026-12-{d}": 0.4 for d in range(10, 20)} for s in ("KXHIGHMIA", "KXHIGHNY")}))
    w = World(MIDNIGHT - 5 * HOUR)
    bot = TempBot.make("k1", kalshi=1, kinds="high", from_h=-14, to_h=13, edge_min=0.04, without="KLGA,KORD")
    p = TempPaper(tmp_path, [bot], get=w.get, results=lambda due: {}, clock=w.clock, sleep=w.sleep, numbers={})
    p.look()
    # Kalshi expects 80 F, 79.3 F by the airport's reports: 78 to 79 F costs 20.5c and is worth more, 76 to 77 F costs 30.5c and is worth less
    bought = {x.bucket.name: x.yes for x in bot.held.values()}
    assert bought["78°F to 79°F"] is True and bought["76°F to 77°F"] is False and {x.bucket.station for x in bot.held.values()} == {"KMIA"}
    assert (tmp_path / "views-20261227.jsonl.gz").exists() and "days on Kalshi" in p.status()
    with pytest.raises(SystemExit):
        TempPaper(tmp_path, [bot, TempBot.make("w1")], get=w.get, clock=w.clock, sleep=w.sleep, numbers={})


def test_halfway_on_the_odds_scale():
    assert between([0.5], [[0.19, 0.21]], 0.0) == pytest.approx([0.2]) and between([0.5], [[0.19, 0.21]], 1.0) == pytest.approx([0.5])
    assert between([0.5], [[0.19, 0.21]], 0.5) == pytest.approx([1 / 3]) and between([0.0], [[None, None]], 0.5)[0] < 0.07
    assert Range.__name__ == "Range" and read_event({"slug": "x"}) == []
