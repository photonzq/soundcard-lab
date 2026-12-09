"""The documents after the SI prefixes and the Generator's rms of non-sine waves: interfaces.md Section 9's format table
(the lock-in table) and Section 22.6 (prefixes as built), framework_plan.md Section 29.8 and Table 57 (the Generator's
volts decided: peak and rms both; a pulse's level left for the user), and frontend/README.md (the Generator line and
the prefixes). Every anchor is checked before any file is written. Run from the repository root:
python edit_docs_si_prefixes.py ."""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
EDITS = {
    "notes/framework/interfaces.md": [
        ("  | Lock-in table | R, X, Y in `sciText`; dB and degrees with 2 decimals; reference and ENBW in Hz with 4 |",
         "  | Lock-in table | R, X, Y in `sciText` in FS rms or as a ratio; in V or Pa as plain decimals of five "
         "significant digits with the row's SI prefix (Section 22.6); dB and degrees with 2 decimals; reference and "
         "ENBW in Hz with 4 |"),
        ("The FRA page finds the loop margins on the gain in V/V once both factors are known, a loop gain being a "
         "ratio of voltages.\n",
         "The FRA page finds the loop margins on the gain in V/V once both factors are known, a loop gain being a "
         "ratio of voltages.\n\n"
         "Values in volts or pascals, and their densities, show with SI prefixes (mV, µV, nV/√Hz, mPa) from "
         "`CalUnits.prefix` and `CalUnits.withPrefix` in `units.js`, which put the magnitude in [1, 1000): values "
         "shown together (an axis, the channels of a table row, a lock-in row's R, X and Y) share the prefix of the "
         "largest, and a live readout keeps its prefix while its magnitude stays from 0.9 of it up to the next "
         "prefix, so that it does not flicker below a decade and never shows four integer digits. dB units, FS, "
         "ratios and Hz take none. Fields the user types volts in stay in V, and the exports and everything sent to "
         "the gateway or the engine stay in base units. A scope axis shared by a converted channel and one left in "
         "full scale keeps plain numbers, since a prefix would scale the full-scale values too. The Generator page "
         "shows the rms of a square or pulse ($2a\\sqrt{d(1-d)}$ for duty $d$), a triangle and a sawtooth "
         "($a/\\sqrt{3}$) and a maximum-length sequence ($a$) beside their peak $K a$, from the engine's waveforms "
         "(`engine/src/generator.cpp`, `wave_value`); it is the ideal waveform's rms, and the band-limited wave the "
         "engine plays is lower, by about 1 % at 1 kHz and 10 % at 10 kHz for a square at 48 kHz.\n"),
    ],
    "notes/framework/framework_plan.md": [
        ("and the Generator\npage's volts of non-sine waves are left for the user, built as the first case.",
         "and the Generator\npage's volts of non-sine waves show both, the peak and the rms (the user: \"show its rms "
         "as well\"). One point is left for the user: the engine's pulse of duty $d$ runs from $-2ad$ to $2a(1-d)$, so "
         "the level the page calls its peak, $K a$, is half its peak to peak, and its true peak is "
         "$2 K a \\max(d, 1-d)$."),
        ("| The volts of a square, triangle, sawtooth or sequence on the Generator page | Their peak, $K a$ (as built) "
         "| Exact for any shape; their level in dB stays that of a sine with the same peak |\n"
         "| | Their rms, which depends on the shape: $K a$ for a square, $K a/\\sqrt{3}$ for a triangle or a sawtooth "
         "| Comparable with a true-rms DMM's reading |",
         "| The volts of a square, triangle, sawtooth or sequence on the Generator page | The peak $K a$ and the rms "
         "beside it: $2 K a \\sqrt{d(1-d)}$ for a square or pulse of duty $d$, $K a/\\sqrt{3}$ for a triangle or a "
         "sawtooth, $K a$ for the sequence. Decided | Exact peak for any shape and a figure to compare with a true-rms "
         "DMM; the rms is the ideal waveform's, the band-limited one lower by about 1 % at 1 kHz for a square |\n"
         "| A pulse's level on the Generator page | $K a$ called its peak (as built) | Half its peak to peak; its true "
         "peak is $2 K a \\max(d, 1-d)$, for example 360 mV for a 10 % pulse shown as 200 mV. Open |\n"
         "| | Its peak to peak, $2 K a$, or its true peak | Says what the pulse swings; what is played does not change |"),
    ],
    "frontend/README.md": [
        ("a square, triangle, sawtooth or sequence in V peak (its level in dB that of a sine with the same peak)",
         "a square, triangle, sawtooth or sequence in V peak with its rms beside it (the ideal waveform's; the "
         "band-limited one played is lower, by about 1 % at 1 kHz for a square)"),
        ("The exports (each trace's CSV and the snapshots) keep",
         "Values in volts and pascals show with SI prefixes (mV, µV, nV/√Hz, mPa), one per axis or table row, held "
         "while a reading dips just below a decade; fields typed in volts and every export stay in V and Pa. "
         "The exports (each trace's CSV and the snapshots) keep"),
    ],
}
out = {}
for rel, edits in EDITS.items():
    t = (ROOT / rel).read_text(encoding="utf-8")
    for old, new in edits:
        if t.count(old) != 1:
            raise SystemExit(f"{rel}: anchor found {t.count(old)} times: {old[:80]!r}; nothing written")
        t = t.replace(old, new)
    out[rel] = t
for rel, t in out.items():
    (ROOT / rel).write_text(t, encoding="utf-8", newline="\n")
    print(f"{rel}: {len(EDITS[rel])} edits")
