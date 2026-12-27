"""Appends the index's section for scripts_archive/info_focus/ (the information bubble that opened with seven dialogs)
at the end of scripts_archive/README.md.

    python readme_info_focus.py README

README is the index's path (the working file, or a copy of HEAD's text for the commit). The section must not be there.
"""
import sys

SECTION = """
## The information bubble that opened with seven dialogs (`info_focus/`, `ui_audit.md`)

| Script | What it did | Status |
|---|---|---|
| `info_focus/edit_audit_info_focus.py` | The user's report that the gear's Settings dialog opens with an information bubble shown, as a section of `ui_audit.md`: the cause (a dialog's opening focus on an information icon, whose focus shows its bubble), the seven dialogs found by a reading of the markup and the scripts, the two fixes put to the user and the two set aside; given the fix's commit, its fixed status. Arguments: the note's path and, optionally, the commit. | Historical |
| `info_focus/edit_info_focus_fix.py` | The user's choice A: the title of each of the seven dialogs takes the opening focus (`tabindex="-1"` and `autofocus`) in `settings.js`, `index.html`, `generator.html`, `lockin.html`, `refine_ui.js`, `fra_decay.js`, `nyquist_popup.js` and `fra_fit.js`; `info_icons_check.js` checks that no dialog opens with the focus on an icon; interfaces.md Sections 9.3 and 9.10. Arguments: the repository root and, optionally, keys, or `--file PATH KEY` for one key of one file. | Historical |
| `info_focus/commit_info_focus.py` | Commits the fix, each file built from HEAD's text by `edit_info_focus_fix.py --file`, then the note, the scripts and these rows, through a private index as `webgl_review/commit_correctness_fixes.py` does. Arguments: `code` or `notes` (with the fix's commit), the repository root and the private index's path. | Historical |
| `info_focus/readme_info_focus.py` | These rows. Argument: this index's path. | Historical |
"""


def main():
    path = sys.argv[1]
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    if "(`info_focus/`," in t:
        sys.exit(f"{path}: the section is there already")
    t = t.rstrip("\n") + "\n" + SECTION
    open(path, "w", encoding="utf-8", newline="").write(t.replace("\n", nl))
    print("appended to", path)


if __name__ == "__main__":
    main()
