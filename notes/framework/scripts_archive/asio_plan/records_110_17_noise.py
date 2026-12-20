"""Writes the record of the ASIO stream's run with noise on the E2x2's outputs (plan Section 110.17) into
research_records/asio_plan/asio_stream_e2x2_noise.txt from the output saved while it ran. Refuses to overwrite it.

    python records_110_17_noise.py <saved output>

The run (release build, from the clone's build folder):

    asio_stream_check --size 256 --seconds 3 --noise -40"""
import sys
from pathlib import Path

RECORD = Path(__file__).resolve().parents[1].parent / "research_records" / "asio_plan" / "asio_stream_e2x2_noise.txt"


def main():
    if RECORD.exists():
        sys.exit(f"{RECORD.name} exists already: nothing written")
    text = Path(sys.argv[1]).read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")
    RECORD.write_bytes((text + "\n").encode("utf-8"))
    print(f"{RECORD.name}: {text.count(chr(10)) + 1} lines")


if __name__ == "__main__":
    main()
