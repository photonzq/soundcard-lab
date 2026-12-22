r"""framework_plan.md Section 143 (design, nothing built): the automatic source level of HP's dynamic signal analysers and
the SR785 in swept sine (Table 342, Eq. 523, Figure 418 with Eq. 524), what the FRA, Impedance and Sweeps pages have,
three ways to run the loop in the engine's stepped sine (Figures 419 to 421), the settings as cases (Table 343), what
the result could keep, the page, and the questions. Appended at the plan's end; the references H19 to H22 inserted
after H18. The file keeps its line endings.

Usage: python notes_auto_level_design.py <repository root>"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "decay_views"))
from md_wrap import wrap_md  # noqa: E402

p = Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
if "\n## 143." in s or "- [H19]" in s:
    raise SystemExit("Section 143 or H19 there already")

S143 = r"""
## 143. Automatic source level in the stepped sine, after HP's dynamic signal analysers: the survey and the cases (design)

The user asked for a survey of the automatic source level that HP's dynamic signal analysers offer in their swept sine, to be considered for the FRA, Sweeps and Impedance pages: a gear beside the level field would open its settings, and while it is on the level field would show Auto, greyed. At a constant drive a stepped sine either overdrives the device where its response peaks or leaves too little signal where it falls. An automatic level holds the level at one input, usually the device's output, so that every point is measured at the same stress and much the same signal-to-noise ratio. This section sets out how the analysers do it, what our three pages have, three ways to add it to the engine's stepped sine, the settings as cases and the questions. Nothing is built.

### 143.1 The analysers hold one input at a target by changing the drive at each point

HP's 3562A (1984) and 3563A (1989) call it auto gain, the 35665A (1991) and 35670A (1993 to 2018) autolevel, and the SR785, a later analyser of the same class, Source Auto Level (Table 342). They all work alike. The user picks the input to hold, the reference channel, which is the device's input or, more often, its output, and the level wanted there. At each frequency the analyser measures, compares the reference channel's level at the measured frequency with the target, and changes the source when it lies outside a tolerance band, never above a ceiling.

*Table 342. The automatic source level of HP's dynamic signal analysers and the SR785 in swept sine: the input held, the target, the band, the ceilings, the ramp, when a point is accepted, what happens at the ceiling, and whether the level used is kept.*

| Analyser | Name; input held | Target | Band | Ceilings | Ramp | A point is accepted | At the ceiling | Level used kept |
|---|---|---|---|---|---|---|---|---|
| HP 3562A (1984) | Auto gain; REF CHAN 1 (default) or 2 [H19, pp. 3-3, 3-4] | REF LEVEL, 5 mV to 31.5 V peak, no default stated | fixed, 1 dB [H19, p. 3-3, Fig. 3-1] | SOURCE LIMIT, 5 mV to 5 V, default 5 mV | source protection's ramp [H19, p. 3-9]; whether it ramps auto gain's changes is not said | in the band, at the ceiling, or when the next change would turn back [H19, Fig. 3-1; H9, p. 19] | accepted, no warning | no; each channel's power spectrum per point [H19, p. 3-16] |
| HP 3563A (1989) | Auto gain; REF CHAN 1 (default) or 2 [H14, p. 5-12] | REF LEVEL, 5 mV to 31.5 V peak, no default stated | SOURCE CHANGE, 0.2 to 10 dB, default 1 dB [H14, p. 5-12] | SOURCE LIMIT, 5 mV to 5 V, default 5 mV [H14, p. 5-13] | source protection's ramp [H14, p. 3-29], as on the 3562A | as the 3562A, with SOURCE CHANGE [H14, p. 5-11, Fig. 5-4] | accepted, no warning | no; each channel's power spectrum per point [H14, p. 5-21] |
| HP 35665A (1991) | Autolevel; REF CHAN CH1 or CH2 [H21, p. 4-17] | REFERENCE LEVEL, 486 µV to 31.6 V peak, default 1 V peak [H21, p. 4-221] | REFERENCE TOLERANCE, 0.1 to 20 dB, default 2 dB [H21, p. 4-222] | MAX SRC LEVEL, default 2 V peak [H21, p. 4-165]; MAX INPUT LEVEL on the other input, default 2 V peak [H21, p. 4-163] | RAMP RATE, also for autolevel's changes; 0 is instant [H21, p. 4-212; H22, p. 9-3] | when the reference channel is in the band [H21, p. 4-17]; the tries per point are not said | not said; the help suggests looking at channel 1's spectrum, which then looks flattened [H21, p. 4-165] | no |
| HP 35670A (1993 to 2018) | Autolevel; REF CHAN CH1 to CH4, preset CH2 [H20, p. 19-13] | REFERENCE LEVEL, preset 2 V peak [H20, p. 19-12] | REFERENCE TOLERANCE, 0.1 to 20 dB, preset 2 dB [H20, p. 19-14] | MAX SRC LEVEL, up to 5 V peak, preset 2 V peak; MAX INPUT LEVEL, preset 2 V peak [H20, pp. 19-15, 19-16] | RAMP RATE, 0 to 10 000 V/s, preset 0 [H20, p. 19-17] | as the 35665A (its online help, not printed, holds the details [H20, p. 19-9]) | no status bit or message [H20, pp. 1-19, 1-23] | no |
| SR785 | Source Auto Level; Off, Channel 1 or 2 [H12, p. 4-83] | Ideal Reference, 0 to 5000 mV [H12, p. 4-84] | upper and lower limits, +0.1 to +30 dB and −0.1 to −30 dB [H12, p. 4-85] | Max Source, 0 to 5000 mV [H12, pp. 4-85, 4-86] | Source Ramping, at 0.001 to 500 V/s; the settle starts once the level is reached [H12, pp. 4-84, 4-85] | the source changes only outside the limits [H12, pp. 2-53, 2-54]; the tries per point are not said | held at Max Source, the point measured as usual, no flag [H12, pp. 4-84, 5-127, 5-128] | no; the frequency response must be the measurement [H12, p. 2-54] |

The 3563A's flowchart gives the loop in full [H14, p. 5-11, Fig. 5-4], and the 3562A's is the same with a fixed band of 1 dB [H19, p. 3-3, Fig. 3-1]. Measure the point at the present level, which for a new point is the level the previous point left. Calculate the optimum level from the reference level and the device's response, and set the source to it or to SOURCE LIMIT, whichever is lower. Accept the point if the source is at its maximum, if the reference channel lies within SOURCE CHANGE, or if the adjustment has turned direction at this point; otherwise measure the point again. The Hewlett-Packard Journal adds that after a change the analyser waits for the transients to die out before it measures again, and that the first level at a new frequency comes from the result at the previous one [H9, p. 19]. No count of tries is set: the turn of direction ends any hunting. At each point the automatic functions run in the order autorange, integration, gain, resolution, and any change of a setting discards the point and starts the order again [H14, p. 5-37].

The manuals give no formula for the optimum level. With $G$ the gain in dB of the path from the drive to the regulated input at the point's frequency, that input reads $L_\mathrm{in} = L_\mathrm{out} + G$, all levels in dB. The drive that puts it at the target $L_\mathrm{t}$, under the drive's ceiling $L_\mathrm{max}$, is

$$
L_\mathrm{out}' = \min\!\left(L_\mathrm{out} + L_\mathrm{t} - L_\mathrm{in},\ L_\mathrm{max}\right) . \tag{523}
$$

Substituting $L_\mathrm{in}$ gives $L_\mathrm{out}' = \min(L_\mathrm{t} - G,\ L_\mathrm{max})$. Where $G$ does not depend on the level, as for a linear device, one correction puts the input at the target, $L_\mathrm{in}' = L_\mathrm{out}' + G = L_\mathrm{t}$, unless the ceiling holds. A compressing device needs more corrections, each closer.

None of them warns when a point stays below its target at the ceiling: the 3563A's manual describes none, the 35670A has no status bit for it [H20, pp. 1-19, 1-23], and the SR785's status words have none [H12, pp. 5-127, 5-128]; the 35665A's help only suggests looking at channel 1's spectrum, which then looks flattened [H21, p. 4-165]. None keeps the level used at each point. The 3562A and 3563A show each channel's power spectrum per point [H14, p. 5-21], so that with channel 2 held, channel 1's spectrum is the drive against frequency; the 35670A and the SR785 show the channels' linear spectra. The response is the ratio of the two channels, from which the level used cancels for a linear device; the SR785 requires the frequency response as the measurement while the level is automatic, the single channels' spectra not being normalized [H12, p. 2-54].

HP gives two cautions. Auto gain judges a level only after measuring at it, so it may not protect the device [H14, p. 5-10]. The source limit does not bound the device's output, since a narrow resonance can slip past the prediction [H14, p. 5-13]. The 35670A's Operator's Guide gives the purpose: a stimulus strong enough for a good signal-to-noise ratio in one part of the band can overdrive another, and holding the device's output constant lowers the distortion while keeping the signal-to-noise ratio [H15, p. 16-12].

Figure 418 shows it on a made-up device, a flat 0 dB with two peaking sections of the analog prototype

$$
H(s) = \frac{s^2 + s\,(A/Q)\,\omega_0 + \omega_0^2}{s^2 + s\,\omega_0/(A Q) + \omega_0^2} ,
\qquad A = 10^{G_0/40} , \tag{524}
$$

which gives $G_0$ dB at $\omega_0$ and 0 dB far from it: $G_0 = +20$ dB with $Q = 4$ at 200 Hz, and $G_0 = -40$ dB with $Q = 3$ at 3 kHz. Together they give +19.8 dB at 200 Hz and −40.0 dB at 3 kHz. At a constant drive of −20 dBFS the response input reads −0.2 dBFS, full scale, at the peak and −60.0 dBFS in the dip. Held at −30 dBFS ± 1 dB with a ceiling of −6 dBFS, the drive falls to −49.8 dBFS at the peak, 29.8 dB less than the constant drive, and rises to its ceiling from 2705 Hz to 3328 Hz. There the response input reads −46.0 dBFS in the dip, 14.0 dB above the constant drive's reading.

![Figure 418](figures/framework_auto_level_example.png)

*Figure 418. An automatic level on a made-up device with a peak of +20 dB at 200 Hz and a dip of −40 dB at 3 kHz (Eq. 524): at a constant drive of −20 dBFS the response input reaches full scale at the peak and −60 dBFS in the dip; held at −30 dBFS ± 1 dB (yellow band) with the drive's ceiling at −6 dBFS, the drive mirrors the response (Eq. 523), 29.8 dB lower at the peak, and is held at its ceiling in the grey band, where the response input reads 14 dB more than at the constant drive. A linear device and one correction; not a measurement. Script: `scripts_archive/auto_level/fig_auto_level_example.py`.*

### 143.2 What our three pages have

- **The FRA page's stepped sine** (interfaces.md, Section 13) is one schedule built at the start, every step at the same amplitude, each ramped in inside its settle and out after its window, step $k+1$ beginning after step $k$'s settle, window, ramp and gap (`gen_add_stepped_sine_dwells` in `engine/src/generator.h`). The worker measures each window as it arrives. The automatic refinement's passes (Section 108.10) are further schedules, which the command thread posts after the worker has analysed a pass. So each step could take its own amplitude without a click, since every step starts from silence, and the engine can already post a schedule built from measured points. But the run's schedule is fixed before its first step plays, so a level that depends on a step's own measurement needs the steps posted one after another.
- **The Impedance page** measures each calibration step and the device as a two-channel stepped sine, command 70, with $U_1$ (the driven end) as the reference and $U_2$ (between the reference resistor and the device) as the response, normalization off, $H_1 = U_2/U_1$ (interfaces.md, Section 13.1): the FRA's run.
- **The Sweeps page's runner** in the gateway sets the stimulus, waits the settle, takes a block and measures it, step by step (interfaces.md, Section 26.3), and already stops a sweep at limits: the response input at 0.999 FS, a THD+N, a compression, an output voltage or power. Its loop is HP's already: a correction is one more block at the same step.
- **No input ranging.** A sound card's input gain does not change during a run, so autorange, the first of HP's automatic functions, has no counterpart here; every window is checked for clipping instead (interfaces.md, Section 13).

### 143.3 Three ways to run the loop in the engine's stepped sine

**Design A, one step at a time (Figure 419).** The run posts one step, the worker measures it, applies the rule of Eq. 523 and the band, and the command thread posts either the same frequency again at a new level or the next frequency at the level carried over, as HP's analysers do. Each step then waits for its own measurement: the output's queue ahead of the device, the path to the input, and the worker's turn, a wait $T_\mathrm{turn}$ that runs from a few tens of milliseconds (event-driven, 20 ms buffers, or ASIO) to more than 100 ms (timer-driven, with its 100 ms output queue; Table 268). The run then takes about $\sum_k n_k\,(T_\mathrm{s} + T_k + T_\mathrm{turn})$, with $n_k$ the tries at point $k$, $T_\mathrm{s}$ the settle and $T_k$ the dwell. The FRA page's default run, 20 points from 100 Hz to 10 kHz with a settle of 70 ms and a dwell of 240 ms, spends $20 \times (0.070 + 0.240) = 6.2$ s settling and dwelling; a wait of 30, 50 or 120 ms adds 0.6, 1.0 or 2.4 s (9.7, 16.1 or 38.7 %), and each retry adds a whole step. The suggestion is design A: it keeps HP's guard, each point's level from the point before with a retry when out of the band, and the refinement's way of posting a schedule from measured points serves to post the steps.

![Figure 419](figures/framework_auto_level_point.png)

*Figure 419. Design A: one step at a time, each measured before the next is posted, the rule accepting it or asking for the same point again at a new level, as HP's analysers do. Suggested. Script: `scripts_archive/auto_level/fig_auto_level_designs.py`.*

**Design B, passes (Figure 420).** The first pass plays the whole grid at the start level as one schedule; the worker computes each point's level by Eq. 523; further passes measure again the points outside the band at their levels, until all are in the band or a count of passes is reached. It waits only between passes, but its first pass is a constant-drive sweep, which drives the device's peak at the start level unless that level is low, and is the stress the automatic level is meant to avoid.

![Figure 420](figures/framework_auto_level_passes.png)

*Figure 420. Design B: the whole grid at the start level, then passes of the points outside the band at the levels their first measurement gives. Limited by its first pass, a constant-drive sweep. Script: `scripts_archive/auto_level/fig_auto_level_designs.py`.*

**Design C, back to back (Figure 421).** The steps follow one another without a wait, each level predicted from an older point, the one before the last, since the last is still on its way; a point found outside the band is queued and measured again after the others. It needs no wait, but a level predicted two points back misses most where the response changes fastest, at the peaks the automatic level is for, and the retries are measured out of order, after the device has been driven on to other frequencies.

![Figure 421](figures/framework_auto_level_ahead.png)

*Figure 421. Design C: steps back to back, each level predicted from an older point, the points outside the band queued and measured again after. Limited by its older prediction and its retries out of order. Script: `scripts_archive/auto_level/fig_auto_level_designs.py`.*

The Sweeps page needs none of the three: its runner is design A already, in the gateway, a correction being one more block at the same step.

### 143.4 The settings, as cases

*Table 343. The settings of an automatic level, with the analysers' values as cases (Table 342). The program's values are the user's to set (none is chosen here).*

| Setting | The analysers | Here |
|---|---|---|
| Input held | channel 1 or 2 (3562A, 3563A, 35665A, SR785), 1 to 4 (35670A); the device's output is the usual choice [H15, p. 16-12] | FRA with two inputs: the response input (the device's output) or the reference input (its input); FRA with one input: the response input; Impedance: $U_2$ (across the device) or $U_1$ (the drive at the resistor's top), or the current $(U_1 - U_2)/R$, which no analyser offers; Sweeps: the response input or the reference input. To set |
| Target | 5 mV to 31.5 V peak (3562A, 3563A); 1 V peak (35665A), 2 V peak (35670A); 0 to 5 V (SR785) | dBFS at the input held, or its calibrated unit (Section 22). To set |
| Band | 1 dB fixed (3562A); 0.2 to 10 dB, default 1 dB (3563A); 0.1 to 20 dB, default 2 dB (35665A, 35670A); separate upper and lower limits, ±3 dB after a preset (SR785) | dB about the target. To set |
| Drive's ceiling | 5 mV to 5 V, default 5 mV (3562A, 3563A); 2 V peak (35665A, 35670A); 0 to 5 V (SR785) | dBFS of the output, at most the level field's top, 0 dBFS. To set |
| Ceiling on the other input | MAX INPUT LEVEL, 2 V peak (35665A, 35670A); none elsewhere | dBFS on the input not held, under its clipping. To set |
| Start level | the source level set (3562A, 3563A); not said (SR785) | The first point's drive, since the level field shows Auto. To set |
| Tries per point | none set; a turn of direction ends them (3562A, 3563A); not said (35665A, 35670A, SR785) | HP's turn of direction, with or without a count. To set |
| Ramp of a change | a rate (35665A, 35670A, SR785), source protection (3562A, 3563A) | none needed: every step ramps in from silence inside its settle, so a new level is reached gradually; a note, not a setting |
| Wait after a change | the transients' decay (3562A [H9, p. 19]) | A try is a whole step, with its settle |

### 143.5 What the result could keep, and the page

- **The level used at each point** could be kept in the result, a row of the stepped table and a column of the CSV, and drawn as a trace of the drive against frequency, which none of the analysers keeps. A point left outside the band, at the drive's ceiling or after a turn of direction, could be marked, which none of them does.
- **The FRA's one-input run** takes the generated sine as its reference, so with a level per step it divides each point by its own amplitude. The 1 kHz point of a normalized run is measured as any point.
- **The automatic refinement** (Section 108) adds points between measured ones; under an automatic level each added point's first level would be interpolated from its neighbours' levels and then corrected as any point.
- **The page**, as the user asked: a gear beside the level field opens a popup of the settings, not modal, as the refinement's (`frontend/web/refine_ui.js`); while the automatic level is on, the level field shows Auto, greyed. It is switched on by a tick box in the popup or by one beside the gear, as Automatic refinement is. On the Sweeps page it applies to frequency sweeps at one level, the start and stop level fields both showing Auto; a level sweep, whose variable is the level, leaves it off. The settings travel in the start message, the kept form and the presets.

### 143.6 The questions for the user

1. **The loop in the engine's stepped sine:** design A, B or C (Section 143.3; A suggested).
2. **The inputs each page may hold** and the settings' values of Table 343.
3. **The level used at each point**, kept and drawn, and a mark on a point left outside the band.
4. **The switch:** a tick box in the gear's popup, or one beside the gear.
"""

REFS_AFTER = ("  the same title and filing date. https://patentimages.storage.googleapis.com/62/41/8f/271872adaca892/"
              "US4654809.pdf\n")
REFS = r"""- [H19] Hewlett-Packard, HP 3562A Dynamic Signal Analyzer Operating Manual, 03562-90001, October 1985, chapter 3,
  "Swept Sine": auto gain pp. 3-3 and 3-4 (Figure 3-1), source protection p. 3-9, the order of the automatic functions
  pp. 3-12 and 3-13, the power spectra p. 3-16.
  https://docs.ampnuts.ru/eevblog.docs/HP_Agilent_Keysight/03562-90001%203562A%20Operating%20Oct85.pdf
- [H20] Agilent Technologies, GPIB Programming with the Agilent 35670A (command reference, 1991–2000): the status
  registers, pp. 1-19 and 1-23; the SOURce:VOLTage commands of autolevel, pp. 19-9 to 19-17.
  https://docs.ampnuts.ru/eevblog.docs/HP_Agilent_Keysight/HP%2035670A%20GPIB%20Command%20Reference.pdf
- [H21] Hewlett-Packard, HP 35665A Operator's Reference, 35665-90050, September 1993 (firmware A.01.08), the printed
  help: [AUTOLEVEL ON OFF] p. 4-17, MAX INPUT LEVEL p. 4-163, MAX SRC LEVEL p. 4-165, RAMP RATE p. 4-212, REFERENCE
  LEVEL and REFERENCE TOLERANCE pp. 4-221 and 4-222.
  https://docs.ampnuts.ru/eevblog.docs/HP_Agilent_Keysight/HP%2035665A%20Operator%201993.pdf
- [H22] Hewlett-Packard, HP 35665A Concepts Guide, 35665-90028, September 1991 (firmware A.01.00), chapter 9, swept
  sine, pp. 9-1 to 9-8. https://docs.ampnuts.ru/eevblog.docs/HP_Agilent_Keysight/HP%2035665A%20Concepts%20Guide.pdf
"""

if s.count(REFS_AFTER) != 1:
    raise SystemExit("the reference H18's end not found once")
s = s.replace(REFS_AFTER, REFS_AFTER + REFS)
s = s.rstrip("\n") + "\n" + wrap_md(S143).rstrip("\n") + "\n"
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("framework_plan.md written")
