"""Writes src/polysim/slowtab.py: the fitted tables of fair.py for the pure-Python version (slowfair.py)."""
import sys; sys.path.insert(0,"/home/user/audit/slow"); import numpy as np, fair, volm
STEP=.05; out=['"""Tables for slowfair.py, fitted on minute candles Jan 2025 - Oct 2026 (Binance spot). Made by mktab.py; do not edit.\n\nseason: variance of each New York half hour of the week (mean 1); b: weights of the log volatilities per horizon;\nabove / touch: chance of a move beyond z forecast standard deviations at the end / at any moment, z in steps of STEP.\n"""\n']
F={c:fair.Fair(s) for c,s in (("btc","BTCUSDT"),("eth","ETHUSDT"),("sol","SOLUSDT"),("xrp","XRPUSDT"))}; f=F["btc"]; hs=sorted(f.emp); g=np.arange(0,8+1e-9,STEP)
out.append(f"WINDOWS = {list(volm.WIN)}\nHORIZONS = {{\"vol\": {[int(h) for h in f.H]}, \"tail\": {hs}}}\nSTEP = {STEP}\n")
def rows(M,nd): return "[\n"+"".join("        ["+", ".join(repr(round(float(x),nd)) for x in r)+"],\n" for r in M)+"    ]"
import textwrap
def wrap(s): return "\n".join(textwrap.fill(l,150,subsequent_indent="         ",break_long_words=False) if len(l)>150 else l for l in s.split("\n"))
t="TABLES = {\n"
for c,f in F.items():
    A=np.stack([np.interp(g,f.emp[h][0],f.emp[h][1]) for h in hs]); T=np.stack([np.interp(g,f.emp[h][0],f.emp[h][2]) for h in hs])
    t+=f'    "{c}": {{\n    "season": [{", ".join(repr(round(float(x),4)) for x in f.se)}],\n    "b": {rows(f.b,5)},\n    "above": {rows(A,5)},\n    "touch": {rows(T,5)},\n    }},\n'
out.append(wrap(t+"}\n")); open("/home/user/polymarket-terminal/src/polysim/slowtab.py","w").write("\n".join(out))
