"""money on the real offers of 18-26 Dec with chances fitted without the day itself.  lowmoney.py kind"""
import io,contextlib
with contextlib.redirect_stdout(io.StringIO()): exec(open("lowpool.py").read().split("for h0,h1 in")[0])
from collections import defaultdict
def cvp(feats,g,x0):
    out=np.full(PM.shape,np.nan); X=[np.log(np.maximum(f,1e-4)) for f in feats]
    def pr(x,m):
        z=sum(c*f[m] for c,f in zip(x,X)); z=z-z.max(1,keepdims=True); p=np.exp(z); return p/p.sum(1,keepdims=True)
    for k in ds:
        tr=g&(d!=k); te=g&(d==k)
        if te.any() and tr.sum()>40: f=minimize(lambda x:-np.log(np.maximum(pr(x,tr)[np.arange(tr.sum()),W[tr]],1e-9)).mean()+.002*((np.array(x)-np.array(x0))**2).sum(),x0,method="Nelder-Mead"); out[te]=pr(f.x,te)
    return out
root=n(np.sqrt((b+.003)*a)); q4=n(.75*b+.25*a); P={k:np.full(PM.shape,np.nan) for k in ("ours alone","root+ours","bid+ask/4+ours","apart")}; P["ours alone"]=PM
for h0,h1 in ((-48,-36),(-36,-24),(-24,-12),(-12,0),(0,4),(4,9),(9,14),(14,19),(19,23)):
    g=(D.h>=h0).values&(D.h<h1).values
    for k,f,x0 in (("root+ours",[PM,root],[.4,.8]),("bid+ask/4+ours",[PM,q4],[.5,1.1]),("apart",[PM,n(b+.005),n(a)],[.5,.3,.6])): P[k][g]=cvp(f,g,x0)[g]
def bets(p,e,h0,h1,sides=(1,0),lo=.02,hi=.96):
    g0=(D.h>=h0).values&(D.h<h1).values; L=[]
    for yes in sides:
        c=a if yes else 1-b; pr=p if yes else 1-p; g=(pr-c-fee(c)>=e)&(c>lo)&(c<hi)&g0[:,None]; i,j=np.where(g); L.append(pd.DataFrame(dict(ev=D.ev.values[i],mk=j,yes=yes,h=D.h.values[i],c=c[g],p=pr[g],won=(W[i]==j)==bool(yes),d=d[i])))
    L=pd.concat(L).sort_values("h",kind="stable").drop_duplicates(["ev","mk","yes"]); L["e"]=L.won-L.c-fee(L.c); L["r"]=L.e/L.c; return L
def say(L):
    if len(L)<8: return f"{len(L):4d} bets"
    dd=L.groupby("d").r.sum(); return f"{len(L):4d} bets, paid {L.c.mean():.2f} said {L.p.mean():.2f} won {L.won.mean():.2f}, {100*L.e.mean():+5.1f}c {100*L.r.mean():+4.0f}% (t {dd.mean()/dd.std()*len(dd)**.5:4.1f}, {(dd>0).sum()}/{len(dd)})"
if __name__=="__main__":
    for h0,h1 in ((-48,-36),(-36,-24),(-24,-12),(-12,0),(0,4),(4,9),(9,14),(14,19),(19,23)):
        print(f"\n{kind} {h0}..{h1}")
        for k,p in P.items():
            for e in (.03,.06,.1): print(f"  {k:15s} edge {e:.2f} | all {say(bets(p,e,h0,h1))} | Yes {say(bets(p,e,h0,h1,(1,)))} | No {say(bets(p,e,h0,h1,(0,)))}")
