#!/bin/bash
# Everybody who was paid liquidity rewards in the last nights: 10 to 15 minutes, light, changes nothing.  setsid nohup bash rewardcensus.sh > /root/rewardcensus.log 2>&1 < /dev/null &
cd "$(dirname "$0")" || exit 1
mkdir -p /root/rewardcensus
nice -n 19 ionice -c3 ~/polysim-venv/bin/python rewardcensus.py /root/rewardcensus
ls -la /root/rewardcensus
echo "load $(cut -d' ' -f1-3 /proc/loadavg), free memory $(free -m | awk '/Mem/{print $7}') MB"
