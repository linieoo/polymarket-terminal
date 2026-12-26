from base import *
pd.set_option("display.width",260); pd.set_option("display.max_columns",40)
E=events(); meta=pd.read_pickle("meta.pkl").set_index("ev"); B=pd.read_pickle("booksq.pkl"); M=pd.read_pickle("live_metar.pkl"); M=M[M.typ=="METAR"]
T=pd.read_pickle("trades.pkl"); T=T[T.ts>=M.t.min()]; T["k"]=T.ev.astype("int64")*16+T.mk; T=T.sort_values(["k","ts"]); tk=T.k.values*(1<<34)+T.ts.values
bk=(B.ev.values.astype("int64")*16+B.mk.values)*(1<<34)+B.t.values; bb=B.bid.values; ba=B.ask.values; bt=B.t.values
def book(ev,mk,t):
    i=np.searchsorted(bk,(ev*16+mk)*(1<<34)+int(t),side="right")-1
    return (np.nan,np.nan,0) if i<0 or bk[i]>>34!=ev*16+mk else (bb[i],ba[i],bt[i])
G={s:g for s,g in M.groupby("st")}; out=[]
for ev,r in meta.iterrows():
    if r.date<dt.date(2026,12,18) or r.st not in G or r.w<0: continue
    e=E[ev]; g=G[r.st]; g=g[(g.t>=r.t0)&(g.t<r.t1)]
    if len(g)<4: continue
    ext=None; hi=r.kind=="high"
    for q in g.itertuples():
        v=float(value(q.v,r.unit)); old=ext; ext=v if ext is None else (max(ext,v) if hi else min(ext,v))
        if old is None or ext==old: continue
        for mk,(lo,h,_) in enumerate(e["b"]):
            was=(old<=h) if hi else (old>=lo); dead=(ext>h) if hi else (ext<lo)
            if was and dead: out.append((ev,mk,r.city,r.kind,q.t,q.rec,old,ext,*[book(ev,mk,x)[0] for x in (q.t-120,q.t,q.rec-60,q.rec,q.rec+120,q.rec+240,q.rec+600)],mk==r.w))
K=pd.DataFrame(out,columns="ev mk city kind t rec old ext b_2 b0 br_1 br br2 br4 br10 won".split()); print(len(K),"ranges killed by a report,",K.won.sum(),"of them won all the same (rules or data differ)"); 
for c in "b_2 b0 br_1 br br2 br4 br10".split(): x=K[c].dropna(); print(c,"mean bid for the dead Yes %.3f"%x.mean(),"share with a bid >=2c: %.2f, >=5c: %.2f, >=20c: %.2f"%((x>=.02).mean(),(x>=.05).mean(),(x>=.2).mean()))
# trades that take these bids (No bought / Yes sold below 0.98) by time after the report
rows=[]
for x in K.itertuples():
    k=(x.ev*16+x.mk)*(1<<34); a,b=np.searchsorted(tk,[k+x.t-600,k+x.rec+3600]); z=T.iloc[a:b]; z=z[(z.bet==0)&(z.c<.985)]
    for y in z.itertuples(): rows.append((x.ev,x.mk,x.city,y.ts-x.t,y.ts-x.rec,y.c,y.size,y.wallet,x.won))
Q=pd.DataFrame(rows,columns="ev mk city dt dr c size wallet won".split()); Q["gain"]=np.where(Q.won,-Q.c,1-Q.c)*Q["size"]; Q.to_pickle("killtrades.pkl")
print("money made by buying the dead range's No under 98.5c, by seconds since AWC had the report:"); print(Q.groupby(pd.cut(Q.dr,[-2000,-600,-300,-180,-120,-60,-30,0,15,30,60,120,300,900,3600])).agg(n=("gain","size"),gain=("gain","sum"),usd=("size","sum"),c=("c","mean")).round(2).to_string())
print("by seconds since the report's own time:"); print(Q.groupby(pd.cut(Q.dt,[-600,-300,-120,-60,0,30,60,90,120,180,240,300,360,480,600,1200,4000])).agg(n=("gain","size"),gain=("gain","sum"),c=("c","mean")).round(2).to_string())
q=Q[Q.dt>-130].groupby("wallet",observed=True).agg(n=("gain","size"),gain=("gain","sum"),dt=("dt","median"),dr=("dr","median")).sort_values("gain",ascending=False).head(20); print(q.round(1).to_string())
