"""Adds to plan Section 72.5 of framework_plan.md the buffer layers of a Thesycon-style Windows USB audio driver (a USB
streaming layer under ASIO and under the WDM interface that MME, DirectSound and WASAPI use; the WDM buffers set by
Windows or the application) and what follows for the buffer size set in Topping's panel in shared and exclusive mode,
with reference [U16] after [U15], the last entry. Each anchor must occur exactly once.

    python notes_slip_wdm_layers.py <framework_plan.md>"""
import sys
from pathlib import Path

OLD = """buffer of 2048 samples, 10.7 ms at 192 kHz. How many packets the driver keeps ahead of the device, how it starts the two
streams and whether the buffer setting reaches the shared-mode path is not published."""
NEW = """buffer of 2048 samples, 10.7 ms at 192 kHz. A support article for a driver with the same settings describes two layers
[U16]: a USB streaming layer, whose buffer sets the period at which the driver exchanges data with the USB and under
which both the ASIO buffers and the WDM interface run, the WDM interface being the base of MME, DirectSound and
WASAPI; and the WDM buffers, which "Windows or the application" sets and the driver cannot adjust, so that the latency
through WDM depends on both. Since version 4.30 the control panel no longer has a USB buffer setting of its own and maps
the ASIO buffer to a number of USB buffers [U9]. The buffer size set in Topping's panel therefore most likely sets the
driver's USB layer under shared and exclusive WASAPI alike, while the WASAPI buffer above it is Windows' audio engine's
in shared mode and the program's in exclusive mode; Thesycon does not publish the mapping. How many packets the driver
keeps ahead of the device and how it starts the two streams is not published either."""

U15_TAIL = """  https://mackie.com/img/file_resources/USB%20Driver%20Installation%20Instructions.pdf
"""
U16 = """- [U16] Allen & Heath, "General Windows USB Audio Drivers understanding and troubleshooting" (support article; its
  driver has a USB Streaming Mode setting beside its ASIO buffer), the sections on
  the processing period ("determined by the buffer size the driver uses to exchange data with the USB"), "Why is the
  ASIO Buffer Size dependent on the USB Streaming Mode?" and "Can I change the WDM Buffer Size?". Archived copy of
  2023-10-01: https://web.archive.org/web/20231001143657/https://support.allen-heath.com/hc/en-gb/articles/4403658837009-General-Windows-USB-Audio-Drivers-understanding-and-troubleshooting-
"""


def main():
    path = Path(sys.argv[1])
    text = path.read_text(encoding="utf-8")
    for old in (OLD, U15_TAIL):
        n = text.count(old)
        if n != 1:
            sys.exit(f"anchor found {n} times: {old[:60]!r}")
    if "- [U16]" in text:
        sys.exit("[U16] is already there")
    if not text.endswith(U15_TAIL):
        sys.exit("[U15] is not the last entry")
    text = text.replace(OLD, NEW).replace(U15_TAIL, U15_TAIL + U16)
    path.write_text(text, encoding="utf-8", newline="\n")
    print("Section 72.5: the driver's buffer layers added; [U16] added")


if __name__ == "__main__":
    main()
