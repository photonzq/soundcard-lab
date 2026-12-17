"""Adds the rows of `section10_6.md`, `insert_section10_6.py` and this script to the frame-drops section of the archive
README, before the row of `readme_frame_drops.py`. Refuses if that row does not occur once or the new rows exist
already. Keeps the README's line endings.

    python readme_section10_6_rows.py"""
import sys
from pathlib import Path

README = Path(__file__).resolve().parent.parent / "README.md"
ANCHOR = "| `frame_drops_note/readme_frame_drops.py` |"
NEW = ("| `frame_drops_note/section10_6.md` | The text of the note's Section 10.6, as inserted: the playback-first start "
       "is decided inside the kernel's driver under Linux and under Windows, so a program's order of starting its "
       "streams cannot give it, and the Windows records give no reason to try. | Note |\n"
       "| `frame_drops_note/insert_section10_6.py` | Inserts Section 10.6 before the note's references, names it in "
       "Section 10's opening paragraph, and appends it to `windows.md`. | Historical |\n"
       "| `frame_drops_note/readme_section10_6_rows.py` | The two rows above and this one. | Historical |\n")


def main():
    raw = README.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if "`frame_drops_note/section10_6.md`" in text:
        sys.exit("the rows exist already: nothing written")
    if text.count(ANCHOR) != 1:
        sys.exit(f"the anchor occurs {text.count(ANCHOR)} times: nothing written")
    text = text.replace(ANCHOR, NEW + ANCHOR)
    README.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("three rows written")


if __name__ == "__main__":
    main()
