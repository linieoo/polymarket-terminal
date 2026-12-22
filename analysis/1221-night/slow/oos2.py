"""Old hourly windows: how old may the price be, what pays by price, time left, edge, hour, and room for money"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; from oos import *
G,M,T=hourly("btc"); M["T"]=M["T"].astype(int); A5=pd.read_pickle("oos-h-btc.pkl")
def tab(name,cols,l0=7,l1=50):
    """every (market, side, bin): first trade of the bin, averaged over price ages"""
    out=[]
    for A in A5:
        X=A[(A.left>=l0)&(A.left<=l1)&(A["size"]*A.q>=5)&(A.edge<.15)&(A.edge>-.15)&(A.q>.05)&(A.q<.98)].copy(); X["g"]=cols(X); X=X[X.g.notna()].sort_values(["market","ts"]).drop_duplicates(["market","yes","g"]); out.append(X)
    P=pd.concat(out); P["hs"]=(P.ret-.91*(P.ret-P.hret))/P.q; w=P.groupby(["g","market"],observed=True).agg(hs=("hs","sum"),n=("hs","size"),q=("q","sum")).reset_index()
    print("--",name)
    for g,v in w.groupby("g",observed=True): m0=v.hs.sum()/v.n.sum(); t=m0/(np.sqrt(((v.hs-v.n*m0)**2).sum())/v.n.sum()); print(f"   {str(g):16s} {v.n.sum()/5:6.0f} buys q {v.q.sum()/v.n.sum():.2f} {100*m0:+6.1f}% (t {t:+.1f})")
tab("edge, favourites .5-.98",lambda X:pd.cut(X.edge.where(X.q>=.5),[-.15,-.05,-.03,-.02,-.01,0,.01,.02,.03,.05,.08,.15]))
tab("edge, underdogs .05-.5",lambda X:pd.cut(X.edge.where(X.q<.5),[-.15,-.05,-.03,-.02,-.01,0,.01,.02,.03,.05,.08,.15]))
tab("price, edge>=3c",lambda X:pd.cut(X.q.where(X.edge>=.03),[.05,.1,.2,.3,.4,.5,.6,.7,.8,.9,.98]))
tab("minutes left, edge>=3c",lambda X:pd.cut(X.left.where(X.edge>=.03),[2,4,7,10,15,20,30,40,50,56]),2,56)
tab("New York hour, edge>=3c",lambda X:pd.cut(pd.to_datetime(X.ts,unit="s",utc=True).dt.tz_convert("America/New_York").dt.hour.where(X.edge>=.03),[-1,3,7,8,9,11,15,19,23]))
print("price age (one buy per window, .5-.98, 7-40 min, 3c)")
for lag in (0,1,2,3,5,10,20,30,60,120): A=hist.join(G,M[["lo","hi","T","win"]],T,lag); A["T"]=A["T"].astype(int); print(f"   {lag:3d} s:",avg([A],7,40,.5,.98,.03),"\n         any price .1-.98:",avg([A],7,40,.1,.98,.03))
