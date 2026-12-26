"""After a deploy, on the server in ~/polymarket-terminal (read only):  after.py [NEW BOTS]
Did every fast bot go on with its money, are the new bots on the page with a category and a description, is any chart marked as refilled, how busy is the server?"""
import base64, collections, json, subprocess, sys, time, urllib.request
from pathlib import Path
new = sys.argv[1].split(",") if len(sys.argv) > 1 else []; ny = lambda ms: time.strftime("%d %H:%M", time.gmtime(ms / 1000 - 5 * 3600))
run = max(p for p in Path("data/paper").iterdir() if (p / "run.json").exists()); info = json.loads((run / "run.json").read_text()); has = {b: float(v) for b, v in info.get("carried", {}).items()}
env = dict(x.replace("export ", "").strip().split("=", 1) for x in open("/root/.polysim-dash.env") if "=" in x and not x.startswith("#")); login = ":".join(env[k].strip("'\"") for k in ("POLYSIM_DASH_USER", "POLYSIM_DASH_PASS"))
d = json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8787/data", headers={"Authorization": "Basic " + base64.b64encode(login.encode()).decode()}), timeout=90)); B = {b["bot"]: b for b in d["bots"]}
print(f"run {run.name}, {len(info['bot_ids'])} fast bots; page: {len(d['running'])} running, {len(B)} in all, loading {d.get('loading')}")
print("carried -> on the page now:", " ".join(f"{b} {has.get(b, 'new')}->{(B.get(b) or {}).get('balance')}" for b in info["bot_ids"]))
c = collections.defaultdict(list)
for b in d["running"]: c[(B.get(b) or {}).get("market", "NOT ON THE PAGE")].append(b)
for k, v in c.items(): print(f"  {k} ({len(v)}):", " ".join(v))
for b in new: x = B.get(b) or {}; print(f"new {b}: {x.get('market')}, balance {x.get('balance')}, trades {x.get('fills')}, {str(x.get('desc'))[:90]}")
start = max((s for _, s in d["runs"] if s), default=0)
print("refill marks since the last start:", [r for r in d["refills"] if (r.get("ts") or r.get("t") or 0) >= start - 60000] or "none", "| last start", ny(start), "NY | out of money marks:", len(d["broke"]))
print("total of all:", round(sum(b["total"] for b in B.values()), 2), "| running:", round(sum(B[b]["total"] for b in d["running"] if b in B), 2))
def cpu(): return {p.name: sum(map(int, (p / "stat").read_text().rsplit(")", 1)[1].split()[11:13])) for p in Path("/proc").iterdir() if p.name.isdigit() and (p / "stat").exists()}
name = lambda pid: Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ").decode()
a = cpu(); t = time.time(); time.sleep(20); z = cpu(); s = time.time() - t; use = collections.Counter()
for pid in z:
    if pid in a and z[pid] > a[pid]:
        try: n = name(pid)
        except OSError: continue
        k = next((w.split("/")[-1] for w in n.split() if "/polysim-" in w), n[:30]) + (" far" if "paper-far" in n else ""); use[k] += (z[pid] - a[pid]) / s
print("share of one core, %, 20 s:", ", ".join(f"{k} {v:.1f}" for k, v in use.most_common(9))); print(subprocess.run("uptime; free -m | sed -n 2p; df -h / | tail -1", shell=True, capture_output=True, text=True).stdout)
