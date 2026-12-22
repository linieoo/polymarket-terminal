import sys,pickle,glob,pandas as pd; sys.path.insert(0,"/tmp"); import taker_tape as tt
P=[pickle.load(open(p,"rb")) for p in sorted(glob.glob(sys.argv[1] if len(sys.argv)>1 else "/tmp/tt_?.pkl"))]; n=sum(len(p["n"]) for p in P); print("windows",n)
for k in P[0]:
    if k!="n": tt.summ(pd.concat([p[k] for p in P]),k,n)
