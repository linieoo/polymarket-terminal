"""The tweet bots so far, in one page: money, every buy and sale against the rules, does the market come to our price?   tweetlook.py TELEMETRY"""
import collections, json, sys, time
R = [json.loads(l) for l in open(sys.argv[1], "rb")]; H = lambda t: time.strftime("%d %b %H:%M", time.gmtime(t / 1000 - 18000))
M = [r for r in R if r["type"] == "marks"]; F = [r for r in R if r["type"] == "fill"]; S = [r for r in R if r["type"] == "settlement"]; P = {}
for r in R:
    if r["type"] == "bot_run": P[r["bot_id"]] = r["params"]
mid = lambda x: None if x[3] is None else (x[2] or 0.) / 2 + x[3] / 2
last = {(e, x[0]): (x[1], mid(x), x[2] or 0., x[3]) for m in M for e, (n, rows) in m["markets"].items() for x in rows}
odd = []; hold = collections.defaultdict(lambda: collections.defaultdict(lambda: [0., 0.])); put = collections.Counter(); nb = collections.Counter(); ns = collections.Counter(); got = collections.Counter(); sales = []
for r in F:
    i = r["market_info"]; p = r["price_u"] / 1e6; n = r["size_u"] / 1e6; fee = float(r["fee"]); b = r["bot_id"]; q = P[b]; h = hold[b][r["asset"]]
    if r["side"] == "BUY":
        put[b] += p * n + fee; nb[b] += 1; h[0] += n; h[1] += p * n + fee; need = max(q["edge_min"], q.get("edge_part", 0) * p)
        if r["fair"] - p - fee / n < need - 2e-4 or p * n + fee > q["usd"] + .05 or n > q["max_shares"] + .01 or r["cheap_min"] < q["wait_min"] - .1: odd.append((H(r["ts"]), b, i["name"], p, r["fair"], round(p * n, 2), r["cheap_min"]))
    else:
        c = h[1] * n / h[0]; g = p * n - fee - c; h[0] -= n; h[1] -= c; ns[b] += 1; got[b] += g; sales.append(f"{H(r['ts'])} {b} {i['event'][-24:]} {i['name']} {'yes' if r['asset'] == i['yes'] else 'no'} {n:.0f} at {p:.3f} fair {r['fair']:.3f}, paid {c/n:.3f}: {g:+.2f}")
        if p - fee / n - r["fair"] < q["exit_edge"] - 2e-4: odd.append((H(r["ts"]), b, "SALE", i["name"], p, r["fair"]))
print(f"{H(R[0]['ts'])} to {H(R[-1]['ts'])} New York, {len(M)} looks at all prices"); info = {r["asset"]: r["market_info"] for r in F}
for r in S:
    h = hold[r["bot_id"]].get(r["asset"])
    if h: h[0] = h[1] = 0.
for b in sorted(P, key=lambda b: int(b[1:])):
    o = [r for r in R if r["type"] == "open_value" and r["bot_id"] == b][-1]; v = 0.
    for a, (n, c) in hold[b].items():
        i = info[a]; L = last.get((i["event"], i["name"]))
        if n > 1e-6 and L and L[1] is not None: v += n * (L[1] if a == i["yes"] else 1 - L[1])
    st = [r for r in S if r["bot_id"] == b]; print(f"{b:4s} {nb[b]:3d} buys ${put[b]:6.1f}  {ns[b]:2d} sales {got[b]:+6.1f}  {len(st)} settled {sum(float(r['payout']) - float(r['cost']) for r in st):+6.1f} | open: paid {o['cost']:6.1f}, worth {o['value']:6.1f} at the bids, {v:6.1f} at the middle | total {o['cash'] + o['value'] - 1000:+6.1f} (middle {o['cash'] + v - 1000:+6.1f})")
print("against the rules:", len(odd), odd[:6]); print(*sales[-25:], sep="\n")
print("settled:", *[f"{H(r['ts'])} {r['bot_id']} {r['slug'][-30:]} {'won' if r['winner'] else 'lost'} cost {float(r['cost']):.1f} got {float(r['payout']):.1f}" for r in S][:20], sep="\n  ") if S else None
# does the market come to our price?
for who in ("elon", "donald"):
    for hrs in (3, 6, 12, 24):
        X = []
        for k, m in enumerate(M):
            j = next((z for z in M[k + 1:] if z["ts"] - m["ts"] >= hrs * 3.6e6), None)
            if j is None: break
            for e, (n, rows) in m["markets"].items():
                if not e.startswith(who) or e not in j["markets"]: continue
                J = {x[0]: x for x in j["markets"][e][1]}
                for x in rows:
                    a, z = mid(x), mid(J[x[0]]) if x[0] in J else None
                    if a is not None and z is not None and x[2] and .01 < a < .99: X.append((x[1] - a, z - a, J[x[0]][1] - x[1]))
        if len(X) > 50:
            sxx = sum(a * a for a, _, _ in X); print(f"{who} {hrs:2d} h later: the market has gone {100*sum(a*b for a,b,_ in X)/sxx:+4.0f} % of the way to our price, our price {-100*sum(a*c for a,_,c in X)/sxx:+4.0f} % of the way to the market's ({len(X)} pairs, not independent)")
m = M[-1]; print("counters", m["counters"])
for e, (n, rows) in m["markets"].items():
    if "january-2027" in e and "december" not in e: continue
    print(f"{e}: {n} so far | " + " ".join(f"{x[0]}:{x[1]:.3f}/{mid(x):.3f}" for x in rows if mid(x) is not None and max(x[1], mid(x)) > .02) + "   (ours/market)")
