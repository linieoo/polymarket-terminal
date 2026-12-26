"""One picture of all open temperature markets: fee, steps, reward settings, and the whole book of Yes and No near the best price
(on the server, in ~/polymarket-terminal):  wxdepth.py OUT_FILE.json.gz"""
import gzip, json, sys, time
sys.path.insert(0, "src")
from polysim.side import kind_of
from polysim.slow import GAMMA, fetch, fetch_books, side_levels
E, off = {}, 0
while True:
    page = fetch(f"{GAMMA}/events?tag_slug=daily-temperature&closed=false&limit=100&offset={off}")
    for e in page:
        if kind_of(e.get("slug", "")) == "weather": E[e["slug"]] = e
    off += 100
    if len(page) < 100: break
    time.sleep(.3)
KEEP = ("feeSchedule", "feesEnabled", "feeType", "orderPriceMinTickSize", "orderMinSize", "rewardsMinSize", "rewardsMaxSpread", "clobRewards", "holdingRewardsEnabled", "negRisk", "secondsDelay", "volumeNum", "liquidityNum", "acceptingOrders")
first = next(iter(E.values()))["markets"][0]; print("all fields of one market:", sorted(first)); print({k: first.get(k) for k in KEEP})
out, tok = {}, []
for s, e in E.items():
    M = []
    for m in e["markets"]:
        ids = m.get("clobTokenIds"); ids = json.loads(ids) if isinstance(ids, str) else ids or []
        if m.get("closed") or len(ids) != 2: continue
        M.append({"name": m.get("groupItemTitle"), "yes": ids[0], "no": ids[1], **{k: m[k] for k in KEEP if k in m}}); tok += ids
    out[s] = {"end": e.get("endDate"), "start": e.get("startDate"), "markets": M}
t = time.time(); B = fetch_books(tok); print(len(E), "events,", len(tok), "tokens, books in", round(time.time() - t, 1), "s")
for e in out.values():
    for m in e["markets"]:
        for k in ("yes", "no"): b = B.get(m[k]); m[k] = {s: side_levels(b, s)[:12] for s in ("bids", "asks")}
with gzip.open(sys.argv[1], "wt") as f: json.dump({"ts": t, "events": out}, f, separators=(",", ":"))
fees = {json.dumps(m.get("feeSchedule")) for e in out.values() for m in e["markets"]}; print("fee schedules:", list(fees)[:5])
