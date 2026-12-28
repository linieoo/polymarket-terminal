"""q bots: buy at the first sight of a gap or only when it is still there one or two looks (70 s) later? Worth by Kalshi afterwards."""
import gzip, json, sys, statistics as st
from collections import defaultdict
D = "/home/user/live28/twins/"; V = []
for f in ("views-20261227.jsonl.gz", "views-20261228.jsonl.gz"):
    try:
        for x in gzip.open(D + f, "rt"): V.append(json.loads(x))
    except (EOFError, ValueError): pass
KIND = lambda e: "rain" if "rain" in e else "gas" if "gas-price" in e else "ships" if "ship" in e or "transit" in e or "strait" in e else "films"
S = defaultdict(list)      # (event, name, yes) -> [(ts, fair, ask, size)]
for v in V:
    for e, rows in v["views"]:
        for name, c, bid, ask in rows:
            if not c: continue
            S[e, name, True].append((v["ts"], c[0], ask[0] if ask else None, ask[1] if ask else 0)); S[e, name, False].append((v["ts"], 1 - c[0], round(1 - bid[0], 4) if bid else None, bid[1] if bid else 0))
print(len(S), "sides", len(V), "views")
def after(rows, i, h):
    t = rows[i][0] + h * 60
    for r in rows[i:]:
        if r[0] >= t: return r[1] if r[0] - t < 900 else None
    return None
for need in (.04, .02):
    for kind in ("rain", "gas", "films", "ships"):
        out = defaultdict(list)
        for (e, n, y), rows in S.items():
            if KIND(e) != kind: continue
            run = 0; done = {}
            for i, (ts, f, a, z) in enumerate(rows):
                fee = .01 * a * (1 - a) if a else 0; ok = a is not None and .03 <= a <= .97 and z * 1 >= 5 and f - a - fee >= need and (i == 0 or ts - rows[i - 1][0] < 200); run = run + 1 if ok else 0
                for k in (1, 2, 3):
                    if run == k and (k not in done or ts - done[k] > 3600): done[k] = ts; out[k].append((a + fee, f, after(rows, i, 5), after(rows, i, 60)))
        print(f"gap {need:.2f} {kind:6s}", " | ".join(f"look {k}: {len(x)} at {st.mean(r[0] for r in x):.2f}, gap {100 * st.mean(r[1] - r[0] for r in x):+.1f}c, 5 min later {100 * st.mean(r[2] - r[0] for r in x if r[2] is not None) if any(r[2] is not None for r in x) else 0:+.1f}c, 1 h {100 * st.mean(r[3] - r[0] for r in x if r[3] is not None) if any(r[3] is not None for r in x) else 0:+.1f}c" for k, x in sorted(out.items()) if x))
