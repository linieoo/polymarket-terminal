from base import *
import sys
pd.set_option("display.width",300); pd.set_option("display.max_columns",40); pd.set_option("display.max_rows",400)
T=pd.read_pickle("trades.pkl"); 
for w in sys.argv[1:]:
    x=T[T.wallet==w].copy(); x["pnl"]=(x.won-x.c.astype(float))*x["size"]-.01*x.c*(1-x.c)*x["size"]; x["cost"]=x.c*x["size"]
    print("\n=====",w,len(x),"cost %.0f pnl %.0f"%(x.cost.sum(),x.pnl.sum()))
    x["uh"]=(x.ts//3600)%24; print("trades by UTC hour",x.groupby("uh").size().reindex(range(24),fill_value=0).to_dict())
    print("minute of the hour (5-min)",np.histogram((x.ts//60)%60,range(0,61,5))[0].tolist())
    g=x.groupby(pd.cut(x.h,[-60,-36,-30,-24,-18,-12,-6,0,3,6,9,12,15,18,24,48]),observed=True).agg(n=("c","size"),cost=("cost","sum"),pnl=("pnl","sum")); g["roi"]=100*g.pnl/g.cost; print(g.round(1).T.to_string())
    g=x.groupby([pd.cut(x.c,[0,.05,.1,.2,.3,.4,.5,.6,.7,.8,.9,.97,1]),"bet"],observed=True).agg(n=("c","size"),cost=("cost","sum"),pnl=("pnl","sum")); g["roi"]=100*g.pnl/g.cost; print(g.round(1).unstack().to_string())
    g=x.groupby("city",observed=True).agg(n=("c","size"),cost=("cost","sum"),pnl=("pnl","sum")).sort_values("pnl",ascending=False); g["roi"]=100*g.pnl/g.cost; print(g.round(0).T.to_string())
    d=x.groupby("date").pnl.sum(); print("per day: days",len(d),"up %.0f%%"%(100*(d>0).mean()),"best",d.nlargest(3).round(0).tolist(),"worst",d.nsmallest(3).round(0).tolist()); wk=x.groupby(pd.to_datetime(x.date).dt.to_period("W")).pnl.sum().round(0); print({str(k)[:10]:v for k,v in wk.items()})
