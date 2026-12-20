"""The finest spacing's default changed from 1/100 to 1/200 of the grid's, the user's choice after plan Section 108.10's
comparison (Table 265): Section 108.10's opening and item 2 say so, Table 266 takes the engine's checks at the new
default (refine_check_references.py's output), the checks' paragraph says where the change was checked, and
interfaces.md, Section 13.7, gives the new default. section108_10.md, the archived text of Section 108.10, takes the
same changes. Each file keeps its line endings.

Run:  python notes_finest_200.py <repository root>
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
NOTES = ROOT / "notes" / "framework"

SECTION = [
    ("settings of Table 260 when the build started: the threshold $T = 2$ dB, the finest spacing 1/100 of the grid's, the\n"
     "noise margin $k = 3$, a cap of 200 points added, and the phase test's $P = 30^\\circ$, the 3563A's values where it has one.\n",
     "settings of Table 260 when the build started: the threshold $T = 2$ dB, the finest spacing 1/100 of the grid's, the\n"
     "noise margin $k = 3$, a cap of 200 points added, and the phase test's $P = 30^\\circ$, the 3563A's values where it has one.\n"
     "After item 2's comparison the user changed the finest spacing's default to 1/200.\n"),
    ("   positions. The finest spacing is a setting of the popup and stays at the 1/100 the user set.\n",
     "   positions. After this comparison the user set the finest spacing's default to 1/200, so that the rule as built\n"
     "   keeps the design's accuracy; the popup still sets any other fraction.\n"),
    ("the FRA page's default grid with the decided settings unless the case says otherwise, every point measured exactly\n"
     "(no noise) unless an SNR is given; the passes until nothing qualifies. Spacing: the smallest spacing between two points\n"
     "over the finest spacing allowed.*\n",
     "the FRA page's default grid with the decided settings (the finest spacing 1/200 of the grid's) unless the case says\n"
     "otherwise, every point measured exactly (no noise) unless an SNR is given; the passes until nothing qualifies.\n"
     "Spacing: the smallest spacing between two points over the finest spacing allowed.*\n"),
    ("| Resonance, $Q = 50$ at 1.1 kHz | 3 | 64 | 33.908 | \u221238.239 | 1.042 |\n"
     "| Notch, 40 dB, $Q = 5$ at 1 kHz | 3 | 45 | \u22120.002 | \u221240.000 | 1.316 |\n"
     "| Butterworth, 4th order at 1 kHz | 1 | 37 | 0.000 | \u221280.000 | 20.000 |\n"
     "| Flat | 0 | 0 | 0.000 | 0.000 | 100.000 |\n"
     "| Flat delayed by 1 ms, the phase test on | 4 | 106 | 0.000 | 0.000 | 2.083 |\n"
     "| Butterworth at 1 kHz, the trend test on | 1 | 2 | 0.000 | \u221280.000 | 50.000 |\n"
     "| Resonance at 1.1 kHz, every point at 20 dB SNR | 3 | 52 | 33.850 | \u221238.239 | 1.250 |\n"
     "| Resonance at 1.1 kHz, every point at 40 dB SNR | 3 | 64 | 33.908 | \u221238.239 | 1.042 |\n"
     "| Resonance at 1.1 kHz, a cap of 20 | 1 | 20 | 33.243 | \u221238.239 | 9.091 |\n",
     "| Resonance, $Q = 50$ at 1.1 kHz | 4 | 65 | 33.978 | \u221238.239 | 1.250 |\n"
     "| Notch, 40 dB, $Q = 5$ at 1 kHz | 3 | 53 | \u22120.002 | \u221240.000 | 1.053 |\n"
     "| Butterworth, 4th order at 1 kHz | 1 | 37 | 0.000 | \u221280.000 | 40.000 |\n"
     "| Flat | 0 | 0 | 0.000 | 0.000 | 200.000 |\n"
     "| Flat delayed by 1 ms, the phase test on | 4 | 106 | 0.000 | 0.000 | 4.167 |\n"
     "| Butterworth at 1 kHz, the trend test on | 1 | 2 | 0.000 | \u221280.000 | 100.000 |\n"
     "| Resonance at 1.1 kHz, every point at 20 dB SNR | 3 | 52 | 33.850 | \u221238.239 | 2.500 |\n"
     "| Resonance at 1.1 kHz, every point at 40 dB SNR | 4 | 65 | 33.978 | \u221238.239 | 1.250 |\n"
     "| Resonance at 1.1 kHz, a cap of 20 | 1 | 20 | 33.243 | \u221238.239 | 18.182 |\n"),
    ("**The checks pass on Windows and on the Linux test computer.** On Windows the debug builds ran them; on the Linux test\n"
     "computer a release build of the branch ran them, with no compiler warning.\n",
     "**The checks pass on Windows and on the Linux test computer.** On Windows the debug builds ran them; on the Linux test\n"
     "computer a release build of the branch ran them, with no compiler warning. Both ran with the finest spacing's default\n"
     "at 1/100; after the change to 1/200 the checks it touches ran again on Windows and pass (`dsp_checks`, `fra_check`,\n"
     "`sweep_check`, `preset_check`, `main_check` and the two page checks), with Table 266's values at the new default and\n"
     "the other numbers below unchanged.\n"),
]
INTERFACES = [
    ("default of `engine/src/refine.h` (off, 2 dB, 100, 3, 200, off, 30, off).",
     "default of `engine/src/refine.h` (off, 2 dB, 200, 3, 200, off, 30, off)."),
]


def apply(path, edits):
    raw = path.read_bytes()
    crlf = b"\r\n" in raw
    text = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in edits:
        n = text.count(old)
        if n != 1:
            raise SystemExit(f"{path.name}: expected one match of {old[:60]!r}, found {n}")
        text = text.replace(old, new)
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print("changed", path.name)


apply(NOTES / "framework_plan.md", SECTION)
apply(NOTES / "scripts_archive" / "auto_refinement" / "section108_10.md", SECTION)
apply(NOTES / "interfaces.md", INTERFACES)
