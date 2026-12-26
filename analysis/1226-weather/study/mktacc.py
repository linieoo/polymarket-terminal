"""how far off the market's own mean is, by local hour (highs; lows where the prices make sense)"""
from newsreact import *
O=pd.read_pickle("obsday.pkl"); ob={(a,b):(c/10,d/10) for a,b,c,d,n in zip(O.st,O.d,O.mx,O.mn,O.n) if n>=16}
for kind in ("high","lowe"):
    x=meta[(meta.kind==kind)&meta.w.notna()&meta.st.notna()&(meta.date>=dt.date(2026,10,24))]; x=x[[(s,d) in ob for s,d in zip(x.st,x.date)]]; y=np.array([ob[s,d][0 if kind=="high" else 1] for s,d in zip(x.st,x.date)]); r=[]
    for h in (-36,-30,-24,-18,-12,-6,0,3,6,8,9,10,11,12,13,14,15,16):
        M=mean(x.index.values,(x.t0+h*3600).values.astype("int64")); new=(x.date>=dt.date(2026,12,18)).values; e=y-M; g=np.isfinite(e)&(np.abs(e)<10); r.append((h,g.sum(),np.abs(e[g]).mean(),e[g].mean(),e[g].std(),(g&new).sum(),np.abs(e[g&new]).mean()))
    print(kind); print(pd.DataFrame(r,columns=["h","n","mae","bias","sd","n_new","mae_new"]).round(3).T.to_string())
