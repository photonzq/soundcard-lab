"""Resolve the merge of main into the sweeper branch. Main holds earlier copies of the branch's own contract (interfaces.md
Section 26 and 26.6, Section 19.2's pointer), cherry-picked before the branch finished them, so interfaces.md takes the
branch's side of every conflict. The scripts index keeps the branch's rows and adds main's rows the branch lacks.
Files keep their line ends.
Run from the repository root:  python merge_main_sweeper.py
"""
import re

CRLF, LF = "\r\n", "\n"
CONFLICT = re.compile(r"<<<<<<< HEAD\n(.*?)=======\n(.*?)>>>>>>> [^\n]*\n", re.S)


def resolve(path, fn):
    raw = open(path, encoding="utf-8", newline="").read()
    crlf = CRLF in raw
    t = raw.replace(CRLF, LF)
    n = len(CONFLICT.findall(t))
    t = CONFLICT.sub(lambda m: fn(m.group(1), m.group(2)), t)
    assert "<<<<<<<" not in t and ">>>>>>>" not in t, path
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(t.replace(LF, CRLF) if crlf else t)
    print(f"{path}: {n} conflicts resolved")


def union(ours, theirs):
    rows = [r for r in ours.split(LF) if r]
    names = {r.split("|")[1].strip() for r in rows if r.startswith("|")}
    rows += [r for r in theirs.split(LF) if r and r.split("|")[1].strip() not in names]
    return LF.join(rows) + LF


def main():
    resolve("notes/framework/interfaces.md", lambda ours, theirs: ours)
    resolve("notes/framework/scripts_archive/README.md", union)


if __name__ == "__main__":
    main()
