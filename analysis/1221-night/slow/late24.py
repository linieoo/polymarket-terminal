"""Does the noon rule still pay 12 to 48 hours before noon with the sharper fair price?"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
import noonsim as n
B=pd.read_pickle("Bweek.pkl"); B["T"]=B["T"].astype(int); B["yes"]=B.yes.astype(bool); N=pd.read_pickle("B12h.pkl"); N["T"]=N["T"].astype(int); N["yes"]=N.yes.astype(bool)
n.A=pd.concat([B[B.left>720],N[N.left>=2]]).sort_values(["market","ts"],kind="stable").reset_index(drop=True)
P=n.trades(hi=2880); P["d"]=0.
for h in ("buy","bid"):
    for a,b in ((360,720),(720,960),(960,1200),(1200,1440),(1440,2880)): n.show(f"{h} {a/60:.0f}-{b/60:.0f} h",P[(P.how==h)&(P.left>=a)&(P.left<b)])
