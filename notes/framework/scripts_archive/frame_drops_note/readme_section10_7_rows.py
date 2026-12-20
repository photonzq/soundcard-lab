"""Adds the archive README's rows for Section 10.7 of the frame-drops note (ASIO), before the row of
`readme_frame_drops.py`. Refuses if that row does not occur once or the rows exist already. Keeps the README's line
endings.

    python readme_section10_7_rows.py"""
import sys
from pathlib import Path

README = Path(__file__).resolve().parent.parent / "README.md"
ANCHOR = "| `frame_drops_note/readme_frame_drops.py` |"
ROWS = [
    ("section10_7.md", "The text of the note's Section 10.7, as inserted: ASIO runs above the driver's USB layer, so it "
     "cannot queue more than WASAPI with the same buffer setting, but it bypasses Windows' audio engine, keeps input and "
     "output aligned at the interface, and gives every channel at once.", "Note"),
    ("insert_section10_7.py", "Inserts Section 10.7 before Section 11, adds [FD12] (the driver's history, V4.86.0), "
     "extends [FD1] with the manual's Sections 1.2 and 1.3, and points Section 10.5's digital-loop item to 10.7.",
     "Historical"),
    ("point_section10_7.py", "Names Section 10.7 in Section 10's opening paragraph.", "Historical"),
    ("readme_section10_7_rows.py", "These rows.", "Historical"),
]


def main():
    raw = README.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if "`frame_drops_note/section10_7.md`" in text:
        sys.exit("the rows exist already: nothing written")
    if text.count(ANCHOR) != 1:
        sys.exit(f"the anchor occurs {text.count(ANCHOR)} times: nothing written")
    new = "".join(f"| `frame_drops_note/{p}` | {what} | {status} |\n" for p, what, status in ROWS)
    README.write_bytes(text.replace(ANCHOR, new + ANCHOR).replace("\n", nl).encode("utf-8"))
    print(f"{len(ROWS)} rows written")


if __name__ == "__main__":
    main()
