"""The far-ahead rule on October's "hit" markets, which nothing was chosen on. far7.py COIN"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, slowall as a, fair, warnings; warnings.filterwarnings("ignore")
a.START="2026-09-30"; coin=sys.argv[1]; F=fair.Fair(a.SY[coin]); X=a.Spot(coin); T=a.join("hit",coin,F,X,lag=1); T=T[(T.left>=120)&(T.ts<pd.Timestamp("2026-10-31").timestamp())]
T=T[["market","event","ts","yes","q","size","f","won","left","T","fee","ret","hret"]].reset_index(drop=True); T.to_pickle(f"far/hitoct-{coin}.pkl"); print(coin,len(T),"trades",T.market.nunique(),"markets",pd.to_datetime(T.ts.min(),unit="s"),pd.to_datetime(T.ts.max(),unit="s"))
