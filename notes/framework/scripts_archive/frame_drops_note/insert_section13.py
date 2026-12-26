"""Inserts Section 13 of the frame-drops note (section13.md beside this script), on a driver of one's own for the E2x2
under Windows, before the note's references; appends the references [FD13] to [FD19] (references_section13.md); and
names Section 13 in Section 1's opening paragraph and in a bullet of its findings. Each anchor must occur exactly once
and Section 13 must not exist yet, or nothing is written. Keeps the note's line endings.

    python insert_section13.py"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOTE = HERE.parents[1] / "e2x2_frame_drops.md"


def read(name):
    return (HERE / name).read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")


SECTION = read("section13.md")
REFERENCES = read("references_section13.md")

REFS_HEADING = "\n## References\n"
INTRO_OLD = "Section 12 records the slip test through ASIO under Windows.\n"
INTRO_NEW = ("Section 12 records the slip test through ASIO under Windows, and Section 13 asks whether a driver of one's\n"
             "own could give Windows what the flag gives Linux.\n")
BULLET_ANCHOR = "  in the first minute, and the ASIO position never jumped (Section 12).\n"
BULLET = (
    "- **A driver of one's own is possible under Windows, but the records point first at the queue.** A program can\n"
    "  start the E2x2's streams in one frame and size its playback from the capture itself through the libusbK or UsbDk\n"
    "  driver, not through WinUSB, whose writes fill every packet to the endpoint's maximum. ASIO4ALL and other\n"
    "  universal ASIO drivers sit above Topping's driver and change nothing at the USB layer, and Microsoft's coming\n"
    "  low-latency class driver, not yet released, starts and queues the streams as Linux's flag does. The Windows\n"
    "  records show none of the slips that the flag ended, and their playback silences fit a queue that ran empty,\n"
    "  which Topping's driver sizes from its buffer setting, so a slip test with a larger buffer comes first\n"
    "  (Section 13).\n")


def main():
    raw = NOTE.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if "\n## 13. " in text or "[FD13]" in text:
        sys.exit("Section 13 or [FD13] exists already: nothing written")
    for anchor in (REFS_HEADING, INTRO_OLD, BULLET_ANCHOR):
        if text.count(anchor) != 1:
            sys.exit(f"{anchor.strip()[:60]!r} occurs {text.count(anchor)} times: nothing written")
    text = text.replace(REFS_HEADING, "\n" + SECTION + "\n" + REFS_HEADING)
    text = text.replace(INTRO_OLD, INTRO_NEW)
    text = text.replace(BULLET_ANCHOR, BULLET_ANCHOR + BULLET)
    text = text.rstrip("\n") + "\n" + REFERENCES + "\n"
    NOTE.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("Section 13, [FD13] to [FD19] and the pointers in Section 1 written to", NOTE.name)


if __name__ == "__main__":
    main()
