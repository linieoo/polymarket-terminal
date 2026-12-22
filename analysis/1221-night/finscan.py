"""Which markets on a number (stocks, indices, gold, currencies, coins) end often and trade enough? One line per event that ended in the last
8 days: title, tags, series, volume, markets, fee fields, rules text of the biggest market.    finscan.py OUT"""
import gzip, json, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True); G = "https://gamma-api.polymarket.com"; last = [0.0]
TAGS = "finance stocks indices equities commodities forex gold economy business daily-close up-or-down crypto-prices crypto recurring daily weekly hit-price multi-strikes".split()


def get(u):
    for i in range(4):
        w = 0.35 - (time.time() - last[0])
        if w > 0: time.sleep(w)
        last[0] = time.time()
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "polysim-research", "Accept-Encoding": "gzip"}), timeout=30); b = r.read()
            return json.loads(gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b)
        except urllib.error.HTTPError as e:
            print("http", e.code, u[:140], flush=True)
            if e.code in (400, 404, 410, 422): return []
            time.sleep(4 * (i + 1))
        except Exception as e: print("err", repr(e)[:100], flush=True); time.sleep(4 * (i + 1))
    return []


iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t)); now = time.time(); seen = set(); n = 0
with gzip.open(OUT / "finscan.jsonl.gz", "wt") as out:
    for tag in TAGS:
        k = 0
        for page in range(12):
            q = urllib.parse.urlencode(dict(limit=100, offset=100 * page, tag_slug=tag, end_date_min=iso(now - 8 * 86400), end_date_max=iso(now), order="volume", ascending="false"))
            ev = get(f"{G}/events?{q}"); ev = ev if isinstance(ev, list) else ev.get("data") or []
            for e in ev:
                sl = e.get("slug") or ""
                if sl in seen or "updown-5m" in sl or "updown-15m" in sl: continue
                seen.add(sl); ms = sorted(e.get("markets") or [], key=lambda m: -(m.get("volumeNum") or 0))
                if not ms: continue
                b = ms[0]; k += 1
                out.write(json.dumps(dict(slug=sl, title=e.get("title"), end=e.get("endDate"), start=e.get("startDate"), vol=e.get("volume"), vol24=e.get("volume24hr"), series=[s.get("slug") for s in e.get("series") or []], tags=[t.get("slug") for t in e.get("tags") or []], n=len(ms), q=b.get("question"), cond=b.get("conditionId"), src=b.get("resolutionSource"), rules=(b.get("description") or "")[:500], fee={x: b[x] for x in b if "fee" in x.lower()}, vols=[round(m.get("volumeNum") or 0) for m in ms[:12]], qs=[m.get("question") for m in ms[:12]], enddates=[m.get("endDate") for m in ms[:3]], closed=[m.get("closedTime") for m in ms[:3]])) + "\n")
            if len(ev) < 100: break
        n += k; print(tag, "pages", page + 1, "new events", k, flush=True)
print("done", n)
