"""All hourly, 4-hour and daily BTC/ETH Up/Down markets since 1 Nov: official start/end price, result, volume and every trade.
Public APIs, read-only, paced to about 3 requests a second.    updown.py OUT"""
import csv, datetime as dt, gzip, io, json, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
import zstandard

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
G, D = "https://gamma-api.polymarket.com", "https://data-api.polymarket.com"
T0 = int(dt.datetime(2026, 11, 1, tzinfo=dt.timezone.utc).timestamp()); last = [0.0]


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


def zsave(name, text): (OUT / name).write_bytes(zstandard.ZstdCompressor(level=12).compress(text.encode()))


J = lambda x: json.loads(x) if isinstance(x, str) else x
rows, now = [], int(time.time())
for coin in ("btc", "eth"):
    for tag, step, phase in (("1h", 3600, 0), ("4h", 14400, 3600), ("1d", 86400, 61200)):
        st = [t for t in range((T0 - phase) // step * step + phase, now - step - 600, step)]
        slugs = [f"{coin}-updown-{tag}-{t}" for t in st]; n0 = len(rows)
        for i in range(0, len(slugs), 20):
            try: ev = get(G + "/events?limit=50&" + "&".join("slug=" + s for s in slugs[i:i + 20]))
            except Exception as e: log("events", str(e)[:100]); continue
            for e in ev:
                m = (e.get("markets") or [{}])[0]; md = e.get("eventMetadata") or {}
                rows.append({"kind": tag, "coin": coin, "slug": e["slug"], "start": int(e["slug"].rsplit("-", 1)[1]), "step": step, "condition": m.get("conditionId"), "outcomes": J(m.get("outcomes")),
                             "prices": J(m.get("outcomePrices")), "closed": m.get("closedTime"), "volume": m.get("volumeNum"), "k": md.get("priceToBeat"), "final": md.get("finalPrice"), "tokens": J(m.get("clobTokenIds"))})
        log(coin, tag, len(slugs), "windows,", len(rows) - n0, "found")
try:      # what the exchange itself says takers pay, one token per kind
    ex = {f"{r['coin']}-{r['kind']}": r["tokens"][0] for r in rows if r["tokens"]}
    for e in get(G + "/events?closed=false&tag_slug=crypto-prices&limit=100&order=volume24hr&ascending=false"):
        k = next((x for x in ("above", "price-on", "hit", "updown-5m", "updown-15m") if x in e["slug"]), None)
        if k and k not in ex and e.get("markets"): ex[k] = J(e["markets"][0]["clobTokenIds"])[0]
    for k, t in ex.items():
        try: log("fee-rate", k, json.dumps(get("https://clob.polymarket.com/fee-rate?token_id=" + t)))
        except Exception as x: log("fee-rate", k, str(x)[:80])
except Exception as x: log("fee check", repr(x)[:100])
zsave("updown-markets.jsonl.zst", "\n".join(json.dumps(r) for r in rows) + "\n")
for coin in ("btc", "eth"):
    for tag in ("1h", "4h", "1d"):
        name = f"updown-{tag}-{coin}.csv.zst"
        if (OUT / name).exists(): continue
        b = io.StringIO(); cw = csv.writer(b); cw.writerow(["start", "ts", "outcome", "side", "price", "size", "wallet"]); n = 0
        for m in rows:
            if m["coin"] != coin or m["kind"] != tag or not m["condition"]: continue
            cur = None
            while True:
                try: d = get(D + "/v2/trades?" + urllib.parse.urlencode({"condition": m["condition"], **({"cursor": cur} if cur else {"limit": 1000})}))
                except Exception as e: log("trades", m["slug"], str(e)[:100]); break
                for x in d.get("data") or []: cw.writerow([m["start"], x.get("timestamp") or x.get("block_timestamp"), x.get("outcome"), x.get("side"), x.get("price"), x.get("size"), (x.get("proxy_wallet") or x.get("proxyWallet") or "")[:12]])
                p = d.get("pagination") or {}; cur = p.get("next_cursor")
                if not cur or not p.get("has_more"): break
            n += 1
        zsave(name, b.getvalue()); log(name, n, "markets")
log("done")
