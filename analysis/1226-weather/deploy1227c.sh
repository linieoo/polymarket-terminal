#!/bin/bash
# 27 December, third round, on the server: k11 and k12, Kalshi's lead and Google's news in one price. Needs the new main in ~/polymarket-terminal.
#   setsid nohup bash deploy1227c.sh > /root/deploy1227c.log 2>&1 < /dev/null &
# Restarts polysim-temps (it writes Google's news down), polysim-kalshi and polysim-dashboard, never the tunnel.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
cd ~/polymarket-terminal || exit 1
PY=~/polysim-venv/bin/python
say() { echo "$(date -u +%H:%M:%S) $*"; }
$PY - <<'PYEOF' || { say "STOP: the new code or its settings don't load; nothing was changed"; exit 1; }
from polysim.dashboard import DESC
from polysim.desk import read_args
from polysim.temps import NEWS_S, TempBot
for name, n in (("kalshi", 12), ("temps", 12)):
    line = next(x for x in open(f"deploy/vps/{name}.env.example") if x.startswith(f"{name.upper()}_ARGS=")).split("=", 1)[1].split()
    bots = read_args(line, "", "", TempBot.make)[1]
    assert len(bots) == n and all(b.bot_id in DESC for b in bots)
    print(name, " ".join(b.bot_id for b in bots))
PYEOF
say "how the bots have done before this restart"
$PY "$HERE/kalfirst.py" 1.6 45 | cut -c1-330
cp data/kalshi.env /root/kalshi.env.before-k11
cp deploy/vps/kalshi.env.example data/kalshi.env
systemctl restart polysim-temps && say "polysim-temps restarted"
for i in $(seq 12); do sleep 10; [ -s data/paper-temps/google-news.json ] && break; done
ls -l data/paper-temps/google-news.json || say "WARNING: no google-news.json yet"
$PY -c "
import json, time; x = json.load(open('data/paper-temps/google-news.json')); print('news of', len(x['news']), 'events,', round(time.time() - x['ts']), 's old')
for k, v in list(x['news'].items())[:4]: print('  ', k, v)"
systemctl restart polysim-kalshi && say "polysim-kalshi restarted"
systemctl restart polysim-dashboard && say "dashboard restarted"
sleep 240
$PY "$HERE/kalfirst.py" 0.1 20 | grep -v "views at" | cut -c1-260
grep -h lag data/paper.log | tail -4 | cut -c1-200
tail -5 data/weathernext.log | cut -c1-200
[ -e /root/study/flat.py ] && $PY /root/study/flat.py 2 | cut -c1-170 | head -14
say "ALL DONE"
