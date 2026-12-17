"""Inserts Section 10.6 of the frame-drops note (the text of section10_6.md beside this script) at the end of Section
10, before "## References", names it in Section 10's opening paragraph, and appends it to windows.md, the archived
text of Section 10, so that that file stays the section as inserted. Each anchor must occur exactly once and the
section must not exist yet, or nothing is written. Keeps each file's line endings.

    python insert_section10_6.py"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOTE = HERE.parents[1] / "e2x2_frame_drops.md"
WINDOWS = HERE / "windows.md"
SECTION = (HERE / "section10_6.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")

OPEN_OLD = "and Section 10.5 lists the observations that would decide what remains open."
OPEN_NEW = ("Section 10.5 lists the observations that would decide what remains open, and Section 10.6 answers whether the "
            "playback-first start can be had from the program or under Windows.")
REF_ANCHOR = "\n## References\n"


def load(path):
    raw = path.read_bytes()
    return ("\r\n" if b"\r\n" in raw else "\n"), raw.decode("utf-8").replace("\r\n", "\n")


def main():
    nl_n, note = load(NOTE)
    nl_w, win = load(WINDOWS)
    if "### 10.6 " in note or "### 10.6 " in win:
        sys.exit("Section 10.6 exists already: nothing written")
    for text, anchor, name in ((note, OPEN_OLD, NOTE.name), (note, REF_ANCHOR, NOTE.name), (win, OPEN_OLD, WINDOWS.name)):
        if text.count(anchor) != 1:
            sys.exit(f"{name}: {anchor.strip()[:50]!r} occurs {text.count(anchor)} times: nothing written")
    note = note.replace(OPEN_OLD, OPEN_NEW).replace(REF_ANCHOR, "\n" + SECTION + "\n" + REF_ANCHOR)
    win = win.replace(OPEN_OLD, OPEN_NEW).rstrip("\n") + "\n\n" + SECTION + "\n"
    NOTE.write_bytes(note.replace("\n", nl_n).encode("utf-8"))
    WINDOWS.write_bytes(win.replace("\n", nl_w).encode("utf-8"))
    print("Section 10.6 inserted into", NOTE.name, "and", WINDOWS.name)


if __name__ == "__main__":
    main()
