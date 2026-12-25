"""Takes bots out of polysim-slow and starts rules again under a new name, in one line of settings. Safe to run twice.

slowenv.py data/slow.env --stop v18,v18b --again v19=v31,v22=v32 --still v11 --new v34,v34b --set v35.all_end_usd=160 --example deploy/vps/slow.env.example"""
import argparse
import shlex
import shutil
import sys
import time
from pathlib import Path


def split(line: str) -> tuple[list[str], dict[str, dict[str, str]]]:
    """SLOW_ARGS as the options of the service and, per bot in order, its parameters."""
    words, rest, bots = shlex.split(line), [], {}
    i = 0
    while i < len(words):
        if words[i] == "--bot":
            bots.setdefault(words[i + 1], {})
        elif words[i] == "--param":
            key, value = words[i + 1].split("=", 1)
            bot, name = key.split(".", 1)
            bots.setdefault(bot, {})[name] = value
        else:
            rest += words[i : i + 2]
        i += 2
    return rest, bots


def join(rest: list[str], bots: dict[str, dict[str, str]]) -> str:
    return " ".join(rest + [x for b, params in bots.items() for x in ("--bot", b, *(y for k, v in params.items() for y in ("--param", f"{b}.{k}={v}")))])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("file", type=Path)
    ap.add_argument("--stop", default="")
    ap.add_argument("--again", default="", help="old=new,old=new: the old one stops, the new one gets its rule")
    ap.add_argument("--still", default="", help="these buy nothing more, but sell or settle what they hold")
    ap.add_argument("--new", default="", help="these come in with their settings from the example file")
    ap.add_argument("--set", default="", help="bot.setting=value,... : other settings for bots that go on")
    ap.add_argument("--example", type=Path)
    a = ap.parse_args()
    text = a.file.read_text()
    lines = text.splitlines(keepends=True)
    at = [i for i, x in enumerate(lines) if x.startswith("SLOW_ARGS=")]
    if len(at) != 1:
        sys.exit("SLOW_ARGS not found once, nothing changed")
    value = lines[at[0]][len("SLOW_ARGS=") :].strip()
    quote = value[0] if value[:1] in "\"'" and value[-1:] == value[:1] else ""
    rest, bots = split(value.strip(quote) if quote else value)
    if join(rest, bots).split() != (value.strip(quote) if quote else value).split():
        print("note: the order of the options changes, not their content")
    before, was = list(bots), {b: dict(p) for b, p in bots.items()}
    if a.new:
        line = next(x for x in a.example.read_text().splitlines() if x.startswith("SLOW_ARGS="))[len("SLOW_ARGS=") :].strip()
        known = split(line.strip("\"'"))[1]
        for b in a.new.split(","):
            if b not in known:
                sys.exit(f"{b} is not in the example, nothing changed")
            bots.setdefault(b, dict(known[b]))
    for b in filter(None, a.still.split(",")):
        if b in bots:
            bots[b]["max_buys"] = "0"
    for x in filter(None, a.set.split(",")):
        key, value_ = x.split("=", 1)
        b, name = key.split(".", 1)
        if b not in bots:
            sys.exit(f"{b} is not in the settings, nothing changed")
        bots[b][name] = value_
    for old, new in (x.split("=") for x in a.again.split(",") if x):
        if new not in bots:
            if old not in bots:
                sys.exit(f"{old} not found in the settings, nothing changed")
            bots[new] = dict(bots[old])
        bots.pop(old, None)
    for b in filter(None, a.stop.split(",")):
        bots.pop(b, None)
    if bots == was:
        print("nothing to do, it was all done")
        return
    lines[at[0]] = f"SLOW_ARGS={quote}{join(rest, bots)}{quote}\n"
    shutil.copy2(a.file, a.file.with_name(f"{a.file.name}.bak-{time.strftime('%m%d-%H%M%S', time.gmtime())}"))
    tmp = a.file.with_name(a.file.name + ".tmp")
    shutil.copy2(a.file, tmp)  # keeps the file's mode
    tmp.write_text("".join(lines))
    tmp.replace(a.file)
    print(f"{len(before)} bots before, {len(bots)} now; out: {' '.join(b for b in before if b not in bots)}; new: {' '.join(b for b in bots if b not in before)}; changed: {' '.join(b for b in bots if b in was and bots[b] != was[b])}")


if __name__ == "__main__":
    main()
