"""Adds the parts read from the E2x2's board to plan Section 72.5 of framework_plan.md (the XMOS chip identified from its
marking as an XU208-128 made in week 10 of 2025, its SPI flash, the STM32G030, the op-amps and an unidentified 16-pin
part), widens reference [U6] to the datasheet's boot, USB PHY and marking sections, adds reference [U13] (XMOS's part
number list), and adds the same to the sources' record. Each anchor must occur exactly once.

    python notes_slip_board.py <repository root>"""
import sys
from pathlib import Path

OLD_PARA = """Topping names the E2x2's USB controller only as an XMOS chip [U5]; no part number or photo of the board is published.
The device reports `bcdDevice` 1.13, the firmware version V1.13 that toppingctl's notes give for the E2x2 [U1], and
its vendor ID 152a is Thesycon's [U9]. In an XMOS chip the USB audio buffering is firmware: the chip's USB PHY hands
its data to software through ports [U6]."""

NEW_PARA = """Topping names the E2x2's USB controller only as an XMOS chip [U5] and publishes no part number. On the board the chip
is marked U30870C10 and GT251001. XMOS's part list gives U30870C10 as the XU208-128 [U13], and the datasheet's marking
scheme reads it as an xCORE-200 processor with eight logical cores, 128 KB of RAM, no flash of its own, commercial
grade and 500 MIPS, and the second line as manufacturer GT, year 25 and week 10 [U6, Sections 14.1 and 15]. Without
flash of its own it boots from an external SPI flash [U6, Section 8.2], on this board a part marked UC25H040, a
4-Mbit serial flash by the 25-series naming whose maker we did not find. The board also carries an STM32G030
microcontroller, two dual op-amps marked OP1678 (Texas Instruments' OPA1678) and 33078 (an MC33078), both in SOIC-8,
and a small 16-pin part marked 3710 that we did not identify. The device reports `bcdDevice` 1.13, the firmware
version V1.13 that toppingctl's notes give for the E2x2 [U1], and its vendor ID 152a is Thesycon's [U9]. In an XMOS
chip the USB audio buffering is firmware: the chip's USB PHY hands its data to software through ports, and a library
implements the USB device [U6, Section 10]."""

OLD_U6 = """- [U6] XMOS, XU208-128-QF48 Datasheet (X010462, 2018), Section 10, USB PHY (the PHY's data reach the digital node
  through ports; the USB device functions are a software library). Copy at
  https://atta.szlcsc.com/upload/public/pdf/source/20260721/C1808D94D680285AC3FFD29DF56529DB.pdf
"""

NEW_U6 = """- [U6] XMOS, XU208-128-QF48 Datasheet (X010462, 2018): Section 8.2, boot from SPI master (a READ from address 0 of
  an external SPI flash); Section 10, USB PHY (the PHY's data reach the digital node through ports; a library, XUD,
  implements the USB device); Section 14.1, Figure 33, part marking (line 1 family, logical cores, RAM, flash,
  temperature and speed grade; line 2 manufacturer, year and week); Section 15, Figure 34, ordering information
  (XU208-128-QF48-C10 marked U30870C10). The same die comes in TQ64 and TQ128 packages with the same marking [U13].
  Copy at https://atta.szlcsc.com/upload/public/pdf/source/20260721/C1808D94D680285AC3FFD29DF56529DB.pdf
"""

U12_END = """  https://github.com/torvalds/linux/blob/v7.0/sound/usb/quirks.c
"""

NEW_U13 = """- [U13] XMOS, AN02037: XCORE Part Number List (XM-015269-PC v1.0.0, 2025-02-12), Table 2, XCORE200 (U30870C10:
  XU208-128-TQ64-C10, -TQ128-C10 and -QF48-C10, commercial, 500 MHz, active).
  https://www.xmos.com/download/XMOS-Part-Numbers-and-Part-Markings(1).pdf (archived copy:
  https://web.archive.org/web/20251011162546/https://www.xmos.com/download/XMOS-Part-Numbers-and-Part-Markings(1).pdf/)
"""

OLD_REC = """## Linux, the kernel's USB audio driver"""

NEW_REC = """## The parts on the board, read from their markings

- The XMOS chip: U30870C10 on line 1 and GT251001 on line 2. XMOS AN02037 (XCORE Part Number List, 2025-02-12),
  Table 2, gives U30870C10 for XU208-128-TQ64-C10, XU208-128-TQ128-C10 and XU208-128-QF48-C10 (commercial,
  500 MHz); the archived copy is
  https://web.archive.org/web/20251011162546/https://www.xmos.com/download/XMOS-Part-Numbers-and-Part-Markings(1).pdf/
  (xmos.com refuses scripted downloads). The XU208-128-QF48 datasheet's Figure 33 decodes line 1 as family U,
  reserved 3, 08 logical cores, RAM $2^7$ KB, flash code 0 (none), grade C, speed 10, and line 2 as manufacturer GT,
  year 25, week 10, reserved 01; Section 8.2 describes the boot from an external SPI flash.
- A part marked UC25H040: by its 25-series name a 4-Mbit SPI flash, the XU208's boot memory; no datasheet found under
  that marking.
- An STM32G030 microcontroller (ST).
- Dual op-amps in SOIC-8 marked OP1678 (Texas Instruments' OPA1678) and 33078 (an MC33078, made by several vendors).
- A small 16-pin part marked 3710: not identified; searches for that marking on 16-pin audio parts found nothing.

## Linux, the kernel's USB audio driver"""


def edit(path, pairs):
    text = path.read_text(encoding="utf-8")
    for old, _ in pairs:
        n = text.count(old)
        if n != 1:
            sys.exit(f"{path.name}: anchor found {n} times: {old[:60]!r}")
    for old, new in pairs:
        text = text.replace(old, new)
    path.write_text(text, encoding="utf-8", newline="\n")


def main():
    root = Path(sys.argv[1])
    plan = root / "notes" / "framework" / "framework_plan.md"
    record = root / "notes" / "framework" / "research_records" / "e2x2_link" / "slip_test" / "driver_research" / "README.md"
    if "- [U13]" in plan.read_text(encoding="utf-8"):
        sys.exit("[U13] is already there")
    edit(plan, [(OLD_PARA, NEW_PARA), (OLD_U6, NEW_U6), (U12_END, U12_END + NEW_U13)])
    edit(record, [(OLD_REC, NEW_REC)])
    print("Section 72.5, [U6], [U13] and the sources' record updated")


if __name__ == "__main__":
    main()
