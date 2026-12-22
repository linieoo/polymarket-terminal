"""Every taker trade of the 15- and 5-minute windows of ETH, SOL, XRP (and BTC's 15-minute ones) between two times, to compare with v18, v18b, v18c, v20.
short1.py OUT FROM TO     (UTC, like 2026-12-22T08:30)   -> short-<FROM>.json.gz; about 2 minutes, 4 requests a second, read-only"""
import datetime as dt, gzip, json, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

OUT = Path(sys.argv[1]); a, b = (int(dt.datetime.fromisoformat(x + "+00:00").timestamp()) for x in sys.argv[2:4]); b = min(b, int(time.time()) - 60)
G, D, B, NY = "https://gamma-api.polymarket.com", "https://data-api.polymarket.com", "https://data-api.binance.vision/api/v3/klines", ZoneInfo("America/New_York")
NAME = {"btc": "bitcoin", "eth": "ethereum", "sol": "solana", "xrp": "xrp"}; last = [0.0]


def get(u):
    for i in range(6):
        w = 0.25 - (time.time() - last[0])
        if w > 0: time.sleep(w)
        last[0] = time.time()
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "polysim-research", "Accept-Encoding": "gzip"}), timeout=30); x = r.read()
            return json.loads(gzip.decompress(x) if r.headers.get("Content-Encoding") == "gzip" else x)
        except urllib.error.HTTPError as e:
            if e.code in (400, 404, 410, 422): return []
            time.sleep(4 * (i + 1))
        except Exception: time.sleep(4 * (i + 1))
    return []


def trades(cond, t0, t1):
    cur = None; out = []
    for _ in range(12):
        r = get(D + "/v2/trades?" + urllib.parse.urlencode({"condition": cond, **({"cursor": cur} if cur else {"limit": 1000})})); r = r if isinstance(r, dict) else {}; old = False
        for x in r.get("data") or []:
            ts = int(x.get("timestamp") or x.get("block_timestamp") or 0); old |= ts < t0
            if t0 <= ts < t1: out.append([ts, x.get("outcome"), x.get("side"), x.get("price"), x.get("size"), (x.get("proxy_wallet") or x.get("proxyWallet") or "")[:12]])
        p = r.get("pagination") or {}; cur = p.get("next_cursor")
        if old or not cur or not p.get("has_more"): break
    return out


M = []
for c, kinds in (("eth", (900, 300)), ("sol", (900, 300)), ("xrp", (900, 300)), ("btc", (900,))):
    for n in kinds:
        W = {f"{c}-updown-{n // 60}m-{t}": t for t in range((a + n - 1) // n * n, b - n + 1, n)}; K = list(W)
        for i in range(0, len(K), 20):
            for ev in get(G + "/events?limit=50&" + "&".join("slug=" + s for s in K[i:i + 20])):
                if ev.get("slug") not in W: continue
                t = W[ev["slug"]]; md = ev.get("eventMetadata") or {}
                for m in ev.get("markets") or []:
                    if m.get("conditionId"): M.append(dict(kind=f"{n // 60}m", coin=c, start=t, end=t + n, slug=m.get("slug"), prices=m.get("outcomePrices"), ptb=md.get("priceToBeat"), tokens=m.get("clobTokenIds"), closed=m.get("closed"), trades=trades(m["conditionId"], t, t + n)))
f = OUT / f"short-{sys.argv[2].replace(':', '')}.json.gz"
with gzip.open(f, "wt") as g: json.dump(dict(a=a, b=b, markets=M), g)
print("done", f.name, len(M), "markets", sum(len(m["trades"]) for m in M), "trades")
