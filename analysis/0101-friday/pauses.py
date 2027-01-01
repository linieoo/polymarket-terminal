"""How often does the program of the fast bots stand still, run by run (read only)?   pauses.py [FOLDER WITH RUNS] [HOW MANY RUNS]
A run writes one row every ten seconds with its longest pause (stall_ms). Until a79fc5e (26 December) every bot walked over all markets of the run each time a new one opened,
so the pauses came in the first half minute of the five minutes and grew with the age of the run."""
import json, sys, time
from pathlib import Path
D = Path(sys.argv[1] if len(sys.argv) > 1 else "data/paper"); runs = sorted(p for p in D.iterdir() if (p / "health.jsonl").exists())[-int(sys.argv[2]) if len(sys.argv) > 2 else -3:]
ny = lambda ms: time.strftime("%d %b %H:%M", time.gmtime(ms / 1000 - 18000)); mean = lambda v: sum(v) / max(1, len(v))
def show(name, R):
    S = [(r["ts"], r["stall_ms"], (r.get("own_ms") or [0, 0, 0])[1] or 0) for r in R]
    if not S: return
    new = [x for x in S if x[0] / 1000 % 300 < 35]; old = [x for x in S if x[0] / 1000 % 300 >= 35]; q = sorted(x[1] for x in new) or [0]
    print(f"  {name}: {len(S)} pieces of 10 s, pause over 750 ms in {sum(x[1] > 750 for x in S)} ({100*mean([x[1] > 750 for x in S]):.2f}%), over 250 ms in {100*mean([x[1] > 250 for x in S]):.1f}% | first 35 s of a window: "
          f"usual {q[len(q)//2]:.0f} ms, one in ten over {q[int(len(q)*.9)]:.0f}, longest {q[-1]:.0f}, over 750 {sum(x[1] > 750 for x in new)} of {len(new)} | later: over 750 {sum(x[1] > 750 for x in old)} of {len(old)} | wait for our own program, 9 of 10 trades under {mean([x[2] for x in new]):.0f} ms, later {mean([x[2] for x in old]):.0f}")
for p in runs:
    R = [r for l in open(p / "health.jsonl", "rb") if l[:1] == b"{" and l.endswith(b"}\n") for r in [json.loads(l)] if r.get("stall_ms") is not None and "ts" in r]
    if R: print(p.name, ny(R[0]["ts"]), "to", ny(R[-1]["ts"]), "New York,", len(R[-1].get("bots", {})), "bots")
    show("first 30 min", [r for r in R if r["ts"] < R[0]["ts"] + 18e5]); show("the rest", [r for r in R if r["ts"] >= R[0]["ts"] + 18e5])
