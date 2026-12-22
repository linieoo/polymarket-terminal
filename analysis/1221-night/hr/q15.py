"""15-minute windows, last four minutes: prices real takers paid against the measured chance (17-20 Dec)."""
import sys; sys.path[:0]=["/home/user/audit/hr","/home/user/audit/scripts"]; import numpy as np, pandas as pd, hr2, hr3
off=pd.read_pickle("/home/user/audit/work/off.pkl").dropna(); T=pd.read_pickle("/home/user/audit/work/T.pkl"); c=hr2.c
def run(ser,step):
    X=T[(T.ser==ser)&(T.left<=600)&(T.left>=3)].copy(); X["K"]=X.slug.map(off.k); fc=[x for x in off.columns if x!="k"][0]; X["F"]=X.slug.map(off[fc]); X=X.dropna(subset=["K","F"]); X["end"]=X.start+step; X=X[X.end-c.S0<c.n-5]; z=np.full(len(X),np.nan)
    for s,ix in X.groupby("start").indices.items(): r=X.iloc[ix[0]]; z[ix]=hr2.zfor(r.end,r.K,np.maximum(X.left.values[ix].astype(int)+1,3))[0]
    X["buyup"]=(X.outcome.astype(str)=="Up")==(X.side.astype(str)=="B"); X["q"]=np.where(X.side.astype(str)=="B",X.price,1-X.price); X["z"]=np.where(X.buyup,z,-z); X["won"]=(X.buyup==(X.F>=X.K)).astype(float); X["ret"]=X.won-X.q-.05*X.q*(1-X.q); X["usd"]=X.q*X["size"]; a=np.abs(X.z.values); p=hr3.pw(a,X.left.values); X["pc"]=np.where(X.z>0,1-p,p); X["nyh"]=0; X["edge"]=X.pc-X.q-.05*X.q*(1-X.q); return X[X.z.notna()]
if __name__=="__main__":
    for ser,step in (("15m",900),("5m",300)):
        X=run(ser,step); b=X[(X.left>=10)&(X.left<=240)]; print(ser,X.start.nunique(),"windows")
        print(b.groupby(pd.cut(b.z,[-50,-2,-1,0,.5,1,1.5,2,2.5,3,5,100]),observed=True).apply(lambda v:pd.Series({"trades":len(v),"markets":v.start.nunique(),"usd":v.usd.sum(),"q":np.average(v.q,weights=v["size"]),"calib":np.average(v.pc,weights=v["size"]),"won":np.average(v.won,weights=v["size"]),"mk won":v.groupby("start").won.mean().mean(),"mk calib":v.groupby("start").pc.mean().mean(),"ret c":100*np.average(v.ret,weights=v["size"]),"calib ret c":100*np.average(v.edge,weights=v["size"])}),include_groups=False).round(3).to_string())
