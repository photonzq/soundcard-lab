"""Adds the archive README's rows for plan Section 110.15 (step 3 as built: the duplex thread under ALSA) to its
section on the ASIO plan. Refuses unless the anchor row occurs exactly once. Keeps the README's line endings.

    python readme_asio_plan_7.py"""
import sys
from pathlib import Path

README = Path(__file__).resolve().parents[1] / "README.md"
LAST_ROW = "| `asio_plan/readme_asio_plan_6.py` | These rows. | Historical |"
NEW_ROWS = "\n".join([
    "| `asio_plan/section110_15.md` | The text of plan Section 110.15 (step 3 as built: the duplex thread under ALSA, "
    "the handover's restart of a dropped PCM, and the checks on the E2x2), as inserted. | Plan |",
    "| `asio_plan/insert_section110_15.py` | Inserts Section 110.15 before Section 111, refusing unless the plan's "
    "highest section, equation, table and figure are 111, 464, 282 and 355. | Historical |",
    "| `asio_plan/readme_asio_plan_7.py` | These rows. | Historical |",
])


def main():
    raw = README.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if text.count(LAST_ROW) != 1:
        sys.exit(f"the anchor row occurs {text.count(LAST_ROW)} times: nothing written")
    text = text.replace(LAST_ROW, LAST_ROW + "\n" + NEW_ROWS)
    README.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("README: rows for Section 110.15 added")


if __name__ == "__main__":
    main()
