"""The calm rule with a look at who opened the gap and how busy the market is. One JSON of options:
lam (share of the usual gap taken out), quiet/busy (gap needed, $), nq (trades in 5 min that make a market busy), ag (no buy when the coin's last 10 s went this far against us, $), fresh (stake times this when the coin's last 10 s made 3c+ of the gap), usd, yt, late
calm2.py '{"late":1}' ..."""
import sys, json, pickle, numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from concurrent.futures import ProcessPoolExecutor
days=pd.date_range("2026-09-17","2026-12-20")
def later(mk,yes,ts,e,late=2.,within=900.):
    seen={}; out=np.zeros(len(e),bool)
    for k in range(len(e)):
        x=(mk[k],yes[k]); t0=seen.get(x)
        if t0 is not None and ts[k]>=t0+late: out[k]=True
        if e[k]:
            if t0 is None or ts[k]-t0>within: seen[x]=ts[k]
        elif t0 is not None and ts[k]>=t0+late: del seen[x]
    return out
def one(a):
    c,o=a; lam,mq,mb,nq,ag,fr,usd,yt,late,w=[o.get(k,d) for k,d in (("lam",.5),("quiet",.03),("busy",.03),("nq",21),("ag",9.),("fresh",1.),("usd",20.),("yt",-.01),("late",0),("w","m10"))]; frc=o.get("frc",.03); skip=o.get("skip",0); rec=[]; day={}; put=0.; n=0; kinds={}; held=[]
    for kind,cc,A,kw in pickle.load(open(f"seqtabm{o.get('lag',1)}-{c}.pkl","rb")):
        if o.get('W'): import adjb; A=A.sort_values('ts',kind='stable').reset_index(drop=True); A['yes']=A.yes.astype(bool); A['b']=np.nan_to_num(adjb.base(A,float(o['W'])))
        if 'q0' in o: kw={**kw,'q0':o['q0'],'q1':o['q1']}
        if o.get('z'):  # the usual gap measured on the normal curve instead of in cents
            import far9; A=A.sort_values('ts',kind='stable').reset_index(drop=True); A['yes']=A.yes.astype(bool); fz,ok=far9.fairs(A,dict(z=1,W=float(o.get('W',300)),lam=lam),kind); A['b']=np.where(ok,A.f.values-fz,0.)/lam
        if o.get('only') and o['only'] not in kind or o.get('no') and o['no'] in kind: continue
        f=A.f.values+(A.d13.values if o.get('new') else 0.)-lam*A.b.values+(o['fut']*A.lead.values if o.get('fut') else 0.)+o.get('k5',0.)*A.m5.values+o.get('k10',0.)*A.m10.values+o.get('k30',0.)*A.m30.values; q=A.q.values; fee=.01*q*(1-q); left=A.left.values; mv=A[w].values; need=np.where(A.nn.values>=nq,mb,mq); top=o.get("emax",9.)
        eb=(f-q-fee>=need)&(f-q-fee<=top)&(left>=kw["lo"])&(left<=kw["hi"])&(q>=kw["q0"])&(q<=kw["q1"])&(mv>-ag); ex=(1-q-fee-(1-f)>=yt)&(left>=kw["sell_until"])
        if o.get("opp"):  # buy when the taker did the opposite: the other side of his trade, a cent or more above his price
            qo=1-q+o["opp"]; fo=1-f; feo=.01*qo*(1-qo); eb=(fo-qo-feo>=need)&(fo-qo-feo<=top)&(left>=kw["lo"])&(left<=kw["hi"])&(qo>=kw["q0"])&(qo<=kw["q1"])&(-mv>-ag)
        if skip and kind=="hourly windows": eb&=(left>=6)&(left<=45)
        if skip and kind=="hourly strikes": eb&=left<=60
        if late: mk,y,t=A.market.values,A.yes.values,A.ts.values; eb&=later(mk,y,t,eb,float(late)*2); ex&=later(mk,y,t,ex,float(late)*2)
        if o.get("opp"):
            Z=A.assign(yes=~A.yes.astype(bool),q=qo,won=1-A.won.astype(float),size=1e6); B=pd.concat([Z[eb].assign(E=True,X=False,mv=-mv[eb]),A[ex].assign(E=False,X=True,mv=mv[ex])]).sort_values("ts",kind="stable")
        else: k=eb|ex; B=A[k].assign(E=eb[k],X=ex[k],mv=mv[k]).sort_values("ts",kind="stable")
        B=B.assign(gg=np.where(B.E,(B.f+(B.d13 if o.get("new") else 0.)-lam*B.b if not o.get("opp") else 1-(B.f+(B.d13 if o.get("new") else 0.)-lam*B.b))-B.q-.01*B.q*(1-B.q),0.)); M,ts,yes,qq,sz,won,T,E,X,mm,GG,LL,NN,M5,M3=[B[x].values for x in ("market","ts","yes","q","size","won","T","E","X","mv","gg","left","nn","m5","m30")]; sgn=-1. if o.get('opp') else 1.; pos={}; last={}; nb={}
        for i in range(len(ts)):
            m,yy=M[i],bool(yes[i]); fe=.01*qq[i]*(1-qq[i])
            if X[i]:
                p=pos.get((m,not yy))
                if p and p[0]>1e-6:
                    x=min(p[0],sz[i]); g=x*(1-qq[i]-fe)-x*p[2]; p[1]*=1-x/p[0]; p[0]-=x; p[3][-1]+=g; d=T[i]//86400; day[d]=day.get(d,0.)+g; kinds[kind]=kinds.get(kind,0.)+g; continue
            if not E[i] or nb.get(m,0)>=10 or ts[i]<last.get(m,-1e12)+kw["gap_buy"]: continue
            p=pos.get((m,yy)); U=usd*(fr if mm[i]>=frc else 1.)*(min(max(GG[i]/o['gs'],1.),o.get('gc',3.)) if o.get('gs') else 1.); x=min((U-(p[1] if p else 0.))/qq[i],sz[i])
            if x*qq[i]<1: continue
            if p is None: p=pos[m,yy]=[0.,0.,float(won[i]),None]
            p[3]=[kind,cc,m,ts[i],T[i],LL[i],qq[i],GG[i],NN[i],sgn*M5[i],mm[i],sgn*M3[i],x*qq[i],x*p[2]-x*(qq[i]+fe)]; rec.append(p[3])
            c_=x*(qq[i]+fe); p[0]+=x; p[1]+=c_; g=x*p[2]-c_; d=T[i]//86400; day[d]=day.get(d,0.)+g; kinds[kind]=kinds.get(kind,0.)+g; last[m]=ts[i]; nb[m]=nb.get(m,0)+1; put+=x*qq[i]; n+=1
    s=pd.Series(day,dtype=float); s.index=pd.to_datetime(s.index*86400,unit="s"); return s.reindex(days,fill_value=0.),put,n,kinds,rec
def run(o):
    R=[one((c,o)) for c in ("btc","eth","sol","xrp")]; D=sum(r[0] for r in R); put=sum(r[1] for r in R); n=sum(r[2] for r in R); r=D["2026-11-18":]; h=D["2026-12-15":]
    return f"{json.dumps(o):78s} {n/95:4.0f} buys ${put/95:5.0f}/day {100*D.sum()/put:+5.1f}% | {D.mean():+6.1f} sd {D.std():3.0f} up {100*(D>0).mean():3.0f}% worst {D.min():5.0f} t {D.mean()/D.std()*95**.5:4.1f} | since 18 Nov {r.mean():+6.1f} sd {r.std():3.0f} t {r.mean()/r.std()*len(r)**.5:4.1f} | since 15 Dec {h.mean():+6.1f}"
if __name__=="__main__":
    J=[json.loads(x) for x in sys.argv[1:]]
    with ProcessPoolExecutor(4) as ex:
        for r in ex.map(run,J): print(r,flush=True)
