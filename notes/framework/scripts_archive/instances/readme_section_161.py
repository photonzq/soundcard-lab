"""Adds the rows of plan Section 161's scripts after the last row of the index's section for scripts_archive/instances/,
and names Section 161 in that section's heading.

    python readme_section_161.py README

README is the index's path (the working file, or a copy of HEAD's text for the commit). Each anchor must occur once.
"""
import sys

HEADING_OLD = "## Several copies on one computer (`instances/`, plan Section 148)\n"
HEADING_NEW = "## Several copies on one computer (`instances/`, plan Sections 148 and 161)\n"
ANCHOR_START = "| `instances/linux_safe_checks.sh` |"
ROWS = (
    "| `instances/fig_instance_race.py` | Figures 473 to 478 of plan Section 161: the race of two copies started close "
    "together as it runs today, and the cases A (the engine's lock of its instance), B (the launchers' turn), C (the "
    "package check waits for the first engine's name), D1 (Ctrl+C caught from the engine's first step) and D2 (the "
    "check accepts a stop in the engine's start), each with `flow_style.py`'s layout check; the PNGs into "
    "`../figures/`, the PDFs into the ignored `../research_records/instances/local/`. | Reusable |\n"
    "| `instances/section_161.md` | The text of plan Section 161 as inserted. | Historical |\n"
    "| `instances/plan_section_161.py` | Inserts Section 161 after Section 160, the references [LX9] and [LX10] after "
    "[LX8] and [W23] to [W25] after [W22], and a paragraph at the end of Section 148.8 that names Section 161. "
    "Argument: the plan's path. | Historical |\n"
    "| `instances/commit_section_161.py` | Commits Section 161 with its figures, scripts and these rows through a private "
    "index as `scope_interp/commit_case_e_155.py` does, main moved only after `plan_numbers_check.py` has passed on "
    "the new commit. Arguments: the repository root and the private index's path. | Historical |\n"
    "| `instances/readme_section_161.py` | These rows and the section's heading. Argument: this index's path. | "
    "Historical |\n"
)


def main():
    path = sys.argv[1]
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    if "`instances/fig_instance_race.py`" in t:
        sys.exit(f"{path}: the rows are there already")
    if t.count(HEADING_OLD) != 1 or t.count(ANCHOR_START) != 1:
        sys.exit(f"{path}: the heading occurs {t.count(HEADING_OLD)} times, the anchor row {t.count(ANCHOR_START)}")
    t = t.replace(HEADING_OLD, HEADING_NEW)
    start = t.index(ANCHOR_START)
    end = t.index("\n", start) + 1
    t = t[:end] + ROWS + t[end:]
    open(path, "w", encoding="utf-8", newline="").write(t.replace("\n", nl))
    print("rows added to", path)


if __name__ == "__main__":
    main()
