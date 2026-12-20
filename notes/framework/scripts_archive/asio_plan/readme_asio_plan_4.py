"""Adds the archive README's rows for plan Section 110.12 (the decisions D8 and D9 and the order of the build) to its
section on the ASIO plan. Refuses unless the anchor row occurs exactly once. Keeps the README's line endings.

    python readme_asio_plan_4.py"""
import sys
from pathlib import Path

README = Path(__file__).resolve().parents[1] / "README.md"
LAST_ROW = "| `asio_plan/readme_asio_plan_3.py` | These rows and the section's opening paragraph again. | Historical |"
NEW_ROWS = "\n".join([
    "| `asio_plan/section110_12.md` | The text of plan Section 110.12 (the decisions D8 and D9, the duplex thread's "
    "rule, and the order of the build), as inserted. | Plan |",
    "| `asio_plan/insert_section110_12.py` | Appends Section 110.12, refusing unless the plan's highest section, "
    "equation, table and figure are 110, 448, 273 and 348. | Historical |",
    "| `asio_plan/readme_asio_plan_4.py` | These rows. | Historical |",
])


def main():
    raw = README.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if text.count(LAST_ROW) != 1:
        sys.exit(f"the anchor row occurs {text.count(LAST_ROW)} times: nothing written")
    text = text.replace(LAST_ROW, LAST_ROW + "\n" + NEW_ROWS)
    README.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("README: rows for Section 110.12 added")


if __name__ == "__main__":
    main()
