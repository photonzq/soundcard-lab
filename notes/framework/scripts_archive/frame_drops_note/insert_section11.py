"""Inserts Section 11 of the frame-drops note (section11.md beside this script) before the note's "## References",
appends the reference entries FD9 to FD11 (references_section11.md) after the last entry, and adds one sentence to
Section 1 that points to Section 11. Refuses if section11.md still holds its placeholder, if Section 11 exists already,
or if an anchor does not occur exactly once; then nothing is written. Keeps the note's line endings.

    python insert_section11.py"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOTE = HERE.parents[1] / "e2x2_frame_drops.md"
SECTION = (HERE / "section11.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")
REFS = (HERE / "references_section11.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")

INTRO_OLD = ("Section 10 asks\nwhether the findings carry over to Windows, where such drops happen more rarely but do "
             "happen.")
INTRO_NEW = ("Section 10 asks\nwhether the findings carry over to Windows, where such drops happen more rarely but do "
             "happen, and Section 11 records a second, critical reading of the mechanism, which finds the host's USB "
             "timing not excluded and the slips' decay better described as a change of state after the first later "
             "slip.")
REF_HEADING = "\n## References\n"


def main():
    if "PLACEHOLDER" in SECTION:
        sys.exit("section11.md still holds its placeholder: nothing written")
    raw = NOTE.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if "\n## 11. " in text:
        sys.exit("Section 11 exists already: nothing written")
    for anchor in (INTRO_OLD, REF_HEADING):
        if text.count(anchor) != 1:
            sys.exit(f"{anchor.strip()[:60]!r} occurs {text.count(anchor)} times: nothing written")
    text = text.replace(INTRO_OLD, INTRO_NEW)
    text = text.replace(REF_HEADING, "\n" + SECTION + "\n" + REF_HEADING)
    text = text.rstrip("\n") + "\n" + REFS + "\n"
    NOTE.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("Section 11, its references and the pointer in Section 1 written to", NOTE.name)


if __name__ == "__main__":
    main()
