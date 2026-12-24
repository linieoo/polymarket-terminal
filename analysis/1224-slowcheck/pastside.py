"""The calm rule on the trades real takers made since 21 Nov (1 % fee): the leader's side and the other side apart.
Tests: first = at every offer; late = always 2 s late; against = the other side of the last taker's trade with live spreads; hardest = against and late."""
import sys, json, pickle, time, numpy as np, pandas as pd
sys.path.insert(0, "/home/user/ad/analysis/1221-night/slow"); sys.path.insert(0, "/home/user/audit/slow")
import calmfee as cf
def job(a):
    c, k = a; g = {'R0': .07, 'CUT': cf.CUT}; exec(cf.src, g)
    D = [(kd, cc, A[A["T"] >= cf.CUT - 86400], kw) for kd, cc, A, kw in pickle.load(open(f'/home/user/audit/slow/seqtabm1-{c}.pkl', 'rb')) if k in kd]; g['DATA'] = D; out = []
    for n in ("v17", "v28"):
        for test in ('first', 'late', 'against', 'hardest'):
            o = json.loads('{%s,%s}' % (cf.R, cf.S[n])); o['only'] = k; o['late'] = int(test in ('late', 'hardest'))
            if test in ('against', 'hardest'): o['opp'] = cf.SPR[k][c]
            rec = g['one']((c, o))[4]
            out += [(n, test, c, k, x[2], x[3], x[4], x[5], x[6], x[7], x[12], x[13]) for x in rec if x[4] >= cf.CUT]
    return a, out
if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor, as_completed
    J = [(c, k) for c in ("btc", "eth", "sol", "xrp") for k in cf.SPR]; Z = []; t0 = time.time()
    with ProcessPoolExecutor(3) as ex:
        for f in as_completed([ex.submit(job, j) for j in J]):
            a, o = f.result(); Z += o; print(a, len(o), round(time.time() - t0), "s", flush=True)
    pd.DataFrame(Z, columns="rule test coin kind market ts T left q gap put pnl".split()).to_pickle("/home/user/slowcheck/pastside.pkl"); print("done", len(Z), flush=True)
