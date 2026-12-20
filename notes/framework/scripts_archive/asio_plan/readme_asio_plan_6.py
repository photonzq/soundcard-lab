"""Adds the archive README's rows for plan Section 110.14 (step 2 as built: the duplex thread under WASAPI) to its
section on the ASIO plan. Refuses unless the anchor row occurs exactly once. Keeps the README's line endings.

    python readme_asio_plan_6.py"""
import sys
from pathlib import Path

README = Path(__file__).resolve().parents[1] / "README.md"
LAST_ROW = "| `asio_plan/readme_asio_plan_5.py` | These rows. | Historical |"
NEW_ROWS = "\n".join([
    "| `asio_plan/section110_14.md` | The text of plan Section 110.14 (step 2 as built: the duplex thread under "
    "WASAPI, its link with the main thread, the live check's results and one observation left open), as inserted. "
    "| Plan |",
    "| `asio_plan/insert_section110_14.py` | Appends Section 110.14, refusing unless the plan's highest section, "
    "equation, table and figure are 110, 448, 273 and 348. | Historical |",
    "| `asio_plan/diag_input_reopens.py` | Diagnostic run in the clone's build folder: the engine with or without "
    "`--duplex`, the input reopened N times, then the output, printing the engine's input warnings; showed that the "
    "repeated packets and the gap or two per start are the device's in either mode. Arguments: the engine's build "
    "folder and the repository. | Historical |",
    "| `asio_plan/patch_duplex_check.py` | One-off, run twice from standard input: the live check's `--no-duplex` "
    "baseline and its warnings at the end, then two gaps allowed per window. | Historical |",
    "| `asio_plan/readme_asio_plan_6.py` | These rows. | Historical |",
])


def main():
    raw = README.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if text.count(LAST_ROW) != 1:
        sys.exit(f"the anchor row occurs {text.count(LAST_ROW)} times: nothing written")
    text = text.replace(LAST_ROW, LAST_ROW + "\n" + NEW_ROWS)
    README.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("README: rows for Section 110.14 added")


if __name__ == "__main__":
    main()
