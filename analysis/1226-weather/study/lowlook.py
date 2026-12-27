"""lows on real offers, 18-26 Dec: which bets of ours lose?  lowlook.py h0 h1 edge"""
from dayeval import *
h0,h1,e0=int(sys.argv[1]),int(sys.argv[2]),float(sys.argv[3]); D=load("day.pkl"); D=D[(D.kind=="lowe")&(D.d>=dt.date(2026,12,18))&(D.h>=h0)&(D.h<h1)].reset_index(drop=True); ev=D.ev.values; tau=D.tau.values.astype("int64"); q=mids(ev,tau); s=q.sum(1); PM=chances(D); b,a,has=sim2.quotes(ev,tau+60)
res=pd.read_pickle("dayeval.pkl"); w={}
A=np.array([.39,1.2]); p=pool(PM,np.clip(q/s[:,None],1e-4,1),A); ok=np.isfinite(s)&(s>.5)&(s<3)&has.all(1); L=[]
for yes in (1,0):
    c=a if yes else 1-b; pr=p if yes else 1-p; pm=PM if yes else 1-PM; g=(pr-c-fee(c)>=e0)&(c>.02)&(c<.96)&ok[:,None]; i,j=np.where(g); L.append(pd.DataFrame(dict(ev=ev[i],row=i,mk=j,yes=yes,h=D.h.values[i],c=c[g],p=pr[g],model=pm[g],bid=(b if yes else 1-a)[g],won=(D.w.values[i]==j)==bool(yes),d=D.d.values[i],st=D.st.values[i])))
L=pd.concat(L).sort_values("h").drop_duplicates(["ev","mk","yes"]); L["e"]=L.won-L.c-fee(L.c); L["r"]=L.e/L.c
print(len(L),"bets",round(L.e.mean()*100,1),"c a share",round(L.r.mean()*100,1),"% p",round(L.p.mean(),2),"model",round(L.model.mean(),2),"paid",round(L.c.mean(),2),"won",round(L.won.mean(),2))
for k in ("yes","d"): print(L.groupby(k).agg(n=("e","size"),c=("c","mean"),p=("p","mean"),model=("model","mean"),won=("won","mean"),e=("e","mean"),r=("r","mean")).round(2).to_string())
L["cb"]=pd.cut(L.c,[0,.1,.2,.35,.5,.65,.8,.9,1]); print(L.groupby(["yes","cb"],observed=True).agg(n=("e","size"),c=("c","mean"),p=("p","mean"),model=("model","mean"),bid=("bid","mean"),won=("won","mean"),e=("e","mean")).round(2).to_string())
L["sb"]=pd.cut(L.c-L.bid,[-1,.03,.06,.12,.25,.5,1]); print(L.groupby(["yes","sb"],observed=True).agg(n=("e","size"),c=("c","mean"),p=("p","mean"),model=("model","mean"),won=("won","mean"),e=("e","mean")).round(2).to_string())
S=L.groupby("st").agg(n=("e","size"),e=("e","sum"),won=("won","mean"),p=("p","mean")).sort_values("e"); print(S.round(2).T.to_string())
