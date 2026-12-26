from fresh import *
pd.set_option("display.width",260); pd.set_option("display.max_columns",40)
B=pd.read_pickle("booksq.pkl"); bk=(B.ev.values.astype("int64")*16+B.mk.values)*(1<<34)+B.t.values; bb=B.bid.values; ba=B.ask.values; bt=B.t.values
def quote(ev,mk,t):
    i=np.searchsorted(bk,(int(ev)*16+mk)*(1<<34)+int(t),side="right")-1
    return (0.,1.) if i<0 or bk[i]>>34!=int(ev)*16+mk else (float(bb[i]),float(ba[i]))
def sim(kind,k,am,aq,edges=(.03,.05,.08),hours=range(-40,7),sd=1.0,lag=0,fee=.01,verbose=True,maxp=.97,minp=.02):
    rows=[]
    for i in meta.index:
        if meta.kind[i]!=kind or meta.w[i]<0 or not dt.date(2026,12,18)<=meta.date[i]<=dt.date(2026,12,26) or not isinstance(meta.st[i],str): continue
        done={e:set() for e in edges}; w=int(meta.w[i])
        for h in hours:
            tau=meta.t0[i]+h*3600
            if tau<B.t.values.min() or tau>1798316000: continue
            f=fresh(meta.st[i],meta.date[i],k,tau)
            if f is None: continue
            pm=probs(np.array([f@W0[k]]),np.array([np.hypot(sd,.6*f.std())]),np.array([i]))[0]
            q=np.array([quote(i,m,tau) for m in range(11)]); 
            if (q[:,1]>=1).sum()>9: continue
            mid=q.mean(1); 
            if aq>0:
                a=am*np.log(pm)+aq*np.log(np.clip(mid/mid.sum(),1e-4,1)); p=np.exp(a-a.max()); p/=p.sum()
            else: p=pm/pm.sum()
            q2=np.array([quote(i,m,tau+lag) for m in range(11)]) if lag else q
            for m in range(11):
                for yes in (1,0):
                    c=q2[m,1] if yes else 1-q2[m,0]; pr=p[m] if yes else 1-p[m]
                    if not minp<c<maxp: continue
                    g=pr-c-fee*c*(1-c)
                    for e in edges:
                        if g>=e and (m,yes) not in done[e]: done[e].add((m,yes)); rows.append((e,i,m,yes,h,c,pr,int((m==w)==bool(yes)),meta.date[i],meta.city[i]))
    R=pd.DataFrame(rows,columns="edge ev mk yes h c p won date city".split()); R["pnl"]=(R.won-R.c-fee*R.c*(1-R.c))/R.c   # per $1 staked
    if verbose:
        for e,g in R.groupby("edge"):
            d=g.groupby("date").pnl.sum(); print(kind,"edge",e,"n",len(g),"ROI %.1f%%"%(100*g.pnl.mean()),"won %.2f paid %.2f said %.2f"%(g.won.mean(),g.c.mean(),g.p.mean()),"per share %.1fc (se %.1f)"%(100*(g.won-g.c).mean(),100*(g.won-g.c).std()/np.sqrt(len(g))),"days up",(d>0).sum(),"of",len(d),"| yes %.1f%% (%d) no %.1f%% (%d)"%(100*g[g.yes==1].pnl.mean(),(g.yes==1).sum(),100*g[g.yes==0].pnl.mean(),(g.yes==0).sum()))
    return R
if __name__=="__main__":
    print("model alone"); sim("high","mx",1,0); sim("lowe","mn",1,0,sd=1.15)
    print("mix"); sim("high","mx",.33,.97,edges=(.02,.03,.05)); sim("lowe","mn",.62,1.25,sd=1.15)
