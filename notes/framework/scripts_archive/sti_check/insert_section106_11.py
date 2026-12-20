"""Plan Section 106.11, the STI cross-check against MATLAB on synthetic responses, at the end of Section 106 (from
section106_11.md); a pointer in 106.10's checks; a paragraph at the end of Section 47 on the direct sound cut at the
start; a sentence each in interfaces.md Sections 13.4 and 13.6; this archive's rows. Each replacement must find its
text exactly once. Argument: the repository root.
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
NOTES = ROOT / "notes" / "framework"
HERE = NOTES / "scripts_archive" / "sti_check"


def edit(path, pairs):
    s = path.read_text(encoding="utf-8")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            sys.exit(f"{path.name}: {n} matches for {old[:70]!r}")
        s = s.replace(old, new)
    path.write_text(s, encoding="utf-8", newline="\n")


add = (HERE / "section106_11.md").read_text(encoding="utf-8")
edit(NOTES / "framework_plan.md", [
    ("the Generator; and the Generator setting the band to 89.1 Hz to 11.22 kHz itself when Speech is picked. Each is a "
     "case\nfor the user.\n\n## 107. ",
     "the Generator; and the Generator setting the band to 89.1 Hz to 11.22 kHz itself when Speech is picked. Each is a "
     "case\nfor the user.\n" + add + "\n## 107. "),
    ("among 1.88 million read; this build does not touch the event ring, and the case is reported apart.",
     "among 1.88 million read; this build does not touch the event ring, and the case is reported apart. Section 106.11\n"
     "compares the program with MATLAB on synthetic responses and finds the direct sound cut at the start of each "
     "octave's\nbackward filtering."),
    ("longer sweep or a dedicated microphone raises the INR above 35–45 dB for full $T_{20}$ and $T_{30}$ estimates.\n\n"
     "## 48. ",
     "longer sweep or a dedicated microphone raises the INR above 35–45 dB for full $T_{20}$ and $T_{30}$ estimates.\n\n"
     "**The direct sound is cut at the start of the octave bands (found later, Section 106.11).** Each octave is "
     "filtered\nbackward from the start, and a backward filter moves each sample's band energy ahead of it (Eq. 445), "
     "so the direct\nsound's band energy falls before the start and is not counted: the octave $C_{50}$, $C_{80}$, "
     "$D_{50}$, $T_s$ and EDT leave\nit out, while the broadband values keep it. On a synthetic response with a direct "
     "spike the octave $C_{50}$ came out\n3.6 to 6.4 dB low (Table 263). Section 106.11 sets out three ways to keep it "
     "for the user to choose; nothing is\nchanged yet.\n\n## 48. "),
])
edit(NOTES / "interfaces.md", [
    ("run on the time-reversed response so the filter's own decay falls before the\nstart.",
     "run on the time-reversed response so the filter's own decay falls before the\nstart. As built, the band energy "
     "the backward filter moves before the start is not counted, which leaves the direct\nsound out of the octave "
     "values (framework_plan.md, Section 106.11)."),
    ("run on the time-reversed response (`gateway/src/sti.cpp`), and takes the modulation transfer",
     "run on the time-reversed response (`gateway/src/sti.cpp`; as built from the start, so the direct sound's band "
     "energy,\nwhich the backward filter moves before the start, is left out: framework_plan.md, Section 106.11), and "
     "takes the\nmodulation transfer"),
])
rows = """| `sti_check/gen_sti_cross_cases.py` | The cross-check's eight synthetic responses (noise decays, a $T$ per octave, a direct sound with an echo, a noise floor, a single spike, 44.1 kHz) as float32 files after 0.3 s of zeros, and `cases.txt` with six level cases each (plan Table 261). Argument: the output folder. | Current |
| `sti_check/sti_matlab_cross.m` | MATLAB's `speechTransmissionIndex` on every case of `cases.txt`, with the switches of each case and the noise at $-100$ dB where there is none; writes `matlab_results.csv`. Argument: the cases folder. | Current |
| `sti_check/sti_matlab_cross.cpp` | The program's `sti_mtf` and `sti_result` on the same cases, built on the Linux test computer from a copy of the tree as `gateway/checks/sti_matlab_cross_check.cpp`; CSV to standard output. Argument: the cases folder. | Current |
| `sti_check/compare_sti_cross.py` | Both results compared per case: the STIs, the largest MTI difference and the largest transfer difference, and the closed form of the uniform decays. Arguments: the cases folder and the program's results file. | Current |
| `sti_check/sti_pad_trial.py` | On a copy of the tree only: `sti_mtf` with 0.3 s of zeros before the start, the trial of plan Section 106.11. Argument: the copy's `sti.cpp`. | Historical |
| `sti_check/sti_cross_probe.py` | One case's transfer in one octave beside the octave cut from the spectrum and SciPy's 8th-order band-pass run forward and backward. Arguments: the cases folder, the case, the octave index, the program's results file. | Current |
| `sti_check/sti_cross_cut.py` | The program's steps on the echo response's 500 Hz octave, cut at the start and with zeros before it, and each octave band-pass's ringing time. Argument: the cases folder. | Current |
| `sti_check/room_cut_check.cpp` | The program's room parameters (`room_acoustics`) on the echo response, built on the Linux test computer from a copy of the tree as `gateway/checks/room_cut_check.cpp`. Argument: the response file. | Current |
| `sti_check/room_cut_effect.py` | The room parameters' octave $C_{50}$, $C_{80}$, $D_{50}$ and $T_s$ of the echo response, cut at the start and with zeros before it (plan Table 263). Argument: the cases folder. | Current |
| `sti_check/room_split.py` | The echo response's direct sound, echo and diffuse decay, each part's band energy and its share before the start and in the first 50 ms. Argument: the cases folder. | Current |
| `sti_check/fig_sti_cross.py` | Figures 337 and 338 and the numbers of Table 262 of plan Section 106.11. Argument: the cases folder with the result files. | Current |
| `sti_check/fig_sti_cross_fix.py` | Figures 339 to 341: a flow diagram for each way to keep the direct sound (zeros before the start, the record's samples before it, forward filtering), with the layout check. | Current |
| `sti_check/section106_11.md` | The text of plan Section 106.11 as inserted. | Historical |
| `sti_check/insert_section106_11.py` | Plan Section 106.11, the pointers in Sections 47 and 106.10 and interfaces.md Sections 13.4 and 13.6, and these rows. Argument: the repository root. | Historical |
"""
readme = NOTES / "scripts_archive" / "README.md"
anchor = ("| `sti_check/insert_section106_9_10.py` | Plan Sections 106.9 and 106.10, the plan's updates for the build "
          "(Section 106's opening, Tables 29, 200 and 250, Sections 20 and 25, Figure 17's caption), interfaces.md "
          "Section 13.6 and the periodic noise's sub-kind 2, the STI's state in `parity_data.py` and these rows. "
          "Argument: the repository root. | Historical |\n")
edit(readme, [(anchor, anchor + rows)])
print("inserted")
