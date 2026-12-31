"""Every trade of every bot in one table.  python load.py FOLDER -> pos.pkl (one row per bot and share kind), buys.pkl (one row per buy)
FOLDER holds rows-*.jsonl.gz (the dashboard's copies), orders-*.csv.zst, tele-*.json (batch2.py)."""
import collections, gzip, io, json, sys, glob, os, re
import numpy as np, orjson, pandas as pd, zstandard
F = sys.argv[1]; OUT = sys.argv[2] if len(sys.argv) > 2 else "."
def rows(f):
    for l in gzip.open(f, "rb"):
        try: r = orjson.loads(l)
        except ValueError: continue
        if r.get("type"): yield r
def csv(f): return pd.read_csv(io.BytesIO(zstandard.ZstdDecompressor().stream_reader(open(f, "rb")).read()), dtype={"order_id": str, "did": str})
def book(svc, it, win=None):
    """fills and settlements -> positions; win: order_id -> (window, outcome, z, p_up, reason ...)"""
    pos, buys, runs, ov = {}, [], {}, collections.defaultdict(list); marks = {}
    for r in it:
        t, b = r["type"], r.get("bot_id")
        if t == "bot_run": runs[b] = r; continue
        if t == "open_value": ov[b].append((r["ts"], r["cash"], r["value"], r.get("cost"))); continue
        if t == "mark": marks[b, r["trade_id"]] = r["worth"]; continue
        if t == "fill":
            k = b, r["asset"]; p = pos.get(k)
            m = r.get("market_info") or {}
            if p is None:
                p = pos[k] = dict(svc=svc, bot=b, asset=r["asset"], slug=m.get("slug") or r.get("slug"), kind=m.get("kind"), coin=m.get("coin"), lo=m.get("lo"), hi=m.get("hi"), end=m.get("end"), event=m.get("event"),
                    yes=(r["asset"] == m.get("yes")) if m else None, t0=r["ts"], n=0, sh=0., cost=0., fee=0., sold=0., got=0., ns=0, pay=0., t1=None, how=None, maker=0, win=None, tend=None)
            px, sh, fee = r["price_u"] / 1e6, r["size_u"] / 1e6, float(r["fee"] or 0)
            if r["side"] == "BUY":
                p["n"] += 1; p["sh"] += sh; p["cost"] += px * sh; p["fee"] += fee; p["maker"] += r["liquidity"] == "maker"
                o = (win or {}).get(r["order_id"], {})
                buys.append(dict(svc=svc, bot=b, asset=r["asset"], tid=r["trade_id"], ts=r["ts"], px=px, sh=sh, fee=fee, liq=r["liquidity"], fair=r.get("fair", o.get("fair")), edge=r.get("edge"), limit=r.get("limit", o.get("limit")), left_h=r.get("left_h"), spot=r.get("spot"), src=r.get("source"),
                    slug=p["slug"] or o.get("window"), up=o.get("outcome"), z=o.get("z"), reason=o.get("reason"), book_age=o.get("book_age"), cheap=r.get("cheap_min"), offered=r.get("offered_usd")))
                if p["slug"] is None and o: p["slug"], p["yes"] = o["window"], o["outcome"] == "Up"
            else: p["ns"] += 1; p["sold"] += sh; p["got"] += px * sh - fee; p["t1"] = r["ts"]; p["sfee"] = p.get("sfee", 0) + fee
        elif t == "settlement":
            p = pos.get((b, r["asset"]))
            if p: p["pay"] += float(r["payout"] or 0); p["win"] = bool(r["winner"]); p["tend"] = r["ts"]
    for x in buys: x["later"] = marks.get((x["bot"], x["tid"]))
    return list(pos.values()), buys, runs, ov
if __name__ == "__main__":
    P, B, R, O = [], [], {}, {}
    for f in sorted(glob.glob(f"{F}/rows-*.jsonl.gz")):
        s = os.path.basename(f)[5:-9]
        if s[:4] == "2026":
            win = {}
            g = f"{F}/orders-{s}.csv.zst"
            if os.path.exists(g):
                o = csv(g); o = o[o.order_id.notna()]
                for i in o.itertuples(): win[i.order_id] = dict(window=i.window, outcome=i.outcome, z=i.z, fair=i.p_up if i.outcome == "Up" else 1 - i.p_up if i.p_up == i.p_up else None, limit=i.limit, reason=i.reason, book_age=i.book_age_ms)
            p, b, r, _ = book("fast", rows(f), win)
            for x in p: x["run"] = s
            for x in b: x["run"] = s
            R[s] = r
        else:
            p, b, r, ov = book(s, rows(f)); R[s] = r; O[s] = ov
        P += p; B += b; print(s, len(p), "positions", len(b), "buys", flush=True)
    P = pd.DataFrame(P); P["pnl"] = P.got + P.pay - P.cost - P.fee; P["left"] = P.sh - P.sold; P["open"] = P.win.isna() & (P.left > .01)
    pd.to_pickle(P, f"{OUT}/pos.pkl"); pd.to_pickle(pd.DataFrame(B), f"{OUT}/buys.pkl"); pd.to_pickle((R, O), f"{OUT}/runs.pkl"); print(len(P), "positions,", len(B), "buys")
