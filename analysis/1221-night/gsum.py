import sys,pickle,pandas as pd; sys.path[:0]=["/tmp/gm","/home/user/audit/work","/tmp"]; import gmk
f=sys.argv[1]; P=[pickle.load(open(f"/tmp/gm/{f}_{a}.pkl","rb")) for a in range(4)]
for k in P[0]: gmk.summ(pd.concat([p[k][0] for p in P]),pd.concat([p[k][1] for p in P]),k)
