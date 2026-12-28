# First settled day of the k, w, q and e bots (28 December 2026)

Result: polymarket-terminal `docs/twins.md`, "The minute in which it begins to rain". Live files: audit-data `live1228/`.

| Script | Does | Expects |
|---|---|---|
| `rain.py`, `rain2.py`, `films.py KIND` | the q bots' bets with results; prices minute by minute around a buy | `live1228/twins` |
| `twv.py` | is a cheap offer still cheap at the next recorded look, and what was it worth 5 min and an hour later? | same |
| `late2.py`, `late3.py` | past trades: buying only what has been cheap for M minutes; where Kalshi stood a minute later (`twinall.py 0`, `twinall.py -60` first) | `1227-lead` data |
| `patient.py` | the settings of q1 to q8 on past trades, at first sight, after 75 s, after 150 s | `1227-lead` data |
| `calib28.py` | wins paid for, expected and won, k and w bots | `live1228/temps`, `live1228/kalshi` |
| `e28.py [BOT]` | e bots: value of every buy, before and after the rule about falls | `live1228/experts` |
