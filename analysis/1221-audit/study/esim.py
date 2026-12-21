"""Event simulator of one maker bot on the full book tape: queue positions, cancels in time or not, fills at exchange time.
Prices in mils of Up (10 = one cent). Side 0 = our bids for Up, side 1 = our offers of Up (= bids for Down at 1 - price)."""
import numba as nb
import numpy as np

M = 64


@nb.njit(cache=True, inline="always")
def _rec(out, nf, a, b, c, d, e, f, g, h):
    out[nf, 0] = a; out[nf, 1] = b; out[nf, 2] = c; out[nf, 3] = d; out[nf, 4] = e; out[nf, 5] = f; out[nf, 6] = g; out[nf, 7] = h


@nb.njit(cache=True)
def maker(recv, ts, kd, px, sz, tg, fair, start_i, end_i, lat_new, lat_can, h, h_cancel, nlev, step, size, max_inv, skew,
          queue_model, lo, hi, maxf, one_side):
    """out rows: exchange ms, side, price, shares, fair when decided, cause (0 queue, 1 through, 2 crossed), queue ahead left, decision ms"""
    out = np.zeros((maxf, 8)); nf = 0
    B = np.zeros(1001, np.int64); A = np.zeros(1001, np.int64); VB = np.zeros(1001, np.int64); VA = np.zeros(1001, np.int64)
    pend = np.zeros((2, 1001), np.int64)
    os_ = np.zeros(M, np.int64); op = np.zeros(M, np.int64); rem = np.zeros(M); qa = np.zeros(M); beh = np.zeros(M)
    act = np.zeros(M, np.int64); can = np.zeros(M, np.int64); st = np.zeros(M, np.int64)
    at = np.full((2, 101), -1, np.int64)
    n = len(recv); i = 0; j = 0; inv = 0.0; bb = 0; ba = 1000; sent = 0
    for g in range(start_i, end_i):
        t = tg[g]
        while i < n and ts[i] <= t:
            e = ts[i]; k = kd[i]; p = px[i]; z = sz[i]
            for o in range(M):
                if st[o] == 0: continue
                if st[o] == 1 and act[o] <= e:
                    st[o] = 2; qa[o] = B[op[o]] if os_[o] == 0 else A[op[o]]; beh[o] = 0
                if can[o] > 0 and can[o] < e:
                    st[o] = 0; at[os_[o], op[o] // 10] = -1
            if k == 4:
                B[:] = 0; A[:] = 0; pend[:] = 0
            elif k <= 1:
                bk = B if k == 0 else A
                old = bk[p]; bk[p] = z; c = 0.0; d = 0
                if z < old:
                    d = old - z; tr = min(d, pend[k, p]); pend[k, p] -= tr; c = float(d - tr)
                else:
                    d = z - old; pend[k, p] = 0
                if p % 10 == 0 and at[k, p // 10] >= 0:
                    o = at[k, p // 10]
                    if st[o] == 2:
                        if z < old:
                            if c > 0:
                                if queue_model == 0:
                                    b = min(c, beh[o]); beh[o] -= b; qa[o] = max(0.0, qa[o] - (c - b))
                                else:
                                    tot = qa[o] + beh[o]; a_ = c * qa[o] / tot if tot > 0 else 0.0
                                    qa[o] = max(0.0, qa[o] - a_); beh[o] = max(0.0, beh[o] - (c - a_))
                        else:
                            beh[o] += d
                        qa[o] = min(qa[o], float(z))
                if z > old:
                    left = float(z - old)
                    while left > 1e-9:   # best-priced own order on the other side that this new order crosses
                        w = -1
                        for o in range(M):
                            if st[o] == 2 and os_[o] == 1 - k and ((k == 1 and op[o] >= p) or (k == 0 and op[o] <= p)):
                                if w < 0 or (k == 1 and op[o] > op[w]) or (k == 0 and op[o] < op[w]): w = o
                        if w < 0: break
                        f = min(left, rem[w]); rem[w] -= f; left -= f; inv += f if os_[w] == 0 else -f
                        if nf < maxf:
                            _rec(out, nf, e, os_[w], op[w], f, fair[g], 2, qa[w], t); nf += 1
                        if rem[w] <= 1e-9: st[w] = 0; at[os_[w], op[w] // 10] = -1
            else:
                s = 0 if k == 3 else 1
                pend[s, p] += z
                left = float(z)
                while left > 1e-9:
                    w = -1
                    for o in range(M):
                        if st[o] == 2 and os_[o] == s and ((s == 0 and op[o] > p) or (s == 1 and op[o] < p)):
                            if w < 0 or (s == 0 and op[o] > op[w]) or (s == 1 and op[o] < op[w]): w = o
                    if w < 0: break
                    f = min(left, rem[w]); rem[w] -= f; left -= f; inv += f if s == 0 else -f
                    if nf < maxf:
                        _rec(out, nf, e, s, op[w], f, fair[g], 1, qa[w], t); nf += 1
                    if rem[w] <= 1e-9: st[w] = 0; at[s, op[w] // 10] = -1
                if p % 10 == 0 and at[s, p // 10] >= 0:
                    o = at[s, p // 10]
                    if st[o] == 2:
                        u = min(qa[o], left); qa[o] -= u; left -= u
                        f = min(left, rem[o])
                        if f > 0:
                            rem[o] -= f; inv += f if s == 0 else -f
                            if nf < maxf:
                                _rec(out, nf, e, s, p, f, fair[g], 0, qa[o], t); nf += 1
                            if rem[o] <= 1e-9: st[o] = 0; at[s, p // 10] = -1
                        beh[o] = max(0.0, beh[o] - max(0.0, left - f))
            i += 1
        ch = False
        while j < n and recv[j] <= t:
            if kd[j] == 4: VB[:] = 0; VA[:] = 0; bb = 0; ba = 1000
            elif kd[j] == 0:
                q = px[j]; VB[q] = sz[j]
                if sz[j] > 0 and q > bb: bb = q
                elif sz[j] == 0 and q == bb:
                    while bb > 0 and VB[bb] == 0: bb -= 1
            elif kd[j] == 1:
                q = px[j]; VA[q] = sz[j]
                if sz[j] > 0 and q < ba: ba = q
                elif sz[j] == 0 and q == ba:
                    while ba < 1000 and VA[ba] == 0: ba += 1
            j += 1
        for o in range(M):
            if st[o] == 1 and act[o] <= t:
                st[o] = 2; qa[o] = B[op[o]] if os_[o] == 0 else A[op[o]]; beh[o] = 0
            if st[o] != 0 and can[o] > 0 and can[o] <= t:
                st[o] = 0; at[os_[o], op[o] // 10] = -1
        f = fair[g]
        if np.isnan(f) or bb == 0 or ba == 1000:
            for o in range(M):
                if st[o] != 0 and can[o] == 0: can[o] = t + lat_can
            continue
        adj = f * 1000 - skew * inv * 1000
        for s in range(2):
            if s == 0:
                top = int(np.floor((adj - h * 1000) / 10 + 1e-6)) * 10; top = min(top, (ba - 1) // 10 * 10); keep = adj - h_cancel * 1000
                full = inv >= max_inv or (one_side and inv < 0)
            else:
                top = int(np.ceil((adj + h * 1000) / 10 - 1e-6)) * 10; top = max(top, (bb // 10 + 1) * 10); keep = adj + h_cancel * 1000
                full = inv <= -max_inv or (one_side and inv > 0)
            far = 10 * step * (nlev + 1)
            for o in range(M):
                if st[o] == 0 or os_[o] != s or can[o] > 0: continue
                q = op[o]
                if full or (s == 0 and (q > keep or q < top - far)) or (s == 1 and (q < keep or q > top + far)):
                    can[o] = t + lat_can
            if full: continue
            for r in range(nlev):
                q = top - 10 * step * r if s == 0 else top + 10 * step * r
                if q < lo or q > hi: break
                if at[s, q // 10] < 0:
                    for o in range(M):
                        if st[o] == 0:
                            st[o] = 1; os_[o] = s; op[o] = q; rem[o] = size; act[o] = t + lat_new; can[o] = 0; at[s, q // 10] = o; sent += 1
                            break
    return out[:nf], inv, sent
