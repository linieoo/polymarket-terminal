#!/bin/bash
# 27 December, fifth round, on the server: polysim-experts, the bots e1 to e12 that follow wallets with a good record. Needs the new main in ~/polymarket-terminal and record.db.zst beside this script.
#   setsid nohup bash deploy1227e.sh > /root/deploy1227e.log 2>&1 < /dev/null &
# Starts one new service and one timer, restarts polysim-twins and polysim-dashboard, nothing else, never the tunnel. Takes about 45 minutes, most of it the first look at all open questions.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
cd ~/polymarket-terminal || exit 1
REPO=$PWD; VENV=~/polysim-venv; PY=$VENV/bin/python; OUT=data/paper-experts
say() { echo "$(date -u +%H:%M:%S) $*"; }
$PY - <<'PYEOF' || { say "STOP: the new code or its settings don't load; nothing was changed"; exit 1; }
from polysim.dashboard import DESC
from polysim.desk import read_args
from polysim.experts import ExpertBot
line = next(x for x in open("deploy/vps/experts.env.example") if x.startswith("EXPERTS_ARGS=")).split("=", 1)[1].split()
bots = read_args(line, "", "", ExpertBot.make)[1]
assert [b.bot_id for b in bots] == [f"e{i}" for i in range(1, 13)] and all(b.bot_id in DESC for b in bots)
print("bots load:", " ".join(b.bot_id for b in bots))
PYEOF
mkdir -p $OUT
[ -e $OUT/record.db ] || $PY -c "import sys, zstandard; open(sys.argv[2], 'wb').write(zstandard.ZstdDecompressor().decompress(open(sys.argv[1], 'rb').read()))" "$HERE/record.db.zst" $OUT/record.db || { say "STOP: no record"; exit 1; }
say "one look without a bot"
(set -o pipefail; timeout 120 $PY "$HERE/explook.py" $OUT/record.db 5 | cut -c1-230) || { say "STOP: the test look failed; nothing was started"; exit 1; }
$VENV/bin/pip install -q --no-deps -e . 2>&1 | tail -2
[ -x $VENV/bin/polysim-experts ] && [ -x $VENV/bin/polysim-experts-record ] || { say "STOP: no polysim-experts in the environment"; exit 1; }
[ -e data/experts.env ] || cp deploy/vps/experts.env.example data/experts.env
for u in polysim-experts.service polysim-experts-record.service polysim-experts-record.timer polysim-dashboard.service; do
    sed -e "s|__USER__|root|g" -e "s|__REPO__|$REPO|g" -e "s|__VENV__|$VENV|g" -e "s|__HOME__|$HOME|g" deploy/vps/$u > /etc/systemd/system/$u
done
systemctl daemon-reload
say "what the experts have bought so far in the open questions"
nice -n 19 ionice -c3 $VENV/bin/polysim-experts-record --out $OUT --days 2 --open > data/experts-record.log 2>&1 || { say "STOP: the first look at the open questions failed"; tail -5 data/experts-record.log | cut -c1-300; exit 1; }
tail -4 data/experts-record.log | cut -c1-200
systemctl enable -q --now polysim-experts && say "polysim-experts started"
systemctl enable -q --now polysim-experts-record.timer && say "timer started"
systemctl restart polysim-twins && say "polysim-twins restarted"
sleep 45
systemctl restart polysim-dashboard && say "dashboard restarted"
sleep 400
$PY "$HERE/expfirst.py" 1 25 | cut -c1-260
tail -3 data/experts.log | cut -c1-300; grep -ciE "warning|error|traceback" data/experts.log
ps -o rss,pcpu,etime,args -C polysim-experts | tail -1 | cut -c1-80
grep -h lag data/paper.log | tail -3 | cut -c1-160; free -m | sed -n 2p; uptime
[ -e /root/study/flat.py ] && $PY /root/study/flat.py 2 | cut -c1-170 | head -14
say "ALL DONE"
