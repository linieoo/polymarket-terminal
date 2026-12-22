"""Takes bots out of polysim-paper and starts a changed copy of another one, in the settings' one line PAPER_ARGS. Safe to run twice; keeps a backup; everything else stays word for word.

    python3 paperenv.py data/paper.env --stop a1fx,a1fv8,a1fv10 --copy g8=g8f --set g8f.max_book_age_ms=500"""
import argparse
import re
import shlex
import shutil
import sys
import time
from pathlib import Path


def pairs(line: str) -> list[list[str]]:
    """the options with their values, in order ("--isolated" has none)"""
    out: list[list[str]] = []
    for word in shlex.split(line):
        if word.startswith("--"):
            out.append(word.split("=", 1) if word.startswith(("--bot=", "--param=", "--vary=")) else [word])
        elif out and len(out[-1]) == 1:
            out[-1].append(word)
        else:
            sys.exit(f"don't understand {word!r}, nothing changed")
    return out


def owner(option: list[str]) -> str | None:
    """the bot an option belongs to"""
    if option[0] == "--bot":
        return option[1].rsplit("=", 1)[-1]
    if option[0] in ("--param", "--vary"):
        return option[1].split(".", 1)[0]
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("file", type=Path)
    ap.add_argument("--stop", default="")
    ap.add_argument("--copy", default="", help="old=new")
    ap.add_argument("--set", action="append", default=[], help="new.key=value")
    a = ap.parse_args()
    lines = a.file.read_text().splitlines(keepends=True)
    at = [i for i, x in enumerate(lines) if x.startswith("PAPER_ARGS=")]
    if len(at) != 1:
        sys.exit("PAPER_ARGS not found once, nothing changed")
    value = lines[at[0]][len("PAPER_ARGS=") :].strip()
    quote = value[0] if value[:1] in ("'", '"') and value[-1:] == value[:1] else ""
    options = pairs(value.strip(quote) if quote else value)
    bots = {owner(o) for o in options if o[0] == "--bot"}
    stop = {x for x in a.stop.split(",") if x}
    if any(o[0] == "--vary" and owner(o) in stop for o in options):
        sys.exit("one of these bots comes from --vary, nothing changed")
    new = [o for o in options if owner(o) not in stop]
    if a.copy:
        old, name = a.copy.split("=")
        if old not in bots or old in stop:
            sys.exit(f"{old} not found, nothing changed")
        if name not in bots:
            changed = dict(x.split("=", 1) for x in a.set)
            if any(k.split(".", 1)[0] != name for k in changed):
                sys.exit("--set is only for the copy, nothing changed")
            for o in [o for o in options if owner(o) == old]:
                if o[0] == "--bot":
                    new.append(["--bot", o[1].rsplit("=", 1)[0] + f"={name}"])
                elif o[0] == "--param":
                    key, v = o[1].split("=", 1)
                    key = f"{name}.{key.split('.', 1)[1]}"
                    new.append(["--param", f"{key}={changed.pop(key, v)}"])
                else:
                    sys.exit(f"{old} has a --vary, nothing changed")
            new += [["--param", f"{k}={v}"] for k, v in changed.items()]
    text = " ".join(" ".join(o) for o in new)
    if quote == "" and re.search(r"[\"'\\$]", text):
        sys.exit("special characters in the settings, nothing changed")
    if new != options:
        shutil.copy2(a.file, a.file.with_name(f"{a.file.name}.bak-{time.strftime('%m%d-%H%M%S', time.gmtime())}"))
        tmp = a.file.with_name(a.file.name + ".tmp")
        shutil.copy2(a.file, tmp)  # keeps the file's mode
        lines[at[0]] = f"PAPER_ARGS={quote}{text}{quote}\n"
        tmp.write_text("".join(lines))
        tmp.replace(a.file)
    after = [owner(o) for o in new if o[0] == "--bot"]
    print("stopped:", " ".join(sorted(bots - set(after))) or "nothing", "| new:", " ".join(sorted(set(after) - bots)) or "nothing", f"| {len(after)} bots:", " ".join(after))


if __name__ == "__main__":
    main()
