"""Every trade (to the second) of the "Elon Musk # of tweets" markets that ended since SINCE or are open, and the bucket prices minute by minute
where data-api still keeps them. To see how soon prices move after a post, and who trades then.

  PYTHONPATH=~/polymarket-terminal/src python tape.py OUT [SINCE]      (default 2026-12-01)
Polymarket's own public addresses only, three requests at a time; goes on where it stopped (open markets are read again)."""
import gzip
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

from polysim import side

TRADES = "https://data-api.polymarket.com/v2/trades"
out = Path(sys.argv[1]).expanduser()
since = sys.argv[2] if len(sys.argv) > 2 else "2026-12-01"
(out / "tape").mkdir(parents=True, exist_ok=True)
t0 = time.time()
say = lambda *a: print(f"{time.time() - t0:5.0f} s", *a, flush=True)
listed = lambda x: json.loads(x) if isinstance(x, str) else x or []


def events():
    qs, d, end = [], datetime.fromisoformat(since), datetime.now() + timedelta(days=12)
    while d < end:
        for closed in ("true", "false"):
            for tag in ("tweets-markets", "elon-musk"):
                qs.append({"tag_slug": tag, "closed": closed, "limit": 100, "end_date_min": f"{d:%Y-%m-%d}", "end_date_max": f"{d + timedelta(days=5):%Y-%m-%d}"})
        d += timedelta(days=5)
    with ThreadPoolExecutor(3) as ex:
        return {ev["slug"]: ev for evs in ex.map(lambda q: side.get(f"{side.GAMMA}/events", q) or [], qs) for ev in evs if side.kind_of(ev.get("slug", "")) == "elon"}


def trades(cond, yes):
    rows, cur, bad = [], None, 0
    for _ in range(150):
        try:
            r = side.get(TRADES, {"condition": cond, "limit": 1000, "filter_type": "CASH", "filter_amount": 1} | ({"cursor": cur} if cur else {}))
        except Exception:  # noqa: BLE001 - told in the count
            bad += 1
            if bad > 3:
                return rows, True
            time.sleep(3)
            continue
        got = r.get("data") or []
        rows += [[int(x["timestamp"]), int(str(x.get("token_id")) == yes or (not x.get("token_id") and x.get("outcome") == "Yes")), int(x.get("side") == "BUY"), round(float(x["price"]), 4), round(float(x["size"]), 2),
                  (x.get("proxy_wallet") or x.get("proxyWallet") or "")[:10]] for x in got]
        p = r.get("pagination") or {}
        cur = p.get("next_cursor")
        if not got or not cur or not p.get("has_more"):
            return rows, False
    return rows, True


def one(ev):
    dest = out / "tape" / f"{ev['slug']}.json.gz"
    if dest.exists() and json.load(gzip.open(dest, "rt"))["closed"]:
        return 0
    b = {}
    for m in ev["markets"]:
        toks = listed(m.get("clobTokenIds"))
        if not toks or not m.get("conditionId"):
            continue
        rows, cut = trades(m["conditionId"], str(toks[0]))
        minute = {}
        try:
            minute = side.price_history(toks[0], ev) if (ev.get("startDate") or "") > f"{datetime.now(timezone.utc) - timedelta(days=5, hours=20):%Y-%m-%dT%H}" else week(toks[0], ev)
        except Exception as e:  # noqa: BLE001
            minute = {"error": str(e)[:200]}
        b[m.get("groupItemTitle") or m["slug"]] = {"trades": rows, "cut": cut, "minute": minute, "result": m.get("outcomePrices"), "closedTime": m.get("closedTime")}
    with gzip.open(dest.with_suffix(".tmp"), "wt") as fh:
        json.dump({"slug": ev["slug"], "closed": bool(ev.get("closed")), "endDate": ev.get("endDate"), "read": int(time.time()), "buckets": b}, fh)
    dest.with_suffix(".tmp").rename(dest)
    n = sum(len(x["trades"]) for x in b.values())
    say(ev["slug"][20:], n, "trades,", sum(x["cut"] for x in b.values()), "cut short, minute points", sum(len(x["minute"].get("points") or []) for x in b.values()))
    return n


def week(token, ev):
    """minute prices of the last six days, whatever the market's age"""
    now = int(time.time())
    end = min(now, side._ts(ev.get("endDate")) + 3600)
    a = max(now - 6 * 86400, side._ts(ev.get("startDate")))
    pts, params = [], {"token_id": token, "start": a, "end": end, "bucket_seconds": 60}
    if end - a < 3600:
        return {}
    while True:
        r = side.get(side.PRICES, params)
        pts += [[p["timestamp"], p["price"]] for p in r.get("data") or []]
        page = r.get("pagination") or {}
        if not page.get("has_more") or not page.get("next_cursor"):
            return {"bucket_s": 60, "points": pts}
        params = {**params, "cursor": page["next_cursor"]}


evs = sorted(events().values(), key=lambda e: e["endDate"], reverse=True)
say(len(evs), "events")
with ThreadPoolExecutor(3) as ex:
    n = sum(ex.map(one, evs))
say("done", n, "trades,", sum(p.stat().st_size for p in out.rglob("*.gz")) // 1000, "kB")
