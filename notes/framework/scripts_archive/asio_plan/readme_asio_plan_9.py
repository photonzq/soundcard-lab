"""Adds the archive README's rows for plan Section 110.17 (step 5 as built: the ASIO stream, its core checked with a
simulated driver, and its first runs on the E2x2) to its section on the ASIO plan. Refuses unless the anchor row occurs
exactly once. Keeps the README's line endings.

    python readme_asio_plan_9.py"""
import sys
from pathlib import Path

README = Path(__file__).resolve().parents[1] / "README.md"
LAST_ROW = "| `asio_plan/readme_asio_plan_8.py` | These rows. | Historical |"
NEW_ROWS = "\n".join([
    "| `asio_plan/section110_17.md` | The text of plan Section 110.17 (step 5 as built: the ASIO stream, whose work at "
    "each buffer switch is a portable core checked with a simulated driver, and its first runs on the E2x2), as "
    "inserted. | Plan |",
    "| `asio_plan/section110_17_fixes.py` | Corrections of that text before its insertion: each clock rate named with "
    "its buffer size, the run timer's resolution, asio.h's remark on the buffer-size message. | Historical |",
    "| `asio_plan/insert_section110_17.py` | Inserts Section 110.17 before Section 111 without numbered items, refusing "
    "unless the plan's highest section, equation, table and figure are 111, 464, 284 and 355. | Historical |",
    "| `asio_plan/register_asio_stream_build.py` | The step's one-off edits of the clone, in four steps: the guard word "
    "beyond each simulated half, the core, glue and check in the build files and check runners, the live check for "
    "ASIO builds, and the new check and tool in the diagnostics README, BUILDING.md and the engine's README. "
    "| Historical |",
    "| `asio_plan/asio_stream_runs.ps1` | The Windows side of the step: the builds, the mutation test of the "
    "simulated-driver check (`-Mutation`), and the recorded runs of the stream on the E2x2 with silent outputs. "
    "| Current |",
    "| `asio_plan/asio_core_checks_linux.sh` | The Linux side: the core and its check built with GCC in release and "
    "with ThreadSanitizer from an export in a scratch folder, run (TSan with `setarch -R`), the outputs saved, the "
    "folder removed. | Current |",
    "| `asio_plan/records_110_17.py` | Writes the step's three records into `research_records/asio_plan/` from the "
    "saved outputs. | Historical |",
    "| `asio_plan/readme_asio_plan_9.py` | These rows. | Historical |",
])


def main():
    raw = README.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if text.count(LAST_ROW) != 1:
        sys.exit(f"the anchor row occurs {text.count(LAST_ROW)} times: nothing written")
    text = text.replace(LAST_ROW, LAST_ROW + "\n" + NEW_ROWS)
    README.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("README: rows for Section 110.17 added")


if __name__ == "__main__":
    main()
