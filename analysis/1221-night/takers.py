"""Every taker trade of the last four minutes of BTC 15m windows (all) and 5m windows (every third) from 1 Nov to 14 Dec 2026.
Public APIs, read-only, about 3 requests a second. Resumable: one file per day.    takers.py OUT"""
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


J = lambda x: json.loads(x) if isinstance(x, str) else x
for d0 in range(day(12, 14), day(11, 1) - 1, -86400):  # newest days first
    for tag, step, every in (("15m", 900, 1), ("5m", 300, 3)):
        name = OUT / f"takers-{tag}-{time.strftime('%Y%m%d', time.gmtime(d0))}.csv.zst"
        if name.exists(): continue
        st = list(range(d0, d0 + 86400, step))[(d0 // 86400) % every::every]; b = io.StringIO(); cw = csv.writer(b); cw.writerow(["start", "ts", "outcome", "side", "price", "size", "k", "final"]); nw = nt = 0
        for i in range(0, len(st), 20):
            try: ev = get(G + "/events?limit=50&" + "&".join(f"slug=btc-updown-{tag}-{t}" for t in st[i:i + 20]))
            except Exception as e: log("events", str(e)[:100]); continue
            for e in ev:
                m = (e.get("markets") or [{}])[0]; md = e.get("eventMetadata") or {}; t0 = int(e["slug"].rsplit("-", 1)[1]); end = t0 + step; cur = None
                if not m.get("conditionId"): continue
                nw += 1; first = True
                for page in range(8):
                    try: r = get(D + "/v2/trades?" + urllib.parse.urlencode({"condition": m["conditionId"], **({"cursor": cur} if cur else {"limit": 1000})}))
                    except Exception as x: log("trades", e["slug"], str(x)[:100]); break
                    rows = r.get("data") or []; old = False
                    for x in rows:
                        ts = int(x.get("timestamp") or x.get("block_timestamp") or 0)
                        if ts < end - 250: old = True
                        elif ts < end: cw.writerow([t0, ts, x.get("outcome"), x.get("side"), x.get("price"), x.get("size"), md.get("priceToBeat") if first else "", md.get("finalPrice") if first else ""]); first = False; nt += 1
                    p = r.get("pagination") or {}; cur = p.get("next_cursor")
                    if old or not cur or not p.get("has_more"): break
        name.write_bytes(zstandard.ZstdCompressor(level=12).compress(b.getvalue().encode())); log(name.name, nw, "windows", nt, "trades")
log("done")
