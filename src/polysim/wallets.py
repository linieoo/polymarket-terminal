"""Other wallets' trading on Polymarket, from the public Data API v2 (no key).
See docs/tracking-bots.md for the endpoints and what they leave out.

    polysim-wallets leaderboard --out data/wallets                 # who ranks where now
    polysim-wallets history --out data/wallets --since 2026-12-01  # top wallets' trades, activity, positions
    polysim-wallets live --out data/wallets/live                   # every trade in the current BTC windows

``history`` picks wallets from the leaderboards (``--boards``, top ``--top``
of each) plus any ``--wallet``, then saves per wallet its ``user-stats``,
``trades``, ``activity`` and ``positions`` since ``--since`` (cursor pages).
Wallets already saved under ``--out`` are skipped, so a stopped run resumes.

``live`` polls ``v2/trades?condition=`` for the BTC Up/Down windows that are
open or about to open (trading starts ~13 min before a window) every
``--every`` seconds and writes each trade once, stamped with our receive
time, so it lines up with our own book and price recordings. Only takers
show there; makers are only on chain (docs/tracking-bots.md).

Every line is ``{"src", "ts", ...keys, "data"}`` in gzipped JSON lines;
API rows are kept whole so nothing is lost if field names change.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import logging
import time
from collections.abc import Callable, Iterator
from datetime import datetime, timezone
from pathlib import Path

from .side import get as http_get

DATA = "https://data-api.polymarket.com/v2"
BOARDS = ("crypto:week:pnl", "crypto:month:pnl", "crypto:day:pnl", "crypto:week:volume")
WALLET_KEYS = ("proxy_wallet", "user_id", "proxyWallet", "wallet", "user", "address", "userAddress")  # v2 leaderboard: user_id
SERIES_S = {"5m": 300, "15m": 900}

log = logging.getLogger("polysim.wallets")


def wallet_of(row: dict) -> str | None:
    for k in WALLET_KEYS:
        v = row.get(k)
        if isinstance(v, str) and v.startswith("0x") and len(v) == 42:
            return v.lower()
    return None


def rows_of(resp) -> list:
    if isinstance(resp, list):
        return resp
    if isinstance(resp, dict):
        d = resp.get("data")
        if isinstance(d, list):
            return d
        if isinstance(d, dict):
            return [d]
    return []


class Api:
    """Data API v2 with pacing (``rate`` requests a second; the documented
    limits are 200-300 per 10 s per endpoint) and cursor pages."""

    def __init__(self, rate: float = 15.0, get: Callable = http_get) -> None:
        self.min_dt = 1.0 / rate
        self.last = 0.0
        self._get = get
        self.calls = 0

    def get(self, path: str, params: dict | None = None):
        wait = self.last + self.min_dt - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        self.last = time.monotonic()
        self.calls += 1
        return self._get(DATA + path, params)

    def pages(self, path: str, params: dict, max_pages: int = 50) -> Iterator[list]:
        cursor = None
        for _ in range(max_pages):
            p = dict(params)
            if cursor:
                p["cursor"] = cursor  # the other params must be repeated (docs)
            resp = self.get(path, p)
            rows = rows_of(resp)
            yield rows
            pg = resp.get("pagination") if isinstance(resp, dict) else None
            if not rows or not pg or not pg.get("has_more") or not pg.get("next_cursor"):
                return
            cursor = pg["next_cursor"]


def _line(src: str, data, **keys) -> str:
    return json.dumps({"src": src, "ts": int(time.time() * 1000), **keys, "data": data}, separators=(",", ":")) + "\n"


def leaderboard(api: Api, boards=BOARDS, limit: int = 100, fh=None) -> dict[str, list[str]]:
    """``category:time_period:sort_by`` -> wallets in rank order."""
    out = {}
    for b in boards:
        cat, period, sort = (b.split(":") + ["", "", ""])[:3]
        params = {"category": cat, "time_period": period, "sort_by": sort or "pnl", "limit": limit}
        try:
            rows = [r for page in api.pages("/leaderboard", params, max_pages=max(1, limit // 50)) for r in page]
        except Exception as e:  # one bad board (unknown category) must not stop the rest
            log.warning("leaderboard %s: %s", b, e)
            continue
        rows = rows[:limit]
        if fh:
            fh.write(_line("leaderboard", rows, board=b, params=params))
        out[b] = [w for w in (wallet_of(r) for r in rows) if w]
        log.info("leaderboard %s: %d wallets", b, len(out[b]))
    return out


def wallet_history(api: Api, wallet: str, since_s: int, max_pages: int, fh) -> dict:
    n = {}
    try:
        stats = api.get("/user-stats", {"user": wallet})
        fh.write(_line("user-stats", stats, wallet=wallet))
    except Exception as e:
        log.warning("%s user-stats: %s", wallet, e)
    for src, path, params in (("trades", "/trades", {"user": wallet, "start": since_s, "limit": 1000}),
                              ("activity", "/activity", {"user": wallet, "start": since_s, "limit": 500}),
                              ("positions", "/positions", {"user": wallet, "limit": 500}),
                              # redeemed/sold ones only come with status=CLOSED (the default is OPEN+REDEEMABLE)
                              # pages of 100: busy wallets' CLOSED pages of 500 time out (503 request_timeout)
                              ("positions", "/positions", {"user": wallet, "status": "CLOSED", "start": since_s,
                                                           "limit": 100})):
        n.setdefault(src, 0)
        try:
            for rows in api.pages(path, params, max_pages * (5 if params.get("limit") == 100 else 1)):
                if rows:
                    fh.write(_line(src, rows, wallet=wallet))
                    n[src] += len(rows)
        except Exception as e:
            log.warning("%s %s: %s", wallet, src, e)
    return n


def history(api: Api, out: Path, since: str, boards=BOARDS, top: int = 50, extra: list[str] = (),
            max_pages: int = 50) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    since_s = int(datetime.fromisoformat(since).replace(tzinfo=timezone.utc).timestamp())
    day = time.strftime("%Y%m%d", time.gmtime())
    with gzip.open(out / f"leaderboard-{day}.jsonl.gz", "at") as fh:
        boards_now = leaderboard(api, boards, limit=top, fh=fh)
    wallets: list[str] = []
    for ws in boards_now.values():
        wallets += [w for w in ws if w not in wallets]
    wallets += [w.lower() for w in extra if w.lower() not in wallets]
    wdir = out / "wallets"
    wdir.mkdir(exist_ok=True)
    done = 0
    for i, w in enumerate(wallets):
        dest = wdir / f"{w}.jsonl.gz"
        if dest.exists():
            continue
        tmp = dest.with_name(dest.name + ".part")
        with gzip.open(tmp, "wt") as fh:
            n = wallet_history(api, w, since_s, max_pages, fh)
        tmp.replace(dest)
        done += 1
        log.info("[%d/%d] %s %s", i + 1, len(wallets), w, n)
    return {"wallets": len(wallets), "fetched": done, "calls": api.calls}


# ------------------------------------------------------------------ live
def trade_key(row: dict) -> str:
    return hashlib.sha1(json.dumps(row, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class LiveTrades:
    """Polls each BTC window's trades while it is open (from ``lead_s``
    before the start to ``tail_s`` after the end)."""

    def __init__(self, api: Api, out: Path, series=("5m", "15m"), lead_s: int = 900, tail_s: int = 120,
                 fetch_market: Callable | None = None) -> None:
        from .recorder import fetch_market as fm

        self.api = api
        self.out = out
        self.series = series
        self.lead_s = lead_s
        self.tail_s = tail_s
        self.fetch_market = fetch_market or fm
        self.markets: dict[str, dict] = {}  # slug -> {"cid", "start", "end", "seen": set, "since": s}
        self.missing: dict[str, float] = {}  # slug -> next lookup time
        out.mkdir(parents=True, exist_ok=True)
        self._fh = None
        self._day = None
        # Each process writes its own files: a killed writer leaves an unfinished
        # gzip member, and anything appended after it would be unreadable.
        self.tag = time.strftime("%H%M%S", time.gmtime())

    def _write(self, line: str) -> None:
        day = time.strftime("%Y%m%d-%H", time.gmtime())
        if day != self._day:
            self.close()
            self._fh = gzip.open(self.out / f"trades-{day}-{self.tag}.jsonl.gz", "at")
            self._day = day
        self._fh.write(line)

    def close(self) -> None:
        if self._fh:
            self._fh.close()
            self._fh = None

    def wanted(self, now: float) -> list[tuple[str, int, int]]:
        out = []
        for s in self.series:
            step = SERIES_S[s]
            first = int((now - self.tail_s) // step) * step - step
            for start in range(first, int(now + self.lead_s) + step, step):
                end = start + step
                if start - self.lead_s <= now <= end + self.tail_s:
                    out.append((f"btc-updown-{s}-{start}", start, end))
        return out

    def refresh(self, now: float) -> None:
        want = {slug: (a, b) for slug, a, b in self.wanted(now)}
        for slug in list(self.markets):
            if slug not in want:
                del self.markets[slug]
        for slug, (a, b) in want.items():
            if slug in self.markets or self.missing.get(slug, 0) > now:
                continue
            try:
                m = self.fetch_market(slug, closed=now > b)
            except Exception as e:
                log.warning("gamma %s: %s", slug, e)
                m = None
            if not m or not m.get("conditionId"):
                self.missing[slug] = now + 30
                continue
            self.markets[slug] = {"cid": m["conditionId"], "start": a, "end": b, "seen": set(), "since": a - self.lead_s}
            self._write(_line("market", {k: m.get(k) for k in ("conditionId", "slug", "clobTokenIds", "outcomes")},
                              slug=slug))

    def poll(self) -> int:
        new = 0
        for slug, st in self.markets.items():
            rows: list = []
            try:
                for page in self.api.pages("/trades", {"condition": st["cid"], "start": st["since"], "limit": 1000},
                                           max_pages=5):
                    rows += page
            except Exception as e:
                log.warning("trades %s: %s", slug, e)
                continue
            fresh = []
            for r in rows:
                k = trade_key(r)
                if k not in st["seen"]:
                    st["seen"].add(k)
                    fresh.append(r)
                ts = r.get("timestamp")
                if isinstance(ts, (int, float)) and ts - 30 > st["since"]:
                    st["since"] = int(ts) - 30  # keep a margin: rows can arrive late
            if fresh:
                self._write(_line("trades", fresh, slug=slug, condition=st["cid"], recv_ns=time.time_ns()))
                new += len(fresh)
        if self._fh:
            self._fh.flush()
        return new

    def run(self, every: float = 3.0) -> None:
        import signal

        def stop(*_):
            raise SystemExit(0)

        signal.signal(signal.SIGTERM, stop)  # systemd stop: finish the gzip file
        try:
            self._loop(every)
        finally:
            self.close()

    def _loop(self, every: float) -> None:
        last_log = 0.0
        total = 0
        while True:
            t0 = time.time()
            self.refresh(t0)
            total += self.poll()
            if t0 - last_log > 300:
                log.info("tracking %d windows, %d trades so far, %d calls", len(self.markets), total, self.api.calls)
                last_log = t0
            time.sleep(max(0.0, every - (time.time() - t0)))


# ------------------------------------------------------------------ scan
def scan(api: Api, out: Path, since: str, until: str | None = None, series=("5m", "15m"),
         fetch_market: Callable | None = None) -> dict:
    """Every taker trade in every BTC window between ``since`` and ``until``
    (``trades?condition=``), saved per day, and a per-wallet summary
    (``scan-wallets.csv``): trades, windows, USD, trades per active hour.
    The pool to pick quieter wallets from; makers are not in it."""
    import csv

    from .recorder import fetch_market as fm

    fetch_market = fetch_market or fm
    t0 = int(datetime.fromisoformat(since).replace(tzinfo=timezone.utc).timestamp())
    t1 = int(datetime.fromisoformat(until).replace(tzinfo=timezone.utc).timestamp()) if until else int(time.time()) - 1200
    d = out / "scan"
    d.mkdir(parents=True, exist_ok=True)
    per: dict[str, dict] = {}
    n_win = 0
    for s in series:
        step = SERIES_S[s]
        for start in range(t0 // step * step, t1 - step, step):
            slug = f"btc-updown-{s}-{start}"
            day = time.strftime("%Y%m%d", time.gmtime(start))
            dest = d / f"trades-{day}.jsonl.gz"
            try:
                m = fetch_market(slug, closed=True)
            except Exception as e:
                log.warning("gamma %s: %s", slug, e)
                continue
            if not m or not m.get("conditionId"):
                continue
            rows = []
            try:
                for page in api.pages("/trades", {"condition": m["conditionId"], "limit": 1000}, max_pages=20):
                    rows += page
            except Exception as e:
                log.warning("trades %s: %s", slug, e)
                continue
            with gzip.open(dest, "at") as fh:
                fh.write(_line("trades", rows, slug=slug, condition=m["conditionId"]))
            n_win += 1
            for r in rows:
                w = wallet_of(r)
                if not w:
                    continue
                x = per.setdefault(w, {"wallet": w, "trades": 0, "usd": 0.0, "windows": set(), "hours": set(),
                                       "buys": 0, "name": r.get("pseudonym") or r.get("name") or ""})
                x["trades"] += 1
                x["usd"] += float(r.get("size") or 0) * float(r.get("price") or 0)
                x["windows"].add(slug)
                x["hours"].add(int(r.get("timestamp") or 0) // 3600)
                x["buys"] += (r.get("side") or "").upper() == "BUY"
            if n_win % 50 == 0:
                log.info("scan: %d windows, %d wallets, %d calls", n_win, len(per), api.calls)
    with open(d / "scan-wallets.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["wallet", "name", "trades", "windows", "active_hours", "trades_per_active_hour", "usd", "buy_share"])
        for x in sorted(per.values(), key=lambda x: -x["trades"]):
            h = max(1, len(x["hours"]))
            w.writerow([x["wallet"], x["name"], x["trades"], len(x["windows"]), h, round(x["trades"] / h, 1),
                        round(x["usd"]), round(x["buys"] / x["trades"], 3)])
    return {"windows": n_win, "wallets": len(per), "calls": api.calls}


def pick_quiet(csv_path: Path, min_windows: int = 15, max_per_hour: float = 20.0, min_usd: float = 300.0,
               limit: int = 300) -> list[str]:
    """Wallets from a scan that trade BTC regularly but not like HFT bots."""
    import csv

    out = []
    with open(csv_path) as fh:
        for r in csv.DictReader(fh):
            if (int(r["windows"]) >= min_windows and float(r["trades_per_active_hour"]) <= max_per_hour
                    and float(r["usd"]) >= min_usd):
                out.append(r["wallet"])
    return out[:limit]


# ---------------------------------------------------------------- report
BTC_RE = __import__("re").compile(r"^btc-updown-(5m|15m)-(\d+)$")


def read_lines(path: Path) -> Iterator[dict]:
    """JSON lines of a gzip file, up to the end of what is written (the
    current hour's live file is open, so its gzip has no end yet)."""
    import zlib

    try:
        with gzip.open(path, "rt") as fh:
            for line in fh:
                try:
                    yield json.loads(line)
                except ValueError:
                    return
    except (EOFError, zlib.error, gzip.BadGzipFile):
        return


def _stats(xs: list[float]) -> dict:
    n = len(xs)
    if not n:
        return {"n": 0}
    m = sum(xs) / n
    sd = (sum((x - m) ** 2 for x in xs) / (n - 1)) ** 0.5 if n > 1 else 0.0
    return {"n": n, "sum": round(sum(xs), 2), "mean": round(m, 3), "sd": round(sd, 2),
            "t": round(m / (sd / n ** 0.5), 2) if sd > 0 else None,
            "win": round(sum(1 for x in xs if x > 0) / n, 3)}


def wallet_report(path: Path, since_s: int = 0) -> dict:
    """One wallet's BTC Up/Down record from its history file: P&L per window
    (positions), and how it trades (activity TRADE rows): when in the window,
    at what prices, and how often as taker (its tx in ``trades?user=``)."""
    pos: dict[str, dict] = {}
    acts: list[dict] = []
    taker_tx: set[str] = set()
    stats = None
    seen: set[tuple] = set()
    all_ts: list[int] = []  # every activity row, any market: how busy the wallet is
    types: dict[str, int] = {}
    for x in read_lines(path):
        src, rows = x.get("src"), x.get("data")
        if src == "user-stats":
            stats = rows.get("data") if isinstance(rows, dict) else rows
            continue
        for r in rows if isinstance(rows, list) else []:
            slug = r.get("slug") or ""
            if src == "activity":
                key = (r.get("transaction_hash"), r.get("type"), slug, r.get("outcome"), r.get("side"),
                       r.get("size"), r.get("price"), r.get("timestamp"))
                if key in seen:
                    continue  # pages fetched twice (reruns, appended members)
                seen.add(key)
                t = (r.get("type") or "").upper()
                types[t] = types.get(t, 0) + 1
                if t == "TRADE" and r.get("timestamp"):
                    all_ts.append(int(r["timestamp"]))
            if not BTC_RE.match(slug):
                continue
            if src == "positions":
                pos[(slug, r.get("outcome"))] = r
            elif src == "activity":
                acts.append(r)
            elif src == "trades" and r.get("transaction_hash"):
                taker_tx.add(r["transaction_hash"])
    out: dict = {"wallet": path.name.split(".")[0]}
    if isinstance(stats, dict):
        a = stats.get("all_time_pnl") or {}
        out["all_time_pnl"] = a.get("realized_pnl") if isinstance(a, dict) else None
        out["maker_rebate"] = a.get("maker_rebate") if isinstance(a, dict) else None
        out["name"] = stats.get("name") or stats.get("pseudonym")
    # P&L per window: both outcomes of a window together
    win: dict[str, float] = {}
    cost: dict[str, float] = {}
    for (slug, _), r in pos.items():
        start = int(BTC_RE.match(slug)[2])
        if start < since_s:
            continue
        pnl = r.get("total_pnl")
        if pnl is None:
            pnl = (r.get("realized_pnl") or 0) + (r.get("unrealized_pnl") or 0)
        win[slug] = win.get(slug, 0.0) + float(pnl or 0)
    # cost = USD spent on buys (CLOSED positions carry 0 in their cost fields)
    for r in acts:
        if (r.get("type") or "").upper() == "TRADE" and (r.get("side") or "").upper() == "BUY" and r["slug"] in win:
            cost[r["slug"]] = cost.get(r["slug"], 0.0) + float(r.get("usdc_size") or 0)
    for series in ("5m", "15m"):
        xs = [v for k, v in win.items() if BTC_RE.match(k)[1] == series]
        c = sum(v for k, v in cost.items() if BTC_RE.match(k)[1] == series)
        st = _stats(xs)
        if st["n"]:
            st["cost"] = round(c, 2)
            st["roi"] = round(st["sum"] / c, 4) if c else None
        out[series] = st
    # cash flow per window from activity (what positions miss for pair/merge traders):
    # buys and splits out, sells, merges and redemptions in. Only windows that
    # started after the first saved row and ended an hour before the last one.
    # Wallets that only sell (mint pairs by SPLIT, which /activity does not list) have no
    # cost in their activity: no cash-flow numbers for them, positions only.
    sides = {(r.get("side") or "").upper() for r in acts if (r.get("type") or "").upper() == "TRADE"}
    out["mints"] = "SELL" in sides and "BUY" not in sides and not types.get("SPLIT")
    if all_ts and not out["mints"]:
        lo, hi = min(all_ts), max(all_ts)
        out["activity"] = {"trades": len(all_ts), "days": round((hi - lo) / 86400, 2),
                           "trades_per_hour": round(len(all_ts) / max(1.0, (hi - lo) / 3600), 1), "types": types}
        flow: dict[str, float] = {}
        spent: dict[str, float] = {}
        for r in acts:
            t = (r.get("type") or "").upper()
            u = float(r.get("usdc_size") or 0)
            sign = {"TRADE": -1 if (r.get("side") or "").upper() == "BUY" else 1, "SPLIT": -1, "MERGE": 1,
                    "REDEEM": 1, "CONVERSION": 1}.get(t)
            if sign is None:
                continue
            flow[r["slug"]] = flow.get(r["slug"], 0.0) + sign * u
            if sign < 0:
                spent[r["slug"]] = spent.get(r["slug"], 0.0) + u
        for series in ("5m", "15m"):
            xs, c = [], 0.0
            for slug, v in flow.items():
                m = BTC_RE.match(slug)
                start = int(m[2])
                if m[1] != series or start < max(since_s, lo + 900) or start + 900 > hi - 3600:
                    continue
                xs.append(v)
                c += spent.get(slug, 0.0)
            st = _stats(xs)
            if st["n"]:
                st["spent"] = round(c, 2)
                st["roi"] = round(st["sum"] / c, 4) if c else None
            out[f"cash_{series}"] = st
    # how it trades
    trades = [r for r in acts if (r.get("type") or "").upper() == "TRADE" and int(r.get("timestamp") or 0) >= since_s]
    if trades:
        lefts, prices, buys, taker, usd = [], [], 0, 0, 0.0
        for r in trades:
            m = BTC_RE.match(r["slug"])
            end = int(m[2]) + (300 if m[1] == "5m" else 900)
            lefts.append(end - int(r.get("timestamp") or 0))
            prices.append(float(r.get("price") or 0))
            buys += (r.get("side") or "").upper() == "BUY"
            taker += r.get("transaction_hash") in taker_tx
            usd += float(r.get("usdc_size") or 0)
        lefts.sort()
        prices.sort()
        q = lambda xs, f: xs[int(f * (len(xs) - 1))]  # noqa: E731
        bins = [0, 0, 0, 0, 0]
        for p in prices:
            bins[min(4, int(p * 5))] += 1
        out["trades"] = {"n": len(trades), "usd": round(usd), "buy_share": round(buys / len(trades), 3),
                         "taker_share": round(taker / len(trades), 3) if taker_tx else None,
                         "s_left_p10_p50_p90": [q(lefts, .1), q(lefts, .5), q(lefts, .9)],
                         "price_p10_p50_p90": [q(prices, .1), q(prices, .5), q(prices, .9)],
                         "price_bins_0_20_40_60_80": [round(b / len(prices), 3) for b in bins],
                         "capped": len(acts) >= 24_000}
    return out


def report(out: Path, since: str | None = None) -> list[dict]:
    since_s = int(datetime.fromisoformat(since).replace(tzinfo=timezone.utc).timestamp()) if since else 0
    rows = [wallet_report(p, since_s) for p in sorted((out / "wallets").glob("*.jsonl.gz"))]
    rows = [r for r in rows if r.get("cash_5m", {}).get("n") or r.get("cash_15m", {}).get("n")
            or r.get("5m", {}).get("n") or r.get("15m", {}).get("n")]
    rows.sort(key=lambda r: -(r.get("cash_5m", {}).get("sum", 0) + r.get("cash_15m", {}).get("sum", 0)))
    return rows


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    lb = sub.add_parser("leaderboard")
    lb.add_argument("--out", type=Path, default=Path("data/wallets"))
    lb.add_argument("--boards", default=",".join(BOARDS), help="category:time_period:sort_by, comma separated")
    lb.add_argument("--limit", type=int, default=100)
    h = sub.add_parser("history")
    h.add_argument("--out", type=Path, default=Path("data/wallets"))
    h.add_argument("--since", required=True, help="YYYY-MM-DD (UTC)")
    h.add_argument("--boards", default=",".join(BOARDS))
    h.add_argument("--top", type=int, default=50, help="wallets taken from each board")
    h.add_argument("--wallet", action="append", default=[], help="extra wallet address; repeatable")
    h.add_argument("--max-pages", type=int, default=50)
    h.add_argument("--quiet-from", type=Path, default=None,
                   help="scan-wallets.csv: add its regular but not high-frequency BTC wallets (see pick_quiet)")
    sc = sub.add_parser("scan", help="every taker trade in past BTC windows, and a per-wallet summary")
    sc.add_argument("--out", type=Path, default=Path("data/wallets"))
    sc.add_argument("--since", required=True)
    sc.add_argument("--until", default=None)
    lv = sub.add_parser("live")
    lv.add_argument("--out", type=Path, default=Path("data/wallets/live"))
    lv.add_argument("--series", default="5m,15m")
    lv.add_argument("--every", type=float, default=3.0)
    rp = sub.add_parser("report", help="BTC Up/Down record of every saved wallet")
    rp.add_argument("--out", type=Path, default=Path("data/wallets"))
    rp.add_argument("--since", default=None, help="only windows starting at or after (YYYY-MM-DD)")
    rp.add_argument("--json", type=Path, default=None)
    for p in (lb, h, lv, rp, sc):
        p.add_argument("--rate", type=float, default=15.0, help="requests per second at most")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    api = Api(args.rate)
    if args.cmd == "leaderboard":
        args.out.mkdir(parents=True, exist_ok=True)
        day = time.strftime("%Y%m%d", time.gmtime())
        with gzip.open(args.out / f"leaderboard-{day}.jsonl.gz", "at") as fh:
            r = leaderboard(api, args.boards.split(","), args.limit, fh)
        print(json.dumps({b: len(w) for b, w in r.items()}))
    elif args.cmd == "history":
        extra = list(args.wallet) + (pick_quiet(args.quiet_from) if args.quiet_from else [])
        boards = [b for b in args.boards.split(",") if b] if args.top > 0 else []
        print(json.dumps(history(api, args.out, args.since, boards, args.top, extra, args.max_pages)))
    elif args.cmd == "scan":
        print(json.dumps(scan(api, args.out, args.since, args.until)))
    elif args.cmd == "report":
        rows = report(args.out, args.since)
        if args.json:
            args.json.write_text(json.dumps(rows, indent=1))
        print("(mints = sells minted pairs; SPLITs are not in /activity, so only position P&L)")
        print(f"{'wallet':12} {'name':16} {'5m n':>5} {'5m cash':>9} {'t':>5} {'win':>5} {'roi':>7} "
              f"{'15m n':>5} {'15m cash':>9} {'trades':>6} {'taker':>5} {'s_left p50':>10} {'price p50':>9} {'tr/h':>6} "
              f"{'days':>5}")
        for r in rows:
            a, b, t = r.get("cash_5m", {}), r.get("cash_15m", {}), r.get("trades", {})
            if r.get("mints"):
                a, b = r.get("5m", {}), r.get("15m", {})
                r = {**r, "name": "(mints) " + str(r.get("name") or "")}
            act = r.get("activity", {})
            print(f"{r['wallet'][:12]:12} {str(r.get('name') or '')[:16]:16} {a.get('n', 0):5} {a.get('sum', 0):9.0f} "
                  f"{a.get('t') or 0:5.1f} {a.get('win', 0):5.2f} {a.get('roi') or 0:7.3f} {b.get('n', 0):5} "
                  f"{b.get('sum', 0):9.0f} {t.get('n', 0):6} {t.get('taker_share') or 0:5.2f} "
                  f"{(t.get('s_left_p10_p50_p90') or [0, 0, 0])[1]:10} {(t.get('price_p10_p50_p90') or [0, 0, 0])[1]:9.2f} "
                  f"{act.get('trades_per_hour', 0):6} {act.get('days', 0):5}")
    else:
        LiveTrades(api, args.out, tuple(args.series.split(","))).run(args.every)


if __name__ == "__main__":
    main()
