"""Buys of the 4c rule held to the end, 21 Nov - 20 Dec, split by where the coin came from in the minutes before: with the move or against it?"""
import sys, json, pickle, glob, numpy as np, pandas as pd
sys.path.insert(0, "/home/user/ad/analysis/1221-night/slow"); sys.path.insert(0, "/home/user/audit/slow")
import calmfee as cf
src = cf.src; a = "sgn*M3[i],x*qq[i],"; assert src.count(a) == 1; src = src.replace(a, "sgn*M3[i],yy,x*qq[i],")
def job(a):
    c, k = a; g = {'R0': .07, 'CUT': cf.CUT}; exec(src, g)
    D = [(kd, cc, A[A["T"] >= cf.CUT - 86400], kw) for kd, cc, A, kw in pickle.load(open(f'/home/user/audit/slow/seqtabm1-{c}.pkl', 'rb')) if k in kd]; g['DATA'] = D; out = []
    for test in ('first', 'late', 'against', 'hardest'):
        o = json.loads('{%s}' % cf.R); o.update(lam=0, quiet=.04, busy=.04, yt=9., only=k, late=int(test in ('late', 'hardest')))
        if test in ('against', 'hardest'): o['opp'] = cf.SPR[k][c]
        out += [(test, c, k, *x[2:15]) for x in g['one']((c, o))[4] if x[4] >= cf.CUT]
    return out
if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor
    J = [("btc", "hourly strikes"), ("eth", "hourly strikes"), ("btc", "hourly windows"), ("eth", "hourly windows"), ("btc", "4-hour windows")]; Z = []
    with ProcessPoolExecutor(3) as ex:
        for o in ex.map(job, J): Z += o
    P = pd.DataFrame(Z, columns="test coin kind market ts T left q gap nn m5 m10 m30 yes put pnl".split()); P["yes"] = P.yes.astype(bool); P["up"] = np.where(P.yes, 1, -1)
    for c in ("btc", "eth"):
        fs = sorted(glob.glob(f"/home/user/audit/d/bin1s{'' if c == 'btc' else '_eth'}/2026-1*.npy")); w = P.coin == c
        t = np.concatenate([pd.Timestamp(f[-14:-4]).timestamp() + np.arange(len(np.load(f))) for f in fs]); p = np.log(pd.Series(np.concatenate([np.load(f) for f in fs])).ffill().values)
        at = lambda s: p[np.clip(np.searchsorted(t, s, "right") - 1, 0, len(t) - 1)]; ts = P.ts[w].values
        for m in (1, 5, 15, 60): P.loc[w, f"r{m}"] = (at(ts) - at(ts - 60 * m)) * 1e4 * P.up[w].values
        P.loc[w, "sd"] = np.sqrt(np.mean([(at(ts - 60 * j) - at(ts - 60 * j - 60)) ** 2 for j in range(120)], 0)) * 1e4
    P.to_pickle("with.pkl"); print(len(P), P.r15.isna().sum())
