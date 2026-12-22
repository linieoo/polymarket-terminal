"""Adds f4g (f4e with a wider net) and a1fav.whole_cents=1 to the paper bots' settings. Safe to run twice.  env1222.py data/paper.env"""
import re
import shutil
import sys
import time
from pathlib import Path

path = Path(sys.argv[1])
old = path.read_text()
new = []
if not re.search(r"--param[ =]+['\"]?a1fav\.whole_cents=", old):
    new.append("--param a1fav.whole_cents=1")
if not re.search(r"--bot[ =]+\S+=f4g\b", old):
    spec = re.search(r"--bot[ =]+(\S+)=f4e\b", old)
    params = dict(x.split("=", 1) for x in re.findall(r"--param[ =]+['\"]?f4e\.([^\s'\"\\]+)", old))
    if spec is None or params.get("min_move_bp") is None:
        sys.exit("f4e not found in the settings, nothing changed")
    params |= {"min_move_bp": "3", "to_s_5m": "285"}
    new.append(f"--bot {spec[1]}=f4g " + " ".join(f"--param f4g.{k}={v}" for k, v in params.items()))
if not re.search(r"--bot[ =]+\S+=a1fav\b", old) or len(re.findall(r"(?m)^PAPER_ARGS=", old)) != 1:
    sys.exit("a1fav or PAPER_ARGS not found, nothing changed")
if new:
    shutil.copy2(path, path.with_name(f"paper.env.bak-{time.strftime('%m%d-%H%M%S', time.gmtime())}"))
    text = re.sub(r"(?m)^(PAPER_ARGS=[\"']?)", lambda m: m[1] + " ".join(new) + " ", old, count=1)
    tmp = path.with_name(path.name + ".tmp")
    shutil.copy2(path, tmp)  # keeps the file's mode
    tmp.write_text(text)
    tmp.replace(path)
print("added:", " | ".join(new) or "nothing, it was all there")
