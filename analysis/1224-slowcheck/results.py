"""Yes or No for every market the slow bots touched: from their own settlements, else from the price to beat of the window that starts when this one ends (same oracle, same average).
results.py TELEMETRY(.gz) -> results.json"""
import sys, gzip, json, re, orjson
F = sys.argv[1]; win, info = {}, {}
for l in (gzip.open(F, "rb") if F.endswith(".gz") else open(F, "rb")):
    if b'"market_info"' not in l and b'"settlement"' not in l: continue
    try: r = orjson.loads(l)
    except ValueError: continue
    if r.get("type") == "settlement": win[r["asset"]] = bool(r["winner"])
    m = r.get("market_info")
    if m: info[m["slug"]] = m
K = {}
SEC = {"5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}
for s, m in info.items():
    x = re.match(r"(btc|eth|sol|xrp)-updown-(\w+)-(\d+)", s)
    if x and m.get("lo"): K.setdefault((x[1], int(x[3])), {})[x[2]] = m["lo"]
bad = [v for v in K.values() if len(v) > 1 and max(v.values()) - min(v.values()) > 1e-6 * max(v.values())]
out = {}; a = b = same = 0
for s, m in info.items():
    r = None
    if m["yes"] in win: r = win[m["yes"]]
    elif m["no"] in win: r = not win[m["no"]]
    x = re.match(r"(btc|eth|sol|xrp)-updown-(\w+)-(\d+)", s); q = None
    if x:
        n = K.get((x[1], int(x[3]) + SEC[x[2]])); k0 = m.get("lo")
        if n and k0: q = next(iter(n.values())) >= k0
    if r is not None and q is not None: same += r == q; a += 1
    if r is None: r = q
    if r is not None: out[s] = int(r)
json.dump(out, open("/home/user/slowcheck/results.json", "w"))
json.dump({s: [m.get("lo"), m.get("hi"), m["end"]] for s, m in info.items()}, open("/home/user/slowcheck/info.json", "w"))
print(f"{len(info)} markets, result known for {len(out)}; both ways agree in {same} of {a}; boundary prices that differ between kinds: {len(bad)} of {len(K)}")
