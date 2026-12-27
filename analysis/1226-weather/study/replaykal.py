"""the bots that follow Kalshi, their real code on the recorded days: Polymarket's best offers (a look every ~2 minutes, sizes assumed), the reports when the public feed got them,
Kalshi's prices of the minute before.  replaykal.py OUTDIR [step s] [Kalshi late s] < data/kalshi.env"""
import sys; _a=sys.argv; sys.argv=["x"]
from replay import *
sys.argv=_a
from polysim.kalshi import SERIES, day_of
from polysim.temps import TempBot, TempPaper
import shlex, urllib.parse as up
DIR=RAW+"kalmin/"; SRC=RAW+"kalshi/"
class KWorld(World):
    def __init__(self,now,late=20,sizes=(150.,40.)):
        super().__init__(now,sizes); self.late=late; self.k={}; self.tk={}
        for ser in SERIES.values():
            H={}
            for l in gzip.open(SRC+f"events-{ser}.jsonl.gz","rt"): r=json.loads(l); H[r["e"]]=r
            for l in gzip.open(DIR+f"min-new-{ser}.jsonl.gz","rt"):
                r=json.loads(l); m={y["t"]:y for y in H[r["e"]]["m"]}; d=dt.date.fromisoformat(r["d"]); S=[]
                for j,t in enumerate(r["m"]):
                    y=m[t]; q=[x for x in r["q"] if x[1]==j]; self.tk[t]=(np.array([r["t0"]+60*x[0] for x in q]),[(x[2],x[3]) for x in q])
                    S.append(dict(ticker=t,event_ticker=r["e"],strike_type=y["k"],floor_strike=y["lo"],cap_strike=y["hi"],val=y["val"]))
                self.k[r["e"]]=(ser,r["t0"],dt.datetime(d.year,d.month,d.day,tzinfo=dt.timezone.utc).timestamp()+38*3600,S)
    def price(self,s,settled=False):
        t=s["ticker"]; T,Q=self.tk[t]; i=np.searchsorted(T,self.now-self.late,side="right")-1; b,a=Q[i] if i>=0 else (None,None)
        return {k:v for k,v in s.items() if k!="val"}|dict(yes_bid_dollars=f"{(b or 0)/100:.4f}",yes_ask_dollars=f"{(100 if a is None else a)/100:.4f}",expiration_value=s["val"] if settled else "")
    def get(self,url,body=None):
        if "kalshi" not in url: return super().get(url,body)
        q={k:v[0] for k,v in up.parse_qs(url.split("?")[1]).items()}
        if "tickers" in q: ok=set(q["tickers"].split(",")); return dict(markets=[self.price(s) for e,(ser,a,z,S) in self.k.items() if S[0]["ticker"] in ok or S[-1]["ticker"] in ok for s in S if s["ticker"] in ok])
        if q["status"]=="open": return dict(markets=[self.price(s) for e,(ser,a,z,S) in self.k.items() if ser==q["series_ticker"] and a<=self.now<z for s in S])
        return dict(markets=[self.price(s,True) for e,(ser,a,z,S) in self.k.items() if ser==q["series_ticker"] and z<=self.now for s in S])
def known(upto):
    """the differences known on the first morning"""
    return {s:{d:x for d,x in v.items() if d<upto} for s,v in json.load(open("/home/user/wx/out/kalshi.json")).items()}
if __name__=="__main__":
    out=temps.Path(sys.argv[1]); step=int(sys.argv[2]) if len(sys.argv)>2 else 120; late=int(sys.argv[3]) if len(sys.argv)>3 else 20; u=lambda *a:int(dt.datetime(*a,tzinfo=dt.timezone.utc).timestamp())
    text=" ".join(l for l in sys.stdin.read().splitlines() if not l.startswith("#")).replace("KALSHI_ARGS=","").replace('"',""); B=temps.read_args(shlex.split(text),"","",TempBot.make)[1]
    out.mkdir(parents=True); (out/"kalshi.json").write_text(json.dumps(known("2026-12-17"))); t0=time.time(); w=KWorld(u(2026,12,17,19),late)
    p,w,_=play(B,u(2026,12,17,19),u(2026,12,26,22),step=step,numbers={},keep=str(out),w=w); print(round(time.time()-t0),"s for",len(B),"bots")
    for b in p.bots.values(): print(b.bot_id,"cash",round(b.cash,1),"held",len(b.held),"cost of held",round(sum(x.cost for x in b.held.values()),1))
