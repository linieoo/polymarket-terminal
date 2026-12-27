"""same days: our nine-model mix of the newest runs, the learned day-old three-model forecast, both together, the market"""
from mixfix import *
D["mos"]=D.base+D.fix; D["own"]=D.base+D.e12
for kd in ("lowe","high"):
    for h in (-24,-18,-12,-6,0,3):
        g=D[(D.kind==kd)&(D.h==h)&D.fix.notna()&D.us.notna()]; e=lambda c,x:np.abs(x[c]-x.D).mean(); q=g[g.ok]; b,t=ols((q.D-q.mk).values,(q.us-q.mk).values,(q.mos-q.mk).values)
        b2,t2=ols((g.D-g.us).values,(g.mos-g.us).values)
        print(kd,h,len(g),"| mix %.3f, three models day-old %.3f, with own errors %.3f, learned %.3f, best mix of the two (learned x %.2f) %.3f"%(e("us",g),e("base",g),e("own",g),e("mos",g),b2[0],np.abs(g.us+b2[0]*(g.mos-g.us)-g.D).mean()),"|| with a price",len(q),"mix %.3f learned %.3f market %.3f"%(e("us",q),e("mos",q),e("mk",q)),"| next to the market: mix x %.2f (t %.1f), learned x %.2f (t %.1f) -> %.3f"%(b[0],t[0],b[1],t[1],np.abs(q.mk+b[0]*(q.us-q.mk)+b[1]*(q.mos-q.mk)-q.D).mean()))
