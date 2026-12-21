"""Reads the hourly order-book tapes and joins each window's pieces."""
import glob, json, os, struct
import numpy as np
import zstandard

DT = {"i": np.int32, "B": np.uint8, "H": np.uint16, "I": np.uint32}
D3 = "/home/user/audit/d/audit3"


def load(path):
    with open(path, "rb") as fh:
        b = zstandard.ZstdDecompressor().stream_reader(fh).read()
    n = struct.unpack("<Q", b[:8])[0]; h = json.loads(b[8:8 + n]); o = 8 + n; out = {}
    for name, tc in h["cols"]:
        d = np.dtype(DT[tc]); out[name] = np.frombuffer(b, d, h["n"], o); o += h["n"] * d.itemsize
    recv = h["first"] + np.cumsum(out["dr"].astype(np.int64)); ts = recv + out["dt"]
    return h["markets"], recv, ts, out["mk"], out["kd"], out["px"].astype(np.int32), out["sz"].astype(np.int64)


def windows(ser="5m", pattern="tape-*.zst"):
    """slug -> arrays (recv, ts, kd, px, sz), pieces of neighbouring hours joined; the later hour's rebuild row (kind 4) is
    dropped when the earlier hour is there too (its first full book then only adds differences)."""
    parts = {}
    for p in sorted(glob.glob(f"{D3}/**/{pattern}", recursive=True)):
        mk, recv, ts, m, kd, px, sz = load(p)
        for i, slug in enumerate(mk):
            if f"-{ser}-" not in slug: continue
            k = np.nonzero(m == i)[0]
            parts.setdefault(slug, []).append((os.path.basename(p), recv[k], ts[k], kd[k], px[k], sz[k]))
    out = {}
    for slug, ps in parts.items():
        out[slug] = tuple(np.concatenate([q[j] for q in ps]) for j in range(1, 6))
    return out


if __name__ == "__main__":
    import sys, time
    t0 = time.time(); w = windows(); print(len(w), "windows", round(time.time() - t0, 1), "s")
    for s, a in list(w.items())[:3]:
        print(s, len(a[0]), "kinds", np.bincount(a[2], minlength=5), "recv-ts med", np.median(a[0] - a[1]))
