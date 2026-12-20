"""Adds the archive README's rows for the run with noise written into plan Section 110.17 to its section on the ASIO
plan. Refuses unless the anchor row occurs exactly once. Keeps the README's line endings.

    python readme_asio_plan_10.py"""
import sys
from pathlib import Path

README = Path(__file__).resolve().parents[1] / "README.md"
LAST_ROW = "| `asio_plan/readme_asio_plan_9.py` | These rows. | Historical |"
NEW_ROWS = "\n".join([
    "| `asio_plan/records_110_17_noise.py` | Writes the record of the stream's run with -40 dBFS noise on the E2x2's "
    "outputs (`asio_stream_e2x2_noise.txt`) from the saved output; its docstring holds the command line. | Historical |",
    "| `asio_plan/section110_17_noise.py` | Writes that run into Section 110.17: the delays from each output to each "
    "input against Eq. (447)'s D (digital loopback 75 frames, analog loop 52.7 frames shorter), what follows, option "
    "(A) corrected to keep the driver's latency error, and the open item it leaves. | Historical |",
    "| `asio_plan/section110_17_noise_fixes.py` | Wording fixes in that paragraph. | Historical |",
    "| `asio_plan/readme_asio_plan_10.py` | These rows. | Historical |",
])


def main():
    raw = README.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if text.count(LAST_ROW) != 1:
        sys.exit(f"the anchor row occurs {text.count(LAST_ROW)} times: nothing written")
    text = text.replace(LAST_ROW, LAST_ROW + "\n" + NEW_ROWS)
    README.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("README: rows for the run with noise added")


if __name__ == "__main__":
    main()
