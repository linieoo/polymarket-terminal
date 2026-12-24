"""Slow bots, finished positions since 22 Dec: by price paid, coin and kind; one draw per quarter hour in which they end."""
import sys, collections, math
sys.path.insert(0, "/home/user/polymarket-terminal/src")
import orjson
from polysim.dashboard import Tracker
t = Tracker(slow=True)
for line in open(sys.argv[1], "rb"): t.row(orjson.loads(line))
t.flush_single()
def kind(s): return "15m" if "-15m-" in s else "5m" if "-5m-" in s else "1h" if "-1h-" in s else "4h" if "-4h-" in s else "daily" if "up-or-down" in s else "strikes" if s.endswith("-et") else "noon"
coin = lambda s: "btc" if s.startswith(("btc", "bitcoin")) or "-bitcoin-" in s else "eth" if s.startswith(("eth", "ethereum")) or "-ethereum-" in s else "sol" if s.startswith(("sol", "solana")) or "-solana-" in s else "xrp"
def judge(name, ps):
    cells = collections.defaultdict(lambda: [0., 0.])
    for p in ps: c = cells[p[1] // 900_000]; c[0] += p[14]; c[1] += p[11]
    R, C = sum(c[0] for c in cells.values()), sum(c[1] for c in cells.values())
    if len(cells) < 4 or not C: return
    r = R / C; se = math.sqrt(sum((c[0] - r * c[1]) ** 2 for c in cells.values())) / C
    print(f"  {name:34s} {len(ps):5d} pos {len(cells):4d} ends ${C:7.0f} {R:+7.0f} = {100*r:+6.1f}% (+-{100*se:.1f}) t {r/se if se else 0:+.1f}")
G = {"calm rule (v17 v28 v30-v33)": ["v17", "v28", "v30", "v31", "v32", "v33"], "v9 v9s v15 (+ v9b, v15b by dollar)": ["v9", "v9s", "v15"], "v8 v8w": ["v8", "v8w"], "15m: v10 v10s v11": ["v10", "v10s", "v11"], "v5 v5h v5s v6 v7 v4": ["v5", "v5h", "v5s", "v6", "v7", "v4"]}
for nm, bots in G.items():
    ps = [p for b in bots for p in t.positions[b] if p[1]]
    print(nm); judge("all", ps)
    for lo, hi in ((0, .2), (.2, .35), (.35, .5), (.5, .65), (.65, .8), (.8, 1)): judge(f"price {100*lo:.0f}-{100*hi:.0f}c", [p for p in ps if lo <= p[7] < hi])
    for k in ("15m", "1h", "4h", "strikes", "noon", "daily"):
        judge(k, [p for p in ps if kind(p[2]) == k])
        if k in ("1h", "strikes", "15m", "4h", "noon"):
            judge(f"   {k} favourite", [p for p in ps if kind(p[2]) == k and p[7] >= .5]); judge(f"   {k} underdog", [p for p in ps if kind(p[2]) == k and p[7] < .5])
    for c in ("btc", "eth", "sol", "xrp"): judge(c, [p for p in ps if coin(p[2]) == c])
print("\nCALM RULE + v9 family, before and since 23 Dec 5 AM NY")
B = ["v17", "v28", "v30", "v31", "v32", "v33", "v9", "v9s", "v15"]; D23 = 1798020000000
ps = [p for b in B for p in t.positions[b] if p[1]]
for nm, a, b in (("until 23 Dec 5 AM", 0, D23), ("since", D23, 9e15)):
    print(nm)
    for k in ("1h", "4h", "strikes", "noon"):
        for s, lo, hi in (("favourite", .5, 1.1), ("underdog", 0, .5)): judge(f"{k} {s}", [p for p in ps if kind(p[2]) == k and lo <= p[7] < hi and a <= p[0] < b])
