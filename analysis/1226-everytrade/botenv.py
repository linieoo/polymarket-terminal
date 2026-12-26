"""Changes the one line of settings of any of our services (PAPER_ARGS, SLOW_ARGS, FAR_ARGS, REWARDS_ARGS). Safe to run twice.

botenv.py data/paper.env --stop a1,s1 --copy h3b=h9 --set h9.value_edge=0.05 --set h9.usd=250 --unset c3b.features_ms --flag=--carry
botenv.py data/slow.env --stop v1,v2 --new v36,v37 --example deploy/vps/slow.env.example
botenv.py data/slow.env --check deploy/vps/slow.env.example     (same bots, same settings?)
--dry shows what would change and writes nothing."""
import argparse
import shlex
import shutil
import sys
import time
from pathlib import Path

FLAGS = {"--isolated", "--carry", "--record", "--no-align-prices", "--own-models"}  # options without a value


def split(words: list[str]) -> tuple[list[str], dict[str, str], dict[str, dict[str, str]]]:
    """The options of the service, the name of each bot (id -> id or module:Class=id) in order, and the settings of each bot."""
    rest, names, params, i = [], {}, {}, 0
    while i < len(words):
        if words[i] in FLAGS:
            rest.append(words[i])
            i += 1
            continue
        if words[i] == "--bot":
            names[words[i + 1].rsplit("=", 1)[-1]] = words[i + 1]
        elif words[i] == "--param":
            key, value = words[i + 1].split("=", 1)
            bot, name = key.split(".", 1)
            params.setdefault(bot, {})[name] = value
        else:
            rest += words[i : i + 2]
        i += 2
    if lost := set(params) - set(names):
        sys.exit(f"settings for bots that are not there: {lost}")
    return rest, names, {b: params.get(b, {}) for b in names}


def join(rest: list[str], names: dict[str, str], params: dict[str, dict[str, str]]) -> str:
    return " ".join(rest + [x for b, name in names.items() for x in ("--bot", name, *(y for k, v in params[b].items() for y in ("--param", f"{b}.{k}={v}")))])


def read(path: Path) -> tuple[list[str], int, str, str, str]:
    lines = path.read_text().splitlines(keepends=True)
    at = [i for i, x in enumerate(lines) if "_ARGS=" in x and not x.startswith("#")]
    if len(at) != 1:
        sys.exit(f"{path}: not exactly one line of settings, nothing changed")
    key, value = lines[at[0]].split("=", 1)
    value = value.strip()
    quote = value[0] if value[:1] in "\"'" and value[-1:] == value[:1] else ""
    return lines, at[0], key, value.strip(quote) if quote else value, quote


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", type=Path)
    ap.add_argument("--stop", default="", help="these are taken out")
    ap.add_argument("--copy", action="append", default=[], help="old=new: new starts with the settings of old, old goes on")
    ap.add_argument("--new", default="", help="these come in with their settings from the example file")
    ap.add_argument("--set", action="append", default=[], help="bot.setting=value")
    ap.add_argument("--unset", action="append", default=[], help="bot.setting: back to the default")
    ap.add_argument("--flag", action="append", default=[], help="an option of the service without a value, for example --flag=--carry")
    ap.add_argument("--example", type=Path)
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--check", type=Path, help="changes nothing, says where the bots differ from those of this file")
    a = ap.parse_args()
    lines, at, key, value, quote = read(a.file)
    rest, names, params = split(shlex.split(value))
    if a.check:
        _, want_names, want = split(shlex.split(read(a.check)[3]))
        diff = [f"only here: {b}" for b in names if b not in want] + [f"only there: {b}" for b in want if b not in names]
        diff += [f"{b}: {sorted(set(params[b].items()) ^ set(want[b].items()))}" for b in names if b in want and (params[b], names[b]) != (want[b], want_names[b])]
        print(f"{a.file}: {len(names)} bots,", "; ".join(diff) or "the same bots and settings as in the example")
        return
    old_rest, old_names, old = list(rest), dict(names), {b: dict(p) for b, p in params.items()}
    for x in a.copy:
        src, new = x.split("=")
        if new not in names:
            if src not in names:
                sys.exit(f"{src} is not in the settings, nothing changed")
            names[new] = names[src].rsplit("=", 1)[0] + "=" + new if "=" in names[src] else new
            params[new] = dict(params[src])
    if a.new:
        _, _, _, line, _ = read(a.example)
        _, ex_names, ex = split(shlex.split(line))
        for b in a.new.split(","):
            if b not in ex_names:
                sys.exit(f"{b} is not in the example, nothing changed")
            if b not in names:
                names[b], params[b] = ex_names[b], dict(ex[b])
    for x in a.set:
        where, v = x.split("=", 1)
        b, name = where.split(".", 1)
        if b not in names:
            sys.exit(f"{b} is not in the settings, nothing changed")
        params[b][name] = v
    for x in a.unset:
        b, name = x.split(".", 1)
        if b in params:
            params[b].pop(name, None)
    for b in filter(None, a.stop.split(",")):
        names.pop(b, None)
        params.pop(b, None)
    rest += [f for f in a.flag if f not in rest]
    if (rest, names, params) == (old_rest, old_names, old):
        print("nothing to do, it was all done")
        return
    print(f"{len(old_names)} bots before, {len(names)} now\nout: {' '.join(b for b in old_names if b not in names)}\nnew: {' '.join(b for b in names if b not in old_names)}"
          f"\nchanged: {' '.join(b for b in names if b in old and params[b] != old[b])}\noptions: {' '.join(rest)}")
    if a.dry:
        return
    lines[at] = f"{key}={quote}{join(rest, names, params)}{quote}\n"
    shutil.copy2(a.file, a.file.with_name(f"{a.file.name}.bak-{time.strftime('%m%d-%H%M%S', time.gmtime())}"))
    tmp = a.file.with_name(a.file.name + ".tmp")
    shutil.copy2(a.file, tmp)  # keeps the file's mode
    tmp.write_text("".join(lines))
    tmp.replace(a.file)


if __name__ == "__main__":
    main()
