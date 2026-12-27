"""cumulative dollars of the level rule on real trades, by day (for the chart in the doc)"""
import sys,json; sys.argv=["x","high",".5","KLGA,KORD,KDAL"]
import io,contextlib
with contextlib.redirect_stdout(io.StringIO()): from kaltape2 import *
g=T[(T.h>=-11)&(T.h<13)&(T.g>=.04)]; out={}
for nm,b in (("Yes",1),("No",0)):
    x=g[g.bet==b].drop_duplicates(["ev","mk"]).copy(); x["u"]=20*x.e/x.c; line(x,nm); z=x.groupby("date").u.sum(); out[nm]=z
    w=x[x.won==1]; l=x[x.won==0]; print("   win $%.0f loss $%.0f, a day %.1f bets, total $%.0f on $%.0f, worst day %.0f best %.0f"%(w.u.mean(),l.u.mean(),len(x)/x.date.nunique(),x.u.sum(),20*len(x),z.min(),z.max()))
D=pd.DataFrame(out).fillna(0.); D.index=D.index.astype(str); full=pd.date_range(D.index.min(),D.index.max()).strftime("%Y-%m-%d"); D=D.reindex(full).fillna(0.); C=D.cumsum(); C["both"]=C.sum(1)
print(C.iloc[::6].round(0).to_string()); print(C.iloc[-1].round(0).to_dict()); dd=(C.both.cummax()-C.both).max(); print("deepest fall of both together $%.0f"%dd)
json.dump(dict(d=list(C.index),yes=C.Yes.round(1).tolist(),no=C.No.round(1).tolist(),both=C.both.round(1).tolist()),open("out/taperun.json","w"))
