"""Adds the archive README's row for `e2x2_rate/sanitize_slip_log.py`, which took the local paths out of the ASIO run's
log, after the row of `e2x2_rate/insert_section12_asio.py`, and this script's own row after `readme_asio_plan_11.py`'s.
Refuses unless both anchors occur exactly once. Keeps the README's line endings.

    python readme_asio_plan_12.py"""
import sys
from pathlib import Path

README = Path(__file__).resolve().parents[1] / "README.md"
E2X2_ANCHOR = "| `e2x2_rate/insert_section12_asio.py` |"
E2X2_ROW = ("| `e2x2_rate/sanitize_slip_log.py` | Takes the local paths out of a slip test's log before it goes into the "
            "records: the engine's path becomes a description of the build, the results file's path its bare name. "
            "Arguments: the log, the description, the results file's name. | Current |")
ASIO_ANCHOR = "| `asio_plan/readme_asio_plan_11.py` | These rows. | Historical |"
ASIO_ROW = "| `asio_plan/readme_asio_plan_12.py` | The row of `e2x2_rate/sanitize_slip_log.py` and this one. | Historical |"


def main():
    raw = README.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    for anchor in (E2X2_ANCHOR, ASIO_ANCHOR):
        if text.count(anchor) != 1:
            sys.exit(f"an anchor occurs {text.count(anchor)} times: nothing written")
    start = text.index(E2X2_ANCHOR)
    end = text.index("\n", start)
    text = text[:end] + "\n" + E2X2_ROW + text[end:]
    text = text.replace(ASIO_ANCHOR, ASIO_ANCHOR + "\n" + ASIO_ROW)
    README.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("README: two rows added")


if __name__ == "__main__":
    main()
