"""does it matter how tight Kalshi's own book is, and how long its last change ago?  kalspread.py w a c half edge"""
import sys; A_=sys.argv; sys.argv=["x","high",*A_[1:5],"KLGA,KORD,KDAL","-17,13",A_[6]]; E0=float(A_[5]); exec(open("kalpnl.py").read().split('if __name__=="__main__":')[0])
F=fair(W_,A,C); L=bets(F,E0,-17,13); ix={(e,t):i for i,(e,t) in enumerate(zip(X.ev.values,X.t.values))}; j=np.array([ix[(e,t)] for e,t in zip(L.ev,L.t)]); L["ksp"]=X.ksp.values[j]; L["kage"]=X.kage.values[j]
print(PART_,A_[1:6],"usual sum of Kalshi's six spreads by hour:",X.groupby(np.floor(X.h/3)*3).ksp.median().round(2).to_dict())
for nm,b in (("ksp",[0,.08,.11,.15,.2,.3,.5,9]),("kage",[-1,1,3,10,30,200])):
    for k,x in L.groupby(pd.cut(L[nm],b),observed=True): line(x,f"{nm} {k}")
