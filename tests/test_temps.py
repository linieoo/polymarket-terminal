"""Paper bots for the temperature markets (temps.py): ranges, reports, forecasts and their errors, fair prices, bots, restarts."""

import gzip
import json
import re
from datetime import datetime, timezone

import pytest

from polysim import temps
from polysim.temps import HOUR, MODELS, STATIONS, Outlook, Range, Reports, TempBot, TempPaper, View, Weather, degrees, middle, read_event, reading, whole

utc = lambda *a: int(datetime(*a, tzinfo=timezone.utc).timestamp())
iso = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M")
DAY0 = utc(2026, 12, 27)  # midnight in London, whose highest temperature is asked for
SOURCE = "https://aviationweather.gov/api/data/metar?ids=EGLC&format=raw&date=2026-12-28T00:00Z&hours=30"
NAMES = ["5°C or below"] + [f"{n}°C" for n in range(6, 15)] + ["15°C or higher"]
NUMBERS = {"weights": {k: [{"ifs": 0.5, "icon": 0.5}] * 4 for k in ("world", "us")}, "echo": [0.0, 1.0, 3.0, 0.0, 0.0],
           "rest": {k: {"shift": [0.0] * 59, "sd": [1.0] * 59, "spread": [0.0] * 59} for k in ("high", "low")},
           "pool": {k: [[99, 1.0, 0.0]] for k in ("high", "low", "google high", "google low")},
           "google": {"echo": [0.0, 1.0, 3.0, 0.0, 0.0], "rest": {k: {"shift": [0.0] * 59, "sd": [1.0] * 59} for k in ("high", "low")},
                      "pool": {k: [[99, 0.4, 1.0, -0.2]] for k in ("high", "low")}}}


def event(names=NAMES, slug="highest-temperature-in-london-on-december-27-2026", source=SOURCE):
    return {"slug": slug, "resolutionSource": source, "markets": [
        {"slug": f"m{i}", "conditionId": f"c{i}", "groupItemTitle": n, "clobTokenIds": json.dumps([f"y{i}", f"n{i}"]), "outcomes": '["Yes", "No"]',
         "feesEnabled": True, "feeSchedule": {"rate": 0.01}} for i, n in enumerate(names)]}


class World:
    """Gamma, the books, the reports and two weather models, with a clock."""

    def __init__(self, now):
        self.now, self.asked = now, []
        self.said = lambda t: 10.0  # degrees C that the models say for a time
        self.true = lambda t: 10.0  # and what the airport reports
        self.yes = [0.01, 0.01, 0.02, 0.06, 0.20, 0.38, 0.20, 0.08, 0.02, 0.01, 0.01]
        self.results = {}
        self.late = 300  # seconds from a report's time until the feed shows it

    def clock(self):
        return self.now

    def sleep(self, s):
        self.now += s

    def get(self, url, body=None):
        self.asked.append(url)
        if url.endswith("/books"):
            out = []
            for t in (b["token_id"] for b in body):
                mid = self.yes[int(t[1:])] if t[0] == "y" else 1 - self.yes[int(t[1:])]
                out.append({"asset_id": t, "bids": [{"price": str(round(mid - 0.01, 3)), "size": "500"}], "asks": [{"price": str(round(mid + 0.01, 3)), "size": "500"}]})
            return out
        if "gamma" in url:
            return [event(), {"slug": "will-it-snow-in-london", "markets": []}]
        if "aviationweather" in url:
            back = int(re.search(r"hours=(\d+)", url)[1]) * 3600
            return [{"icaoId": "EGLC", "obsTime": t, "metarType": "METAR", "rawOb": f"METAR EGLC AUTO {int(self.true(t)):02d}/03 Q1013"}
                    for t in range(int(self.now) // 1800 * 1800 - back, int(self.now), 1800) if t + self.late <= self.now and "EGLC" in url]
        if "meta.json" in url:
            m = next(x for x in MODELS.values() if f"/{x.news}/" in url)
            if m.name not in ("ecmwf_ifs", "icon_seamless"):
                raise OSError("down")
            return {"last_run_initialisation_time": (int(self.now) - int(m.delay * HOUR)) // 21600 * 21600}
        run = datetime.fromisoformat(re.search(r"run=([^&]+)", url)[1]).replace(tzinfo=timezone.utc).timestamp()
        return [{"hourly": {"time": [iso(run + k * 3600) for k in range(84)], "temperature_2m": [self.said(run + k * 3600) for k in range(84)]}}
                for _ in re.search(r"latitude=([^&]+)", url)[1].split(",")]


def paper(world, tmp_path, *bots):
    return TempPaper(tmp_path, list(bots), get=world.get, results=lambda due: {t: world.results[t] for t in due if t in world.results},
                     clock=world.clock, sleep=world.sleep, numbers=NUMBERS)


def rows(tmp_path, kind):
    return [r for x in (tmp_path / "telemetry.jsonl").read_text().splitlines() if (r := json.loads(x))["type"] == kind]


def test_ranges_of_an_event():
    r = read_event(event())
    assert [(x.lo, x.hi) for x in r[:2] + r[-1:]] == [(None, 5), (6, 6), (15, None)] and r[0].high and r[0].station == "EGLC"
    assert (r[0].start, r[0].end) == (DAY0, DAY0 + 86400) and (r[3].yes, r[3].no) == ("y3", "n3")
    assert degrees("46°F to 47°F") == (46, 47, "F") and degrees("-3°C") == (-3, -3, "C") and degrees("−2°C or below") == (None, -2, "C")
    new_york = read_event(event(["45°F or below", "46°F to 47°F", "48°F or higher"], "lowest-temperature-in-nyc-on-december-27-2026", SOURCE.replace("EGLC", "KLGA")))
    assert new_york[0].start == DAY0 + 5 * HOUR and not new_york[0].high and new_york[1].unit == "F"
    assert read_event(event(source=SOURCE.replace("EGLC", "EGLL"))) == []  # settled by another airport
    assert read_event(event(NAMES[:3] + NAMES[4:])) == []  # a gap


def test_reports_are_read_as_the_rules_do():
    assert reading("METAR KLGA 271251Z 34010KT 10SM CLR 07/M05 A3024 RMK AO2 SLP243 T00721050") == 72
    assert reading("METAR EFHK 271250Z 34010KT CAVOK M06/M08 Q1013") == -60 and reading("METAR ZBAA 271300Z ///// Q1013") is None
    assert [whole(t, "C") for t in (94, 95, -5, -6)] == [9, 10, 0, -1] and [whole(t, "F") for t in (72, 0, -178)] == [45, 32, 0]
    w = World(DAY0 + 12 * HOUR + 600)
    r = Reports(w.get)
    r.update(w.now)
    assert r.last("EGLC", w.now) == (DAY0 + 12 * 3600, 100) and not r.overdue("EGLC", w.now)
    assert r.overdue("EGLC", w.now + 1200)  # the report of 12:30 exists by then, and we have not seen it
    assert r.at_hour("EGLC", int(DAY0 + 3 * HOUR)) == 10.0 and r.at_hour("EGLC", int(DAY0 + 14 * HOUR)) is None


def test_runs_are_read_once_and_kept(tmp_path):
    w = World(DAY0 + 7 * HOUR)
    reports, f = Reports(w.get), Weather(tmp_path, ["ifs", "icon"], w.get)
    f.update(w.now, reports)
    asked = len(w.asked)
    assert {m: sorted(x) for m, x in f.runs.items()} == {"ifs": [DAY0], "icon": [DAY0]}
    assert f.last_news(["ifs"]) == w.now and f.last_news(["icon"]) == 0  # that one has been out for more than an hour and a half
    start, temps_ = f.curve("ifs", "EGLC", DAY0 + 48 * HOUR)
    assert start == DAY0 and temps_[5] == 10.0 and f.curve("ifs", "EGLC", DAY0 + 85 * HOUR) is None
    w.now += 60
    f.update(w.now, reports)
    assert len(w.asked) == asked  # the next runs are hours away
    again = Weather(tmp_path, ["ifs", "icon"], w.get)
    assert again.curve("icon", "EGLC", DAY0 + 48 * HOUR)[0] == DAY0


def test_a_new_run_that_is_still_the_old_one_is_not_taken(tmp_path):
    """Google's model is asked for without naming the run: for some minutes after the news its servers still hand out the run before."""
    x, clock = MODELS["google"], [DAY0 + 12 * HOUR]
    news, base = [DAY0], [10.0]

    def get(url):
        if "meta.json" in url:
            return {"last_run_initialisation_time": news[0], "last_run_availability_time": news[0] + 9.6 * HOUR}
        first = DAY0 - 24 * 3600
        return [{"hourly": {"time": [iso(first + k * 3600) for k in range(120)], "temperature_2m": [base[0] + k % 24 / 10 for k in range(120)]}} for _ in STATIONS]

    w = Weather(tmp_path, ["google"], get)
    w.update(clock[0], Reports(lambda url: []))
    assert list(w.runs["google"]) == [DAY0]
    news[0] += 6 * 3600
    ready = news[0] + 9.6 * HOUR + 660
    w.update(ready - 60, Reports(lambda url: []))  # too early to ask
    assert list(w.runs["google"]) == [DAY0] and w.ask_at["google"] == ready
    w.update(ready + 1, Reports(lambda url: []))  # still the old numbers
    assert list(w.runs["google"]) == [DAY0]
    base[0] = 11.0
    w.update(w.ask_at["google"] + 1, Reports(lambda url: []))
    assert sorted(w.runs["google"]) == [DAY0, news[0]] and x.host == "ensemble-api"


def put(folder, m, start, temp, hours=84):
    """A run as another program would put it into the folder: the same temperature at every hour."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{m}-{datetime.fromtimestamp(start, timezone.utc):%Y%m%d%H}.json.gz").write_bytes(gzip.compress(json.dumps({"EGLC": [None] + [temp] * (hours - 1)}).encode()))


def test_google_s_newest_run_comes_from_its_own_storage_or_from_open_meteo(tmp_path):
    w, asked = World(DAY0 + 7.2 * HOUR), []

    def get(url, body=None):
        asked.append(url)
        raise OSError("down")

    put(tmp_path, "google", DAY0 - 6 * 3600, 5.0)
    f = Weather(tmp_path, ["google", "wn3"], get)
    look = Outlook(f, Reports(w.get), NUMBERS)
    assert look.curve("google", "EGLC", DAY0 + 24 * HOUR)[:1] == (DAY0 - 6 * 3600,)
    put(tmp_path, "wn3", DAY0, 7.0)
    put(tmp_path, "wn3", DAY0 - 5 * 3600, 6.0, 49)
    (tmp_path / "wn3_p10-2026122700.json.gz").write_bytes(b"")  # the percentiles are there for later tests
    f.update(w.now, look.reports)
    assert sorted(f.runs["wn3"]) == [DAY0 - 5 * 3600, DAY0] and f.last_news(["wn3"]) == w.now
    start, temps_ = look.curve("google", "EGLC", DAY0 + 48 * HOUR)
    assert start == DAY0 and temps_[5] == 7.0 and asked == [u for u in asked if "open-meteo" in u]
    put(tmp_path, "wn3", DAY0 + 3600, 8.0, 49)
    w.now += HOUR
    f.update(w.now, look.reports)
    assert look.curve("google", "EGLC", DAY0 + 24 * HOUR)[0] == DAY0 + 3600
    assert look.curve("google", "EGLC", DAY0 + 72 * HOUR)[0] == DAY0  # only the main runs reach that far


def test_a_model_that_is_always_two_degrees_low_is_corrected(tmp_path):
    w = World(DAY0 + 6.6 * HOUR)
    w.true = lambda t: 12.0
    reports, f = Reports(w.get), Weather(tmp_path, ["ifs"], w.get)
    f.learned["ifs"] = DAY0 - 43200
    for _ in range(8 * 24 * 2):
        reports.update(w.now)
        f.update(w.now, reports)
        w.now += 1800
    value = f.curve("ifs", "EGLC", w.now + 24 * HOUR)[1][5]
    assert value == pytest.approx(10 + 2 * 7 / (7 + temps.SHY), abs=0.25)  # seven days of it, against SHY days without any error
    assert Weather(tmp_path, ["ifs"], w.get).curve("ifs", "EGLC", w.now + 24 * HOUR)[1][5] == pytest.approx(value, abs=0.01)


def test_chances_of_the_ranges():
    r = read_event(event())
    p = View(10.0, 1.0, None).chances(r)
    assert sum(p) == pytest.approx(1) and p[5] == max(p) and p[4] == pytest.approx(p[6])
    p = View(10.0, 1.0, 105).chances(r)  # 10.5 has been seen, which counts as 11
    assert p[:6] == [0.0] * 6 and p[6] > 0.9 and sum(p) == pytest.approx(1)
    low = read_event(event(["45°F or below", "46°F to 47°F", "48°F or higher"], "lowest-temperature-in-nyc-on-december-27-2026", SOURCE.replace("EGLC", "KLGA")))
    p = View(9.0, 1.0, 80).chances(low)  # 46.4 F has been seen
    assert p[2] == 0.0 and sum(p) == pytest.approx(1) and p[1] > 0.85


def test_the_view_mixes_models_and_follows_the_last_report(tmp_path):
    w = World(DAY0 + 10 * HOUR + 360)
    w.said = lambda t: 8.0 + 4.0 * (t == DAY0 + 14 * 3600)
    reports, f = Reports(w.get), Weather(tmp_path, ["ifs", "icon"], w.get)
    r = read_event(event())[0]
    f.update(w.now, reports)
    o = Outlook(f, reports, NUMBERS)
    assert o.view(r, DAY0 - HOUR).mean == pytest.approx(12.0)
    reports.update(w.now)  # it is two degrees warmer than the models say, four hours before the highest
    v = o.view(r, w.now)
    assert v.seen == 100 and v.mean == pytest.approx(12 + 2 * 2.71828 ** (-4 / 3), abs=0.02)


def test_a_bot_buys_what_is_cheap_and_is_paid(tmp_path):
    w = World(DAY0 - 12 * HOUR)
    a, b, c = TempBot.make("w1", edge_min=0.1), TempBot.make("w2", from_h=0, to_h=12, edge_min=0.1), TempBot.make("w3", edge_min=0.1, sides="yes", exit_h=3)
    w.yes[5], w.yes[8] = 0.20, 0.20  # 10 degrees costs too little, 13 too much
    p = paper(w, tmp_path, a, b, c)
    p.look()
    got = [(r["bot_id"], r["slug"], r["asset"][0]) for r in rows(tmp_path, "fill")]
    assert got == [("w1", "m8", "n"), ("w1", "m5", "y"), ("w3", "m5", "y")] or got == [("w1", "m5", "y"), ("w1", "m8", "n"), ("w3", "m5", "y")]
    assert a.cash == pytest.approx(960, abs=0.01) and not b.held
    w.now += 3.1 * HOUR
    p.look()  # w3 sells after three hours, w1 buys nothing twice
    assert [r["side"] for r in rows(tmp_path, "fill")].count("SELL") == 1 and not c.held and len(a.held) == 2
    # a restart: the same holdings and cash
    again = paper(w, tmp_path, TempBot.make("w1", edge_min=0.1))
    assert again.bots["w1"].cash == pytest.approx(a.cash, abs=0.01) and again.bots["w1"].held.keys() == a.held.keys()
    w.now, w.results = DAY0 + 25 * HOUR, {"y5": ("c5", True, 0), "n8": ("c8", True, 0)}
    again.look()
    paid = {r["asset"]: float(r["payout"]) for r in rows(tmp_path, "settlement")}
    assert paid.keys() == {"y5", "n8"} and again.bots["w1"].cash == pytest.approx(a.cash + sum(paid.values()), abs=0.01) and not again.bots["w1"].held


def test_no_buys_while_a_report_is_out_that_we_have_not_seen(tmp_path):
    w = World(DAY0 + 9 * HOUR + 60)
    w.yes[5] = 0.20
    bot = TempBot.make("w1", from_h=0, to_h=12, edge_min=0.1)
    p = paper(w, tmp_path, bot)
    p.look()
    assert not bot.held  # the report of 9:00 comes at 9:05
    w.now = DAY0 + 9 * HOUR + 360
    p.look()
    assert "y5" in bot.held


def test_limits_of_a_bot():
    r, books = read_event(event()), {}
    fair = [0.0, 0.0, 0.0, 0.1, 0.2, 0.4, 0.2, 0.1, 0.0, 0.0, 0.0]
    for x in r:
        books[x.yes], books[x.no] = temps.Book([], [(0.05, 1000)]), temps.Book([], [(0.99, 1000)])
    want = TempBot.make("w", edge_min=0.03, event_usd=25).wants(DAY0 - HOUR, r, fair, books)
    assert [o.bucket.slug for o in want] == ["m5", "m4"]  # the best two: the event's money is out
    assert all(o.usd == pytest.approx(200 * 0.0504750, rel=1e-3) for o in TempBot.make("w", edge_min=0.03).wants(DAY0 - HOUR, r, fair, books))  # 200 shares at most
    slow = TempBot.make("w", edge_min=0.03, wait_min=30)
    assert not slow.wants(DAY0 - 2 * HOUR, r, fair, books) and slow.wants(DAY0 - HOUR, r, fair, books)
    with pytest.raises(ValueError, match="unknown"):
        TempBot.make("w", edge=1)


def test_our_chances_and_the_market_s_are_multiplied():
    o = Outlook(None, None, NUMBERS | {"pool": {"high": [[0, 0.5, 0.5], [99, 0.0, 1.0]], "google high": [[99, 1.0, 0.0]]}})
    p = o.pooled([0.9, 0.1, 0.0], [0.5, 0.5, 0.1], True, -5)
    assert p == pytest.approx([0.75, 0.25, 0.0]) and o.pooled([0.9, 0.1], [0.5, 0.5], True, 5) == [0.5, 0.5]
    assert o.pooled([0.9, 0.1], [0.5, 0.5], True, -5, trust=2) == pytest.approx([0.9, 0.1])
    assert o.pooled([0.9, 0.1], [0.5, 0.5], True, 5, google=True) == pytest.approx([0.9, 0.1])


def test_what_google_s_runs_before_the_newest_one_said(tmp_path):
    for back, temp in ((0, 9.0), (1, 8.0), (3, 7.0), (6, 5.0), (9, 1.0)):
        put(tmp_path, "wn3", DAY0 - back * 3600, temp, 84 if back % 6 == 0 else 49)
    f = Weather(tmp_path, ["wn3"], lambda url: [])
    look = Outlook(f, Reports(World(DAY0).get), NUMBERS)
    start, older = look.curve("google", "EGLC", DAY0 + 48 * HOUR, older=True)
    assert start == DAY0 and look.curve("google", "EGLC", DAY0 + 48 * HOUR)[1][5] == 9.0
    assert older[5] == 6.0 and older[50] == 5.0 and older[80] == 9.0  # the runs 3 and 6 hours before, only the main one, none


def test_only_google_s_news_counts_in_full():
    o = Outlook(None, None, NUMBERS)
    same = o.news([0.5, 0.5, 0.0], [0.5, 0.5, 0.0], [0.6, 0.3, 0.1], True, -5)
    assert same == pytest.approx([2 / 3, 1 / 3, 0.0])  # no opinion of its own: the market's price, less what the reports rule out
    said_before, news = (o.news([0.8, 0.2], older, [0.5, 0.5], True, -5)[0] for older in ([0.8, 0.2], [0.5, 0.5]))
    assert said_before == pytest.approx(4 ** 0.2 / (1 + 4 ** 0.2)) and news == pytest.approx(4 ** 0.4 / (1 + 4 ** 0.4))
    assert o.news([0.8, 0.2], [0.5, 0.5], [0.5, 0.5], True, -5, trust=0) == pytest.approx([0.5, 0.5])


def test_an_airport_s_habits_are_learned_from_the_days_that_are_over(tmp_path):
    w = World(DAY0 - 12 * HOUR)
    w.true = lambda t: 12.0  # always two degrees over what Google says
    reports, f = Reports(w.get), Weather(tmp_path, ["wn3"], w.get)
    f.learned["wn3"] = utc(2027, 2, 1)  # leave the model's own error alone
    o, r = Outlook(f, reports, NUMBERS | {"google": NUMBERS["google"] | {"echo": [0.0, 0.0, 3.0, 0.0, 0.0]}}), read_event(event())[0]
    for _ in range(8 * 24):
        w.now += HOUR
        run = int(w.now) - 7 * 3600
        put(tmp_path, "wn3", run, 10.0, 84 if run % 21600 == 0 else 49)
        reports.update(w.now)
        f.update(w.now, reports)
        o.update(w.now)
    later = Range("", "", "", "", None, None, "C", True, "london", "EGLC", DAY0 + 8 * 86400, DAY0 + 9 * 86400, "", "", 0.0)
    v, plain = o.view(later, w.now, 1.0), o.view(later, w.now, 1.0, plain=True)
    assert plain.mean == 10.0 and plain.sd == 1.0 and 10.9 < v.mean < 11.3 and v.sd > 1.2  # seven days of it against SHY days without
    s = o.habits.sums["EGLC high"]
    assert len(s) == 10 and s[0][0] / s[0][1] == pytest.approx(2.0, abs=0.01) and "KLGA high" not in o.habits.sums
    assert Outlook(f, reports, NUMBERS).habits.sums == o.habits.sums and r.high  # kept through a restart


def test_google_s_news_is_written_down_for_the_bots_that_follow_kalshi(tmp_path, monkeypatch):
    w = World(DAY0 - 12 * HOUR)
    for back in (0, 3, 6):
        put(tmp_path / "runs", "wn3", DAY0 - (18 + back) * 3600, 13.0 if back == 0 else 10.0)
    p = paper(w, tmp_path, TempBot.make("w5", google=1, sides="no", edge_min=0.05))
    p.look()
    assert not p.news_file.exists()  # not a city that Kalshi has
    monkeypatch.setitem(temps.SERIES, ("EGLC", True), "KXHIGHLON")
    p.look()
    news = p.google_news(w.now)["highest-temperature-in-london-on-december-27-2026"]
    assert len(news) == 11 and news[8] > 1 and news[5] < -1 and p.google_news(w.now + 301) == {}


def test_a_bot_that_follows_google_alone(tmp_path):
    w = World(DAY0 - 12 * HOUR)
    for back in (0, 3, 6):
        put(tmp_path / "runs", "wn3", DAY0 - (18 + back) * 3600, 13.0 if back == 0 else 10.0)
    w.yes[8] = 0.10  # Google's news: 13 degrees, not 10
    bot = TempBot.make("w5", google=1, sides="no", edge_min=0.05)
    p = paper(w, tmp_path, bot)
    p.look()
    assert [r["slug"] for r in rows(tmp_path, "fill")] == ["m5", "m4"] and "n5" in bot.held
    said = json.loads(gzip.open(next(tmp_path.glob("views-*.jsonl.gz")), "rt").readline())["views"][0][2]
    assert said[1][0] == 13.0 and said[2][0] == 10.0
    r = p.events["highest-temperature-in-london-on-december-27-2026"][0]
    put(tmp_path / "runs", "google", DAY0 - 12 * 3600, 13.0)  # Open-Meteo's copy is no replacement
    p.weather.runs["google"][DAY0 - 12 * 3600] = None
    assert p.outlook.view(r, DAY0 - 8.1 * HOUR, 1.0) and not p.outlook.view(r, DAY0 - 7.9 * HOUR, 1.0) and p.outlook.view(r, DAY0 - 7.9 * HOUR, 0.6)


def test_the_price_of_a_range_in_a_wide_book():
    assert middle(0.05, 0.09) == pytest.approx(0.06) and middle(0.2, None) == pytest.approx(0.4) and middle(None, 0.02) == pytest.approx(0.005)
