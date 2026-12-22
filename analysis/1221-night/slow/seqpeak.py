import noonseq as s, numpy as np
A=s.load()
for u,n,cap in ((20,1,80),(20,2,80),(50,1,200),(100,1,400),(50,1,100),(100,1,200)):
    R=s.show(f"${u} side {n} exposure ${cap}",A,usd=float(u),side_cap=float(n),cap=float(cap),day_cap=1e9,y_take=0.,nbuy=10,gap_buy=300.,late=0.); pk=R.attrs["peak"]; print("   money open at the day's peak: median $%.0f, 90%% $%.0f, max $%.0f"%(pk.median(),pk.quantile(.9),pk.max())); r=R.raw; w=r.groupby((R.index-1793000000)//604800).sum(); print("   by month",{k:round(v,1) for k,v in r.groupby(__import__("pandas").to_datetime(R.index,unit="s").month).mean().items()},"weeks up",(w>0).sum(),"of",len(w),"deepest fall",round((r.cumsum()-r.cumsum().cummax()).min()))
