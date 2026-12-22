#!/bin/bash
# Starts both collectors on the server with the lowest priority; they stop by themselves (4 hours, 72 hours).
cd "$(dirname "$0")" || exit 1
PY=~/polysim-venv/bin/python
mkdir -p /root/pastevents /root/rewardtape
pgrep -f "pastevents.py /root" > /dev/null || setsid nohup nice -n 19 ionice -c3 $PY pastevents.py /root/pastevents --hours 4 > /root/pastevents/log.txt 2>&1 < /dev/null &
pgrep -f "rewardtape.py /root" > /dev/null || setsid nohup nice -n 19 ionice -c3 $PY rewardtape.py /root/rewardtape --hours 72 > /root/rewardtape/log.txt 2>&1 < /dev/null &
sleep 240
echo "== past events"; tail -n 8 /root/pastevents/log.txt | cut -c1-900
echo "== reward tape"; tail -n 6 /root/rewardtape/log.txt | cut -c1-400
ls -la /root/pastevents /root/rewardtape | grep gz
echo "load $(cut -d' ' -f1-3 /proc/loadavg), free memory $(free -m | awk '/Mem/{print $7}') MB"
