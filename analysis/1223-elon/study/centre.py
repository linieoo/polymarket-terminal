"""What do the tweet bots earn when a market ends in the range that the market held most likely 36 hours before the end, next to it, further off? And how often was a start of
three days as bad as the one of 23 to 26 December 2026 (13 months of Musk's markets)?   WHO=elon python centre.py   (needs the rows of allthree.py and six.py in /tmp)"""
import sys,pickle,numpy as np,collections,math
sys.argv=["x","/tmp/all3-elon.pkl"]; import rules; from rules import run
base={-2:(.0045,.009,.011,.05),-1:(.0025,.0055,.009,.015),0:(.0015,.0045,.006,.0105)}; import glob
SETS=dict(Musk=(1.,pickle.load(open("/tmp/all3-elon.pkl","rb"))),Trump=(2.,pickle.load(open("/tmp/all3-trump.pkl","rb"))),others=(2.,[x for f in sorted(glob.glob("/tmp/six-*.pkl")) for x in pickle.load(open(f,"rb"))]))
for nm,(k,R) in SETS.items():
    rules.HS={a:tuple(k*x for x in v) for a,v in base.items()}
    for H in (44,1e9):
        Q=[x for x in R if x["left"]<=H]; ref={}
        for x in Q:
            if x["slug"] not in ref or abs(x["left"]-36)<abs(ref[x["slug"]]["left"]-36): ref[x["slug"]]=x
        fav={s:(int(np.argmax(x["m"])),x["w"],float(np.max(x["m"])/np.nansum(x["m"]))) for s,x in ref.items()}; hit={s for s,(f,w,_) in fav.items() if f==w}; near={s for s,(f,w,_) in fav.items() if abs(f-w)==1}
        out=[]
        for lab,kw in (("t1",dict(th=.03)),("t9",dict(th=.01,rel=.25,out=.05))):
            D=run(Q,**kw); g=collections.defaultdict(float); c=collections.defaultdict(float)
            for b in D: g[b["slug"]]+=b["pnl"]; c[b["slug"]]+=b["cost"]
            z=lambda S: (len(S),np.mean([g.get(s,0.) for s in S]),100*sum(g.get(s,0) for s in S)/max(1,sum(c.get(s,0) for s in S)))
            rest=set(fav)-hit-near; out.append(f"{lab}: end in the favourite range {z(hit)[1]:+6.1f} a market ({z(hit)[2]:+.0f}%), next to it {z(near)[1]:+6.1f} ({z(near)[2]:+.0f}%), further off {z(rest)[1]:+6.1f} ({z(rest)[2]:+.0f}%)")
        print(f"{nm:7s}{'from 44 h before the end' if H<1e8 else 'all buys':26s} {len(fav)} markets: favourite 36 h before the end came in {100*len(hit)/len(fav):.0f}% (its price said {100*np.mean([v[2] for v in fav.values()]):.0f}%), next to it {100*len(near)/len(fav):.0f}% | "+" | ".join(out))
# how normal is such a start?
rules.HS=base  # Musk's spreads again
import firstday as f; Z=pickle.load(open("/tmp/all3-elon.pkl","rb")); Z=sorted(Z,key=lambda x:x["now"]); f.R=Z; f.N=np.array([x["now"] for x in Z]); days=np.arange(f.N[0]-f.N[0]%86400+21*3600,f.N[-1]-4*86400,86400.)
for lab,th,rel,out,(paid,made) in (("t1",.03,0.,9.,(560,-142)),("t9",.01,.25,.05,(300,-170))):
    A=np.array([f.start(s,th,rel,out,hours=69.5) for s in days]); A=A[A[:,0]>80]; q=A[:,1]/A[:,0]; w=q<=made/paid; d=A[:,1]<=made
    print(f"{lab}: {len(A)} past starts of 69.5 h, ${np.median(A[:,0]):.0f} put in; worth {A[:,1].mean():+.0f} on average, {100*(A[:,1]>0).mean():.0f}% up; as bad as now in % ({100*made/paid:.0f}%): {100*w.mean():.0f}%, in $: {100*d.mean():.0f}%; those buys at the end {100*A[w,2].sum()/max(1,A[w,0].sum()):+.0f}% ({w.sum()} starts)")
