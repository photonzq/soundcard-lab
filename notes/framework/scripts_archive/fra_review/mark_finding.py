"""Marks a finding's "Where it stands" cell in Table R1 of fra_impulse_review.md and adds rows for its scripts to the
section on the review in notes/framework/scripts_archive/README.md (the section is created on first use).
Usage: python mark_finding.py <repository root> N "status text" [SCRIPT "what it did"] ...
N is the finding's number (1 to 8); SCRIPT is the path under fra_review/."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
number, status = sys.argv[2], sys.argv[3]
rows = list(zip(sys.argv[4::2], sys.argv[5::2]))
TITLE = "## The FRA impulse review checked against the code and its findings fixed (`fra_review/`, `../fra_impulse_review.md`)"


def rewrite(rel, fn):
    p = root / rel
    raw = p.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    s = fn(raw.decode("utf-8").replace("\r\n", "\n"))
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


def mark(s):
    lines = s.split("\n")
    cap = [i for i, l in enumerate(lines) if l.startswith("*Table R1.")]
    if len(cap) != 1:
        raise SystemExit(f"Table R1's caption found {len(cap)} times")
    hits = [i for i, l in enumerate(lines) if i > cap[0] and l.startswith(f"| {number}. ")][:1]
    if not hits:
        raise SystemExit(f"finding {number}: no row in Table R1")
    cells = lines[hits[0]].split(" | ")
    if len(cells) != 4:
        raise SystemExit(f"finding {number}: {len(cells)} cells")
    cells[3] = status + " |"
    lines[hits[0]] = " | ".join(cells)
    return "\n".join(lines)


def add_rows(s):
    if TITLE not in s:
        s = (s.rstrip("\n") + "\n\n" + TITLE + "\n\n"
             "Each fix is committed on its own, and its row in Table R1 of fra_impulse_review.md says where it stands; "
             "`mark_finding.py` writes that row and these rows.\n\n"
             "| Script | What it did | Status |\n|---|---|---|\n")
    start = s.index(TITLE)
    nxt = s.find("\n## ", start + len(TITLE))
    end = len(s) if nxt == -1 else nxt
    head, tail = s[:end].rstrip("\n"), s[end:]
    for name, what in rows:
        if f"| `fra_review/{name}` |" not in head:
            head += f"\n| `fra_review/{name}` | {what} | Historical |"
    return head + "\n" + ("\n" + tail.lstrip("\n") if tail else "")


rewrite("notes/framework/fra_impulse_review.md", mark)
if rows:
    rewrite("notes/framework/scripts_archive/README.md", add_rows)
print("finding", number, "marked;", len(rows), "rows")
