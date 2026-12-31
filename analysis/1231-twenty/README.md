# 31 December: a real start with $20: how much volume until 14 January, and which bot first?
Asked by linie at 4:57 PM New York. Data: audit-data `live1231b/` (until 31 Dec, 5 PM New York).
- Weighted volume (docs.polymarket.com/trading/volume-tiers): dollars x (1 - price), makers and takers alike, last 30 days. Dublin PrivateLink needs $80,000 from 14 January on ($72,000 to keep it), 48 hours of grace.
- The smallest order is 5 shares, market orders too (docs.polymarket.com/trading/place-orders). Our simulator lets smaller orders by dollars through.
- `hall32.py`: the h bots' windows with their gaps. `twenty.py WINDOWS.pkl N`: h3b's real windows from $20 to $1,000, sized like h10, always 5 shares, or a part of what it owns. `safest.py POS.pkl`: every steady bot with 5 shares a bet: result, worst fall, chance to go broke.
- `pastrisk.py`: 98 stretches of 13 days since September with 5 shares a bet: the noon rule (v4b) against the hourly rule (h3b, h10). `nospeed.py`: v4b's rule with a price 0 to 5 s old.
