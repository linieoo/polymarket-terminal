# 31 December: is real money harsher than paper?
The friend's AI: "on paper Linie's fast bots take 100% of the book without competition, in reality orders will miss or get a worse price". linie wanted the good h bots looked at above all.
Data: audit-data `live1230/`, `live1230b/`, `live1231/`, `live1231b/`, `slow1224/`, `judge1225/` (all buys, races and books of 22 to 31 December) and the past trades of `1230-review/hgap.py` and `1231-twenty/pastrisk.py`.

- `races.py`: won, partial and lost races of every fast bot. Nothing for h3b 17%, h6 25%, h9 27%, h10 13%, h11 26%, g8b 18% of the orders; h3b's $250 orders take 70% of the offer (middle), the others 3 to 21%.
- `feats.py`, `hbuys.py`, `hstay.py`, `hharsh.py`: the h bots' buys against the hourly book (a look every 10 s). About 5 s later 5 shares are still there at our price in 54-73%; bought then: h3b +7.8% instead of +8.0% a dollar, h9 +7.9 / +4.7, h10 +18.5 / +20.6, h11 +17.8 / +17.9, h6 +3.9 / +4.6. Only what nobody took within 5 s: h3b +5.8%.
- `late.py`, `vtape.py`, `vstay.py`: v4b's 37 buys with a tape. Still there after 5 s 64%, after 30 s 42%; the offer moves +0.2c in 5 s, +0.8c in a minute. (247 of its 252 misses are one offer of a single share.)
- `even.py`: cents a share until the paper profit is gone: h10 15.1, h11 12.7, v4b 9.3, h3b 4.6, g12 4.0, g11 3.6, h6 2.5, h9 2.0, g10 1.7, g8 1.3, g8b 1.2.
- `hdear.py`: past trades 1 Sep - 20 Dec, every share 0/1/2/3c dearer, return per dollar: v4b +7.5/+6.2/+4.9/+3.6, h9 +7.0/+5.5/+4.0/+2.5, h11 as it runs +4.2/+2.8/+1.4/+0.1, h10 +3.4/+2.1/+0.7/-0.7, h3b +2.1/+0.5/-1.1/-2.7.
- `harsh.py`, `harsh2.py`: the 13-day stretches from $20, $50, $100 with 5 shares a bet, with dearer shares and missed orders. From $50, 2c dearer and every third order missed: v4b ends at $63 in the middle (under $5 in 0.2%, lost half in 4%), gaps of 5c+ $68 (0.9%, 15%), h3b's rule $48 (10%, 37%).
Limits: a real order carries a price limit, so a worse price shows up as a miss. The books are looked at every 10 s (h) and 5 s (v). How often real orders miss, only real orders can tell.

## Is PrivateLink a game changer? (5:18 PM New York, same day)
- `lead.py`: how much earlier each late order had to be there (`required_lead_ms`). 1,135 of 5,112 orders late or partly filled, 76 ms in the middle (h bots 152, g bots 73). The paper orders need 41 ms to the exchange; from Dublin over the public line about 12 (28 less): 4.0% of all orders saved (h 2.9%, g 4.1%), with PrivateLink about 6 (36 less): 5.5% (h 3.7%, g 5.9%).
- With 150 ms to the exchange instead of 41, another 3 to 9% of the orders would be late (g12 18% of only 40).
- g12's stake: 600 bets drawn from g8b's 505 bets at 95c or less: 5% of the balance a bet: deepest fall 19% in the middle (23% if a share costs 1c more), 10%: 36% (42%).
