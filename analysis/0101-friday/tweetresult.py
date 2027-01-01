"""What the tweet bots' markets ended at, and what each kind of bet made (read only).   tweetresult.py TELEMETRY
For every market that is over: what it ended at, our chance and the market's for that range in the hours before, what each bot made by the direction of its bets
("more" = needs more posts than the market expected when it bought, "fewer", "near" = the range the market expected); then the same for all of them, and every bot as it stands."""
import collections, json, math, sys, time
R = [json.loads(l) for l in open(sys.argv[1], "rb")]; H = lambda t: time.strftime("%d %b %H:%M", time.gmtime(t / 1000 - 18000)); D = collections.defaultdict
M = [r for r in R if r["type"] == "marks"]; F = [r for r in R if r["type"] == "fill"]; S = [r for r in R if r["type"] == "settlement"]
mid = lambda x: ((x[2] or 0.) + (x[3] if x[3] is not None else 1.)) / 2 if (x[2] or x[3] is not None) else None  # one empty side: half way to 0 or 1
info = {r["asset"]: r["market_info"] for r in F}; end = {i["event"]: i["end"] * 1000 for i in info.values()}; win = {}
for r in S:
    i = info.get(r["asset"])
    if i and r["winner"] == (r["asset"] == i["yes"]): win[i["event"]] = win.get(i["event"]) or (i["name"] if r["asset"] == i["yes"] else None)
short = lambda e: e.replace("donald-trump-of-truth-social-posts-", "Trump ").replace("elon-musk-of-tweets-", "Musk ").replace("december-", "Dec").replace("january-", "Jan").replace("-2026", "").replace("-2027", "")
lo = lambda n: int(n.split("-")[0].strip("<+")) if "<" not in n else 0
def table(m, e):
    """ours and the market's chances of every range at this look, the market's made to add up to 1"""
    n, rows = m["markets"][e]; q = [mid(x) if mid(x) is not None else 0. for x in rows]; s = sum(q) or 1.
    return n, [x[0] for x in rows], [x[1] for x in rows], [v / s for v in q]
def median(names, p):
    c = 0.
    for n, v in zip(names, p):
        c += v
        if c >= .5: return n
    return names[-1]
def look(e, t):
    """the last look at this market up to t"""
    k = [m for m in M if e in m["markets"] and m["ts"] <= t]; return k[-1] if k else None
def way(r):
    """does this bet need more posts than the market expected then?"""
    i = r["market_info"]; m = look(i["event"], r["ts"] + 6e5)
    if not m: return "near"
    n, names, ours, his = table(m, i["event"]); md = lo(median(names, his)); x = i["lo"]; yes = r["asset"] == i["yes"]
    side = (x > md) - (x < md); return "near" if not side else ("more" if (side > 0) == yes else "fewer")
def results():
    """profit of every buy, sold or held, by bot, market and direction: {(bot, event, way): [buys, paid, made, by selling, paid that is still open]}"""
    out = D(lambda: [0, 0., 0., 0., 0.]); hold = {}
    for r in sorted(F + S, key=lambda r: r["ts"]):
        k = (r["bot_id"], r["asset"])
        if r["type"] == "settlement":
            for n, c, w in hold.pop(k, []): out[k[0], info[k[1]]["event"], w][2] += (n if r["winner"] else 0.) - c
            continue
        n, p, fee = r["size_u"] / 1e6, r["price_u"] / 1e6, float(r["fee"])
        if r["side"] == "BUY":
            w = way(r); hold.setdefault(k, []).append([n, p * n + fee, w]); o = out[k[0], r["market_info"]["event"], w]; o[0] += 1; o[1] += p * n + fee
        else:
            own = hold.get(k, []); have = sum(x[0] for x in own); got = p * n - fee
            for x in own:
                part = n * x[0] / have; c = x[1] * part / x[0]; g = got * part / n - c; o = out[k[0], r["market_info"]["event"], x[2]]; o[2] += g; o[3] += g; x[0] -= part; x[1] -= c
            hold[k] = [x for x in own if x[0] > 1e-6]
    for (b, a), own in hold.items():
        for n, c, w in own: out[b, info[a]["event"], w][4] += c
    return out, hold
OUT, HOLD = results(); bots = sorted({r["bot_id"] for r in R if r["type"] == "bot_run"}, key=lambda b: int(b[1:])); print(f"{H(R[0]['ts'])} to {H(R[-1]['ts'])} New York, {len(F)} buys and sales, {len(S)} settled")
over = [e for e in end if win.get(e) or any(info[s["asset"]]["event"] == e for s in S)]; LL = D(list)
for e in sorted(over, key=end.get):
    last = look(e, end[e]); n, names, ours, his = table(last, e); w = win.get(e); print(f"\n== {short(e)}, ended {H(end[e])}: {w or 'range unknown'}, {n} posts at our last look {(end[e]-last['ts'])/3.6e6:.1f} h before")
    if w:
        line = []
        for h in (36, 24, 18, 12, 6, 3, 1):
            m = look(e, end[e] - h * 3.6e6)
            if not m: continue
            n, names, ours, his = table(m, e)
            if w in names: k = names.index(w); line.append(f"{h}h: {n} posts, ours {100*ours[k]:.0f}% (middle {median(names, ours)}), market {100*his[k]:.0f}% ({median(names, his)})")
        print("   the range it ended in: " + "\n                          ".join(line))
        for m in M:
            left = (end[e] - m["ts"]) / 3.6e6
            if e in m["markets"] and 1 <= left <= 36:
                n, names, ours, his = table(m, e)
                if w in names: k = names.index(w); LL[e].append((left, math.log(max(ours[k], 1e-3)), math.log(max(his[k], 1e-3))))
        z = LL[e]; print(f"   forecast, 36 h to 1 h before the end: log score ours {sum(a for _,a,_ in z)/len(z):.3f}, market {sum(b for _,_,b in z)/len(z):.3f} (nearer to 0 is better, {len(z)} looks)") if z else None
    for b in bots:
        x = {w: v for (bb, ee, w), v in OUT.items() if bb == b and ee == e}
        if x: print(f"   {b:4s} {sum(v[2] for v in x.values()):+7.1f} of ${sum(v[1] for v in x.values()):.0f} | " + ", ".join(f"{w} {v[2]:+.1f} ({v[0]} buys, ${v[1]:.0f}{f', {v[3]:+.1f} by selling' if v[3] else ''})" for w, v in sorted(x.items())))
print("\n== all markets that are over, by direction")
for b in bots:
    x = D(lambda: [0, 0., 0., 0.])
    for (bb, e, w), v in OUT.items():
        if bb == b and e in over:
            for j in range(4): x[w][j] += v[j]
    print(f"   {b:4s} {sum(v[2] for v in x.values()):+7.1f} of ${sum(v[1] for v in x.values()):.0f} | " + ", ".join(f"{w} {v[2]:+.1f} ({v[0]} buys, ${v[1]:.0f})" for w, v in sorted(x.items())))
print("\n== every bot now: made on finished bets (markets that are over | sold earlier in open ones), open bets at the middle")
last = {}
for m in M:
    for e, (n, rows) in m["markets"].items():
        for x in rows: last[e, x[0]] = x
for b in bots:
    done = sum(v[2] for (bb, e, w), v in OUT.items() if bb == b and e in over); sold = sum(v[2] for (bb, e, w), v in OUT.items() if bb == b and e not in over); paid = val = 0.; by = D(float)
    for (bb, a), own in HOLD.items():
        i = info[a]; x = last.get((i["event"], i["name"]))
        if bb != b or i["event"] in over: continue
        for n, c, w in own:
            q = mid(x) if x and mid(x) is not None else 0.; v = n * (q if a == i["yes"] else 1 - q); paid += c; val += v; by[w] += v - c
    print(f"   {b:4s} {done:+7.1f} | {sold:+6.1f} | open: paid {paid:6.1f}, worth {val:6.1f} ({', '.join(f'{w} {v:+.0f}' for w, v in sorted(by.items()))}) | total {done+sold+val-paid:+7.1f}")
m = M[-1]; print("\n== markets that are open, chance ours/market in %", m["counters"])
for e in m["markets"]:
    if e in end and end[e] > m["ts"]:
        n, names, ours, his = table(m, e); print(f"   {short(e)}, {n} posts, {(end[e]-m['ts'])/3.6e6:.0f} h left, middle ours {median(names, ours)}, market {median(names, his)}: " + " ".join(f"{a}:{100*o:.0f}/{100*q:.0f}" for a, o, q in zip(names, ours, his) if max(o, q) > .03))
