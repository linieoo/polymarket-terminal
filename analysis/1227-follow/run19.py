import sys; sys.path.insert(0,"/home/user/lead")
from run18 import *
def parts(group="all"):
    """like make(), but keeps the three marks apart"""
    ev=EV.copy(); ev["all"]="all"; X=T[T.won.notna()].copy(); X["pnx"]=X.usd*(X.won-X.c-X.fee)/X.c; X["g"]=X.ev.map(ev.set_index("ev")[group]).astype("category").cat.codes.astype("int32"); X["d"]=X.ev.map(done)
    q=X.groupby(["w","g","ev"],sort=False).agg(p=("pnx","sum"),d=("d","first"),u=("usd","sum")).reset_index(); s=A0[["w","ev","own","pn"]].copy(); s["has"]=s.pn.notna()*1.; z=s.groupby(["w","ev"]).agg(o=("own","sum"),f=("pn","sum"),has=("has","max")).reset_index(); q=q.merge(z,on=["w","ev"],how="left").sort_values("d"); q["np"]=1.; q["no"]=q.o.notna()*1.; q["nf"]=q.has.fillna(0); q[["o","f"]]=q[["o","f"]].fillna(0.)
    for a in "pof": q[a+"1"],q[a+"2"]=q[a],q[a]**2
    c=["p1","p2","o1","o2","f1","f2","np","no","nf","u"]; C=pd.concat([q[["w","g","d"]],q.groupby(["w","g"])[c].cumsum()],axis=1); C["dd"]=C.d.astype("float64")+1; C=C.sort_values("dd")
    B=A0[["w","ev","mk","side","ts","c","won","fee","usd","bought","own","k","at0","cat"]].copy(); m=X.drop_duplicates("ev").set_index("ev").g; B["g"]=B.ev.map(m); B=B.dropna(subset=["g"]); B["g"]=B.g.astype("int32"); B["ts"]=B.ts.astype("float64"); B=B.sort_values("ts"); B=pd.merge_asof(B,C.drop(columns="d"),left_on="ts",right_on="dd",by=["w","g"])
    for a in "pof": N=B["n"+a]; mm=B[a+"1"]/N; sd=np.sqrt((B[a+"2"]/N-mm**2).clip(lower=1 if a!="p" else 1e-6)); B["t"+a]=np.where(N>=3,mm/sd*np.sqrt(N),np.nan); B["t"+a]=B["t"+a].clip(-2,4).fillna(0)
    B["ON"]=B.np.fillna(0); B["c_f"]=B["fee_f"]=B["ts_f"]=B["stake"]=B["pn"]=0.; return B
if __name__=="__main__":
    B=parts(); B.to_pickle("/home/user/spec/Ball.pkl"); C=parts("cat").set_index(["w","ev","mk","side"]); B["scat"]=((C.tp+C.to+C.tf)/3).reindex(pd.MultiIndex.from_frame(B[["w","ev","mk","side"]])).to_numpy()
    B["both"]=(B.tp+B.to+B.tf)/3
    for name,s in (("dollars only",B.tp),("equal stakes only",B.to),("following only",B.tf),("dollars+equal",(B.tp+B.to)/2),("equal+following",(B.to+B.tf)/2),("all three",B.both),("three, all+kind averaged",(B.both+B.scat.fillna(0))/2),("three, best of all and kind",np.maximum(B.both,B.scat.fillna(-9))),("three, both must pass",np.minimum(B.both,B.scat.fillna(-9)))):
        B["skill"]=s; q=[]
        for n_target in (4000,8000):
            x=B[B.ON>=10]; th=np.sort(x.skill.to_numpy())[::-1][min(len(x)-1,n_target*4)]; one(f"{name[:26]} >{th:.2f}",fills(x[x.skill>th],300,86400))
