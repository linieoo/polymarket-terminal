import sys; sys.path.insert(0,"/home/user/lead")
from run11 import *
A0=pd.read_pickle("/home/user/spec/A.pkl"); A0["skill"]=(A0.tp.clip(-2,4).fillna(0)+A0.to.clip(-2,4).fillna(0)+A0.tf.clip(-2,4).fillna(0))/3; A0["cat"]=A0.ev.map(e.cat); A0["k"]=K(A0); A0["at0"]=A0.ts.astype("float64")
def counts(F,Sg,when="ts_f"):
    """how many skilled wallets had bought this side and the other side by then"""
    s=Sg.sort_values(["k","ts"]).assign(one=1); s["n"]=s.groupby("k").one.cumsum(); s=s[["at0","k","n"]].sort_values("at0"); F=F[F[when].notna()].copy(); F["at"]=F[when].astype("float64"); F=F.sort_values("at"); F["o"]=F.k^1
    F=pd.merge_asof(F,s.rename(columns=dict(n="same",at0="t1")),left_on="at",right_on="t1",by="k"); F=pd.merge_asof(F,s.rename(columns=dict(n="opp",at0="t2",k="o")),left_on="at",right_on="t2",by="o"); F[["same","opp"]]=F[["same","opp"]].fillna(0); return F
def tab(r,key,name,cut=1789732800.):
    r=r.assign(K=key); g=r.groupby("K",observed=True); q=r.groupby(["K","ev"],observed=True).pn.sum().groupby(level=0,observed=True).agg(["mean","std","count"]); a=lambda d:100*d.groupby("K",observed=True).pn.sum()/d.groupby("K",observed=True).stake.sum()
    print("==",name); print(pd.DataFrame(dict(n=g.size(),wallets=g.w.nunique(),q=q["count"],price=g.c_f.mean(),we=100*g.pn.sum()/g.stake.sum(),t=q["mean"]/q["std"]*q["count"]**.5,early=a(r[r.ts<=cut]),late=a(r[r.ts>cut]))).round(2).to_string())
if __name__=="__main__":
    for lab,sk,mn in (("skill>1.25, 10+ questions",1.25,10),("skill>1.75, 10+ questions",1.75,10)):
        Sg=A0[(A0.skill>sk)&(A0.ON>=mn)]; F=counts(Sg[Sg.c_f.between(.03,.95)],Sg).sort_values("ts_f").drop_duplicates("k"); print("#####",lab,"first fill of a side:",len(F),"wallets",F.w.nunique()); tellr("all",F.assign(c=F.c_f,fee=F.fee_f,edge=0.,ts=F.ts_f))
        tab(F,F.opp.clip(upper=3),"skilled wallets on the other side"); tab(F,F.same.clip(upper=4),"skilled wallets on this side"); tab(F,F.cat,"kind"); tab(F[F.opp==0],pd.cut((F.ts_f-F.ts)/3600,[0,.2,.5,1,3,8,24]),"hours until the offer (nobody skilled on the other side)")
        tab(F[F.opp==0],pd.cut(F.c_f-F.c,[-1,-.1,-.03,-.005,.005,.015,.031]),"our price above theirs"); tab(F[F.opp==0],pd.cut(F.c_f,[0,.1,.2,.35,.5,.65,.8,.9,.96]),"our price"); tab(F[F.opp==0],F.side,"side (0 = Yes)")
