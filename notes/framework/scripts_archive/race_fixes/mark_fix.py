"""Marks one finding of race_audit.md's Table 6 with its new status, and adds rows for the fix's scripts to the section
on the race fixes in notes/framework/scripts_archive/README.md (the section is created on first use).
Usage: python mark_fix.py <repository root> RACE-N "status text" [SCRIPT "what it did"] ...
SCRIPT is the path under race_fixes/."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
finding, status = sys.argv[2], sys.argv[3]
rows = list(zip(sys.argv[4::2], sys.argv[5::2]))
TITLE = "## The fixes of the race audit (`race_fixes/`, `../race_audit.md`)"


def rewrite(rel, fn):
    p = root / rel
    raw = p.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    s = fn(raw.decode("utf-8").replace("\r\n", "\n"))
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


def mark(s):
    lines = s.split("\n")
    t6 = [i for i, l in enumerate(lines) if l.startswith("*Table 6.")]
    if len(t6) != 1:
        raise SystemExit(f"Table 6's caption found {len(t6)} times")
    hits = [i for i, l in enumerate(lines) if i > t6[0] and l.startswith(f"| {finding} | ")][:1]
    if len(hits) != 1:
        raise SystemExit(f"{finding}: {len(hits)} rows in Table 6")
    lines[hits[0]] = f"| {finding} | {status} |"
    return "\n".join(lines)


def add_rows(s):
    if TITLE not in s:
        s = (s.rstrip("\n") + "\n\n" + TITLE + "\n\n"
             "Each fix is committed on its own, and its row in Table 6 of race_audit.md says where it stands; "
             "`mark_fix.py` writes that row and these rows.\n\n"
             "| Script | What it did | Status |\n|---|---|---|\n")
    start = s.index(TITLE)
    nxt = s.find("\n## ", start + len(TITLE))
    end = len(s) if nxt == -1 else nxt
    head, tail = s[:end].rstrip("\n"), s[end:]
    for name, what in rows:
        if f"| `race_fixes/{name}` |" not in head:
            head += f"\n| `race_fixes/{name}` | {what} | Historical |"
    return head + "\n" + ("\n" + tail.lstrip("\n") if tail else "")


rewrite("notes/framework/race_audit.md", mark)
if rows:
    rewrite("notes/framework/scripts_archive/README.md", add_rows)
print(finding, "marked;", len(rows), "rows")
