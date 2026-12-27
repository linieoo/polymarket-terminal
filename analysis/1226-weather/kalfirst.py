"""How the temperature bots are doing, on the server in ~/polymarket-terminal (read only):  kalfirst.py [HOURS] [how many buys to show]
Services and their load, warnings, what each bot has bought, sold and won, what they see right now, and whether the dashboard has them."""
import base64, collections, gzip, json, subprocess, sys, time, urllib.request
from pathlib import Path
H = float(sys.argv[1]) if len(sys.argv) > 1 else 24; SHOW = int(sys.argv[2]) if len(sys.argv) > 2 else 12; NOW = time.time()
sh = lambda c: subprocess.run(c, shell=True, capture_output=True, text=True).stdout.strip(); ny = lambda s: time.strftime("%d %b %H:%M", time.gmtime(s - 5 * 3600))
print("now", ny(NOW), "New York |", sh("uptime"), "| free", sh("free -m | awk '/Mem/{print $7}'"), "MB | disk", sh("df -h / | awk 'END{print $5}'"))
for name in ("kalshi", "temps"):
    s = f"polysim-{name}"; folder = Path(f"data/paper-{name}"); mem = sh(f"systemctl show -p MemoryCurrent --value {s}"); cpu = lambda: int(sh(f"systemctl show -p CPUUsageNSec --value {s}") or 0)
    a = cpu(); time.sleep(20); z = cpu()
    print(f"\n{s}: {sh(f'systemctl is-active {s}')} since {sh(f'systemctl show -p ActiveEnterTimestamp --value {s}')}, restarts {sh(f'systemctl show -p NRestarts --value {s}')}, "
          f"{int(mem) / 1e6 if mem.isdigit() else 0:.0f} MB, {(z - a) / 2e8:.1f} % of a core")
    log = Path(f"data/{name}.log").read_text().splitlines()[-4000:]; bad = [x for x in log if " WARNING " in x or " ERROR " in x or "Traceback" in x]
    print("  last status:", next((x[:330] for x in reversed(log) if " | " in x), "none yet")); print(f"  {len(bad)} warnings; the last ones:", *(x[:210] for x in bad[-4:]), sep="\n    ")
    c, buys = collections.defaultdict(collections.Counter), []
    with open(folder / "telemetry.jsonl") as fh:
        for line in fh:
            r = json.loads(line); b = r.get("bot_id")
            if r["type"] == "open_value": c[b]["value"] = r["value"]; c[b]["cost"] = r["cost"]; c[b]["cash"] = r["cash"]
            if r["ts"] / 1000 < NOW - H * 3600: continue
            if r["type"] == "missed": c[b]["missed"] += 1
            if r["type"] == "settlement": c[b]["over"] += 1; c[b]["won"] += float(r["payout"]) > r["cost"]; c[b]["gain"] += float(r["payout"]) - r["cost"]
            if r["type"] == "fill": c[b][r["side"]] += 1; c[b]["usd"] += r["size_u"] * r["price_u"] / 1e12 if r["side"] == "BUY" else 0; r["side"] == "BUY" and buys.append(r)
    for b, x in sorted(c.items(), key=lambda y: (y[0][0], int(y[0][1:]))):
        print(f"  {b:4s} {x['BUY']:3d} buys for ${x['usd']:.0f}, {x['SELL']} sold, {x['missed']} missed, {x['over']} over ({x['won']} won, ${x['gain']:+.0f}), cash {x['cash']:.0f}, holds {x['value']:.0f} (paid {x['cost']:.0f}), total {x['cash'] + x['value'] - 1000:+.0f}")
    for r in buys[-SHOW:]:
        m = r["market_info"]; print(f"    {ny(r['ts'] / 1000)} {r['bot_id']:4s} {'high' if m['high'] else 'low '} {m['city'][:13]:13s} {m['name']:16s} {'Yes' if r['asset'] == m['yes'] else 'No '} {r['size_u'] / 1e6:6.1f} at {r['price_u'] / 1e6:.3f}, "
                                    f"fair {r['fair']:.3f}, edge {r['edge']:.3f}, hour {r['local_h']:+.1f}, offered ${r['offered_usd']:.0f}, cheap for {r['cheap_min']:.0f} min")
    views = sorted(folder.glob("views-*.jsonl.gz"))
    if views:
        last = None
        try:
            for last in gzip.open(views[-1], "rt"): pass
        except EOFError: pass
        v = json.loads(last); seen = [x for x in v["views"] if x[2][0]]
        print(f"  views at {ny(v['ts'])}: {len(v['views'])} events, {len(seen)} with a forecast;", "; ".join(f"{x[0].replace('-temperature-in', '')[:32]} h {x[1]:+.0f} " + " / ".join(f"{y[0] * 1.8 + 32:.1f}+-{y[1] * 1.8:.1f} F" if y else "none" for y in x[2]) for x in seen[:: max(1, len(seen) // 6)]))
env = dict(x.replace("export ", "").strip().split("=", 1) for x in open("/root/.polysim-dash.env") if "=" in x and not x.startswith("#")); login = ":".join(env[k].strip("'\"") for k in ("POLYSIM_DASH_USER", "POLYSIM_DASH_PASS"))
d = json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8787/data", headers={"Authorization": "Basic " + base64.b64encode(login.encode()).decode()}), timeout=90)); B = {b["bot"]: b for b in d["bots"]}
print(f"\ndashboard: {len(d['running'])} running, {len(B)} in all, loading {d.get('loading')};", " ".join(f"{b}:{B[b].get('market')}/{B[b].get('total')}/{'text' if B[b].get('desc') else 'NO TEXT'}" for b in B if b[0] in "kw" and b[1:].isdigit()))
