import gzip, orjson, collections, sys, time
pos = collections.defaultdict(lambda: collections.defaultdict(float)); info = {}; last = {}; cash = {}; ov = {}
for l in gzip.open("/home/user/audit/d/slow1224/slow-telemetry.jsonl.gz", "rb"):
    if b'"fill"' in l[:120] or b'"settlement"' in l[:120] or b'"open_value"' in l[:120]:
        r = orjson.loads(l); b = r["bot_id"]
        if r["type"] == "fill":
            pos[b][r["asset"]] += r["size_u"] / 1e6 * (1 if r["side"] == "BUY" else -1); info[r["asset"]] = (r["slug"], r["market_info"]["end"]); last[b] = r["ts"]; cash[b] = r.get("cash")
        elif r["type"] == "settlement": pos[b].pop(r["asset"], None)
        else: ov[b] = r
ny = lambda t: time.strftime("%d %H:%M", time.gmtime(t - 5 * 3600))
for b in sys.argv[1:]:
    h = {info[a][0]: (round(n, 1), ny(info[a][1])) for a, n in pos[b].items() if n > .01}
    o = ov.get(b, {}); print(b, "last trade", ny(last[b] / 1000), "cash", o.get("cash"), "open value", o.get("value"), "cost", o.get("cost"), "as of", ny(o["ts"] / 1000) if o else None, "| holds", h)
