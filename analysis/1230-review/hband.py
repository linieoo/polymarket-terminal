"""Recorded books, by price of the share: first look of a window with a gap in the band, strict measure (coin's move counted from the next look)."""
import io, contextlib, numpy as np
with contextlib.redirect_stdout(io.StringIO()):
    import warnings; warnings.filterwarnings("ignore"); from hbase import Q, c
for m, M in ((.02, .05), (.05, 1.)):
    for l0, l1 in ((40, 50), (7, 40)):
        for lo, hi in ((.5, .55), (.55, .6), (.6, .7), (.7, .8), (.8, .98)):
            f = Q[(Q.gap >= m) & (Q.gap < M) & (Q.left > l0) & (Q.left <= l1) & (Q.ask >= lo) & (Q.ask < hi)].groupby("start").first()
            if len(f) > 4: print(f"gap {100 * m:.0f}-{100 * M:.0f}c, {l0}-{l1} min left, {lo:.2f}-{hi:.2f}: {len(f):3d} windows | our price +10 s {c(f.later1)} | middle +60 s {c(f.mid6)} | raw {c(f.raw)} | hedged {c(f.hedged)}, strict {c(f.hedged1)}")
