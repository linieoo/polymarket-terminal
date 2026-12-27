"""How the q bots are doing, on the server in ~/polymarket-terminal (read only):   twinfirst.py [HOURS] [how many buys to show]"""
import base64, collections, gzip, json, subprocess, sys, time, urllib.request
from pathlib import Path
H = float(sys.argv[1]) if len(sys.argv) > 1 else 24; SHOW = int(sys.argv[2]) if len(sys.argv) > 2 else 12; NOW = time.time(); F = Path("data/paper-twins")
sh = lambda c: subprocess.run(c, shell=True, capture_output=True, text=True).stdout.strip(); ny = lambda s: time.strftime("%d %b %H:%M", time.gmtime(s - 5 * 3600)); s = "polysim-twins"
cpu = lambda: int(sh(f"systemctl show -p CPUUsageNSec --value {s}") or 0); a = cpu(); time.sleep(20); z = cpu(); mem = sh(f"systemctl show -p MemoryCurrent --value {s}")
print("now", ny(NOW), "New York |", sh("uptime"), "| free", sh("free -m | awk '/Mem/{print $7}'"), "MB | disk", sh("df -h / | awk 'END{print $5}'"))
print(f"{s}: {sh(f'systemctl is-active {s}')} since {sh(f'systemctl show -p ActiveEnterTimestamp --value {s}')}, restarts {sh(f'systemctl show -p NRestarts --value {s}')}, {int(mem) / 1e6 if mem.isdigit() else 0:.0f} MB, {(z - a) / 2e8:.1f} % of a core")
log = Path("data/twins.log").read_text().splitlines()[-4000:]; bad = [x for x in log if " WARNING " in x or " ERROR " in x or "Traceback" in x]
print("last status:", next((x[:700] for x in reversed(log) if " | " in x), "none yet")); print(f"{len(bad)} warnings; the last ones:", *(x[:230] for x in bad[-5:]), sep="\n    ")
c, k, buys, bid = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter), [], {}
for line in open(F / "telemetry.jsonl"):
    r = json.loads(line); b = r.get("bot_id")
    if r["type"] == "open_value": c[b].update({}); c[b]["value"], c[b]["cost"], c[b]["cash"] = r["value"], r["cost"], r["cash"]
    if r["type"] == "fill": bid[r["asset"]] = r["market_info"]["kind"]
    if r["ts"] / 1000 < NOW - H * 3600: continue
    if r["type"] == "missed": c[b]["missed"] += 1
    if r["type"] == "settlement":
        g = float(r["payout"]) - r["cost"]; c[b]["over"] += 1; c[b]["won"] += g > 0; c[b]["gain"] += g; x = k[bid.get(r["asset"], "?")]; x["over"] += 1; x["won"] += g > 0; x["gain"] += g; x["paid"] += r["cost"]
    if r["type"] == "fill": c[b][r["side"]] += 1; c[b]["usd"] += r["size_u"] * r["price_u"] / 1e12 if r["side"] == "BUY" else 0; r["side"] == "BUY" and buys.append(r)
for b, x in sorted(c.items()): print(f"  {b:3s} {x['BUY']:3d} buys for ${x['usd']:.0f}, {x['SELL']} sold, {x['missed']} missed, {x['over']} over ({x['won']} won, ${x['gain']:+.0f}), cash {x['cash']:.0f}, holds {x['value']:.0f} (paid {x['cost']:.0f}), total {x['cash'] + x['value'] - 1000:+.0f}")
for g, x in k.items(): print(f"  results in {g}: {x['over']} sides over, {x['won']} won, ${x['gain']:+.0f} on ${x['paid']:.0f}")
for r in buys[-SHOW:]:
    m = r["market_info"]; print(f"    {ny(r['ts'] / 1000)} {r['bot_id']:3s} {m['kind']:5s} {m['event'][-34:]:34s} {m['name'][:18]:18s} {'Yes' if r['asset'] == m['yes'] else 'No '} {r['size_u'] / 1e6:6.1f} at {r['price_u'] / 1e6:.3f}, fair {r['fair']:.3f}, edge {r['edge']:.3f}, {r['left_h']:.0f} h left, offered ${r['offered_usd']:.0f}")
v = sorted(F.glob("views-*.jsonl.gz"))
if v:
    last = None
    try:
        for last in gzip.open(v[-1], "rt"): pass
    except EOFError: pass
    x = json.loads(last); print(f"views at {ny(x['ts'])}: {len(x['views'])} questions with a price on Kalshi, {sum(1 for e in x['views'] for y in e[1] if y[1])} ranges; files", round(sum(f.stat().st_size for f in v) / 1e6, 1), "MB")
env = dict(x.replace("export ", "").strip().split("=", 1) for x in open("/root/.polysim-dash.env") if "=" in x and not x.startswith("#")); login = ":".join(env[k].strip("'\"") for k in ("POLYSIM_DASH_USER", "POLYSIM_DASH_PASS"))
d = json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8787/data", headers={"Authorization": "Basic " + base64.b64encode(login.encode()).decode()}), timeout=90)); B = {b["bot"]: b for b in d["bots"]}
print(f"dashboard: {len(d['running'])} running, {len(B)} in all, loading {d.get('loading')};", " ".join(f"{b}:{B[b].get('market')}/{B[b].get('total')}/{'text' if B[b].get('desc') else 'NO TEXT'}" for b in B if b[0] == "q" and b[1:].isdigit()))
