"""Inserts Section 10.7 of the frame-drops note (section10_7.md beside this script), on what ASIO can and cannot
change, before Section 11; adds the reference [FD12] (TUSBAudio's revision history, V4.86.0) after the last entry;
extends [FD1] with the manual's Sections 1.2 and 1.3; and points Section 10.5's digital-loop item to Section 10.7.
Each anchor must occur exactly once and Section 10.7 must not exist yet, or nothing is written. Keeps the note's line
endings.

    python insert_section10_7.py"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOTE = HERE.parents[1] / "e2x2_frame_drops.md"
SECTION = (HERE / "section10_7.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")

S11 = "\n## 11. "
FD1_OLD = "version 5.0.0 of 4 December 2020: Section 2.2, page 15"
FD1_NEW = ("version 5.0.0 of 4 December 2020: Section 1.2, page 9 (stereo and multi-channel configurations with as many "
           "channels as the device implements; the ASIO buffer depth set in the control panel; WDM sound devices "
           "configurable, an 8-channel unit for example as 7.1 or as four stereo devices); Section 1.3, page 11 "
           "(optional virtual channels, such as loopback channels, routed inside the driver); Section 2.2, page 15")
LOOP_OLD = "USB channels 3 and 4, which is not established (Section 5.5)."
LOOP_NEW = "USB channels 3 and 4, which is not established (Sections 5.5 and 10.7)."
FD12 = ("- [FD12] Thesycon, TUSBAudio revision history, the vendor's file: V4.86.0 of 19 June 2020 (the ASIO position "
        "jumps forward after a drop-out, \"so position always reflects device stream position\"; after a drop-out, "
        "missed ASIO buffer-switch callbacks are skipped rather than issued in a loop to catch up).\n"
        "  https://www.thesycon.de/usbaudio/TUSBAudio_history.txt")


def main():
    raw = NOTE.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if "### 10.7 " in text:
        sys.exit("Section 10.7 exists already: nothing written")
    for anchor in (S11, FD1_OLD, LOOP_OLD):
        if text.count(anchor) != 1:
            sys.exit(f"{anchor.strip()[:60]!r} occurs {text.count(anchor)} times: nothing written")
    text = text.replace(S11, "\n" + SECTION + "\n" + S11)
    text = text.replace(FD1_OLD, FD1_NEW).replace(LOOP_OLD, LOOP_NEW)
    text = text.rstrip("\n") + "\n" + FD12 + "\n"
    NOTE.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("Section 10.7, [FD12], the extended [FD1] and the pointer in Section 10.5 written to", NOTE.name)


if __name__ == "__main__":
    main()
