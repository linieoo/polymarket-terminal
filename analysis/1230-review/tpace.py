"""Tweet markets: our forecast against the market's and the truth, twice a day."""
import gzip, json, re, numpy as np, time
M = [json.loads(l) for l in gzip.open("/home/user/r30/d/tele-tweets.jsonl.gz", "rt") if '"type":"marks"' in l]; S = {}
for l in gzip.open("/home/user/r30/d/tele-tweets.jsonl.gz", "rt"):
    if '"type":"settlement"' in l:
        d = json.loads(l); 
        if d["winner"]: S[d["slug"]] = 1
def mid(n): a = re.findall(r"\d+", n); return (int(a[0]) + int(a[1])) / 2 if len(a) > 1 else int(a[0]) * (1.0 if "+" in n else .9)
seen = {}
for d in M:
    for k, (cnt, bk) in d["markets"].items():
        if "december-2026" in k: continue
        w = int(d["ts"] / 1000 // (12 * 3600))
        if (k, w) in seen: continue
        f = np.array([b[1] for b in bk]); m = np.array([((b[2] or 0) + (b[3] if b[3] is not None else (b[2] or 0) + .02)) / 2 for b in bk]); x = np.array([mid(b[0]) for b in bk]); seen[k, w] = (d["ts"], cnt, (f * x).sum() / max(f.sum(), 1e-9), (m * x).sum() / max(m.sum(), 1e-9), d["counters"]["trump" if "trump" in k else "elon"]["a_day"], f.sum(), m.sum())
last = {}
for d in M:
    for k, (cnt, bk) in d["markets"].items(): last[k] = (d["ts"], cnt)
for k in sorted({k for k, _ in seen}):
    print("==", k, "last count seen", last[k][1], time.strftime("%d %H:%M", time.gmtime(last[k][0] / 1000 - 5 * 3600)), "| won:", [s[len(k) + 1:] for s in S if s.startswith(k)])
    print("   ", " | ".join(f"{time.strftime('%d %Hh', time.gmtime(v[0] / 1000 - 5 * 3600))}: {v[1]} so far, we {v[2]:.0f}, market {v[3]:.0f}, pace {v[4]:.0f}" for (q, w), v in sorted(seen.items()) if q == k))
