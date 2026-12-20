"""Adds the archive README's rows for plan Section 110.13 (phase 1 as built) to its section on the ASIO plan, and
names the merge script reused from the automatic refinement's work. Refuses unless the anchor row occurs exactly once.
Keeps the README's line endings.

    python readme_asio_plan_5.py"""
import sys
from pathlib import Path

README = Path(__file__).resolve().parents[1] / "README.md"
LAST_ROW = "| `asio_plan/readme_asio_plan_4.py` | These rows. | Historical |"
NEW_ROWS = "\n".join([
    "| `asio_plan/section110_13.md` | The text of plan Section 110.13 (phase 1 as built: the SDK 2.3.5's host files "
    "in `engine/third_party/asiosdk` and the library `asio_sdk`), as inserted. | Plan |",
    "| `asio_plan/insert_section110_13.py` | Appends Section 110.13 and inserts [L11] after [L10], refusing unless the "
    "plan's highest section, equation, table and figure are 110, 448, 273 and 348. | Historical |",
    "| `auto_refinement/merge_into_main.py` (reused) | Moved the Drive checkout's main from 46c7751d to 48b25563, the "
    "branch `asio-duplex` with phase 1, without a checkout there; 19 paths, read back unchanged. | Current |",
    "| `asio_plan/readme_asio_plan_5.py` | These rows. | Historical |",
])


def main():
    raw = README.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if text.count(LAST_ROW) != 1:
        sys.exit(f"the anchor row occurs {text.count(LAST_ROW)} times: nothing written")
    text = text.replace(LAST_ROW, LAST_ROW + "\n" + NEW_ROWS)
    README.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("README: rows for Section 110.13 added")


if __name__ == "__main__":
    main()
