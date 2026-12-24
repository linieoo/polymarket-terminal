"""The fast bots since 22 Dec: result per dollar, one draw per window end; how often they'd have to win at the price they paid."""
import sys, glob, math, collections
sys.path.insert(0, "/home/user/polymarket-terminal/src")
import orjson
from polysim.dashboard import Tracker
R = collections.defaultdict(list)
for f in sorted(glob.glob("/tmp/ui/real/paper/2026*/telemetry.jsonl")):
    t = Tracker()
    for line in open(f, "rb"): t.row(orjson.loads(line))
    t.flush_single()
    for b, ps in t.positions.items(): R[b] += [p for p in ps if p[1]]
key = lambda s: (s[0], int("".join(c for c in s[1:3] if c.isdigit()) or 0), s)
def line(b, ps):
    cells = collections.defaultdict(lambda: [0., 0.])
    for p in ps: c = cells[p[1] // 60000]; c[0] += p[14]; c[1] += p[11]
    P, C = sum(c[0] for c in cells.values()), sum(c[1] for c in cells.values())
    if not C or len(cells) < 5: return
    r = P / C; se = math.sqrt(sum((c[0] - r * c[1]) ** 2 for c in cells.values())) / C
    top = sorted((c[0] for c in cells.values()), reverse=True)
    print(f"{b:7s} {len(ps):4d} positions {len(cells):4d} windows, ${C:7.0f} in, {P:+8.1f} = {100*r:+6.2f}% (+-{100*se:.2f}) t {r/se if se else 0:+.1f} | best window {top[0]:+.0f}, worst {top[-1]:+.0f}, won {100*sum(p[14]>0 for p in ps)/len(ps):.0f}%")
for b in sorted(R, key=key):
    if b[0] in "gflh": line(b, R[b])
