"""Which bots have gone quiet, and why? On the server, in ~/polymarket-terminal (read only):  flat.py [HOURS]
Per service: fills, rewards and total by the hour, the last fill of every bot, warnings in the logs, restarts, what the dashboard draws last."""
import base64, collections, json, os, re, subprocess, sys, time, urllib.request
H = float(sys.argv[1]) if len(sys.argv) > 1 else 10; NOW = time.time(); T0 = (int(NOW // 3600) - H + 1) * 3600
sh = lambda c: subprocess.run(c, shell=True, capture_output=True, text=True).stdout.strip()
ny = lambda s: time.strftime("%H:%M", time.gmtime(s - 5 * 3600))
print("now", ny(NOW), "New York |", sh("uptime"), "| free", sh("free -m | awk '/Mem/{print $7}'"), "MB | disk", sh("df -h / | awk 'END{print $5}'"))
for s in "paper slow far rewards tweets dashboard record prices".split():
    print(f"  polysim-{s}: {sh(f'systemctl is-active polysim-{s}')} since {sh(f'systemctl show -p ActiveEnterTimestamp --value polysim-{s}')}, restarts {sh(f'systemctl show -p NRestarts --value polysim-{s}')}, {sh(f'ps -o %cpu=,rss=,time= -C polysim-{s}')}")
def tail(path, since):
    """Rows since then, read from the end of the file."""
    size = os.path.getsize(path); n = 30_000_000
    with open(path, "rb") as fh:
        while True:
            fh.seek(max(0, size - n))
            if size > n: fh.readline()
            at = fh.tell(); first = None
            for line in fh:
                try: first = json.loads(line).get("ts"); break
                except ValueError: continue
            if size <= n or first is None or first / 1000 < since or n > 400_000_000: fh.seek(at); break
            n *= 2
        for line in fh:
            try: r = json.loads(line)
            except ValueError: continue
            if r.get("ts", 0) / 1000 >= since: yield r
hrs = [T0 + 3600 * i for i in range(int(H))]
for name in ("rewards", "slow", "far", "tweets"):
    f = f"data/paper-{name}/telemetry.jsonl"
    if not os.path.exists(f): print(name, "no file"); continue
    n = collections.Counter(); fills = collections.Counter(); usd = collections.Counter(); val = {}; last = {}; end = 0; bots = set(); cash = {}; q = {}; run = set()
    for r in tail(f, T0):
        t, b, y = r["ts"] / 1000, r.get("bot_id"), r["type"]; h = int((t - T0) // 3600); n[y] += 1; end = max(end, t)
        if b: bots.add(b)
        if y == "bot_run": run.add(b)
        if y == "fill": fills[b, h] += 1; last[b] = t
        if y == "reward": usd[b, h] += r["usd"]
        if y == "open_value": val[b, h] = r["cash"] + r["value"]; cash[b] = (r["cash"], r["value"], r.get("pays_a_day"), r.get("not_booked"))
        if y == "quoting": q[b] = (len(r["markets"]), sum(1 for x in r["markets"].values() if x[0] or x[1]), t)
    print(f"\n{name.upper()}: last row {ny(end)}, {os.path.getsize(f)/1e6:.0f} MB, rows {dict(n)}")
    print("hour from (NY)      " + "".join(f"{ny(h):>9s}" for h in hrs))
    act = sorted(bots, key=lambda b: (b[0], int(re.sub(r'\D', '', b) or 0), b))
    print("fills, all bots     " + "".join(f"{sum(fills[b, i] for b in act):9d}" for i in range(len(hrs))))
    if usd: print("rewards, all bots $ " + "".join(f"{sum(usd[b, i] for b in act):9.2f}" for i in range(len(hrs))))
    for b in act:
        v = [val.get((b, i)) for i in range(len(hrs))]
        print(f"{b:6s} last fill {ny(last[b]) if b in last else '  -  '} total " + "".join(f"{x:9.1f}" if x is not None else "        -" for x in v) + " | fills " + " ".join(str(fills[b, i]) for i in range(len(hrs))) + (" | $ " + " ".join(f"{usd[b, i]:.1f}" for i in range(len(hrs))) if usd else "") + (f" | cash {cash[b][0]:.0f} open {cash[b][1]:.0f}" if b in cash else "") + (f" promises {cash[b][2]} unbooked {cash[b][3]}" if b in cash and cash[b][2] is not None else "") + (f" quoting {q[b][1]}/{q[b][0]} at {ny(q[b][2])}" if b in q else ""))
print("\nLOGS since", ny(T0))
for name in ("rewards", "slow", "far", "tweets", "paper", "dashboard"):
    f = f"data/{name}.log"
    if not os.path.exists(f): continue
    c = collections.Counter(); ex = {}; lines = sh(f"tail -c 3000000 {f}").splitlines(); stamp = lines[-1][:19] if lines else ""
    for l in lines:
        if re.search(r" (WARNING|ERROR|CRITICAL) |Traceback|Error", l): k = re.sub(r"[\d.]+", "#", l[24:110]); c[k] += 1; ex[k] = l[:19]
    print(f"{name}: last line {stamp} | " + " | ".join(f"{v}x {k} (last {ex[k][5:16]})" for k, v in c.most_common(6)))
print("rewards.log, last lines:"); print("\n".join(l[:330] for l in sh("tail -n 5 data/rewards.log").splitlines()))
try:
    env = dict(x.replace("export ", "").strip().split("=", 1) for x in open("/root/.polysim-dash.env") if "=" in x and not x.startswith("#")); login = ":".join(env[k].strip("'\"") for k in ("POLYSIM_DASH_USER", "POLYSIM_DASH_PASS"))
    d = json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8787/data", headers={"Authorization": "Basic " + base64.b64encode(login.encode()).decode()}), timeout=90))
    print("\nDASHBOARD loading", d.get("loading"), "updated", ny(d.get("updated") or 0), "running", len(d.get("running", [])))
    run = {b["bot"] if isinstance(b, dict) else b for b in d.get("running", [])}; ends = {}
    for r in d["bots"]:  # a line of its own total, or for the fast bots one point a finished trade
        x = (d.get("total") or {}).get(r["bot"]) or (d.get("series") or {}).get(r["bot"]) or []
        ends[r["bot"]] = x[-1][0] / 1000 if x and isinstance(x[-1], (list, tuple)) else 0
    late = sorted((b for b in ends if b in run and ends[b] < NOW - 1800), key=lambda b: -ends[b])
    print(f"{sum(b in run for b in ends)} running bots on the page, {sum(b in run and ends[b] >= NOW - 1800 for b in ends)} with a point in the last 30 minutes")
    print("running, but the line ends earlier (a fast bot has one point a finished trade):", " ".join(f"{b}({time.strftime('%d %H:%M', time.gmtime(ends[b] - 5 * 3600)) if ends[b] else 'none'})" for b in late) or "none")
    left = lambda r: r["balance"] + (r["open_worth"] if r.get("open_worth") is not None else r.get("open_cost") or 0)
    print("out of money (under one order, open shares counted):", " ".join(f"{r['bot']}(${left(r):.0f})" for r in d["bots"] if r["bot"] in run and r.get("balance") is not None and left(r) < (r.get("order") or 25)) or "none")
    old = sorted((r for r in d["bots"] if r["bot"] in run and (r.get("last_fill") or 0) / 1000 < NOW - 6 * 3600), key=lambda r: -(r.get("last_fill") or 0))
    print("last trade more than 6 hours ago:", " ".join(f"{r['bot']}({time.strftime('%d %H:%M', time.gmtime(r['last_fill'] / 1000 - 5 * 3600)) if r.get('last_fill') else 'never'}, ${r['balance'] or 0:.0f} left)" for r in old) or "none")
except Exception as e: print("dashboard:", type(e).__name__, str(e)[:200])
