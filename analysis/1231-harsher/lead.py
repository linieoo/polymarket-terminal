"""Is PrivateLink a game changer?  How much earlier did each lost order have to be there, and what do 10 to 30 ms change?"""
import pandas as pd, numpy as np
R = pd.read_pickle("races.pkl"); print("order way on paper (ms), 10/50/90%:", R.order_leg_ms.quantile([.1, .5, .9]).round(0).tolist(), "| how old the price was:", R.feed_delay_ms.quantile([.1, .5, .9]).round(0).tolist(), "| seen to matched:", R.race_window_ms.quantile([.1, .5, .9]).round(0).tolist())
rows = []
for b, x in list(R.groupby("bot")) + [("h bots", R[R.bot.str.match(r"^h(3b|6|9|10|11)$")]), ("g bots", R[R.bot.str.startswith("g")]), ("all", R)]:
    if len(x) < 50: continue
    l = x[x.outcome.isin(["LOST", "PARTIAL"])]; w = x[x.outcome == "WON"]
    rows.append({"bot": b, "orders": len(x), "lost or part": len(l), "needed ms (middle)": l.required_lead_ms.median(), **{f"saved by {k} ms": (l.required_lead_ms <= k).sum() for k in (6, 10, 15, 30)}, "15 ms, % of orders": round(100 * (l.required_lead_ms <= 15).sum() / len(x), 1), "30 ms, %": round(100 * (l.required_lead_ms <= 30).sum() / len(x), 1), "won by < 15 ms, %": round(100 * (w.slack_ms < 15).sum() / len(x), 1)})
print(pd.DataFrame(rows).to_string(index=False))
