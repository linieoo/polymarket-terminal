"""all eleven Yes together under a dollar, or all bids together over a dollar? recorded books, every change"""
from base import *
import sim2
B=sim2.B; meta=pd.read_pickle("meta.pkl").set_index("ev"); out=[]
for ev,g in B.groupby("ev"):
    t=np.sort(g.t.unique()); b,a,ok=sim2.quotes(np.full(len(t),ev),t); full=ok.all(1); 
    if not full.any(): continue
    t,b,a=t[full],b[full],a[full]; sa,sb=a.sum(1),b.sum(1); fee=(.01*a*(1-a)).sum(1); feb=(.01*b*(1-b)).sum(1); t0=meta.t0.get(ev,np.nan); dur=np.append(np.diff(t),60)
    out.append((ev,meta.kind.get(ev),len(t),dur.sum(),dur[(sa+fee)<.995].sum(),dur[(sb-feb)>1.005].sum(),(1-sa-fee).max(),(sb-1-feb).max(),(t[(1-sa-fee).argmax()]-t0)/3600,(t[(sb-1-feb).argmax()]-t0)/3600))
D=pd.DataFrame(out,columns="ev kind n all_s cheap_s dear_s best_buy best_sell h_buy h_sell".split())
for k,g in D.groupby("kind"):
    print(k,len(g),"events | share of the time all Yes cost under $1 after fees: %.3f%%, all bids over $1: %.3f%%"%(100*g.cheap_s.sum()/g.all_s.sum(),100*g.dear_s.sum()/g.all_s.sum()),"| events with such a moment",(g.best_buy>.005).sum(),(g.best_sell>.005).sum(),"| size of the best moment, median",g.best_buy[g.best_buy>.005].median().round(3),g.best_sell[g.best_sell>.005].median().round(3)); print("   local hours of the best buy moments",np.histogram(g.h_buy[g.best_buy>.005],[-50,-36,-24,-12,0,6,12,18,24])[0],"sell",np.histogram(g.h_sell[g.best_sell>.005],[-50,-36,-24,-12,0,6,12,18,24])[0])
