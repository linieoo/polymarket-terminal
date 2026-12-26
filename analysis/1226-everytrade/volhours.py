"""Who earns in quiet and who in wild hours: every bot's hourly result against how far Bitcoin (and Ether) moved in that hour, as a multiple of the usual move of the days before."""
import numpy as np, pandas as pd, time
D="/home/user/audit/d/alltrades1226"; H=pd.read_pickle("newout/hourly1.pkl"); M={c:pd.read_csv(f"{D}/min-{c}.csv.gz",header=None,names=["t","o","h","l","c","v"]).set_index("t") for c in ("BTC","ETH")}
m=M["BTC"]; hr=pd.DataFrame({"mv":np.log(m.c.groupby(m.index//3600).last()/m.o.groupby(m.index//3600).first()),"rv":np.sqrt((np.log(m.c/m.c.shift())**2).groupby(m.index//3600).sum())}); hr.index=hr.index*3600
hr["use"]=np.sqrt((hr.mv**2).ewm(halflife=48).mean().shift()); hr["wild"]=hr.mv.abs()/hr.use; hr["rvw"]=hr.rv/hr.rv.ewm(halflife=48).mean().shift()
x=hr.reindex(H.index); T=H.index[(H.index>=1797996000)&(H.index<1798286400)]  # since the present fast run
fam=["h3b","h3","h6","g8b","g8","g6","v8w","v8","v9","v15","v15b","v17","v12b","v16b","v34b","v35b","v28","v31","v26","v27"]
G=H.loc[T]; G.columns=[b for _,b in G.columns]; print(len(T),"hours; Bitcoin's move in an hour: median",round(1e4*x.mv.loc[T].abs().median(),1),"bp")
b=pd.cut(x.wild.loc[T],[0,.35,.8,1.5,20],labels=["quiet","normal","lively","wild"]); print("hours",b.value_counts().to_dict())
r=[]
for f in fam:
    if f not in G: continue
    s=G[f]; a=s.groupby(b,observed=True).sum().round(0); r.append(dict(bot=f,**a.to_dict(),total=round(s.sum()),corr_move=round(np.corrcoef(s,x.wild.loc[T].clip(upper=4))[0,1],2),corr_rv=round(np.corrcoef(s,x.rvw.loc[T].clip(upper=4))[0,1],2),corr_dir=round(np.corrcoef(s,x.mv.loc[T])[0,1],2)))
print(pd.DataFrame(r).to_string(index=False))
A=H.index[(H.index>=1797912000)&(H.index<1798286400)]; s=H.loc[A]; s.columns=[q for _,q in s.columns]; b=pd.cut(x.wild.loc[A],[0,.35,.8,1.5,20],labels=["quiet","normal","lively","wild"]); print("since 21 Dec 23:00 NY, hours",b.value_counts().to_dict()); print(s[["v8w","h3b","g8b","v9","v15","v12b","v16b"]].groupby(b,observed=True).sum().round(0).T.to_string())
