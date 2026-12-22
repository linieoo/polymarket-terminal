#!/bin/bash
# Starts the reward bots again with a clean record after a change of their rules (the old record is kept beside it). Needs the new main. Takes about five minutes:
#   setsid nohup bash rewards-again.sh NAME > /root/rewards-again.log 2>&1 < /dev/null &      NAME: what to call the old record
set -u
cd ~/polymarket-terminal || exit 1
PY=~/polysim-venv/bin/python
say() { echo "$(date -u +%H:%M:%S) $*"; }
[ -n "${1:-}" ] && [ ! -e "data/paper-rewards-$1" ] || { say "STOP: no name, or that record exists already; nothing was changed"; exit 1; }
$PY -c 'from polysim.rewards import RewardBot; assert "gap" in RewardBot.DEFAULTS' || { say "STOP: the new code is not here; nothing was changed"; exit 1; }
systemctl stop polysim-rewards && mv data/paper-rewards "data/paper-rewards-$1" && systemctl start polysim-rewards
sleep 5
systemctl restart polysim-dashboard  # it has read the old record
sleep 240
say "services: $(systemctl is-active polysim-rewards polysim-dashboard polysim-paper polysim-slow | tr '\n' ' ')"
tail -n 3 data/rewards.log | cut -c1-500
$PY - <<'PYEOF'
import collections, json
n, last = collections.Counter(), {}
for line in open("data/paper-rewards/telemetry.jsonl"):
    r = json.loads(line); n[r["type"]] += 1
    if r["type"] in ("open_value", "quoting"): last[r["bot_id"], r["type"]] = r
print("rows", dict(n))
for (b, t), r in sorted(last.items()):
    print(b, {k: r[k] for k in ("value", "cost", "cash", "not_booked", "pays_a_day")} if t == "open_value" else sorted(((x[2], s[:48], x[0], x[1]) for s, x in r["markets"].items()), reverse=True)[:6 if b in ("r1", "r5") else 2])
PYEOF
say "dashboard answers $(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8787/), load $(cut -d' ' -f1-3 /proc/loadavg)"
say "CHECKED"
