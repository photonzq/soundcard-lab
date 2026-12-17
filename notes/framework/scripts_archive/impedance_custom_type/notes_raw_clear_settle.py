"""impedance_plan.md Section 9.4 from section9_4.md (Eq. 32), inserted after Section 9.3; interfaces.md: the lock-in
statistics from settled outputs only (the snapshot's rows 5 to 8 and the statistics' row of Section 8), the impedance
message's `clear` of the device, the impedance_spot note; and this folder's rows in scripts_archive/README.md.
Each replacement must find its text exactly once; refuses to run twice. Run from the repository root.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOTES = Path("notes/framework")

EDITS = [
    ("interfaces.md",
     "| 5, 6 | Mean of $X$, $Y$ over the statistics window | Input channel, harmonic used for lock detection (1) |\n"
     "| 7, 8 | Standard deviation of $X$, $Y$ over the window | Time locked (s), — |\n",
     "| 5, 6 | Mean of $X$, $Y$ over the statistics window, of settled outputs only (for a ratio, its divisor settled too; "
     "impedance_plan.md, Section 9.4); 0 before the first | Input channel, harmonic used for lock detection (1) |\n"
     "| 7, 8 | Standard deviation of $X$, $Y$ over the window, of the same outputs | Time locked (s), — |\n"),
    ("interfaces.md",
     "| Lock-in statistics: mean and standard deviation of $X$ and $Y$ over the window |",
     "| Lock-in statistics: mean and standard deviation of $X$ and $Y$ over the window, of settled outputs only "
     "(impedance_plan.md, Section 9.4) |"),
    ("interfaces.md",
     "`cancel` (code 71); `clear` with `role`;",
     "`cancel` (code 71); `clear` with `role` (`device` from the Sweep panel's Clear, after a question; impedance_plan.md, "
     "Section 9.4);"),
]

README_ROWS = (
    "| `impedance_custom_type/edit_raw_clear.py` | The Impedance page's tick Uncorrected in the results bar (the dashed "
    "trace only while ticked, off by default, kept across reloads) and Clear with its question, the Sweep panel's result "
    "buttons in two rows, and their checks in `impedance_page_check.js` (`impedance_plan.md` Section 9.4). Run from the "
    "repository root. | Historical |\n"
    "| `impedance_custom_type/edit_spot_settle.py` | Spot readings before the lock-in settled discarded: the engine's "
    "statistics from settled outputs only (with the Lock-in page's table showing \"-\" while settling), the Spot panel's "
    "strip chart, table and CSV, the history's spot CSV by the runs' unsettled spans, and the checks in `dsp_checks.cpp` "
    "(a new part, and the tone of the check of statistics kept lengthened), `impedance_check.cpp` (part 6) and "
    "`impedance_page_check.js`. Run from the repository root. | Historical |\n"
    "| `impedance_custom_type/render_bar_clear.py` | A look by eye at the results bar with Uncorrected and the Sweep "
    "panel's result buttons, rendered by headless Edge into a scratch folder. Argument: a scratch folder outside the "
    "repository. | Reusable |\n"
    "| `impedance_custom_type/section9_4.md` | The text of `impedance_plan.md` Section 9.4, as inserted. | Plan |\n"
    "| `impedance_custom_type/notes_raw_clear_settle.py` | Inserts Section 9.4, the rows of `interfaces.md` and these "
    "rows. Run from the repository root. | Historical |\n"
)


def read(p):
    raw = p.read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" if "\r\n" in raw else "\n"


def write(p, t, nl):
    p.write_bytes(t.replace("\n", nl).encode("utf-8"))


def main():
    plan_p = NOTES / "impedance_plan.md"
    plan, pnl = read(plan_p)
    if "### 9.4 " in plan:
        raise SystemExit("Section 9.4 is there already: nothing written")
    iface_p = NOTES / "interfaces.md"
    iface, inl = read(iface_p)
    for _, old, new in EDITS:
        if iface.count(old) != 1:
            raise SystemExit(f"interfaces.md: the text occurs {iface.count(old)} times, expected 1; nothing written:\n{old}")
        iface = iface.replace(old, new)
    at = plan.index("\n## 10. Decisions")
    section = (HERE / "section9_4.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n")
    plan = plan[:at].rstrip("\n") + "\n\n" + section + "\n" + plan[at:]
    readme_p = NOTES / "scripts_archive" / "README.md"
    readme, rnl = read(readme_p)
    anchor = "| `impedance_custom_type/notes_custom_type.py` |"
    i = readme.index(anchor)
    j = readme.index("\n", i) + 1
    readme = readme[:j] + README_ROWS + readme[j:]
    write(iface_p, iface, inl)
    write(plan_p, plan, pnl)
    write(readme_p, readme, rnl)
    print("impedance_plan.md Section 9.4, interfaces.md rows and README rows written")


if __name__ == "__main__":
    main()
