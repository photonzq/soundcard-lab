"""Appends the index's section for scripts_archive/licences/ (the licences carried by the web pages, plan Section 166) at
the end of scripts_archive/README.md, in the index's own line endings.

    python readme_licences.py README

README is the index's path (the working file, or a copy of HEAD's text for the commit). The section must not be there.
"""
import sys

SECTION = """
## The licences carried by the web pages (`licences/`, plan Section 166)

| Script | What it did | Status |
|---|---|---|
| `licences/section166.md` | Plan Section 166 as committed: what each package contains and which notices it carries (Table 390), how the gateway already serves the files of the pages, the cases for where the texts live, which list a page shows, where the pages show it and the pointer to the source that the GPL asks of a binary, and the questions for the user. | Historical |
| `licences/append_section_166.py` | Appends `section166.md` at the end of the plan, refusing unless the last section is 165 and Section 166 is absent. Argument: the plan's path. | Historical |
| `licences/fig_licences.py` | Figure 491 (`framework_licences_pages`): the licence texts' path, a proposal, drawn with `flow_style.py` and its layout check; PNG to `figures/`, PDF to the ignored `research_records/licences/local/`. | Historical |
| `licences/edit_gitignore_licences.py` | Adds `research_records/licences/local/`, the figure's PDF, to the repository's ignore rules after the folder of `bluetooth/`. Argument: the ignore file's path. | Historical |
| `licences/commit_licences_notes.py` | Commits Section 166, the figure's PNG, these scripts, these rows and the ignore rule, each shared file built from HEAD's text by this work's scripts, as `norm_wav/commit_norm_wav.py` does. Arguments: the repository root and the private index's path. | Historical |
| `licences/readme_licences.py` | These rows. Argument: this index's path. | Historical |
"""


def main():
    path = sys.argv[1]
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    if "(`licences/`," in t:
        sys.exit(f"{path}: the section is there already")
    t = t.rstrip("\n") + "\n" + SECTION
    open(path, "w", encoding="utf-8", newline="").write(t.replace("\n", nl))
    print("appended to", path)


if __name__ == "__main__":
    main()
