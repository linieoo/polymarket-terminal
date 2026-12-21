"""Part 1: top crypto traders on Polymarket (public data API), politely paced. Read-only."""
import csv, gzip, io, json, sys, time, urllib.parse, urllib.request
from pathlib import Path
import zstandard

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
D, G = "https://data-api.polymarket.com", "https://gamma-api.polymarket.com"
SINCE = 1797285600  # 14 Dec 2026 22:00 UTC
NAMES = ["Bonereaper", "BoneOhio", "0xAAAAA", "DoggyStyle"]
PREFIX = "0x50f7"
EXTRA = {"0x50f7": "0xee65685de42f8de9a03b4c53ee77d56a20d2cfc9"}  # display name 0x50f7 (profile search)
last = [0.0]


def log(*a):
    print(time.strftime("%H:%M:%S", time.gmtime()), *a, flush=True)


def get(url, **q):
    q = {k: v for k, v in q.items() if v is not None}
    u = url + ("?" + urllib.parse.urlencode(q) if q else "")
    for i in range(6):
        w = 0.35 - (time.time() - last[0])
        if w > 0: time.sleep(w)
        last[0] = time.time()
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "polysim-research", "Accept-Encoding": "gzip"}), timeout=30)
            b = r.read()
            if r.headers.get("Content-Encoding") == "gzip": b = gzip.decompress(b)
            return json.loads(b)
        except urllib.error.HTTPError as e:
            ra = e.headers.get("Retry-After")
            log("http", e.code, u[:120], "retry-after", ra)
            time.sleep(float(ra) if ra and ra.replace(".", "").isdigit() else 5 * (i + 1))
        except Exception as e:
            log("err", repr(e)[:120], u[:120]); time.sleep(5 * (i + 1))
    raise RuntimeError("gave up " + u[:150])


def zsave(name, text):
    (OUT / name).write_bytes(zstandard.ZstdCompressor(level=12).compress(text.encode()))


# ---- 1a leaderboards
boards = {}
for per in ("day", "week", "month"):
    rows, cur = [], None
    while len(rows) < 100:
        d = get(D + "/v2/leaderboard", time_period=per, category="crypto", sort_by="PNL", limit=50 if cur is None else None, cursor=cur)
        rows += d["data"]; cur = d["pagination"].get("next_cursor")
        if not cur or not d["pagination"].get("has_more"): break
    boards[per] = [{"rank": r["rank"], "wallet": r["user_id"], "name": r.get("user_name"), "x": r.get("x_username"), "pnl": r["pnl"], "volume": r["volume"]} for r in rows[:100]]
    log("board", per, len(boards[per]))
named = {}
for n in NAMES:
    d = get(G + "/public-search", q=n, limit_per_type=10, search_profiles="true")
    for p in d.get("profiles") or []:
        nm = p.get("name") or p.get("pseudonym") or ""
        if nm.lower() == n.lower():
            named[n] = p.get("proxyWallet") or p.get("proxy_wallet"); break
    if n not in named:
        for per in boards:
            for r in boards[per]:
                if (r["name"] or "").lower() == n.lower(): named[n] = r["wallet"]
    log("name", n, named.get(n))
for per in boards:
    for r in boards[per]:
        if r["wallet"].lower().startswith(PREFIX) and PREFIX not in named: named[PREFIX] = r["wallet"]
named.update({k: v for k, v in EXTRA.items() if not named.get(k)})
log("name", PREFIX, named.get(PREFIX))
(OUT / "leaders.json").write_text(json.dumps({"boards": boards, "named": named}, indent=1))

# ---- pick the ten best of the week that trade crypto price markets
def crypto_price(slug):
    s = (slug or "").lower()
    return any(c in s for c in ("btc", "bitcoin", "eth", "ethereum", "sol", "xrp")) and any(k in s for k in ("up-or-down", "updown", "above", "between", "price", "hit", "reach", "dip"))

picked = dict(named)
for r in boards["week"]:
    if sum(1 for k in picked if k not in named) >= 10: break
    if r["wallet"] in picked.values(): continue
    d = get(D + "/v2/activity", user=r["wallet"], limit=100, type="TRADE")
    rows = d.get("data") or []
    share = sum(crypto_price(x.get("slug") or x.get("event_slug")) for x in rows) / max(len(rows), 1)
    log("week", r["rank"], r["name"], f"crypto-price share {share:.2f}")
    if share >= 0.5: picked[r["name"] or r["wallet"]] = r["wallet"]
(OUT / "picked.json").write_text(json.dumps(picked, indent=1))

# ---- 1b activity, 1c stats
COLS = ["ts", "type", "slug", "outcome", "side", "price", "size", "usdc", "tx", "role", "asset", "condition"]
stats = {}
for name, w in picked.items():
    if not w: continue
    safe = "".join(c if c.isalnum() else "_" for c in name)[:40]
    rows, cur, start = [], None, SINCE
    while True:
        d = get(D + "/v2/activity", user=w, limit=1000 if cur is None else None, cursor=cur, start=start if cur is None else None, sort_direction="DESC" if cur is None else None)
        rows += d.get("data") or []
        cur = d["pagination"].get("next_cursor")
        if len(rows) > 60000 and start == SINCE:
            log(name, "over 60k rows: last 3 days only"); rows, cur, start = [], None, int(time.time()) - 3 * 86400; continue
        if len(rows) >= 150000:
            log(name, "capped at", len(rows), "rows (newest first), back to", rows[-1].get("timestamp") or rows[-1].get("block_timestamp")); break
        if not cur or not d["pagination"].get("has_more"): break
        if len(rows) % 10000 < 1000: log(name, len(rows), "rows")
    if rows and not (OUT / "activity-sample.json").exists():
        (OUT / "activity-sample.json").write_text(json.dumps(rows[:3], indent=1))
    b = io.StringIO(); cw = csv.writer(b); cw.writerow(COLS)
    for x in rows:
        cw.writerow([x.get("timestamp") or x.get("block_timestamp"), x.get("type"), x.get("slug") or x.get("event_slug"), x.get("outcome"), x.get("side"),
                     x.get("price"), x.get("size"), x.get("usdc_size") or x.get("usdcSize"), x.get("transaction_hash") or x.get("transactionHash"),
                     x.get("role") or x.get("liquidity") or ("maker" if x.get("is_maker") else "taker" if x.get("is_maker") is False else ""),
                     x.get("asset"), x.get("condition_id") or x.get("conditionId")])
    zsave(f"activity-{safe}.csv.zst", b.getvalue())
    st = {"wallet": w, "rows": len(rows)}
    try: st["user_stats"] = get(D + "/v2/user-stats", user=w)
    except Exception as e: st["user_stats_error"] = str(e)[:200]
    try: st["pnl_1h_1m"] = get(D + "/v2/user-pnl", user=w, interval="1m", fidelity="1h")
    except Exception as e: st["pnl_error"] = str(e)[:200]
    stats[name] = st
    (OUT / "stats.json").write_text(json.dumps(stats))
    log("activity", name, len(rows), "rows")
log("done")
