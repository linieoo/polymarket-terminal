"""Slow skill: wallets whose mid-price buys (10-90c) gain over 15-60 s although not in the first 2 s. Do they repeat, and what do they do?"""
import numpy as np, pandas as pd
T=pd.read_pickle("/tmp/wm_T.pkl"); T=T[T.pb.between(.1,.9)].copy(); K=["mo2","mo5","mo15","mo30","mo60","win"]
for k in K: T["u_"+k]=T[k]*T["size"]
T["half"]=np.where(T.start<1797670800,1,2); G=T.groupby(["wallet","half","start","ser"]); W=G[["u_"+k for k in K]+["usd"]].sum(); W["n"]=G.size(); W=W.reset_index(); g=W.groupby(["wallet","half"]); A=g[["u_"+k for k in K]+["usd","n"]].sum(); A["nw"]=g.size()
for k in K: A["t_"+k]=g["u_"+k].mean()/g["u_"+k].std()*np.sqrt(A.nw); A["r_"+k]=100*A["u_"+k]/A.usd
P=A.unstack("half"); ok=P[(P.nw[1]>=15)&(P.nw[2]>=5)]
def show(s,nm): u=P.loc[s.index]; print(f"{nm:52s} {len(s):4d} wallets | next half ${u.usd[2].sum()/1e3:.0f}k: 15 s {100*u.u_mo15[2].sum()/u.usd[2].sum():+.2f}% 60 s {100*u.u_mo60[2].sum()/u.usd[2].sum():+.2f}% final {100*u.u_win[2].sum()/u.usd[2].sum():+.2f}% (${u.u_win[2].sum():+.0f}), winning {100*(u.u_win[2]>0).mean():.0f}%")
show(ok,"all, 10-90c")
for k in ("mo15","mo30","mo60"):
    for t in (1.5,2,2.5):
        s=ok[(ok["t_"+k][1]>t)&(ok["t_mo2"][1]<1)]; 
        if len(s): show(s,f"t({k})>{t}, but not in the first 2 s (t<1)")
s=ok[(ok["t_mo2"][1]>2)]; show(s,"fast ones: t(mo2)>2")
q=ok[(ok.t_mo30[1]>1.5)&(ok.t_mo30[2]>1.5)&(ok.t_mo2[1]<1.5)]; print(pd.DataFrame({"nw1":q.nw[1],"nw2":q.nw[2],"usd1":q.usd[1].round(),"usd2":q.usd[2].round(),**{f"r{k}_{h}":q["r_"+k][h].round(1) for h in (1,2) for k in ("mo2","mo15","mo60","win")},"win1":q.u_win[1].round(),"win2":q.u_win[2].round()}).sort_values("win2",ascending=False).head(25).to_string())
x=T[T.wallet==2334]; print("2334 in 10-90c:",len(x),"usd",x.usd.sum().round(),x[K].mean().round(4).to_dict()); print(x.groupby(["start","ser"]).agg(n=("pb","size"),usd=("usd","sum"),p=("pb","mean"),left=("left","mean"),up=("up","mean"),mo2=("mo2","mean"),mo15=("mo15","mean"),mo60=("mo60","mean"),win=("win","mean")).sort_values("usd",ascending=False).head(25).round(3).to_string())
