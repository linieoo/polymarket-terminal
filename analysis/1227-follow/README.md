# Following the specialists of slow questions (started 27 December 2026)

Some wallets keep winning in slow repeating questions (Netflix and Billboard charts, film scores, gas price). Is it worth buying the same thing minutes later?

- `specfetch.py OUT` (server): every finished question of $2,000 to $400,000 since January that is neither sport nor coin prices nor temperatures, with all takers' trades and wallets.
- First look on the small questions of `analysis/1227-lead` (`follow.py`, `roll.py`, same data as there): wallets picked from the questions before keep winning in the next ones.
- `specload.py DIR`: tables of trades and questions. `spectest.py`, `run3.py` ... `run22.py`: the study in the order it was done (run13/14: the rule, waits, limits, sizes; run15: looking for mistakes; run17: selling; run18/19: how to keep the record; run21: the control with ordinary wallets; run22: the final numbers with the bots' own record).
- `exprec.py`, `expskill.py`: the bots' own record code over all finished questions (record.db, sig.pkl). `expreplay.py`: the bots' own rules on past trades, a line per bot.
- Result: holds in nearly every kind of question. Write-up: `docs/experts.md` on main, service `polysim-experts`.
