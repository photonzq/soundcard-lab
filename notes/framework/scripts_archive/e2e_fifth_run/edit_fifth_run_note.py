"""The fifth run on the Linux test computer in plan Section 37.5 (after the fourth run's paragraphs, before Section 37.6):
the run at 3e8ceef9, each failure with its verdict and what became of it; and the scripts' rows at the end of
scripts_archive/README.md. Exact replacements found once; the files keep their line ends.

    python edit_fifth_run_note.py REPOSITORY_ROOT
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])

PLAN = [
    ("""$-119.7$ dB, and at $-42$ dBFS rms by 6.1 dB, from $-110.7$ dB to $-116.8$ dB.

### 37.6 Setting up a Linux machine
""",
     """$-119.7$ dB, and at $-42$ dBFS rms by 6.1 dB, from $-110.7$ dB to $-116.8$ dB.

**A fifth run, after the build number.** At 3e8ceef9 (Section 38.12) the same run compiled without a compiler warning,
and the package was built without one and passed `packaging/package_check_linux.py` in full. The loop had changed: the
user cabled output 1 to input 1 and output 2 to input 2, where the earlier runs had output 1 on inputs 1 and 2 through a
Y-cable. One of the build's checks failed, `command_checks`, and 11 of the 80 checks of the end-to-end suite;
`options_check.py` passed with the programs' paths, and failed, as in the earlier runs, only where the runner starts it
without them. The user asked whether the failures came from obvious bugs, and to fix those one by one. Each failure,
its verdict and what became of it:

- `command_checks`, 1 of 409 checks failed: a check left behind. 68b7c42c gave the results mapping a fifteenth slot,
  the FRA's external mode (Section 176.11), and updated `layout_dump` but not this check, which still asked for
  fourteen; it failed on Windows too. Fixed in e8673249: fifteen slots, and slot 14 checked as the others are (its
  kind, its rows, its bins, its offset after slot 13). All 413 checks pass on Windows and on the Linux computer.
- `end_to_end_check.py`, stopped by a `ValueError`: a check left behind. Since 038f1605 the gateway sends the
  spectrogram's levels as 16-bit integers in hundredths of a dB (Section 162), and the check read them as 32-bit
  floats; its WebSocket reader stopped, and the check timed out waiting for spectra. Fixed in b9629800: the 16-bit rows
  read as interfaces.md, Section 8, gives them, and frames of the other kinds skipped rather than read as floats. Run
  again on the loop three times, it passed in full twice; in the first of the three, the first state message did not
  yet show the input stream running, although the stream ran for the rest of the check and its 40 other checks
  passed.
- `fra_min_phase_render_check.py` and `fra_time_render_check.py`, both stopped at once: bugs of the checks. The first
  called `programs.gateway_build_dir()`, which `scm_client.programs` never had, and the second looked for
  `fra_check.exe` in a worktree's build folder of one Windows computer. Fixed in 02cfa821: `programs.gateway_tool()`
  finds a check program of the gateway's build as `engine_tool()` finds the engine's. Both pass on Windows and on the
  Linux computer.
- `bg_subtract_check.py`, `capture_check.py`, `sgram_gl_render_check.py` and `wf_gl_render_check.py`: not the program.
  Headless Chrome 159 on this computer offers no WebGL2 at all, so the pages drew in 2D, as they should, and the
  checks' WebGL parts failed. As the user asked, they now ask the page's own probe (`SgramGl.available`) first and
  skip what needs WebGL2 that the browser lacks, each part with a line that names it, the browser and its version, the
  probe's result and what the part needs, and their last line lists the parts skipped (902ffe79). On the Linux
  computer all four pass with those parts skipped and named. On Windows, where Edge has WebGL2, they run in full; with
  WebGL turned off in Edge (`scripts_archive/e2e_fifth_run/webgl_off_run.py`) they pass with the same parts skipped.
- `arb_live_check.py`, the tone of harmonic 13's cycle read as 1500 Hz: an intermittent check. It reads the readout
  after a fixed 0.8 s, and read the tone of the step before, 1500 Hz. It passed in the third and fourth runs and when
  run again here, and the second run failed on another of its tone readings.
- `loopback_page_check.py`, 2 checks failed, and `genmod_live_check.py`, 7 failed: the loop on input 1, not the
  program. With the tone off, input 1 read $-62.7$ dBFS rms, where it read $-87.9$ dBFS in the fourth run (input 2:
  $-89.0$ dBFS). The stepped sine from output 1 to input 1 fell steadily, from $-1.6$ dB at 26.4 Hz to $-28.9$ dB at
  20.1 kHz, about 2.8 dB an octave on average, with its phase near $-40°$ throughout, where the fourth run's loop was
  flat to 0.022 dB from 100 Hz to 20 kHz; the 40 kHz tone stood only 27 dB over input 1's floor, under the check's
  30 dB. Input 2's loop, from output 2 through the same programs and settings, stayed flat: $-24.6$ dB at 1 kHz,
  $-24.8$ dB at 40 kHz. `genmod_live_check.py` compares the analog loop's lines over case 1's carrier with the theory
  within 0.001; through a loop whose gain falls by about 0.75 dB from 900 Hz to 1100 Hz the sidebands moved by 0.009
  to 0.037, while every check of its digital loops against the theory passed.

Open after the fifth run: the cable from output 1 to input 1 and its plugs, for the user to look at, and then
`loopback_page_check.py` and `genmod_live_check.py` again; and whether `arb_live_check.py` and `end_to_end_check.py`
should wait, up to a few seconds, for the tone asked for and for the stream to run, rather than read once.

### 37.6 Setting up a Linux machine
"""),
]

ROWS_ANCHOR = ("| `app_icons/commit_finish.py` | `commit_app_icons.py` with the write-back fixed and `finish_app_icons.py`, "
               "committed through a temporary index. | Historical |\n")
ROWS = """
## The fifth run on the Linux test computer and its fixes (`e2e_fifth_run/`, plan Section 37.5)

| Script | What it does | Output |
|---|---|---|
| `e2e_fifth_run/commit_paths.py` | One fix of the fifth run committed through a temporary index on top of main: the \
files named whole from the working tree, each only if HEAD's blob is still the one the fix was made on. Arguments: the \
message file, then `PATH=BASE_BLOB` pairs, `--update` to move main. | Historical |
| `e2e_fifth_run/webgl_off_run.py` | Runs one of the render checks with WebGL turned off in its browser \
(`--disable-3d-apis`), to see the parts that need WebGL2 skipped with their reason on a computer whose browser has it. \
Arguments: the repository root, the check's name, its own arguments. | The check's output |
| `e2e_fifth_run/edit_fifth_run_note.py` | The fifth run in Section 37.5 and these rows. Argument: the repository \
root. | Historical |
"""


def apply(path, edits):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in edits:
        n = s.count(old)
        if n != 1:
            sys.exit(f"{path.name}: found {n} times: {old[:70]!r}")
        s = s.replace(old, new)
    path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", path)


apply(ROOT / "notes" / "framework" / "framework_plan.md", PLAN)
readme = ROOT / "notes" / "framework" / "scripts_archive" / "README.md"
text = readme.read_bytes().decode("utf-8").replace("\r\n", "\n")
if not text.endswith(ROWS_ANCHOR) or "`e2e_fifth_run/" in text:
    sys.exit("README: the anchor row is not the last line, or the rows are there already")
apply(readme, [(ROWS_ANCHOR, ROWS_ANCHOR + ROWS)])
