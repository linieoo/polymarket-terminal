import numpy as np, pandas as pd
A=pd.read_pickle("/tmp/wm_A.pkl"); P=A.unstack("half"); T=pd.read_pickle("/tmp/wm_T.pkl"); ok=P[(P.nw[1]>=20)&(P.nw[2]>=5)]
G=ok[(ok["t_mo2"][1]>2)|(ok["t_mo5"][1]>2)|(ok["t_mo15"][1]>3)].index
q=T[T.wallet.isin(G)]; g=q.groupby("wallet"); up=q.assign(u=q.up.astype(int)).groupby(["wallet","start","ser"]).u.agg(["min","max"]); two=(up["min"]!=up["max"]).groupby("wallet").mean()
D=pd.DataFrame({"n":g.size(),"nw":P.loc[G].nw.sum(axis=1),"usd":P.loc[G].usd.sum(axis=1).round(),"pmed":g.pb.median().round(2),"p10":g.pb.quantile(.1).round(2),"p90":g.pb.quantile(.9).round(2),"left50":g.left.median(),"l10":g.left.quantile(.1),"l90":g.left.quantile(.9),"sz":(g.usd.median()).round(1),"both":two.round(2),"sell":g.side.apply(lambda s:(s.str[0]=="S").mean()).round(2),"s15":g.ser.apply(lambda s:(s=="15m").mean()).round(2)})
for h in (1,2):
    for k in ("mo2","mo5","mo15"): D[f"t{k[2:]}_{h}"]=P.loc[G]["t_"+k][h].round(1)
    D[f"win{h}"]=P.loc[G].u_win[h].round(); D[f"r{h}"]=P.loc[G].r_win[h].round(1)
D["win"]=D.win1+D.win2; D=D.sort_values("win2",ascending=False); pd.set_option("display.width",330); print(len(D)); print(D.head(48).to_string()); print("..."); print(D.tail(12).to_string()); D.to_pickle("/tmp/wm_D.pkl")
