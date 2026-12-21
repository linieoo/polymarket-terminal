import pickle,sys,glob,os,pandas as pd; sys.path.insert(0,"/home/user/audit/work"); import bandtape as bt
new=set(x.strip()[5:-4] for x in open("/tmp/newtapes.txt")) if len(sys.argv)>1 and sys.argv[1]=="new" else None
ps=[p for p in sorted(glob.glob("/tmp/fin/*.pkl")) if new is None or os.path.basename(p)[:-4] in new]
P=[pickle.load(open(p,"rb")) for p in ps]; n={}
for p in P: n.update(p["n"])
print(len(ps),"tapes",len(n),"windows",pd.Series([v[0] for v in n.values()]).value_counts().to_dict(),"US open",sum(v[1] for v in n.values()))
for k in P[0]:
    if k!="n": bt.summ(pd.concat([p[k] for p in P if len(p[k])]),k,len(n) if "too" in k else sum(1 for v in n.values() if not v[1]))
