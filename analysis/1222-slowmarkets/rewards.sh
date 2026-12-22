#!/bin/bash
# Restarts the reward tape with the complete list of markets and asks who earns the rewards. Prints a summary after about 12 minutes.
cd "$(dirname "$0")" || exit 1
PY=~/polysim-venv/bin/python
mkdir -p /root/rewardtape /root/rewardwho
pkill -f "rewardtape.py /root/rewardtape"; sleep 2
setsid nohup nice -n 19 ionice -c3 $PY rewardtape.py /root/rewardtape --hours 72 --markets 240 >> /root/rewardtape/log.txt 2>&1 < /dev/null &
for page in programs/liquidity-rewards market-makers/liquidity-rewards market-makers/maker-rebates; do
  curl -sL --max-time 20 "https://docs.polymarket.com/$page.md" > "/root/rewardwho/$(echo $page | tr / -).md"
done
sleep 200
nice -n 19 ionice -c3 $PY rewardwho.py /root/rewardtape /root/rewardwho > /root/rewardwho/log.txt 2>&1
echo "== reward tape"; tail -n 5 /root/rewardtape/log.txt | cut -c1-300
echo "== who earns"; tail -n 12 /root/rewardwho/log.txt | cut -c1-900
ls -la /root/rewardwho
echo "load $(cut -d' ' -f1-3 /proc/loadavg), free memory $(free -m | awk '/Mem/{print $7}') MB"
