"""Adds the folder of Figure 491's PDF, notes/framework/research_records/licences/local/, to the repository's ignore rules,
right after the line of research_records/bluetooth/local/, in the file's own line endings.

Refuses, writing nothing, unless that line occurs once and the new line is absent.

    python edit_gitignore_licences.py GITIGNORE

GITIGNORE is the file's path (the working file, or a copy of HEAD's text for the commit).
"""
import sys

AFTER = "notes/framework/research_records/bluetooth/local/"
LINE = "notes/framework/research_records/licences/local/"


def main():
    path = sys.argv[1]
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    lines = raw.replace("\r\n", "\n").split("\n")
    if LINE in lines:
        sys.exit(f"{path}: the line is there already: nothing written")
    hits = [i for i, ln in enumerate(lines) if ln == AFTER]
    if len(hits) != 1:
        sys.exit(f"{path}: the line to follow occurs {len(hits)} times: nothing written")
    lines.insert(hits[0] + 1, LINE)
    open(path, "w", encoding="utf-8", newline="").write(nl.join(lines))
    print(f"{path}: line added after line {hits[0] + 1}")


if __name__ == "__main__":
    main()
