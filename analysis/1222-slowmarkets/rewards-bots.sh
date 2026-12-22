#!/bin/bash
# Takes the reward bots over from deploy/vps/rewards.env.example (new bots start with $1,000, the others go on with their record). Needs the new main in ~/polymarket-terminal. Takes about four minutes:
#   setsid nohup bash rewards-bots.sh LAST_BOT > /root/rewards-bots.log 2>&1 < /dev/null &      LAST_BOT: a bot that must be known, e.g. r9
set -u
cd ~/polymarket-terminal || exit 1
PY=~/polysim-venv/bin/python
say() { echo "$(date -u +%H:%M:%S) $*"; }
NEW=${1:?which bot is new}
grep -q -- "--bot $NEW " deploy/vps/rewards.env.example && $PY -c "import polysim.dashboard as d; assert '$NEW' in d.DESC" || { say "STOP: the new code is not here; nothing was changed"; exit 1; }
$PY - <<'PYEOF' || { say "STOP: the settings don't fit the code; nothing was changed"; exit 1; }
import shlex
from polysim.rewards import RewardBot
line = next(x for x in open("deploy/vps/rewards.env.example") if x.startswith("REWARDS_ARGS="))
a, kw = shlex.split(line.split("=", 1)[1]), {}
for k, v in zip(a[::2], a[1::2]):
    if k == "--bot": kw[v] = {}
    else: b, _, rest = v.partition("."); kw[b].update([rest.split("=", 1)])
for b, p in kw.items(): RewardBot.make(b, **p)
print("bots", *kw)
PYEOF
cp data/rewards.env "/root/rewards.env.before-$NEW" && cp deploy/vps/rewards.env.example data/rewards.env && systemctl restart polysim-rewards
sleep 100
systemctl restart polysim-dashboard
sleep 100
say "services: $(systemctl is-active polysim-rewards polysim-dashboard polysim-paper polysim-slow | tr '\n' ' ')"
tail -n 4 data/rewards.log | cut -c1-900
$PY - <<'PYEOF'
import collections, json
n, last, money = collections.Counter(), {}, collections.defaultdict(float)
for line in open("data/paper-rewards/telemetry.jsonl"):
    r = json.loads(line); n[r["type"], r.get("bot_id")] += 1
    if r["type"] in ("open_value", "quoting"): last[r["bot_id"], r["type"]] = r
    if r["type"] == "reward": money[r["bot_id"]] += r["usd"]
for b in sorted({b for b, _ in last}):
    v, q = last[b, "open_value"], last[b, "quoting"]["markets"]
    print(b, f"fills {n['fill', b]}, paid {money[b]:.2f} + {v['not_booked']:.2f}, cash {v['cash']}, held {v['value']} for {v['cost']}, promises {v['pays_a_day']} a day in {len(q)} markets, e.g.", sorted(((x[2], s[:45]) for s, x in q.items()), reverse=True)[:3])
PYEOF
$PY - <<'PYEOF'
import base64, json, urllib.request
env = dict(x.replace("export ", "").strip().split("=", 1) for x in open("/root/.polysim-dash.env") if "=" in x and not x.startswith("#"))
login = ":".join(env[k].strip("'\"") for k in ("POLYSIM_DASH_USER", "POLYSIM_DASH_PASS"))
ask = urllib.request.Request("http://127.0.0.1:8787/data", headers={"Authorization": "Basic " + base64.b64encode(login.encode()).decode()})
d = json.load(urllib.request.urlopen(ask, timeout=90))
print("on the dashboard:", [{k: r.get(k) for k in ("bot", "pnl", "rewards", "trading", "fills", "open_pnl", "balance")} for r in d["bots"] if r["bot"][0] == "r"], "| still loading" if d.get("loading") else "")
PYEOF
say "rewards process: $(ps -o %cpu,rss,etime -C polysim-rewards --no-headers | head -1) (cpu %, KB, running for)"
say "dashboard answers $(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8787/), load $(cut -d' ' -f1-3 /proc/loadavg), free memory $(free -m | awk '/Mem/{print $7}') MB"
say "CHECKED"
