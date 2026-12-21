import numpy as np, pandas as pd
R=pd.read_pickle("R.pkl"); T=pd.read_pickle("T.pkl"); F=pd.read_pickle("F6.pkl")
R["sec"]=(R.start+R.len-R.left).astype(int); T["sec"]=np.floor(T.ts).astype(int)-1
T["up_buy"]=np.where((T.outcome=="Up")==(T.side.str.upper().str[0]=="B"),1,0)
r=R[(R.len==300)&(R.zv.abs()>=2)&R.agree&R.left.between(20,120)]
t=T[(T.ser=="5m")&(T.left<290)]
x=t.groupby(["start","sec","up_buy"]).agg(p=("pb","mean"),pmin=("pb","min"),pmax=("pb","max"),sh=("size","sum")).reset_index()
q=r[["start","sec","zv","up","left","per"]].copy(); q["up_buy"]=(q.zv>0).astype(int)
y=q.assign(sec=q.sec+1).merge(x,on=["start","sec","up_buy"]); y=y[(y.p>=.9-1e-9)&(y.p<=.99+1e-9)].sort_values(["start","sec"]).drop_duplicates("start")
won=(y.up_buy==1)==y.up; L=y[~won]; print(L.to_string())
have=set(F.start.unique()); print("covered by a1 rows:", [(s in have) for s in L.start], "| of all", y.start.isin(have).mean())
print("in covered windows lost", (~won[y.start.isin(have)]).sum(), "/", y.start.isin(have).sum(), " not covered lost", (~won[~y.start.isin(have)]).sum(), "/", (~y.start.isin(have)).sum())
for s in L.start:
    print("window",s,pd.to_datetime(s,unit="s"))
    d=R[(R.start==s)&(R.len==300)&(R.left<130)]; f=F[F.start==s].set_index("sec")
    z=d.set_index("sec"); 
    for sec in range(int(L[L.start==s].sec.iloc[0])-6,s+300-4,4):
        if sec in z.index:
            tr=t[(t.start==s)&(t.sec==sec)]
            print(sec-s-300, "z",round(z.zv[sec],2),"z1",round(z.z1[sec],2),"d$",round(z.d[sec],1), "| paper ask", (round(f.askd[sec],3), round(f.mid[sec],3)) if sec in f.index else None, "| trades", len(tr), tr.assign(q=np.where(tr.up_buy==1,tr.pb,1-tr.pb)).q.round(3).tolist()[:6])
    print("final - K", d.fin.iloc[0])
