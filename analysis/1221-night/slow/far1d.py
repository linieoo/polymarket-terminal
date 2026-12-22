"""far1.py for the daily Up/Down windows (noon to noon): price to beat = Binance's average over the minute before the start. far1d.py COIN"""
import sys, time; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, slowall as a, slowlib as s, fair, warnings; warnings.filterwarnings("ignore")
coin=sys.argv[1]; F=fair.Fair(a.SY[coin]); X=a.Spot(coin); M0=s.markets
def M1():
    M=M0(); k=(M.kind=="daily")&(M.coin==coin); M.loc[k,"t0"]=M.loc[k,"T"]-86400; t0=M.loc[k,"t0"].values.astype(int); M.loc[k,"lo"]=[X.x[max(x-60-X.s0,0):x-X.s0].mean() if 60<=x-X.s0<len(X.x) else np.nan for x in t0]; M.loc[k,"hi"]=np.inf; M=M[~k|M.lo.notna()]; return M
s.markets=M1
T0=s.trades; s.trades=lambda kind,c:(lambda T,M:T[T.market.isin(M.index)])(T0(kind,c),M1())
T=a.join("daily",coin,F,X,lag=1); T=T[T.left>=120]; T=T[["market","event","ts","yes","q","size","f","won","left","T","fee","ret","hret"]].reset_index(drop=True); T["event"]=T.market; T.to_pickle(f"far/daily-{coin}.pkl"); print(coin,len(T),T.market.nunique(),"price of Yes: ours less paid",(T.f-T.q)[T.yes].mean().round(3),"won",(T.won-T.f).mean().round(3))
