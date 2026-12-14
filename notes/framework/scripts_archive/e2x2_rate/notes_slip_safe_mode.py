"""Adds to plan Section 72.5 of framework_plan.md what the published sources say about the safe mode of Thesycon's
driver (the history's additional USB OUT buffer, which adds latency to the OUT path, and Mackie's description of the
safe mode in its build of the same driver), with reference [U15] after [U14], the last entry. Each anchor must occur
exactly once.

    python notes_slip_safe_mode.py <framework_plan.md>"""
import sys
from pathlib import Path

OLD = """since version 4.30 the control panel's buffer is the ASIO buffer, mapped to a number of USB buffers, and that an
additional USB OUT buffer can be added [U9]."""
NEW = """since version 4.30 the control panel's buffer is the ASIO buffer, mapped to a number of USB buffers, and that an
additional USB OUT buffer can be added, which "adds extra latency to the OUT path" [U9]. Mackie's instructions for its
build of the same driver describe the safe mode as letting one processing interval of the driver run into the next
[U15]. Read together, the two suggest that the safe mode adds that OUT buffer: one more buffer of playback queued in the
driver ahead of the USB transfers, at the cost of one buffer of output latency. Neither Topping nor Thesycon says so,
and the device's own FIFO (lib_xua's rule above) cannot see the setting, which stays in the host."""

U14_TAIL = """  pages are images; read rendered. https://download.topping.pro/downloads/e2x2.pdf (linked from
  https://topping.pro/download/onxeZd)
"""
U15 = """- [U15] Mackie, USB Driver Installation Instructions (for Mackie's USB audio driver, a build of Thesycon's driver),
  page 4, "SAFE MODE" (the driver "tolerates that a processing interval extends and overlaps with the next interval").
  https://mackie.com/img/file_resources/USB%20Driver%20Installation%20Instructions.pdf
"""


def main():
    path = Path(sys.argv[1])
    text = path.read_text(encoding="utf-8")
    for old in (OLD, U14_TAIL):
        n = text.count(old)
        if n != 1:
            sys.exit(f"anchor found {n} times: {old[:60]!r}")
    if "- [U15]" in text:
        sys.exit("[U15] is already there")
    if not text.endswith(U14_TAIL):
        sys.exit("[U14] is not the last entry")
    text = text.replace(OLD, NEW).replace(U14_TAIL, U14_TAIL + U15)
    path.write_text(text, encoding="utf-8", newline="\n")
    print("Section 72.5: safe mode added; [U15] added")


if __name__ == "__main__":
    main()
