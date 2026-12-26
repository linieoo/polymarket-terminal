from base import *
pd.set_option("display.width",280); pd.set_option("display.max_columns",40); pd.set_option("display.max_rows",400)
import sys
T=pd.read_pickle("trades.pkl"); E=events(); R=pd.read_pickle("reports.pkl")
w=sys.argv[1]; n=int(sys.argv[2]) if len(sys.argv)>2 else 40
x=T[T.wallet==w].sort_values("ts").copy(); x["pnl"]=(x.won-x.c)*x["size"]
print(len(x),"trades; by city:",x.city.value_counts().head(12).to_dict()); print("by kind",x.kind.value_counts().to_dict(),"days",x.date.nunique())
print("hour",np.histogram(x.h,[-60,-24,-12,0,3,6,9,10,11,12,13,14,15,16,17,18,20,24,40]))
print("c",np.histogram(x.c,[0,.01,.05,.1,.2,.4,.6,.8,.9,.95,.98,.99,1]))
# time after the last report of that station
G={s:g for s,g in R.groupby("st")}; out=[]
for r in x.itertuples():
    s=CITY.get(r.city); g=G.get(s)
    if g is None: out.append((np.nan,)*4); continue
    i=np.searchsorted(g.t.values,r.ts,side="right")-1; a,b=local_day(s,r.date); d=g.iloc[max(0,np.searchsorted(g.t.values,a)):i+1]
    u=E[r.ev]["unit"]; m=np.nan if not len(d) else float(value(d.v.max() if r.kind=="high" else d.v.min(),u)); last=float(g.v.values[i])/10; out.append(((r.ts-g.t.values[i])/60,last,m,0))
x["min_after"]=[o[0] for o in out]; x["last"]=[o[1] for o in out]; x["ext"]=[o[2] for o in out]
x["rng"]=[str(E[e]["b"][m][:2]) for e,m in zip(x.ev,x.mk)]; x["win"]=[str(E[e]["b"][E[e]["w"]][:2]) for e in x.ev]
print("minutes after the last report", np.histogram(x.min_after.dropna(),[0,1,2,3,4,5,6,7,8,10,12,15,20,25,30,40,50,60,90]))
x["utc"]=pd.to_datetime(x.ts,unit="s"); k=max(1,len(x)//n)
y=x.iloc[len(x)//2:len(x)//2+n]; print(y[["utc","city","kind","date","h","rng","win","yes","buy","price","size","bet","c","won","pnl","min_after","last","ext"]].round(2).to_string())
