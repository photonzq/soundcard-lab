"""Appends this work's rows to the scripts archive's index (scripts_archive/README.md): the scope's trace drawn as dots
(interfaces.md, Section 9.13). Argument: the path of README.md.
"""
import sys

SECTION = """
## The scope's trace as lines or as dots (`scope_dots/`, interfaces.md, Section 9.13)

| Script | What it did | Status |
|---|---|---|
| `scope_dots/edit_scope_dots.py` | The Scope panel's list Draw (Lines, the default, or Dots), remembered by the browser; `scopePath` draws each value as a square of 2 px, a minimum-maximum frame's pairs as two dots; `drawScope` passes the choice; three checks in `page_logic_check.js`; `interfaces.md` Section 9.13. Argument: the repository root. | Historical |
| `scope_dots/commit_scope_dots.py` | Commits the change on main in two commits, code and notes, through a private index, each changed file built from HEAD's text by the edit script and each changed block checked to stand in the working file; main moved only from the HEAD read at the start. Arguments: the repository root and the private index's path. | Historical |
| `scope_dots/readme_scope_dots.py` | This section. Argument: this index's path. | Historical |
"""


def main():
    path = sys.argv[1]
    t = open(path, encoding="utf-8", newline="").read()
    if "(`scope_dots/`," in t:
        sys.exit("the section is there already")
    nl = "\r\n" if "\r\n" in t else "\n"
    t = t.rstrip("\r\n") + nl + SECTION.replace("\n", nl)
    open(path, "w", encoding="utf-8", newline="").write(t)
    print("index section appended")


if __name__ == "__main__":
    main()
