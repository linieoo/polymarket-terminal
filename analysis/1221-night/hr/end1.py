"""Last four minutes of BTC hourly windows with Bitcoin's direction hedged out second by second: is the h2 rule (favourite under its measured chance) more than luck?"""
import sys; sys.path[:0]=["/home/user/audit/scripts","/home/user/audit/hr"]; import numpy as np, pandas as pd, hr2, hr3, warnings; warnings.filterwarnings("ignore"); c=hr2.c
def add(kind):
    T=hr3.load(kind).reset_index(drop=True); T["h"]=np.nan; L=np.arange(250,1,-1); hv=np.zeros(len(T))
    for s,ix in T.groupby("start").indices.items():
        r=T.iloc[ix[0]]; i=int(r.end)-c.S0-L; S=np.where(np.isnan(c.bn[i-1]),c.cl[i-2],c.bn[i-1]+c.gap[i-2]); z,_=hr2.zfor(r.end,r.K,L); rr=L-2.; done=np.maximum(np.clip(60-rr,0,60)-1,0); rest=60-done; sg=np.maximum(c.sig[i-2],4e-5); v=np.where(rr>60,rr-40.,rest**3/10800.); sd=np.sqrt((S*sg)**2*v+.36); e=.05
        up=lambda q:np.where(q>=0,1-hr3.pw(np.abs(q),L),hr3.pw(np.abs(q),L)); d=(up(z+e)-up(z-e))/(2*e)/sd*np.where(rr>60,1.,rest/60.); dS=np.r_[np.diff(S),0.]; G=np.cumsum((d*dS)[::-1])[::-1]; l=np.clip(T.left.values[ix].astype(int)+1,2,250); hv[ix]=G[250-l]
    T["hret"]=T.ret-np.where(T.buyup,hv,-hv); T["edge"]=T.pc-T.q-.01*T.q*(1-T.q); return T
def ln(P,nm):
    r=P.ret/P.q; h=P.hret/P.q; d=(P.end.max()-P.end.min())/86400; a=P.end<P.end.median(); wk=((P.end-1793491200)//(7*86400)); print(f"{nm:46s} {len(P):4d} ({len(P)/d:4.1f}/day) price {P.q.mean():.3f} fair {P.pc.mean():.3f} won {P.won.mean():.3f} | raw {100*r.mean():+.2f}% (t {r.mean()/r.std()*len(r)**.5:+.1f}) | direction-free {100*h.mean():+.2f}% (t {h.mean()/h.std()*len(h)**.5:+.1f}) halves {100*h[a].mean():+.1f}/{100*h[~a].mean():+.1f} weeks",(100*h.groupby(wk).mean()).round(0).astype(int).tolist())
if __name__=="__main__":
    T=add("1h"); T=T[(T.left>=10)&(T.left<=240)]; T.to_pickle("E-1h.pkl"); print("sd raw",T.ret.std().round(3),"hedged",T.hret.std().round(3))
    f=T[(T.q>=.02)&(T.q<=.985)]; w=f["size"]; g=f.groupby(pd.cut(f.z,[-9,-2,-1,-.5,0,.5,1,1.5,2,3,9]),observed=True).apply(lambda v:pd.Series({"trades":len(v),"price":np.average(v.q,weights=v["size"]),"fair":np.average(v.pc,weights=v["size"]),"raw c":100*np.average(v.ret,weights=v["size"]),"direction-free c":100*np.average(v.hret,weights=v["size"]),"by window c":100*v.groupby("start").hret.mean().mean(),"t":(lambda x:x.mean()/x.std()*len(x)**.5)(v.groupby("start").hret.mean())}),include_groups=False); print(g.round(2).to_string())
    for m in (-1,0.,.01,.02,.03,.05): ln(hr3.pick(T,m),f"h2: z>=.5, .50-.98, edge>={m}")
    ln(hr3.pick(T,-1,1.5,q0=.85),"h1: z>=1.5, .85-.98"); ln(hr3.pick(T,0.,1.5,q0=.85),"h1 with edge>=0")
    for m in (.01,.02): ln(hr3.pick(T,m,z0=0.),f"any favourite z>=0, edge>={m}"); ln(hr3.pick(T,m,z0=.5,q0=.7),f"z>=.5 price .70-.98 edge>={m}")
