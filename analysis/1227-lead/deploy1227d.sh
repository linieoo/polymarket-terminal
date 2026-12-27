#!/bin/bash
# 27 December, fourth round, on the server: polysim-twins, the bots q1 to q8 on small questions that Kalshi asks too. Needs the new main in ~/polymarket-terminal.
#   setsid nohup bash deploy1227d.sh > /root/deploy1227d.log 2>&1 < /dev/null &
# Starts one new service and restarts polysim-dashboard, nothing else, never the tunnel.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
cd ~/polymarket-terminal || exit 1
REPO=$PWD; VENV=~/polysim-venv; PY=$VENV/bin/python
say() { echo "$(date -u +%H:%M:%S) $*"; }
$PY - <<'PYEOF' || { say "STOP: the new code or its settings don't load; nothing was changed"; exit 1; }
from polysim.dashboard import DESC
from polysim.desk import read_args
from polysim.twins import TwinBot
line = next(x for x in open("deploy/vps/twins.env.example") if x.startswith("TWINS_ARGS=")).split("=", 1)[1].split()
bots = read_args(line, "", "", TwinBot.make)[1]
assert [b.bot_id for b in bots] == [f"q{i}" for i in range(1, 9)] and all(b.bot_id in DESC for b in bots)
print("bots load:", " ".join(b.bot_id for b in bots))
PYEOF
say "one look without a bot"
(set -o pipefail; timeout 120 $PY "$HERE/twinlook.py" 16 | cut -c1-260) || { say "STOP: the test look failed; nothing was changed"; exit 1; }
$VENV/bin/pip install -q --no-deps -e . 2>&1 | tail -2
[ -x $VENV/bin/polysim-twins ] || { say "STOP: no polysim-twins in the environment"; exit 1; }
[ -e data/twins.env ] || cp deploy/vps/twins.env.example data/twins.env
for u in polysim-twins polysim-dashboard; do
    sed -e "s|__USER__|root|g" -e "s|__REPO__|$REPO|g" -e "s|__VENV__|$VENV|g" -e "s|__HOME__|$HOME|g" deploy/vps/$u.service > /etc/systemd/system/$u.service
done
systemctl daemon-reload
systemctl enable -q --now polysim-twins && say "polysim-twins started"
sleep 45
systemctl restart polysim-dashboard && say "dashboard restarted"
sleep 240
$PY "$HERE/twinfirst.py" 0.2 40 | cut -c1-260
grep -h lag data/paper.log | tail -4 | cut -c1-200
[ -e /root/study/flat.py ] && $PY /root/study/flat.py 2 | cut -c1-170 | head -14
say "ALL DONE"
