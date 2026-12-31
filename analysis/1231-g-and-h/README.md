# 31 December: why does g8b climb while the h bots struggle?
Asked by linie on 31 Dec, 4:10 AM New York. Result: docs/strategies.md, "A lucky streak and an ordinary dip". Data: audit-data `live1231/`.
- `cutnow.py`: on the server, cuts the rows since a time, Bitcoin's minutes, health and the newest run's telemetry. `load.py`: puts the rows into tables (pos.pkl, buys.pkl).
- `totals.py`, `hours.py`: profit by bot and day; hour by hour what Bitcoin did, what each h bot bought and how the g bots did next to it.
- `gluck.py`, `gmark.py`: g8b's losers against what its leads and its prices implied; the price seconds after each buy, before and since the streak; results by price paid.
- `hluck.py`, `hfall.py`: the same for the h bots; every bet of h3b since its top.
- `hbooks.py`, `hlive.py`, `perfill.py`: the h bots without Bitcoin's own move after the buy, every single buy (top-ups too). `realh31.py`: the bots' real code on the recorded looks, before and since the top.
- `fade.py`: has the hourly gap itself faded? (no) `dips.py`: how often a flat $250 loses this much. `lead.py`: do bets with a tiny lead lose? (not on past data)
- `regime.py`, `gregime.py`, `gh.py`, `opposite.py`: calm or wild, straight or back and forth, and whether the two rules have opposite days (no).
- `gprice.py`, `g12.py`: g8's rule by price paid and with lower price limits, 1 Nov - 14 Dec.
- `keyset.py`: on the server, checks Gamma's list with a cursor (the record job of the e bots broke at offset 2,100).
