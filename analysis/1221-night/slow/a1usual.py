"""a1 bots' own fills (17-21 Dec): does a buy do better when the gap to the market has just opened than when we always disagreed? usual gap = mean of (model - middle of the book) over the last W seconds of the same window without the last 3. a1usual.py"""
import sys,glob; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr","/home/user/audit/work"]; import numpy as np, pandas as pd, altz, slowall, warnings; warnings.filterwarnings("ignore")
D="/home/user/audit/d/audit2/"; rd=lambda p,c:pd.concat([altz.z_(f)[lambda x:[k for k in c if k in x.columns]].assign(run=f[-22:-8]) for f in sorted(glob.glob(D+p+"-2026*.csv.zst"))],ignore_index=True)
O=rd("orders",["bot","ts","window","action","outcome","p_up","ask","edge","usd","limit","q","secs_left"]); O=O[(O.action=="buy")&O.bot.str.match(r"^a1")]; F=rd("fills",["bot","ts","side","price","shares","fee"]); F=F[(F.side=="BUY")&F.bot.str.match(r"^a1")]
E=rd("feat",["ts","start","series","secs_left","p_up","b1p","a1p"]); E=E[E.p_up.notna()&E.b1p.notna()&E.a1p.notna()&(E.a1p-E.b1p<=.06)]; E["g"]=E.p_up-(E.a1p+E.b1p)/2; E=E.sort_values("ts"); print("orders",len(O),"fills",len(F),"looks with a model price",len(E),"by series",E.series.value_counts().to_dict(),"mean |usual gap| c",round(100*E.g.abs().mean(),2))
# usual gap at each order, from the same run (another bot's features are the same model)
E=E.drop_duplicates(["series","start","ts"]); O["series"]=O.window.str.extract(r"updown-(\w+)-")[0]; O["start"]=O.window.str.extract(r"-(\d+)$")[0].astype(float); out={}
for W in (60,300):
    u=np.full(len(O),np.nan); n=np.zeros(len(O))
    G={k:(v.ts.values,np.r_[0,np.cumsum(v.g.values)]) for k,v in E.groupby(["series","start"])}
    for i,(s,a,t) in enumerate(zip(O.series,O.start,O.ts)):
        if (s,a) in G: ts,cs=G[s,a]; lo,hi=np.searchsorted(ts,t-W*1000),np.searchsorted(ts,t-3000); n[i]=hi-lo; u[i]=(cs[hi]-cs[lo])/(hi-lo) if hi-lo>=5 else np.nan
    O[f"u{W}"]=np.where(O.outcome=="Up",u,-u)
F=F.sort_values("ts"); O=O.sort_values("ts").reset_index(drop=True); O["oid"]=O.index; M=pd.merge_asof(F,O[["bot","ts","oid"]].rename(columns={"ts":"ots"}).assign(ts=lambda x:x.ots),on="ts",by="bot",direction="backward",tolerance=3000).dropna(subset=["oid"]); M["c"]=M.price*M.shares+M.fee; H=M.groupby("oid").agg(sh=("shares","sum"),c=("c","sum")); O=O.join(H,on="oid"); O=O[O.sh>0]
slowall.START="2026-12-10"; X=slowall.Spot("btc"); A=lambda t:np.mean([X(t-j) for j in range(1,61)],axis=0); st=O.start.values.astype(int); en=st+np.where(O.series=="5m",300,900); ok=en<X.end-5; O=O[ok]; st,en=st[ok],en[ok]; up=A(en)>=A(st); O["won"]=np.where(O.outcome=="Up",up,~up).astype(float); O["r"]=O.won*O.sh-O.c; O["per"]=O.won-O.c/O.sh
def st_(g): w=g.groupby("window").r.sum(); return f"{len(g):5d} buys ${g.c.sum():7.0f} result {g.r.sum():+7.0f} = {100*g.r.sum()/g.c.sum():+5.1f}% (t {w.sum()/max((w**2).sum()**.5,1e-9):+.1f})"
print("matched",len(O),"by bot",O.bot.value_counts().head(12).to_dict())
for W in (60,300):
    O["fresh"]=O.edge-O[f"u{W}"]
    for nm,g in (("all a1 bots",O),("a1fav",O[O.bot=="a1fav"]),("a1",O[O.bot=="a1"]),("5m, all",O[O.series=="5m"]),("15m, all",O[O.series=="15m"])):
        print(f"-- {nm}, usual gap of {W} s, known for {g[f'u{W}'].notna().mean():.0%}")
        for lab,k in (("gap new: at least 2c left without the usual gap",g.fresh>=.02),("half new: 0 to 2c left",(g.fresh>=0)&(g.fresh<.02)),("old: nothing left",g.fresh<0),("usual gap unknown",g.fresh.isna())):
            if k.sum()>=10: print(f"   {lab:48s} {st_(g[k])}",flush=True)
O.to_pickle("a1orders.pkl")
