"""As pastside.py, but every buy is held to the end (no early sale): leaders and followers by coin."""
import sys, json, pickle, time, numpy as np, pandas as pd
sys.path.insert(0, "/home/user/ad/analysis/1221-night/slow"); sys.path.insert(0, "/home/user/audit/slow")
import calmfee as cf
def job(a):
    c, k = a; g = {'R0': .07, 'CUT': cf.CUT}; exec(cf.src, g)
    D = [(kd, cc, A[A["T"] >= cf.CUT - 86400], kw) for kd, cc, A, kw in pickle.load(open(f'/home/user/audit/slow/seqtabm1-{c}.pkl', 'rb')) if k in kd]; g['DATA'] = D; out = []
    for n, m in (("4c", .04), ("2c", .02)):
        for test in ('first', 'late', 'against', 'hardest'):
            o = json.loads('{%s}' % cf.R); o.update(lam=0, quiet=m, busy=m, yt=9., only=k, late=int(test in ('late', 'hardest')))
            if test in ('against', 'hardest'): o['opp'] = cf.SPR[k][c]
            out += [(n, test, c, k, x[2], x[3], x[4], x[5], x[6], x[7], x[12], x[13]) for x in g['one']((c, o))[4] if x[4] >= cf.CUT]
    return a, out
if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor
    J = [("btc", "hourly windows"), ("btc", "4-hour windows"), ("btc", "noon"), ("btc", "hourly strikes"), ("eth", "hourly windows"), ("eth", "hourly strikes"), ("sol", "hourly windows"), ("sol", "noon")]; Z = []
    with ProcessPoolExecutor(3) as ex:
        for a, o in ex.map(job, J): Z += o
    P = pd.DataFrame(Z, columns="rule test coin kind market ts T left q gap put pnl".split()); P["side"] = np.where(P.q >= .5, "leader", "behind"); P.to_pickle("/home/user/slowcheck/pasthold.pkl")
    def j(g):
        r = g.pnl.sum() / g.put.sum(); u = (g.pnl - r * g.put).groupby(g["T"]).sum(); return f"{len(g):5d} ${g.put.sum()/30:5.0f}/day {100*r:+6.1f}% (+-{100*np.sqrt((u**2).sum())/g.put.sum():4.1f})"
    for rule in ("4c", "2c"):
        print(f"\nfrom {rule} under our price on, HELD TO THE END, 21 Nov - 20 Dec")
        for (kd, s, c), g in P[P.rule == rule].groupby(["kind", "side", "coin"]):
            print(f"  {kd:15s}{s:7s}{c}", " | ".join(f"{t}: {j(h)}" for t in ("first", "late", "against", "hardest") for h in [g[g.test == t]] if len(h) > 15))
