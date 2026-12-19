"""Plan Section 104's results chart from Figure 306 to Figure 305: the generator modulation's text became plan Section
105, after Section 104, with its numbers in reading order, so Figure 305 is the next number after Section 104's
diagrams (Figures 293 to 304) and the modulation takes the numbers after it. Changes the chart's three mentions in
Section 104 of the plan and in section104.md, its row in the archive index, and fig_c104_bench.py's docstring.
Argument: the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
here = Path(__file__).resolve().parent


def rewrite(p, change):
    raw = p.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    s = change(raw.replace("\r\n", "\n"))
    p.write_bytes(s.replace("\n", eol).encode("utf-8"))
    print("edited", p.name)


def section(s):
    for a, b in (("(Figure 306)", "(Figure 305)"), ("![Figure 306]", "![Figure 305]"), ("*Figure 306.", "*Figure 305.")):
        if s.count(a) != 1:
            sys.exit(f"{a!r} is not there once")
        s = s.replace(a, b)
    return s


def plan(s):
    i = s.find("\n## 104. ")
    j = s.find("\n## ", i + 5)
    if i < 0:
        sys.exit("the plan has no Section 104")
    if "Figure 305" in s:
        sys.exit("the plan already has a Figure 305")
    end = len(s) if j < 0 else j
    return s[:i] + section(s[i:end]) + s[end:]


def readme(s):
    a = "| `opt_triage/fig_c104_bench.py` | Figure 306 of plan Section 104"
    if s.count(a) != 1:
        sys.exit("README: the chart's row is not there once")
    s = s.replace(a, "| `opt_triage/fig_c104_bench.py` | Figure 305 of plan Section 104")
    anchor = "| `opt_triage/insert_section104.py` |"
    i = s.find(anchor)
    if i < 0:
        sys.exit("README: the row of insert_section104.py is not there")
    j = s.index("\n", i) + 1
    row = ("| `opt_triage/renumber_c104_figure.py` | Plan Section 104's results chart from Figure 306 to Figure 305, once "
           "the generator modulation's text became Section 105 after it, with numbers in reading order; in the plan, "
           "`section104.md`, this index and `fig_c104_bench.py`. Argument: the repository root. | Historical |\n")
    return s[:j] + row + s[j:]


def docstring(s):
    a = '"""Figure 306 of plan Section 104'
    if s.count(a) != 1:
        sys.exit("fig_c104_bench.py: the docstring is not there once")
    return s.replace(a, '"""Figure 305 of plan Section 104')


rewrite(root / "notes/framework/framework_plan.md", plan)
rewrite(here / "section104.md", section)
rewrite(root / "notes/framework/scripts_archive/README.md", readme)
rewrite(here / "fig_c104_bench.py", docstring)
