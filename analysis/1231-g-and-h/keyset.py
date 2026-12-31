"""On the server: does Gamma's list with a cursor give the same finished events as the one with offsets, newest first, with tags and volume?   keyset.py [TAG]"""
import sys, time
from urllib.parse import urlencode
sys.path.insert(0, "/root/polymarket-terminal/src")
from polysim.slow import fetch
G, tag = "https://gamma-api.polymarket.com", sys.argv[1] if len(sys.argv) > 1 else "finance"
q = {"tag_slug": tag, "limit": 100, "closed": "true", "order": "closedTime", "ascending": "false"}
A = [e for p in range(3) for e in fetch(f"{G}/events?{urlencode({**q, 'offset': 100 * p})}")]
B, c, n = [], None, 0
t0 = time.time()
while n < 45:
    r = fetch(f"{G}/events/keyset?{urlencode({**q, **({'after_cursor': c} if c else {})})}"); n += 1; B += [{k: e.get(k) for k in ("id", "closedTime", "volume")} | {"tags": len(e.get("tags") or []), "markets": len(e.get("markets") or [])} for e in r["events"]]; c = r.get("next_cursor"); time.sleep(.15)
    if not c or n >= 3 and tag != "finance": break
print(tag, "| offset", len(A), "| cursor", len(B), "events in", n, "pages,", len({e["id"] for e in B}), "different,", round(time.time() - t0), "s")
print("first 300 the same:", len({e["id"] for e in A} & {e["id"] for e in B[:300]}), "| in order:", sum(x["closedTime"] < y["closedTime"] for x, y in zip(B, B[1:]) if x["closedTime"] and y["closedTime"]), "breaks | without closedTime", sum(not e["closedTime"] for e in B), "| with tags", sum(e["tags"] > 0 for e in B), "| with markets", sum(e["markets"] > 0 for e in B), "| with volume", sum(e["volume"] is not None for e in B))
print("from", B[0]["closedTime"], "back to", B[-1]["closedTime"])
