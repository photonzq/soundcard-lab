"""Appends plan Section 110.13 (phase 1 as built: the SDK 2.3.5's host files and the library asio_sdk) from
section110_13.md beside this script to framework_plan.md, and the reference [L11] (the SDK 2.3.5) after [L10].
Refuses unless the plan's highest section, equation, table and figure are 110, 448, 273 and 348, unless Section 110.13
and [L11] are absent and [L10] occurs once; then nothing is written. Keeps the plan's line endings.

    python insert_section110_13.py"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = HERE.parents[1] / "framework_plan.md"
SECTION = (HERE / "section110_13.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")
REF = """- [L11] Steinberg, ASIO SDK 2.3.5, `ASIO-SDK_2.3.5_2026-12-10.zip`: `LICENSE.txt` (the Steinberg ASIO License or
  the GPL version 3), `changes.txt` (CMake support, `asio.h` usable from C, an FAQ, an updated agreement and updated
  guidelines), `README.md` ("Dual Licensing"; "Trademark and Logo Usage"; FAQ 03.1, the SDK not to be redistributed as
  a standalone kit under the proprietary licence; FAQ 04.1, the attribution), the licence in each file of `host/`, and
  the Steinberg ASIO Usage Guidelines version 2.3.5 (for SDK version "2.3.5 – 01.11.2026" or higher), Sections 1, 2,
  4, 14 and 15. https://www.steinberg.net/asiosdk"""


def highest(text):
    sec = max(int(m) for m in re.findall(r"(?m)^## (\d+)\. ", text))
    eq = max(int(m) for m in re.findall(r"\\tag\{(\d+)\}", text))
    tab = max(int(m) for m in re.findall(r"(?m)^\*Table (\d+)\.", text))
    fig = max(int(m) for m in re.findall(r"(?m)^!\[Figure (\d+)\]", text))
    return sec, eq, tab, fig


def main():
    raw = PLAN.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    got = highest(text)
    if got != (110, 448, 273, 348):
        sys.exit(f"the plan's highest numbers are {got}, not (110, 448, 273, 348): nothing written")
    if "### 110.13 " in text or "\n- [L11] " in text:
        sys.exit("Section 110.13 or [L11] exists already: nothing written")
    lines = text.split("\n")
    hits = [i for i, ln in enumerate(lines) if ln.startswith("- [L10] ")]
    if len(hits) != 1:
        sys.exit(f"[L10] occurs {len(hits)} times: nothing written")
    j = hits[0] + 1
    while j < len(lines) and lines[j].startswith("  "):
        j += 1
    lines[j:j] = REF.split("\n")
    text = "\n".join(lines).rstrip("\n") + "\n\n" + SECTION + "\n"
    PLAN.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("plan Section 110.13 and [L11] written; highest numbers unchanged:", highest(text))


if __name__ == "__main__":
    main()
