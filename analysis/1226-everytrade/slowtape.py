"""The recorded books of the slower coin markets as one table per market: t, S, fair, bid, bid$, ask, ask$, hedge (gain of a Yes share from the coin's own moves so far).  -> newout/slowtape.pkl"""
import sys, os, collections, numpy as np, pandas as pd, time
sys.path.insert(0, "/home/user/ad/analysis/1221-night/slow"); import tape
tape.D = "/home/user/et/tape"; os.environ["TAPE"] = "b-"
t0 = time.time(); M = tape.load(); tape.vols(); print(len(M), "markets", round(time.time() - t0), "s", flush=True); R = {}
for k, A in M.items():
    _, i = np.unique(A[:, 0], return_index=True); A = A[i]; t, S, f = A[:, 0], A[:, 1], A[:, 2]; d = tape.deltas(t, S, f, k); g = np.diff(t) < 120
    h = np.r_[0, np.cumsum(np.where(g, d[:-1] * np.diff(np.log(S)), 0))]; R[k] = np.c_[A, h]
pd.to_pickle(R, "newout/slowtape.pkl"); x = np.concatenate([a[:, 0] for a in R.values()]); print(time.strftime("%d %H:%M", time.gmtime(x.min())), time.strftime("%d %H:%M", time.gmtime(x.max())), round(time.time() - t0), "s")
import re; print(collections.Counter(tape.kind(k) for k in R))
