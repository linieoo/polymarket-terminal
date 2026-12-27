import sys; sys.path.insert(0,"/home/user/lead")
from run7 import *
def record(T,least=20.):
    """per wallet and kind: what following it earned so far (questions that are over): first buy of a side, next other trade 5+ min later at most 3c dearer, within 24 h, $20"""
    X=T[(T.bought==1)&(T.usd>=least)&T.won.notna()&T.c.between(.03,.95)].copy(); X["g"]=X.ev.map(e.cat); s=X.sort_values("ts").drop_duplicates(["w"]+KEY)[["w","g"]+KEY+["ts","c","won"]]
    return s
if __name__=="__main__":
    import time; t0=time.time()
    # follower's result for every first buy of every wallet that ever had a record (n>=5) in the kind: vectorised by market side
    A=S[(S.bought==1)&(S.n>=1)&S.c.between(.03,.95)&S.ev.map(e.done).notna()].copy(); A=A.sort_values("ts").drop_duplicates(["w"]+KEY); print(len(A),"first buys",round(time.time()-t0),"s")
    # next trade of someone else at most 3c dearer within 24 h: search market side by market side
    t=T[KEY+["ts","c","fee","w"]].sort_values(KEY+["ts"],kind="stable"); kt=(t.ev.to_numpy("int64")*1000+t.mk.to_numpy("int64"))*2+t.side.to_numpy("int64"); ka=(A.ev.to_numpy("int64")*1000+A.mk.to_numpy("int64"))*2+A.side.to_numpy("int64")
    tt,tc,tf,tw=t.ts.to_numpy(),t.c.to_numpy(),t.fee.to_numpy(),t.w.to_numpy(); lo=np.searchsorted(kt,ka,"left"); hi=np.searchsorted(kt,ka,"right"); at,ac,aw=A.ts.to_numpy("float64"),A.c.to_numpy(),A.w.to_numpy(); cf=np.full(len(A),np.nan); ff=cf.copy(); tsf=cf.copy()
    for i in range(len(A)):
        a=lo[i]+np.searchsorted(tt[lo[i]:hi[i]],at[i]+300,"left"); b=lo[i]+np.searchsorted(tt[lo[i]:hi[i]],at[i]+86400,"left")
        if a<b:
            z=np.flatnonzero((tc[a:b]<=ac[i]+.03+1e-6)&(tw[a:b]!=aw[i])&(tc[a:b]>=.03))
            if len(z): j=a+z[0]; cf[i],ff[i],tsf[i]=tc[j],tf[j],tt[j]
    A["c_f"],A["fee_f"],A["ts_f"]=cf,ff,tsf; A["stake"]=np.minimum(20,200*A.c_f); A["pn"]=A.stake*(A.won-A.c_f-A.fee_f)/A.c_f; A["own"]=np.minimum(20.,200*A.c)*(A.won-A.c-A.fee)/A.c; A["done0"]=A.ev.map(e.done); print("followed",int(A.c_f.notna().sum()),round(time.time()-t0),"s")
    # the record of following a wallet: per question, known when it is over
    q=A.groupby(["w","g","ev"]).agg(fp=("pn","sum"),fn=("pn","count"),op=("own","sum"),d=("done0","first")).reset_index().sort_values("d")
    for a,b in (("fp2",q.fp**2),("op2",q.op**2),("has",(q.fn>0)*1.),("one",1.)): q[a]=b
    C=q.groupby(["w","g"])[["fp","fp2","has","op","op2","one"]].cumsum(); C.columns=["FP","FP2","FN","OP","OP2","ON"]; q=pd.concat([q[["w","g","d"]],C],axis=1); q["d"]=q.d.astype("float64")+1; q=q.sort_values("d"); A=A.sort_values("ts"); A["ts"]=A.ts.astype("float64"); A=pd.merge_asof(A,q,left_on="ts",right_on="d",by=["w","g"])
    for a,s,s2,n in (("tf","FP","FP2","FN"),("to","OP","OP2","ON")): m=A[s]/A[n].clip(lower=1); sd=np.sqrt((A[s2]/A[n].clip(lower=1)-m**2).clip(lower=1)); A[a]=np.where(A[n]>=3,m/sd*np.sqrt(A[n]),np.nan)
    A["mf"]=A.FP/A.FN.clip(lower=1); A["mo"]=A.OP/A.ON.clip(lower=1); A["cat"]=A.ev.map(e.cat); A.to_pickle("/home/user/spec/A.pkl"); print(round(time.time()-t0),"s")
