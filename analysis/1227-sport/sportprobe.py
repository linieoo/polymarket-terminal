"""One minute, read only, on the server: what do Polymarket's finished games look like, and how far back does the list of all buys go?   sportprobe.py"""
import base64, json, sys, time
from collections import Counter
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
from polysim.slow import GAMMA, fetch
T = "https://data-api.polymarket.com/v2/trades"; iso = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%m-%d %H:%M:%S")
def listing(day, tag):
    rows = []; a = datetime.fromisoformat(day); b = a + timedelta(days=1)
    for page in range(30):
        r = fetch(f"{GAMMA}/events?" + urlencode(dict(tag_slug=tag, closed="true", end_date_min=a.strftime("%Y-%m-%dT00:00:00Z"), end_date_max=b.strftime("%Y-%m-%dT00:00:00Z"), limit=100, offset=100 * page, order="endDate", ascending="false"))); rows += r
        if len(r) < 100: break
        time.sleep(.2)
    return rows
for day in ("2026-12-19", "2026-11-11"):
    for tag in ("sports", "games", "esports"):
        t0 = time.time(); E = listing(day, tag); v = sorted((float(e.get("volume") or 0) for e in E), reverse=True); print(day, tag, len(E), "events, volume $", round(sum(v) / 1e6, 1), "m; over 5k / 50k / 500k / 5m:", [sum(x > y for x in v) for y in (5e3, 5e4, 5e5, 5e6)], "markets", sum(len(e.get("markets") or []) for e in E), round(time.time() - t0, 1), "s")
        if tag == "games" and E:
            C, V = Counter(), Counter()
            for e in E:
                for x in {t["slug"] for t in e.get("tags") or []} - {"sports", "games"}: C[x] += 1; V[x] += float(e.get("volume") or 0)
            print("   tags by volume:", [(k, C[k], round(x / 1e6, 2)) for k, x in V.most_common(30)])
            M = Counter(); 
            for e in E:
                for m in e.get("markets") or []: M[m.get("sportsMarketType")] += float(m.get("volumeNum") or 0)
            print("   kinds of markets by volume:", [(k, round(x / 1e6, 2)) for k, x in M.most_common(14)])
            e = max(E, key=lambda e: float(e.get("volume") or 0)); m = max(e["markets"], key=lambda m: float(m.get("volumeNum") or 0)); print("   event fields:", {k: str(v)[:40] for k, v in e.items() if k not in ("markets", "series", "tags", "description", "image", "icon", "eventMetadata")}); print("   market fields:", {k: str(v)[:44] for k, v in m.items() if k not in ("description", "image", "icon", "events")})
            big = e
r = fetch(T + "?" + urlencode(dict(event_id=big["id"], limit=1000, side="BUY", filter_type="CASH", filter_amount=20))); d = r["data"]; print("buys of $20+ of", big["slug"], len(d), iso(d[-1]["timestamp"]), "to", iso(d[0]["timestamp"]), r.get("pagination")); print("   a row:", {k: str(v)[:50] for k, v in d[0].items() if "wallet" not in k and "user" not in k and k not in ("name", "pseudonym", "bio", "profile_image")})
cur, t0, first, n, C, gap = None, time.time(), None, 0, Counter(), []
for page in range(60):
    t1 = time.time(); r = fetch(T + "?" + urlencode(dict(limit=1000, side="BUY", filter_type="CASH", filter_amount=20, **({"cursor": cur} if cur else {})))); d = r["data"]; gap.append(time.time() - t1); first = first or d[0]["timestamp"]; n += len(d); cur = r["pagination"]["next_cursor"]; C.update((x.get("event_slug") or "none").split("-")[0] for x in d)
    if page in (0, 1, 59): 
        print("page", page, iso(d[0]["timestamp"]), "to", iso(d[-1]["timestamp"]), "| cursor", cur[:200])
        try: print("   decoded:", base64.urlsafe_b64decode(cur + "=" * (-len(cur) % 4))[:200])
        except Exception as x: print("   not base64:", x)
print(n, "buys back to", iso(d[-1]["timestamp"]), "=", round((first - d[-1]["timestamp"]) / 60, 1), "minutes; a page takes", round(sorted(gap)[len(gap) // 2], 2), "s, slowest", round(max(gap), 2), "| first words of the slugs:", C.most_common(45))
