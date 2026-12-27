"""Kalshi's opinion for every US market since 22 Oct, built only from Kalshi's hourly prices and the reports known at the time -> day_kal2.pkl (rows for the money tests); [lag hours]"""
import io,contextlib,sys; LAG=float(sys.argv[1]) if len(sys.argv)>1 else 0.; sys.argv=["x"]
with contextlib.redirect_stdout(io.StringIO()): from dayeval import *
R=pd.read_pickle("reports.pkl"); RG={s:(g.t.values,g.v.values/10.) for s,g in R.sort_values("t").groupby("st")}
K=pd.read_pickle("kalshi_h.pkl"); K=K[K.mu.notna()].sort_values("t"); G={k:(g.t.values,g.mu.values,g.sd.values) for k,g in K.groupby(["st","kind","d"])}; V=K.drop_duplicates(["st","kind","d"]).set_index(["st","kind","d"]).val
E0=meta[meta.st.isin(K.st.unique())&(meta.date>=dt.date(2026,10,20))]; rows=[]
for m in E0.reset_index(names="ei").itertuples():
    z=G.get((m.st,m.kind,m.date)); g=RG.get(m.st)
    if z is None or g is None: continue
    a,b=np.searchsorted(g[0],m.t0),np.searchsorted(g[0],m.t1); x=g[1][a:b]
    if b-a<1: continue
    D_=x.max() if m.kind=="high" else x.min(); full=b-a>=20; val=V.get((m.st,m.kind,m.date),np.nan)
    for h in range(-14,19):
        tau=m.t0+3600*h; i=np.searchsorted(z[0],tau-3600*LAG,side="right")-1; n=np.searchsorted(g[0],tau-300)-a; M=np.nan if n<=0 else (x[:n].max() if m.kind=="high" else x[:n].min())
        if i<0 or tau-3600*LAG-z[0][i]>7300: continue
        rows.append((m.st,m.date,m.kind,h,tau,m.t0,M,D_ if full else np.nan,(val-32)/1.8,(z[1][i]-32)/1.8,z[2][i]/1.8))
D=pd.DataFrame(rows,columns="st d kind h tau a M D kval kc ksd".split())
one=D.drop_duplicates(["st","kind","d"]).sort_values("d").copy(); one["dif"]=one.kval-one.D; gb=one.groupby(["st","kind"]).dif; one["off"]=gb.transform(lambda x:x.clip(-3,3).shift(1).expanding(5).mean()); one["osd"]=gb.transform(lambda x:x.clip(-3,3).shift(1).expanding(5).std()); o=one.set_index(["st","kind","d"]); k=pd.MultiIndex.from_arrays([D.st,D.kind,D.d])
D["off"]=o.off.reindex(k).values; D["osd"]=np.clip(o.osd.reindex(k).values,.25,1.6); D=D[D.off.notna()]; D["mu"]=D.kc-D.off; D["sh"]=0.; D["fa"]=1.; D["sd"]=np.sqrt(D.ksd**2+D.osd**2); D.to_pickle("day_kal2.pkl"); print(len(D),"rows",D.groupby("kind").apply(lambda g:(g[["st","d"]].drop_duplicates().shape[0],g.d.min(),g.d.max())).to_dict())
