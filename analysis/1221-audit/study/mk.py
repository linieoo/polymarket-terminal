"""Maker simulator on 1 s books + every print + 100 ms nowcast. All prices in Up coordinates.
A resting order: side +1 = bid for Up (fills when somebody sells Up), -1 = offer of Up, i.e. a bid for Down at 1 - price."""
import numba as nb
import numpy as np

# ---- per window inputs, flattened: step grid (100 ms) arrays and prints
@nb.njit(cache=True)
def sim(nw, s0, s1, tms, fair, bb, ba, snap, L_bp, L_bs, L_ap, L_as, p0, p1, pt, pp, pz, pa, left,
        h, requote, lat_ms, size, max_inv, skew, tmin, tmax, min_spread, qfrac, maxfills, one_side, lo, hi, edge_cancel):
    """Returns fills: window, t, side, price, size, fair at fill, left, queue-through flag."""
    out = np.zeros((maxfills, 9)); n = 0
    TICK = .01
    for w in range(nw):
        inv = 0.0
        # one resting order a side: price, remaining, queue ahead, active-from, cancel-at
        px = np.zeros(2); rem = np.zeros(2); qa = np.zeros(2); act = np.zeros(2, np.int64); can = np.zeros(2, np.int64)
        j = p0[w]
        for i in range(s0[w], s1[w]):
            t = tms[i]
            # prints up to now
            while j < p1[w] and pt[j] <= t:
                for k in range(2):
                    if rem[k] <= 0 or pt[j] < act[k] or (can[k] > 0 and pt[j] >= can[k]):
                        continue
                    if k == 0 and pa[j] < 0:       # a sale of Up hits bids
                        thru = pp[j] < px[k] - 1e-9; at = abs(pp[j] - px[k]) < 1e-9
                    elif k == 1 and pa[j] > 0:     # a purchase of Up lifts offers
                        thru = pp[j] > px[k] + 1e-9; at = abs(pp[j] - px[k]) < 1e-9
                    else:
                        continue
                    got = 0.0
                    if thru:
                        got = rem[k]
                    elif at:
                        z = pz[j]
                        u = min(qa[k], z); qa[k] -= u; z -= u
                        got = min(rem[k], z)
                    if got > 0:
                        rem[k] -= got; inv += got if k == 0 else -got
                        if n < maxfills:
                            out[n, 0] = w; out[n, 1] = pt[j]; out[n, 2] = 1 if k == 0 else -1; out[n, 3] = px[k]; out[n, 4] = got
                            out[n, 5] = fair[i]; out[n, 6] = left[i]; out[n, 7] = 1.0 if thru else 0.0; out[n, 8] = ba[i] - bb[i]; n += 1
                j += 1
            for k in range(2):
                if can[k] > 0 and t >= can[k]:
                    rem[k] = 0; can[k] = 0
            f = fair[i]
            # queue ahead cannot be more than what is shown at our price (cancels ahead of us)
            if i > s0[w] and snap[i] != snap[i - 1]:
                r = snap[i]
                for k in range(2):
                    if rem[k] > 0:
                        shown = 0.0
                        for z in range(5):
                            P = L_bp[r, z] if k == 0 else L_ap[r, z]
                            if abs(P - px[k]) < 1e-9:
                                shown = L_bs[r, z] if k == 0 else L_as[r, z]
                        if t - act[k] > 500 and shown < qa[k]:
                            qa[k] = shown
            ok = (not np.isnan(f)) and (not np.isnan(bb[i])) and (not np.isnan(ba[i])) and tmin <= left[i] <= tmax and ba[i] - bb[i] >= min_spread - 1e-9
            for k in range(2):
                tgt = np.nan
                if ok:
                    if k == 0:
                        tgt = np.floor((f - h - skew * inv) / TICK + 1e-6) * TICK
                        tgt = min(tgt, ba[i] - TICK)
                        if inv >= max_inv or (one_side and inv < 0): tgt = np.nan
                        if not (lo <= tgt <= hi): tgt = np.nan
                    else:
                        tgt = np.ceil((f + h - skew * inv) / TICK - 1e-6) * TICK
                        tgt = max(tgt, bb[i] + TICK)
                        if inv <= -max_inv or (one_side and inv > 0): tgt = np.nan
                        if not (1 - hi <= tgt <= 1 - lo): tgt = np.nan
                if rem[k] > 0 and can[k] == 0:
                    bad = np.isnan(tgt) or abs(tgt - px[k]) >= requote * TICK - 1e-9
                    # keep a deeper-in-queue order while it still has edge_cancel
                    if not np.isnan(tgt) and edge_cancel >= 0:
                        e = (f - px[k]) if k == 0 else (px[k] - f)
                        away = (tgt - px[k]) if k == 0 else (px[k] - tgt)   # > 0: we could quote better
                        bad = e < edge_cancel or away >= requote * TICK - 1e-9
                    if bad:
                        can[k] = t + lat_ms
                if rem[k] <= 0 and can[k] == 0 and not np.isnan(tgt):
                    r = snap[i]
                    px[k] = np.round(tgt, 2); rem[k] = size; act[k] = t + lat_ms
                    q = 0.0; deepest = L_bp[r, 4] if k == 0 else L_ap[r, 4]
                    for z in range(5):
                        P = L_bp[r, z] if k == 0 else L_ap[r, z]
                        if abs(P - px[k]) < 1e-9:
                            q = L_bs[r, z] if k == 0 else L_as[r, z]
                    if not np.isnan(deepest) and ((k == 0 and px[k] < deepest) or (k == 1 and px[k] > deepest)):
                        q = 1e9  # deeper than we can see: count only trade-throughs
                    qa[k] = q * qfrac
    return out[:n]
