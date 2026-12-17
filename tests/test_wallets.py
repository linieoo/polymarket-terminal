import gzip
import time
import json

from polysim.wallets import Api, LiveTrades, history, wallet_of

W1, W2 = "0x" + "a" * 40, "0x" + "B" * 40


class Fake:
    def __init__(self):
        self.calls = []
        self.trades = []

    def __call__(self, url, params=None):
        self.calls.append((url, dict(params or {})))
        path = url.split("/v2", 1)[1]
        if path == "/leaderboard":
            return {"data": [{"rank": 1, "proxyWallet": W1, "pnl": 5}, {"rank": 2, "proxyWallet": W2}],
                    "pagination": {"has_more": False}}
        if path == "/user-stats":
            return {"data": {"trades": 3}}
        if path == "/trades" and "user" in params:
            if params.get("cursor") == "c2":
                return {"data": [{"id": 3}], "pagination": {"has_more": False}}
            return {"data": [{"id": 1}, {"id": 2}], "pagination": {"has_more": True, "next_cursor": "c2"}}
        if path == "/trades":
            return {"data": list(self.trades), "pagination": {"has_more": False}}
        return {"data": [], "pagination": {"has_more": False}}


def read(p):
    with gzip.open(p, "rt") as fh:
        return [json.loads(x) for x in fh]


def test_wallet_of():
    assert wallet_of({"proxyWallet": W2}) == W2.lower() and wallet_of({"user": "x"}) is None


def test_history_pages_and_resumes(tmp_path):
    f = Fake()
    r = history(Api(1000, f), tmp_path, "2026-12-01", boards=["crypto:week:pnl"], top=10)
    assert r["wallets"] == 2 and r["fetched"] == 2
    lines = read(tmp_path / "wallets" / f"{W1}.jsonl.gz")
    trades = [x for x in lines if x["src"] == "trades"]
    assert [row["id"] for x in trades for row in x["data"]] == [1, 2, 3]
    cur = [p for u, p in f.calls if p.get("cursor") == "c2"][0]
    assert cur["user"] == W1 and cur["start"] == 1796083200  # other params repeated with the cursor
    r2 = history(Api(1000, f), tmp_path, "2026-12-01", boards=["crypto:week:pnl"], top=10)
    assert r2["fetched"] == 0


def test_live_writes_each_trade_once(tmp_path):
    f = Fake()
    now = 1797250100.0  # inside the 5m window starting 1797250000... aligned below
    start = int(now // 300) * 300

    def fm(slug, closed=False):
        return {"conditionId": "0xc-" + slug, "slug": slug, "clobTokenIds": "[]", "outcomes": "[]"}

    lt = LiveTrades(Api(1000, f), tmp_path, series=("5m",), fetch_market=fm)
    lt.refresh(now)
    assert f"btc-updown-5m-{start}" in lt.markets and f"btc-updown-5m-{start + 300}" in lt.markets
    assert f"btc-updown-5m-{start + 1200}" not in lt.markets  # opens more than 15 min ahead
    f.trades = [{"proxyWallet": W1, "timestamp": start + 50, "price": 0.6}]
    n1 = lt.poll()
    f.trades.append({"proxyWallet": W2, "timestamp": start + 60, "price": 0.61})
    n2 = lt.poll()
    assert n1 == len(lt.markets) and n2 == len(lt.markets)
    lt._fh.close()
    lines = [x for p in tmp_path.glob("trades-*.jsonl.gz") for x in read(p)]
    rows = [r for x in lines if x["src"] == "trades" and x["slug"] == f"btc-updown-5m-{start}" for r in x["data"]]
    assert [r["proxyWallet"] for r in rows] == [W1, W2]


def test_report(tmp_path):
    from polysim.wallets import report

    d = tmp_path / "wallets"
    d.mkdir()
    s = 1797250200  # a 5m start
    rows = {"positions": [{"slug": f"btc-updown-5m-{s}", "outcome": "Up", "total_pnl": 8.0, "total_cost_usdc": 12},
                          {"slug": f"btc-updown-5m-{s}", "outcome": "Down", "total_pnl": -2.0, "total_cost_usdc": 2},
                          {"slug": f"btc-updown-5m-{s + 300}", "outcome": "Up", "total_pnl": -5.0, "total_cost_usdc": 5},
                          {"slug": "will-x-happen", "outcome": "Yes", "total_pnl": 999}],
            "activity": [{"type": "TRADE", "slug": f"btc-updown-5m-{s}", "timestamp": s + 240, "price": 0.7,
                          "side": "BUY", "usdc_size": 7, "transaction_hash": "t1"},
                         {"type": "TRADE", "slug": f"btc-updown-5m-{s}", "timestamp": s + 280, "price": 0.9,
                          "side": "BUY", "usdc_size": 9, "transaction_hash": "t2"}],
            "trades": [{"slug": f"btc-updown-5m-{s}", "transaction_hash": "t1"}]}
    with gzip.open(d / f"{W1}.jsonl.gz", "wt") as fh:
        fh.write(json.dumps({"src": "user-stats", "data": {"data": {"all_time_pnl": {"realized_pnl": 5}}}}) + "\n")
        for src, r in rows.items():
            fh.write(json.dumps({"src": src, "data": r}) + "\n")
    (r,) = report(tmp_path)
    assert r["5m"]["n"] == 2 and r["5m"]["sum"] == 1.0 and r["5m"]["win"] == 0.5 and r["all_time_pnl"] == 5
    assert r["5m"]["cost"] == 16 and r["5m"]["roi"] == round(1 / 16, 4)
    assert r["trades"]["n"] == 2 and r["trades"]["taker_share"] == 0.5 and r["trades"]["s_left_p10_p50_p90"][1] == 20


def test_report_cash_flow_counts_merges_and_redemptions(tmp_path):
    from polysim.wallets import wallet_report

    s = 1797250200
    sl = f"btc-updown-5m-{s}"
    act = [{"type": "TRADE", "slug": "other", "timestamp": s - 2000, "side": "BUY", "usdc_size": 1},
           {"type": "TRADE", "slug": sl, "timestamp": s + 10, "side": "BUY", "outcome": "Up", "price": .6,
            "size": 10, "usdc_size": 6, "transaction_hash": "a"},
           {"type": "TRADE", "slug": sl, "timestamp": s + 20, "side": "BUY", "outcome": "Down", "price": .38,
            "size": 10, "usdc_size": 3.8, "transaction_hash": "b"},
           {"type": "MERGE", "slug": sl, "timestamp": s + 30, "usdc_size": 10, "transaction_hash": "c"},
           {"type": "TRADE", "slug": "other", "timestamp": s + 9000, "side": "BUY", "usdc_size": 1}]
    p = tmp_path / f"{W1}.jsonl.gz"
    with gzip.open(p, "wt") as fh:
        fh.write(json.dumps({"src": "activity", "data": act}) + "\n")
        fh.write(json.dumps({"src": "activity", "data": act[1:2]}) + "\n")  # a page fetched twice
    r = wallet_report(p)
    assert r["cash_5m"]["n"] == 1 and r["cash_5m"]["sum"] == 0.2 and r["cash_5m"]["spent"] == 9.8
    assert r["activity"]["trades"] == 4 and r["activity"]["types"]["MERGE"] == 1


def test_scan_and_pick_quiet(tmp_path):
    from polysim.wallets import pick_quiet, scan

    f = Fake()
    t0 = 1797250200
    f.trades = [{"proxy_wallet": W1, "timestamp": t0 + 10, "price": 0.5, "size": 100, "side": "BUY"}] + \
        [{"proxy_wallet": W2, "timestamp": t0 + i, "price": 0.5, "size": 10, "side": "BUY"} for i in range(60)]

    def fm(slug, closed=False):
        return {"conditionId": "c-" + slug}

    since = time.strftime("%Y-%m-%dT%H:%M", time.gmtime(t0))
    until = time.strftime("%Y-%m-%dT%H:%M", time.gmtime(t0 + 3600))
    r = scan(Api(1000, f), tmp_path, since, until, series=("5m",), fetch_market=fm)
    assert r["windows"] == 11 and r["wallets"] == 2
    quiet = pick_quiet(tmp_path / "scan" / "scan-wallets.csv", min_windows=5, max_per_hour=100, min_usd=100)
    assert quiet == [W1.lower()]  # W2: 660 trades in one hour


def test_report_flags_sell_only_minters(tmp_path):
    from polysim.wallets import wallet_report

    s = 1797250200
    act = [{"type": "TRADE", "slug": f"btc-updown-5m-{s + 300 * i}", "timestamp": s + 300 * i, "side": "SELL",
            "usdc_size": 5, "transaction_hash": str(i)} for i in range(40)]
    p = tmp_path / f"{W1}.jsonl.gz"
    with gzip.open(p, "wt") as fh:
        fh.write(json.dumps({"src": "activity", "data": act}) + "\n")
    r = wallet_report(p)
    assert r["mints"] and "cash_5m" not in r
