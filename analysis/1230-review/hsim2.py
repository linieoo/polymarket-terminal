"""Details of the bet that follows the gap: only the side bought first or both, how small an addition may be, at most how much."""
import sys, multiprocessing as mp
import hsim; from hsim import *
def kf2(part, least, cap=250., same=True):
    held = {"st": None}
    def f(win, ask, owns, spent):
        return x if (x := min(cap, part * kelly(win, ask) * owns) - spent) >= (least if spent else 5 * ask) else 0.
    return f
J = [("both sides, any addition", .02, 50, 5, .25, 250, False), ("same side, any addition", .02, 50, 5, .25, 250, True), ("same side, $20+", .02, 50, 20, .25, 250, True), ("same side, $20+, 40 min", .02, 40, 20, .25, 250, True), ("same side, $20+, 1/3 Kelly", .02, 50, 20, .33, 250, True), ("same side, $20+, half Kelly", .02, 50, 20, .5, 250, True), ("h9 same side $20+, quarter", .05, 50, 20, .25, 250, True), ("h9 same side $20+, half", .05, 50, 20, .5, 250, True), ("h9 half at once", .05, 50, 1e9, .5, 250, True), ("h9 half at once $500", .05, 50, 1e9, .5, 500, True)]
def one(j):
    n, m, l1, least, part, cap, same = j; R, b = hsim.run(m=m, l0=4, l1=l1, stake=kf2(part, least, cap), same=same); return n, R, b
if __name__ == "__main__":
    with mp.Pool(4) as p:
        for n, R, b in p.imap(one, J): say(n, R, b)
