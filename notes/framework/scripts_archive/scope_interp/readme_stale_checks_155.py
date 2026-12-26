"""Inserts the rows of the stale checks' fixes (plan Section 155.12) into the scripts archive's index
(scripts_archive/README.md), after the row of scope_interp/readme_live_checks_155.py. Argument: the path of README.md.
"""
import sys

AFTER = "| `scope_interp/readme_live_checks_155.py` | These rows. Argument: this index's path. | Historical |"
ROWS = [
    "| `scope_interp/edit_stale_checks.py` | Three checks that failed in plan Section 155.12's live runs for reasons "
    "of their own, fixed as the user asked: the count of header links held to the eleven pages in "
    "`all_pages_render_check.py` and `page_render_check.py`, and `preset_live_check.py`'s patterns matched against "
    "the inputs of the mode's kind, as the gateway's `load_audio` looks among them. Argument: the repository root. "
    "| Historical |",
    "| `scope_interp/section_155_12_addendum.md` | The paragraph added to plan Section 155.12 on those fixes, as "
    "inserted. | Historical |",
    "| `scope_interp/plan_155_12_addendum.py` | Inserts that paragraph at the end of Section 155.12. Argument: the "
    "plan's path. | Historical |",
    "| `scope_interp/commit_stale_checks_155.py` | Commits the fixes and then the notes in two commits, as "
    "`scope_interp/commit_live_checks_155.py` does. Arguments: the repository root and the private index's path. "
    "| Historical |",
    "| `scope_interp/readme_stale_checks_155.py` | These rows. Argument: this index's path. | Historical |",
]


def main():
    path = sys.argv[1]
    t = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in t else "\n"
    lines = t.split(nl)
    if ROWS[0] in lines:
        sys.exit("the rows are there already")
    at = [i for i, s in enumerate(lines) if s == AFTER]
    if len(at) != 1:
        sys.exit("the row to insert after is not there once")
    lines[at[0] + 1:at[0] + 1] = ROWS
    open(path, "w", encoding="utf-8", newline="").write(nl.join(lines))
    print("rows inserted after line", at[0] + 1)


if __name__ == "__main__":
    main()
