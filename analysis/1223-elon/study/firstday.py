"""How normal is the first day of the tweet bots? The same rules started afresh on every day of the past 13 months (Musk): worth at the middle after 18.5 hours, and what became of these same buys at the end.   firstday.py ROWS.pkl"""
import sys, pickle, collections, numpy as np
sys.path.insert(0, "/home/user/ad/analysis/1223-elon/study"); from rules import hs, fee
R = sorted(pickle.load(open(sys.argv[1], "rb")), key=lambda x: x["now"]); N = np.array([x["now"] for x in R]); print(len(R), "rows", sorted(R[0].keys())); g = np.diff(np.unique(N)); print("steps of", np.median(g) / 3600, "h")
def start(s, th, rel, out, hours=18.5):
    pos = {}; last = {}; real = 0.; put = 0.; ends = 0.
    for k in range(np.searchsorted(N, s), np.searchsorted(N, s + hours * 3600)):
        x = R[k]; m = x["m"]
        for i in range(len(m)): last[x["slug"], i] = m[i]
        if x["now"] < x["a"] - 36 * 3600 or x["left"] < 1: continue
        h = hs(m, x["now"], x["a"])
        for i in range(len(m)):
            if not x["fresh"][i]: continue
            for yes in (True, False):
                key = (x["slug"], i, yes); f = x["p"][i] if yes else 1 - x["p"][i]; mid = m[i] if yes else 1 - m[i]
                if out and key in pos:
                    b = mid - h[i]
                    if b - fee(b) >= f + out: sh, c2, w = pos.pop(key); real += sh * (b - fee(b) - c2); ends += sh * (b - fee(b) - c2); put += sh * c2
                    continue
                if key in pos: continue
                c = mid + h[i]
                if not .001 < c < .995: continue
                c2 = c + fee(c)
                if f - c2 < max(th, rel * c2): continue
                pos[key] = (min(20 / c2, 200), c2, (i == x["w"]) == yes)
    v = sum(sh * ((last[s_, i] if y else 1 - last[s_, i]) - c2) for (s_, i, y), (sh, c2, w) in pos.items()); c = sum(sh * c2 for sh, c2, w in pos.values()); ends += sum(sh * (w - c2) for sh, c2, w in pos.values())
    return put + c, real + v, ends
if __name__ == "__main__":
    days = np.arange(N[0] - N[0] % 86400 + 23.5 * 3600, N[-1] - 86400, 86400.)  # from 6:30 PM New York on, as on 23 December
    for name, th, rel, out, now in (("t1 (3c, held)", .03, 0., 0., (263, -17.9)), ("t9 (1c and 25 %, sold at +5c)", .01, .25, .05, (136, -45.2))):
        Z = np.array([start(s, th, rel, out) for s in days]); Z = Z[Z[:, 0] > 40]; q = Z[:, 1] / Z[:, 0]; w = q <= now[1] / now[0]
        print(f"{name}: {len(Z)} past first days, ${np.median(Z[:,0]):.0f} put in (now {now[0]}); after 18.5 h {Z[:,1].mean():+.1f} on average, {100*(Z[:,1]>0).mean():.0f}% up; tenths of the return {' '.join(f'{100*v:+.0f}%' for v in np.percentile(q, (10,25,50,75,90)))}")
        print(f"   as bad as now ({100*now[1]/now[0]:+.0f}%) or worse: {100*w.mean():.0f}% of the days; what these buys had made in the end: after such a day {100*Z[w,2].sum()/max(1,Z[w,0].sum()):+.0f}% of the money ({w.sum()} days, {100*(Z[w,2]>0).mean():.0f}% up), after the other days {100*Z[~w,2].sum()/Z[~w,0].sum():+.0f}%")
