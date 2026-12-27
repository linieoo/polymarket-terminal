import sys; sys.path.insert(0,"/home/user/lead")
import run14 as R
from run14 import *
def make(group,half=None):
    """A (first buys with the record of their wallet) for another grouping of questions: 'all' together, 'cat', or fine families; HALF = half-life of the record in days"""
    ev=EV.copy(); ev["all"]="all"; ev["fine"]=ev.fam.str.replace(r"-M$","",regex=True).str[:28]
    X=T[T.won.notna()].copy(); X["pnx"]=X.usd*(X.won-X.c-X.fee)/X.c; X["g"]=X.ev.map(ev.set_index("ev")[group]).astype("category").cat.codes.astype("int32"); X["d"]=X.ev.map(done)
    q=X.groupby(["w","g","ev"],sort=False).agg(p=("pnx","sum"),d=("d","first")).reset_index()
    s=A0[["w","ev","own","pn"]].copy(); s["g"]=s.ev.map(X.drop_duplicates("ev").set_index("ev").g); s=s.dropna(subset=["g"]); s["has"]=s.pn.notna()*1.; z=s.groupby(["w","ev"]).agg(o=("own","sum"),f=("pn","sum"),has=("has","max")).reset_index(); q=q.merge(z,on=["w","ev"],how="left").sort_values("d"); q["one"]=1.; q["on"]=q.o.notna()*1.; q[["o","f","has"]]=q[["o","f","has"]].fillna(0.)
    if half: wt=np.exp((q.d-q.d.min())/DAY*np.log(2)/half)
    else: wt=1.
    for a,v in (("p1",q.p),("p2",q.p**2),("o1",q.o),("o2",q.o**2),("f1",q.f),("f2",q.f**2),("np",q.one),("no",q.on),("nf",q.has)): q[a]=v*wt
    q["cnt"]=q.one; c=["p1","p2","o1","o2","f1","f2","np","no","nf","cnt"]; C=pd.concat([q[["w","g","d"]],q.groupby(["w","g"])[c].cumsum()],axis=1); C["d"]=C.d.astype("float64")+1; C=C.sort_values("d")
    B=A0[["w","ev","mk","side","ts","c","won","fee","usd","bought","own","k","at0","cat"]].copy(); B["g"]=B.ev.map(X.drop_duplicates("ev").set_index("ev").g); B=B.dropna(subset=["g"]); B["g"]=B.g.astype("int32"); B["ts"]=B.ts.astype("float64"); B=B.sort_values("ts"); B=pd.merge_asof(B,C.rename(columns=dict(d="dd")),left_on="ts",right_on="dd",by=["w","g"])
    tt=[]
    for a,n in (("p","np"),("o","no"),("f","nf")):
        N=B[n]; m=B[a+"1"]/N; n_eff=B.cnt*(B[n]/B.np); sd=np.sqrt((B[a+"2"]/N-m**2).clip(lower=1 if a!="p" else 1e-6)); t=np.where(n_eff>=3,m/sd*np.sqrt(n_eff if not half else np.minimum(n_eff,half/7*3)),np.nan); tt.append(pd.Series(t,B.index).clip(-2,4).fillna(0))
    B["skill"]=sum(tt)/3; B["ON"]=B.cnt.fillna(0); B["c_f"]=B["fee_f"]=B["ts_f"]=B["stake"]=B["pn"]=0.; return B
if __name__=="__main__":
    for g,h in (("cat",None),("all",None),("fine",None),("cat",60),("cat",120),("all",90)):
        B=make(g,h); print("== record by",g,"half-life",h)
        for sk,n in ((1.25,10),(1.75,10),(2.25,10)): S1=B[(B.skill>sk)&(B.ON>=n)]; one(f"skill>{sk} n>={n} ({S1.w.nunique()} wallets)",fills(S1,300,86400))
        if g!="cat" or h: B[["w","ev","mk","side","skill","ON"]].to_pickle(f"/home/user/spec/B_{g}_{h}.pkl")
    base=A0.set_index(["w","ev","mk","side"]); 
