"""Kalshi's daily highest and lowest temperature markets of US cities: results and hourly bid/ask of every range since October, from its
public market data (no account).  wxkalshi.py OUTDIR [FIRST DAY]
OUTDIR/series.json = every weather series with its rules; OUTDIR/events-SERIES.jsonl.gz = one line an event: day, ranges, results, hourly candles"""
import sys, json, gzip, time, re, urllib.request, urllib.error, urllib.parse
from datetime import datetime, timezone, timedelta, date
from pathlib import Path
B = "https://api.elections.kalshi.com/trade-api/v2"; OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True); FIRST = date.fromisoformat(sys.argv[2] if len(sys.argv) > 2 else "2026-10-20")
MON = {m: i for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split(), 1)}
def say(*x): print(datetime.now(timezone.utc).strftime("%H:%M:%S"), *x, flush=True)
last = 0.
def get(path, **q):
    global last
    url = B + path + ("?" + urllib.parse.urlencode(q) if q else "")
    for k in range(7):
        time.sleep(max(0, last + .22 - time.time())); last = time.time()
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (research)", "Accept": "application/json"}), timeout=30).read())
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(2 + 3 * k); continue
            if e.code in (400, 404): return {"error": e.code, "text": e.read()[:200].decode("utf8", "replace")}
            time.sleep(2 + 2 * k)
        except Exception as e: time.sleep(2 + 2 * k)
    return {"error": "gave up"}
def dollars(x, k):
    v = (x or {}).get(k + "_dollars", (x or {}).get(k)); 
    if v is None: return None
    v = float(v); return round(v if isinstance((x or {}).get(k + "_dollars", (x or {}).get(k)), str) or v < 1 else v / 100, 4)
S = {}
for cat in ("Climate and Weather", "Climate", "Weather"):
    for s in get("/series", category=cat).get("series") or []: S[s["ticker"]] = s
keep = {t: s for t, s in S.items() if re.match(r"KX(HIGH|LOW)", t) and "month" not in s.get("frequency", "") and re.search(r"temp", s.get("title", ""), re.I)}
json.dump({t: {k: s.get(k) for k in ("title", "frequency", "settlement_sources", "contract_url", "additional_prohibitions")} for t, s in S.items()}, open(OUT / "series.json", "w"), indent=0)
say(len(S), "weather series,", len(keep), "daily temperature:", " ".join(sorted(keep)))
now = int(time.time())
for t in sorted(keep, key=lambda t: ("LOW" not in t, t)):
    p = OUT / f"events-{t}.jsonl.gz"
    if p.exists(): continue
    M, cur = {}, ""
    for where in ("/markets", "/historical/markets"):
        cur = ""
        while True:
            r = get(where, series_ticker=t, limit=1000, **({"cursor": cur} if cur else {})); 
            for m in r.get("markets") or []: M.setdefault(m["event_ticker"], {})[m["ticker"]] = m
            cur = r.get("cursor") or ""
            if not cur or not r.get("markets"): break
    rows, bad = [], 0
    for e, ms in sorted(M.items()):
        x = re.search(r"-(\d\d)([A-Z]{3})(\d\d)$", e)
        if not x or x[2] not in MON: continue
        d = date(2000 + int(x[1]), MON[x[2]], int(x[3]))
        if d < FIRST: continue
        a = int(datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp()) - 36 * 3600; b = min(a + (36 + 24 + 14) * 3600, now); c = get(f"/series/{t}/events/{e}/candlesticks", start_ts=a, end_ts=b, period_interval=60)
        C = dict(zip(c.get("market_tickers") or [], c.get("market_candlesticks") or []))
        if not C: # archived: one market at a time
            for mt in ms:
                q = get(f"/historical/markets/{mt}/candlesticks", start_ts=a, end_ts=b, period_interval=60)
                if q.get("candlesticks"): C[mt] = q["candlesticks"]
        bad += not C
        rows.append({"e": e, "d": str(d), "m": [{"t": mt, "k": m.get("strike_type"), "lo": m.get("floor_strike"), "hi": m.get("cap_strike"), "sub": m.get("yes_sub_title") or m.get("subtitle"), "res": m.get("result"), "val": m.get("expiration_value"), "vol": m.get("volume_fp") or m.get("volume"),
            "open": m.get("open_time"), "close": m.get("close_time"), "c": [[k["end_period_ts"], dollars(k.get("yes_bid"), "close"), dollars(k.get("yes_ask"), "close"), dollars(k.get("price"), "close"), float(k.get("volume_fp") or k.get("volume") or 0)] for k in C.get(mt, [])]} for mt, m in sorted(ms.items())]})
    if rows and M:
        m = next(iter(next(iter(M.values())).values())); rows[0]["rules"] = [m.get("rules_primary"), m.get("rules_secondary")]
        p.write_bytes(gzip.compress("\n".join(json.dumps(r, separators=(",", ":")) for r in rows).encode()))
    say(t, len(M), "events,", len(rows), "since", FIRST, "| without prices", bad, "|", S[t].get("title"))
say("done")
