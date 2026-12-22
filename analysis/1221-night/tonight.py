"""What real takers got in the markets our hourly and slow bots watch, between two times, plus Binance's seconds, to compare with the bots' own fills.
tonight.py OUT FROM TO     (UTC, like 2026-12-22T03:00)   -> tonight-<FROM>.json.gz"""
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


ends = [e for e in range(a // 3600 * 3600 + 3600, b + 7200, 3600)]; sl = {}
for c in ("btc", "eth"):
    for e in ends:
        d = dt.datetime.fromtimestamp(e, NY); sl[f"{NAME[c]}-above-on-{d:%B}-{d.day}-{d.year}-{d.hour % 12 or 12}{d:%p}-et".lower()] = ("strikes", c, e)
for c in NAME:
    for e in ends: sl[f"{c}-updown-1h-{e - 3600}"] = ("1h", c, e)
for e in ends:
    if dt.datetime.fromtimestamp(e, NY).hour % 4 == 0: sl[f"btc-updown-4h-{e - 14400}"] = ("4h", "btc", e)
noon = [e for e in ends if dt.datetime.fromtimestamp(e, NY).hour == 12]
for e in noon:
    d = dt.datetime.fromtimestamp(e, NY)
    for c, n in NAME.items():
        for form in ("{n}-above-on-{m}-{d}-{y}", "{n}-above-on-{m}-{d}", "{n}-price-on-{m}-{d}-{y}", "{n}-price-on-{m}-{d}"): sl[form.format(n=n, m=f"{d:%B}".lower(), d=d.day, y=d.year)] = ("noon", c, e)
        sl[f"{c}-updown-1d-{int((d - dt.timedelta(days=1)).replace(hour=12).timestamp())}"] = ("noon", c, e)
K = list(sl); M = []
for i in range(0, len(K), 20):
    for ev in get(G + "/events?limit=50&" + "&".join("slug=" + s for s in K[i:i + 20])):
        if ev.get("slug") not in sl: continue
        kind, c, e = sl[ev["slug"]]; md = ev.get("eventMetadata") or {}
        for m in ev.get("markets") or []:
            if (m.get("volumeNum") or 0) < 5 or not m.get("conditionId"): continue
            t = trades(m["conditionId"], max(a, e - 10800), min(b, e))
            if t: M.append(dict(kind=kind, coin=c, end=e, slug=m.get("slug"), q=m.get("question"), prices=m.get("outcomePrices"), ptb=md.get("priceToBeat"), tokens=m.get("clobTokenIds"), closed=m.get("closed"), trades=t))
S = {}
for c in NAME:
    x = {}
    for t in range(a - 14400, b, 1000):
        for r in get(f"{B}?symbol={c.upper()}USDT&interval=1s&startTime={t * 1000}&limit=1000"): x[int(r[0]) // 1000] = float(r[4])
    S[c] = x
f = OUT / f"tonight-{sys.argv[2].replace(':', '')}.json.gz"
with gzip.open(f, "wt") as g: json.dump(dict(a=a, b=b, markets=M, sec=S), g)
print("done", f.name, len(M), "markets", sum(len(m["trades"]) for m in M), "trades,", {c: len(x) for c, x in S.items()}, "seconds")
