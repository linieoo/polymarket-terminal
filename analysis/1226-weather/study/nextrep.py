"""how well can the next official report be foretold: from the last reports alone, with Google's hourly curve, with the live thermometer, with all of it?
known(M,h,s,tau,k): what is known at the times tau about report k of station s (one row each). fit by region (US / others) and lead, tested on other days"""
import sys; ARGN=sys.argv; sys.argv=["x","wn3.npz","x","alone"]
import therm; from therm import *
import gview as gv
LEADS=(-4,-2,0,2,4,6,8,10,12,15,20,25,30,40,50)
def curve(M,si,tau,T):
    """the corrected curve of the newest run readable at tau, at the times T (rows of times)"""
    i=M.newest(tau,T.max(1)); ii=np.maximum(i,0); u=(T-M.t[ii][:,None])/3600.; f=np.clip(np.floor(u).astype(int),0,82); g=u-f; c=M.T[ii,si]; r=np.arange(len(tau))[:,None]; h=((T-T00)//3600)%24; b=M.B[ii,si]; x=(c[r,f]+b[r,h])*(1-g)+(c[r,f+1]+b[r,(h+1)%24])*g; return np.where((u>=0)&(u<83)&(i>=0)[:,None],x,np.nan)
OFF={}
def offs(s,h):
    """the thermometer less the report at every report"""
    if s not in OFF:
        t,v=G[s]; u,_,x=h; cs=np.concatenate([[0],np.cumsum(x)]); a=np.searchsorted(u,t-300,side="right"); e=np.searchsorted(u,t,side="right"); n=e-a; near=np.where(n>0,(cs[e]-cs[a])/np.maximum(n,1),np.nan); j=np.clip(np.searchsorted(u,t),0,len(u)-1); alt=np.where(np.abs(u[j]-t)<700,x[j],np.nan); OFF[s]=np.where(np.isfinite(near),near,alt)-v
    return OFF[s]
def known(M,h,s,tau,k):
    si=st.index(s); t,v=G[s]; T=t[k]; TT=np.stack([T,t[k-1],t[k-2],t[k-3],t[k-4]],1); F=curve(M,si,tau,TT); E=np.stack([v[k-1-m]-F[:,1+m] for m in range(4)],1); lead=(T-tau)/60.
    d=dict(st=s,T=T,k=k,lead=lead,v=v[k],p1=v[k-1],p2=v[k-2],p3=v[k-3],g1=(T-t[k-1])/3600.,f0=F[:,0],f1=F[:,1],e1=E[:,0],e4=np.nanmean(E,1)); off=offs(s,h); x0,age,m5,m15,m30=at(h,tau,[(0,300),(300,900),(900,1800)]); d.update(x0=x0,age=age,m5=m5,m15=m15,m30=m30,b1=off[k-1],b6=np.nanmean(np.stack([off[k-1-m] for m in range(6)],1),1)); return pd.DataFrame(d)
def usable(R): return (np.isfinite(R[["p1","p2","p3","f0","f1","e1","e4","x0","m5","m15","m30"]]).all(axis=1)&(R.g1<1.1)&(R.age<3000)).values
def X_of(R,what="last curve therm both"):
    p=R.p1.values; c=[np.ones(len(R))]
    if "last" in what: c+=[p-R.p2.values,R.p2.values-R.p3.values]
    if "curve" in what: c+=[R.f0.values-R.f1.values,R.e4.values-R.e1.values]
    if "therm" in what: a=(R.lead.values*60+R.age.values)/1800.; m5,m15,m30=R.m5.values,R.m15.values,R.m30.values; b=np.nan_to_num(R.b6.values); b1=np.nan_to_num(R.b1.values); c+=[R.x0.values-p,m5-p,m5-m15,m15-m30,(m5-m15)*a,(m15-m30)*a,b,b1,a]
    if "both" in what: a=(R.lead.values*60+R.age.values)/3600.; c+=[(R.f0.values-R.f1.values)*a/np.maximum(R.g1.values,.3)]
    return np.stack(c,1)
def table(M,H,leads=LEADS):
    out=[]
    for s,h in H.items():
        t,v=G[s]; k=np.where((t>h[0][0]+7200)&(t<=h[0][-1]))[0]; k=k[k>=8]
        for L in leads: out.append(known(M,h,s,t[k]-60*L,k))
    R=pd.concat(out,ignore_index=True); R=R[usable(R)].reset_index(drop=True); R["us"]=R.st.str[0]=="K"; return R
def cv(X,y,d,folds=6):
    p=np.zeros(len(y))
    for k in range(folds): te=d%folds==k; tr=~te; A_=X[tr]; p[te]=X[te]@np.linalg.solve(A_.T@A_+.5*np.eye(X.shape[1]),A_.T@y[tr])
    return p
if __name__=="__main__":
    gv.MODE="alone"; gv.MS,gv.SP=gv.make("wn3.npz","alone"); H={s:h for s,h in load().items() if s in G and s in st}; R=table(gv.MS[-1],H); R.to_pickle("nextrep.pkl"); print(len(R),"rows")
    import lightgbm as lgb
    U=R[R.us].reset_index(drop=True); y=(U.v-U.p1).values; d=(U["T"]//86400).astype(int).values; X=np.column_stack([X_of(U),U.lead,U.g1,(U["T"]//3600)%24,U.x0-np.round(U.x0),U.st.astype("category").cat.codes]); p=np.zeros(len(U)); q=p.copy()
    for k in range(4):
        te=d%4==k; tr=~te; m=lgb.train(dict(objective="huber",alpha=1.,learning_rate=.05,num_leaves=31,min_data_in_leaf=150,feature_fraction=.7,bagging_fraction=.7,bagging_freq=1,verbose=-1,num_threads=4),lgb.Dataset(X[tr],y[tr]),300); p[te]=m.predict(X[te])
    for L,g in U.groupby(np.round(U.lead).astype(int)):
        i=g.index.values; e=y[i]-cv(X_of(g),y[i],d[i]); f=y[i]-p[i]; c=y[i]-cv(X_of(g,"last curve"),y[i],d[i]); print(f"US {L:3d} min before: without thermometer {np.sqrt((c**2).mean()):.3f}, lines {np.sqrt((e**2).mean()):.3f}, trees {np.sqrt((f**2).mean()):.3f}, half and half {np.sqrt((((e+f)/2)**2).mean()):.3f}")
