# Night of 21-22 December 2026

Research after linie's "keep testing, researching other traders and adding strategies". Data: branch `audit-data`
(wallet trades, order-book tapes, 85 days of Chainlink seconds, all slow and hourly markets). Paths in the scripts are
those of the research container.

| Question | Scripts | Answer |
|---|---|---|
| Which traders have skill? | wm1-6, w_tape, tr1-2 | The price 2-5 s after their buys tells it (rank correlation between halves 0.45), final profit does not |
| Does copying them pay? | ct1, wm5-6 | No, the edge is gone within two seconds |
| Buying old quotes when Binance jumps | jump, jp_sum, taker_tape, edge_all | Only below about 50 ms in total, out of reach from Europe |
| Does 15m lag 5m? | rv15f | No |
| Limit orders that are pulled at jumps | gmk, gmk2 | -2c a share |
| Safe rule: 85 days of exact Chainlink | chainlink/cl90, cl90r, pcal | Leader wrong 2.3 % at z >= 1.5, 0.8 % at z >= 2; formula in `fair.leader_wrong` |
| Better filters or nowcast weights? | chainlink/cl90f, lead90, ld2, mr90, pv1-3 | No |
| above / between markets | slow/ | Favourites days before the end 2-3 % too cheap without Bitcoin's direction; bots v1-v3 |
| "hit" markets, makers, riskless combinations, hedging with perpetuals | slow/hit1, wal_hit, sarb, hsim | No |
| Hourly and 4-hour windows | hr/hr2-hr4, eth1, updown | Favourites 2-4c too cheap in the last four minutes; bots h1, h2, h2b |

The numbers are in `docs/strategies.md` and `docs/slow-markets.md` on main.
