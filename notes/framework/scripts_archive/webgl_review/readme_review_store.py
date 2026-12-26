"""Adds the rows of the store follow-up (edit_review_note_store.py, commit_review_store.py and this script) after the
row of readme_webgl_review.py in scripts_archive/README.md.

    python readme_review_store.py README

README is the index's path (the working file, or a copy of HEAD's text for the commit). The anchor must occur once.
"""
import sys

ANCHOR_START = "| `webgl_review/readme_webgl_review.py` |"
ROWS = (
    "| `webgl_review/edit_review_note_store.py` | The texture store's slots past `count` written into the status of the "
    "review note's optimisation 2 after a read of the rebuild against `sgramgl.js`: `alloc` at an unchanged size keeps "
    "the store, so those slots keep old levels that the shader never reads; anything that comes to read the whole ring "
    "needs `alloc` to clear the store. Argument: the note's path. | Historical |\n"
    "| `webgl_review/commit_review_store.py` | Commits that paragraph and these rows as `webgl_review/commit_webgl_review.py` "
    "commits the notes. Arguments: the repository root and the private index's path. | Historical |\n"
    "| `webgl_review/readme_review_store.py` | These rows. Argument: this index's path. | Historical |\n"
)


def main():
    path = sys.argv[1]
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    if t.count(ANCHOR_START) != 1:
        sys.exit(f"{path}: the anchor row occurs {t.count(ANCHOR_START)} times")
    if "`webgl_review/edit_review_note_store.py`" in t:
        sys.exit(f"{path}: the rows are there already")
    start = t.index(ANCHOR_START)
    end = t.index("\n", start) + 1
    t = t[:end] + ROWS + t[end:]
    open(path, "w", encoding="utf-8", newline="").write(t.replace("\n", nl))
    print("rows added to", path)


if __name__ == "__main__":
    main()
