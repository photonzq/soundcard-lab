"""Brings the explanation in step 7 of engine/README.md's Linux machine set-up (the E2x2's playback_first flag) into
line with Section 11 of the frame-drops note: the slips no longer read as the firmware's doing alone, the queue that the
flag keeps is named as the other thing it changes, and the queue without the flag is about one transfer (the note's
Section 11.5), not two to four. The old text must occur exactly once, or nothing is written. Keeps the file's line
endings.

    python readme_step7_revise.py"""
import sys
from pathlib import Path

README = Path(__file__).resolve().parents[4] / "engine" / "README.md"

OLD = """that the FRA and the generator's trigger share moves (e2x2_frame_drops.md, Sections 1 and 5). The interface's
firmware does this when Linux's USB audio driver starts the playback after the first captured packets, as it does by
default for an interface of the E2x2's kind. The driver's flag `playback_first` starts the playback with the capture
instead and keeps about 12 ms of playback queued ahead of the bus, where 2 to 4 ms are queued without it. With the flag"""
NEW = """that the FRA and the generator's trigger share moves (e2x2_frame_drops.md, Sections 1 and 5). It happens when Linux's
USB audio driver starts the playback after the first captured packets and keeps only about one transfer of 1 ms queued
ahead of the bus, as it does by default for an interface of the E2x2's kind; whether the interface's firmware or the
timing of the computer's USB controller then lets the device's playback buffer run dry is open (e2x2_frame_drops.md,
Section 11). The driver's flag `playback_first` starts the playback with the capture instead and keeps about 12 ms of
playback queued ahead of the bus for the whole stream. With the flag"""


def main():
    raw = README.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if text.count(OLD) != 1:
        sys.exit(f"the old text occurs {text.count(OLD)} times: nothing written")
    README.write_bytes(text.replace(OLD, NEW).replace("\n", nl).encode("utf-8"))
    print("step 7 revised in", README)


if __name__ == "__main__":
    main()
