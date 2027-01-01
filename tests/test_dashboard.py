"""polysim-dashboard's P&L tracker on made-up telemetry rows."""

from polysim.dashboard import Tracker, market, merged, refills


def test_tracker_books_one_point_per_settled_window():
    t = Tracker()
    t.row({"type": "fill", "bot_id": "e1", "asset": "U", "side": "BUY", "price_u": 400_000, "size_u": 10_000_000,
           "fee": "0.12", "ts": 1})
    t.row({"type": "settlement", "bot_id": "e1", "market": "m1", "asset": "U", "payout": "10", "ts": 100})
    t.row({"type": "settlement", "bot_id": "e1", "market": "m1", "asset": "D", "payout": "0", "ts": 100})
    t.row({"type": "fill", "bot_id": "e1", "asset": "U2", "side": "BUY", "price_u": 500_000, "size_u": 10_000_000,
           "fee": "0", "ts": 200})
    t.row({"type": "settlement", "bot_id": "e1", "market": "m2", "asset": "U2", "payout": "0", "ts": 300})
    snap = t.snapshot()
    (b,) = snap["bots"]
    assert snap["series"]["e1"] == [(100, 5.88), (300, 0.88)]
    assert b["windows"] == 2 and b["pnl"] == 0.88 and b["max_drawdown"] == 5.0 and b["fills"] == 2


def test_tracker_series_follow_settlement_time_whatever_the_row_order():
    t = Tracker()
    for ts, pay in ((300, "0"), (100, "10")):
        t.row({"type": "fill", "bot_id": "a", "asset": f"U{ts}", "side": "BUY", "price_u": 500_000,
               "size_u": 10_000_000, "fee": "0", "ts": ts - 50})
        t.row({"type": "settlement", "bot_id": "a", "market": f"m{ts}", "asset": f"U{ts}", "payout": pay, "ts": ts})
        t.snapshot()  # a refresh between the two
    assert t.snapshot()["series"]["a"] == [(100, 5.0), (300, 0.0)]


def test_tracker_splits_trading_fees_and_maker_rebate_base():
    t = Tracker()
    t.row({"type": "fill", "bot_id": "m", "asset": "U", "side": "BUY", "liquidity": "maker", "price_u": 600_000,
           "size_u": 10_000_000, "fee": "0", "fee_equivalent": "0.3", "ts": 1})
    t.row({"type": "fill", "bot_id": "m", "asset": "U", "side": "BUY", "liquidity": "taker", "price_u": 500_000,
           "size_u": 10_000_000, "fee": "0.2", "ts": 2})
    t.row({"type": "settlement", "bot_id": "m", "market": "w", "asset": "U", "winner": True, "payout": "20", "ts": 9})
    (b,) = t.snapshot()["bots"]
    assert (b["pnl"], b["trading"], b["fees"], b["rebate_base"]) == (8.8, 9.0, 0.2, 0.3)
    assert (b["maker"], b["taker"], b["capital"]) == (1, 1, 11.2)
    (p,) = t.positions["m"]
    assert p[4:8] == [10.0, 10.0, 20.0, 0.55] and p[10] == 1.0 and p[11:] == [11.2, 9.0, 0.2, 8.8, ""]


def test_thinning_keeps_peaks_and_troughs():
    from polysim.dashboard import thin
    pts = [(i, (i % 97) - (1000 if i == 1234 else 0) + (5000 if i == 777 else 0)) for i in range(5000)]
    t = thin(pts, 500)
    assert len(t) <= 503 and t[0] == pts[0] and t[-1] == pts[-1]
    assert max(y for _, y in t) == 5000 + 777 % 97 and min(y for _, y in t) == (1234 % 97) - 1000
    assert [x for x, _ in t] == sorted(x for x, _ in t)


def test_a_restart_goes_on_where_the_last_dashboard_stopped(tmp_path, monkeypatch):
    import json
    import time

    from polysim.dashboard import Follower, Kept
    names = ("20261218-000000", "20261218-010000")

    def write(run, pay, i):
        (tmp_path / run).mkdir(exist_ok=True)
        rows = [{"type": "bot_run", "bot_id": "a", "ts": 0, "strategy": "S", "params": {}},
                {"type": "features", "bot_id": "a", "ts": 1, "x": "y" * 500},
                {"type": "fill", "bot_id": "a", "asset": f"U{i}", "side": "BUY", "price_u": 500_000,
                 "size_u": 10_000_000, "fee": "0", "ts": 2},
                {"type": "settlement", "bot_id": "a", "market": f"m{i}", "asset": f"U{i}", "payout": pay, "ts": 3}]
        with open(tmp_path / run / "telemetry.jsonl", "a") as fh:
            fh.write("".join(json.dumps(r) + "\n" for r in rows))

    def load():
        f = Follower(tmp_path, None, "2026")
        f.start()
        for _ in range(200):
            if not f.loading:
                break
            time.sleep(0.02)
        [row] = f.data()["bots"]
        for k in f.kept.values():
            k.close()  # as if the process had ended, without a last word
        return row["pnl"], row["windows"]

    write(names[0], "10", 0)
    write(names[1], "0", 0)
    monkeypatch.setattr(Follower, "CHUNK", 800)  # less than a run's rows
    assert load() == (0.0, 2)
    sides, ends = [tmp_path / n / Kept.NAME for n in names], [(tmp_path / n / "telemetry.jsonl").stat().st_size for n in names]
    assert all(x.exists() and "features" not in x.read_text() for x in sides)
    write(names[1], "25", 1)  # the newest run went on while no dashboard was up
    for x in sides:
        with open(x, "ab") as fh:
            fh.write(b'{"type": "settlement", "bot_id": "a", "market": "m9", "asset": "U9", "pay')  # cut off by a crash
    for n, side, end in zip(names, sides, ends):  # what has been read once is not needed any more
        tel = tmp_path / n / "telemetry.jsonl"
        data = tel.read_bytes()
        assert json.loads(side.read_text().splitlines()[0])["dash_src_size"] == end
        tel.write_bytes(b" " * (end - 1) + b"\n" + data[end:])
    assert load() == (20.0, 3)
    write(names[1], "0", 2)
    assert load() == (15.0, 4)
    sides[1].write_text("nonsense")  # an unusable copy: read the telemetry from its start again
    (tmp_path / names[1] / "telemetry.jsonl").write_text("")
    write(names[1], "9", 7)
    assert load() == (9.0, 2) and load() == (9.0, 2)
    # a copy that does not name the corrections yet is from before there were any: nothing is missing in it
    first, *rest = sides[1].read_text().splitlines()
    sides[1].write_text("\n".join([json.dumps(json.loads(first) | {"kinds": Kept(tmp_path, tuple(k for k in Follower.ROWS if k != b'"correction"')).kinds}).ljust(Kept.HEAD - 1), *rest]) + "\n")
    data = (tmp_path / names[1] / "telemetry.jsonl").read_bytes()
    (tmp_path / names[1] / "telemetry.jsonl").write_bytes(b" " * (len(data) - 1) + b"\n")
    assert load() == (9.0, 2)
    # copies as they were made before: good for a finished run they cover to the end, else made anew
    rows = sides[0].read_text().splitlines()[1:]
    for size, new in (((tmp_path / names[0] / "telemetry.jsonl").stat().st_size, False), (5, True)):
        sides[0].write_text("\n".join([json.dumps({"dash_src_size": size}), *rows]) + "\n")
        assert load() == ((9.0, 2) if size > 5 else (4.0, 1)) and ("kinds" in sides[0].read_text()) == new


def test_balance_left_is_the_newest_runs_deposit_plus_its_settled_pnl():
    from polysim.dashboard import Tracker, market, merged
    old, new = Tracker(), Tracker()
    for t in (old, new):
        t.row({"type": "bot_run", "bot_id": "a1", "strategy": "s", "params": {"bankroll": 1000.0}})
    old.windows["a1"].append((1, -900.0))  # the old run's loss does not reduce the new deposit
    new.windows["a1"].append((2, -50.0))
    row = merged([old, new]).snapshot()["bots"][0]
    assert row["pnl"] == -950.0 and row["balance"] == 950.0


def test_a_run_that_goes_on_with_the_balances_is_no_refill():
    from polysim.dashboard import Tracker, refills
    deposits = {"a": (1000.0, 640.0), "b": (1000.0, 1000.0), "c": (6.0, 6.0), "gone": (1000.0, None)}
    old, new = Tracker(), Tracker()
    for bot, (was, now) in deposits.items():
        old.row({"type": "bot_run", "bot_id": bot, "params": {"bankroll": 1000.0}, "deposit": was})
        if now is not None:
            new.row({"type": "bot_run", "bot_id": bot, "params": {"bankroll": 1000.0}, "deposit": now})
    old.windows["a"] += [(1100, -360.0), (2100, -250.0)]  # the second ended after the stop: it went over at what it had cost
    old.windows["b"].append((1100, -300.0))  # this one did get its deposit again
    old.windows["gone"].append((1100, -900.0))
    new.windows["a"].append((2200, 60.0))
    out, broke = refills([(1000, old), (2000, new)])
    assert out == [{"bot": "b", "ts": 2000, "added": 300.0, "balance_before": 700.0}]
    assert sorted((r["bot"], r["from"], r["to"]) for r in broke) == [("c", 1000, 2000), ("c", 2000, None)]  # $6 from the start on
    assert {r["bot"]: r["balance"] for r in new.snapshot()["bots"]} == {"a": 700.0, "b": 1000.0, "c": 6.0}


def test_refills_and_out_of_balance_stretches_come_from_full_windows():
    from polysim.dashboard import Tracker, refills
    runs = []
    for start, losses in ((1000, [-60.0, -40.0, -30.0]), (2000, [-10.0]), (3000, [-500.0, -490.0]), (4000, [])):
        t = Tracker()
        t.row({"type": "bot_run", "bot_id": "a1", "strategy": "s", "params": {"bankroll": 1000.0}})
        for k, x in enumerate(losses):
            t.windows["a1"].append((start + 10 * (k + 1), x))
        runs.append((start, t))
    out, broke = refills(runs)
    assert out == [{"bot": "a1", "ts": 2000, "added": 130.0, "balance_before": 870.0},  # -130 in run 1
                   {"bot": "a1", "ts": 4000, "added": 990.0, "balance_before": 10.0}]  # run 2's -10 is no refill
    assert broke == [{"bot": "a1", "from": 3020, "to": 4000}]  # $10 left: under one order until the restart
    t = Tracker()  # $245 left is nothing for a bot that buys for $250
    for b, usd in (("h2", 50.0), ("h2b", 250.0)):
        t.row({"type": "bot_run", "bot_id": b, "params": {"bankroll": 1000.0, "usd": usd}})
        t.windows[b].append((1010, -755.0))
    assert refills([(1000, t)])[1] == [{"bot": "h2b", "from": 1010, "to": None}]
    assert {r["bot"]: (r["balance"], r["order"]) for r in t.snapshot()["bots"]} == {"h2": (245.0, 50.0), "h2b": (245.0, 250.0)}


def test_the_least_a_bot_needs_to_go_on():
    from polysim.dashboard import order_usd
    need = lambda **p: order_usd({"params": p})
    assert need(usd=250.0) == 250 and need(max_order_usd=40.0) == 40 and order_usd(None) == 25
    assert need(usd=250.0, bet_kelly=0.25) == 60 and need(usd=5.0, grow=1, bankroll=1000.0) == 500
    assert need(usd=250.0, bet_kelly=0.25, min_order=1) == need(usd=4.0, grow=1, bankroll=20.0, min_order=1) == 2.5


def test_clip_keeps_the_range_and_the_value_at_its_left_edge():
    from polysim.dashboard import clip
    pts = [(10, 1.0), (20, 2.0), (30, 3.0), (40, 4.0)]
    assert clip(pts, 25, 35) == [(20, 2.0), (30, 3.0)]
    assert clip(pts, 5, 15) == [(10, 1.0)]
    assert clip(pts, None, None) is pts


def test_a_secret_link_opens_the_page_without_a_login(tmp_path):
    import http.client, threading
    from http.server import ThreadingHTTPServer
    from polysim.dashboard import Follower, make_handler

    def get(srv, path):
        c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1])
        c.request("GET", path)
        r = c.getresponse()
        return r.status, r.getheader("Location"), r.read()

    paper = Follower(tmp_path, None, "2000")
    for key in ("k3y-abc", ""):
        srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(paper, "friend", "s3cret", key))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            opened = 200 if key else 401
            assert get(srv, "/k3y-abc")[:2] == ((302, "/k3y-abc/") if key else (401, None))
            for path in ("/k3y-abc/", "/k3y-abc/data", "/k3y-abc/data?last=3600000", "/k3y-abc/trades?bot=a1", "/k3y-abc/health"):
                assert get(srv, path)[0] == opened, path
            assert not key or b"<html" in get(srv, "/k3y-abc/")[2] and b'"bots"' in get(srv, "/k3y-abc/data")[2]
            for path in ("/", "/data", "//", "//data", "/k3y-ab/", "/k3y-abcd/data", "/K3Y-ABC/", "/?k3y-abc/", "/x/k3y-abc/", "/trades?bot=k3y-abc/"):
                assert get(srv, path)[0] == 401, path  # the short address still wants the login
        finally:
            srv.shutdown()


def test_the_page_is_told_whether_anybody_can_trade(tmp_path):
    import threading, urllib.request
    from http.server import ThreadingHTTPServer
    from polysim.dashboard import Follower, make_handler
    said = tmp_path / "exchange.json"
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(Follower(tmp_path, None, "2000"), exchange=str(said)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    get = lambda: urllib.request.urlopen(f"http://127.0.0.1:{srv.server_address[1]}/exchange").read()
    try:
        assert get() == b"{}"  # no recorder here
        said.write_text('{"ts":1,"why":"exchange_stopped","stops":[[1,2,"work"]]}')
        assert get() == said.read_bytes()
    finally:
        srv.shutdown()


def test_dashboard_asks_for_a_login_when_one_is_set(tmp_path):
    import base64, threading, urllib.request, urllib.error
    import pytest
    from http.server import ThreadingHTTPServer
    from polysim.dashboard import Follower, make_handler
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(Follower(tmp_path, None, "2000"), "friend", "s3cret"))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        for path in ("/", "/data", "/trades?bot=a1"):
            with pytest.raises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(url + path)
            assert e.value.code == 401
        bad = urllib.request.Request(url + "/", headers={"Authorization": "Basic " + base64.b64encode(b"friend:nope").decode()})
        with pytest.raises(urllib.error.HTTPError):
            urllib.request.urlopen(bad)
        ok = urllib.request.Request(url + "/", headers={"Authorization": "Basic " + base64.b64encode(b"friend:s3cret").decode()})
        assert urllib.request.urlopen(ok).status == 200
    finally:
        srv.shutdown()


def test_lag_rows_are_read_once_and_long_ranges_keep_their_worst(tmp_path):
    import json

    from polysim.dashboard import HealthLog
    log = HealthLog(tmp_path, "20261221-1")
    get = lambda *a, **k: json.loads(log.json(*a, **k))
    row = lambda ts, own=1.0: {"ts": ts, "own_ms": [1, own, 3], "feed_ms": [1, None, None], "stall_ms": 5, "bots": {"a": 0.5, "b": 0.25}}

    def write(run, rows):
        (tmp_path / run).mkdir(exist_ok=True)
        with open(tmp_path / run / "health.jsonl", "a") as fh:
            fh.write("".join(json.dumps(r) + "\n" for r in rows))

    write("20261220-100000", [row(1)])  # before the first run the page shows
    write("20261221-100000", [row(1000), row(2000)])
    write("20261221-110000", [row(3000)])
    *rows, bots = get(1500, 3500)
    assert [r["ts"] for r in rows] == [2000, 3000] and "bots" not in rows[0]
    assert bots == {"type": "bots", "cpu": {"a": 1.5, "b": 0.75}}  # the ten minutes that hold the range
    write("20261221-110000", [row(4000), {"type": "spike", "start": 3500, "end": 3900}])
    with open(tmp_path / "20261221-110000" / "health.jsonl", "a") as fh:
        fh.write('{"ts": 5000, "own')  # a row that is still being written
    assert [r.get("type") for r in get(3600, 3700)] == ["spike", "bots"]
    assert [r.get("ts") for r in get(0, 10**9)[:4]] == [1000, 2000, 3000, 4000]
    write("20261221-120000", [row(10_000 + i, 900.0 if i == 777 else 1.0) for i in range(2000)])
    rows = [r for r in get(10_000, 12_000, 100) if "ts" in r]
    assert len(rows) == 100 and 10_777 in [r["ts"] for r in rows] and rows[-1]["ts"] == 11_999


def test_the_kind_of_market_comes_from_the_settings():
    slow = lambda **p: {"strategy": "V-slow-value", "params": p}
    assert market({"strategy": "A1-twap-taker", "params": {"series": "5m"}}) == "5 min"
    assert market({"strategy": "C3-chain-arb", "params": {"series": "5m,15m"}}) == "5 + 15 min"
    assert market({"strategy": "L1-lock-taker", "params": {"series": "1h,4h"}}) == market(slow(kinds="strikes")) == "hourly"
    assert market(slow(kinds="noon", max_hours=3.0)) == "daily" and market(slow(kinds="noon", max_hours=168.0)) == "days ahead"
    assert market(slow(kinds="noon,hit", max_hours=72)) == "days ahead" and market(slow(kinds="noon,1h", max_hours=12)) == "mixed"
    assert market({"strategy": "T-tweets", "params": {"who": "elon"}}) == "tweets" and market({"strategy": "W-weather", "params": {"kinds": "low"}}) == "weather"
    assert market({"strategy": "Q-twins", "params": {"kinds": "rain"}}) == "small questions"
    assert market({"strategy": "E-experts", "params": {"kinds": "world"}}) == "experts"
    assert market({"strategy": "R-rewards", "params": {}}) == "rewards" and market(None) == market({}) == "other"


def test_only_bots_with_new_rows_are_put_together_again_and_nothing_else_changes(tmp_path):
    """The page's answer after every batch of rows is what a dashboard that has just started would say, and what comes
    out when nothing is kept from one answer to the next."""
    import json
    import random

    from polysim.dashboard import Follower
    rng, ts = random.Random(5), 1_797_000_000_000
    paper, slow, held = tmp_path / "paper", tmp_path / "slow", {}
    slow.mkdir()

    def batch(path, bots, n, seller=False):
        nonlocal ts
        with open(path / "telemetry.jsonl", "a") as fh:
            for i in range(n):
                ts += 1000
                bot, asset = rng.choice(bots), f"{path.name}-{rng.randrange(12)}"
                kind = rng.choice(["fill", "fill", "settlement", "mark", "open_value" if seller else "settlement"])
                r = {"type": kind, "bot_id": bot, "asset": asset, "ts": ts}
                if kind in ("fill", "mark"):
                    sell = seller and held.get((bot, asset), 0) > 0 and rng.random() < 0.5
                    if kind == "fill":
                        held[bot, asset] = held.get((bot, asset), 0) + (-1 if sell else 1)
                    r |= {"side": "SELL" if sell else "BUY", "price_u": rng.randrange(50_000, 950_000),
                          "size_u": 20_000_000, "fee": "0.1", "liquidity": rng.choice(["taker", "maker"]), "worth": [0.5, 0.5, None, 0.4]}
                elif kind == "settlement":
                    held.pop((bot, asset), None)
                    r |= {"market": "of " + asset, "winner": rng.random() < 0.5, "payout": "20"}
                else:
                    r |= {"value": rng.random() * 50, "cost": 20.0, "cash": 950.0}
                fh.write(json.dumps(r) + "\n")

    def start(path, bots):
        path.mkdir(parents=True, exist_ok=True)
        with open(path / "telemetry.jsonl", "a") as fh:
            fh.writelines(json.dumps({"type": "bot_run", "bot_id": b, "ts": ts, "start": ts, "params": {"bankroll": 1000, "series": "5m"}}) + "\n" for b in bots)

    def read(f):
        for run in f._runs():
            f._read(run)
        f._read(str(slow))
        f._settle_late()  # markets that were open at a restart end somewhere in the next run
        return f

    def plain(f):
        m = merged(list(f.trackers.values()), list(f.steady.values()))
        return json.loads(json.dumps(m.snapshot(500)))

    order = lambda d: d | {k: sorted(map(json.dumps, d[k])) for k in ("refills", "broke")} | {"updated": None}
    late = lambda assets: {a: ["of " + a, len(a) % 2 == 0, 1_797_000_000_000 + 25_000 * int(a.split("-")[1])] for a in assets}
    new = lambda: Follower(paper, None, "2026", late, [slow])
    follower = new()
    start(slow, ["v1", "v2"])
    for run in ("20261221-000000", "20261221-060000", "20261222-000000"):
        start(paper / run, ["a", "b", "c"] if run < "20261222" else ["a", "c"])
        for _ in range(4):
            batch(paper / run, ["a", "b", "c"] if run < "20261222" else ["a", "c"], 40)
            batch(slow, ["v1", "v2"], 30, seller=True)
            now, fresh = order(read(follower).data()), order(read(new()).data())
            assert now == fresh and {b["bot"] for b in now["bots"]} >= {"a", "b", "c", "v1", "v2"}
            assert plain(follower) == {k: now[k] for k in ("bots", "series", "trades", "total")}
        part, fresh = (order(json.loads(f.data_json(ts - 100_000, ts))) for f in (follower, read(new())))
        assert part == fresh and part["bots"] == now["bots"] and part["from"] == ts - 100_000


def test_trades_open_at_a_restart_are_booked_with_the_official_result(tmp_path):
    import json
    import time

    from polysim.dashboard import Follower
    fill = {"type": "fill", "bot_id": "a", "side": "BUY", "price_u": 500_000, "size_u": 10_000_000, "fee": "0.1"}
    for run, asset, ts in (("20261218-000000", "U", 2), ("20261218-000000", "L", 3), ("20261218-010000", "N", 9)):
        (tmp_path / run).mkdir(exist_ok=True)
        with open(tmp_path / run / "telemetry.jsonl", "a") as fh:
            fh.write(json.dumps({**fill, "asset": asset, "ts": ts}) + "\n")
    asked = []

    def results(assets):
        asked.append(assets)
        return {"U": ["m1", True, 5], "L": ["m2", False, 6]}

    def load():
        f = Follower(tmp_path, None, "2026", results)
        f.start()
        for _ in range(100):
            if not f.loading and f.data()["bots"][0]["windows"]:
                break
            time.sleep(0.02)
        return f.data()

    snap = load()
    (b,) = snap["bots"]
    assert snap["series"]["a"] == [[5, 4.9], [6, -0.2]] and b["windows"] == 2 and b["pnl"] == -0.2
    assert b["open_cost"] == 5.1  # the running run's position stays open
    assert load()["series"] == snap["series"] and asked == [["L", "U"]]  # known results are kept on disk


def test_official_results_name_the_winner_and_skip_what_is_not_resolved():
    from polysim.official import fetch_results
    seen = []

    def get(url):
        seen.append(url)
        if len(seen) == 2:
            raise OSError("down")
        return [{"conditionId": "0x1", "clobTokenIds": '["1", "2"]', "outcomePrices": '["0", "1"]',
                 "closedTime": "2026-12-18 21:05:41+00"},
                {"conditionId": "0x2", "clobTokenIds": '["3", "4"]', "outcomePrices": '["0.5", "0.5"]'}]

    out = fetch_results([str(i) for i in range(1, 30)], get=get)
    assert out == {"1": ["0x1", False, 1797627941000], "2": ["0x1", True, 1797627941000]}
    assert len(seen) == 2 and seen[0].count("clob_token_ids=") == 20 and "closed=true" in seen[0]


def test_a_steady_service_keeps_its_open_positions_next_to_the_newest_run(tmp_path):
    import json
    import time

    from polysim.dashboard import Follower, Kept
    run, slow = tmp_path / "paper" / "20261222-000000", tmp_path / "slow"
    fill = {"type": "fill", "side": "BUY", "price_u": 800_000, "size_u": 25_000_000, "fee": "0.04"}
    rows = {run: [{"type": "bot_run", "bot_id": "a", "ts": 1, "params": {"bankroll": 1000}},
                  {**fill, "bot_id": "a", "asset": "U", "ts": 2}],
            slow: [{"type": "bot_run", "bot_id": "old", "ts": 1, "start": 1, "params": {"bankroll": 1000}},
                   {"type": "bot_run", "bot_id": "v1", "ts": 1, "start": 1, "params": {"bankroll": 1000}},
                   {**fill, "bot_id": "v1", "asset": "X", "ts": 2}, {**fill, "bot_id": "v1", "asset": "Y", "ts": 3},
                   {"type": "bot_run", "bot_id": "v1", "ts": 4, "start": 5000, "params": {"bankroll": 1000}},  # restarted without "old"
                   {"type": "settlement", "bot_id": "v1", "market": "m", "asset": "X", "payout": "25", "winner": True, "ts": 5},
                   {"type": "open_value", "bot_id": "v1", "value": 21.0, "cost": 20.04, "cash": 984.92, "ts": 6}]}
    for d, rs in rows.items():
        d.mkdir(parents=True)
        (d / "telemetry.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rs))
    f = Follower(tmp_path / "paper", None, "2026", steady=[slow, tmp_path / "missing"])
    f.start()
    for _ in range(100):
        if not f.loading:
            break
        time.sleep(0.02)
    d = f.data()
    bots = {b["bot"]: b for b in d["bots"]}
    assert d["running"] == ["a", "v1"] and set(bots) == {"a", "old", "v1"}
    assert [bots["v1"][k] for k in ("pnl", "unrealized", "total", "open_worth", "open_cost")] == [4.96, 0.96, 5.92, 21.0, 20.04]
    assert bots["v1"]["balance"] == 984.92 and bots["a"]["open_cost"] == 20.04
    assert bots["a"]["unrealized"] is None and bots["a"]["total"] == bots["a"]["pnl"] == 0.0  # a fast bot does not say what its open trade is worth
    assert (slow / Kept.NAME).exists()  # a restart goes on from there


def test_a_slow_bots_position_is_finished_when_all_of_it_is_sold():
    """polysim-slow writes no settlement for what it sold before the market's end."""
    row = {"type": "fill", "bot_id": "v1", "asset": "Y", "market": "m", "slug": "btc-above", "liquidity": "taker", "market_info": {"end": 9}}
    buy = {**row, "side": "BUY", "price_u": 500_000, "size_u": 20_000_000, "fee": "0.05", "ts": 1}
    sales = [{**row, "side": "SELL", "price_u": 600_000, "size_u": 15_000_000, "fee": "0.04", "ts": 2},
             {**row, "side": "SELL", "price_u": 560_000, "size_u": 5_000_000, "fee": "0.01", "ts": 3}]
    t = Tracker(slow=True)
    t.row({"type": "bot_run", "bot_id": "v1", "params": {"bankroll": 1000}})
    for r in (buy, sales[0]):
        t.row(r)
    snap = t.snapshot()
    (b,) = snap["bots"]
    assert (b["pnl"], b["windows"], b["open_cost"], b["open_n"], b["open_ends"], b["slow"]) == (0.0, 0, 1.09, 1, [9000], True)
    assert [x[:4] for x in snap["trades"]["v1"]] == [[1, 0.0, None, "BUY"], [2, 0.0, None, "SELL"]]
    t.row(sales[1])
    snap = t.snapshot()
    (b,) = snap["bots"]
    assert (b["pnl"], b["windows"], b["open_cost"], b["balance"], b["fees"], b["open_n"]) == (1.7, 1, 0.0, 1001.7, 0.1, 0)
    # one point, when it was finished: bought at 50c, sold at 59c on average, opened at 1
    assert snap["series"]["v1"] == [(3, 1.7)] and snap["trades"]["v1"] == [[3, 1.7, 1.7, "SOLD", 0.5, 20.0, True, 0.59, 1]]
    assert t.positions["v1"][0][2:4] == ["btc-above", True] and t.positions["v1"][0][-2] == 1.7
    t.row({**buy, "ts": 4})  # bought again and held to the end
    t.row({"type": "settlement", "bot_id": "v1", "asset": "Y", "market": "m", "payout": "0", "winner": False, "ts": 9})
    snap = t.snapshot()
    (b,) = snap["bots"]
    assert (b["pnl"], b["windows"], b["open_cost"], b["balance"]) == (-8.35, 2, 0.0, 991.65)
    assert snap["trades"]["v1"][1] == [9, -8.35, -10.05, "ENDED", 0.5, 20.0, False, 0.0, 4]


def test_the_whole_profit_is_what_the_bot_has_and_holds_less_its_deposit():
    """Realized is what finished positions made, unrealized what the open ones have made so far, also what was already
    sold of them; the two always add up to the total, and the total's line ends at the total."""
    t = Tracker(slow=True)
    fill = {"type": "fill", "bot_id": "v1", "market": "m", "liquidity": "taker", "fee": "0"}
    buy, sell = ({**fill, "side": side, "price_u": px, "size_u": sh} for side, px, sh in (("BUY", 500_000, 20_000_000), ("SELL", 800_000, 10_000_000)))

    def now():
        snap = t.snapshot()
        (b,) = snap["bots"]
        assert merged([], [t]).snapshot()["total"] == snap["total"] and round(b["pnl"] + b["unrealized"], 2) == b["total"] == snap["total"]["v1"][-1][1]
        return b["pnl"], b["unrealized"], b["total"], b["open_worth"], snap["total"]["v1"]

    t.row({"type": "bot_run", "bot_id": "v1", "params": {"bankroll": 1000}})
    t.row({**buy, "asset": "A", "ts": 1})
    t.row({**buy, "asset": "B", "ts": 1})
    t.row({"type": "open_value", "bot_id": "v1", "value": 26.0, "cost": 20.0, "cash": 980.0, "ts": 5})
    assert now() == (0.0, 6.0, 6.0, 26.0, [(5, 6.0)])
    t.row({**sell, "asset": "A", "ts": 6})  # half of A: not finished, but its $3 are in the total
    t.row({"type": "open_value", "bot_id": "v1", "value": 18.0, "cost": 15.0, "cash": 988.0, "ts": 7})
    assert now() == (0.0, 6.0, 6.0, 18.0, [(5, 6.0), (7, 6.0)])
    t.row({**sell, "asset": "A", "ts": 8})  # all of A: finished; the bot looks at its open shares again in ten minutes
    assert now() == (6.0, 0.0, 6.0, 10.0, [(5, 6.0), (7, 6.0), (8, 6.0)])
    t.row({"type": "reward", "bot_id": "v1", "usd": 2.0, "ts": 9})  # a reward is money at once
    assert now()[:3] == (8.0, 0.0, 8.0)
    t.row({"type": "settlement", "bot_id": "v1", "asset": "B", "market": "m", "payout": "0", "winner": False, "ts": 10})  # nothing open any more
    assert now() == (-2.0, 0.0, -2.0, None, [(5, 6.0), (7, 6.0), (10, -2.0)])


def test_the_page_gets_one_answer_for_the_last_hours_and_the_open_positions_first(tmp_path):
    import json
    import threading
    import time
    import urllib.request
    from http.server import ThreadingHTTPServer

    from polysim.dashboard import Follower, make_handler
    now, slow = int(time.time() * 1000), tmp_path / "slow"
    slow.mkdir()
    (tmp_path / "paper").mkdir()
    info = {"yes": "Y", "no": "N", "end": now / 1000 + 3600}
    fill = {"type": "fill", "bot_id": "v1", "slug": "btc-above", "market_info": info, "price_u": 400_000, "size_u": 10_000_000, "fee": "0.1", "liquidity": "taker"}
    rows = [{"type": "bot_run", "bot_id": "v1", "start": 1, "params": {"bankroll": 1000}},
            {**fill, "asset": "Y", "side": "BUY", "ts": now - 7_200_000}, {**fill, "asset": "Y", "side": "SELL", "price_u": 500_000, "ts": now - 60_000},
            {**fill, "asset": "N", "side": "BUY", "ts": now - 30_000}]
    (slow / "telemetry.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    f = Follower(tmp_path / "paper", None, "2026", steady=[slow])
    f._read(str(slow))
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(f))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    get = lambda path: urllib.request.urlopen(f"http://127.0.0.1:{srv.server_address[1]}/{path}").read()
    try:
        d, everything = json.loads(get("data?last=3600000")), json.loads(get("data"))
        assert d["to"] - d["from"] == 3_600_000 and 0 <= d["to"] - now < 60_000
        assert d["bots"] == everything["bots"] and d["series"]["v1"] == [[now - 60_000, 0.8]] and "from" not in everything
        still, done = json.loads(get("trades?bot=v1"))
        assert still == [now - 30_000, None, "btc-above", None, 0, 10.0, 10.0, 0.4, 0, None, None, 4.1, None, 0.1, None, "No"]
        assert done[2:4] == ["btc-above", True] and done[-2:] == [0.8, "Yes"]
        assert b'id="board"' in get("")
    finally:
        srv.shutdown()


def test_what_a_stopped_slow_bot_still_held_is_booked_with_the_official_result():
    t = Tracker(slow=True)
    fill = {"type": "fill", "market": "m", "liquidity": "taker", "fee": "0", "side": "BUY", "price_u": 400_000, "size_u": 10_000_000}
    # "old" is not there any more after the restart; "newer" started with "new", its row was written a little later
    for bot, start in (("old", 100), ("new", 100), ("new", 9000), ("newer", 9003)):
        t.row({"type": "bot_run", "bot_id": bot, "start": start, "params": {"bankroll": 1000}})
    assert t.started() == {"new", "newer"}
    t.row({**fill, "bot_id": "old", "asset": "A", "ts": 1})
    t.row({**fill, "bot_id": "new", "asset": "A", "ts": 1})
    assert t.orphans() == {("old", "A")}
    assert t.settle_late({"A": ["m", True, 50]}) == 1 and not t.orphans()
    assert {b["bot"]: (b["pnl"], b["open_n"]) for b in t.snapshot()["bots"]} == {"old": (6.0, 0), "new": (0.0, 1), "newer": (0, 0)}


def test_rewards_are_part_of_the_profit_but_not_of_the_trading():
    t = Tracker(slow=True)
    t.row({"type": "bot_run", "bot_id": "r1", "strategy": "R-rewards", "params": {"bankroll": 1000}, "start": 1})
    t.row({"type": "fill", "bot_id": "r1", "asset": "Y", "side": "BUY", "liquidity": "maker", "price_u": 480_000, "size_u": 50_000_000, "fee": "0", "ts": 10})
    t.row({"type": "reward", "bot_id": "r1", "usd": 3.0, "ts": 20})
    t.row({"type": "fill", "bot_id": "r1", "asset": "Y", "side": "SELL", "liquidity": "maker", "price_u": 460_000, "size_u": 50_000_000, "fee": "0", "ts": 30})
    t.row({"type": "reward", "bot_id": "r1", "usd": 0.5, "ts": 40})
    m = merged([Tracker()], [t])
    snap = m.snapshot()
    (b,) = snap["bots"]
    assert (b["pnl"], b["trading"], b["rewards"], b["balance"]) == (2.5, -1.0, 3.5, 1002.5)
    assert (b["windows"], b["win_rate"], b["max_drawdown"]) == (1, 0, 1.0)
    assert snap["series"]["r1"] == [(20, 3.0), (30, 2.0), (40, 2.5)]
    assert [(p[0], p[1], p[3]) for p in snap["trades"]["r1"]] == [(20, 3.0, "REWARD"), (30, 2.0, "SOLD"), (40, 2.5, "REWARD")]


def test_a_correction_changes_the_profit_from_then_on_and_is_marked():
    """31 December 2026: bots had "bought" while nobody could trade on Polymarket."""
    bought = lambda ts, asset: {"type": "fill", "bot_id": "h9", "asset": asset, "side": "BUY", "price_u": 500_000, "size_u": 80_000_000, "fee": "0", "ts": ts}
    won = lambda ts, asset: {"type": "settlement", "bot_id": "h9", "market": asset, "asset": asset, "winner": True, "payout": "80", "ts": ts}
    old, new = Tracker(), Tracker()
    for r in ({"type": "bot_run", "bot_id": "h9", "params": {}, "deposit": 1000.0, "ts": 1, "start": 1}, bought(10, "a"), won(20, "a"),
              {"type": "correction", "bot_id": "h9", "usd": -40.0, "why": "nobody could trade", "ts": 30}):
        old.row(r)
    new.row({"type": "bot_run", "bot_id": "h9", "params": {}, "deposit": 1000.0, "ts": 40, "start": 40})
    assert refills([(1, old), (40, new)]) == ([], [])
    m = merged([old, new])
    snap = m.snapshot()
    (b,) = snap["bots"]
    assert (b["pnl"], b["windows"], b["win_rate"], b["worst"], b["balance"], b["rewards"]) == (0.0, 1, 1.0, 40.0, 1000.0, None)
    assert snap["series"]["h9"] == [(20, 40.0), (30, 0.0)] and m.fixes["h9"] == [(30, -40.0, "nobody could trade")]
    assert snap["trades"]["h9"][-1] == [30, 0.0, -40.0, "FIX", None, 0.0, False, "nobody could trade"]
    slow = Tracker(slow=True)
    for r in ({"type": "bot_run", "bot_id": "h9", "params": {"bankroll": 1000.0}, "ts": 1, "start": 1}, bought(10, "a"), won(20, "a"), bought(25, "b"),
              {"type": "open_value", "bot_id": "h9", "cash": 1000.0, "value": 40.0, "ts": 28},
              {"type": "correction", "bot_id": "h9", "usd": -40.0, "why": "nobody could trade", "ts": 30}):
        slow.row(r)
    (b,) = merged([Tracker()], [slow]).snapshot()["bots"]
    assert (b["pnl"], b["total"], b["balance"]) == (0.0, 0.0, 960.0)


def test_a_bot_without_rewards_shows_none():
    t = Tracker()
    t.row({"type": "bot_run", "bot_id": "a1", "params": {}, "start": 1})
    assert t.snapshot()["bots"][0]["rewards"] is None


def test_the_last_trade_is_named_whatever_run_it_was_in():
    old, new = Tracker(), Tracker()
    old.row({"type": "fill", "ts": 5000, "bot_id": "a1", "asset": "x", "side": "BUY", "price_u": 500_000, "size_u": 10_000_000})
    old.row({"type": "fill", "ts": 4000, "bot_id": "a1", "asset": "y", "side": "BUY", "price_u": 500_000, "size_u": 10_000_000})  # rows can come out of order
    for t in (old, new):
        t.row({"type": "bot_run", "ts": 9000, "bot_id": "a1"})
        t.row({"type": "bot_run", "ts": 9000, "bot_id": "a2"})
    rows = {r["bot"]: r["last_fill"] for r in merged([old, new]).snapshot()["bots"]}
    assert rows == {"a1": 5000, "a2": None}


def test_the_last_crumb_of_a_sold_position_is_money_and_nothing_else():
    """r16 on 25 December 2026: 0.01 of a share was left of a position that counted as sold, and was sold an hour later."""
    fill = {"type": "fill", "bot_id": "r1", "asset": "Y", "market": "m", "liquidity": "maker", "price_u": 500_000, "fee": "0"}
    t = Tracker(slow=True)
    t.row({"type": "bot_run", "bot_id": "r1", "params": {"bankroll": 1000}})
    for ts, side, size in ((1, "BUY", 25_000_000), (2, "SELL", 24_990_001), (3, "SELL", 9_999)):
        t.row({**fill, "side": side, "size_u": size, "ts": ts})
    assert len(t.trades["r1"]) == len(t.positions["r1"]) == 1 and not t.open_fills
    assert abs(sum(usd for _, usd in t.windows["r1"])) < 1e-9  # bought and sold at the same price, to the last crumb


def test_one_odd_row_does_not_stop_the_reader(tmp_path, monkeypatch, caplog):
    import json

    from polysim.dashboard import Follower
    slow, other = tmp_path / "slow", tmp_path / "other"
    fill = {"type": "fill", "side": "BUY", "price_u": 500_000, "size_u": 20_000_000, "fee": "0", "liquidity": "taker"}
    for d in (slow, other):
        d.mkdir()
        rows = [{"type": "bot_run", "bot_id": d.name, "start": 1, "params": {"bankroll": 1000}, "ts": 1}, *({**fill, "bot_id": d.name, "asset": a, "ts": i} for i, a in enumerate("ABC", 2))]
        (d / "telemetry.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (tmp_path / "paper").mkdir()
    row = Tracker.row

    def odd(self, r):
        if r.get("asset") == "B":
            raise ZeroDivisionError("a row nobody has thought of")
        row(self, r)

    monkeypatch.setattr(Tracker, "row", odd)
    f = Follower(tmp_path / "paper", None, "2026", steady=[slow, other])
    f._look(set())
    assert not f.loading and {b["bot"]: b["fills"] for b in f.data()["bots"]} == {"slow": 2, "other": 2}
    assert f.odd == 2 and "a row nobody has thought of" in caplog.text
    monkeypatch.setattr(Follower, "_read", lambda self, run: 1 / 0 if run == str(slow) else None)  # a whole file that can't be read
    f._look(set())
    assert f.odd == 3 and f.updated > 0


def test_the_page_is_told_which_service_has_gone_silent(tmp_path):
    import json
    import threading
    import time
    import urllib.request
    from http.server import ThreadingHTTPServer

    from polysim.dashboard import Follower, make_handler
    now, folders = time.time(), {}
    for name, age_s in (("paper-slow", 60), ("paper-rewards", 7200), ("paper-gone", 9 * 86400)):
        folders[name] = tmp_path / name
        folders[name].mkdir()
        rows = [{"type": "bot_run", "bot_id": name, "start": 1, "params": {"bankroll": 1000}, "ts": 1},
                {"type": "open_value", "bot_id": name, "value": 0.0, "cost": 0.0, "cash": 1000.0, "ts": int((now - age_s) * 1000)}]
        (folders[name] / "telemetry.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (tmp_path / "paper").mkdir()
    f = Follower(tmp_path / "paper", None, "2026", steady=[*folders.values()])
    assert f.silent() == []  # nothing is read yet
    f._look(set())
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(f))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        told = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{srv.server_address[1]}/data").headers["X-Silent"])
        assert told == [["paper-rewards", int((now - 7200) * 1000)]]
    finally:
        srv.shutdown()
