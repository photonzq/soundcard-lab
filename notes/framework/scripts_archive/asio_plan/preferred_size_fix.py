"""Corrects the E2x2 driver's preferred buffer size in plan Section 110.16: the probe's record
(research_records/asio_plan/asio_probe_e2x2.txt, line 19, at 192 kHz) gives "smallest 32, largest 8192, preferred
2048", and the section had 8192. Also names 2048 frames as that preferred size where the frame-drops note's Section
12.4 proposes openings with 2048 frames, and adds this script's row to the archive README. Refuses unless every anchor
occurs exactly once; then nothing is written. Keeps each file's line endings.

    python preferred_size_fix.py"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FRAMEWORK = HERE.parents[1]

EDITS = {
    FRAMEWORK / "framework_plan.md": [(
        "every power of two from 32 to 8192 frames as a buffer size, its preferred size being 8192, so Section 110.4's remark",
        "every power of two from 32 to 8192 frames as a buffer size, its preferred size being 2048 at 192 kHz (10.67 ms;\n"
        "the probe's record, line 19), so Section 110.4's remark")],
    FRAMEWORK / "e2x2_frame_drops.md": [(
        "4. Openings with larger buffers, 2048 frames for example, would show whether a deeper queue absorbs the playback's\n"
        "   silences, if they come from transfers that reach the device late.",
        "4. Openings with larger buffers would show whether a deeper queue absorbs the playback's silences, if they come\n"
        "   from transfers that reach the device late: 2048 frames for example, the driver's preferred size at 192 kHz\n"
        "   (10.67 ms per half, an output latency of 14.5 ms against 3.5 ms at 256 frames; `framework_plan.md`, Section\n"
        "   110.16).")],
    FRAMEWORK / "scripts_archive" / "README.md": [(
        "| `asio_plan/readme_asio_plan_12.py` | The row of `e2x2_rate/sanitize_slip_log.py` and this one. | Historical |",
        "| `asio_plan/readme_asio_plan_12.py` | The row of `e2x2_rate/sanitize_slip_log.py` and this one. | Historical |\n"
        "| `asio_plan/preferred_size_fix.py` | Corrects the E2x2 driver's preferred buffer size in plan Section 110.16 to "
        "2048 frames at 192 kHz, as the probe's record gives it (the section had 8192), names it where the frame-drops "
        "note's Section 12.4 proposes 2048 frames, and adds this row. | Historical |")],
}


def main():
    staged = {}
    for path, pairs in EDITS.items():
        raw = path.read_bytes()
        nl = "\r\n" if b"\r\n" in raw else "\n"
        text = raw.decode("utf-8").replace("\r\n", "\n")
        for old, new in pairs:
            if text.count(old) != 1:
                sys.exit(f"{path.name}: an anchor occurs {text.count(old)} times: nothing written")
            text = text.replace(old, new)
        staged[path] = text.replace("\n", nl).encode("utf-8")
    for path, data in staged.items():
        path.write_bytes(data)
        print("corrected", path.name)


if __name__ == "__main__":
    main()
