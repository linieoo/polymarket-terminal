"""Older and other-coin markets to test the hourly and last-hours rules on data they were not made from.
Public APIs, read-only, about 3 requests a second. Resumable: one file per task and day.    hist2.py OUT
 h-btc, h-eth   hourly Up/Down of the old series (Binance 1 h candle), all trades inside the window
 n-btc ... n-xrp   "above" and "price on" (between) markets that end at noon New York time, trades of the last 3.2 hours"""
import csv, datetime as dt, gzip, io, json, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
import zstandard

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
G, D, NY = "https://gamma-api.polymarket.com", "https://data-api.polymarket.com", ZoneInfo("America/New_York")
NAME = {"btc": "bitcoin", "eth": "ethereum", "sol": "solana", "xrp": "xrp"}; last = [0.0]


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
events = lambda slugs: [e for i in range(0, len(slugs), 20) for e in get(G + "/events?limit=50&" + "&".join("slug=" + s for s in slugs[i:i + 20]))]


def trades(cond, t0, t1):
    """newest first; stops once a page reaches back before t0"""
    cur = None
    for page in range(12):
        r = get(D + "/v2/trades?" + urllib.parse.urlencode({"condition": cond, **({"cursor": cur} if cur else {"limit": 1000})})); old = False
        for x in r.get("data") or []:
            ts = int(x.get("timestamp") or x.get("block_timestamp") or 0)
            if ts < t0: old = True
            elif ts < t1: yield ts, x.get("outcome"), x.get("side"), x.get("price"), x.get("size"), (x.get("proxy_wallet") or x.get("proxyWallet") or "")[:12]
        p = r.get("pagination") or {}; cur = p.get("next_cursor")
        if old or not cur or not p.get("has_more"): return


def day_file(task, coin, day):
    """rows of one New York day: m,<market> lines (slug, question, prices, end, volume), then t,<index>,trade"""
    b = io.StringIO(); cw = csv.writer(b); n = nt = 0
    if task == "h":
        t = dt.datetime(day.year, day.month, day.day, tzinfo=NY).timestamp(); st = [int(t) + 3600 * k for k in range(25)]; st = [s for s in st if dt.datetime.fromtimestamp(s, NY).date() == day]
        sl = {}
        for s in st:
            d = dt.datetime.fromtimestamp(s, NY); sl[f"{NAME[coin]}-up-or-down-{d.strftime('%B').lower()}-{d.day}-{d.year}-{d.hour % 12 or 12}{'am' if d.hour < 12 else 'pm'}-et"] = s
        ev = [(e, sl[e["slug"]], sl[e["slug"]] + 3600) for e in events(list(sl)) if e.get("slug") in sl]
    else:
        end = int(dt.datetime(day.year, day.month, day.day, 12, tzinfo=NY).timestamp()); sl = [f"{NAME[coin]}-{k}-on-{day.strftime('%B').lower()}-{day.day}-{day.year}" for k in ("above", "price")]
        ev = [(e, end - 11520, end) for e in events(sl)]
    for e, t0, t1 in ev:
        for m in e.get("markets") or []:
            if not m.get("conditionId"): continue
            cw.writerow(["m", n, t0, t1, m.get("slug"), m.get("question"), json.dumps(J(m.get("outcomePrices"))), m.get("volumeNum")])
            try:
                for r in trades(m["conditionId"], t0, t1): cw.writerow(["t", n, *r]); nt += 1
            except Exception as x: log("trades", m.get("slug"), str(x)[:100])
            n += 1
    return b.getvalue(), n, nt


D1 = lambda m, d: dt.date(2026, m, d)
for task, coin, new, old in (("h", "btc", D1(11, 17), D1(9, 1)), ("n", "btc", D1(10, 31), D1(9, 1)), ("n", "eth", D1(10, 31), D1(9, 1)), ("n", "sol", D1(12, 21), D1(10, 1)), ("n", "xrp", D1(12, 21), D1(10, 1)), ("h", "eth", D1(11, 17), D1(9, 15))):
    day = new; miss = 0
    while day >= old and miss < 5:
        f = OUT / f"{task}-{coin}-{day.isoformat()}.csv.zst"
        if not f.exists():
            try: text, n, nt = day_file(task, coin, day)
            except Exception as x: log("day", task, coin, day, str(x)[:120]); day -= dt.timedelta(days=1); miss += 1; continue
            miss = 0 if n else miss + 1
            if n: f.write_bytes(zstandard.ZstdCompressor(level=12).compress(text.encode()))
            log(f.name, n, "markets", nt, "trades")
        day -= dt.timedelta(days=1)
log("done")
