"""All finished questions that are neither sport nor coin prices nor temperatures, with every taker's trade and wallet (Polymarket's public data, read only, on the server).
specfetch.py OUT [REQUESTS A SECOND] [MINUTES] [FROM yyyy-mm-dd]
OUT/events.jsonl.gz: one event a line. OUT/trades-NN.txt.zst: per event a line "#number of the event,trades,1 = there were more", then one trade a line, newest first:
market in the event, outcome (0 = the first), 1 = bought, price, shares, seconds before the last trade, wallet (number in wallets.txt).  Goes on where it stopped.
Slow repeating questions first (charts, films, music, rankings), then all others, each from the newest to the oldest."""
import gzip, json, sys, threading, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
import zstandard
try: from orjson import loads
except ImportError: from json import loads
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True); RATE = float(sys.argv[2]) if len(sys.argv) > 2 else 8.; MINUTES = float(sys.argv[3]) if len(sys.argv) > 3 else 90; FROM = date.fromisoformat(sys.argv[4]) if len(sys.argv) > 4 else date(2026, 1, 1)
T0 = time.time(); lock, last, calls = threading.Lock(), [0.], [0]; PAGES, LOW, HIGH, PART = 12, 2_000, 400_000, 3_000_000      # up to 12,000 trades an event, events of $2,000 to $400,000
NOT = {"sports", "esports", "games", "soccer", "nba", "nfl", "mlb", "nhl", "tennis", "golf", "ufc", "boxing", "f1", "cricket", "chess", "basketball", "football", "hockey", "crypto-prices", "up-or-down", "daily-temperature", "weather", "hit-price", "stocks", "multi-strikes", "commodities", "forex"}
FIRST = {"netflix", "billboard", "spotify", "music", "movies", "box-office", "rotten-tomatoes", "youtube", "tv", "television", "awards", "ai-rankings", "app-store", "streaming", "mrbeast", "approvals", "charts", "celebrities", "tiktok", "podcast", "steam", "video-games", "gas", "shipping", "economic-indicators"}
OTHER = ("politics", "geopolitics", "world", "elections", "trump", "pop-culture", "culture", "tech", "ai", "business", "finance", "economy", "economic-policy", "science", "space", "health", "middle-east", "ukraine", "mentions", "mention-markets", "tweets-markets",
         "earnings", "big-tech", "legal", "fed", "inflation", "global-rates", "ipos", "openai", "elon-musk")
def say(*a): print(time.strftime("%H:%M:%S", time.gmtime()), *a, flush=True)
def get(url, **q):
    url += "?" + urllib.parse.urlencode(q)
    for i in range(6):
        with lock: w = max(0., last[0] + 1 / RATE - time.time()); last[0] = time.time() + w; calls[0] += 1
        time.sleep(w)
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "polysim-research", "Accept-Encoding": "gzip"}), timeout=40); b = r.read()
            return loads(gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b)
        except urllib.error.HTTPError as e:
            if e.code in (400, 404, 410, 422): return {"error": e.code, "text": e.read()[:200].decode("utf8", "replace")}
            time.sleep(3 * (i + 1))
        except Exception: time.sleep(3 * (i + 1))
    return {"error": "gave up"}
def listing():
    f = OUT / "events.jsonl.gz"
    if f.exists(): return [loads(x) for x in gzip.open(f, "rb")]
    W, d = [], FROM
    while d < date(2027, 1, 20): W.append((d, d + timedelta(days=15))); d += timedelta(days=15)
    W = [(t, *w) for t in (*sorted(FIRST), *OTHER) for w in W + [(d, date(2029, 1, 1))]]; found = {}; skipped = {}; seen = set()
    def window(w):
        rows = []
        for page in range(20):
            r = get("https://gamma-api.polymarket.com/events", tag_slug=w[0], closed="true", end_date_min=f"{w[1]}T00:00:00Z", end_date_max=f"{w[2]}T00:00:00Z", limit=100, offset=100 * page, order="endDate", ascending="false")
            if not isinstance(r, list): say(w, page, str(r)[:150]); break
            rows += r
            if len(r) < 100: break
        return rows
    with ThreadPoolExecutor(4) as pool:
        for rows in pool.map(window, W):
            for e in rows:
                if e["id"] in seen: continue
                seen.add(e["id"]); tags = [t.get("slug") if isinstance(t, dict) else t for t in e.get("tags") or []]; v = float(e.get("volume") or 0); why = "tag" if NOT & set(tags) else "small" if v < LOW else "large" if v > HIGH else None
                if why: skipped[why] = skipped.get(why, 0) + 1; continue
                M = []
                for m in e.get("markets") or []:
                    t, o, p = (json.loads(x) if isinstance(x, str) else x or [] for x in (m.get("clobTokenIds"), m.get("outcomes"), m.get("outcomePrices")))
                    if len(t) == 2: M.append([m.get("groupItemTitle") or m.get("question") or "", t, o, [float(x) for x in p], m.get("closedTime") or "", round(float(m.get("volumeNum") or 0)), float((m.get("feeSchedule") or {}).get("rate") or 0) if m.get("feesEnabled") else 0.])
                if M: found[e["id"]] = dict(id=e["id"], slug=e["slug"], title=e.get("title"), tags=tags, a=e.get("startDate"), b=e.get("endDate"), v=round(v), m=M)
    E = list(found.values()); E.sort(key=lambda e: (not FIRST & set(e["tags"]), -date.fromisoformat((e["b"] or "2026-01-01")[:10]).toordinal()))
    with gzip.open(f, "wt") as fh:
        for e in E: fh.write(json.dumps(e, separators=(",", ":")) + "\n")
    say("listed", len(E), "events,", sum(len(e["m"]) for e in E), "markets, volume $", round(sum(e["v"] for e in E) / 1e6), "m; left out", skipped, "|", calls[0], "requests"); return E
def trades(i, e):
    tok = {str(x): (j, y) for j, m in enumerate(e["m"]) for y, x in enumerate(m[1])}; rows, cur, more = [], None, 0
    for page in range(PAGES):
        r = get("https://data-api.polymarket.com/v2/trades", event_id=e["id"], limit=1000, **({"cursor": cur} if cur else {}))
        if "data" not in r: say(e["slug"][:60], str(r)[:120]); break
        for x in r["data"] or []:
            k = tok.get(next((str(x[c]) for c in ("asset", "asset_id", "token_id", "tokenId", "position_id", "token") if x.get(c)), None))
            w = next((x[c] for c in ("proxy_wallet", "user_id", "proxyWallet", "wallet", "user", "address") if isinstance(x.get(c), str) and x[c].startswith("0x")), "")
            if k: rows.append((*k, int(str(x.get("side")).upper() == "BUY"), float(x.get("price") or 0), float(x.get("size") or 0), int(x.get("timestamp") or x.get("block_timestamp") or 0), w[2:14]))
        pg = r.get("pagination") or {}; cur = pg.get("next_cursor"); more = int(bool(r["data"] and cur and pg.get("has_more")))
        if not more: break
    return i, rows, more
def main():
    E = listing(); fw = OUT / "wallets.txt"; names = fw.read_text().split() if fw.exists() else []; W = {w: k for k, w in enumerate(names)}; D = zstandard.ZstdDecompressor(); done = set(); parts = sorted(OUT.glob("trades-*.txt.zst")); n = 0
    for p in parts:
        for line in D.decompress(p.read_bytes(), max_output_size=1 << 31).splitlines():
            if line[:1] == b"#": done.add(int(line[1:].split(b",")[0]))
    todo = [i for i in range(len(E)) if i not in done]; say(len(done), "done before,", len(todo), "to do"); buf, k, inbuf = [], len(parts), 0; new = len(names); shown = time.time()
    def save():
        nonlocal buf, k, inbuf, new
        if not buf: return
        names[:] = list(W)
        (OUT / "wallets.tmp").write_text("\n".join(names)); (OUT / "wallets.tmp").replace(fw); (OUT / f"trades-{k:02d}.txt.zst").write_bytes(zstandard.ZstdCompressor(level=10).compress("\n".join(buf).encode())); buf, k, inbuf = [], k + 1, 0
    with ThreadPoolExecutor(5) as pool:
        for c in range(0, len(todo), 40):
            if time.time() - T0 > 60 * MINUTES: say("time is up"); break
            for i, rows, more in pool.map(lambda i: trades(i, E[i]), todo[c:c + 40]):
                buf.append(f"#{i},{len(rows)},{more}"); t = max((r[5] for r in rows), default=0); buf.append(str(t)); n += len(rows); inbuf += len(rows)
                buf += [f"{r[0]},{r[1]},{r[2]},{r[3]:.4g},{r[4]:.4g},{t - r[5]},{W.setdefault(r[6], len(W))}" for r in rows]
            if inbuf > PART: save()
            if time.time() - shown > 120: shown = time.time(); say(c + 40, "of", len(todo), "events,", n, "trades,", len(W), "wallets,", calls[0], "requests; now at", E[todo[min(c + 40, len(todo) - 1)]]["b"][:10], E[todo[c]]["slug"][:50])
    save(); say("ALL DONE", n, "trades,", len(W), "wallets,", calls[0], "requests, files", [(p.name, round(p.stat().st_size / 1e6, 1)) for p in sorted(OUT.iterdir())])
if __name__ == "__main__": main()
