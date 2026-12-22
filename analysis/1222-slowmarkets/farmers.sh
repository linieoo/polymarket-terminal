#!/bin/bash
# How the wallets that live on liquidity rewards trade: 15 to 20 minutes, light.  setsid nohup bash farmers.sh > /root/farmers.log 2>&1 < /dev/null &
cd "$(dirname "$0")" || exit 1
mkdir -p /root/farmers
nice -n 19 ionice -c3 ~/polysim-venv/bin/python farmers.py /root/rewardwho/wallets.jsonl.gz /root/farmers
ls -la /root/farmers
echo "load $(cut -d' ' -f1-3 /proc/loadavg), free memory $(free -m | awk '/Mem/{print $7}') MB"
