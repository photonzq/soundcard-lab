"""Adds the rows of `explore_oneoffs.py` and of this script to the frame-drops section of the archive README, before
the row of `readme_frame_drops.py`. Refuses if that row does not occur once or the new row exists already. Keeps the
README's line endings.

    python readme_explore_row.py"""
import sys
from pathlib import Path

README = Path(__file__).resolve().parent.parent / "README.md"
ANCHOR = "| `frame_drops_note/readme_frame_drops.py` |"
NEW = ("| `frame_drops_note/explore_oneoffs.py` | The one-off explorations run inline while the note was built, kept "
       "as subcommands: the Windows records' structure and failed starts (how the Windows figure's arguments were "
       "recovered), the pixel difference of two renders, reduced previews of figures, a file's line endings, and "
       "the line of each table's first citation. | Historical |\n"
       "| `frame_drops_note/readme_explore_row.py` | The row above and this one. | Historical |\n")


def main():
    raw = README.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if "`frame_drops_note/explore_oneoffs.py`" in text:
        sys.exit("the row exists already: nothing written")
    if text.count(ANCHOR) != 1:
        sys.exit(f"the anchor occurs {text.count(ANCHOR)} times: nothing written")
    text = text.replace(ANCHOR, NEW + ANCHOR)
    README.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("two rows written")


if __name__ == "__main__":
    main()
