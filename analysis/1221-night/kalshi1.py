"""Research only (public data, no account): do Kalshi's hourly Bitcoin and Ether strikes show the same gaps to our fair price as Polymarket's?
Every trade of the last two hours of each strike.   kalshi1.py OUT DAYS [SERIES,... [FIRST_DAY_BACK]]   -> k-<series>-<day>.csv.zst, rows m,<i>,ticker,type,floor,cap,result,final,close,volume and t,<i>,ts,yes price,contracts,taker side"""
import csv, datetime as dt, gzip, io, json, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
import zstandard

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True); DAYS = int(sys.argv[2]); SERIES = sys.argv[3].split(",") if len(sys.argv) > 3 else ("KXBTCD", "KXETHD", "KXBTC15M"); FIRST = int(sys.argv[4]) if len(sys.argv) > 4 else 0; H = ["https://external-api.kalshi.com/trade-api/v2", "https://api.elections.kalshi.com/trade-api/v2"]; last = [0.0]
log = lambda *a: print(time.strftime("%H:%M:%S", time.gmtime()), *a, flush=True)
iso = lambda s: dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def get(path, **q):
    for i in range(6):
        w = 0.15 - (time.time() - last[0])
        if w > 0: time.sleep(w)
        last[0] = time.time(); u = f"{H[0]}{path}?{urllib.parse.urlencode(q)}"
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "research", "Accept": "application/json", "Accept-Encoding": "gzip"}), timeout=30); b = r.read()
            return json.loads(gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b)
        except urllib.error.HTTPError as e:
            log("http", e.code, u[:160]); H.reverse()
            if e.code in (400, 404) and i > 1: return {}
            time.sleep(3 * (i + 1))
        except Exception as e: log("err", repr(e)[:120]); H.reverse(); time.sleep(3 * (i + 1))
    return {}


def pages(path, key, most=40, **q):
    cur = ""
    for _ in range(most):
        r = get(path, **q, **({"cursor": cur} if cur else {})); yield from r.get(key) or []
        cur = r.get("cursor") or ""
        if not cur: return


cut = get("/historical/cutoff"); log("cutoff", cut); day0 = int(time.time()) // 86400 * 86400
for k in range(FIRST, FIRST + DAYS):
    for ser in SERIES:
        a = day0 - k * 86400; f = OUT / f"k-{ser}-{dt.datetime.fromtimestamp(a, dt.timezone.utc):%Y-%m-%d}.csv.zst"
        if f.exists() and k: continue
        ms = [m for m in pages("/markets", "markets", series_ticker=ser, min_close_ts=a, max_close_ts=min(a + 86400, int(time.time()) - 120), limit=1000)]
        if not ms: ms = [m for m in pages("/historical/markets", "markets", series_ticker=ser, min_close_ts=a, max_close_ts=a + 86400, limit=1000)]
        b = io.StringIO(); cw = csv.writer(b); n = nt = 0; vol = 0.0
        for m in ms:
            v = float(m.get("volume_fp") or m.get("volume") or 0)
            if v < 300: continue
            c = iso(m["close_time"]); vol += v; n += 1; cw.writerow(["m", n, m["ticker"], m.get("strike_type"), m.get("floor_strike"), m.get("cap_strike"), m.get("result"), m.get("expiration_value"), int(c), v, m.get("open_time")])
            tr = list(pages("/markets/trades", "trades", ticker=m["ticker"], min_ts=int(c) - 7200, max_ts=int(c), limit=1000))
            if not tr: tr = list(pages("/historical/trades", "trades", ticker=m["ticker"], min_ts=int(c) - 7200, max_ts=int(c), limit=1000))
            for x in tr: nt += 1; cw.writerow(["t", n, round(iso(x["created_time"]), 1), x.get("yes_price_dollars") or (x.get("yes_price") or 0) / 100, x.get("count_fp") or x.get("count"), x.get("taker_outcome_side") or x.get("taker_side")])
        if n: f.write_bytes(zstandard.ZstdCompressor(level=12).compress(b.getvalue().encode()))
        log(f.name, len(ms), "strikes,", n, "traded, contracts", round(vol), "trades in the last two hours", nt)
log("done")
