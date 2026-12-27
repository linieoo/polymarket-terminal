"""twinhist.py and pairmin.py from start to end against made-up answers"""
import sys,json,time,urllib.request,urllib.parse,io,runpy,gzip
time.sleep=lambda s:None; calls={}
P="/home/user/ad/analysis/1227-lead/twinhist.py"
def ts(s): import datetime as d; return int(d.datetime.fromisoformat(s).timestamp())
def pe(slug,title,s,e,L): return dict(slug=slug,title=title,startDate=s,endDate=e,volume=5000,description=f"This market resolves {title}",markets=[dict(question=title+" "+l,conditionId="0x"+slug[-6:]+str(i),clobTokenIds=json.dumps([f"{slug}{i}y",f"{slug}{i}n"]),outcomes='["Yes","No"]',outcomePrices='["1","0"]',volumeNum=900,groupItemTitle=l,closedTime=e.replace("T"," ").replace("Z","+00")) for i,l in enumerate(L)])
G={"rain":[pe("where-will-it-rain-on-december-8-2026","Where will it rain on December 8?","2026-12-07T12:09:00Z","2026-12-09T19:00:00Z",["Seattle, WA","Boston, MA"]),pe("where-will-it-rain-on-september-9","Where will it rain on September 9?","2026-09-08T12:09:00Z","2026-09-10T19:00:00Z",["Seattle, WA"]),pe("rain-in-spain","x","2026-09-08T12:09:00Z","2026-09-10T19:00:00Z",["a"])],
   "rotten-tomatoes":[pe("zero-ad-rotten-tomatoes-score-20261214","ZERO","2026-12-01T12:09:00Z","2026-12-14T15:00:00Z",["80+"])]}
def mk(e,i,n,o,c): return dict(ticker=f"{e}-{i}",event_ticker=e,yes_sub_title=n,result="yes",strike_type="structured",volume_fp="100.0",open_time=o,close_time=c,rules_primary=f"If it rains {e}",rules_secondary="NWS")
NEW={"KXRAIN":[mk("KXRAIN-26DEC08","SEA","Seattle","2026-12-07T12:00:00Z","2026-12-09T05:00:00Z"),mk("KXRAIN-26DEC08","BOS","Boston","2026-12-07T12:00:00Z","2026-12-09T05:00:00Z")]}; OLD={"KXRAIN":[mk("KXRAIN-26SEP09","SEA","Seattle","2026-09-08T12:00:00Z","2026-09-10T05:00:00Z")],"KXRT":[mk("KXRT-ZER","80","Above 80","2026-12-01T00:00:00Z","2026-12-14T15:00:00Z")]}
def cand(a,b,p): return [dict(end_period_ts=t,yes_bid={"close_dollars":"0.40"},yes_ask={"close_dollars":f"{.42+.01*(t//3600%3):.2f}"},price={"close_dollars":"0.41"},volume_fp="3") for t in range(a-a%(60*p)+60*p,b+1,60*p)]
def answer(url):
    u=urllib.parse.urlparse(url); q={k:v[0] for k,v in urllib.parse.parse_qs(u.query).items()}; p=u.path.replace("/trade-api/v2",""); calls[u.netloc+p.split("KX")[0]]=calls.get(u.netloc+p.split("KX")[0],0)+1
    if "gamma" in u.netloc: return G.get(q.get("tag_slug"),[]) if q.get("offset","0")=="0" else []
    if p=="/events": return {"events":[{"event_ticker":"KXRAIN-26DEC08","title":"Where will it rain on Dec 8, 2026?"}] if q["series_ticker"]=="KXRAIN" else [],"cursor":""}
    if p=="/markets": return {"markets":NEW.get(q["series_ticker"],[]),"cursor":""}
    if p=="/historical/markets": return {"markets":OLD.get(q["series_ticker"],[]),"cursor":""}
    if p.startswith("/events/"): return {"event":{"title":"ZERO · Rotten Tomatoes score" if 0 else "Zero A.D. · Rotten Tomatoes score"}}
    a,b,pr=(int(q.get(k,0)) for k in("start_ts","end_ts","period_interval"))
    if p.startswith("/historical/markets/"): assert (b-a)/60/pr<=4800; return {"candlesticks":cand(a,b,pr)}
    if p.startswith("/series/"):
        if "26DEC08" not in p: return {"market_tickers":[],"market_candlesticks":[]}
        assert (b-a)/60/pr*2<=4800; return {"market_tickers":["KXRAIN-26DEC08-SEA","KXRAIN-26DEC08-BOS"],"market_candlesticks":[cand(a,b,pr)]*2 if b>ts("2026-12-08T00:00:00+00:00") else [[],[]],"adjusted_end_ts":b}
    if p.endswith("/trades"): return {"data":[dict(timestamp=ts("2026-12-08T10:00:00+00:00"),token_id="where-will-it-rain-on-december-8-20260y",side="BUY",price=.5,size=10,proxy_wallet="0x123456789012")],"pagination":{"has_more":False}}
    raise SystemExit("unknown "+url)
class R(io.BytesIO):
    headers={}
    def __enter__(s): return s
    def __exit__(s,*a): pass
urllib.request.urlopen=lambda r,timeout=0: R(json.dumps(answer(r.full_url)).encode())
sys.argv=["twinhist.py","/tmp/th2","5"]; runpy.run_path(P,run_name="__main__"); print(calls)
for l in gzip.open("/tmp/th2/kalshi.jsonl.gz","rt"): z=json.loads(l); print(z["k"],len(z["m"]),z["m"][0],len(z["q"]),z["q"][:2],z["q"][-1:])
for l in gzip.open("/tmp/th2/poly.jsonl.gz","rt"): z=json.loads(l); print(z["slug"],[(len(p["h"]),p["tr"]) for p in z["p"]])
r=json.load(gzip.open("/tmp/th2/rules.json.gz","rt")); print({k:v for k,v in r["poly"].items() if v},{k:v for k,v in r["kalshi"].items() if v})
