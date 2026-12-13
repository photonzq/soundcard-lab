"""Renumber the lock-in history's plan section from 53 to 54, after another section took 53 on main.

In section54.md: the section and subsection numbers, Eqs. (211) to (214) to (222) to (225), Tables 105 to 107 to 106
to 108 and Figures 147 to 149 to 150 to 152 (main's Section 53 ends at Eq. 221, Table 105 and Figure 149). Elsewhere,
"Section 53" becomes "Section 54" in the files of this change only: the gateway's and the page's comments, the
interfaces paragraph, this folder's scripts, and the index rows that begin with `lockin_history/` (another row of the
index names main's Section 53 and is left alone).

Run from the repository's root:  python notes/framework/scripts_archive/lockin_history/renumber_section54.py
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent

EQ = {211: 222, 212: 223, 213: 224, 214: 225}
TABLE = {105: 106, 106: 107, 107: 108}
FIGURE = {147: 150, 148: 151, 149: 152}


def rewrite(path, fn):
    raw = path.read_bytes().decode("utf-8")
    new = fn(raw)
    if new != raw:
        path.write_bytes(new.encode("utf-8"))
        print("rewritten", path.relative_to(ROOT))


def section_text(s):
    s = re.sub(r"(^|\n)(#{2,3}) 53(\.|\b)", lambda m: f"{m.group(1)}{m.group(2)} 54{m.group(3)}", s)
    s = re.sub(r"Section 53\.(\d)", r"Section 54.\1", s)
    s = re.sub(r"\\tag\{(21[1-4])\}", lambda m: "\\tag{%d}" % EQ[int(m.group(1))], s)
    s = re.sub(r"Eqs?\. \((21[1-4])\)", lambda m: m.group(0).replace(m.group(1), str(EQ[int(m.group(1))])), s)
    s = re.sub(r"\((21[1-4])\)", lambda m: "(%d)" % EQ[int(m.group(1))], s)
    s = re.sub(r"Table (10[5-7])", lambda m: "Table %d" % TABLE[int(m.group(1))], s)
    s = re.sub(r"Figure (14[7-9])", lambda m: "Figure %d" % FIGURE[int(m.group(1))], s)
    return s


def section_refs(s):
    return s.replace("Section 53", "Section 54").replace("section53", "section54")


def index_rows(s):
    out = []
    for line in s.split("\n"):
        if line.startswith("| `lockin_history/"):
            line = section_refs(line).replace("Figures 147 to 149", "Figures 150 to 152")
            line = line.replace("Eqs. (211) to (213)", "Eqs. (222) to (224)")
        out.append(line)
    return "\n".join(out)


def figure_script(s):
    s = section_refs(s)
    for a, b in EQ.items():
        s = s.replace(f"Eq. {a}", f"Eq. {b}").replace(f"Eq. ({a})", f"Eq. ({b})")
    return s


rewrite(HERE / "section54.md", section_text)
for rel in ["gateway/src/lockin_disk.h", "gateway/src/lockin_disk.cpp", "gateway/src/files.cpp", "gateway/src/files.h",
            "gateway/src/lockin.cpp", "gateway/src/lockin.h", "gateway/src/main.cpp", "gateway/checks/files_check.cpp",
            "gateway/checks/lockin_disk_check.cpp", "frontend/web/lockin.js", "frontend/checks/lockin_units_check.js",
            "notes/framework/interfaces.md"]:
    rewrite(ROOT / rel, section_refs)
for name in ["gateway_lockin_disk.py", "page_lockin_history.py", "notes_lockin_history.py"]:
    rewrite(HERE / name, section_refs)
rewrite(HERE / "fig_lockin_history.py", figure_script)
rewrite(ROOT / "notes/framework/scripts_archive/README.md", index_rows)
