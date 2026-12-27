"""What do Kalshi and Polymarket both trade?  Lists from their public data, no account: every Kalshi series with its volume, every Kalshi event that closed in the last weeks or is open, and every Polymarket event of the same time
that was worth trading (crypto windows and temperatures left out).   bothlists.py OUTDIR [DAYS BACK]
OUTDIR/kalshi-series.json.gz, kalshi-events.jsonl.gz, poly-events.jsonl.gz"""
import sys, json, gzip, time, urllib.request, urllib.error, urllib.parse
from datetime import datetime, timezone, timedelta
from pathlib import Path
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True); DAYS = int(sys.argv[2]) if len(sys.argv) > 2 else 21
K = "https://api.elections.kalshi.com/trade-api/v2"; G = "https://gamma-api.polymarket.com"; last = {}
def say(*x): print(datetime.now(timezone.utc).strftime("%H:%M:%S"), *x, flush=True)
def get(base, path, **q):
    url = base + path + ("?" + urllib.parse.urlencode(q) if q else "")
    for k in range(6):
        time.sleep(max(0, last.get(base, 0) + .25 - time.time())); last[base] = time.time()
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (research)", "Accept": "application/json", "Accept-Encoding": "gzip"}), timeout=60); b = r.read()
            return json.loads(gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b)
        except urllib.error.HTTPError as e:
            if e.code in (400, 404, 422): return {"error": e.code, "text": e.read()[:200].decode("utf8", "replace")}
            time.sleep(2 + 3 * k)
        except Exception: time.sleep(2 + 2 * k)
    return {"error": "gave up"}
now = datetime.now(timezone.utc); t0 = int(now.timestamp()) - DAYS * 86400
S = get(K, "/series", include_volume="true").get("series") or []
S = [{k: s.get(k) for k in ("ticker", "title", "category", "categories", "tags", "frequency", "volume_fp", "fee_type", "fee_multiplier")} for s in S]; gzip.open(OUT / "kalshi-series.json.gz", "wt").write(json.dumps(S)); say(len(S), "Kalshi series")
n, cur = 0, ""
with gzip.open(OUT / "kalshi-events.jsonl.gz", "wt") as f:
    while True:
        r = get(K, "/events", limit=200, min_close_ts=t0, **({"cursor": cur} if cur else {})); ev = r.get("events") or []
        for e in ev: f.write(json.dumps([e.get(k) for k in ("event_ticker", "series_ticker", "title", "sub_title", "category", "strike_date", "last_updated_ts")], separators=(",", ":")) + "\n")
        n += len(ev); cur = r.get("cursor") or ""
        if n % 5000 < 200: say(n, "Kalshi events", r.get("error", ""))
        if not cur or not ev or n > 200000: break
say(n, "Kalshi events in all")
TAGS = ("sports", "esports", "politics", "geopolitics", "world", "elections", "trump", "pop-culture", "culture", "movies", "music", "tech", "ai", "business", "finance", "economy", "economic-policy", "science", "space", "health", "mentions", "weather")
SKIP = {"up-or-down", "daily-temperature"}; KEEP = ("id", "question", "groupItemTitle", "slug", "conditionId", "outcomes", "outcomePrices", "volumeNum", "clobTokenIds", "startDate", "endDate", "closedTime", "gameStartTime", "sportsMarketType", "line", "feeType", "feeSchedule", "spread", "bestBid", "bestAsk", "liquidityNum", "umaResolutionStatus")
seen, bytes_ = set(), 0
with gzip.open(OUT / "poly-events.jsonl.gz", "wt") as f:
    for tag in TAGS:
        new, d = 0, now - timedelta(days=DAYS)
        step = 1 if tag == "sports" else 3 if tag == "esports" else 7
        spans = []
        while d < now + timedelta(days=1): spans.append((d, d + timedelta(days=step))); d += timedelta(days=step)
        for a, b in [*spans, (now + timedelta(days=1), now + timedelta(days=400))]:
            for page in range(20):
                ev = get(G, "/events", tag_slug=tag, limit=100, offset=100 * page, end_date_min=a.strftime("%Y-%m-%dT%H:%M:%SZ"), end_date_max=b.strftime("%Y-%m-%dT%H:%M:%SZ"), volume_min=2000, order="volume", ascending="false")
                if isinstance(ev, dict): say(tag, a.date(), page, str(ev)[:150]); break
                for e in ev:
                    tags = [t.get("slug") for t in e.get("tags") or []]
                    if e.get("slug") in seen or SKIP & set(tags): continue
                    seen.add(e["slug"]); new += 1; ms = sorted((m for m in e.get("markets") or [] if (m.get("volumeNum") or 0) >= 200), key=lambda m: -(m.get("volumeNum") or 0))
                    f.write(json.dumps({"slug": e["slug"], "title": e.get("title"), "start": e.get("startDate"), "end": e.get("endDate"), "volume": e.get("volume"), "v24": e.get("volume24hr"), "closed": e.get("closed"), "tags": tags, "n": len(e.get("markets") or []), "markets": [{k: m[k] for k in KEEP if m.get(k) not in (None, "")} for m in ms[:60]]}, separators=(",", ":")) + "\n")
                if len(ev) < 100: break
        say("tag", tag, "new events", new, "all", len(seen))
say("DONE", {p.name: p.stat().st_size for p in OUT.iterdir()})
