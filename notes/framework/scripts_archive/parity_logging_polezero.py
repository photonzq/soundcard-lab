"""framework_plan.md, Section 20 brought up to the program as committed after plan Section 79: two rows built in part
(the logs on disk of the lock-in's history and the Meters trend, Sections 54 to 56; filters from their poles and
zeros, Sections 32.6 and 64), the counts (56 built, 1 in the engine, 10 to build), Figure 17's caption, the next
items, Table 29's rows for those two, for DIM and the arbitrary waveforms (stale: built before) and for the scope, the
spectrum, the filters, the lost buffers and the export (what Sections 52 to 77 added); Section 25's paragraph on what
HP's analysers offer against the program (42 of the 56 at least in part; 4 they offer fully still to build here);
then Figure 17 redrawn by fig_parity_distortion.parity_matrix() alone. parity_data.py's two marks and docstring were
changed by hand before. Every passage must match exactly once, or nothing is written. Run from this folder."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = HERE.parent / "framework_plan.md"

ROWS = [  # (row start, old end, new end) for Table 29
    ("| Oscilloscope with trigger |", "| Built | `src/trigger.cpp`, `src/live.cpp`, the page |",
     "| Built | `src/trigger.cpp`, `src/live.cpp`, the page; triggered averaging (Section 52) and the X–Y display with "
     "the engine's colour grading (Section 76) |"),
    ("| Averaged FFT spectrum with a choice of windows |", "| Built | `src/spectrum.cpp` |",
     "| Built | `src/spectrum.cpp`; vector averaging (Section 52), density units (Section 60) and flat-top windows "
     "whose ends do not step (Section 63) |"),
    ("| Arbitrary waveform from a file or a table |",
     "| Built, short tables | Section 48: `CMD_TABLE_LOAD`, `SRK_TABLE` (harmonic cycle, native loop and one-shot, "
     "WAV/RF64/CSV/recordings); streaming playback ring for long files planned in Section 48.2 |",
     "| Built | Section 48: short tables, `CMD_TABLE_LOAD` and `SRK_TABLE` (harmonic cycle, native loop and one-shot, "
     "WAV/RF64/CSV/recordings), and long files played from disk, `CMD_STREAM_OPEN` (Section 48.2) |"),
    ("| Dynamic intermodulation (DIM) |", "| To build | Section 21 |",
     "| Built | DIM 30 and DIM 100, `meas_dim` in `gateway/src/measure.cpp` (Section 21, Table 33) |"),
    ("| Curve fit and pole-zero synthesis |", "| To build | The frequency-response page |",
     "| Built in part: a filter from its poles and zeros, entered or imported, with its response and its map of roots, "
     "on the Filters page and in the generator (Sections 32.6 and 64); the fit of a model to a measured response to "
     "build | `gateway/src/coeff_import.cpp`, `frontend/web/polezero.js` |"),
    ("| Export and import of results |", "| Built | CSV and WAV export of responses; import to add |",
     "| Built | CSV and WAV export of responses, CSV of the lock-in's history and of the Meters trend (Sections 54 and "
     "55); the import of results (FRD, ZMA) to add |"),
    ("| Reports lost input buffers |", "| Built | Gap records and events of the capture (Section 4) |",
     "| Built | Gap records and events of the capture (Section 4); runs of exact zeros on an input flagged (Section "
     "77) |"),
    ("| Digital filters on the signal |", "| Built | The input filter and the Filters page (Section 27) |",
     "| Built | The input filter and the Filters page (Section 27); FIRs of any shape and coefficients from other tools "
     "(Section 64), run over blocks (Section 71) |"),
    ("| Long-term logging with alarms |", "| To build | The recorder, the results mapping |",
     "| Built in part: the lock-in's history and the Meters trend logged on disk for up to 1000 hours while the user "
     "saves them (Sections 54 to 56); alarms to build | `gateway/src/lockin_disk.cpp`, `gateway/src/meters_log.cpp` |"),
]

EDITS = [
    ("the eight additions of Section 51 (two-input correlation, clipped-frame rejection, band power, spectrogram slices,\n"
     "pulse measurements, Nyquist and Nichols plots, a stored FRA response with difference and ratio, and FRA limit lines):\n"
     "built and offered to the user (a feature built in part counts\n",
     "the eight additions of Section 51 (two-input correlation, clipped-frame rejection, band power, spectrogram slices,\n"
     "pulse measurements, Nyquist and Nichols plots, a stored FRA response with difference and ratio, and FRA limit lines),\n"
     "the lock-in's history and the Meters trend logged on disk (Sections 54 to 56) and filters from their poles and zeros\n"
     "(Sections 32.6 and 64): built and offered to the user (a feature built in part counts\n"),
    ("Of the 67 features, 54 are built and offered to the user.\n",
     "Of the 67 features, 56 are built and offered to the user.\n"),
    ("spectrogram with spectrum and time slices at the cursor (Section 51.4). The generator page offers\n",
     "spectrogram with spectrum and time slices at the cursor (Section 51.4). The scope and the spectrum also average\n"
     "triggered records (Section 52), the spectrum reads in density units such as V/√Hz (Section 60) and offers flat-top\n"
     "windows whose ends do not step (Section 63), and the X–Y display draws one input against another in a window of its\n"
     "own, colour-graded by the engine (Section 76). The generator page offers\n"),
    ("to the input with a noise burst. The capture's gap records report lost input buffers, and the test source simulates an\n"
     "input. Another 1 exists in the engine as code but is not yet offered, because no command or page reaches it: the\n"
     "automation interface that scripts could use. The remaining 12 are still to build.\n",
     "to the input with a noise burst. The lock-in's history and the Meters trend are logged on disk for up to 1000 hours\n"
     "while the user saves them (Sections 54 to 56). The Filters page and the generator take filters as poles and zeros,\n"
     "second-order sections or FIR taps from other tools, with their response and their map of roots (Sections 32.6 and 64).\n"
     "The capture's gap records report lost input buffers, runs of exact zeros on an input are flagged (Section 77), a lost\n"
     "device leaves the engine and its results running until it is reopened (Section 61), and the test source simulates an\n"
     "input. Another 1 exists in the engine as code but is not yet offered, because no command or page reaches it: the\n"
     "automation interface that scripts could use (Section 50 weighs how to offer it). The remaining 10 are still to build.\n"),
    ("features still to build lead with long-term logging with alarms (9.5 of 16), the decay views of a response (6.5)\n"
     "and automated test runs with reports (6.0). Of the features in the engine, the automation interface (10.0) needs\n",
     "features still to build lead with the decay views of a response (6.5 of 16), automated test runs with reports (6.0)\n"
     "and equaliser design (4.5). Of the features in the engine, the automation interface (10.0) needs\n"),
    ("measurements, and the import of FRD and ZMA files.\n",
     "measurements, the import of FRD and ZMA files, alarms on the logs, and the fit of a model to a measured response.\n"),
    ("**The analysers lead in network analysis, the program in audio tests.** Of the 67 features of Figure 17, the\n"
     "analysers offer 31 fully and 17 in part. Of the 47 that the program offers, they offer 37 at least in part. The other\n"
     "10 are audio tests that came after them or lay outside their purpose: THD+N, the dynamic range with a $-60$ dBFS tone,\n"
     "the difference-frequency and multitone distortion figures, distortion against frequency and against level,\n"
     "maximum-length sequences and\n"
     "their responses, impulse responses from logarithmic sweeps, and fractional-octave smoothing. For those tests HP sold\n"
     "a different instrument, the 8903B audio analyser [H10]. In turn, the analysers fully offer 8 features that the\n"
     "program does not offer yet: order tracking with a tachometer, arbitrary waveforms, the stepped sine with automatic\n"
     "resolution and level, curve fitting with pole-zero synthesis, the automation interface, math on traces, limit lines\n"
     "with pass/fail, and programmed test runs. The zoom FFT is also still to add, the program analysing chosen frequencies\n"
     "with the lock-in's demodulators and the harmonic meters instead (Section 20). Two of the 8, the arbitrary waveforms and\n"
     "the automation interface, exist in the engine already. Of the 8, math on traces is offered by the most of the 16\n"
     "programs (Section 20). The gain and phase margin of a loop, which the analysers offer and none\n"
     "of the 16 programs does, is built here (Section 28).\n",
     "**The analysers lead in network analysis, the program in audio tests.** Of the 67 features of Figure 17, the\n"
     "analysers offer 31 fully and 17 in part. Of the 56 that the program offers, they offer 42 at least in part. The other\n"
     "14 are audio tests that came after them or lay outside their purpose: THD+N, the dynamic range with a $-60$ dBFS tone,\n"
     "the difference-frequency, dynamic and multitone distortion figures, distortion against frequency and against level,\n"
     "maximum-length sequences and their responses, impulse responses from logarithmic sweeps, fractional-octave\n"
     "smoothing, the J-test, loudspeaker Thiele–Small parameters and the room-acoustic parameters of ISO 3382. For the\n"
     "audio tests HP sold a different instrument, the 8903B audio analyser [H10]. In turn, the analysers fully offer 4\n"
     "features that the program does not offer yet: order tracking with a tachometer, the stepped sine with automatic\n"
     "resolution and level, the automation interface and programmed test runs. Of the others they offer fully, the program\n"
     "has the arbitrary waveforms, from short tables and from long files played from disk (Section 48), and three only in\n"
     "part: math on traces and limit lines with pass/fail, on the frequency-response page alone (Section 51.7), and\n"
     "pole-zero synthesis without the fit of a model to a measured response (Sections 32.6 and 64). The zoom FFT is also\n"
     "still to add, the program analysing chosen frequencies with the lock-in's demodulators and the harmonic meters\n"
     "instead (Section 20). Of the 4, the automation interface exists in the engine already (Section 50 weighs how to offer\n"
     "it) and is offered by the most of the 16 programs (Section 20). The gain and phase margin of a loop, which the\n"
     "analysers offer and none of the 16 programs does, is built here (Section 28).\n"),
]


def main():
    raw = PLAN.read_bytes().decode("utf-8")
    crlf = raw.count("\r\n")
    if crlf and raw.count("\n") != crlf:
        sys.exit("plan: mixed line endings; nothing written")
    text = raw.replace("\r\n", "\n")
    for old, new in EDITS:
        n = text.count(old)
        if n != 1:
            sys.exit(f"plan: a passage found {n} times, expected 1:\n{old[:110]}\nnothing written")
        if max(len(l) for l in new.split("\n")) > 120:
            sys.exit(f"plan: a new line over 120 characters:\n{new[:110]}\nnothing written")
        text = text.replace(old, new)
    lines = text.split("\n")
    for start, old_end, new_end in ROWS:
        at = [k for k, l in enumerate(lines) if l.startswith(start)]
        if len(at) != 1 or not lines[at[0]].endswith(old_end):
            sys.exit(f"plan: Table 29's row '{start}' not found once with its old end; nothing written")
        lines[at[0]] = lines[at[0]][: len(lines[at[0]]) - len(old_end)] + new_end
    text = "\n".join(lines)
    PLAN.write_bytes(text.replace("\n", "\r\n" if crlf else "\n").encode("utf-8"))
    print(f"plan: {len(EDITS)} passages and {len(ROWS)} rows of Table 29 written")
    sys.path.insert(0, str(HERE))
    import fig_parity_distortion  # noqa: E402  (the feature matrix alone, Figure 17)
    fig_parity_distortion.parity_matrix()


if __name__ == "__main__":
    main()
