import sys,pickle,glob,pandas as pd; sys.path.insert(0,"/tmp"); import jump
P=[pickle.load(open(p,"rb")) for p in sorted(glob.glob("/tmp/jp_?.pkl"))]; n=sum(len(p["n"]) for p in P); print("windows",n)
for k in P[0]:
    if k!="n": jump.summ(pd.concat([p[k] for p in P]),k,n)
