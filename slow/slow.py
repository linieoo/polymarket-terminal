"""Part 2: the slower crypto price markets (not 5m/15m) on Polymarket, public APIs, paced. Read-only.
    slow.py OUT [open|closed|dvol|trades]..."""
import csv, datetime as dt, gzip, io, json, sys, time, urllib.parse, urllib.request
from pathlib import Path
import zstandard

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
STEPS = sys.argv[2:] or ["open", "closed", "dvol", "trades"]
G, D, C = "https://gamma-api.polymarket.com", "https://data-api.polymarket.com", "https://clob.polymarket.com"
NOV1 = int(dt.datetime(2026, 11, 1, tzinfo=dt.timezone.utc).timestamp())
last = [0.0]


def log(*a):
    print(time.strftime("%H:%M:%S", time.gmtime()), *a, flush=True)


def get(url, **q):
    q = {k: v for k, v in q.items() if v is not None}
    u = url + ("?" + urllib.parse.urlencode(q) if q else "")
    for i in range(6):
        w = 0.3 - (time.time() - last[0])
        if w > 0: time.sleep(w)
        last[0] = time.time()
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "polysim-research", "Accept-Encoding": "gzip"}), timeout=30)
            b = r.read()
            if r.headers.get("Content-Encoding") == "gzip": b = gzip.decompress(b)
            return json.loads(b)
        except urllib.error.HTTPError as e:
            ra = e.headers.get("Retry-After"); log("http", e.code, u[:140], "retry-after", ra)
            if e.code in (400, 404, 410, 422): raise
            time.sleep(float(ra) if ra and ra.replace(".", "").isdigit() else 5 * (i + 1))
        except Exception as e:
            log("err", repr(e)[:120], u[:120]); time.sleep(5 * (i + 1))
    raise RuntimeError("gave up " + u[:150])


def zsave(name, text):
    (OUT / name).write_bytes(zstandard.ZstdCompressor(level=12).compress(text.encode()))


COINS = {"btc": ("bitcoin", "btc"), "eth": ("ethereum", "eth"), "sol": ("solana", "sol"), "xrp": ("xrp",)}


def classify(slug, title):
    s = slug.lower(); t = (title or "").lower()
    coin = next((c for c, ws in COINS.items() if any(w in s.split("-") or w in t.split() for w in ws)), None)
    if coin is None or "-5m-" in s or "-15m-" in s or "updown-5m" in s or "updown-15m" in s: return None, coin
    if "updown-4h" in s or "4h" in s.split("-"): kind = "4h"
    elif "up-or-down" in s or "updown" in s:
        kind = "hourly" if any(x in s for x in ("am-et", "pm-et")) or "1h" in s.split("-") else "daily"
    elif "-above-" in s: kind = "above"
    elif "-price-on-" in s or "between" in s: kind = "between"
    elif "hit" in s.split("-") or "reach" in s.split("-"): kind = "hit"
    else: kind = None
    return kind, coin


def rows_of(e, book):
    kind, coin = classify(e["slug"], e.get("title"))
    if not kind: return []
    out = []
    for m in e.get("markets") or []:
        r = {"kind": kind, "coin": coin, "event": e["slug"], "market": m.get("slug"), "question": m.get("question"), "condition": m.get("conditionId"),
             "tokens": json.loads(m["clobTokenIds"]) if isinstance(m.get("clobTokenIds"), str) else m.get("clobTokenIds"),
             "outcomes": m.get("outcomes"), "start": m.get("startDate") or e.get("startDate"), "end": m.get("endDate") or e.get("endDate"),
             "liquidity": m.get("liquidityNum") or m.get("liquidityClob") or m.get("liquidity"), "volume": m.get("volumeNum"), "volume24h": m.get("volume24hr"),
             "fee_schedule": m.get("feeSchedule"), "fees_enabled": m.get("feesEnabled"), "tick": m.get("orderPriceMinTickSize"), "min_size": m.get("orderMinSize"),
             "rewards_min_size": m.get("rewardsMinSize"), "rewards_max_spread": m.get("rewardsMaxSpread"), "neg_risk": m.get("negRisk"),
             "resolution": (m.get("description") or e.get("description") or "")[:600], "resolution_source": m.get("resolutionSource")}
        if book: r.update(best_bid=m.get("bestBid"), best_ask=m.get("bestAsk"), spread=m.get("spread"), last=m.get("lastTradePrice"))
        else: r.update(outcome_prices=m.get("outcomePrices"), closed_time=m.get("closedTime"), uma=m.get("umaResolutionStatus"))
        out.append(r)
    return out


def events(**q):
    off = 0
    while True:
        d = get(G + "/events", limit=100, offset=off, **q)
        yield from d
        if len(d) < 100 or off > 1900: return
        off += 100


if "open" in STEPS:
    rew = {}
    cur = ""
    while True:
        d = get(C + "/rewards/markets/current", next_cursor=cur or None)
        for x in d.get("data") or []: rew[x["condition_id"]] = {k: x.get(k) for k in ("rewards_max_spread", "rewards_min_size", "native_daily_rate", "total_daily_rate")}
        cur = d.get("next_cursor")
        if not cur or cur == "LTE=": break
    rows = []
    for e in events(closed="false", tag_slug="crypto-prices"):
        for r in rows_of(e, True):
            r["rewards"] = rew.get(r["condition"]); rows.append(r)
    (OUT / "open.json").write_text(json.dumps(rows))
    log("open", len(rows), "markets", {k: sum(1 for r in rows if r["kind"] == k) for k in ("hourly", "4h", "daily", "above", "between", "hit")})

if "closed" in STEPS:
    rows, day = [], dt.date(2026, 11, 1)
    while day <= dt.date.today():
        nxt = day + dt.timedelta(days=2)
        for e in events(closed="true", tag_slug="crypto-prices", end_date_min=day.isoformat(), end_date_max=nxt.isoformat()):
            rows += rows_of(e, False)
        log("closed", day, len(rows)); day = nxt
    seen, uniq = set(), []
    for r in rows:
        if r["market"] not in seen: seen.add(r["market"]); uniq.append(r)
    zsave("markets.jsonl.zst", "\n".join(json.dumps(r) for r in uniq) + "\n")
    log("closed", len(uniq), "markets")

if "dvol" in STEPS:
    b = io.StringIO(); cw = csv.writer(b); cw.writerow(["coin", "ts", "open", "high", "low", "close"])
    t0, t1 = int(dt.datetime(2026, 10, 1, tzinfo=dt.timezone.utc).timestamp() * 1000), int(time.time() * 1000)
    for c in ("BTC", "ETH"):
        a = t0
        while a < t1:
            z = min(a + 30 * 86400_000, t1)
            d = get("https://www.deribit.com/api/v2/public/get_volatility_index_data", currency=c, start_timestamp=a, end_timestamp=z, resolution="3600")
            for x in d["result"]["data"]: cw.writerow([c, x[0] // 1000, *x[1:]])
            a = z
    (OUT / "dvol.csv").write_text(b.getvalue()); log("dvol done")

if "trades" in STEPS:
    mk = [json.loads(l) for l in zstandard.ZstdDecompressor().stream_reader(open(OUT / "markets.jsonl.zst", "rb")).read().decode().splitlines() if l]
    now = time.time()
    for kind, since in (("above", NOV1), ("between", NOV1), ("hit", NOV1), ("daily", NOV1), ("hourly", now - 14 * 86400), ("4h", now - 14 * 86400)):
        for coin in ("btc", "eth"):
            name = f"trades-{kind}-{coin}.csv.zst"
            if (OUT / name).exists(): continue
            ms = [m for m in mk if m["kind"] == kind and m["coin"] == coin and m["condition"]
                  and dt.datetime.fromisoformat(m["end"].replace("Z", "+00:00")).timestamp() >= since]
            b = io.StringIO(); cw = csv.writer(b); cw.writerow(["market", "ts", "outcome", "side", "price", "size", "wallet"])
            t0, n = time.time(), 0
            for m in ms:
                if time.time() - t0 > 5400: log(name, "stopped after 90 min at", n, "of", len(ms)); break
                cur = None
                while True:
                    try: d = get(D + "/v2/trades", condition=m["condition"], limit=1000 if cur is None else None, cursor=cur)
                    except Exception as e: log("trades", m["market"], str(e)[:100]); break
                    for x in d.get("data") or []:
                        cw.writerow([m["market"], x.get("timestamp") or x.get("block_timestamp"), x.get("outcome"), x.get("side"), x.get("price"), x.get("size"), x.get("proxy_wallet") or x.get("proxyWallet")])
                    cur = d.get("pagination", {}).get("next_cursor")
                    if not cur or not d.get("pagination", {}).get("has_more"): break
                n += 1
            zsave(name, b.getvalue()); log(name, n, "markets")
log("done", STEPS)
