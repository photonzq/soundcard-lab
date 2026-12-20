"""Writes the records of plan Section 110.17 (step 5 as built: the ASIO stream) into research_records/asio_plan/ from
the outputs saved while the checks ran: the simulated-driver check on Windows and on Linux, and the stream's runs on the
E2x2 with the first runs of the same build appended. Refuses to overwrite a record that exists.

    python records_110_17.py <folder holding the saved outputs>"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RECORDS = HERE.parents[1] / "research_records" / "asio_plan"


def main():
    src = Path(sys.argv[1])
    jobs = {
        "asio_core_checks_output.txt": ["asio_core_checks_output.txt"],
        "asio_core_checks_linux.txt": ["asio_core_checks_linux.txt"],
        "asio_stream_e2x2.txt": ["asio_stream_e2x2.txt", "asio_stream_e2x2_first_runs.txt"],
    }
    for name in jobs:
        if (RECORDS / name).exists():
            sys.exit(f"{name} exists already: nothing written")
    for name, parts in jobs.items():
        text = "\n".join((src / p).read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n") for p in parts)
        (RECORDS / name).write_bytes((text + "\n").encode("utf-8"))
        print(f"{name}: {text.count(chr(10)) + 1} lines")


if __name__ == "__main__":
    main()
