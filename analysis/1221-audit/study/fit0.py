"""Build the week's price arrays: Chainlink by second, the nowcast every 100 ms and 1 s, official numbers."""
import numpy as np, pandas as pd, time
from pxlib import load_px, grid, cl_tape
t0 = time.time()
src, recv, ts, px, off = load_px()
print("rows", len(src), "cl", (src == 0).sum(), pd.to_datetime(recv[[0, -1]], unit="ms"), round(time.time() - t0), "s")
s0, tape = cl_tape(src, ts, px)
a = (recv[0] // 1000 + 60) * 1000; n = int((recv[-1] - a) // 1000)
g1 = grid(src, recv, ts, px, a, n, 1000)
g01 = grid(src, recv, ts, px, a, n * 10, 100)
np.savez("px.npz", s0=s0, tape=tape, a=a, g1=g1.astype(np.float64), lead01=g01[:, 4].astype(np.float64), cl01=g01[:, 0].astype(np.float64))
off.to_pickle("off.pkl")
print("tape", len(tape), "gaps", np.isnan(tape).sum(), "windows", len(off), "with final", off.final.notna().sum(), round(time.time() - t0), "s")
