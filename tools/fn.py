"""Print decompiled functions from decomp/<module>/all.c.
Usage: python tools/fn.py <module> <addr|name|regex> [more...]   (regex: functions whose body matches, names only)
       python tools/fn.py <module> -g <regex>                      list functions whose body matches
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(module):
    src = (ROOT / "decomp" / module / "all.c").read_text(encoding="utf-8", errors="replace")
    parts = re.split(r"\n// ===== (\S+) @ ([0-9a-f]{8}) =====\n", src)
    return {int(parts[i + 1], 16): (parts[i], parts[i + 2]) for i in range(1, len(parts) - 2, 3)}


def main():
    module, args = sys.argv[1], sys.argv[2:]
    funcs = load(module)
    if args and args[0] == "-g":
        rx = re.compile(args[1])
        for a, (name, body) in sorted(funcs.items()):
            if rx.search(body):
                print(f"{a:08x} {name} ({body.count(chr(10))} lines)")
        return
    for q in args:
        q = q.lower().removeprefix("0x").removeprefix("fun_")
        hit = [(a, f) for a, f in funcs.items() if f"{a:08x}" == q.zfill(8) or f[0].lower() == q]
        if not hit:  # address inside a function
            a = int(q, 16)
            hit = [max(((k, f) for k, f in funcs.items() if k <= a), default=None)]
        for a, (name, body) in hit:
            print(f"// ===== {name} @ {a:08x} =====\n{body}")


if __name__ == "__main__":
    main()
