"""Writes src/polysim/leadtab.py: volatility weights with 5 and 15 minutes in them, and the chance that the leader of an hourly window wins (lead1.py), for the pure-Python version (minutes.py)."""
import sys; sys.path[:0]=['/home/user/audit/slow','/home/user/audit/hr']; import numpy as np, pickle, textwrap, lead1, mid4; from scipy.stats import t as TD; from scipy.optimize import minimize
Z=np.arange(0,6.01,.1); Z8=np.arange(0,8.01,.1); MOVE=(10,20,30,45,60,90,120,180,270,400,560,720); FAR=[270,400,600,760]; LEFT=(4,7,10,15,20,30,40,50); o=['"""Tables for minutes.LeadFair, fitted on minute candles Jan 2025 - Oct 2026 (Binance spot). Made by mklead.py; do not edit.\n\nb: weights of the log volatilities per horizon (constant first), eps: added to them before the log; win: chance that the leader\nof an hourly window wins, by minutes left (LEFT) and distance in forecast standard deviations (steps of STEP); move: chance\nof a move beyond z of them, in one direction, over MOVE minutes.\n"""\n',
 f"WINDOWS = {lead1.W3}\nHORIZONS = {lead1.HS+FAR}\nLEFT = {list(LEFT)}\nMOVE = {list(MOVE)}\nSTEP = 0.1\n"]
t="LEAD = {\n"
for c,s in (("btc","BTCUSDT"),("eth","ETHUSDT"),("sol","SOLUSDT"),("xrp","XRPUSDT")):
    d=pickle.load(open(f"lead-{s}.pkl","rb")); rows=lambda M,nd:"[\n"+"".join("        ["+", ".join(repr(round(float(x),nd)) for x in r)+"],\n" for r in M)+"    ]"; W=[]
    for l in LEFT:
        a,nu=d["par"][(60,l)]; W.append(TD.cdf(Z*a,nu))
    Q=mid4.lead(c); F=Q.F; V=[]; r2=np.r_[0,np.cumsum(np.diff(F.lp)**2)]; b=[list(x) for x in d["b"]]
    for h in FAR:
        i=np.arange(43300,F.cut-h,7); sv=F.cse[i+h]-F.cse[i]; A=np.c_[np.ones(len(i)),Q.L[i]]; g=np.linalg.lstsq(A,np.log((r2[i+h]-r2[i])/sv+Q.eps),rcond=None)[0]; g[0]+=np.log(np.mean((F.lp[i+h]-F.lp[i])**2/sv/np.exp(A@g))); b.append(list(g))
    HS=lead1.HS+FAR; B=np.array(b)
    def var(i,h):
        L=Q.L[i]; q=np.interp(np.log(h),np.log(HS),np.arange(len(HS))); a=int(q); w=q-a; e=min(a+1,len(HS)-1); lv=lambda k:B[k,0]+L@B[k,1:]; return np.exp(lv(a)*(1-w)+lv(e)*w)*(F.cse[i+h]-F.cse[i])
    for l in MOVE:
        i=np.arange(43300,F.cut-l,7); y=(F.lp[i+l]-F.lp[i])/np.sqrt(var(i,l)); r=minimize(lambda p:-np.mean(TD.logpdf(y*np.exp(p[0]),np.exp(p[1]))+p[0]),[.2,1.6],method="Nelder-Mead"); V.append(TD.sf(Z8*np.exp(r.x[0]),np.exp(r.x[1])))
    t+=f'    "{c}": {{\n    "eps": {d["eps"]:.6g},\n    "b": {rows(B,5)},\n    "win": {rows(W,5)},\n    "move": {rows(V,5)},\n    }},\n'
w=lambda s:"\n".join(textwrap.fill(l,120,subsequent_indent="         ",break_long_words=False) if len(l)>120 else l for l in s.split("\n"))
open("/home/user/polymarket-terminal/src/polysim/leadtab.py","w").write("\n".join(o)+"\n"+w(t+"}\n"))
