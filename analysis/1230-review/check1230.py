"""On the server in ~/polymarket-terminal, read only:  check1230.py [HOURS]     what the bots of 30 December have done, next to the ones they come from"""
import collections, json, os, subprocess, sys, time
from pathlib import Path
H = float(sys.argv[1]) if len(sys.argv) > 1 else 3; SINCE = (time.time() - H * 3600) * 1000; D = Path("data"); ny = lambda ms: time.strftime("%d %H:%M:%S", time.gmtime(ms / 1000 - 5 * 3600))
SETS = {"fast": "h3b h9 h10 h11".split(), "slow": "v36 v38".split(), "rewards": "r19 r20 r21".split(), "experts": "e12 e13".split()}
def tail(p, mb=120):
    size = os.path.getsize(p)
    with open(p, "rb") as fh:
        if size > mb * 1e6: fh.seek(size - int(mb * 1e6)); fh.readline()
        for l in fh:
            try: r = json.loads(l)
            except ValueError: continue
            if r.get("ts", 0) >= SINCE: yield r
run = max(p for p in (D / "paper").iterdir() if (p / "telemetry.jsonl").exists() and p.name[:8].isdigit()); print("fast run", run.name, "| last", H, "hours, New York time")
for svc, bots in SETS.items():
    p = run / "telemetry.jsonl" if svc == "fast" else D / f"paper-{svc}/telemetry.jsonl"; out, why, tot = collections.defaultdict(list), collections.defaultdict(collections.Counter), collections.defaultdict(lambda: [0, 0., 0., 0.]); last = {}
    for r in tail(p):
        b, t = r.get("bot_id"), r["type"]
        if b not in bots: continue
        if t == "order_link": out[b].append(f"{ny(r['ts'])} {str(r.get('window'))[-10:]} {r.get('side')} {r.get('outcome')} ${r.get('amount')} to {r.get('price')}: {r.get('status')} {r.get('shares') or r.get('error') or ''}")
        elif t in ("hold", "decision") and r.get("reason"): why[b][r["reason"]] += 1
        elif t == "fill":
            q = tot[b]; usd = r["price_u"] * r["size_u"] / 1e12; q[0 if r["side"] == "BUY" else 3] += 1 if r["side"] == "BUY" else usd; q[1] += usd * (r["side"] == "BUY")
            if svc != "fast": out[b].append(f"{ny(r['ts'])} {str(r.get('slug'))[:52]} {'Yes' if r['asset'] == (r.get('market_info') or {}).get('yes') else ''} {r['side']} {r['size_u'] / 1e6:.0f} at {r['price_u'] / 1e6:.3f}, fair {r.get('fair')}, edge {r.get('edge')}")
        elif t == "settlement": tot[b][2] += float(r.get("payout") or 0); out[b].append(f"{ny(r['ts'])} RESULT {str(r.get('slug') or r['asset'])[-24:]} {'won' if r.get('winner') else 'lost'} {r.get('payout')}")
        elif t == "open_value": last[b] = {k: v for k, v in r.items() if k in ("cash", "value", "cost", "orders", "markets", "earned", "rewards")}
    print(f"== {svc}")
    for b in bots:
        n, put, pay, sold = tot[b]; print(f"{b}: {n} buys ${put:.0f}, sold ${sold:.0f}, paid out ${pay:.0f}, now {last.get(b)}, reasons {dict(why[b].most_common(7))}")
        for x in (out[b] if len(out[b]) < 15 else out[b][:7] + ["  ..."] + out[b][-7:]): print("   ", x)
S = "/root/study"; py = sys.executable
for f, a in (("after.py", "h10,h11,v38,r21,e13"), ("flat.py", "2")): print(f"\n===== {f}"); print(subprocess.run([py, f"{S}/{f}", a], capture_output=True, text=True, timeout=300).stdout[:7000])
print("===== errors since then"); print(subprocess.run("for u in paper slow far rewards temps experts dashboard; do echo \"$u: $(journalctl -u polysim-$u --since '-%d min' -p warning --no-pager -q | wc -l) warnings, $(systemctl show -p NRestarts --value polysim-$u) restarts\"; done; grep -a -c Traceback data/*.log | grep -v ':0'" % int(H * 60), shell=True, capture_output=True, text=True).stdout)
