"""The documents of the lock-in's phase offsets on the knob: interfaces.md (the lockin page message, Section 8.8 with
Table 8.8, the command table of Section 16.4 and a new Section 16.9) and framework_plan.md Section 59. Run from the
repository's root; each passage must be found exactly once."""
from pathlib import Path


def edit(path, pairs):
    p = Path(path)
    t = p.read_text(encoding="utf-8")
    for old, new in pairs:
        assert t.count(old) == 1, (path, old[:90])
        t = t.replace(old, new)
    p.write_text(t, encoding="utf-8")


SECTION_16_9 = r"""### 16.9 A phase offset set live

The user asked for the phase offsets on the same knob as the frequencies and the levels (Section 8.8). A knob steps a
value many times a second, and a Set builds the demodulator anew, its filter zeroed and its settling started again, so
each step turns the phase of a demodulator that runs instead, as a bench lock-in does when its phase is turned.

**What a turn does.** With $\phi_0$ the phase offset in force and $\phi_0'$ the new one, the output $X + iY$ is
multiplied by $e^{-i(\phi_0' - \phi_0)}$, and so is everything that holds it: the filter's states, the synchronous
mean's buffer, the means before each output, the latest output, the statistics window's history and Auto phase's sums
(Section 16.4, code 52) in the bank, and the section's states and the one-period mean's history and running sum in a
fast demodulator. The output therefore goes on in the new phase at once, without settling again: a component at the
reference's frequency reads $R$ unchanged and $\theta' = \theta - (\phi_0' - \phi_0)$. The offset is kept from $-\pi$ to
$\pi$. A demodulator of the bank turns between two packets, when the command is handled; a fast demodulator takes the
new phase at its next packet with its handover, as it takes a retune (Section 16.8), and both are taken live when they
come before the same packet. A waiting Auto phase is cancelled: the offset is the user's now. The engine keeps the new
offset in the settings it applies again when a stream starts again, and so does the fast demodulators' handover.

| Code | Name | Target | Arguments | Results | Effect |
|---|---|---|---|---|---|
| 78 | `LOCKIN_PHASE` | demodulator 0 to 7, or fast demodulator 0 or 1 | `iargs[0]` 0 a demodulator of the bank, 1 a fast demodulator; `args[0]` the phase offset (rad) | `results[0]` the phase offset in force (rad, $-\pi$ to $\pi$) | Turns the demodulator's phase as above; reply "phase set"; refused with "no such demodulator", "demodulator is off", "phase offset is not a number", "no lock-in", "kind must be 0 bank or 1 fast", and for a fast demodulator "no such fast demodulator" or "fast demodulator is off"; a refusal changes nothing |

**The page messages.** `{type: "lockin", action: "phase", index, phase_deg}` for demodulator `index`, and
`fast_phase` for fast demodulator `index`, send command 78 with the phase in radians. When the engine accepts it the
gateway stores the phase asked for, taken to −180 to 180 degrees, in the demodulator's settings
(`state.lockin.demods[index].phase_deg`, `state.lockin.fast[index].phase_deg`), so that the state reports it and the
page's field follows; it drops a waiting Auto phase of that demodulator, and the panel's line says "demodulator 1: phase
offset set to 30.250°". A refusal reads "demodulator 1: refused: demodulator is off; the settings in force stay", and a
message without `phase_deg` sends nothing and reads "...: refused: no phase given; the settings in force stay".

**The knob.** The Lock-in page's Phase offset fields (`li-phase`, `li-f-phase`) have the knob's button (`li-phase-knob`,
`li-f-phase-knob`); the dialog steps the phase to 0.001° from −180° to 180° and goes round at those bounds instead of
stopping there (Section 8.8). A step sends `phase` or `fast_phase` when the demodulator is on, set by this gateway, with
no other change of its form waiting, and otherwise marks the field for Set demodulator or Set fast demodulator, as
typing does.

**Checks.** `check_lockin_phase` in `scripts_archive/engine_diagnostics/dsp_checks.cpp`, on a tone of 0.2 FS at 1 kHz
whose $\theta$ is 0.7 rad with the offset 0: the bank's demodulator (four sections of 50 ms) set to 0.7 rad turns its
latest output at once ($Y = 5 \times 10^{-10}$ FS), stays settled, and one time constant later reads $Y$ at the same
$5 \times 10^{-10}$ FS and $X = R = 0.2/\sqrt{2}$ to $2 \times 10^{-9}$; $0.7 + 2\pi$ is kept as 0.7 rad; a phase set
while Auto phase waits cancels it; an off demodulator, NaN and demodulator 9 are refused, changing nothing. A fast
demodulator (a one-period mean and a section of 20 ms) turned to 0.7 rad stays valid at the next packet, its frames
since the Set going on, with $Y = 5 \times 10^{-10}$ FS; a retune and a new phase before one packet are both taken live
(the accumulator goes on at the new step); a Set after them starts the accumulator at 0 at the Set's phase.
`gateway/checks/lockin_check.cpp`, `check_phase`: command 78 with 30.25° in radians for the bank and with `iargs[0]` 1
for fast demodulator 2, 190° stored as −170°, the panels' lines, a message without `phase_deg` refused, and a phase set
while Auto phase waits stopping the gateway's questions. `frontend/checks/lockin_units_check.js`, part "the frequency
knob": the phase knob's title, the digits "000.000" behind the blank room of the sign, "Step 1°", a step sent at once, the 100°
digit going round from 201° to −159° and from −259° to 101° with no bound reported, a step waiting for Set demodulator
while another change of the form waits, and the fast demodulator's `fast_phase`.

"""

edit("notes/framework/interfaces.md", [
    ("`retune` for demodulator `index` and `fast_retune` for fast demodulator `index`, with `freq_hz`: the fixed oscillator "
     "retuned live, code 76 (Section 16.8) |",
     "`retune` for demodulator `index` and `fast_retune` for fast demodulator `index`, with `freq_hz`: the fixed oscillator "
     "retuned live, code 76 (Section 16.8). `phase` for demodulator `index` and `fast_phase` for fast demodulator `index`, "
     "with `phase_deg`: the phase offset set live, code 78 (Section 16.9) |"),
    ("| Lock-in: a PLL's start frequency (`li-pf`) | `li-pf-knob` | Hz | 1 mHz |",
     "| Lock-in: a demodulator's Phase offset (`li-phase`) | `li-phase-knob` | ° | 0.001° | −180° to 180°, going round "
     "at the bounds | `phase` (Section 16.9) when the demodulator is on, set by this gateway and with no other change of "
     "its form waiting; otherwise the field waits for Set demodulator, marked as edited |\n"
     "| Lock-in: a fast demodulator's Phase offset (`li-f-phase`) | `li-f-phase-knob` | ° | 0.001° | the same | "
     "`fast_phase` likewise; otherwise the field waits for Set fast demodulator |\n"
     "| Lock-in: a PLL's start frequency (`li-pf`) | `li-pf-knob` | Hz | 1 mHz |"),
    ("into the digits above; a step past a bound stops at the bound and says so.",
     "into the digits above; a step past a bound stops at the bound and says so, except for a phase, which goes round:\n"
     "its whole number is taken into $(N_\\mathrm{min}, N_\\mathrm{max}]$ by whole turns of $N_\\mathrm{max} - "
     "N_\\mathrm{min}$, so that 180.001° reads −179.999° (`wrap` in the target; the step's text is written \"Step 1°\", "
     "without a space)."),
    ("\n## 17.", "\n" + SECTION_16_9 + "## 17."),
])

PLAN = r"""## 59. The lock-in's phase offsets on the knob, turned live

The user asked that the Lock-in page's phase offsets get the same entry panel as the frequencies and the levels, the
knob dialog of interfaces.md, Section 8.8, built on the existing code. A knob steps a value many times a second, and a
Set builds a demodulator anew, its filter zeroed and its settling started again (0.5 s for four sections of 50 ms), so
a phase stepped through Set would leave the output settling after every step. Each step therefore turns the phase of a
demodulator that runs, as a bench lock-in does, and otherwise waits for the panel's Set as typing does.

**The design.** The knob dialog (`knob.js`) gains a target option `wrap`: the phase goes round at −180° and 180° instead
of stopping at a bound, and the step's text writes the degree sign without a space. The Lock-in page's Phase offset
fields of the demodulator and of the fast demodulator get the knob's button, and their targets send the page messages
`phase` and `fast_phase`, throttled to one per 50 ms as the frequency's are. The gateway sends command 78,
`LOCKIN_PHASE`, stores the phase taken to −180° to 180° and drops a waiting Auto phase. The engine turns the bank's
demodulator with the turn that Auto phase uses (Section 58): the filter's states, the synchronous mean's buffer, the
means before each output, the latest output, the statistics' history and Auto phase's sums. A fast demodulator takes the
new phase at its next packet with a flag beside the retune's, turning its section's states and its one-period mean's
history and sum; a retune and a new phase before the same packet are both taken live. The contract is
interfaces.md, Section 16.9.

**Checks.** `check_lockin_phase` (dsp_checks), `check_phase` (lockin_check, 660 checks with it) and the phase knob in
`lockin_units_check.js`, as interfaces.md, Section 16.9 lists them; on a tone whose $\theta$ is 0.7 rad, the bank's
demodulator turned to 0.7 rad reads $Y = 5 \times 10^{-10}$ FS at once and one time constant later, still settled, and
a fast demodulator stays valid with the same $Y$ at its next packet. `scripts_archive/knob/phase_knob_shot.py` renders
the field with its button and the dialog going round from 201° to −159°. All engine and page checks pass; of the
gateway's check programs, `engine_link_check` and `recorder_check` could not run their stand-in engine while another
engine ran on the computer and are not touched by this change. It has not been tried live.

"""

edit("notes/framework/framework_plan.md", [("\n## References\n", "\n" + PLAN + "## References\n")])
print("ok")
