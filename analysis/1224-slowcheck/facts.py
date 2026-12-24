import gzip, orjson, collections
buys = collections.Counter(); put = collections.Counter(); sells = collections.Counter(); first = {}; big = collections.defaultdict(float)
for l in gzip.open("/home/user/audit/d/slow1224/slow-telemetry.jsonl.gz", "rb"):
    if b'"fill"' not in l[:120]: continue
    r = orjson.loads(l); b = r["bot_id"]
    if r["type"] != "fill": continue
    u = r["price_u"] * r["size_u"] / 1e12; first.setdefault(b, r["ts"])
    if r["side"] == "BUY": buys[b] += 1; put[b] += u; big[b, r["market_info"]["coin"], r["market_info"]["end"]] += u
    else: sells[b] += 1
import time
for b in ("v9", "v9s", "v9b", "v10", "v10s", "v11", "v17", "v17b", "v28", "v30", "v8", "v8w"):
    m = max((v for k, v in big.items() if k[0] == b), default=0)
    print(f"{b:5s} first {time.strftime('%d %H:%M', time.gmtime(first[b]/1000-18000))} NY, {buys[b]} buys ${put[b]:.0f}, {sells[b]} sales, most into one coin's end ${m:.0f}")
