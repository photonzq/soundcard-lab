"""Archives this turn's edit scripts and adds the README rows for them and for the aliasing checks and figure. The rows
go into both the working copy (which also holds another session's uncommitted row) and a separate file with the
committed README plus only these rows, for the commit. Run from the repository root."""
import pathlib
import subprocess

SCRATCH = pathlib.Path("<working folder>")  # the folder that held the edit scripts
ARCH = pathlib.Path(r"notes\framework\scripts_archive")
FORBIDDEN = ("Users", "zqiu", "AppData", "My Drive")

for name in ("edit_plan_alias.py", "reflow_sec26.py"):
    t = (SCRATCH / name).read_text(encoding="utf-8")
    for w in FORBIDDEN:
        assert w not in t, (name, w)
    (ARCH / "frontend_edits" / name).write_text(t, encoding="utf-8")
    print("archived", name)

ROW_FIG = ("| `fig_alias.py` | The lock-in's filters at the limit of its rate rule with the offsets that land on 0 Hz after "
           "decimation, and what a zoom spectrum needs against four first-order sections and a 67-tap FIR. | Figure 48 "
           "of Section 26, `framework_alias` |\n")
ROW_CHECK = ("| `lockin_alias_checks.py` | Check runner (seconds) for Section 26: the lock-in's decimation copied from "
             "`engine/src/lockin.cpp`; a residue that lands on 0 Hz becomes a constant error of the size the filter left, "
             "averaging the D values removes it, the bound of the rate rule, folded noise, the synchronous mean's "
             "sidelobe, and a FIR for a zoom. | Printed; `../research_records/lockin_alias_checks_output.txt` |\n")
ROWS_EDIT = ("| `edit_plan_alias.py` | `../framework_plan.md`: Section 26, aliasing when the program decimates, and the "
             "reference [S4]. | Historical |\n"
             "| `reflow_sec26.py` | `../framework_plan.md`: Section 26's paragraphs reflowed so that no inline formula is "
             "split across lines. | Historical |\n")


def add_rows(s):
    def after(anchor, row):
        nonlocal s
        assert s.count(anchor) == 1, anchor
        i = s.index(anchor)
        j = s.index("\n", i) + 1
        s = s[:j] + row + s[j:]
    after("| `fig_dsa.py` |", ROW_FIG)
    after("| `parity_data.py` |", ROW_CHECK)
    after("| `archive_dsa_scripts.py` |", ROWS_EDIT)
    return s


readme = ARCH / "README.md"
raw = readme.read_bytes()
crlf = b"\r\n" in raw
work = add_rows(raw.decode("utf-8").replace("\r\n", "\n"))
readme.write_bytes((work.replace("\n", "\r\n") if crlf else work).encode("utf-8"))
head = subprocess.run(["git", "show", "HEAD:notes/framework/scripts_archive/README.md"], capture_output=True,
                      check=True).stdout.decode("utf-8").replace("\r\n", "\n")
mine = add_rows(head)
(SCRATCH / "README_for_commit.md").write_bytes(mine.encode("utf-8"))  # LF, as git stores it
print("README rows added; commit version written")
