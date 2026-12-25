"""Markets whose question names an earlier day than the listing's end: what did fills there cost, and how much do they pay?"""
import gzip, orjson, collections, time, re, calendar, numpy as np, pandas as pd
MON = {m: i + 1 for i, m in enumerate("january february march april may june july august september october november december".split())}
P = re.compile(r"\b(?:on|by|before|until|through)\s+(january|february|march|april|may|june|july|august|september|october|november|december)\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(\d{4}))?", re.I)
def said(q, end, now):
    """End of the last day the question names (New York), or None."""
    d = []
    for m in P.finditer(q):
        y = int(m[3]) if m[3] else time.gmtime(now).tm_year; t = calendar.timegm((y, MON[m[1].lower()], int(m[2]), 0, 0, 0)) + 29 * 3600
        if not m[3] and t < now - 180 * 86400: t = calendar.timegm((y + 1, MON[m[1].lower()], int(m[2]), 0, 0, 0)) + 29 * 3600
        d.append(t)
    return max(d) if d else None
if __name__ == "__main__":
    mids = collections.defaultdict(list); F = {}; PAY = collections.Counter(); info = {}
    for f in ("judge1225", "noon1225"):
        for l in gzip.open(f"/home/user/audit/d/{f}/rewards-middles.jsonl.gz", "rb"):
            r = orjson.loads(l)
            for c, m in r["m"].items(): mids[c].append((r["ts"], m))
        for l in gzip.open(f"/home/user/audit/d/{f}/rewards-telemetry.jsonl.gz", "rb"):
            if b'"fill"' not in l and b'"reward"' not in l: continue
            r = orjson.loads(l)
            if r["ts"] < 1797985200000: continue  # 23 Dec 00:20 UTC, all rules in
            if r["type"] == "fill": F[r["bot_id"], r["ts"], r["market"], r["trade_id"]] = r; info[r["slug"]] = r["market_info"]
            elif r["type"] == "reward":
                for s, u in (r.get("markets") or {}).items(): PAY[s, r["ts"], r["bot_id"]] = u
    R = []
    for r in F.values():
        m = r["market_info"]; v = mids.get(r["market"])
        if not v or r["source"] == "sold" or r["bot_id"] in ("r10", "r12"): continue
        ts = np.array([x[0] for x in v]); ms = [x[1] for x in v]; at = lambda t: ms[max(0, np.searchsorted(ts, t, "right") - 1)]; yes = r["asset"] == m["yes"]; p = r["price_u"] / 1e6; sg = (1 if r["side"] == "BUY" else -1); f = lambda x: 100 * sg * ((x if yes else 1 - x) - p)
        now = r["ts"] / 1000; q = m.get("question", ""); d = said(q, m.get("end"), now); R.append((r["bot_id"], r["slug"], m.get("event"), now, r["size_u"] / 1e6, f(at(r["ts"] + 1800_000)), f(ms[-1]), (m["end"] - now) / 3600 if m.get("end") else np.nan, (d - now) / 3600 if d else np.nan, q))
    R = pd.DataFrame(R, columns="bot slug event t n m30 mnow left said q".split()); R.to_pickle("dates.pkl")
    Y = collections.Counter()
    for (s, t, b), u in PAY.items():
        if b not in ("r10", "r12"): Y[s] += u
    def j(g):
        if not len(g): return "none"
        e = g.assign(x=g.m30 * g.n, y=g.mnow * g.n).groupby("event")[["x", "y", "n"]].sum(); w = e.n.sum(); a, b = e.x.sum() / w, e.y.sum() / w; sa, sb = (np.sqrt(((e[k] - m * e.n) ** 2).sum()) / w for k, m in (("x", a), ("y", b))); return f"{len(g):5d} fills {len(e):4d} events {w:7.0f} shares: after 30 min {a:+5.1f}c (+-{sa:.1f}), now {b:+5.1f}c (+-{sb:.1f}) = ${e.y.sum()/100:+.0f}"
    early = R.said.notna() & (R.said < R.left - 20)
    print("all", j(R)); print("question names an earlier day than the listing:", j(R[early])); print("   of these less than four days before the named day:", j(R[early & (R.said < 96)])); print("everything else", j(R[~(early & (R.said < 96))]))
    for a, b in ((0, 24), (24, 48), (48, 96), (96, 200)): print(f"      named day {a}-{b} h away:", j(R[early & (R.said >= a) & (R.said < b)]))
    g = R[early & (R.said < 96)]; print(g.assign(x=g.mnow * g.n / 100).groupby("slug").agg(usd=("x", "sum"), fills=("n", "size")).sort_values("usd").round(0).to_string())
    sl = set(g.slug); print("rewards paid by all bots in these markets while quoted (whole time):", round(sum(Y[s] for s in sl)), "of", round(sum(Y.values())))
