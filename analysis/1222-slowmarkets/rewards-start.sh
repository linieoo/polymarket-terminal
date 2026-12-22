#!/bin/bash
# Starts the reward bots (polysim-rewards) on the server and shows them on the dashboard. Needs the new main in ~/polymarket-terminal. Takes about four minutes:
#   setsid nohup bash rewards-start.sh > /root/rewards-start.log 2>&1 < /dev/null &
set -u
cd ~/polymarket-terminal || exit 1
VENV=~/polysim-venv; PY=$VENV/bin/python; REPO=$(pwd)
say() { echo "$(date -u +%H:%M:%S) $*"; }
$PY -c 'import polysim.rewards, polysim.dashboard as d; assert "r5" in d.DESC' || { say "STOP: the new code is not here; nothing was changed"; exit 1; }
if [ ! -x $VENV/bin/polysim-rewards ]; then
  if [ -x $VENV/bin/pip ]; then $VENV/bin/pip install -q --no-deps -e "$REPO"; else VIRTUAL_ENV=$VENV ~/.polysim-uv/bin/uv pip install -q --no-deps -e "$REPO"; fi
fi
[ -x $VENV/bin/polysim-rewards ] || { say "STOP: polysim-rewards could not be installed; nothing was started"; exit 1; }
[ -e data/rewards.env ] || cp deploy/vps/rewards.env.example data/rewards.env
sed -e "s|__USER__|$(id -un)|g" -e "s|__REPO__|$REPO|g" -e "s|__VENV__|$VENV|g" deploy/vps/polysim-rewards.service > /etc/systemd/system/polysim-rewards.service
CONF=/etc/systemd/system/polysim-dashboard.service.d/since.conf
grep -q "paper-rewards" $CONF || { cp $CONF /root/since.conf.before-rewards; sed -i 's|--steady data/paper-far|--steady data/paper-far --steady data/paper-rewards|' $CONF; }
grep -c "paper-rewards" $CONF
systemctl daemon-reload
systemctl enable -q --now polysim-rewards
sleep 60
systemctl restart polysim-dashboard
sleep 150
say "services: $(systemctl is-active polysim-paper polysim-slow polysim-far polysim-rewards polysim-dashboard polysim-dash-tunnel polysim-record polysim-prices | tr '\n' ' ')"
tail -n 12 data/rewards.log | cut -c1-600
$PY - <<'PYEOF'
import collections, json
n, last = collections.Counter(), {}
for line in open("data/paper-rewards/telemetry.jsonl"):
    r = json.loads(line); n[r["type"]] += 1
    if r["type"] in ("open_value", "quoting"): last[r["bot_id"], r["type"]] = r
print("rows", dict(n))
for (b, t), r in sorted(last.items()):
    print(b, t, {k: v for k, v in r.items() if k in ("value", "cost", "cash", "not_booked", "pays_a_day")} if t == "open_value" else f"{len(r['markets'])} markets, e.g. {list(r['markets'].items())[:2]}")
PYEOF
say "rewards process: $(ps -o %cpu,rss,etime -C polysim-rewards --no-headers | head -1) (cpu %, KB, running for)"
say "dashboard answers $(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8787/) (401 = up, asks for the login)"
say "load $(cut -d' ' -f1-3 /proc/loadavg), free memory $(free -m | awk '/Mem/{print $7}') MB"
say "CHECKED"
