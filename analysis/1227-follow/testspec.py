import sys,importlib.util,json,random,shutil,re
from pathlib import Path
out="/tmp/spec"; shutil.rmtree(out,ignore_errors=True); sys.argv=["x",out,"5000","5","2026-12-01"]
s=importlib.util.spec_from_file_location("specfetch","/home/user/ad/analysis/1227-follow/specfetch.py"); M=importlib.util.module_from_spec(s); s.loader.exec_module(M)
def ev(i,tags,v,d): return dict(id=str(i),slug=f"event-{i}",title=f"E {i}",tags=[{"slug":t} for t in tags],startDate="2026-12-01T00:00:00Z",endDate=d,volume=v,markets=[dict(groupItemTitle=f"m{j}",clobTokenIds=json.dumps([f"{i}{j}1",f"{i}{j}2"]),outcomes='["Yes","No"]',outcomePrices='["1","0"]' if j==0 else '["0","1"]',closedTime="2026-12-10 00:00:00+00",volumeNum=v/2,feesEnabled=True,feeSchedule={"rate":0.01}) for j in range(2)])
EV=[ev(1,["politics"],9000,"2026-12-05T10:00:00Z"),ev(2,["netflix","tv"],9000,"2026-12-05T11:00:00Z"),ev(3,["sports"],9000,"2026-12-05T11:00:00Z"),ev(4,["music"],500,"2026-12-05T11:00:00Z"),ev(5,["elections"],9e9,"2026-12-05T11:00:00Z"),ev(6,["music"],9000,"2026-12-26T11:00:00Z")]
random.seed(1); TR={str(i):[dict(asset=f"{i}{random.randint(0,1)}{random.randint(1,2)}",side=random.choice(["BUY","SELL"]),price=str(round(random.random(),3)),size=str(round(random.random()*100,2)),timestamp=1796000000-60*k,proxy_wallet=f"0x{random.randint(0,30):040x}") for k in range(2300 if i==2 else 40)] for i in (1,2,6)}
def get(url,**q):
    if "gamma" in url: return [e for e in EV if any(t["slug"]==q["tag_slug"] for t in e["tags"]) and q["end_date_min"]<=e["endDate"]<q["end_date_max"]] if q["offset"]==0 else []
    o=int(q.get("cursor") or 0); t=TR[q["event_id"]]; return {"data":t[o:o+1000],"pagination":{"has_more":o+1000<len(t),"next_cursor":str(o+1000)}}
M.get=get; M.main(); M.main()
import zstandard; txt=b"".join(zstandard.ZstdDecompressor().decompress(p.read_bytes(),max_output_size=1<<28)+b"\n" for p in sorted(Path(out).glob("trades-*"))).decode().split("\n"); print([x for x in txt if x.startswith("#")], txt[:4]); print(open(out+"/wallets.txt").read()[:60])
