import pickle,sys,glob,pandas as pd; sys.path.insert(0,"/home/user/audit/work"); import lockmk
P=[pickle.load(open(p,"rb")) for p in sorted(glob.glob("/tmp/lm_?.pkl"))]
for k in P[0]:
    R=pd.concat([p[k][0] for p in P]); V=pd.concat([p[k][1] for p in P]); lockmk.rep(R,V,k)
    b=V[V.pnl<-5]; 
    if len(b): print("     losing windows:",b[["start","per","pnl","sh"]].round(1).to_dict("records"))
