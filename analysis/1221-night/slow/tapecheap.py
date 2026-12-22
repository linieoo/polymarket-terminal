"""Very cheap sides on every live offer of tonight's tape: v25's rule at 3-15c (1c under the corrected price, $10) next to 15-95c (2c, $20)"""
import tape, tapeseq, tapeadj, numpy as np, pandas as pd
tape.vols(); M=tape.load(); N=tapeadj.adjust(M,1.); T=np.concatenate([v[:,0] for v in M.values()]); print(len(M),"markets",pd.to_datetime(T.min(),unit="s"),"-",pd.to_datetime(T.max(),unit="s"))
for nm,q0,q1,m,usd in (("v25: 15-95c, 2c",.15,.95,.02,20.),("v28: 3-95c, 1c",.03,.95,.01,20.),("15-95c, 1c",.15,.95,.01,20.),("15-95c, 3c",.15,.95,.03,20.)):
    for late in (0,1):
        P=tapeseq.sim(N,m,0.,usd,late,q0,q1); P=P[~P.kind.isin(["15m","5m"])]; tapeseq.line(f"{nm} {'5 s later' if late else 'at once'}",P)
