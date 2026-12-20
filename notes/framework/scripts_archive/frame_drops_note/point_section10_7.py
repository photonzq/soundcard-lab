"""Names Section 10.7 (ASIO) in the opening paragraph of the frame-drops note's Section 10. The old text must occur
exactly once, or nothing is written. Keeps the note's line endings.

    python point_section10_7.py"""
import sys
from pathlib import Path

NOTE = Path(__file__).resolve().parents[2] / "e2x2_frame_drops.md"
OLD = ("and Section 10.6 answers whether the playback-first start can be had from the program or under Windows.")
NEW = ("Section 10.6 answers whether the playback-first start can be had from the program or under Windows, and Section "
       "10.7 whether ASIO would do better than WASAPI.")


def main():
    raw = NOTE.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if text.count(OLD) != 1:
        sys.exit(f"the old text occurs {text.count(OLD)} times: nothing written")
    text = text.replace(OLD, NEW)
    NOTE.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("Section 10.7 named in Section 10's opening")


if __name__ == "__main__":
    main()
