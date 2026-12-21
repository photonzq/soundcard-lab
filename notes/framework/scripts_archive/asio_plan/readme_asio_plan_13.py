"""Adds the archive README's rows for plan Sections 110.19 and 110.20 (the ASIO choices in the pages, decided and built)
after the row of `asio_plan/preferred_size_fix.py`, the last of the ASIO section. Refuses unless that anchor occurs
exactly once and none of the new rows is there yet. Keeps the README's line endings.

    python readme_asio_plan_13.py"""
import sys
from pathlib import Path

README = Path(__file__).resolve().parents[1] / "README.md"
ANCHOR = "| `asio_plan/preferred_size_fix.py` |"
ROWS = [
    "| `asio_plan/section110_19.md` | The text of plan Section 110.19 (the user's decisions for the pages: the ASIO "
    "driver as an entry of the device lists, every mode's buffer now, time stamps of design C), as inserted. | Plan |",
    "| `asio_plan/insert_section110_19.py` | Inserts Section 110.19 before Section 111 without numbered items, refusing "
    "unless the plan's highest section, equation, table and figure are 112, 469, 288 and 362. | Historical |",
    "| `asio_plan/asio_core_restart_dll.py` | The one-off edit of `engine/src/asio_core.cpp` made while design C was "
    "built, first through the shell's standard input: a driver's reset starts the delay-locked loop again. Argument: "
    "the repository's root. | Historical |",
    "| `asio_plan/asio_package_licences.py` | Writes the package's `licenses/GPL-3.0.txt` from a copy of the FSF's text "
    "whose SHA-256 it checks, and `licenses/ASIO-SDK-host-LICENSE.txt` from the licence block of the SDK's host files, "
    "checking that the five carry the same. Arguments: the repository's root and the GPLv3 copy. | Historical |",
    "| `asio_plan/interfaces_state_row_110_20.py` | Adds the device list's version-2 fields and the streams' "
    "`buffer_asked_ms` and `asio` to the state message's row in `interfaces.md`. Argument: the note. | Historical |",
    "| `asio_plan/section110_20.md` | The text of plan Section 110.20 (as built: the ASIO driver among the devices, a "
    "buffer list in every mode, time stamps of design C, the checks and what is open), as inserted. | Plan |",
    "| `asio_plan/insert_section110_20.py` | Inserts Section 110.20 before Section 111 without numbered items, refusing "
    "unless the plan's highest section, equation, table and figure are 113, 469, 290 and 364. | Historical |",
    "| `asio_plan/readme_asio_plan_13.py` | These rows. | Historical |",
]


def main():
    raw = README.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if text.count(ANCHOR) != 1:
        sys.exit(f"the anchor occurs {text.count(ANCHOR)} times: nothing written")
    for row in ROWS:
        if row.split(" |")[0] + " |" in text:
            sys.exit(f"a row is there already ({row[:50]}...): nothing written")
    start = text.index(ANCHOR)
    end = text.index("\n", start)
    text = text[:end] + "\n" + "\n".join(ROWS) + text[end:]
    README.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print(f"README: {len(ROWS)} rows added")


if __name__ == "__main__":
    main()
