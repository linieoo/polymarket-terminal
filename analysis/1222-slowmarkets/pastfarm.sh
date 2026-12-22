#!/bin/bash
# Past trades and prices of the markets that pay rewards now, the cash of the wallets that live on them, and what the docs of today say about one balance behind many orders. 20 to 30 minutes, light, changes nothing:
#   setsid nohup bash pastfarm.sh > /root/pastfarm.log 2>&1 < /dev/null &
cd "$(dirname "$0")" || exit 1
mkdir -p /root/pastfarm/docs
for p in concepts/order-lifecycle trading/place-orders trading/manage-orders trading/orders/overview trading/orders/create nex/trading-reference nex/overview changelog programs/liquidity-rewards trading/fees; do
  curl -sL --max-time 20 "https://docs.polymarket.com/$p.md" > "/root/pastfarm/docs/$(echo $p | tr / _).md"
done
grep -inE "reserv|available balance|balance −|openOrder|per market|across markets|insufficient" /root/pastfarm/docs/*.md | cut -c1-400
curl -s --max-time 20 "https://gamma-api.polymarket.com/markets?limit=1&closed=false&order=volume24hr&ascending=false" | cut -c1-6000 | tr ',' '\n' | grep -iE "fee|reward" | head -20
nice -n 19 ionice -c3 ~/polysim-venv/bin/python pastfarm.py /root/pastfarm --wallets /root/farmers/wallets.jsonl.gz
ls -la /root/pastfarm
echo "load $(cut -d' ' -f1-3 /proc/loadavg), free memory $(free -m | awk '/Mem/{print $7}') MB"
