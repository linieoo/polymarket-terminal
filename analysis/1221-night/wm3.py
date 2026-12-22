import numpy as np, pandas as pd
A=pd.read_pickle("/tmp/wm_A.pkl"); P=A.unstack("half"); K=["mo2","mo5","mo15","mo30","mo60","win"]
def show(s,nm):
    x=s.index; u=P.loc[x]; print(f"{nm:46s} {len(x):4d} wallets | next half: turnover ${u.usd[2].sum()/1e3:.0f}k result ${u.u_win[2].sum():+.0f} = {100*u.u_win[2].sum()/max(1,u.usd[2].sum()):+.2f}%  share of wallets winning {100*(u.u_win[2]>0).mean():.0f}%, their mo15 next half {100*u.u_mo15[2].sum()/u.usd[2].sum():+.2f}%")
ok=P[(P.nw[1]>=20)&(P.nw[2]>=5)]
show(ok,"everybody with 20+ windows")
for k in K:
    for t in (2,3,4):
        s=ok[(ok["t_"+k][1]>t)&(ok["u_"+k][1]>0)]
        if len(s): show(s,f"picked on first half: t({k}) > {t}")
for k,k2 in (("mo5","mo15"),("mo5","mo30"),("mo15","mo30"),("mo15","mo60")):
    s=ok[(ok["t_"+k][1]>2)&(ok["t_"+k2][1]>2)]; show(s,f"t({k})>2 and t({k2})>2")
    s=ok[(ok["t_"+k][1]>3)&(ok["t_"+k2][1]>3)]; show(s,f"t({k})>3 and t({k2})>3")
# other direction too
print("reverse: picked on the second half, result in the first")
for k in ("mo5","mo15","mo30","win"):
    ok2=P[(P.nw[2]>=20)&(P.nw[1]>=5)]; s=ok2[ok2["t_"+k][2]>3]; u=P.loc[s.index]; print(f"  t({k})>3: {len(s)} wallets, first half ${u.u_win[1].sum():+.0f} = {100*u.u_win[1].sum()/u.usd[1].sum():+.2f}% on ${u.usd[1].sum()/1e3:.0f}k")
S=ok[(ok["t_mo15"][1]>2.5)&(ok["t_mo15"][2]>1.5)].copy(); S=S.sort_values(("t_mo15",1),ascending=False)
print(pd.DataFrame({"nw1":S.nw[1],"nw2":S.nw[2],"usd1":S.usd[1].round(),"usd2":S.usd[2].round(),"t5_1":S.t_mo5[1].round(1),"t5_2":S.t_mo5[2].round(1),"t15_1":S.t_mo15[1].round(1),"t15_2":S.t_mo15[2].round(1),"r15_1":S.r_mo15[1].round(1),"r15_2":S.r_mo15[2].round(1),"win1":S.u_win[1].round(),"win2":S.u_win[2].round(),"tw":((S.u_win[1]+S.u_win[2])/1).round()}).head(45).to_string())
