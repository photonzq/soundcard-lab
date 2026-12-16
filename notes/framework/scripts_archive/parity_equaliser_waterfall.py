"""framework_plan.md, Section 20 brought up to the program as committed after plan Section 80.7, by a second pass over
the features still to build: equaliser design counted as built in part (the parametric and graphic equalisers of the
generator's filter, Section 31, and the calibration's equaliser designed to a target by least squares, Section 29),
so 57 built, 1 in the engine and 9 to build; the 3D waterfall of Section 80.7 named in Figure 17's caption, in what
the program offers and in the spectrogram's row; the next items (speech intelligibility third, 3.5 of 16); Table 29's
rows for the spectrogram, equaliser design, uncertainty estimates (what exists so far and the user's decision on the
calibration's uncertainty) and the export of results (the impedance's ZMA, which the row did not name); Section 25's
paragraph on what HP's analysers offer against the program (42 of the 57 at least in part). Each edited paragraph is
joined and wrapped again at 120 characters, with guards: every passage must match exactly once in its paragraph, no
inline math span may be split, and no wrapped line may start with list, heading, quote or table markup; otherwise
nothing is written. Then Figure 17 is redrawn by fig_parity_distortion.parity_matrix() alone, and the counts and the
scores of every column are printed (a partial mark counted as half; this program's rows built in part counted as half).
parity_data.py's mark and docstring were changed by hand before. Run from this folder."""
import re
import sys
import textwrap
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = HERE.parent / "framework_plan.md"
WIDTH = 120

PARAGRAPHS = [  # (start of the paragraph, [(old, new), ...]); old and new are on one line each, as joined
    ("*Figure 17. The 67 features of 16 established programs", [
        ("the lock-in's history and the Meters trend logged on disk (Sections 54 to 56) and filters from their poles "
         "and zeros (Sections 32.6 and 64): built and offered to the user",
         "the lock-in's history and the Meters trend logged on disk (Sections 54 to 56), filters from their poles and "
         "zeros (Sections 32.6 and 64) and the 3D waterfall of the spectrogram's rows (Section 80.7): built and "
         "offered to the user"),
    ]),
    ("**Where the program stands.**", [
        ("Of the 67 features, 56 are built and offered to the user.",
         "Of the 67 features, 57 are built and offered to the user."),
        ("spectrogram with spectrum and time slices at the cursor (Section 51.4). The scope and the spectrum also "
         "average",
         "spectrogram with spectrum and time slices at the cursor (Section 51.4), whose rows a 3D waterfall draws as a "
         "stack of spectra in a window of its own, with logarithmic or linear axes and ranges set by the user (Section "
         "80.7). The scope and the spectrum also average"),
        ("bursts and a tone locked to an FFT bin.",
         "bursts and a tone locked to an FFT bin, each source with a filter of its own that offers parametric and "
         "graphic equalisers (Section 31)."),
        ("The Calibration page turns full scale into volts per input and output, into pascals with a calibrator or a "
         "microphone's sensitivity and correction file, and compensates the interface's loopback curve (Section 29).",
         "The Calibration page turns full scale into volts per input and output and into pascals with a calibrator or "
         "a microphone's sensitivity, and compensates the interface's loopback curve, a microphone's correction file "
         "or a single-channel response measured on the frequency-response page with an equaliser of peaking and "
         "shelving sections that it designs to a target by least squares (Section 29)."),
        ("The remaining 10 are still to build.", "The remaining 9 are still to build."),
    ]),
    ("**The next items.**", [
        ("features still to build lead with the decay views of a response (6.5 of 16), automated test runs with "
         "reports (6.0) and equaliser design (4.5).",
         "features still to build lead with the decay views of a response (6.5 of 16), automated test runs with "
         "reports (6.0) and speech intelligibility (3.5)."),
        ("the import of FRD and ZMA files, alarms on the logs, and the fit of a model to a measured response.",
         "the import of FRD and ZMA files, alarms on the logs, the fit of a model to a measured response, and an "
         "equaliser designed for a device under test, with its sections shown and exported."),
    ]),
    ("**The analysers lead in network analysis, the program in audio tests.**", [
        ("Of the 56 that the program offers, they offer 42 at least in part. The other 14 are audio tests that came "
         "after them or lay outside their purpose:",
         "Of the 57 that the program offers, they offer 42 at least in part. The other 15 are audio tests and tools "
         "that came after them or lay outside their purpose:"),
        ("loudspeaker Thiele–Small parameters and the room-acoustic parameters of ISO 3382. For the audio tests",
         "loudspeaker Thiele–Small parameters, the room-acoustic parameters of ISO 3382 and equaliser design. For the "
         "audio tests"),
    ]),
]

ROWS = [  # (row start, old end, new end) for Table 29
    ("| Spectrogram or waterfall |", "| Built | The gateway's spectrogram rows, the page |",
     "| Built | The gateway's spectrogram rows, the page; the 3D waterfall of those rows in a window of its own, with "
     "logarithmic or linear axes and ranges set by the user (Section 80.7) |"),
    ("| Equaliser design |", "| To build | Frequency responses |",
     "| Built in part: parametric and graphic equalisers in the filter of each generator source (peaking, notch and "
     "shelving sections with $Q$ from 0.1 to 100, a graphic equaliser of 10 or 31 IEC 61260-1 bands, a FIR from a "
     "wanted response; Section 31); the calibration's equaliser of peaking and shelving sections, designed to a "
     "target by bounded least squares from a loopback curve, a microphone's file or a single-channel response "
     "measured on the FRA page, and run on the input (Section 29); an equaliser designed for a device under test, "
     "its sections shown and exported, to build, and the input filter's kinds the user's open decision (Section "
     "32.7) | `frontend/web/filterblocks.js`, `gateway/src/calibration_calc.cpp` |"),
    ("| Uncertainty estimates |", "| To build | |",
     "| To build | The lock-in's mean and standard deviation over a window (Section 22), the FRA's signal-to-noise "
     "ratio at each point (Section 45) and the statistics of the histogram (Section 42); the calibration's "
     "uncertainty is left out for now, the user's decision (Section 29.7) |"),
    ("| Export and import of results |",
     "| Built | CSV and WAV export of responses, CSV of the lock-in's history and of the Meters trend (Sections 54 and "
     "55); the import of results (FRD, ZMA) to add |",
     "| Built | CSV and WAV export of responses, CSV and ZMA of an impedance (interface note, Section 13.1), CSV of "
     "the lock-in's history and of the Meters trend (Sections 54 and 55); the import of results (FRD, ZMA) to add |"),
]

IN_PART = [  # this program's rows built in part (Table 29 names what is left), by their names in parity_data.py
    "Zoom FFT or chosen frequencies", "AM, FM, PM demodulation", "Modulation and bursts",
    "Dither, J-test, jitter signal", "Windows, phase, group delay", "Curve fit, pole-zero synthesis",
    "Recording, offline analysis", "Export and import of results", "Math on traces, user functions",
    "Long-term logging with alarms", "Limit lines, pass/fail", "Equaliser design",
]

MARKUP_START = re.compile(r"^(- |\* |\+ |#|>|\||\d+[.)] )")


def fail(msg):
    sys.exit(f"plan: {msg}; nothing written")


def rewrap(lines, start, subs):
    at = [k for k, line in enumerate(lines) if line.startswith(start)]
    if len(at) != 1:
        fail(f"the paragraph '{start}' found {len(at)} times, expected 1")
    i = j = at[0]
    while j < len(lines) and lines[j].strip():
        j += 1
    for a, b in zip(lines[i:j - 1], lines[i + 1:j]):
        if a.endswith("-") and b[:1].islower():
            fail(f"a word broken at a hyphen in '{start}'")
    text = " ".join(line.strip() for line in lines[i:j])
    for old, new in subs:
        n = text.count(old)
        if n != 1:
            fail(f"in '{start}' a passage found {n} times, expected 1:\n{old[:110]}")
        text = text.replace(old, new)
    out = textwrap.wrap(text, width=WIDTH, break_long_words=False, break_on_hyphens=False)
    for line in out:
        if line.count("$") % 2:
            fail(f"an inline math span split in '{start}':\n{line[:110]}")
        if MARKUP_START.match(line):
            fail(f"a wrapped line starts with markup in '{start}':\n{line[:110]}")
        if len(line) > WIDTH:
            fail(f"a wrapped line over {WIDTH} characters in '{start}':\n{line[:110]}")
    if " ".join(out).split() != text.split():
        fail(f"the words of '{start}' changed in wrapping")
    return lines[:i] + out + lines[j:]


def scores():
    sys.path.insert(0, str(HERE))
    from parity_data import N_SOFTWARE, PROGRAMS, rows  # noqa: E402
    rs = list(rows())
    names = [r[1] for r in rs]
    for n in IN_PART:
        if n not in names or next(r for r in rs if r[1] == n)[3] != "B":
            sys.exit(f"parity_data: '{n}' is not a built row")
    built = [r for r in rs if r[3] == "B"]
    print(f"this program: {len(built)} built ({len(built) - len(IN_PART)} fully, {len(IN_PART)} in part), "
          f"{sum(r[3] == 'E' for r in rs)} in the engine, {sum(r[3] == 'T' for r in rs)} to build")
    value = {"Y": 1.0, "P": 0.5}
    totals = {p: sum(value.get(r[2][k], 0.0) for r in rs) for k, p in enumerate(PROGRAMS)}
    totals["This program"] = sum(0.5 if r[1] in IN_PART else 1.0 for r in built)
    print(f"scores of {len(rs)}, a partial mark (or a row built in part here) counted as half:")
    for p, s in sorted(totals.items(), key=lambda kv: -kv[1]):
        print(f"   {s:5.1f}  {p}")
    core = [r for r in rs if sum(x in "YP" for x in r[2][:N_SOFTWARE]) >= 8]
    n_core_built = sum(r[3] == "B" for r in core)
    print(f"offered by 8 or more of the {N_SOFTWARE} programs: {len(core)}, built here {n_core_built};"
          f" not built: {[r[1] for r in core if r[3] != 'B']}")


def main():
    raw = PLAN.read_bytes().decode("utf-8")
    crlf = raw.count("\r\n")
    if crlf and raw.count("\n") != crlf:
        fail("mixed line endings")
    lines = raw.replace("\r\n", "\n").split("\n")
    for start, subs in PARAGRAPHS:
        lines = rewrap(lines, start, subs)
    for start, old_end, new_end in ROWS:
        at = [k for k, line in enumerate(lines) if line.startswith(start)]
        if len(at) != 1 or not lines[at[0]].endswith(old_end):
            fail(f"Table 29's row '{start}' not found once with its old end")
        lines[at[0]] = lines[at[0]][: len(lines[at[0]]) - len(old_end)] + new_end
    text = "\n".join(lines)
    PLAN.write_bytes(text.replace("\n", "\r\n" if crlf else "\n").encode("utf-8"))
    print(f"plan: {len(PARAGRAPHS)} paragraphs wrapped again and {len(ROWS)} rows of Table 29 written")
    scores()
    sys.path.insert(0, str(HERE))
    import fig_parity_distortion  # noqa: E402  (the feature matrix alone, Figure 17)
    fig_parity_distortion.parity_matrix()
    print("Figure 17 redrawn")


if __name__ == "__main__":
    main()
