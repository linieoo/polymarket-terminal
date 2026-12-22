"""The calm rule over all slower markets of a coin together, with a limit on the net exposure to the coin (dollars per 1 % move). Honest order: one event after the other, real sizes.
portx.py signal|late CAP [LAM] [M] [YT] [USD] [mode]    mode: cap = no buy that takes the net exposure over CAP; tilt = 1c more gap for each CAP of exposure it adds, 1c less for a buy that takes exposure off (2c at least)"""
import sys, pickle, heapq, numpy as np, pandas as pd, adjb, warnings; warnings.filterwarnings("ignore")
late=2. if sys.argv[1]=="late" else 0.; CAP=float(sys.argv[2]); lam=float(sys.argv[3]) if len(sys.argv)>3 else .5; M0=float(sys.argv[4])/100 if len(sys.argv)>4 else .03; YT=float(sys.argv[5])/100 if len(sys.argv)>5 else -.01; USD=float(sys.argv[6]) if len(sys.argv)>6 else 20.; mode=sys.argv[7] if len(sys.argv)>7 else "cap"
def later(mk,yes,ts,e,within=900.):
    seen={}; out=np.zeros(len(e),bool)
    for k in range(len(e)):
        x=(mk[k],yes[k]); t0=seen.get(x)
        if t0 is not None and ts[k]>=t0+late: out[k]=True
        if e[k]:
            if t0 is None or ts[k]-t0>within: seen[x]=ts[k]
        elif t0 is not None and ts[k]>=t0+late: del seen[x]
    return out
def coin(c):
    P=[]
    for kind,cc,A,kw in pickle.load(open(f"seqtabd-{c}.pkl","rb")):
        f=A.f.values-(lam*np.nan_to_num(adjb.base(A,300.)) if lam else 0.); q=A.q.values; fee=.01*q*(1-q); left=A.left.values; pm=1-q; low=min(M0,.02) if mode=="tilt" else M0
        eb=(f-q-fee>=low)&(left>=kw["lo"])&(left<=kw["hi"])&(q>=kw["q0"])&(q<=kw["q1"]); ex=(pm-fee-(1-f)>=YT)&(left>=kw["sell_until"])
        if late: mk,y,t=A.market.values,A.yes.values,A.ts.values; eb&=later(mk,y,t,eb); ex&=later(mk,y,t,ex)
        k=eb|ex; B=A[k][["market","ts","yes","q","size","won","T","dyes"]].copy(); B["f"]=f[k]; B["eb"]=eb[k]; B["ex"]=ex[k]; B["gap"]=kw["gap_buy"]; B["kd"]=kind; P.append(B)
    B=pd.concat(P).sort_values("ts",kind="stable"); mk,ts,yes,q,sz,won,T,dy,f,eb,ex,gp,kd=[B[x].values for x in ("market","ts","yes","q","size","won","T","dyes","f","eb","ex","gap","kd")]
    pos={}; last={}; nb={}; ends=[]; net=0.; exm={}; day={}; put=0.; n=0; kinds={}; nets=[]; peak=0.
    def setx(m,v):
        nonlocal net; net+=v-exm.get(m,0.); exm[m]=v
    def expo(m,d): a,b=pos.get((m,True)),pos.get((m,False)); return ((a[0] if a else 0.)-(b[0] if b else 0.))*d
    for i in range(len(ts)):
        while ends and ends[0][0]<=ts[i]:
            m=heapq.heappop(ends)[1]; setx(m,0.)
            for y in (True,False): pos.pop((m,y),None)
        m,y=mk[i],bool(yes[i]); fe=.01*q[i]*(1-q[i])
        if m in exm: setx(m,expo(m,dy[i]))
        if ex[i]:
            o=pos.get((m,not y))
            if o and o[0]>1e-6:
                x=min(o[0],sz[i]); c_=o[1]*x/o[0]; g=x*(1-q[i]-fe)-c_; o[0]-=x; o[1]-=c_; d=T[i]//86400; day[d]=day.get(d,0.)+g-x*0; kinds[kd[i]]=kinds.get(kd[i],0.)+g; day[d]-=0; o[2]-=0
                # settle value booked at the buy is taken back
                w=(1-won[i]) if True else 0; day[d]-=x*w-c_; kinds[kd[i]]-=x*w-c_; setx(m,expo(m,dy[i])); continue
        if not eb[i] or nb.get(m,0)>=10 or ts[i]<last.get(m,-1e12)+gp[i]: continue
        p=pos.get((m,y)); room=min(USD-(p[1] if p else 0.),USD); x=min(room/q[i],sz[i])
        if x*q[i]<1: continue
        d1=x*dy[i]*(1 if y else -1); adds=abs(net+d1)>abs(net)
        if mode=="cap":
            if abs(net+d1)>CAP and adds: continue
        else:
            need=M0+.01*max(abs(net+d1)-CAP/2,0)/CAP if adds else max(.02,M0-.01)
            if f[i]-q[i]-fe<need: continue
        if p is None: p=pos[m,y]=[0.,0.,0.]
        if (m not in exm) : heapq.heappush(ends,(T[i],m))
        elif exm[m]==0. and not any(e[1]==m for e in ends[:0]): pass
        c_=x*(q[i]+fe); p[0]+=x; p[1]+=c_; g=x*won[i]-c_; d=T[i]//86400; day[d]=day.get(d,0.)+g; kinds[kd[i]]=kinds.get(kd[i],0.)+g; setx(m,expo(m,dy[i])); last[m]=ts[i]; nb[m]=nb.get(m,0)+1; put+=x*q[i]; n+=1; nets.append(abs(net))
    return pd.Series(day,dtype=float),put,n,kinds,np.array(nets)
D=None; put=n=0; K={}; N=[]
for c in ("btc","eth","sol","xrp"):
    d,p,k,kk,ne=coin(c); D=d if D is None else D.add(d,fill_value=0.); put+=p; n+=k; N.append(np.percentile(ne,90) if len(ne) else 0)
    for a,b in kk.items(): K[a]=K.get(a,0.)+b
D.index=pd.to_datetime(D.index*86400,unit="s"); D=D.reindex(pd.date_range("2026-09-17","2026-12-20"),fill_value=0.); r=D["2026-11-18":]; h=D["2026-12-12":]
print(f"{sys.argv[1]:6s} {mode:4s} {CAP:6.0f} less {lam:.1f} {100*M0:.0f}c sell {100*YT:+.0f}c ${USD:.0f}: {n/95:4.0f} buys ${put/95:5.0f}/day | {D.mean():+6.1f} sd {D.std():3.0f} up {100*(D>0).mean():3.0f}% worst {D.min():5.0f} t {D.mean()/D.std()*95**.5:4.1f} | since 18 Nov {r.mean():+6.1f} sd {r.std():3.0f} | since 12 Dec {h.mean():+6.1f} sd {h.std():3.0f} worst {h.min():5.0f} | exposure 9 of 10 under $"+"/".join(f"{x:.0f}" for x in N)+" | "+" ".join(f"{a} {b/95:+.0f}" for a,b in K.items()),flush=True)
