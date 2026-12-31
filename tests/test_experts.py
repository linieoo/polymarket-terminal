"""Paper bots that buy what wallets with a good record buy (experts.py)."""

import gzip
import json
from datetime import datetime, timezone

import pytest

from polysim.experts import TRADES, ExpertBot, ExpertPaper, Feed, Question, Record, Signal, Signals, at, finished, kind_of, mark, read_event, read_trades, record, results, tokens_of

HOUR, DAY = 3600.0, 86400.0
NOW = datetime(2026, 12, 27, 20, tzinfo=timezone.utc).timestamp()
ACE, BEE, SAM = ("0x" + c * 40 for c in "abc")  # two wallets that win all the time, one that doesn't
num = lambda w: int(w[2:14], 16)


def event(slug="top-netflix-show", id=7, tags=("netflix",), names=("Heist", "Bake"), end="2027-01-05T00:00:00Z", volume=50_000, closed=False, pays=(1, 0)):
    return {"id": str(id), "slug": slug, "endDate": end, "tags": [{"slug": t} for t in tags], "volume": volume, "closedTime": "2026-12-27T15:00:00Z" if closed else None, "markets": [
        {"slug": f"{slug}-{n}", "conditionId": f"c{id}{n}", "groupItemTitle": n, "clobTokenIds": json.dumps([f"y{id}{n}", f"n{id}{n}"]), "outcomePrices": json.dumps([str(p), str(1 - p)]),
         "closed": closed, "feesEnabled": True, "feeSchedule": {"rate": 0.01}} for n, p in zip(names, pays)]}


def row(wallet, token, price, usd=100.0, ts=NOW, side="BUY", slug="top-netflix-show"):
    return {"proxy_wallet": wallet, "token_id": token, "price": price, "size": usd / price, "timestamp": int(ts), "side": side, "event_slug": slug, "transaction_hash": f"{wallet}{ts}{token}"}


class World:
    """The exchange, with a clock."""

    def __init__(self):
        self.now, self.trades, self.open, self.over, self.asked, self.page = NOW, [], [event()], [], [], 2  # events a page
        self.asks = {"y7Heist": [(0.42, 30), (0.45, 100)], "n7Heist": [(0.60, 100)], "y7Bake": [(0.30, 100)], "n7Bake": [(0.72, 100)]}

    def clock(self):
        return self.now

    def sleep(self, s):
        self.now += s

    def get(self, url, body=None):
        self.asked.append(url)
        if url.endswith("/books"):
            other = lambda t: ("n" if t[0] == "y" else "y") + t[1:]
            return [{"asset_id": t, "asks": [{"price": str(p), "size": str(n)} for p, n in self.asks[t]], "bids": [{"price": str(round(1 - p, 4)), "size": str(n)} for p, n in self.asks[other(t)]]}
                    for t in (b["token_id"] for b in body)]
        if url.startswith(TRADES):
            of = [m["clobTokenIds"] for e in self.open + self.over if f"event_id={e['id']}&" in url for m in e["markets"]]
            rows = [x for x in self.trades if x["timestamp"] <= self.now and ("event_id" not in url or any(x["token_id"] in ids for ids in of)) and ("side=BUY" not in url or x["side"] == "BUY")]
            rows.sort(key=lambda x: -x["timestamp"])
            i = int(url.split("cursor=")[1]) if "cursor=" in url else 0
            return {"data": rows[i:i + 1000], "pagination": {"has_more": len(rows) > i + 1000, "next_cursor": str(i + 1000)}}
        if "tag_slug" not in url:
            return [e for e in self.open if f"slug={e['slug']}" in url]
        rows, i = (self.over if "closed=true" in url else self.open) if "tag_slug=netflix" in url else [], int(url.split("after_cursor=")[1]) if "after_cursor=" in url else 0
        assert "/events/keyset?" in url and "offset" not in url  # offsets end at 2,000
        return {"events": rows[i:i + self.page], **({"next_cursor": str(i + self.page)} if len(rows) >= i + self.page else {})}


def book_of(tmp_path, *wallets, n=12, others=()):
    """A record in which these wallets won $30 in every one of ``n`` questions, more or less; the others lost as much."""
    r = Record(tmp_path / "record.db")
    for i in range(n):
        r.add(1000 + i, NOW - DAY, {num(w): [k * (30.0 + i % 3), k * (15.0 + i % 3), k * (9.0 + i % 2)] for k, ws in ((1, wallets), (-1, others)) for w in ws})
    return r


def paper(tmp_path, w, *bots, results=lambda due: {}):
    return ExpertPaper(tmp_path, list(bots), get=w.get, results=results, clock=w.clock, sleep=w.sleep)


def rows_of(tmp_path, kind):
    return [r for r in map(json.loads, open(tmp_path / "telemetry.jsonl")) if r["type"] == kind]


def test_which_questions_are_ours():
    assert kind_of(event()) == "tv" and kind_of(event(tags=("ai", "politics"))) == "rankings" and kind_of(event(tags=("science",))) == "other"
    assert kind_of(event(tags=("netflix", "sports"))) is None and kind_of(event(tags=("crypto",))) is None
    a, b = read_event(event())
    assert (a.name, a.yes, a.no, a.kind, a.fee_rate, a.volume, a.end) == ("Heist", "y7Heist", "n7Heist", "tv", 0.01, 50_000, at("2027-01-05T00:00:00Z")) and b.name == "Bake"
    assert read_event(event(closed=True)) == [] and read_event(event(tags=("nba",))) == [] and at("2026-12-27 15:00:00.5+00") == NOW - 5 * HOUR + 0.5
    assert finished(event(closed=True)) == {"c7Heist": (1.0, 0.01), "c7Bake": (0.0, 0.01)} and finished(event(closed=True, pays=(0.5, 0.5))) == {} == finished(event())


def test_what_a_wallet_made_of_a_question():
    e = event(closed=True)
    rows = [row(ACE, "y7Heist", 0.40, 100, NOW), row(BEE, "y7Heist", 0.42, 10, NOW + 100), row(BEE, "y7Heist", 0.43, 10, NOW + 301), row(BEE, "y7Heist", 0.50, 10, NOW + 302),
            row(SAM, "y7Bake", 0.25, 5, NOW), row(ACE, "y7Bake", 0.20, 50, NOW + 5, "SELL")]
    got = results(read_trades(rows, tokens_of(e)), finished(e))
    fee = lambda p: 0.01 * p * (1 - p)
    ace, bee, sam = (got[num(w)] for w in (ACE, BEE, SAM))
    assert ace[0] == pytest.approx(250 * (0.6 - fee(0.4)) + 250 * (0.2 - fee(0.2)))  # selling at 20c what ends at nothing
    assert ace[1] == pytest.approx(50 * (0.6 - fee(0.4)))  # $20 on the side it bought; the sale doesn't count
    assert ace[2] == pytest.approx(20 / 0.43 * (0.57 - fee(0.43)))  # the first one five minutes later at most 3c dearer, not the one after 100 s
    assert bee[1:] == [None, None] and sam == [pytest.approx(-20 * (0.25 + fee(0.25))), None, None]  # small buys are no signals


def test_the_mark_of_a_wallet(tmp_path):
    assert mark(2, 50, 1300, 1) == 0 and mark(100, 1000, 10_100, 1) == 4 and mark(100, -1000, 10_100, 1) == -2
    assert mark(4, 4, 8, 1e-6) == pytest.approx(2)  # results 2, 0, 0, 2: mean 1, deviation 1
    r = book_of(tmp_path, ACE, n=12, others=[SAM])
    assert r.experts(2, 10) == {num(ACE): (4.0, 12)} and r.experts(2, 13) == {} and r.experts(-2, 0)[num(SAM)] == (-2.0, 12) and len(r.events()) == 12


def test_the_record_grows_by_the_questions_that_ended(tmp_path):
    w = World()
    w.over = [event("last-week", 8, closed=True), event("tiny", 9, closed=True, volume=500), event("a-game", 10, tags=("netflix", "nfl"), closed=True)]
    w.trades = [row(ACE, "y8Heist", 0.5, 100, NOW - 9 * HOUR + i, slug="last-week") for i in range(1500)]  # more than a page
    record(tmp_path, get=w.get, clock=w.clock, sleep=w.sleep)
    r = Record(tmp_path / "record.db")
    n, own = r.db.execute("SELECT n, own FROM wallet WHERE id = ?", (num(ACE),)).fetchone()
    assert r.events() == {8} and n == 1 and own == pytest.approx(1500 * 200 * (0.5 - 0.0025))
    record(tmp_path, get=w.get, clock=w.clock, sleep=w.sleep)  # nothing counts twice
    assert r.db.execute("SELECT n FROM wallet").fetchall() == [(1,)]


def test_a_first_look_at_the_open_questions(tmp_path):
    book_of(tmp_path, ACE, others=[SAM])
    w = World()
    w.trades = [row(ACE, "y7Heist", 0.40, 100, NOW - DAY), row(ACE, "y7Heist", 0.41, 100, NOW - HOUR), row(SAM, "n7Heist", 0.60, 100, NOW - HOUR), row(ACE, "n7Bake", 0.70, 10, NOW - HOUR)]
    record(tmp_path, open_too=True, get=w.get, clock=w.clock, sleep=w.sleep)
    s = Signals(tmp_path / "signals.jsonl")
    assert s.count == 1 and s.of["y7Heist"][0] == Signal(num(ACE), 0.4, 100.0, NOW - DAY, 4.0, 12)  # its first buy of a side, no small ones
    record(tmp_path, open_too=True, get=w.get, clock=w.clock, sleep=w.sleep)
    assert Signals(tmp_path / "signals.jsonl").count == 1


def test_the_feed_gives_every_buy_once():
    w = World()
    w.trades = [row(ACE, "y7Heist", 0.4, ts=NOW - 5000 + i) for i in range(4000)]
    f = Feed(w.get)
    assert [x["timestamp"] for x in f.new()] == [int(NOW - 5000 + i) for i in range(3000, 4000)] and f.new() == []  # a fresh start: one page
    w.trades += [row(BEE, "y7Heist", 0.4, ts=NOW - 1000 + i) for i in range(1500)] + [row(SAM, "y7Heist", 0.4, ts=NOW - 1010)]  # one arrives late
    w.now += 600
    assert [x["proxy_wallet"] for x in f.new()] == [SAM] + [BEE] * 1500 and f.new() == []
    g = Feed(w.get, since=NOW - 3000)
    assert len(g.new()) == 1501 + 2000 + 120 and g.last == NOW + 499


def test_bots_buy_what_an_expert_bought(tmp_path):
    book_of(tmp_path, ACE, BEE, others=[SAM])
    w = World()
    a, late, other = ExpertBot.make("e1"), ExpertBot.make("e2", worse=0.0), ExpertBot.make("e3", kinds="economy")
    p = paper(tmp_path, w, a, late, other)
    w.trades = [row(SAM, "y7Bake", 0.30, ts=NOW + 5), row(ACE, "y7Heist", 0.40, 500, NOW + 5)]
    w.now += 15
    p.look()
    # up to 3c over the expert's 40c: 30 shares at 42c ($12.67 with the fee), nothing of the 45c offer; the one that pays no more than the expert has to wait
    assert set(a.held) == {"y7Heist"} and a.held["y7Heist"].shares == 30 and a.held["y7Heist"].cost == pytest.approx(30 * (0.42 + 0.01 * 0.42 * 0.58), abs=1e-4)
    assert late.held == {} == other.held and a.cash == pytest.approx(1000 - a.held["y7Heist"].cost)
    f = rows_of(tmp_path, "fill")
    assert len(f) == 1 and f[0]["market_info"]["name"] == "Heist" and (f[0]["expert"], f[0]["wallet"], f[0]["skill"], f[0]["experts"]) == (0.4, num(ACE), 4.0, 1)
    w.now += 15
    p.look()
    assert a.held["y7Heist"].shares == 30  # the same offer isn't bought twice
    w.asks["y7Heist"] = [(0.38, 200)]
    w.now += 15
    p.look()
    assert a.held["y7Heist"].cost == pytest.approx(20, abs=0.01) and late.held["y7Heist"].cost == pytest.approx(20, abs=0.01)  # $20 a side
    # a restart: holdings, cash and signals are still there, and the offers taken before are not bought again
    again = paper(tmp_path, w, b := ExpertBot.make("e1", usd=100.0))
    assert b.cash == pytest.approx(a.cash) and b.held["y7Heist"].shares == pytest.approx(a.held["y7Heist"].shares) and again.signals.count == 1 and again.feed.last == NOW + 5
    again.look()
    assert b.held["y7Heist"].cost == pytest.approx(20, abs=0.01)


def test_when_not_to_follow(tmp_path):
    book_of(tmp_path, ACE, BEE)
    s = Signals(tmp_path / "signals.jsonl")
    experts = {num(ACE): (3.0, 12), num(BEE): (2.5, 12), num(SAM): (1.5, 40)}
    s.add([row(ACE, "y7Heist", 0.40, ts=NOW - HOUR), row(SAM, "n7Bake", 0.70, ts=NOW - HOUR)], experts, read_event(event()))
    f = lambda now=NOW, token="y7Heist", **kw: len(ExpertBot.make("e1", **kw).follows(now, token, s))
    assert f() == 1 and f(skill=3.5) == 0 and f(least=20) == 0 and f(window_h=0.5) == 0 and f(NOW + 24 * HOUR) == 0
    assert f(kinds="tv,films") == 1 and f(kinds="world") == 0 and f(due_max_d=9) == 1 and f(due_max_d=7) == 0 and f(volume_max=10_000) == 0 and f(volume_min=100_000) == 0
    assert f(token="n7Bake") == 0 and f(token="n7Bake", skill=1.0) == 1
    s.add([row(BEE, "n7Heist", 0.61, ts=NOW)], experts, read_event(event()))  # an expert on the other side
    assert f() == 0 and f(against=1) == 1 and f(skill=2.8) == 1
    assert Signals(tmp_path / "signals.jsonl", NOW + 5 * DAY).count == 3 and Signals(tmp_path / "signals.jsonl", NOW + 30 * DAY).count == 0  # long over


def test_a_lost_side_is_not_bought(tmp_path):
    book_of(tmp_path, ACE)
    w = World()
    b, any_price = ExpertBot.make("e1"), ExpertBot.make("e2", fallen=1.0)
    p = paper(tmp_path, w, b, any_price)
    w.asks["y7Heist"] = [(0.003, 5000), (0.042, 900)]  # offered for next to nothing: whatever stands behind it is no price to look at
    w.trades = [row(ACE, "y7Heist", 0.18, ts=NOW)]
    p.look()
    assert b.held == {} == any_price.held and rows_of(tmp_path, "fill") == []
    w.asks["y7Heist"] = [(0.07, 900)]  # 11c less than the expert paid: something has happened since
    w.now += 15
    p.look()
    assert b.held == {} and any_price.held["y7Heist"].shares == pytest.approx(200)
    w.asks["y7Heist"] = [(0.09, 900)]
    w.now += 15
    p.look()
    assert b.held["y7Heist"].shares == pytest.approx(200)


def test_crumbs(tmp_path):
    book_of(tmp_path, ACE)
    w = World()
    b = ExpertBot.make("e1", gain=0.1)
    p = paper(tmp_path, w, b)
    w.asks["y7Heist"] = [(0.40, 3), (0.44, 100)]  # three shares within the limit: not worth an order, and nobody was faster either
    w.trades = [row(ACE, "y7Heist", 0.40, ts=NOW)]
    p.look()
    assert b.held == {} and rows_of(tmp_path, "missed") == []
    w.asks["y7Heist"] = [(0.40, 3), (0.42, 20)]
    w.now += 15
    p.look()
    assert b.held["y7Heist"].shares == pytest.approx(23)
    w.asks |= {"n7Heist": [(0.40, 2), (0.45, 10)], "y7Heist": [(0.62, 100)]}  # two shares are bid at 60c, ten at 55c
    w.now += 61
    p.look()
    assert b.held["y7Heist"].shares == pytest.approx(11) and rows_of(tmp_path, "missed") == [] and rows_of(tmp_path, "fill")[-1]["limit"] == 0.55


def test_selling(tmp_path):
    book_of(tmp_path, ACE)
    w, won = World(), {}
    day, up, hold = ExpertBot.make("e1", sell_h=24), ExpertBot.make("e2", gain=0.1), ExpertBot.make("e3")
    p = paper(tmp_path, w, day, up, hold, results=lambda due: {t: won[t] for t in due if t in won})
    w.trades = [row(ACE, "y7Heist", 0.41, ts=NOW)]
    p.look()
    assert all("y7Heist" in b.held for b in (day, up, hold))
    w.asks |= {"n7Heist": [(0.45, 100)], "y7Heist": [(0.57, 100)]}  # 55c bid
    w.now += 2 * HOUR
    p.look()
    assert "y7Heist" in day.held and up.held == {} and up.cash > 1000 + 2 and "y7Heist" in hold.held  # up more than 10c after fees
    w.asks |= {"n7Heist": [(0.55, 100)], "y7Heist": [(0.52, 100)]}  # 45c bid, 7c apart
    w.now += 23 * HOUR
    p.look()
    assert "y7Heist" in day.held
    w.asks["y7Heist"] = [(0.47, 100)]
    w.now += 61
    p.look()
    assert day.held == {} and len(rows_of(tmp_path, "fill")) == 5
    w.trades.append(row(BEE, "y7Heist", 0.46, ts=NOW + HOUR))  # not an expert: nothing new to follow
    w.now += 60
    p.look()
    assert day.held == {} and up.held == {}
    won["y7Heist"] = ["c7Heist", True, 0]
    w.now += HOUR
    p.look()
    assert hold.held == {} and hold.cash == pytest.approx(1000 - 30 * (0.42 + 0.01 * 0.42 * 0.58) + 30, abs=0.01)
    views = [json.loads(x) for x in gzip.open(min(tmp_path.glob("views-*.gz")), "rt")]
    assert views[0]["tops"]["y7Heist"] == [[0.4, 100], [0.42, 30]]


def test_a_bot_s_settings():
    with pytest.raises(ValueError, match="unknown kinds sport"):
        ExpertBot.make("e1", kinds="tv,sport")
    with pytest.raises(ValueError, match="unknown colour"):
        ExpertBot.make("e1", colour="red")
    assert ExpertBot.make("e1", kinds="other,tv", usd="50").p["usd"] == 50.0
    assert Question(**{k: v for k, v in zip(Question.__dataclass_fields__, ("s", "c", "e", "tv", "n", 1.0, "y", "n", 0.01, 5.0))}).volume == 5.0
