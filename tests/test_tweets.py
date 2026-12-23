"""Paper bots for the post-count markets (tweets.py): windows, the fair price, patience, a counter that hangs, restarts."""

import json
import math
from datetime import datetime, timezone

import pytest

from polysim import tweets
from polysim.tweets import DAY, HOUR, POSTERS, Pace, TweetBot, TweetPaper, read_event, window

utc = lambda *a: datetime(*a, tzinfo=timezone.utc).timestamp()
iso = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
START, END = utc(2026, 12, 21, 17), utc(2026, 12, 23, 17)
NAMES = ["<40", "40-64", "65-89", "90-114", "115+"]


def event(closed=(), end=END):
    return {"slug": "elon-musk-of-tweets-december-21-december-23-2026", "endDate": iso(end), "markets": [
        {"slug": f"m{i}", "conditionId": f"c{i}", "groupItemTitle": n, "clobTokenIds": json.dumps([f"y{i}", f"n{i}"]), "outcomes": '["Yes", "No"]',
         "closed": i in closed, "feesEnabled": True, "feeSchedule": {"rate": 0.01}} for i, n in enumerate(NAMES)]}


class World:
    """Gamma, the counter and the order books, with a clock that the bots' waiting moves on."""

    def __init__(self, now):
        self.now, self.hangs, self.down = now, None, False
        self.posts = [now - 60 * DAY + i * DAY / 48 for i in range(60 * 48)]  # 48 a day, evenly
        self.yes = [0.05, 0.10, 0.20, 0.30, 0.35]  # middles
        self.results = {}

    def clock(self):
        return self.now

    def sleep(self, s):
        self.now += s

    def get(self, url, body=None):
        if url.endswith("/books"):
            out = []
            for t in (b["token_id"] for b in body):
                mid = self.yes[int(t[1:])] if t[0] == "y" else 1 - self.yes[int(t[1:])]
                out.append({"asset_id": t, "bids": [{"price": str(round(mid - 0.01, 3)), "size": "500"}], "asks": [{"price": str(round(mid + 0.01, 3)), "size": "500"}]})
            return out
        if "gamma" in url:
            return [event(), {"slug": "will-elon-musk-tweet-about-x", "endDate": iso(END), "markets": []}]
        if self.down:
            raise OSError("no answer")
        seen = [t for t in self.posts if t <= (self.hangs or self.now)]
        if "/posts" in url:
            since = datetime.fromisoformat(url.split("startDate=")[1]).replace(tzinfo=timezone.utc).timestamp()
            return {"data": [{"platformId": str(t), "createdAt": iso(t), "importedAt": iso(t)} for t in seen if t >= since]}
        return {"data": {"lastSync": iso(self.hangs or self.now)}}


def silent(now):
    """A world where he has been silent for an hour, and where 90-114 costs 8 cents less than it is worth, 65-89 as much more."""
    w = World(now)
    w.posts = [t for t in w.posts if t < now - HOUR]
    seen = sum(START <= t < now for t in w.posts)
    w.yes = [round(f + d, 3) for f, d in zip(Pace(w.posts, now, POSTERS["elon"]).chances(now, seen, read_event(event())), (0, 0, 0.08, -0.08, 0))]
    return w


def paper(world, tmp_path, *bots):
    return TweetPaper(tmp_path, list(bots), get=world.get, results=lambda due: {t: world.results[t] for t in due if t in world.results},
                      clock=world.clock, sleep=world.sleep)


def rows(tmp_path, kind):
    return [r for x in (tmp_path / "telemetry.jsonl").read_text().splitlines() if (r := json.loads(x))["type"] == kind]


def after(world, bots, minutes, every=1):
    for _ in range(int(minutes / every)):
        world.now += every * 60
        bots.look()


def test_windows_in_new_york_time():
    assert window("elon-musk-of-tweets-december-21-december-23-2026") == (START, END)
    assert window("elon-musk-of-tweets-december-25-january-1-2027") == (utc(2026, 12, 25, 17), utc(2027, 1, 1, 17))
    assert window("elon-musk-of-tweets-july-3-july-10-2026") == (utc(2026, 7, 3, 16), utc(2026, 7, 10, 16))  # summer time
    assert window("elon-musk-of-tweets-december-2026") == (utc(2026, 12, 1, 5), utc(2027, 1, 1, 5))
    assert window("elon-musk-of-tweets-in-september-2026") == (utc(2026, 9, 1, 4), utc(2026, 10, 1, 4))
    assert window("will-elon-musk-tweet-about-hyperliquid-by") is None


def test_reads_the_open_buckets_only():
    got = read_event(event(closed=(0,)))
    assert [(b.name, b.lo, b.hi) for b in got] == [("40-64", 40, 64), ("65-89", 65, 89), ("90-114", 90, 114), ("115+", 115, None)]
    assert (got[0].yes, got[0].no, got[0].fee_rate, got[0].start, got[0].end) == ("y1", "n1", 0.01, START, END)
    assert read_event(event(end=END + DAY)) == []  # its name and its end disagree


def test_fair_price_counts_and_waits_for_the_rest():
    now = START + DAY
    pace = Pace([now - 60 * DAY + i * DAY / 48 for i in range(60 * 48)], now, POSTERS["elon"])
    assert pace.a_day == pytest.approx(48, rel=0.02)
    assert pace.days(now, now + DAY) == pytest.approx(1)
    b = read_event(event())
    p = pace.chances(now, 48, b)
    assert sum(p) == pytest.approx(1) and sorted(p)[-2:] == sorted(p[2:4])  # 48 counted and about 49 to come: 65-89 or 90-114
    assert pace.chances(now, 100, b)[:3] == [0, 0, 0]  # passed
    assert pace.chances(END - 60, 70, b)[2] > 0.99  # a minute left
    # the spread: variance = mean + mean² (bursts / days + drift)
    fine = [tweets.Bucket("", "", "", "", k, k, START, END, "", "", 0.0) for k in range(400)]
    q = pace.chances(now, 0, fine)
    mean = sum(k * x for k, x in enumerate(q))
    assert mean == pytest.approx(48 * 1.03, rel=0.02)
    assert sum((k - mean) ** 2 * x for k, x in enumerate(q)) == pytest.approx(mean + mean**2 * (0.168 + 0.042), rel=0.03)


def test_buys_only_what_stays_cheap_while_he_is_silent(tmp_path):
    w = silent(START + DAY)
    bots = paper(w, tmp_path, TweetBot.make("t1"), TweetBot.make("t2", sides="yes", usd=10))
    after(w, bots, 25)
    assert not rows(tmp_path, "fill")  # cheap, but not for long enough
    after(w, bots, 10)
    got = {(r["bot_id"], r["slug"], r["asset"][0]): r for r in rows(tmp_path, "fill")}
    assert set(got) == {("t1", "m3", "y"), ("t1", "m2", "n"), ("t2", "m3", "y")}
    r, ask = got["t1", "m3", "y"], round(w.yes[3] + 0.01, 3)
    assert r["price_u"] == round(ask * 1e6) and r["edge"] == pytest.approx(0.07, abs=0.02) and r["cheap_min"] >= 30
    assert r["size_u"] / 1e6 * ask + float(r["fee"]) == pytest.approx(20)
    after(w, bots, 60)
    assert len(rows(tmp_path, "fill")) == 3  # one buy of a side of a bucket
    # he posts every ten minutes, and the prices know it before the counter does: what looks cheap may only be new to us
    w, d = silent(START + DAY), tmp_path / "2"
    bots = paper(w, d, TweetBot.make("t1"))
    for _ in range(12):
        w.posts.append(w.now)
        after(w, bots, 10)
    assert not rows(d, "fill")


def test_no_trades_while_the_counter_hangs_or_is_down(tmp_path):
    w = silent(START + DAY)
    w.hangs = w.now
    bots = paper(w, tmp_path, TweetBot.make("t1", wait_min=0, quiet_min=0))
    w.now += 1000
    after(w, bots, 60, every=5)
    assert not rows(tmp_path, "fill")
    w.hangs = None
    bots.look()
    assert rows(tmp_path, "fill")
    n, w.down = len(rows(tmp_path, "fill")), True
    w.yes.reverse()
    after(w, bots, 60, every=20)  # still looks, but has not heard from the counter for too long
    assert len(rows(tmp_path, "fill")) == n and len(rows(tmp_path, "marks")) >= 3


def test_sells_at_fair_settles_and_goes_on_after_a_restart(tmp_path):
    w = silent(START + DAY)
    make = lambda: [TweetBot.make("t1"), TweetBot.make("t3", exit_edge=0.05)]
    bots = paper(w, tmp_path, *make())
    after(w, bots, 35)
    has = lambda bots: {k: {t: (round(x.shares, 3), round(x.cost, 3)) for t, x in b.held.items()} for k, b in bots.bots.items()}
    held = has(bots)
    assert "y3" in held["t1"] and held["t1"] == held["t3"]
    again = paper(w, tmp_path, *make())  # a restart
    assert has(again) == held
    assert again.bots["t1"].cash == pytest.approx(bots.bots["t1"].cash, abs=1e-3)
    w.yes = [0.02, 0.03, 0.05, 0.75, 0.15]  # the market comes round, and goes too far
    again.look()
    after(w, again, 20)
    assert "y3" in again.bots["t3"].held  # not at once: the market may know of a post that we don't
    after(w, again, 15)
    assert "y3" in again.bots["t1"].held and "y3" not in again.bots["t3"].held
    sold = next(r for r in rows(tmp_path, "fill") if r["side"] == "SELL" and r["asset"] == "y3")
    assert sold["price_u"] == 740_000 and sold["bot_id"] == "t3"
    w.now, w.results = END + HOUR, {t: ["c", t in ("y3", "n0", "n1", "n2", "n4"), 0] for t in ("y0", "y1", "y2", "y3", "y4", "n0", "n1", "n2", "n3", "n4")}
    cash, x = again.bots["t1"].cash, dict(again.bots["t1"].held)
    again.look()
    b = again.bots["t1"]
    assert not b.held and b.cash == pytest.approx(cash + sum(h.shares for t, h in x.items() if t in ("y3", "n0", "n1", "n2", "n4")))
    profit = sum(float(r["payout"]) - r["cost"] for r in rows(tmp_path, "settlement") if r["bot_id"] == "t1")
    assert b.cash == pytest.approx(1000 + profit, abs=0.01)


def test_rules_of_a_bot():
    with pytest.raises(ValueError):
        TweetBot.make("t1", edge=1)
    b = TweetBot.make("t1", weight="0.5", edge_part=0.25)
    assert b.fair([0.4, 0.6], [0.2, 0.9]) == pytest.approx([0.5 * 0.4 + 0.5 * 0.2 / 1.1, 0.5 * 0.6 + 0.5 * 0.9 / 1.1])
    assert b.need(0.02) == 0.03 and b.need(0.4) == 0.1
    assert math.isinf(tweets.at(None))
