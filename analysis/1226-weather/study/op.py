from base import *
from late import state, T, E
MODS,F=pickle.load(open("fc.pkl","rb"))
def fcd(st,d,lead,kind):
    f=F.get(st)
    if f is None: return None
    a,b=local_day(st,d); u0=int(dt.datetime.fromisoformat(f["t0"]).replace(tzinfo=dt.timezone.utc).timestamp())-f["off"]; i=(a-u0)//3600; x=f["A"][:,lead,i:i+24]
    return (np.nanmax(x,1) if kind=="high" else np.nanmin(x,1)) if 0<=i<f["n"]-24 else None
w,n=sys.argv[1],int(sys.argv[2]); x=T[(T.wallet==w)&(T.date<=dt.date(2026,12,16))].sort_values("ts"); x=x[(x.c>.03)&(x.c<.985)]
g=x.groupby(["ev","mk","bet"],sort=False).agg(ts=("ts","first"),h=("h","first"),c=("c","mean"),usd=("size",lambda s:0),k=("c","size"),won=("won","first"),city=("city","first"),date=("date","first"),kind=("kind","first"),unit=("unit","first"),t0=("t0","first")).reset_index()
for r in g.tail(n*3).iloc[::3].itertuples():
    e=E[r.ev]; s=state(CITY.get(r.city),r.t0,r.ts,r.unit,r.kind); lo,hi,_=e["b"][r.mk]; f=fcd(CITY.get(r.city),r.date,1,r.kind); f=None if f is None else np.round(f*1.8+32 if r.unit=="F" else f,1)
    print(f"{r.date:%m-%d} {str(r.city)[:12]:12s} {r.kind} h{r.h:5.1f} {'Yes' if r.bet else 'No '} {lo}-{hi}{r.unit} at {r.c:.2f} x{r.k} {'WON ' if r.won else 'lost'} | "+(f"so far {s['ext']:.0f} ({s['ext_raw']:.1f}) at {s['at']:.1f}h, now {s['last']:.0f}" if s else "before the day")+f" | models {dict(zip(['best','gfs','ecm','icon','gem','jma'],f)) if f is not None else ''} winner {e['b'][e['w']][:2] if e['w'] is not None else ''}")
