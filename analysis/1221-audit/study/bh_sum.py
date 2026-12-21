import pickle,sys,pandas as pd; sys.path.insert(0,"/home/user/audit/work"); import bandtape as bt, glob
P=[pickle.load(open(p,"rb")) for p in sorted(glob.glob("/tmp/bh_?.pkl"))]; n={}
for p in P: n.update(p["n"])
print("windows",len(n),pd.Series(list(n.values())).value_counts().to_dict())
for k in P[0]:
    if k!="n": bt.summ(pd.concat([p[k] for p in P]),k,len(n))
