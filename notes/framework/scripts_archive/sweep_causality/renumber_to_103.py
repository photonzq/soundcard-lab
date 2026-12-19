"""Renumbers the sweep-causality section from Section 102 to Section 103, its Eqs. 407 to 414 to 411 to 418 and its
Figure 287 to Figure 292, after it turned out that Section 102, Eqs. 407 to 410, Table 243 and Figures 287 to 291 had
been settled between two other sessions for the lock-in statistics in blocks (plan review claim C18). The section stays
at the plan's end; that Section 102 goes between Section 101 and this one.

What it touches: in framework_plan.md, the section from its heading to the plan's end and the pointer sentence at the
end of Section 46's paragraph on where each harmonic lies; this folder's scripts and ../fig_sweep_harmonics_causality.py;
and, in ../README.md, this folder's section and the figure script's row. In those places every number 407 to 414, 102
and 287 standing alone is mapped (never part of a longer number or a decimal); each match is printed with its context
before anything is written, and --write writes.

Run:  python renumber_to_103.py <repository root> [--write]
"""
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
WRITE = "--write" in sys.argv
ARCHIVE = ROOT / "notes" / "framework" / "scripts_archive"
PLAN = ROOT / "notes" / "framework" / "framework_plan.md"
README = ARCHIVE / "README.md"

MAP = {str(n): str(n + 4) for n in range(407, 415)}
MAP.update({"102": "103", "287": "292"})
NUMBER = re.compile(r"(?<![\d.,])(40[7-9]|41[0-4]|102|287)(?![\d])(?!,\d)")


def remap(text, label):
    def one(m):
        a, b = max(0, m.start() - 30), min(len(text), m.end() + 20)
        print(f"  {label}: ...{text[a:b]!r}... {m.group(1)} -> {MAP[m.group(1)]}")
        return MAP[m.group(1)]
    return NUMBER.sub(one, text)


def read(path):
    raw = path.read_bytes()
    return raw.decode("utf-8").replace("\r\n", "\n"), b"\r\n" in raw


def write(path, text, crlf):
    if WRITE:
        path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))


def main():
    # the plan: the section to its end, and the pointer in Section 46
    t, crlf = read(PLAN)
    head = "\n## 102. A sweep's harmonic responses lie ahead of the linear response without breaking causality\n"
    if t.count(head) != 1:
        raise SystemExit("the section's heading is not found once")
    at = t.index(head)
    pointer = "Section 102 explains what these responses mean, and why their place ahead of the linear"
    if t.count(pointer) != 1:
        raise SystemExit("the pointer is not found once")
    t = t.replace(pointer, remap(pointer, "plan 46"))
    t = t[:at] + remap(t[at:], "plan")
    write(PLAN, t, crlf)
    # the scripts
    for path in sorted((ARCHIVE / "sweep_causality").glob("*.py")) + [ARCHIVE / "fig_sweep_harmonics_causality.py"]:
        if path.name == Path(__file__).name:
            continue
        s, crlf = read(path)
        write(path, remap(s, path.name), crlf)
    # the index: this folder's section and the figure script's row
    r, crlf = read(README)
    sec = "\n## Why a sweep's harmonic responses lie ahead of the linear response without breaking causality"
    if r.count(sec) != 1:
        raise SystemExit("the index's section is not found once")
    at = r.index(sec)
    end = r.find("\n## ", at + len(sec))
    end = len(r) if end < 0 else end
    r = r[:at] + remap(r[at:end], "index") + r[end:]
    row = next(line for line in r.split("\n") if line.startswith("| `fig_sweep_harmonics_causality.py` |"))
    r = r.replace(row, remap(row, "index row"))
    write(README, r, crlf)
    print("written" if WRITE else "dry run: nothing written")


if __name__ == "__main__":
    main()
