"""The same question on Kalshi and Polymarket, minute by minute: Kalshi's bid and ask, Polymarket's price and real trades.  Public data, read only, no account.
pairmin.py PAIRS.json.gz OUTDIR [MINUTES]    goes on where it stopped; two threads, one for each exchange, both stop after MINUTES (default 25)
a pair may bring its Kalshi markets along ("m") and the length of a candle in minutes ("per", 1 when missing); events in Kalshi's archive are read market by market
OUTDIR/kalshi.jsonl.gz: {"k","m":[[ticker, name, result, strike type, floor, cap, volume, open, close]],"t0","q":[[minutes after t0, market, bid c, ask c, last price c, contracts], ...]} (changes and traded minutes only)
OUTDIR/poly.jsonl.gz: {"slug","p":[{"c": condition, "h":[[seconds, price of the first outcome]], "tr":[[seconds, price of the first outcome, shares, 1 = taker went for the first outcome, wallet]], "cut": more trades existed}]}"""
import sys, json, gzip, time, threading, urllib.request, urllib.error, urllib.parse
from datetime import datetime, timezone
from pathlib import Path
X = json.load(gzip.open(sys.argv[1], "rt")); OUT = Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True); STOP = time.time() + 60 * float(sys.argv[3] if len(sys.argv) > 3 else 25)
K = "https://api.elections.kalshi.com/trade-api/v2"; D = "https://data-api.polymarket.com/v2"
def say(*x): print(datetime.now(timezone.utc).strftime("%H:%M:%S"), *x, flush=True)
class Site:
    def __init__(self, base, pause): self.base, self.pause, self.last, self.n = base, pause, 0., 0
    def get(self, path, **q):
        url = self.base + path + ("?" + urllib.parse.urlencode(q) if q else "")
        for k in range(6):
            time.sleep(max(0, self.last + self.pause - time.time())); self.last = time.time(); self.n += 1
            try:
                r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (research)", "Accept": "application/json", "Accept-Encoding": "gzip"}), timeout=40); b = r.read()
                return json.loads(gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b)
            except urllib.error.HTTPError as e:
                if e.code in (400, 404, 410, 422): return {"error": e.code, "text": e.read()[:200].decode("utf8", "replace")}
                time.sleep(2 + 3 * k)
            except Exception: time.sleep(2 + 2 * k)
        return {"error": "gave up"}
def cents(x):
    if not x: return None
    v = x.get("close_dollars")
    if v is not None: return round(float(v) * 100, 1)
    v = x.get("close"); return None if v is None else round(float(v) * (100 if isinstance(v, str) else 1), 1)
def done(p, key): return {json.loads(l)[key] for l in gzip.open(p, "rt")} if p.exists() else set()
def kalshi():
    S = Site(K, .24); p = OUT / "kalshi.jsonl.gz"; had = done(p, "k"); n = bad = 0
    with gzip.open(p, "at") as f:
        for x in X:
            if x["k"] in had or time.time() > STOP: continue
            if x.get("m"): m9 = x["m"]
            else:
                r = S.get("/events/" + x["k"], with_nested_markets="true"); e = r.get("event") or {}; M = e.get("markets") or r.get("markets") or []
                if not M: bad += 1; say("no markets", x["k"], str(r)[:120]) if bad < 8 else None; continue
                m9 = [[m["ticker"], m.get("yes_sub_title"), m.get("result"), m.get("strike_type"), m.get("floor_strike"), m.get("cap_strike"), float(m.get("volume_fp") or 0), m.get("open_time"), m.get("close_time")] for m in M]
            T = [m[0] for m in m9]; C = [{} for _ in T]; a, b, per = x["a"], x["b"], x.get("per", 1); step = max(60 * per * (4800 // len(T)), 3600); s = a
            while s < b:
                r = S.get(f"/series/{x['ks']}/events/{x['k']}/candlesticks", start_ts=s, end_ts=min(s + step, b), period_interval=per)
                if s == a and not any(r.get("market_candlesticks") or []) and not any(S.get(f"/series/{x['ks']}/events/{x['k']}/candlesticks", start_ts=max(a, b - step), end_ts=b, period_interval=per).get("market_candlesticks") or []): break      # nothing at either end: it's in the archive
                for t, L in zip(r.get("market_tickers") or [], r.get("market_candlesticks") or []):
                    if t in T:
                        for c in L or []: C[T.index(t)][c["end_period_ts"]] = c
                end = min(s + step, b); adj = r.get("adjusted_end_ts"); s = int(adj) if adj and s < int(adj) < end else end
            if not any(C):
                for j, t in enumerate(T):
                    for s in range(a, b, 60 * per * 4800):
                        r = S.get(f"/historical/markets/{t}/candlesticks", start_ts=s, end_ts=min(s + 60 * per * 4800, b), period_interval=per)
                        for c in r.get("candlesticks") or []: C[j][c["end_period_ts"]] = c
                if not any(C): bad += 1; say("no candles", x["k"], str(r)[:200]) if bad < 8 else None
            q = []
            for j, c in enumerate(C):
                was = None
                for ts, k in sorted(c.items()):
                    y = (cents(k.get("yes_bid")), cents(k.get("yes_ask"))); v = float(k.get("volume_fp") or k.get("volume") or 0)
                    if y != was or v: q.append([(ts - a) // 60, j, y[0], y[1], cents(k.get("price")), round(v, 1)]); was = y
            q.sort(); f.write(json.dumps({"k": x["k"], "m": m9, "t0": a, "q": q}, separators=(",", ":")) + "\n"); n += 1; had.add(x["k"])
            if n % 100 == 0: say("Kalshi", n, "events", S.n, "requests"); f.flush()
    say("DONE Kalshi", n, "events", S.n, "requests", bad, "bad")
def poly():
    S = Site(D, .17); p = OUT / "poly.jsonl.gz"; had = done(p, "slug"); n = bad = 0; shown = False
    with gzip.open(p, "at") as f:
        for x in X:
            if x["slug"] in had or time.time() > STOP: continue
            R = []
            for m in x["p"]:
                yes = str(m["t"][0]); r = {} if x["b"] < time.time() - 8 * 86400 else S.get("/prices-history", token_id=yes, start=x["a"], end=x["b"], bucket_seconds=60); h = [[int(z["timestamp"]), round(float(z["price"]), 4)] for z in r.get("data") or []][:-1]; tr, cur, cut = [], None, False
                if "error" in r and bad < 8: bad += 1; say("prices", x["slug"], str(r)[:200])
                for page in range(6):
                    r = S.get("/trades", condition=m["c"], limit=1000, **({"cursor": cur} if cur else {})); rows = r.get("data") or []
                    if rows and not shown: shown = True; say("a raw trade:", json.dumps(rows[0])[:700])
                    for z in rows:
                        first = str(z.get("token_id") or z.get("asset") or "") == yes; buy = str(z.get("side")).upper() == "BUY"; pr = float(z["price"]); w = next((z[q] for q in ("proxy_wallet", "user_id", "proxyWallet", "wallet", "user") if isinstance(z.get(q), str) and z[q].startswith("0x")), "")
                        tr.append([int(z["timestamp"]), round(pr if first else 1 - pr, 4), round(float(z["size"]), 1), int(first == buy), w[2:10]])
                    pg = r.get("pagination") or {}; cur = pg.get("next_cursor")
                    if not rows or not cur or not pg.get("has_more") or tr[-1][0] < x["a"]: break
                else: cut = True
                R.append({"c": m["c"], "h": h, "tr": tr, "cut": cut})
            f.write(json.dumps({"slug": x["slug"], "p": R}, separators=(",", ":")) + "\n"); n += 1
            if n % 100 == 0: say("Polymarket", n, "events", S.n, "requests"); f.flush()
    say("DONE Polymarket", n, "events", S.n, "requests", bad, "bad")
if __name__ == "__main__":
    t = [threading.Thread(target=g) for g in (kalshi, poly)]
    for z in t: z.start()
    for z in t: z.join()
    say("ALL DONE", {p.name: p.stat().st_size for p in OUT.iterdir()})
