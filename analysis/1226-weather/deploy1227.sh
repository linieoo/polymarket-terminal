#!/bin/bash
# 27 December, on the server: the two services of the temperature bots. Needs the new main in ~/polymarket-terminal; this folder with start/ beside it.
#   setsid nohup bash deploy1227.sh > /root/deploy1227.log 2>&1 < /dev/null &
# Restarts only polysim-dashboard (never its tunnel).
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
cd ~/polymarket-terminal || exit 1
REPO=$PWD; VENV=~/polysim-venv; PY=$VENV/bin/python
say() { echo "$(date -u +%H:%M:%S) $*"; }

$VENV/bin/pip install -q -e . 2>&1 | tail -2
[ -x $VENV/bin/polysim-temps ] || { say "STOP: no polysim-temps in the venv; nothing was started"; exit 1; }
$PY - <<'PYEOF' || { say "STOP: the new code or its settings don't load; nothing was started"; exit 1; }
from polysim.dashboard import DESC
from polysim.desk import read_args
from polysim.temps import TempBot
for name in ("kalshi", "temps"):
    line = next(x for x in open(f"deploy/vps/{name}.env.example") if x.startswith(f"{name.upper()}_ARGS=")).split("=", 1)[1].split()
    bots = read_args(line, "", "", TempBot.make)[1]
    assert all(b.bot_id in DESC for b in bots)
    print(name, len(bots), "bots load:", " ".join(b.bot_id for b in bots))
PYEOF
mkdir -p data/paper-kalshi data/paper-temps/runs
[ -e data/paper-kalshi/kalshi.json ] || cp "$HERE/start/kalshi.json" data/paper-kalshi/
[ -e data/paper-temps/runs/errors.json ] || cp "$HERE/start/errors.json" data/paper-temps/runs/
cp deploy/vps/kalshi.env.example data/kalshi.env
cp deploy/vps/temps.env.example data/temps.env
cp /etc/systemd/system/polysim-dashboard.service /root/polysim-dashboard.service.before-weather
for u in polysim-kalshi polysim-temps polysim-dashboard; do
    sed -e "s|__USER__|root|g" -e "s|__REPO__|$REPO|g" -e "s|__VENV__|$VENV|g" deploy/vps/$u.service > /etc/systemd/system/$u.service
done
diff /root/polysim-dashboard.service.before-weather /etc/systemd/system/polysim-dashboard.service | cut -c1-330
systemctl daemon-reload
systemctl enable -q --now polysim-kalshi polysim-temps && say "both services started"
systemctl restart polysim-dashboard && say "dashboard restarted"
sleep 300
$PY "$HERE/kalfirst.py" 24 14 | cut -c1-420
[ -e /root/study/flat.py ] && $PY /root/study/flat.py 2 | cut -c1-200 | head -24
say "ALL DONE"
