"""Every taker's trade in the temperature markets, newest days first (Polymarket's public data API, read only, on the server).   wxtrades.py OUT [REQUESTS A SECOND] [DAYS]
Needs OUT/wx-events.jsonl.zst from wxcut.py. One file per end day: ev,mk (numbers in the events file),yes,buy,price,size,ts,wallet (first 10 digits). Goes on where it stopped."""
import collections, gzip, io, json, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
import zstandard
OUT = Path(sys.argv[1]); RATE = float(sys.argv[2]) if len(sys.argv) > 2 else 6.; DAYS = int(sys.argv[3]) if len(sys.argv) > 3 else 999; last = [0.]; calls = [0]
def say(*a): print(time.strftime("%H:%M:%S", time.gmtime()), *a, flush=True)
def get(path, params):
    u = "https://data-api.polymarket.com" + path + "?" + urllib.parse.urlencode(params)
    for i in range(6):
        w = 1 / RATE - (time.time() - last[0])
        if w > 0: time.sleep(w)
        last[0] = time.time(); calls[0] += 1
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "polysim-research", "Accept-Encoding": "gzip"}), timeout=40); b = r.read()
            return json.loads(gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b)
        except urllib.error.HTTPError as e:
            if e.code in (400, 404, 410, 422): say("http", e.code, u[:160], e.read()[:200]); raise
            time.sleep(4 * (i + 1))
        except Exception as e: say("again:", repr(e)[:90]); time.sleep(4 * (i + 1))
    raise RuntimeError("gave up " + u[:150])
def main():
    E = [json.loads(l) for l in zstandard.ZstdDecompressor().decompress((OUT / "wx-events.jsonl.zst").read_bytes(), max_output_size=1 << 31).splitlines()]; days = collections.defaultdict(list)
    for i, e in enumerate(E): days[(e.get("endDate") or "")[:10]].append(i)
    today = time.strftime("%Y-%m-%d", time.gmtime()); shown = False
    for d in sorted((d for d in days if d and d <= today), reverse=True)[:DAYS]:
        name = OUT / f"wx-trades-{d.replace('-', '')}.csv.zst"
        if name.exists() and d < today: continue
        o = io.StringIO(); o.write("ev,mk,yes,buy,price,size,ts,wallet\n"); n = 0; usd = 0.
        for i in days[d]:
            e = E[i]; tok = {}; cond = None
            for j, m in enumerate(e.get("markets") or []):
                t = m.get("clobTokenIds"); t = json.loads(t) if isinstance(t, str) else (t or [])
                for y, x in enumerate(t[:2]): tok[str(x)] = (j, 1 - y)
            cur = None
            for page in range(60):
                try: r = get("/v2/trades", {"event_id": e["id"], "limit": 1000, **({"cursor": cur} if cur else {})})
                except Exception as x: say(e["slug"], str(x)[:100]); break
                rows = r.get("data") or []
                if rows and not shown: say("a raw row:", json.dumps(rows[0])[:900]); shown = True
                for x in rows:
                    a = next((str(x[k]) for k in ("asset", "asset_id", "token_id", "tokenId", "position_id", "token") if x.get(k)), None); k = tok.get(a)
                    if k is None: k = (-1, 1 if str(x.get("outcome", "")).lower() == "yes" else 0)
                    w = next((x[q] for q in ("proxy_wallet", "user_id", "proxyWallet", "wallet", "user", "address") if isinstance(x.get(q), str) and x[q].startswith("0x")), "")
                    ts = x.get("timestamp") or x.get("block_timestamp") or 0; p, s = float(x.get("price") or 0), float(x.get("size") or 0)
                    o.write(f"{i},{k[0]},{k[1]},{int(str(x.get('side')).upper() == 'BUY')},{p:.4g},{s:.2f},{int(ts)},{w[2:12]}\n"); n += 1; usd += p * s
                pg = r.get("pagination") or {}; cur = pg.get("next_cursor")
                if not rows or not cur or not pg.get("has_more"): break
        b = zstandard.ZstdCompressor(level=12).compress(o.getvalue().encode()); name.write_bytes(b); say(d, len(days[d]), "markets", n, "trades", f"${usd:,.0f}", f"{len(b)/1e6:.1f} MB,", calls[0], "requests so far")
    say("done")
main()
