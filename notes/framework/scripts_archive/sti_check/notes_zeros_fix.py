"""The notes of the zeros-before-the-start fix (plan Section 109, the user's choice: 0.3 s, in the STI and the room
parameters, the room parameters' energy counted at the start): the fix as built at the end of Section 109, Table 264's
first row and the paragraph that introduces it, Section 47's paragraph, Section 106.10's counts and Table 253's two
values that the fix moved, interfaces.md Sections 13.4 and 13.6, the trial script's docstring, and this archive's rows.
Each replacement must find its text exactly once. Argument: the repository root.
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
NOTES = ROOT / "notes" / "framework"
HERE = NOTES / "scripts_archive" / "sti_check"


def edit(path, pairs, append=None):
    s = path.read_text(encoding="utf-8")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            sys.exit(f"{path.name}: {n} matches for {old[:70]!r}")
        s = s.replace(old, new)
    if append:
        s = s.rstrip("\n") + "\n" + append
    path.write_text(s, encoding="utf-8", newline="\n")


BUILT = """
**The user chose zeros before the start, 0.3 s, in the STI and in the room parameters, with the room parameters'
energy counted at the start; built.** In `gateway/src/sti.cpp` each octave's band-pass now runs backward over the
response and over 0.3 s of zeros placed before the start, and Eq. 433 takes the energy over both, the energy moved into
the zeros kept at its own times, as the trial did. In `gateway/src/room_acoustics.cpp` the same zeros lie before the
start, and the band energy that falls in them is added to the start's sample, the arrival time ISO 3382-1 defines, as
the user chose: $C_{50}$, $C_{80}$, $D_{50}$, $T_s$ and the Schroeder curve of each octave now count the direct sound
from $t = 0$. 0.3 s leaves under $10^{-9}$ of the energy of every octave band-pass of either kind. On the Linux test
computer the 48 cases give the trial's values to every digit, so Table 262's column with zeros and Figure 337's squares
are the program's as built: every case within 0.0039 of MATLAB. The echo response's room parameters are those of Table
263's columns with zeros: $C_{50}$ 1.22, 4.92 and 3.45 dB at 125 Hz, 500 Hz and 2 kHz, against 3.13 dB broadband. On A-21's
response with its levels the STI is 0.3115 against the published 0.311, and the transfer at 0.63 Hz lies within 0.0052
of its Step 3 instead of 0.0061.

Two checks now hold the direct sound in place. `sti_check` compares two equal spikes 0.2 s apart with one: in every
octave from 500 Hz up the pair's transfer is the single spike's times $\\lvert \\cos(\\pi F \\tau) \\rvert$, Eq. 433 of
$e(t) + e(t - \\tau)$, at 1.26 and 2.00 Hz, and agrees to $10^{-14}$; without the zeros the first spike is lost and the
pair reads as one. `room_acoustics_check` gives a response a direct sound as strong as its whole reverberation, which
makes $D_{50}$ the same in the broadband and in every octave, both spectra being flat; the 2, 4 and 8 kHz octaves read
0.771, 0.733 and 0.748 against 0.741 broadband, within 0.06, where without the zeros they would read about 0.25 lower.
The decaying noise impulse of `sti_check`, whose direct sound now counts, gives 0.5948 against the closed form's 0.5883
of a decay without one (0.5933 before). The engine and the gateway built without a warning, and every engine diagnostic
and gateway check passed: `sti_check` 76 checks without `a21.fb` and 85 with it, `room_acoustics_check` 75.
`files_check` failed once, its page not found, because the tree sent for the run held no `frontend/`; with it, it
passed 509 of 509. No page changed, so the page checks were not run again.
"""

plan = NOTES / "framework_plan.md"
edit(plan, [
    ("**Three ways to keep the direct sound, for the user to choose (Table 264).** Nothing in the repository was changed.",
     "**Three ways to keep the direct sound, for the user to choose (Table 264).** The user chose the first; the last\n"
     "paragraph of this section gives it as built."),
    ("own; where the room parameters count the energy before the start | On a copy: all 48 cases within 0.004 of MATLAB |",
     "own; where the room parameters count the energy before the start | Built, 0.3 s, the energy counted at the start "
     "in the room parameters: all 48 cases within 0.004 of MATLAB |"),
    ("**The direct sound is cut at the start of the octave bands (found later, Section 109).** Each octave is filtered\n"
     "backward from the start, and a backward filter moves each sample's band energy ahead of it (Eq. 445), so the direct\n"
     "sound's band energy falls before the start and is not counted: the octave $C_{50}$, $C_{80}$, $D_{50}$, $T_s$ and EDT\n"
     "leave it out, while the broadband values keep it. On a synthetic response with a direct spike the octave $C_{50}$ came\n"
     "out 3.6 to 6.4 dB low (Table 263). Section 109 sets out three ways to keep it for the user to choose; nothing is\n"
     "changed yet.\n",
     "**The direct sound is counted in the octave bands (Section 109).** Each octave is filtered backward from the start,\n"
     "and a backward filter moves each sample's band energy ahead of it (Eq. 445). As first built, the direct sound's band\n"
     "energy therefore fell before the start and was not counted: the octave $C_{50}$, $C_{80}$, $D_{50}$, $T_s$ and EDT\n"
     "left it out, while the broadband values kept it, and on a synthetic response with a direct spike the octave $C_{50}$\n"
     "came out 3.6 to 6.4 dB low (Table 263). By the user's choice, 0.3 s of zeros now lie before the start, the band\n"
     "energy that falls in them is added at the start, and the octaves count the direct sound as the broadband values do.\n"),
    ("gateway built without a warning, every engine diagnostic and gateway check passed (`sti_check` 65 checks without\n"
     "`a21.fb`, 74 with it; `preset_check` 108)",
     "gateway built without a warning, every engine diagnostic and gateway check passed (`sti_check` 65 checks without\n"
     "`a21.fb`, 74 with it, 76 and 85 since Section 109's fix; `preset_check` 108)"),
    ("| A decaying noise impulse, $T = 1$ s | STI of the response alone 0.5933 | 0.5883, the closed form |",
     "| A decaying noise impulse, $T = 1$ s | STI of the response alone 0.5933; 0.5948 with its direct sound counted "
     "(Section 109) | 0.5883, the closed form |"),
    ("| A-21's impulse response through the whole chain | Transfer at 0.63 Hz within 0.0061 of Step 3; STI 0.3119 |",
     "| A-21's impulse response through the whole chain | Transfer at 0.63 Hz within 0.0061 of Step 3; STI 0.3119; "
     "0.0052 and 0.3115 since Section 109's fix |"),
], append=BUILT)

edit(NOTES / "interfaces.md", [
    ("start. As built, the band energy the backward filter moves before the start is not counted, which leaves the direct\n"
     "sound out of the octave values (framework_plan.md, Section 109).",
     "start. The filter also runs over 0.3 s of zeros placed before the start, and the band energy it moves into them,\n"
     "the direct sound's, is added at the start (framework_plan.md, Section 109)."),
    ("run on the time-reversed response (`gateway/src/sti.cpp`; as built from the start, so the direct sound's band energy,\n"
     "which the backward filter moves before the start, is left out: framework_plan.md, Section 109), and takes the\n"
     "modulation transfer",
     "run on the time-reversed response and over 0.3 s of zeros placed before the start, where the direct sound's band\n"
     "energy, moved ahead of the start, is kept at its own times (`gateway/src/sti.cpp`; framework_plan.md, Section 109),\n"
     "and takes the modulation transfer"),
])

edit(HERE / "sti_pad_trial.py", [
    ("after 278 ms). Not a fix for the repository: the user decides how to fix it.",
     "after 278 ms). The user then chose this fix, built in sti.cpp and room_acoustics.cpp (plan Section 109)."),
])

rows = """| `sti_check/zeros_fix_wrap.py` | The zeros-before-the-start fix (0.3 s, the user's choice) in `sti.cpp` and `room_acoustics.cpp`, and its two checks: comments and lines wrapped to 120 characters and the checks' header comments. Argument: the repository root. | Historical |
| `sti_check/notes_zeros_fix.py` | The fix as built at the end of plan Section 109, Table 264's first row, Section 47's paragraph, Section 106.10's counts and Table 253's moved values, interfaces.md Sections 13.4 and 13.6, and these rows. Argument: the repository root. | Historical |
"""
anchor_start = "| `sti_check/move_section106_11_to_109.py` |"
readme = NOTES / "scripts_archive" / "README.md"
lines = readme.read_text(encoding="utf-8").split("\n")
idx = [i for i, l in enumerate(lines) if l.startswith(anchor_start)]
if len(idx) != 1:
    sys.exit("README: the move script's row not found once")
lines[idx[0] + 1:idx[0] + 1] = rows.rstrip("\n").split("\n")
readme.write_text("\n".join(lines), encoding="utf-8", newline="\n")
print("notes written")
