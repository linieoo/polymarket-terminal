"""Event simulator of one maker bot on the full book tape: queue positions, cancels in time or not, fills at exchange time.
Prices in mils of Up (10 = one cent). Side 0 = our bids for Up, side 1 = our offers of Up (= bids for Down at 1 - price).
Exchange rules used: a post-only order that would cross on arrival is rejected; a marketable order is held for the taker delay
(xd ms) and then matched against the book as it is, while resting orders may be cancelled at any time. So a new opposite order
that crosses ours reaches us only xd ms after it appeared, if ours is still there; the rest of a taker order printed at the
same ms hits at once (its delay is over). xd 0: every crossing order hits at once (the old rule)."""
import numba as nb
import numpy as np

M = 64; Q = 8192


@nb.njit(cache=True)
def _hit(st, os_, op, rem, act, can, at, out, nf, maxf, k, p, left, t_seen, t_hit, fairv, dec, qa):
    """a crossing order on side k at price p (size left) meets our opposite orders: best price first"""
    dinv = 0.0
    while left > 1e-9:
        w = -1
        for o in range(M):
            if st[o] == 2 and os_[o] == 1 - k and act[o] <= t_seen and not (can[o] > 0 and can[o] < t_hit) and ((k == 1 and op[o] >= p) or (k == 0 and op[o] <= p)):
                if w < 0 or (k == 1 and op[o] > op[w]) or (k == 0 and op[o] < op[w]): w = o
        if w < 0: break
        f = min(left, rem[w]); rem[w] -= f; left -= f; dinv += f if os_[w] == 0 else -f
        if nf < maxf:
            out[nf, 0] = t_hit; out[nf, 1] = os_[w]; out[nf, 2] = op[w]; out[nf, 3] = f; out[nf, 4] = fairv; out[nf, 5] = 2; out[nf, 6] = qa[w]; out[nf, 7] = dec; nf += 1
        if rem[w] <= 1e-9: st[w] = 0; at[os_[w], op[w] // 10] = -1
    return nf, dinv


@nb.njit(cache=True)
def maker(recv, ts, kd, px, sz, tg, fair, start_i, end_i, lat_new, lat_can, h, h_cancel, nlev, step, size, max_inv, skew,
          queue_model, lo, hi, maxf, one_side, xd, cap):
    """cap[g]: highest price for new bids / lowest for new offers (mils), given as the distance from the edge of the leader's side; 0 none. out rows: exchange ms, side, price, shares, fair when decided, cause (0 queue, 1 through, 2 crossed), queue ahead left, decision ms"""
    out = np.zeros((maxf, 8)); nf = 0
    B = np.zeros(1001, np.int64); A = np.zeros(1001, np.int64); VB = np.zeros(1001, np.int64); VA = np.zeros(1001, np.int64)
    pend = np.zeros((2, 1001), np.int64)
    os_ = np.zeros(M, np.int64); op = np.zeros(M, np.int64); rem = np.zeros(M); qa = np.zeros(M); beh = np.zeros(M)
    act = np.zeros(M, np.int64); can = np.zeros(M, np.int64); st = np.zeros(M, np.int64)
    at = np.full((2, 101), -1, np.int64)
    qt = np.zeros(Q, np.int64); qk = np.zeros(Q, np.int64); qp = np.zeros(Q, np.int64); qz = np.zeros(Q); q0 = np.zeros(Q, np.int64); qh = 0; qn = 0
    n = len(recv); i = 0; j = 0; inv = 0.0; bb = 0; ba = 1000; eb = 0; ea = 1000; sent = 0; rej = 0; lt2 = -1; lt3 = -1
    for g in range(start_i, end_i):
        t = tg[g]
        while True:
            e = ts[i] if i < n and ts[i] <= t else t + 1
            # orders reaching the book, cancels, and held crossing orders that are due before this event
            lim = e if e <= t else t
            for o in range(M):
                if st[o] == 1 and act[o] <= lim:
                    if (os_[o] == 0 and ea <= op[o]) or (os_[o] == 1 and eb >= op[o]): st[o] = 0; at[os_[o], op[o] // 10] = -1; rej += 1; continue
                    st[o] = 2; qa[o] = B[op[o]] if os_[o] == 0 else A[op[o]]; beh[o] = 0
            while qh < qn and qt[qh % Q] <= lim:
                c_ = qh % Q; qh += 1
                nf, di = _hit(st, os_, op, rem, act, can, at, out, nf, maxf, qk[c_], qp[c_], qz[c_], q0[c_], qt[c_], fair[g], t, qa); inv += di
            for o in range(M):
                if st[o] != 0 and can[o] > 0 and can[o] < lim: st[o] = 0; at[os_[o], op[o] // 10] = -1
            if e > t: break
            k = kd[i]; p = px[i]; z = sz[i]
            if k == 4:
                B[:] = 0; A[:] = 0; pend[:] = 0; eb = 0; ea = 1000
            elif k <= 1:
                bk = B if k == 0 else A
                old = bk[p]; bk[p] = z; c = 0.0; d = 0
                if k == 0:
                    if z > 0 and p > eb: eb = p
                    elif z == 0 and p == eb:
                        while eb > 0 and B[eb] == 0: eb -= 1
                else:
                    if z > 0 and p < ea: ea = p
                    elif z == 0 and p == ea:
                        while ea < 1000 and A[ea] == 0: ea += 1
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
                    if xd == 0 or (k == 1 and lt3 == e) or (k == 0 and lt2 == e):
                        nf, di = _hit(st, os_, op, rem, act, can, at, out, nf, maxf, k, p, float(z - old), e, e, fair[g], t, qa); inv += di
                    elif qn - qh < Q:
                        for o in range(M):
                            if st[o] == 2 and os_[o] == 1 - k and ((k == 1 and op[o] >= p) or (k == 0 and op[o] <= p)):
                                c_ = qn % Q; qt[c_] = e + xd; qk[c_] = k; qp[c_] = p; qz[c_] = float(z - old); q0[c_] = e; qn += 1
                                break
            else:
                s = 0 if k == 3 else 1
                if k == 3: lt3 = e
                else: lt2 = e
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
                        out[nf, 0] = e; out[nf, 1] = s; out[nf, 2] = op[w]; out[nf, 3] = f; out[nf, 4] = fair[g]; out[nf, 5] = 1; out[nf, 6] = qa[w]; out[nf, 7] = t; nf += 1
                    if rem[w] <= 1e-9: st[w] = 0; at[s, op[w] // 10] = -1
                if p % 10 == 0 and at[s, p // 10] >= 0:
                    o = at[s, p // 10]
                    if st[o] == 2:
                        u = min(qa[o], left); qa[o] -= u; left -= u
                        f = min(left, rem[o])
                        if f > 0:
                            rem[o] -= f; inv += f if s == 0 else -f
                            if nf < maxf:
                                out[nf, 0] = e; out[nf, 1] = s; out[nf, 2] = p; out[nf, 3] = f; out[nf, 4] = fair[g]; out[nf, 5] = 0; out[nf, 6] = qa[o]; out[nf, 7] = t; nf += 1
                            if rem[o] <= 1e-9: st[o] = 0; at[s, p // 10] = -1
                        beh[o] = max(0.0, beh[o] - max(0.0, left - f))
            i += 1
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
        f = fair[g]
        if np.isnan(f) or bb == 0 or ba == 1000:
            for o in range(M):
                if st[o] != 0 and can[o] == 0: can[o] = t + lat_can
            continue
        adj = f * 1000 - skew * inv * 1000
        for s in range(2):
            if s == 0:
                top = int(np.floor((adj - h * 1000) / 10 + 1e-6)) * 10; top = min(top, (ba - 1) // 10 * 10); keep = adj - h_cancel * 1000
                if cap[g] > 0: top = min(top, cap[g] // 10 * 10)
                full = inv >= max_inv or (one_side and inv < 0)
            else:
                top = int(np.ceil((adj + h * 1000) / 10 - 1e-6)) * 10; top = max(top, (bb // 10 + 1) * 10); keep = adj + h_cancel * 1000
                if cap[g] > 0: top = max(top, 1000 - cap[g] // 10 * 10)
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
    return out[:nf], inv, sent, rej
