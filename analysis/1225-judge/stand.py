"""Where every slow bot stands: cash + open shares at the bids - $1,000, now, Thursday 09:13 UTC, and how much is free."""
import gzip, orjson, json, collections, sys
OV = collections.defaultdict(list); n = collections.Counter()
for f in ("/home/user/audit/d/slow1224/slow-telemetry.jsonl.gz", "/home/user/audit/d/judge1225/slow-telemetry.jsonl.gz"):
    for l in gzip.open(f, "rb"):
        if b'"open_value"' in l:
            r = orjson.loads(l)
            if r["type"] == "open_value": OV[r["bot_id"]].append((r["ts"], float(r["cash"]), float(r["value"]), float(r["cost"]), r.get("exposure")))
        elif b'"fill"' in l:
            r = orjson.loads(l); n[r["bot_id"]] += r["type"] == "fill" and r["ts"] > 1798103580000
print(f"{'bot':6s}{'total':>8s}{'since Thu':>10s}{'cash':>7s}{'open':>7s}{'cost':>7s}{'lowest total':>13s}{'fills since Thu':>16s}")
for b, v in sorted(OV.items(), key=lambda x: -(x[1][-1][1] + x[1][-1][2])):
    v.sort(); t, c, val, cost, e = v[-1]; thu = [x for x in v if x[0] <= 1798103580000]; a = thu[-1][1] + thu[-1][2] if thu else 1000.
    print(f"{b:6s}{c+val-1000:+8.0f}{c+val-a:+10.0f}{c:7.0f}{val:7.0f}{cost:7.0f}{min(x[1]+x[2] for x in v)-1000:+13.0f}{n[b]:16d}")
