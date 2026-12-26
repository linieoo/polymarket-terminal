"""does the market move enough? the final temperature less the market's mean at time t, regressed on each model's change (new run less the run 12 h before)"""
import sys
from newsreact import *
O=pd.read_pickle("obsday.pkl"); ob={(a,b):(c/10,d/10) for a,b,c,d,n in zip(O.st,O.d,O.mx,O.mn,O.n) if n>=16}
kind=sys.argv[1] if len(sys.argv)>1 else "high"; I=meta[(meta.kind==kind)&meta.st.isin(st)&(meta.date>=dt.date(2026,10,20))&meta.w.notna()]; rows=[]
for ri,r in enumerate(rt):
    oi=np.where(rt==r-43200)[0]
    if not len(oi): continue
    x=I[(I.t0>=r+7*3600)&(I.t1<=r+83*3600)&(I.t0-r<=44*3600)]
    for ev,s,a,b,d in zip(x.index,x.st,x.t0,x.t1,x.date):
        if (s,d) in ob: rows.append((ev,r,d,(a-r)/3600,ob[s,d][0 if kind=="high" else 1],*[ext(ri,m,si[s],a,b,kind)-ext(oi[0],m,si[s],a,b,kind) for m in range(len(SHORT))],*[ext(ri,m,si[s],a,b,kind) for m in range(len(SHORT))],s))
D=pd.DataFrame(rows,columns=["ev","r","d","h0","y"]+SHORT+[f"x_{m}" for m in SHORT]+["st"]); G=[m for m in SHORT if m!="nbm"]
for t in (3.5,5.0,5.7,6.7,7.4,8.5,10,12):
    M=mean(D.ev.values,(D.r+t*3600).values.astype("int64")); X=np.clip(D[G].fillna(0).values,-4,4); y=D.y.values-M; ok=np.isfinite(y)&(np.abs(y)<8); X1=X[ok]; y1=y[ok]; c,*_=np.linalg.lstsq(X1,y1,rcond=None); res=y1-X1@c; S=np.linalg.inv(X1.T@X1)*res.var(); se=np.sqrt(np.diag(S)); m1=X1.mean(1); b=(m1*y1).sum()/(m1*m1).sum(); sb=np.sqrt(((y1-b*m1)**2).mean()/(m1*m1).sum())
    print(f"{kind} at +{t} h, n {ok.sum()}: market off by {np.abs(y1).mean():.2f}; still to come per degree of change: "+", ".join(f"{m} {a:+.2f} (t {a/s:.1f})" for m,a,s in zip(G,c,se))+f" | mean change of all: {b:+.2f} (t {b/sb:.1f})")
