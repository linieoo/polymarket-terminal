"""Slow crypto markets: what each market pays, trades joined with a fair price, results by day."""
import re, io, os, json, sys, datetime as dt
import numpy as np, pandas as pd, zstandard
sys.path[:0]=["/home/user/audit/slow","/home/user/audit/work"]
D="/home/user/audit/d/slow/"
def zread(p): return zstandard.ZstdDecompressor().stream_reader(open(p,"rb")).read().decode()
def money(s):
    out=[]
    for a,k in re.findall(r"\$\s?([\d,]*\.?\d+)\s?([kKmM]?)",s): out.append(float(a.replace(",",""))*{"":1,"k":1e3,"m":1e6}[k.lower()])
    return out
def ts(s): return dt.datetime.fromisoformat(s.replace("Z","+00:00")).timestamp()
def parse(r):
    """-> lo, hi (dollars; Yes if lo < S_T [<] hi for above/between), up (hit), t0, T"""
    q=r["question"] or ""; k=r["kind"]; m=money(q); T=ts(r["end"]); t0=ts(r["start"]) if r["start"] else np.nan; o=dict(lo=np.nan,hi=np.nan,up=np.nan,t0=t0,T=T); l=q.lower()
    if k=="above": o["lo"]=m[0] if m else np.nan; o["hi"]=np.inf
    elif k=="between":
        if "between" in l and len(m)>=2: o["lo"],o["hi"]=m[0],m[1]
        elif "less" in l or "below" in l or "under" in l: o["lo"],o["hi"]=0.,m[0]
        elif m: o["lo"],o["hi"]=m[0],np.inf
    elif k=="hit":
        if "volatility" in l or "market cap" in l or not m: return None
        o["lo"]=m[0]; o["up"]=0. if ("dip" in l or "fall" in l or "drop" in l) else 1.
    elif k in ("hourly","4h","daily"):
        s=re.search(r"-(\d{10})$",r["market"]); o["t0"]=float(s.group(1)) if s else np.nan
        if s and k=="daily": o["t0"]=T-86400
    return o
def markets(closed=True):
    if closed: R=[json.loads(x) for x in zread(D+"markets.jsonl.zst").splitlines() if x]
    else: R=json.load(open(D+"open.json"))
    rows=[]
    for r in R:
        if r["coin"] not in ("btc","eth"): continue
        try: p=parse(r)
        except Exception as e: continue
        if p is None: continue
        op=r.get("outcome_prices"); op=json.loads(op) if isinstance(op,str) else op; win=np.nan
        if op and len(op)==2: win={("1","0"):1.,("0","1"):0.}.get(tuple(str(float(x)).rstrip("0").rstrip(".") for x in op),np.nan)
        rows.append(dict(market=r["market"],event=r["event"],kind=r["kind"],coin=r["coin"],q=r["question"],vol=r.get("volume"),fee=(r.get("fee_schedule") or {}).get("rate"),win=win,closed=r.get("closed_time"),**p))
    return pd.DataFrame(rows).drop_duplicates("market").set_index("market")
def trades(kind,coin):
    d=pd.read_csv(io.StringIO(zread(D+f"trades-{kind}-{coin}.csv.zst"))); d["ts"]=pd.to_numeric(d.ts,errors="coerce")
    if len(d) and d.ts.max()>1e11: d["ts"]/=1e3
    return d.dropna(subset=["ts","price","size"])
if __name__=="__main__":
    M=markets(False); print(len(M)); print(M.groupby(["kind","coin"]).size()); print(M[M.kind.isin(["hit"])&(M.coin=="btc")][["q","lo","up","t0","T","fee"]].iloc[::12].to_string()); print(M[(M.kind=="between")&(M.coin=="btc")][["q","lo","hi"]].head(12).to_string()); print(M[M.kind.isin(["hourly","4h","daily"])][["q","t0","T"]].head(6).to_string()); print(M[M.kind=="above"][["q","lo"]].iloc[::20].to_string())
