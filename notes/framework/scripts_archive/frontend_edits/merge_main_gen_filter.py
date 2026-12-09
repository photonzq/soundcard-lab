"""Resolve the merge of main into the generator filter's branch (one conflict in each of five files) and renumber the
filter's tables in framework_plan.md after main's new Table 61.

  interfaces.md: main's Sections 23 (the pass-through) and 24 (the scope's persistence) first, then Section 25 (the
      filter on each generator source).
  frontend/README.md: the checks row holds the checks named on either side.
  scripts_archive/README.md: main's rows, then the branch's.
  frontend/gateway.py: the state has both the generator's field and the persistence's.
  engine_diagnostics/dsp_checks.cpp: both includes.
  framework_plan.md, Section 31: Tables 61 and 62 become 62 and 63; interfaces.md Section 25 cites Table 63.

Every file keeps its line ends. With --show it only prints the two versions of the README's checks row.
Run from the repository root:  python merge_main_gen_filter.py [--show]
"""
import re
import sys
from pathlib import Path

ROOT = Path.cwd()
CRLF, LF = "\r\n", "\n"
CONFLICT = re.compile(r"<<<<<<< HEAD\n(.*?)=======\n(.*?)>>>>>>> main\n", re.S)


def read(p):
    raw = open(ROOT / p, encoding="utf-8", newline="").read()
    return raw.replace(CRLF, LF), CRLF in raw


def write(p, s, crlf):
    assert "<<<<<<<" not in s and ">>>>>>>" not in s, p
    with open(ROOT / p, "w", encoding="utf-8", newline="") as f:
        f.write(s.replace(LF, CRLF) if crlf else s)


def resolve(p, fn):
    t, crlf = read(p)
    hits = CONFLICT.findall(t)
    assert len(hits) == 1, (p, len(hits))
    t = CONFLICT.sub(lambda m: fn(m.group(1), m.group(2)), t)
    write(p, t, crlf)
    print("resolved", p)


def checks_row(head, main):
    """The README's checks row: main's text, with every check file named only on the branch's side added."""
    names = lambda s: re.findall(r"`([A-Za-z0-9_]+\.(?:py|js))`", s)
    extra = [n for n in names(head) if n not in names(main)]
    row = main.rstrip(LF)
    if extra:
        assert row.endswith(" |"), row[-40:]
        cell_end = row.rfind(" |")
        cells = row[:cell_end].rsplit(" | ", 1)
        listed = cells[1]
        listed = listed + "".join(f", `{n}`" for n in extra) if listed.rstrip().endswith("`") else listed
        row = cells[0] + " | " + listed + row[cell_end:]
    print("  checks added to the row:", extra)
    return row + LF


def main():
    if "--show" in sys.argv:
        t, _ = read("frontend/README.md")
        h, m = CONFLICT.findall(t)[0]
        print("HEAD:", h)
        print("MAIN:", m)
        return
    resolve("notes/framework/interfaces.md", lambda h, m: m.rstrip(LF) + LF + LF + h)
    resolve("frontend/README.md", checks_row)
    resolve("notes/framework/scripts_archive/README.md", lambda h, m: m + h)
    resolve("frontend/gateway.py", lambda h, m: (
        '             "filter": self._filter_state(), "generator": self._gen_state(),\n'
        '             "persist": {k: v for k, v in self.persist_cfg.items() if k != "ranges"},\n'))
    resolve("notes/framework/scripts_archive/engine_diagnostics/dsp_checks.cpp", lambda h, m: h + m)

    t, crlf = read("notes/framework/framework_plan.md")
    start = t.index("## 31. A filter on each generator source")
    end = t.index(LF + "## References", start)
    sec = t[start:end]
    assert "Table 63" not in sec
    sec = sec.replace("Table 62", "Table 63").replace("Table 61", "Table 62")
    write("notes/framework/framework_plan.md", t[:start] + sec + t[end:], crlf)
    print("framework_plan.md: Section 31's tables are 62 and 63")

    t, crlf = read("notes/framework/interfaces.md")
    old = "with the user's decisions of its Table 62:"
    assert t.count(old) == 1
    write("notes/framework/interfaces.md", t.replace(old, "with the user's decisions of its Table 63:"), crlf)
    print("interfaces.md: Section 25 cites Table 63")


if __name__ == "__main__":
    main()
