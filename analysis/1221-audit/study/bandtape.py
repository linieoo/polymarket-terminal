"""The banded safe rule on the tapes: exact delay, real depth, optional exit when the leader has changed. The dearer the share, the surer it has to be."""
import sys, time, numba as nb, numpy as np, pandas as pd
import fair01
from mkr import loadw, order_ok, per
@nb.njit(cache=True)
def play(recv, ts, kd, px, sz, tg, z, left, bl, bh, bz, a0, b0, d, usd, exitz, agree, maxage, wait, hold, stop, swait):
    """one buy per window; returns [t, side, seen ask, limit, paid, shares, z, left, sold at, sold shares, left at exit, book age]"""
    out = np.zeros(12); n = len(recv)
    B = np.zeros(1001, np.int64); A = np.zeros(1001, np.int64); VB = np.zeros(1001, np.int64); VA = np.zeros(1001, np.int64)
    i = 0; j = 0; bb = 0; ba = 1000; have = 0.0; s = 0; got = 0; sold = 0.0; cash = 0.0; tries = 0; last = -10**15; since = -1; low = -1; M = len(bl); okd = np.full((2, M), -1, np.int64)
    for g in range(len(tg)):
        t = tg[g]
        while j < n and recv[j] <= t:
            k = kd[j]; q = px[j]
            if k == 4: VB[:] = 0; VA[:] = 0; bb = 0; ba = 1000
            elif k == 0:
                VB[q] = sz[j]
                if sz[j] > 0 and q > bb: bb = q
                elif sz[j] == 0 and q == bb:
                    while bb > 0 and VB[bb] == 0: bb -= 1
            elif k == 1:
                VA[q] = sz[j]
                if sz[j] > 0 and q < ba: ba = q
                elif sz[j] == 0 and q == ba:
                    while ba < 1000 and VA[ba] == 0: ba += 1
            j += 1
        if np.isnan(z[g]) or j == 0: continue
        for m in range(M):   # since when each side has been sure enough for each band
            for e in range(2):
                if (z[g] if e == 0 else -z[g]) >= bz[m]:
                    if okd[e, m] < 0: okd[e, m] = t
                else: okd[e, m] = -1
        age = t - ts[j - 1]
        if have == 0 and not (got and exitz <= -90) and sold == 0:
            if left[g] < a0 or left[g] > b0 or not agree[g] or age > maxage or t - last < 1000 or tries >= 5: continue
            s = 0 if z[g] > 0 else 1
            if (s == 0 and ba >= 1000) or (s == 1 and bb <= 0): continue
            a = ba / 1000.0 if s == 0 else 1 - bb / 1000.0; az = abs(z[g]); ok = False; L = 0.0
            for m in range(len(bl)):
                if az >= bz[m] and t - okd[s, m] >= hold:
                    if a > bl[m] + 1e-9 and a <= bh[m] + 1e-9: ok = True
                    if bh[m] > L: L = bh[m]
            if not ok: continue
            last = t; tries += 1; te = t + d
            while i < n and ts[i] <= te:
                k = kd[i]
                if k == 4: B[:] = 0; A[:] = 0
                elif k == 0: B[px[i]] = sz[i]
                elif k == 1: A[px[i]] = sz[i]
                i += 1
            m_ = usd; sh = 0.0
            for r in range(1, 1000):
                if r / 1000.0 > L + 1e-9: break
                q = A[r] if s == 0 else B[1000 - r]
                if q <= 0: continue
                x = min(m_, q / 100.0 * r / 1000.0); sh += x / (r / 1000.0); m_ -= x
                if m_ <= 1e-9: break
            if sh > 0:
                have = sh; got = 1; out[0] = t; out[1] = s; out[2] = a; out[3] = L; out[4] = (usd - m_) / sh; out[5] = sh; out[6] = az; out[7] = left[g]; out[11] = age
        elif have >= 5 and exitz > -90 and left[g] > 2 and age <= maxage:
            zz = z[g] if s == 0 else -z[g]
            bid0 = bb / 1000.0 if s == 0 else 1 - ba / 1000.0
            if zz >= exitz: since = -1
            elif since < 0: since = t
            if bid0 > stop: low = -1
            elif low < 0: low = t
            if ((since >= 0 and t - since >= wait) or (low >= 0 and t - low >= swait)) and t - last > 300:
                last = t; bid = bb / 1000.0 if s == 0 else 1 - ba / 1000.0; te = t + d
                if bid <= 0: continue
                while i < n and ts[i] <= te:
                    k = kd[i]
                    if k == 4: B[:] = 0; A[:] = 0
                    elif k == 0: B[px[i]] = sz[i]
                    elif k == 1: A[px[i]] = sz[i]
                    i += 1
                for r in range(999, 0, -1):
                    if r / 1000.0 < max(.001, .7 * bid) - 1e-9: break
                    q = B[r] if s == 0 else A[1000 - r]
                    if q <= 0: continue
                    x = min(have, q / 100.0); have -= x; sold += x; cash += x * (r / 1000.0 - .05 * r / 1000.0 * (1 - r / 1000.0)); out[10] = left[g]
                    if have <= 1e-9: break
    out[8] = cash; out[9] = sold
    return out
def run(W, bands, a=20, b=120, d=145, usd=50., exitz=-99., maxage=2000, wait=0, hold=0, stop=-1., swait=0):
    bl,bh,bz=(np.array(v,float) for v in zip(*bands)); rows=[]
    for s,(recv,ts,kd,px,sz) in W.items():
        o=fair01.fair(s,s+5,s+298)
        if o is None or recv[0]>(s+5)*1000 or recv[-1]<(s+290)*1000: continue
        tg,p,z,sd,lead=o; left=s+300-tg/1000; K=fair01.O5.k[s]; ag=(lead>K)==(z>0)
        r=play(recv.astype(np.int64),order_ok(ts).astype(np.int64),kd.astype(np.int64),px.astype(np.int64),sz.astype(np.int64),tg,z,left,bl,bh,bz,float(a),float(b),d,usd,exitz,ag,maxage,wait,hold,float(stop),swait)
        if r[5]>0: rows.append((s,)+tuple(r)+(float(fair01.O5.final[s]>=K),))
    X=pd.DataFrame(rows,columns=["start","ts","side","ask","lim","px","sh","z","left","cash","sold","xleft","age","up"])
    X["won"]=np.where(X.side==0,X.up,1-X.up); X["cost"]=X.px*X.sh+.05*X.px*(1-X.px)*X.sh; X["pnl"]=X.won*(X.sh-X.sold)+X.cash-X.cost; X["per"]=[per(s) for s in X.start]
    return X
def summ(X,nm,nw):
    s=f"{nm:44s} {len(X)}/{nw}w lost {int((X.pnl<-.01).sum())} sold {int((X.sold>0).sum())} seen {X.ask.mean():.4f} paid {X.px.mean():.4f} $/buy {X.cost.mean():.0f} pnl {X.pnl.sum():+.1f} = {100*X.pnl.sum()/max(1,X.cost.sum()):+.2f}% per hour {X.pnl.sum()/(nw/12):+.2f}"
    for p in ("P0","P1","P2"):
        k=X.per==p
        if k.any(): s+=f" | {p} {k.sum()}w {int((X.pnl[k]<-.01).sum())}L {100*X.pnl[k].sum()/X.cost[k].sum():+.2f}%"
    print(s,flush=True)
G1=((.8999,.99,2.),); BANDS=((.7999,.95,1.5),(.95,.98,1.75),(.98,.99,2.))
if __name__=="__main__":
    t0=time.time(); W=loadw(); nw=sum(1 for s in W if W[s][0][-1]>=(s+290)*1000)
    for nm,bd,a,b in (("g1 z2 .90-.99 20-120s",G1,20,120),("bands 20-120s",BANDS,20,120),("bands 10-240s",BANDS,10,240),("z1.75 .90-.98 20-240s",((.8999,.98,1.75),),20,240)):
        for ex in (-99.,-.5):
            summ(run(W,bd,a,b,exitz=ex),nm+(" exit" if ex>-90 else ""),nw)
    for usd in (250.,1000.): summ(run(W,BANDS,20,120,usd=usd,exitz=-.5),f"bands 20-120s exit ${usd:.0f}",nw)
    print(round(time.time()-t0,1),"s")
