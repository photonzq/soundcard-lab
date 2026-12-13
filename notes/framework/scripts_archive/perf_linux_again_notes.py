"""performance_review.md: the frame-rate benchmark again on the Linux computer, over the wireless network, with main
e0b8d3f, as a section before "Repeating the measurements": why and how, the table that perf_linux_again_table.py
printed (given as a file), and what changed against the earlier run.
Run from the repository's root: python perf_linux_again_notes.py <repository root> <table.md>
"""
import sys
from pathlib import Path

ROOT, TABLE = Path(sys.argv[1]), Path(sys.argv[2])
table = "\n".join(l for l in TABLE.read_text(encoding="utf-8").splitlines() if l.startswith("|"))

SECTION = f"""## The frame-rate benchmark again on the Linux computer

The user asked for the full benchmark on the Linux computer again once the engine's persistence and lock-in had been
sped up (The engine on weak computers) and the pages had taken their display pacing (The pages on weak computers), so
that the table of "On the Linux computer" says what the program does now. The matrix is the same: `perf_matrix.py`'s
15 cases, 15 s each, the engine and the gateway on the Linux computer built from main at e0b8d3f (the engine in shared
mode on PipeWire's default devices, the input the headset microphone's noise), the gateway started again for each
case, the main page in a headless Edge on the Windows laptop drawing on the CPU (`scripts_archive/perf_matrix_remote.sh`).
Only the wireless half was run: the direct cable's adapter had come off the laptop, and its first case had already run
over a link that went down, so the cable half was abandoned. The wireless network had its power saving off, as since
"Wi-Fi". The earlier values in the table are the wireless ones of "On the Linux computer".

{table}

**The engine.** Its share of a core no longer grows with the pictures asked for: 4.1 % to 5.5 % in every case, where
the earlier run went from 3.3 % without persistence to 8.1 % to 9.4 % at 60 and 100 pictures a second. That is what
the persistence encoder's change predicts, since it now reads only the rows a trace touched and encodes them with
vector instructions (0.27 ms a full picture with AVX on this computer, The engine on weak computers). Without
persistence the engine used 4.1 % to 4.3 %, against 3.3 % to 3.4 % before.

**What reaches the page.** The scope's traces came 25 to 28 a second at 30 passes (22 to 24 before), 46 to 49 at 60
(37 to 41) and 55 to 56 at 120 (46 to 55), and the pictures as asked up to 20 a second, then 26 to 29 of 30, 47 to 48 of 60
and 56 of 100 (23 to 27, 40 to 44 and 56 before). The earlier text traced the ceiling to the triggers that the
headset microphone's noise gives the scope, about 42 to 47 a second; the ceiling is now near 55. Either the noise gave
more triggers on this day or the engine's shorter work per trace leaves fewer of them unanswered; this run does not
separate the two. The data stayed between 0.92 MB/s and 1.30 MB/s.

**The page.** The page's main thread was busier than before: 20 % to 39 % at 30 passes (13 % to 17 % before), 37 % to
70 % at 60 (18 % to 66 %) and 65 % to 72 % at 120 (31 % to 55 %), with 48 to 60 frames drawn a second (51 to 60
before) and the spectrogram's intervals spread 7.6 ms to 26.7 ms (4.4 ms to 17.3 ms). Three causes can share this: the
15 % to 30 % more traces it handled, the pages' new display code (the shared frame clock of `display.js`, which
schedules every plot that changed in one frame), and other programs on the laptop, where other sessions of work were
running builds and checks during the run. A profile of the main page alone (`perf_profile.py --pages main
--cpu-profile`, on an otherwise idle laptop) would tell them apart; it is the next measurement to make. The gateway
used 1.6 % to 3.6 % of a core, as before (1.3 % to 3.9 %).

"""

review = ROOT / "notes/framework/performance_review.md"
s = review.read_text(encoding="utf-8")
anchor = "## Repeating the measurements"
if s.count(anchor) != 1 or "## The frame-rate benchmark again on the Linux computer" in s:
    raise SystemExit("the anchor is not there once, or the section exists")
review.write_text(s.replace(anchor, SECTION + anchor), encoding="utf-8")
print("performance_review.md: the benchmark again on the Linux computer written")
