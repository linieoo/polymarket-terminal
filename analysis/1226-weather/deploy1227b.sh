#!/bin/bash
# 27 December, second round, on the server: Google's hourly forecasts for the temperature bots (service polysim-weathernext, bots w5 to w12).
# Needs the new main in ~/polymarket-terminal, ~/google-venv, Google's key in ~/.polysim-google.json; this folder with start/ beside it.
#   setsid nohup bash deploy1227b.sh > /root/deploy1227b.log 2>&1 < /dev/null &
# Restarts only polysim-temps and polysim-dashboard (never its tunnel).
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
cd ~/polymarket-terminal || exit 1
REPO=$PWD; VENV=~/polysim-venv; PY=$VENV/bin/python; GPY=~/google-venv/bin/python; RUNS=data/paper-temps/runs; ARCHIVE=/root/study/wn3/runs
say() { echo "$(date -u +%H:%M:%S) $*"; }

$PY - <<'PYEOF' || { say "STOP: the new code or its settings don't load; nothing was changed"; exit 1; }
import json
from polysim.dashboard import DESC
from polysim.desk import read_args
from polysim.temps import FRESH_H, TempBot
line = next(x for x in open("deploy/vps/temps.env.example") if x.startswith("TEMPS_ARGS=")).split("=", 1)[1].split()
bots = read_args(line, "", "", TempBot.make)[1]
assert [b.bot_id for b in bots] == [f"w{i}" for i in range(1, 13)] and all(b.bot_id in DESC for b in bots) and "google" in json.load(open("src/polysim/temps.json"))
print(len(bots), "bots load, by Google alone:", " ".join(b.bot_id for b in bots if b.p["google"] == 1), "| wait when the newest run is older than", FRESH_H, "h")
PYEOF
PYTHONPATH=$REPO/src $GPY -c "import polysim.weathernext, zarr, obstore" || { say "STOP: the reader doesn't load in ~/google-venv; nothing was changed"; exit 1; }
[ -s ~/.polysim-google.json ] || { say "STOP: Google's key is not there; nothing was changed"; exit 1; }

# the runs of the last 54 hours that were already fetched for the tests, so that the reader only has to add the newest ones
n=0
for f in $(find $ARCHIVE -name 'wn3-*.json.gz' -newermt '1970-01-01' | sort | tail -60); do
    k=$(basename "$f" .json.gz); k=${k#wn3-}
    for s in wn3 wn3_p10 wn3_p90; do
        [ -e "$ARCHIVE/$s-$k.json.gz" ] && [ ! -e "$RUNS/$s-$k.json.gz" ] && cp "$ARCHIVE/$s-$k.json.gz" $RUNS/ && n=$((n + 1))
    done
done
say "$n files of past runs copied"

sed -e "s|__USER__|root|g" -e "s|__REPO__|$REPO|g" -e "s|__VENV__|$VENV|g" -e "s|__HOME__|$HOME|g" deploy/vps/polysim-weathernext.service > /etc/systemd/system/polysim-weathernext.service
systemctl daemon-reload
systemctl enable -q --now polysim-weathernext && say "polysim-weathernext started"
for i in $(seq 24); do  # until its newest run is there (up to four minutes)
    sleep 10
    new=$(ls $RUNS/wn3-*.json.gz | tail -1); age=$($PY -c "import sys,datetime as d; s=sys.argv[1].split('wn3-')[1][:10]; print(int((d.datetime.now(d.timezone.utc)-d.datetime.strptime(s+'+0000','%Y%m%d%H%z')).total_seconds()/360)/10)" "$new")
    [ "$($PY -c "print(int($age < 8.6))")" = 1 ] && break
done
say "newest run: $(basename "$new"), $age hours old"; tail -4 data/weathernext.log | cut -c1-200

systemctl stop polysim-temps
cp $RUNS/errors.json /root/errors-before-wn3.json; cp data/temps.env /root/temps.env.before-wn3
$PY - "$HERE/start/errors_wn3.json" $RUNS/errors.json <<'PYEOF'
import json, os, sys
new, old = (json.load(open(p)) for p in sys.argv[1:])
for k in ("off", "learned"):
    old[k]["wn3"] = new[k]["wn3"]
json.dump(old, open(sys.argv[2] + ".new", "w"), separators=(",", ":"))
os.replace(sys.argv[2] + ".new", sys.argv[2])
print("errors known for", ", ".join(old["off"]), "| airports:", len(old["off"]["wn3"]))
PYEOF
[ -e $RUNS/habits.json ] || cp "$HERE/start/habits.json" $RUNS/
cp deploy/vps/temps.env.example data/temps.env
systemctl start polysim-temps && say "polysim-temps started"
systemctl restart polysim-dashboard && say "dashboard restarted"
sleep 240
tail -n 25 data/temps.log | cut -c1-260
$PY - <<'PYEOF'
import collections, json, time
t0, n, usd = time.time() - 600, collections.Counter(), collections.Counter()
for l in open("data/paper-temps/telemetry.jsonl"):
    r = json.loads(l)
    if r.get("type") == "fill" and r["ts"] / 1000 > t0:
        n[r["bot_id"]] += 1; usd[r["bot_id"]] += r["price_u"] * r["size_u"] / 1e12
print("fills of the last ten minutes:", {b: (n[b], round(usd[b])) for b in sorted(n)})
PYEOF
systemctl show -p MemoryCurrent -p CPUUsageNSec polysim-temps polysim-weathernext | tr '\n' ' '; echo
grep -h lag data/paper.log | tail -3 | cut -c1-200
[ -e /root/study/flat.py ] && $PY /root/study/flat.py 2 | cut -c1-200 | head -24
say "ALL DONE"
