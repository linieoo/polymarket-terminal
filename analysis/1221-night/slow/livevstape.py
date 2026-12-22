"""Do the live bots do what the simulation on the tape does? Same markets, from the bot's own start.  livevstape.py"""
import gzip,json,collections,numpy as np,pandas as pd,tape,tapeseq,tapeadj,lastfix,endval,warnings; warnings.filterwarnings("ignore")
from tape import kind
tape.vols(); M={k:v for k,v in tape.load().items() if kind(k)[1] not in("5m","15m")}; W=endval.results(); E,_=endval.ends(M,"result",W); tapeseq.ENDS=E
day=pd.Timestamp("2026-12-22",tz="UTC").timestamp(); hm=lambda s:day+int(s[:2])*3600+int(s[2:])*60
F=[r for r in map(json.loads,gzip.open("/home/user/audit/d/live/live-slow.jsonl.gz","rt")) if r["type"]=="fill"]
for b,st,lam,m,x in (("v17","0740",0.,.04,-.01),("v19","0910",.5,.03,-.01),("v22","0952",.5,.02,-.01),("v25","1005",1.,.02,0.)):
    N=tapeadj.adjust(M,lam) if lam else M; N={k:A[A[:,0]>=hm(st)] for k,A in N.items()}; N={k:A for k,A in N.items() if len(A)>5}
    P=tapeseq.sim(N,m,x,20.,0); Q=tapeseq.sim(N,m,x,20.,1); L=collections.defaultdict(lambda:[0,0.,0.])
    for r in F:
        if r["bot_id"]!=b: continue
        k=r["slug"]; z=r["price_u"]*r["size_u"]/1e12; o=L[k]
        if r["side"]=="BUY": o[0]+=1; o[1]+=z; o[2]-=z+float(r.get("fee") or 0)
        else: o[2]+=z-float(r.get("fee") or 0)
        o.append((1 if r["side"]=="BUY" else -1)*r["size_u"]/1e6*(1 if r["asset"]==r["market_info"]["yes"] else -1)); 
    # leftovers of the live bot
    pl=0.
    pos=collections.Counter()
    for r in F:
        if r["bot_id"]==b: pos[r["slug"],r["asset"]==r["market_info"]["yes"]]+=(1 if r["side"]=="BUY" else -1)*r["size_u"]/1e6
    pl=sum(o[2] for o in L.values())+sum(n*((E.get(k,.5) if y else 1-E.get(k,.5)) if k in E else M[k][-1,2] if k in M and y else 1-M[k][-1,2] if k in M else 0.) for (k,y),n in pos.items() if n>1e-6)
    both=set(P.slug)&set(L); print(f"{b} since {st}: live {sum(o[0] for o in L.values())} buys ${sum(o[1] for o in L.values()):.0f} in {len(L)} markets, plain {pl:+.1f} | tape at once {P.buys.sum()} buys ${P.put.sum():.0f} in {len(P)} markets, plain {P.raw.sum():+.1f} | 5 s later {Q.buys.sum()} buys ${Q.put.sum():.0f} in {len(Q)}, plain {Q.raw.sum():+.1f} | markets in both {len(both)}")
