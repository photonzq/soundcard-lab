"""Adds the archive README's rows for plan Section 110.16 (step 4 as built: the ASIO host, its probe and the E2x2's
driver) to its section on the ASIO plan. Refuses unless the anchor row occurs exactly once. Keeps the README's line
endings.

    python readme_asio_plan_8.py"""
import sys
from pathlib import Path

README = Path(__file__).resolve().parents[1] / "README.md"
LAST_ROW = "| `asio_plan/readme_asio_plan_7.py` | These rows. | Historical |"
NEW_ROWS = "\n".join([
    "| `asio_plan/section110_16.md` | The text of plan Section 110.16 (step 4 as built: the ASIO host and its probe, "
    "and what the E2x2's driver reports), as inserted. | Plan |",
    "| `asio_plan/e2x2_asio_numbers.py` | The E2x2's latencies beyond one buffer, their rule, and Eq. (448)'s loop "
    "delay with Eq. (42)'s crossover for the fast path in the callback and in a thread fed by it, from the probe's "
    "record. Prints only. | Current |",
    "| `asio_plan/insert_section110_16.py` | Inserts Section 110.16 before Section 111 and corrects Section 110.4's "
    "remark on Thesycon's single buffer size, refusing unless the plan's highest section, equation, table and figure "
    "are 111, 464, 284 and 355 (another session's Table 284 came first). | Historical |",
    "| `asio_plan/readme_asio_plan_8.py` | These rows. | Historical |",
])


def main():
    raw = README.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if text.count(LAST_ROW) != 1:
        sys.exit(f"the anchor row occurs {text.count(LAST_ROW)} times: nothing written")
    text = text.replace(LAST_ROW, LAST_ROW + "\n" + NEW_ROWS)
    README.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("README: rows for Section 110.16 added")


if __name__ == "__main__":
    main()
