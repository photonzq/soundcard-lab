"""Adds this work's rows to the index's section for scripts_archive/licences/ (plan Section 166), right after the row of
`licences/readme_licences.py`, in the index's own line endings. Refuses, writing nothing, unless that row occurs once
and the first new row is absent.

    python readme_licences_built.py README

README is the index's path (the working file, or a copy of HEAD's text for the commit).
"""
import sys

AFTER = "| `licences/readme_licences.py` |"
ROWS = [
    "| `licences/section166_8.md` | Plan Section 166.8 as committed: the user's choices for the licences in the pages "
    "(copies by each build, a minimal index, a link in the Settings dialog, no source pointer), as built, with its "
    "checks. | Historical |",
    "| `licences/append_166_8.py` | Appends `section166_8.md` at the end of plan Section 166, refusing unless Section "
    "166 occurs once and 166.8 is absent. Argument: the plan's path. | Historical |",
    "| `licences/edit_web_licences.py` | The top `CMakeLists.txt` writing the pages' licenses folder with "
    "`packaging/web_licenses.cmake` and installing it as `web/licenses/`, the Settings dialog's link to its index, "
    "and the two package checks expecting the folder's index, README and renamed texts. Writes nothing unless every "
    "text occurs once. Argument: the repository root. | Historical |",
    "| `licences/commit_web_licences.py` | Commits Section 166.8 with the licences in the pages: the edited files, "
    "`packaging/web_licenses.cmake`, these scripts and these rows, the plan and the index built from HEAD's text by "
    "this work's scripts, as `commit_licences_notes.py` does. Arguments: the repository root and the private index's "
    "path. | Historical |",
    "| `licences/readme_licences_built.py` | These rows. Argument: this index's path. | Historical |",
]


def main():
    path = sys.argv[1]
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    lines = raw.replace("\r\n", "\n").split("\n")
    if ROWS[0] in lines:
        sys.exit(f"{path}: the rows are there already: nothing written")
    hits = [i for i, ln in enumerate(lines) if ln.startswith(AFTER)]
    if len(hits) != 1:
        sys.exit(f"{path}: the row to follow occurs {len(hits)} times: nothing written")
    lines[hits[0] + 1:hits[0] + 1] = ROWS
    open(path, "w", encoding="utf-8", newline="").write(nl.join(lines))
    print(f"{path}: {len(ROWS)} rows added after line {hits[0] + 1}")


if __name__ == "__main__":
    main()
