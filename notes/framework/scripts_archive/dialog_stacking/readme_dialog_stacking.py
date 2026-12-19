"""Appends this work's section to the scripts archive's index (scripts_archive/README.md): the floating dialogs above
the sticky button bars. Argument: the path of README.md.
"""
import sys

SECTION = """
## Floating dialogs above the sticky button bars (`dialog_stacking/`, ui_audit.md, last section)

| Script | What it did | Status |
|---|---|---|
| `dialog_stacking/edit_dialog_zindex.py` | `style.css`: `dialog.floating` takes `z-index: 10`, above the sticky button bar (2) and the measurement table's labels (1). Argument: the repository root. | Historical |
| `dialog_stacking/dialog_stacking_check.py` | On each page with a sticky button bar, the Settings dialog opened over the bar's first button in a headless Edge and the element on top at its centre named; a screenshot of the Lock-in page; with `--head`, the style sheet as committed in HEAD. Arguments: the repository root and an output folder. | Reusable |
| `dialog_stacking/commit_paths.py` | Commits the named paths on main through a private index, each blob checked against an ordinary read of the file, main moved only from the HEAD read at the start, the shared index given the new blobs for these paths alone; prints the new commit. Arguments: the repository root, the private index's path, the message and the paths. | Reusable |
| `dialog_stacking/notes_dialog_stacking.py` | `ui_audit.md`: the section on the user's report, its cause, the fix and the check. Argument: the file's path. | Historical |
| `dialog_stacking/readme_dialog_stacking.py` | This section. Argument: this index's path. | Historical |
"""


def main():
    path = sys.argv[1]
    t = open(path, encoding="utf-8", newline="").read()
    if "(`dialog_stacking/`, ui_audit.md" in t:
        sys.exit("the section is there already")
    nl = "\r\n" if "\r\n" in t else "\n"
    t = t.rstrip("\r\n") + nl + SECTION.replace("\n", nl)
    open(path, "w", encoding="utf-8", newline="").write(t)
    print("index section appended")


if __name__ == "__main__":
    main()
