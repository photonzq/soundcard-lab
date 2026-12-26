r"""One-off edit of notes/framework/webgl_drawing_review.md: the texture store's slots past `count` after the adopted
rebuild (optimisation 2), written into that optimisation's status after a read of 544e98bc against sgramgl.js. `alloc`
at an unchanged size keeps the store as it was, so the slots past `count` keep their old levels; the shader reads no
slot past `count`, so they never show, and anything that comes to read the whole ring needs `alloc` to clear the store.
`sgReduce` writes all F columns of a slot, so a rebuilt slot keeps nothing of its old levels.

    python edit_review_note_store.py NOTE

NOTE is the note's path (the working file, or a copy of HEAD's text for the commit). The anchor must occur once.
"""
import sys

ANCHOR = "that the array of the whole ring is not made: 30 MiB less during a rebuild at this section's $F = 1920$, $C = 4096$.\n"
ADDED = (
    "`sgReduce` writes all $F$ columns of a slot, so a rebuilt slot keeps nothing of its old levels. The slots past\n"
    "`count` keep the levels the store held, since `alloc` at an unchanged size keeps the store as it was; the shader\n"
    "reads no slot past `count`, so they never show, and anything that comes to read the whole ring needs `alloc` to\n"
    "clear the store first.\n"
)


def main():
    path = sys.argv[1]
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    if t.count(ANCHOR) != 1:
        sys.exit(f"{path}: the anchor occurs {t.count(ANCHOR)} times")
    if ADDED in t:
        sys.exit(f"{path}: the sentences are there already")
    t = t.replace(ANCHOR, ANCHOR + ADDED)
    open(path, "w", encoding="utf-8", newline="").write(t.replace("\n", nl))
    print("edited", path)


if __name__ == "__main__":
    main()
