"""Writes src/polysim/leadtab.py: volatility weights with 5 and 15 minutes in them, and the chance that the leader of an hourly window wins (lead1.py), for the pure-Python version (minutes.py)."""
import sys; sys.path.insert(0,'/home/user/audit/hr'); import numpy as np, pickle, textwrap, lead1, mid4; from scipy.stats import t as TD; from scipy.optimize import minimize
Z=np.arange(0,6.01,.1); Z8=np.arange(0,8.01,.1); MOVE=(10,20,30,45,60,90,120,180); LEFT=(4,7,10,15,20,30,40,50); o=['"""Tables for minutes.LeadFair, fitted on minute candles Jan 2025 - Oct 2026 (Binance spot). Made by mklead.py; do not edit.\n\nb: weights of the log volatilities per horizon (constant first), eps: added to them before the log; win: chance that the leader\nof an hourly window wins, by minutes left (LEFT) and distance in forecast standard deviations (steps of STEP); move: chance\nof a move beyond z of them, in one direction, over MOVE minutes.\n"""\n',
 f"WINDOWS = {lead1.W3}\nHORIZONS = {lead1.HS}\nLEFT = {list(LEFT)}\nMOVE = {list(MOVE)}\nSTEP = 0.1\n"]
t="LEAD = {\n"
for c,s in (("btc","BTCUSDT"),("eth","ETHUSDT"),("sol","SOLUSDT"),("xrp","XRPUSDT")):
    d=pickle.load(open(f"lead-{s}.pkl","rb")); rows=lambda M,nd:"[\n"+"".join("        ["+", ".join(repr(round(float(x),nd)) for x in r)+"],\n" for r in M)+"    ]"; W=[]
    for l in LEFT:
        a,nu=d["par"][(60,l)]; W.append(TD.cdf(Z*a,nu))
    Q=mid4.lead(c); F=Q.F; V=[]
    for l in MOVE:
        i=np.arange(43300,F.cut-l,7); y=(F.lp[i+l]-F.lp[i])/np.sqrt(Q.var(i,np.full(len(i),float(l)))); r=minimize(lambda p:-np.mean(TD.logpdf(y*np.exp(p[0]),np.exp(p[1]))+p[0]),[.2,1.6],method="Nelder-Mead"); V.append(TD.sf(Z8*np.exp(r.x[0]),np.exp(r.x[1])))
    t+=f'    "{c}": {{\n    "eps": {d["eps"]:.6g},\n    "b": {rows(d["b"],5)},\n    "win": {rows(W,5)},\n    "move": {rows(V,5)},\n    }},\n'
w=lambda s:"\n".join(textwrap.fill(l,120,subsequent_indent="         ",break_long_words=False) if len(l)>120 else l for l in s.split("\n"))
open("/home/user/polymarket-terminal/src/polysim/leadtab.py","w").write("\n".join(o)+"\n"+w(t+"}\n"))
