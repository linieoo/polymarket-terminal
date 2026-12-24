"""Every offer of the 53-hour tape (22 Dec 04:33 to 24 Dec 09:13 UTC): the rule by kind of market and side, sold at our price or held to the end, at once and 5 s late; leftovers at the REAL result."""
import os, sys, json, time, pickle, numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
sys.path.insert(0, "/home/user/ad/analysis/1221-night/slow"); os.chdir("/home/user/slowcheck")
import tape, tapeseq
from concurrent.futures import ProcessPoolExecutor
tape.D = "/home/user/audit/d/slow1224"; os.environ["TAPE"] = "slow-books-"
tape.vols(); M = {k: v for k, v in tape.load().items() if tape.kind(k)[1] != "5m"}
W = json.load(open("results.json")); E = {}
for k, A in M.items():
    if k in W: E[k] = float(W[k])
    else: E[k] = float(np.clip(A[-1, 2], 0, 1))
tapeseq.ENDS = E; tapeseq.LIM["15m"] = (1.5, 14)
def go(a):
    m, x, late, side = a; q = dict(leader=(.5, .95), behind=(.05, .4999))[side]
    P = tapeseq.sim(M, m, x, 20., late, *q); P["m"], P["x"], P["late"], P["side"] = m, x, late, side; return P
def f(P):
    if not len(P): return f"{'-':>40s}"
    g = P.groupby("T").free.sum(); u = P.groupby("T").put.sum(); r = P.free.sum() / P.put.sum(); se = np.sqrt(((g - r * u) ** 2).sum()) / P.put.sum(); return f"{P.buys.sum():4d} ${P.put.sum():6.0f} plain {100*P.raw.sum()/P.put.sum():+6.1f}% free {100*r:+6.1f}% (+-{100*se:4.1f})"
if __name__ == "__main__":
    t0 = time.time(); J = [(m, x, l, s) for m in (.02, .04) for x in (0., 9.) for l in (0, 1) for s in ("leader", "behind")]
    with ProcessPoolExecutor(4) as ex: Z = pd.concat(ex.map(go, J))
    Z.to_pickle("live53.pkl"); print(len(M), "markets", round(time.time() - t0), "s")
    for m in (.04, .02):
        for (kd, s) in ((k, s) for k in ("15m", "1h", "4h", "strikes", "noon") for s in ("leader", "behind")):
            print(f"{100*m:.0f}c {kd:8s}{s:7s}", " | ".join(f"{n}{' late' if l else ''}: {f(Z[(Z.m == m) & (Z.x == x) & (Z.late == l) & (Z.side == s) & (Z.kind == kd)])}" for n, x in (("sold", 0.), ("held", 9.)) for l in (0, 1)), flush=True)
