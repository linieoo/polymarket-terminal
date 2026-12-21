"""Price tapes from px-<hour>.csv.zst: what the bots knew at each grid time (Chainlink last tick, exchanges' nowcast)."""
import glob, io, json, os
import numba as nb
import numpy as np
import pandas as pd
import zstandard

D = "/home/user/audit/d"


def zread(p, **kw):
    with open(p, "rb") as f:
        return pd.read_csv(io.BytesIO(zstandard.ZstdDecompressor().stream_reader(f).read()), **kw)


def load_px(pattern="px-*.csv.zst"):
    xs, gam = [], []
    for p in sorted(glob.glob(f"{D}/**/{pattern}", recursive=True)):
        try:
            d = zread(p, dtype=str, keep_default_na=False)
        except Exception as e:
            print("skip", p, e); continue
        g = d[d.src == "gamma"]
        gam.append(g)
        d = d[(d.src != "gamma") & ~((d.src == "cl") & (d.variant != "spot"))]
        code = d.src.map({"cl": 0, "co": 1, "bi": 2})
        x = pd.DataFrame({"src": code, "recv": pd.to_numeric(d.recv_ms, errors="coerce"), "ts": pd.to_numeric(d.ts, errors="coerce"),
                          "px": pd.to_numeric(d.price, errors="coerce")}).dropna()
        xs.append(x)
    x = pd.concat(xs).sort_values("recv", kind="stable")
    g = pd.concat(gam)
    fin = g.variant.str.split("|", expand=True)
    G = pd.DataFrame({"slug": g.ts.values, "k": pd.to_numeric(g.price, errors="coerce").values, "final": pd.to_numeric(fin[0], errors="coerce").values})
    G = G[G.slug.str.contains("btc-updown")]
    K = G.dropna(subset=["k"]).groupby("slug").k.last(); Fi = G.dropna(subset=["final"]).groupby("slug").final.last()
    off = pd.DataFrame({"k": K, "final": Fi})
    return x.src.values.astype(np.int8), x.recv.values.astype(np.int64), x.ts.values.astype(np.int64), x.px.values.astype(float), off


@nb.njit(cache=True)
def grid(src, recv, ts, px, t0, n, step, fresh=1500, amin=30):
    """State at grid times t0 + i*step (events with recv <= t): cl price/ts, co/bi price, nowcast (RefPrice.lead_price)."""
    out = np.full((n, 6), np.nan)  # cl px, cl ts, co, bi, lead, n_lead
    # exchange prints for the gap at the Chainlink observation time
    m = len(src)
    bx = np.zeros((2, 8192)); bt = np.zeros((2, 8192), np.int64); bn = np.zeros(2, np.int64)
    gap = np.zeros(2); gn = np.zeros(2, np.int64)
    last = np.full(3, np.nan); lts = np.zeros(3, np.int64)
    j = 0
    for i in range(n):
        t = t0 + i * step
        while j < m and recv[j] <= t:
            s = src[j]; p = px[j]; q = ts[j]
            if s == 0:
                if q >= lts[0]:
                    last[0] = p; lts[0] = q
                for e in range(2):
                    k = bn[e] - 1; lo = max(0, bn[e] - 8192)
                    while k >= lo and bt[e, k % 8192] > q:
                        k -= 1
                    if k >= lo and q - bt[e, k % 8192] <= 1000:
                        g = p - bx[e, k % 8192]
                        gap[e] = g if gn[e] == 0 else gap[e] + .05 * (g - gap[e])
                        gn[e] += 1
            else:
                e = s - 1
                last[s] = p; lts[s] = q
                bx[e, bn[e] % 8192] = p; bt[e, bn[e] % 8192] = q; bn[e] += 1
            j += 1
        out[i, 0] = last[0]; out[i, 1] = lts[0]; out[i, 2] = last[1]; out[i, 3] = last[2]
        v = 0.0; c = 0
        for e in range(2):
            if not np.isnan(last[e + 1]) and t - lts[e + 1] <= fresh and gn[e] >= amin:
                v += last[e + 1] + gap[e]; c += 1
        out[i, 4] = v / c if c else last[0]; out[i, 5] = c
    return out


def cl_tape(src, ts, px):
    """Chainlink spot by observed second (last value in the second, carried forward up to 5 s)."""
    m = src == 0
    s = pd.Series(px[m], index=(ts[m] // 1000)).groupby(level=0).last().sort_index()
    s = s.reindex(range(s.index.min(), s.index.max() + 1)).ffill(limit=5)
    return s.index[0], s.values
