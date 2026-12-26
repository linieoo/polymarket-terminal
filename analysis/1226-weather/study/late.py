from base import *
# what the reports said when the late-day winners bought
T=pd.read_pickle("trades.pkl"); T["wallet"]=T.wallet.astype(str); R=pd.read_pickle("reports.pkl"); E={e["i"]:e for e in events()}
G={s:g.sort_values("t") for s,g in R.groupby("st")}; ts={s:g.t.values for s,g in G.items()}
def state(st,t0,t,unit,kind,delay=240):
    g=G.get(st); 
    if g is None: return None
    a=np.searchsorted(ts[st],t0); b=np.searchsorted(ts[st],t-delay,side="right"); 
    if b<=a: return None
    v=g.v.values[a:b]; tt=g.t.values[a:b]; x=value(v,unit); k=int(v.argmax() if kind=="high" else v.argmin()); return dict(ext=x[k],ext_raw=v[k]/10 if unit=="C" else v[k]*.18+32,at=(tt[k]-t0)/3600,last=x[-1],last_age=(t-tt[-1])/60,n=b-a)
if __name__=="__main__":
  for w in sys.argv[1:]:
      x=T[(T.wallet==w)].sort_values("ts"); x=x[(x.c>.03)&(x.c<.985)]; print("\n",w,len(x))
      for r in x.tail(60).iloc[::2].itertuples():
          e=E[r.ev]; s=state(CITY.get(r.city),r.t0,r.ts,r.unit,r.kind); lo,hi,_=e["b"][r.mk]
          if s: print(f"{r.date:%m-%d} {r.city:13s} {r.kind} h{r.h:5.1f} buys {'Yes' if r.bet else 'No '} {lo}-{hi}{r.unit} at {r.c:.2f} ${r.c*r.size:5.0f} {'WON' if r.won else 'lost'} | so far {s['ext']:.0f} ({s['ext_raw']:.1f}) at {s['at']:.1f} h, last report {s['last']:.0f} {s['last_age']:.0f} min ago")
