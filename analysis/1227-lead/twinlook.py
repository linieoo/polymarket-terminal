"""One look of the q bots without a bot, on the server (read only): what is asked on both exchanges right now, both sides' prices, and where the gaps are.   twinlook.py [HOW MANY GAPS TO SHOW]"""
import sys, tempfile, time
from pathlib import Path
from polysim.slow import fee_of, fetch_books, side_levels
from polysim.twins import KINDS, TwinBot, TwinPaper
N = int(sys.argv[1]) if len(sys.argv) > 1 else 14; ny = lambda s: time.strftime("%d %b %H:%M", time.gmtime(s - 5 * 3600))
p = TwinPaper(Path(tempfile.mkdtemp()), [TwinBot.make("dry", edge_min=0.99)]); now = time.time(); p.find(now); p.board.update(now, {v[0].other.split("-")[0] for v in p.events.values()})
print("now", ny(now), "New York |", len(p.events), "questions on Polymarket |", len(p.board.asked), "series and", sum(map(len, p.board.events.values())), "markets on Kalshi, asked in", round(time.time() - now, 1), "s")
said = {k: [p.board.chance(t, time.time()) for t in v] for k, v in p.events.items()}; t0 = time.time(); books = fetch_books([x for k, v in p.events.items() if any(said[k]) for t in v for x in (t.yes, t.no)]); print(len(books), "books in", round(time.time() - t0, 2), "s")
gaps, n = [], {}
for kind in KINDS:
    for k, v in sorted(p.events.items(), key=lambda x: x[1][0].end):
        if v[0].kind != kind: continue
        c = [x for x in said[k] if x]; n[kind] = n.get(kind, 0) + 1; got = p.board.events.get(v[0].other, [])
        print(f"{kind:6s} {k[-58:]:58s} ends {ny(v[0].end)}  {v[0].other:28s} {len(got):3d} markets there, {len(c)} of {len(v)} priced, room {sorted(x.high - x.low for x in c)[len(c) // 2] * 100 if c else 0:.0f}c, sum {sum(x.p for x in c):.2f}" + ("" if got else "  <- NO PARTNER"))
        for t, x in zip(v, said[k]):
            if x is None: continue
            for yes in (True, False):
                a = side_levels(books.get(t.yes if yes else t.no), "asks")
                if a:
                    f = (x.p if yes else 1 - x.p) * (1 - KINDS[kind].doubt); gaps.append((f - a[0][0] - fee_of(a[0][0], t.fee_rate), kind, k[-34:], t.name, "Yes" if yes else "No", a[0], f, x))
print("unpriced:", [(t.name, k[-30:]) for k, v in p.events.items() if any(said[k]) for t, x in zip(v, said[k]) if x is None][:12])
E = sorted(gaps, reverse=True); print("gaps:", {c: sum(1 for g in E if g[0] >= c / 100 and g[7].high - g[7].low <= .1) for c in (2, 4, 7, 10)}, "of", len(E), "(from 2, 4, 7, 10 cents on, where Kalshi leaves 10c of room at most)")
for g in E[:N]: print(f"  {100 * g[0]:+5.1f}c {g[1]:6s} {g[2]:34s} {g[3]:18s} {g[4]:3s} offered {g[5][1]:.0f} at {g[5][0]:.3f}, worth {g[6]:.3f}, Kalshi {g[7].low:.3f}-{g[7].high:.3f}")
