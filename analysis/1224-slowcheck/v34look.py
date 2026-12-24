import collections, json, os, re, sys, time
F, since, BOTS = sys.argv[1], float(sys.argv[2]) * 1000, sys.argv[3].split(",")
H = lambda t: time.strftime("%H:%M", time.gmtime(t / 1000 - 18000))  # New York
rows = []
with open(F, "rb") as fh:
    fh.seek(0, 2); fh.seek(max(0, fh.tell() - 90_000_000)); fh.readline()
    for l in fh:
        if not any(b'"%s"' % b.encode() in l for b in BOTS): continue
        r = json.loads(l)
        if r["ts"] >= since and r.get("bot_id") in BOTS: rows.append(r)
for b in BOTS:
    R = [r for r in rows if r["bot_id"] == b]; f = [r for r in R if r["type"] == "fill"]; buy = [r for r in f if r["side"] == "BUY"]; ov = [r for r in R if r["type"] == "open_value"]
    cap = {"v34": 20, "v34b": 50}.get(b); bad = collections.Counter(); side = collections.Counter(); n = collections.Counter()
    for r in buy:
        m = r["market_info"]; p = r["price_u"] / 1e6; side[r["asset"]] += p * r["size_u"] / 1e6; n[m["kind"], m["coin"], ">=50c" if p >= .5 else "<50c"] += 1
        if cap:
            if m["kind"] in ("noon", "4h") and p < .5: bad["under 50c in " + m["kind"]] += 1
            if m["kind"] == "4h" and m["coin"] != "btc" or m["kind"] == "strikes" and m["coin"] not in ("btc", "eth"): bad["wrong coin"] += 1
            if r["fair"] - p - float(r["fee"]) / (r["size_u"] / 1e6) < .0395: bad["less than 4c"] += 1
    if cap:
        bad["side too big"] += sum(v > cap * 1.02 for v in side.values()); bad["sold early"] += sum(r["side"] == "SELL" for r in f)
    s = [r for r in R if r["type"] == "settlement"]; got = sum(float(r["payout"]) - float(r["cost"]) for r in s)
    print(f"{b}: {len(buy)} buys ${sum(side.values()):.0f} {dict((' '.join(k), v) for k, v in n.items())}, {len(f)-len(buy)} sales, {sum(r['type']=='missed' for r in R)} missed, {len(s)} settled {got:+.1f}; cash {ov[-1]['cash'] if ov else '?'} open {ov[-1]['value'] if ov else '?'}; against the rules: {dict(+bad)}")
for r in rows:
    if r["bot_id"] == "v34" and r["type"] == "fill":
        m = r["market_info"]; print(H(r["ts"]), m["kind"], m["coin"], "yes" if r["asset"] == m["yes"] else "no", m["lo"], m["hi"], "end", H(m["end"] * 1000), f"{r['side']} {r['size_u']/1e6:.0f} at {r['price_u']/1e6:.3f} fair {r['fair']:.3f}")
    if r["bot_id"] == "v34" and r["type"] == "settlement": print(H(r["ts"]), "settled", r["slug"][-45:], "won" if r["winner"] else "lost", f"cost {float(r['cost']):.1f} got {float(r['payout']):.1f}")
