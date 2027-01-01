import zstandard,io,pandas as pd,sys,glob
D="/home/user/r39/live0101b/"
def rd(p): return pd.read_csv(io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(open(p,"rb")),"utf8"),low_memory=False)
def allof(k): return pd.concat([rd(p).assign(run=p.split(k+"-")[1][:15]) for p in sorted(glob.glob(D+k+"-*.zst"))],ignore_index=True)
