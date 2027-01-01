#!/bin/bash
# On the server, in ~/polymarket-terminal (read only there):  friday.sh OUTDIR
# Everything the look of Friday 1 January needs, in one go. Finished parts of the cut are skipped, so it can be started again.
set -u; HERE=$(cd "$(dirname "$0")" && pwd); OUT=$1; PY=/root/polysim-venv/bin/python; mkdir -p "$OUT"; cd /root/polymarket-terminal || exit 1
run() { n=$1; shift; echo "== $n"; "$@" > "$OUT/$n.txt" 2>&1; echo "   code $?, $(wc -l < "$OUT/$n.txt") lines"; }
run flat "$PY" "$HERE/flat.py" 16
run check "$PY" "$HERE/check1230.py" 48
run again "$PY" "$HERE/again.py" 23:05
run tweets "$PY" "$HERE/tweetresult.py" data/paper-tweets/telemetry.jsonl
run pauses "$PY" "$HERE/pauses.py" data/paper 2
run waits sh -c 'grep -a "Polymarket:" data/paper*.log; journalctl --since "2027-01-01 11:00 UTC" -u "polysim-*" --no-pager -o short-iso | grep "Polymarket:"' 
run weather ps -eo pid,lstart,rss,args --sort=start_time -C python,python3
run cut "$PY" "$HERE/cut0101.py" "$OUT"
tail -n 3 "$OUT/cut.txt"; grep -c FAILED "$OUT/cut.txt"; du -sh "$OUT"
