"""the three tests with a fair price of three parts: chances after the newest run, the market's own, chances after the older runs (weights of earlier days, all hours of the same kind alike).
g3bets.py gv_new.pkl gv_old.pkl OUT.pkl [2|3 parts] [hour classes: all|HC]"""
from gbook import *
import gtape, greal, gquote
from g3f import fit3, L, soft
CUT=dt.date(2026,12,17)
def fair(new,old,parts=3,classes=None,step=7,first=14):
    """walk-forward: weights by kind and hour class from the days before; early days get the first fit's weights only once there is one"""
    D,PM,Q,q=build(new); D2,PO,_,_=build(old); key=lambda d:d.ev.values.astype("int64")*10000+d.q.values; k2=pd.Series(np.arange(len(D2)),index=key(D2)).reindex(key(D)).values; ok=np.isfinite(k2); po=np.full(PM.shape,np.nan,"float32"); po[ok]=PO[k2[ok].astype(int)]
    di=D.di.values; hc=classes or [-36,0,13,23]; c=np.digitize(D.h.values,hc[1:-1]); good=np.isfinite(Q).all(1)&np.isfinite(po).all(1)&(D.qs.values<np.where(D.kind=="high",1.3,1.8))&(D.qs.values>.8); full=np.abs(D.h.values-np.round(D.h.values))<1e-3; w=D.w.values; X=[L(PM),L(np.clip(Q,1e-4,1)),L(po)][:parts]; P=np.full(PM.shape,np.nan,"float32"); W={}
    for kind in ("high","lowe"):
        K=(D.kind==kind).values&good
        for s in range(di.min()+first,di.max()+1,step):
            for k in range(len(hc)-1):
                a=K&(di<s-1)&full&(c==k); b=K&(di>=s)&(di<s+step)&(c==k)
                if a.sum()<1500 or not b.any(): continue
                i=np.where(a)[0]; i=i[::max(len(i)//6000,1)]; x=fit3([z[i] for z in X],w[i]); W[kind,k,s]=x; P[b]=soft([z[b] for z in X],x)
    return D,PM,Q,q,P,W
if __name__=="__main__":
    new,old,out=ARG[1:4]; parts=int(ARG[4]) if len(ARG)>4 else 3; D,PM,Q,q,P,W=fair(new,old,parts); last=max(s for _,_,s in W); print("weights new/market/old",{(k,c):x.round(2).tolist() for (k,c,s),x in W.items() if s==last})
    T=pd.read_pickle("trades.pkl"); T=T[(T.buy==1)&(T.c>.02)&(T.c<.97)&(T.date>=D.d.min())]; step=D.attrs["step"]; key=pd.Series(np.arange(len(D)),index=D.ev.values.astype("int64")*10000+D.q.values); k=np.floor((T.ts.values-60-T.t0.values+36*3600)/(step*60)).astype("int64"); f=(k>=0)&(k<59*60//step); T=T[f].copy(); k=k[f]; r=key.reindex(T.ev.values.astype("int64")*10000+k).values; g=np.isfinite(r); T=T[g].copy(); r=r[g].astype(int); m=T.mk.values; yes=T.bet.values==1; x=P[r,m].astype(float); T["p"]=np.where(yes,x,1-x); T["c"]=T.c.astype(float); T["won"]=T.won.astype(float); T["e"]=T.won-T.c-fee(T.c); T["g"]=T.p-T.c-fee(T.c); T["since"]=D.since.values[r]; T["age"]=D.age.values[r]; T["h"]=(T.ts-T.t0)/3600.; T=T.sort_values("ts"); T["t"]="tape"
    A=greal.bets(D,P,q,1); A["t"]="assumed"; B=gquote.bets(D,P,60); B["t"]="books"; c=["ev","mk","bet","c","p","g","won","e","h","kind","date","since","age","t"]; pd.concat([T[c],A[A.date<CUT][c],B[c]],ignore_index=True).to_pickle(out); print("saved",out)
