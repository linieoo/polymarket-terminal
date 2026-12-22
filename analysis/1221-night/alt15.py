"""Every taker trade of the 15-minute windows of ETH, SOL, XRP (then DOGE, BNB, HYPE), 21 Dec 2026 back to 18 Nov.
Public APIs, read-only, about 3 requests a second. Resumable: one file per coin and day. A coin without such windows is dropped after its first two days.    alt15.py OUT (same folder as alt5.py)"""
import csv, datetime as dt, gzip, io, json, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
import zstandard

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
G, D = "https://gamma-api.polymarket.com", "https://data-api.polymarket.com"
day = lambda m, d: int(dt.datetime(2026, m, d, tzinfo=dt.timezone.utc).timestamp()); last = [0.0]


def log(*a): print(time.strftime("%H:%M:%S", time.gmtime()), *a, flush=True)


def get(u):
    for i in range(6):
        w = 0.3 - (time.time() - last[0])
        if w > 0: time.sleep(w)
        last[0] = time.time()
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "polysim-research", "Accept-Encoding": "gzip"}), timeout=30)
            b = r.read()
            return json.loads(gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b)
        except urllib.error.HTTPError as e:
            log("http", e.code, u[:120])
            if e.code in (400, 404, 410, 422): raise
            time.sleep(5 * (i + 1))
        except Exception as e: log("err", repr(e)[:100]); time.sleep(5 * (i + 1))
    raise RuntimeError("gave up " + u[:150])


empty = {}
for d0, coin, tag, step, every in [(d, c, "15m", 900, 1) for a, z, cs in ((21, 10, ("eth", "sol", "xrp")), (21, 14, ("doge", "bnb", "hype")), (9, -12, ("eth", "sol", "xrp"))) for d in range(day(12, 1) + (a - 1) * 86400, day(12, 1) + (z - 1) * 86400 - 1, -86400) for c in cs]:  # newest days first
    if True:
        name = OUT / f"alt-{coin}-{tag}-{time.strftime('%Y%m%d', time.gmtime(d0))}.csv.zst"
        if name.exists() or empty.get((coin, tag), 0) >= 2: continue
        st = list(range(d0, d0 + 86400, step))[(d0 // 86400) % every::every]; b = io.StringIO(); cw = csv.writer(b); cw.writerow(["start", "ts", "outcome", "side", "price", "size", "k", "final"]); nw = nt = 0
        for i in range(0, len(st), 20):
            try: ev = get(G + "/events?limit=50&" + "&".join(f"slug={coin}-updown-{tag}-{t}" for t in st[i:i + 20]))
            except Exception as e: log("events", str(e)[:100]); continue
            if not ev and i == 40 and nw == 0: break
            for e in ev:
                m = (e.get("markets") or [{}])[0]; md = e.get("eventMetadata") or {}; t0 = int(e["slug"].rsplit("-", 1)[1]); end = t0 + step; cur = None
                if not m.get("conditionId"): continue
                nw += 1; first = True
                for page in range(8):
                    try: r = get(D + "/v2/trades?" + urllib.parse.urlencode({"condition": m["conditionId"], **({"cursor": cur} if cur else {"limit": 1000})}))
                    except Exception as x: log("trades", e["slug"], str(x)[:100]); break
                    old = False
                    for x in r.get("data") or []:
                        ts = int(x.get("timestamp") or x.get("block_timestamp") or 0)
                        if ts < t0: old = True
                        elif ts < end: cw.writerow([t0, ts, x.get("outcome"), x.get("side"), x.get("price"), x.get("size"), md.get("priceToBeat") if first else "", md.get("finalPrice") if first else ""]); first = False; nt += 1
                    p = r.get("pagination") or {}; cur = p.get("next_cursor")
                    if old or not cur or not p.get("has_more"): break
        if not nw: empty[(coin, tag)] = empty.get((coin, tag), 0) + 1; log(name.name, "no windows"); continue
        name.write_bytes(zstandard.ZstdCompressor(level=12).compress(b.getvalue().encode())); log(name.name, nw, "windows", nt, "trades")
log("done")
