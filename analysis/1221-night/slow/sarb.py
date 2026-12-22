"""Riskless combinations between slow markets on real books (once a minute): pay less than what the set must pay out, after fees."""
import sys; sys.path.insert(0,"/home/user/audit/slow"); import numpy as np, pandas as pd, slowlib as s, itertools, glob
M=s.markets(False); B=pd.concat([pd.read_csv(f,on_bad_lines="skip") for f in sorted(glob.glob("/home/user/audit/d/slowbooks/books-*.csv.gz"))]); print(len(B),"rows",B.ts.nunique(),"minutes",B.market.nunique(),"markets; parsed",M.shape)
B["fee"]=.01*B.ask*(1-B.ask); B["c"]=B.ask+B.fee; A=B.pivot_table(index="ts",columns=["market","outcome"],values="c"); Q=B.pivot_table(index="ts",columns=["market","outcome"],values="ask_size"); have=set(B.market)
M=M[M.index.isin(have)]; print(M.groupby(["kind","coin"]).size().to_dict()); res=[]
def add(tag,legs,pay,names):
    try: c=sum(A[l] for l in legs); q=pd.concat([Q[l] for l in legs],axis=1).min(axis=1)
    except KeyError: return
    g=(pay-c)*100; k=g>0
    if k.any(): res.append((tag,names,int(k.sum()),round(float(g[k].max()),2),round(float(g[k].median()),2),round(float(q[k].median())),round(float((g[k]*q[k]).max()/100),2)))
for (c,ev),g in M[M.kind=="above"].groupby(["coin","event"]):
    g=g.sort_values("lo")
    for (a,x),(b,y) in itertools.combinations(g.iterrows(),2): add("above: Yes low + No high",[(a,"Yes"),(b,"No")],1.,f"{c} {ev[:40]} {x.lo:.0f}/{y.lo:.0f}")
for (c,ev),g in M[M.kind=="between"].groupby(["coin","event"]):
    g=g.sort_values("lo"); n=len(g); full=(g.lo.values[1:]==g.hi.values[:-1]).all() and g.lo.iloc[0]<=0 and np.isinf(g.hi.iloc[-1]); 
    if full: add("between: all Yes",[(a,"Yes") for a in g.index],1.,f"{c} {ev[:40]} n={n}"); add("between: all No",[(a,"No") for a in g.index],n-1.,f"{c} {ev[:40]} n={n}")
ab=M[M.kind=="above"]; bt=M[M.kind=="between"]
for (c,T),g in ab.groupby(["coin","T"]):
    h=bt[(bt.coin==c)&(bt["T"]==T)].sort_values("lo")
    if len(h)==0: continue
    for a,x in g.iterrows():
        up=h[h.lo>=x.lo]; dn=h[h.hi<=x.lo]
        if len(up) and up.lo.iloc[0]==x.lo: add("No above + Yes of every bucket above",[(a,"No")]+[(b,"Yes") for b in up.index],1.,f"{c} {pd.to_datetime(T,unit='s'):%d %b} {x.lo:.0f}")
        if len(dn) and dn.hi.iloc[-1]==x.lo: add("Yes above + Yes of every bucket below",[(a,"Yes")]+[(b,"Yes") for b in dn.index],1.,f"{c} {pd.to_datetime(T,unit='s'):%d %b} {x.lo:.0f}")
    for (a,x),(b,y) in itertools.combinations(g.sort_values("lo").iterrows(),2):
        k=h[(h.lo==x.lo)&(h.hi==y.lo)]
        for m in k.index: nm=f"{c} {pd.to_datetime(T,unit='s'):%d %b} {x.lo:.0f}-{y.lo:.0f}"; add("No low + Yes high + Yes between",[(a,"No"),(b,"Yes"),(m,"Yes")],1.,nm); add("Yes low + No high + No between",[(a,"Yes"),(b,"No"),(m,"No")],2.,nm)
ht=M[M.kind=="hit"]
for c in ("btc","eth"):
    H=ht[ht.coin==c]; V=ab[ab.coin==c]
    for h,x in H.iterrows():
        for v,y in V.iterrows():
            if x.t0-60<=y["T"]<=x["T"]+60:
                if x.up and y.lo>=x.lo: add("Yes reach + No above",[(h,"Yes"),(v,"No")],1.,f"{c} reach {x.lo:.0f} by {pd.to_datetime(x['T'],unit='s'):%d %b} / above {y.lo:.0f} {pd.to_datetime(y['T'],unit='s'):%d %b}")
                if not x.up and y.lo<=x.lo: add("Yes dip + Yes above",[(h,"Yes"),(v,"Yes")],1.,f"{c} dip {x.lo:.0f} by {pd.to_datetime(x['T'],unit='s'):%d %b} / above {y.lo:.0f} {pd.to_datetime(y['T'],unit='s'):%d %b}")
        for h2,y in H.iterrows():
            if h2==h or x.up!=y.up: continue
            if y.t0>=x.t0-60 and y["T"]<=x["T"]+60 and ((y.lo>=x.lo) if x.up else (y.lo<=x.lo)): add("Yes hit (wider) + No hit (narrower)",[(h,"Yes"),(h2,"No")],1.,f"{c} {'reach' if x.up else 'dip'} {x.lo:.0f} {pd.to_datetime(x.t0,unit='s'):%d %b}-{pd.to_datetime(x['T'],unit='s'):%d %b} / {y.lo:.0f} {pd.to_datetime(y.t0,unit='s'):%d %b}-{pd.to_datetime(y['T'],unit='s'):%d %b}")
R=pd.DataFrame(res,columns=["set","which","minutes","best c","median c","shares","best $"]); print(R.groupby("set").agg(n=("which","size"),minutes=("minutes","sum"),best=("best c","max"),dollars=("best $","max")).to_string()); print(R.sort_values("best $",ascending=False).head(40).to_string(index=False))
