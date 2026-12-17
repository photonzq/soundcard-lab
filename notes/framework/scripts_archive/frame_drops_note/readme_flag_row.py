"""Adds the rows of `readme_linux_flag_step.py` and of this script to the frame-drops section of the archive README,
before the row of `readme_frame_drops.py`. Refuses if that row does not occur once or the new row exists already.
Keeps the README's line endings.

    python readme_flag_row.py"""
import sys
from pathlib import Path

README = Path(__file__).resolve().parent.parent / "README.md"
ANCHOR = "| `frame_drops_note/readme_frame_drops.py` |"
NEW = ("| `frame_drops_note/readme_linux_flag_step.py` | Step 7 of `engine/README.md`'s Linux machine set-up, the "
       "USB audio driver's `playback_first` flag for the Topping E2x2: the option's two forms by kernel (a number per "
       "card slot with `vid` and `pid` from 5.15 to 6.17, replacing the device's own flags; `VID:PID:flags` text from "
       "6.18, writable while the system runs, adding to them), the file in `/etc/modprobe.d/`, the run-time setting "
       "and re-detection, the check in the driver's debug messages, and how to undo it; also the set-up's "
       "introduction and `BUILDING.md`'s list of optional steps. The kernel facts were read in the driver's source "
       "at v5.14, v5.15, v6.8, v6.12, v6.14 to v6.19 and v7.0. | Historical |\n"
       "| `frame_drops_note/readme_flag_row.py` | The row above and this one. | Historical |\n")


def main():
    raw = README.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if "`frame_drops_note/readme_linux_flag_step.py`" in text:
        sys.exit("the row exists already: nothing written")
    if text.count(ANCHOR) != 1:
        sys.exit(f"the anchor occurs {text.count(ANCHOR)} times: nothing written")
    text = text.replace(ANCHOR, NEW + ANCHOR)
    README.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("two rows written")


if __name__ == "__main__":
    main()
