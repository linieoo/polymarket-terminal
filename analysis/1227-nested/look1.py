"""Which events of the study are nested, and do their results agree with that?"""
import gzip, json, sys
from collections import Counter, defaultdict
from datetime import datetime
from names import nested
C, bad, ex, n = Counter(), [], defaultdict(list), 0; rest = Counter()
for i, line in enumerate(gzip.open("/home/user/spec/events.jsonl.gz")):
    e = json.loads(line); n += 1
    if len(e["m"]) < 2: C["single"] += 1; continue
    k, o = nested(e["title"], [m[0] for m in e["m"]], datetime.fromisoformat(e["a"].replace("Z", "+00:00")) if e.get("a") else None); C[k] += 1; won = [e["m"][j][3][0] if e["m"][j][3] else None for j in o]
    if k:
        ok = all(a is None or b is None or a >= b for a, b in zip(won, won[1:])); C[k + (" agrees" if ok else " DISAGREES")] += 1
        if not ok and len(bad) < 14: bad.append((k, e["title"][:70], [(e["m"][j][0][:18], e["m"][j][3][:1]) for j in o][:7]))
        if len(ex[k]) < 4: ex[k].append((e["title"][:60], [e["m"][j][0][:16] for j in o][:5]))
    elif sum(1 for m in e["m"] if m[3] and m[3][0] == 1) > 1 and len(rest) < 4000: rest[e["title"][:80] + " | " + " / ".join(m[0][:14] for m in e["m"][:4])] += 1
print(n, C); [print("  ", k, x) for k, v in ex.items() for x in v]; print("disagree:"); [print("  ", b) for b in bad]; print("several winners, not recognised:", len(rest)); [print("  ", x) for x in list(rest)[:40]]
