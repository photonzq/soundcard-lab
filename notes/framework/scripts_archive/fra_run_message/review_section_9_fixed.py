"""Appends to notes/framework/fra_impulse_review.md Section 9 the user's choice F2 as built and its check, and the
scripts index's rows. Argument: the repository's root. A file holding a NUL byte (a stale read) is refused.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1])

TEXT = """
**Fixed, as the user chose (F2).** `clear_run_outputs` sets `run.message` to the empty text first, so that every start
clears the end text of the run before. `dsp_checks` checks it on the run of finding 3, which starts an external run
right after Align delay and a second external run after the first, all on one `FraRun`: right after each start, while
the run waits for its trigger, the message is empty, where it held "Delay aligned." and "Measurement complete." before
the start. `dsp_checks`, built with MSVC from the working tree in a build folder of its own
(`fra_run_message/dsp_checks_windows.ps1` in the scripts archive), passed all its 1211 checks, the build without a
warning. Not tried with the engine running a measurement; the console's line is the same code with the message
cleared.
"""

ROWS = [
    "| `fra_run_message/dsp_checks_windows.ps1` | Builds the engine's dsp_checks from the working tree with MSVC in a "
    "build folder of its own and runs it (fra_impulse_review.md Section 9). Arguments: the repository's root, the "
    "build folder. | Tool |",
    "| `fra_run_message/review_section_9_fixed.py` | fra_impulse_review.md Section 9: the fix F2 as built and its check; "
    "these rows. Argument: the repository's root. | Historical |",
]


def read(path):
    raw = (root / path).read_bytes()
    if b"\0" in raw:
        raise SystemExit(f"{path}: a NUL byte (a stale read); read again later")
    return raw.decode("utf-8").replace("\r\n", "\n")


note = "notes/framework/fra_impulse_review.md"
t = read(note)
anchor = "empty message until its own end. F1 could follow it if the console should also name the phases.\n"
assert t.count(anchor) == 1 and "**Fixed, as the user chose (F2).**" not in t
t = t.replace(anchor, anchor + TEXT)
(root / note).write_bytes(t.encode("utf-8"))

idx = "notes/framework/scripts_archive/README.md"
lines = read(idx).split("\n")
last = max(i for i, l in enumerate(lines) if l.startswith("| `fra_run_message/"))
for k, row in enumerate(ROWS):
    lines.insert(last + 1 + k, row)
(root / idx).write_bytes("\n".join(lines).encode("utf-8"))
print("written")
