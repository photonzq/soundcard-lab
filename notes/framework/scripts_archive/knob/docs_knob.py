"""interfaces.md: Section 8.8 (the frequency and level knob: the user's choices, the dialog's markup, Table 8.8 of the
fields, the digits, sending and holding, placement, checks), Section 16.8 (a fixed oscillator retuned live: command
76, the phase base, the filter, the settled flag, the statistics, the synchronous mean, the fast demodulators,
refusals, the page messages retune and fast_retune, checks), the command's row in Section 16.4, and the page message
lockin's actions retune and fast_retune in Section 8's table.

Argument: the repository root.
"""
import sys
from pathlib import Path

P = Path(sys.argv[1]) / "notes/framework/interfaces.md"
s = P.read_text(encoding="utf-8")
nl = "\r\n" if "\r\n" in s else "\n"

S88 = r'''### 8.8 A frequency or a level stepped digit by digit

The user asked for a way to set a frequency as with the knob of a bench instrument: a button beside the plain field
opens a dialog in which one digit is chosen and stepped with + and −. The user then asked for the same on levels, in
full scale or in a calibrated unit. The user's choices: a step of a lock-in demodulator's fixed oscillator retunes it
live, the phase going on and the filter keeping its state (Section 16.8); the knob also on the generator's tone
frequencies; digits down to 1 mHz for a frequency; the arrow keys and the mouse wheel as well as the buttons; no
frequency ramp (a step is a jump of the frequency, Section 16.8; a tone keeps its cross-fade, Section 8.6); for levels,
the tones and the sources, to 0.01 dB in a unit of dB and 1 µV in volts, with no guard on large upward steps (the
field's largest value and the generator's own level limit still hold); and on every level knob a switch between the
level's dB unit and its absolute unit, a full-scale level shown as $10^{L/20}$ of the field's own quantity in FS, to
$10^{-6}$ FS. The code is `frontend/web/knob.js`, used by the
main page, the Generator page and the Lock-in page.

**The dialog** is not modal (opened with `show()`), so the page stays in use while it is open; Close and Escape shut it.
Its markup, the same on the three pages: `knob-dialog`, the title `knob-title` with an information icon `knob-about-i`
whose bubble `knob-about` explains the controls; the digits `knob-digits` and the unit `knob-unit` beside them; the
buttons `knob-minus` and `knob-plus` with the chosen digit's step between them, `knob-step` ("Step 100 mHz", "Step
0.01 dBV", "Step 1 µV"); the line `knob-note`, which says what a step does now ("Each step retunes the demodulator at
once.", "Not applied: press Set demodulator.", "The tone is off: Start tone plays this frequency.") or that the value
stopped at a bound ("At the largest value, 23999.999 Hz."), in room of its own two lines high so that nothing below it
moves; and `knob-close`. The button beside a field (class `knob-open`, "±") shares the field's cell of the form
(`span.knob-field`) and is hidden with the field when the page hides it (a source kind without a level, volts not
chosen).

**The digits.** With $d$ the number of decimals (3 for a frequency, 2 for dB, 6 for volts), the field's value $v$ is
held as the whole number $N = \mathrm{round}(v \cdot 10^d)$, kept within $\lceil v_\mathrm{min} 10^d \rceil$ and
$\lfloor v_\mathrm{max} 10^d \rfloor$. The dialog shows as many digits above the point as the bound of larger
magnitude has, grouped by three, the leading zeros grey, and before them a sign where the range reaches below 0 (a
minus, a plus, or a figure space at 0). A step of the digit of $10^p$ adds $\pm 10^{p+d}$ to $N$, so that it carries
into the digits above; a step past a bound stops at the bound and says so. A digit is chosen by a click, by the arrow
keys Left and Right, or by the wheel over it; + and −, the arrow keys Up and Down and the wheel (up raises) step it.
Each step writes the field with $d$ decimals and calls the page's `apply`, which does what a typed change of the field
does (Table 8.8). The dialog starts on the units digit ($p = 0$) for each field and keeps the digit chosen while it
stays on that field.

**Sending.** The messages of a run of steps go out at most one per 50 ms: the first at once, then the latest value
when the 50 ms are up, so that the last value is always sent (`Knob.throttle`). A field the knob stepped is left alone
by the page's following of the state for 1.5 s after the last step (`Knob.holds`, in each page's `follow` and the
Generator page's `followField`), so that a state message sent before the gateway had the step does not put the old
value back; after that the field follows the state again, and a value set elsewhere comes into the field and into the
open dialog (`Knob.refresh` at each state message).

*Table 8.8. The fields with a knob, their unit, finest digit and range, and what a step does.*

| Page and field | Button | Unit | Finest digit | Range | A step |
|---|---|---|---|---|---|
| Lock-in: a demodulator's Frequency (`li-freq`) | `li-freq-knob` | Hz | 1 mHz | 0.001 Hz to the last millihertz below $f_s/(2h)$, $f_s$ the input's rate, $h$ the form's harmonic | `retune` (Section 16.8) when the demodulator is on, on a fixed oscillator, set by this gateway and with no other change of its form waiting; otherwise the field waits for Set demodulator, marked as edited |
| Lock-in: a fast demodulator's Frequency (`li-f-freq`) | `li-f-freq-knob` | Hz | 1 mHz | the same with its harmonic | `fast_retune` likewise; otherwise the field waits for Set fast demodulator |
| Lock-in: a PLL's start frequency (`li-pf`) | `li-pf-knob` | Hz | 1 mHz | 0 (the PLL finds it) to the last millihertz below $f_s/2$ | the field waits for Start PLL |
| Main page: the tone generator's Frequency (`freq`) | `freq-knob` | Hz | 1 mHz | 1 Hz to the last millihertz below half the output's rate | a playing tone: the tone message (a cross-fade, Section 8.6); a tone that is off: kept for Start tone, marked as edited |
| Main page: the tone generator's Peak level (`level`) | `level-knob` | dBFS | 0.01 dB | −160 to 0 dBFS | the same |
| Generator page: the tone dialog's Frequency (`t-freq`) | `t-freq-knob` | Hz | 1 mHz | as on the main page | the tone's settings sent, as a change of the field sends them |
| Generator page: the tone dialog's level (`t-level`) | `t-level-knob` | the label's: dBFS, dBV or dBu | 0.01 dB | 160 dB below the field's largest value to it | the tone's settings sent; the field in volts written from it |
| Generator page: the tone dialog's level in volts (`t-volts`) | `t-volts-knob` | V rms | 1 µV | 1 µV to the field's largest value | the tone's settings sent; the dB field written from it, the volts field kept as stepped |
| Generator page: the source dialog's level (`d-level`) | `d-level-knob` | the label's | 0.01 dB | as `t-level` | the source's settings sent when the dialog's fields are valid (a source that plays cross-fades; one that does not keeps them for its start); the field in volts and the rms below them written |
| Generator page: the source dialog's level in volts (`d-volts`) | `d-volts-knob` | the label's: V rms, V (peak) or V (peak to peak) | 1 µV | as `t-volts` | as `d-level`; the dB field written from it |

A level stepped in volts writes only the dB field beside it: the conversion that a typed value in volts takes
(`levelFromVolts`) writes the volts field again with four significant figures, which would undo a step of 1 µV. A tone
locked to a bin of the main page's spectrum plays the centre of the bin nearest the frequency stepped, as it does for a
typed one; the field holds the frequency asked for.

**The other form of a level.** For a level the dialog shows a Unit list (`knob-form`) in place of the unit's text
(hidden for a frequency): a field in dB offers its absolute form, FS for dBFS ($x = 10^{L/20}$, the same quantity as
the field: a peak where the label says peak) and V rms for dBV and dBu ($x = r\,10^{L/20}$ with $r = 1$ V, and
$r = \sqrt{0.6} = 0.7746$ V for 0 dBu), stepped to $10^{-6}$ FS or 1 µV; a field in volts offers dBV
($L = 20\log_{10}(x/1\,\mathrm{V})$ of the field's quantity), stepped to 0.01 dB. In the other form a step writes the
field in its own unit with digits enough to hold it: a dB field as $L = 20\log_{10}(x/r)$ to six decimals (a step of
$10^{-6}$ FS at 0.1 FS is $8.7 \times 10^{-5}$ dB, which two decimals would lose), a field in volts as
$x = 10^{L/20}$ V to nine. The form chosen is kept for each field while the page is open; the digit chosen first is
0.001 FS or 1 mV in the absolute form and 1 dB in dBV. The level fields take any value (`step="any"`, 0.5 before): with
a step of 0.5 a browser counts −19.99 as invalid, and the pages' field checks (`checkValidity`) would refuse what the
knob writes; their spin arrows now move by 1 dB.

**Placement.** The dialog opens to the left of the panel (or dialog) that holds the field, its top 40 px above the
button, inside the window; where there is no room on the left (the Generator page's tone and source dialogs at the
window's left edge), to its right.

**Checks.** `frontend/checks/lockin_units_check.js`, part "the frequency knob", the Lock-in page run whole with the
check's own clock and timers: the dialog opened non-modally; at 48 kHz the digits "01000.000", "Step 1 Hz" and the line
saying a step retunes at once; + writing 1001.000 and sending `retune` for demodulator 1 at once, the field not marked;
two more steps within 50 ms sending nothing until the 50 ms are up, then 1003 once; a digit chosen by a click, by the
wheel (up three times: 1003.003 sent; down over the 10 mHz digit: chosen and stepped) and by ArrowLeft, ArrowUp and
ArrowDown stepping it; a state that has not caught up leaving the field alone, and the field and the dialog following
the state after 1.5 s; the 10 kHz digit stopping at 23999.999 Hz and saying so; with another change of the form
waiting, nothing sent, the field marked, "not applied: press Set demodulator" on the panel and in the dialog; the button
disabled with its field for a PLL reference; the fast demodulator's `fast_retune`; the PLL's start frequency waiting for
Start PLL; Close. `page_logic_check.js`: the tone generator's frequency and level, off (kept, marked, nothing sent) and
playing (the tone message with 1001.1 Hz, with −18 dBFS), the level's sign and digits ("−020.00"), its bounds −160 and
0 dBFS (shown with a blank sign) and their notes, and its Unit list: dBFS and FS, 0 dBFS as 1.000000 and −20 dBFS as
0.100000 FS, a step of $10^{-6}$ FS written to the dBFS field as $20\log_{10}(0.100001)$ to six decimals and sent to
$1.4 \times 10^{-7}$ dB, and back in dBFS. `generator_page_check.js`: the tone dialog's frequency (the tone's
settings with 1001 Hz); source 3's level in dBFS (sent with −19 dB); with output 1 calibrated ($K = 2$ V/FS), the tone's
level in dBV stepped by 1 dB and sent as that less $20\log_{10}(2/\sqrt{2}) = 3.0103$ dB, and its field in V rms stepped
by 1 µV, kept to the microvolt and sent as $20\log_{10}\!\left(V/(K/\sqrt{2})\right)$ dBFS to $10^{-9}$ dB; the dBV
field's Unit list offering V rms, a step of 1 mV there sent as $20\log_{10}V - 3.0103$ dBFS, and the volts field's
offering dBV. `lockin_units_check.js`: no Unit list for a frequency. The
screenshots of `scripts_archive/knob/knob_shots.py` (pages served as files, no gateway, no engine) were looked at by eye.

'''

S168 = r'''### 16.8 A fixed oscillator retuned live

A bench lock-in retunes its reference without starting its filter again, and the user chose that for the frequency
knob (Section 8.8): a step retunes a demodulator's or a fast demodulator's fixed oscillator at once. Before, the only
way was a Set, which builds the demodulator anew: its filter zeroed, its settling and statistics started again.

**The oscillator's phase.** A fixed oscillator's 64-bit phase at capture index $n$ is $P(n) = b + \Delta\,n \bmod
2^{64}$, with the step $\Delta = \mathrm{round}(f\,2^{64}/f_s)$ and the phase base $b$, which a Set makes 0. A retune
to $f'$ at the frame $n_0$ that the processing thread reads next takes $\Delta' = \mathrm{round}(f'\,2^{64}/f_s)$ and
moves the base so that the phase at $n_0$ is unchanged:
$b' = b + (\Delta - \Delta')\,n_0 \bmod 2^{64}$, so that $b' + \Delta' n_0 = b + \Delta n_0$. The phase goes on without a
jump; the frequency changes at once, with no ramp (the user kept it so: the filter's settling, not the oscillator,
sets how quickly the output moves). The demodulator's $\theta$ then differs from a fresh Set's at $f'$ by the base,
$\theta = \theta_\mathrm{Set} - 2\pi b'/2^{64}$; auto-phase or a Set removes it.

**What the filter does.** The first-order sections keep their state. A component at the old frequency $f$ now turns
at $h(f - f')$ and is attenuated by the filter's $\lvert H(h(f - f')) \rvert$; a component at $f'$ lands at 0 Hz, and
$X + iY$ moves to it along the filter's step response. The settled flag waits a settling time from $n_0$ again
(Section 16.3); the statistics go on (their window then holds outputs from both frequencies until it has passed;
`stats` `reset` starts them again); the overload hold and the means before each output go on. A synchronous mean is a
whole number of periods long, $L = \mathrm{round}(m f_s/(h f'))$: it starts again at its new length, and the bank's
output rate is chosen again for it (results[1] = 1; the reply "retuned, mean started again").

**The fast demodulators** (Section 16.6) take the new frequency at their next packet as a retune, not a Set: the
oscillator's phase accumulator goes on at the new step, the section and the one-period mean keep their state (the
mean's length follows the new frequency, as it follows a retuned tone, Section 16.7), and the output is not valid
until the section has settled again, so that a controller reading it waits.

**What does not change.** A demodulator referenced to a generator tone follows that tone as before: a tone retuned by
command sets the demodulators referenced to it again (their filters start again). The engine keeps the new frequency
in the settings it applies again when a stream starts again, and so does the fast demodulators' handover.

| Code | Name | Target | Arguments | Results | Effect |
|---|---|---|---|---|---|
| 76 | `LOCKIN_RETUNE` | demodulator 0 to 7, or fast demodulator 0 or 1 | `iargs[0]` 0 a demodulator of the bank, 1 a fast demodulator; `args[0]` the frequency (Hz) | `results[0]` the frequency the oscillator plays, $\Delta' f_s/2^{64}$; `results[1]` 1 when a synchronous mean started again | Retunes the fixed oscillator from the next frame, as above; refused with "demodulator is off", "reference is not an oscillator", "oscillator Hz must be above 0", "h times Hz must be below fs/2", "no lock-in", "kind must be 0 bank or 1 fast", and for a fast demodulator "fast demodulator is off" or `fast_problem`'s reasons; a refusal changes nothing |

**The page messages.** `{type: "lockin", action: "retune", index, freq_hz}` for demodulator `index`, and
`fast_retune` for fast demodulator `index`, send command 76. When the engine accepts it the gateway stores `freq_hz`
in the demodulator's settings (`state.lockin.demods[index].freq_hz`, `state.lockin.fast[index].freq_hz`), so that the
state reports it and the page's field follows, and the panel's line says "demodulator 1: retuned to 1500.125 Hz" (with
", the synchronous mean started again" when it did); a refusal reads "demodulator 1: refused: demodulator is off; the
settings in force stay", and a message without `freq_hz` sends nothing and reads "...: refused: no frequency given; the
settings in force stay".

**Checks.** `check_lockin_retune` in `scripts_archive/engine_diagnostics/dsp_checks.cpp`, on two tones (0.2 FS at
1000 Hz, 0.1 FS at 1500 Hz): settled at 1000 Hz with $R = 0.2/\sqrt{2}$; retuned to 1500 Hz with the phase at the retune
frame kept exactly in all 64 bits, the step 1500 Hz's, the sections' state and the statistics kept, the settled flag
waiting; 2 s later $R = 0.1/\sqrt{2}$ to $4 \times 10^{-9}$ and $\theta$ the fresh Set's less the base to
$7 \times 10^{-13}$ rad; the refusals (off, 0 Hz, $f_s/2$, beyond the bank, a PLL reference) changing nothing, their
replies within the 31 characters of a reply; a Set after a retune at base 0; a synchronous mean of two periods going
from $L = 96$ to 64 frames, started again and settled 0.5 s later; a fast demodulator's accumulator going on at the new
step (not from 0, as after a Set), invalid one packet after and valid with $R = 0.1/\sqrt{2}$ to $2 \times 10^{-4}$
0.3 s after, its refusals, and a Set after it starting from 0. `check_retune` in `gateway/checks/lockin_check.cpp`,
through the stand-in for the engine: the command, its target and `iargs[0]` for both kinds, the stored frequency, the
panel's lines for a retune, a synchronous mean, a refusal (the stored frequency kept) and a message without
`freq_hz`, and nothing sent for a demodulator beyond the bank.

'''

ROW76 = ('| 55 | `PLL_OFF` | PLL | none | none | Stops the loop; demodulators that use it report the reference missing |',
         '| 55 | `PLL_OFF` | PLL | none | none | Stops the loop; demodulators that use it report the reference missing |\n'
         '| 76 | `LOCKIN_RETUNE` | demodulator 0 to 7, or fast demodulator 0 or 1 | `iargs[0]` 0 the bank, 1 a fast demodulator; '
         '`args[0]` the frequency (Hz) | `results[0]` the frequency played; `results[1]` 1 when a synchronous mean started '
         'again | Retunes a fixed oscillator live, the phase going on and the filter keeping its state (Section 16.8) |')

MSG = ('the state\'s `lockin` record keeps them under `fast` and `ctl` |',
       'the state\'s `lockin` record keeps them under `fast` and `ctl`. `retune` for demodulator `index` and `fast_retune` '
       'for fast demodulator `index`, with `freq_hz`: the fixed oscillator retuned live, code 76 (Section 16.8) |')

pairs = [
    ("\n## 9. Colours and fonts of the page", "\n" + S88 + "## 9. Colours and fonts of the page"),
    ("\n## 17. Windows' processing on a shared-mode input", "\n" + S168 + "## 17. Windows' processing on a shared-mode input"),
    ROW76,
    MSG,
]
for a, b in pairs:
    a, b = a.replace("\n", nl), b.replace("\n", nl)
    if s.count(a) != 1:
        sys.exit(f"not found once: {a[:70]!r}")
    s = s.replace(a, b)
P.write_text(s, encoding="utf-8", newline="")
print("ok")
