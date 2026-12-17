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
                              ("positions", "/positions", {"user": wallet, "limit": 500})):
        n[src] = 0
        try:
            for rows in api.pages(path, params, max_pages):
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

    def _write(self, line: str) -> None:
        day = time.strftime("%Y%m%d-%H", time.gmtime())
        if day != self._day:
            if self._fh:
                self._fh.close()
            self._fh = gzip.open(self.out / f"trades-{day}.jsonl.gz", "at")
            self._day = day
        self._fh.write(line)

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
    lv = sub.add_parser("live")
    lv.add_argument("--out", type=Path, default=Path("data/wallets/live"))
    lv.add_argument("--series", default="5m,15m")
    lv.add_argument("--every", type=float, default=3.0)
    for p in (lb, h, lv):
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
        print(json.dumps(history(api, args.out, args.since, args.boards.split(","), args.top, args.wallet,
                                 args.max_pages)))
    else:
        LiveTrades(api, args.out, tuple(args.series.split(","))).run(args.every)


if __name__ == "__main__":
    main()
