"""Cells of late favourites on real prices, 17-21 Dec: hedged with 10 s steps (average of 5 phases), so that Bitcoin's direction and its short momentum drop out."""
import sys; sys.path[:0]=["/tmp","/home/user/audit/work"]; import numpy as np, pandas as pd, fair01, hg5
def table(s,step,phases):
    f=fair01.fair(s,s+1,s+298)
    if f is None: return None
    tg,p,z,sd,lead=f; sec=tg//1000; e=s+300-fair01.s0; st=e-62; now=sec-fair01.s0; clts=np.floor(fair01.g1[sec-fair01.a0,1]/1000).astype(np.int64)-fair01.s0; done=np.clip(np.minimum(np.minimum(clts,now),e-2)-st,0,60); d=np.nan_to_num(np.interp(z,hg5.G0,hg5.G1)*(60-done)/60/sd); H=np.zeros(len(tg)); lead=pd.Series(lead).ffill().bfill().values
    for o in phases:
        i=np.r_[np.arange(o,len(tg)-1,step),len(tg)-1]; dl=np.r_[np.diff(lead[i]),0.]; g=np.cumsum((d[i]*dl)[::-1])[::-1]; n=np.searchsorted(i,np.arange(len(tg)),side="right"); n=np.minimum(n,len(i)-1); H+=d*(lead[i[n]]-lead)+g[n]
    return tg,H/len(phases)
def add(D,t,up,step=100,phases=(0,20,40,60,80)):
    h=np.full(len(D),np.nan)
    for s,ix in D.groupby("start").indices.items():
        o=table(int(s),step,phases)
        if o is None: continue
        h[ix]=o[1][np.clip((t[ix]-o[0][0])//100,0,len(o[0])-1).astype(int)]
    return np.where(up,h,-h)
def tab(X,by,nm=""):
    r=[]; t=lambda v:v.mean()/v.std()*len(v)**.5 if len(v)>3 else 0
    for k,g in X.groupby(by,observed=True):
        a=(g.win*g.w).groupby(g.start).sum(); b=(g.hr*g.w).groupby(g.start).sum(); c=(g.hr*g.w).groupby(g.start//86400).sum(); r.append((k,len(g),len(a),round((g.pb*g.w).sum()/1e3),round(np.average(g.pb,weights=g.w),3),round(100*np.average(g.edge,weights=g.w),2),round(100*a.sum()/g.w.sum(),2),round(t(a),1),round(100*b.sum()/g.w.sum(),2),round(t(b),1),f"{(c>0).sum()}/{len(c)}"))
    print(nm); print(pd.DataFrame(r,columns=["bin","trades","win","$k","price","model edge","raw c","t","hedged c","t_h","days+"]).to_string(index=False))
if __name__=="__main__":
    T=pd.read_pickle("/tmp/hg5b.pkl"); T=T[T.z<40].reset_index(drop=True); T["hr"]=T.win-add(T,T.ts.values*1000+1000,T.up.values); T.to_pickle("/tmp/hg6.pkl"); print("sd hedged",T.hr.std().round(3))
    B=[.6,.7,.8,.85,.9,.95,.98,.99,1]
    for a,b in ((.5,1),(1,1.25),(1.25,1.5),(1.5,1.75),(1.75,2),(2,2.5)): X=T[T.z.between(a,b)&(T.pb<=.99)]; tab(X,pd.cut(X.pb,B),f"z {a}-{b}")
    X=T[T.z.between(1.25,2)&T.pb.between(.85,.98)]; tab(X,pd.cut(X.left,[0,20,40,60,90,120,180,240,300]),"z 1.25-2, .85-.98 by seconds left")
