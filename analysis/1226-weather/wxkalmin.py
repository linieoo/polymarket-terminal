"""Kalshi's daily temperature markets of the US cities that Polymarket has too: bid and ask of every range minute by minute (only the changes), from its
public market data.  Needs the folder of wxkalshi.py (events and their markets).  wxkalmin.py HOURLYDIR OUTDIR [FIRST DAY] [NEW FROM]
OUTDIR/min-new-SERIES.jsonl.gz (days from NEW FROM on, all series first), then OUTDIR/min-old-SERIES.jsonl.gz
one line an event: {"e", "d", "t0": first minute * 60, "m": [tickers], "q": [[minutes after t0, market, bid in cents, ask in cents, volume], ...]}"""
import sys, json, gzip, time, urllib.request, urllib.error, urllib.parse
from datetime import datetime, timezone, date
from pathlib import Path
B = "https://api.elections.kalshi.com/trade-api/v2"; SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
FIRST = date.fromisoformat(sys.argv[3] if len(sys.argv) > 3 else "2026-10-25"); NEW = date.fromisoformat(sys.argv[4] if len(sys.argv) > 4 else "2026-12-17")
HIGH = "KXHIGHAUS KXHIGHDEN KXHIGHLAX KXHIGHMIA KXHIGHTATL KXHIGHTDAL KXHIGHTHOU KXHIGHTSEA KXHIGHTSFO KXHIGHNY KXHIGHCHI".split()
LOW = "KXLOWTAUS KXLOWTDEN KXLOWTHOU KXLOWTLAX KXLOWTMIA KXLOWTNYC KXLOWTSEA".split()
def say(*x): print(datetime.now(timezone.utc).strftime("%H:%M:%S"), *x, flush=True)
last = 0.
def get(path, **q):
    global last
    url = B + path + "?" + urllib.parse.urlencode(q)
    for k in range(7):
        time.sleep(max(0, last + .25 - time.time())); last = time.time()
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (research)", "Accept": "application/json"}), timeout=60).read())
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(2 + 3 * k); continue
            if e.code in (400, 404): return {"error": e.code, "text": e.read()[:200].decode("utf8", "replace")}
            time.sleep(2 + 2 * k)
        except Exception: time.sleep(2 + 2 * k)
    return {"error": "gave up"}
def cents(x):
    if not x: return None
    v = x.get("close_dollars"); 
    if v is not None: return round(float(v) * 100, 1)
    v = x.get("close"); return None if v is None else round(float(v) * (100 if isinstance(v, str) else 1), 1)
now = int(time.time())
def event(series, e, d, tick):
    a = int(datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp()) - 9 * 3600; b = min(a + 31 * 3600, now); C = {t: {} for t in tick}; n = 0; s = a
    while s < b:
        r = get(f"/series/{series}/events/{e}/candlesticks", start_ts=s, end_ts=min(s + 13 * 3600, b), period_interval=1); n += 1; got = 0
        for t, L in zip(r.get("market_tickers") or [], r.get("market_candlesticks") or []):
            for k in L or []: C.setdefault(t, {})[k["end_period_ts"]] = k; got += 1
        if not got and s == a: break
        end = min(s + 13 * 3600, b); adj = r.get("adjusted_end_ts"); s = int(adj) if adj and s < int(adj) < end else end
    if not any(C.values()):  # archived: one market at a time
        for t in tick:
            r = get(f"/historical/markets/{t}/candlesticks", start_ts=a, end_ts=b, period_interval=1); n += 1
            for k in r.get("candlesticks") or []: C[t][k["end_period_ts"]] = k
    q = []
    for j, t in enumerate(tick):
        was = None
        for ts, k in sorted(C[t].items()):
            x = (cents(k.get("yes_bid")), cents(k.get("yes_ask"))); v = float(k.get("volume_fp") or k.get("volume") or 0)
            if x != was or v: q.append([(ts - a) // 60, j, x[0], x[1], round(v, 1)]); was = x
    q.sort(); return {"e": e, "d": str(d), "t0": a, "m": tick, "q": q}, n, sum(map(len, C.values()))
for part, want in (("new", lambda d: d >= NEW), ("old", lambda d: FIRST <= d < NEW)):
    for s in HIGH + LOW:
        p = OUT / f"min-{part}-{s}.jsonl.gz"
        if p.exists(): continue
        rows, calls, candles, bad = [], 0, 0, 0
        for l in gzip.open(SRC / f"events-{s}.jsonl.gz", "rt"):
            r = json.loads(l); d = date.fromisoformat(r["d"])
            if want(d): x, n, c = event(s, r["e"], d, [m["t"] for m in r["m"]]); rows.append(x); calls += n; candles += c; bad += not x["q"]
        p.write_bytes(gzip.compress("\n".join(json.dumps(r, separators=(",", ":")) for r in rows).encode())); say(part, s, len(rows), "events,", calls, "requests,", candles, "candles,", sum(len(r["q"]) for r in rows), "changes, empty", bad, "|", p.stat().st_size // 1024, "KB")
say("done")
