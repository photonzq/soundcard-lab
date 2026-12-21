### 126.8 The edge on a frame is fixed, the duty's ends are refused, and a square can be set by its width

The user chose every case of Table 316 that changes something and asked that the level's note tell digital from
analog clipping apart; the table's last column now gives the case chosen. This section gives the fixes as built and
the checks that hold them.

**The edge on a frame.** `blep_sum` (`engine/src/generator.cpp`) now takes the frames since the latest edge and until
the next from whichever exact 64-bit difference is the smaller, $(P(n) - \theta) \bmod 2^{64}$ or
$(\theta - P(n)) \bmod 2^{64}$, so that its conversion to a double keeps its few significant bits. An edge lying up to
1024 phase units after a frame thus keeps a positive time until it, $1024/s = 2.7 \times 10^{-15}$ frames at 1000 Hz,
and its residual is taken before the edge, as the naive level from the exact comparison has it. The modulation's
shapes (`shape_eval` in `engine/src/gen_mod.cpp`) take their edges' times the same way, from the 64-bit phase
(`since_until`), and read their level from the phase's top 53 bits, which compare with a quarter, a half and three
quarters of a cycle exactly and never reach 1. `dsp_checks` renders a pulse one frame wide and a 50 % square at every
frequency $f_s/N$, $N$ = 8 to 400, 400 periods each, and finds no period unlike the next; the largest difference
between a sample and the one a period later is $4.7 \times 10^{-10}$ FS, and at 1000 Hz frames 48 and 49 equal frames
96 and 97, 0.5630 each. `mod_checks` amplitude-modulates a carrier at $8 f_m$ by its own square at the first three
rates $f_s/N$ from $N = 500$ on whose square's edges lie 1 to 1024 phase units after their frames, $N$ = 502, 504 and
508 (320, 1024 and 256 units). With the fix every period repeats the last; built on the modulation code before it
(`scripts_archive/pulse_check/mod_check_on_old.cmd`), the same check finds a jump of 0.5 FS in each, a whole step of
the square times the carrier's peak, which confirms the defect Section 126.6 read from the code.

**The duty's ends.** The engine refuses a duty of 0 or less and of 1 or more with "duty not between 0 and 100 %"
(`gen_commands_build` in `engine/src/gen_commands.cpp`), where it played a 50 % square for 0 and refused 1 as "no room
for another source"; a duty of 0 is no longer read as 0.5 (`engine/apps/engine_main.cpp`; interfaces.md, Section 5,
code 40). Both dialogs refuse 0 and 100 % before sending, saying "The duty or symmetry must lie between 0 and 100 %,
both left out." (`dutyProblem` in `frontend/web/plot.js`). The main page's duty takes 0 to 100 as the Generator page's
does, so a narrow pulse at a low frequency can be set there too.

**The pulse width.** Both dialogs have a Pulse width row after Duty or symmetry: a number with its unit, samples of the
output or µs, left empty for none (Figure 384). The gateway keeps the width and its unit with the source
(`pulse_width`, `pulse_unit`; interfaces.md, Section 8; `preset_file_format.md`, Table 9). While a width is set, it
gives the square the duty of Eq. 492, $d = w f / f_s$, or $d = w \cdot 10^{-6} f$ for microseconds, at every message,
so a change of the frequency alone keeps the width, whether it comes from either dialog, the frequency's knob, a preset
or a script. For one sample at 1000 Hz and 48 kHz, $d = 1 \times 1000 / 48\,000 = 0.020\,833$; at 250 Hz the same
width gives $250 / 48\,000 = 0.005\,208$; 10 µs at 250 Hz gives $10 \times 10^{-6} \times 250 = 0.0025$. A width not
shorter than the period is refused, by the page and by the gateway ("pulse width refused: not shorter than the
period"), and nothing is sent. The width applies to the square alone: the triangle and the sawtooth take the duty
typed, and the dialogs disable the width's fields for them. While a width is set, the Duty field shows the duty it
gives and takes no typing. One path keeps the duty instead of the width: the engine's feedback controller retunes a
wave in place (`gen_retune`, `engine/src/feedback.cpp`), past the gateway, so there the width follows the period.

![Figure 384](figures/framework_pulse_width_flow.png)

*Figure 384. The pulse width as built: the width and its unit go from either dialog to the gateway, which keeps them
with the source and sets the square's duty at every change, the frequency's included; the engine refuses a duty
outside 0 to 1 and plays the band-limited pulse.*

**The level's note.** Both dialogs' level fields have an information icon beside them. Its note says what the level is
for each kind; that the band-limited edges overshoot by 8.9 % of their step, a square peaking 1.4 dB above its level
and a pulse two samples wide 2.34 times its level above its baseline, 7.4 dB (Section 126.4); and that the waveform
can rise above its largest sample between the samples. It then tells the two kinds of clipping apart. Digital clipping
always happens: every sample above the output's level limit is held at it, and the Generator page's sum block turns
red. Analog clipping may not happen: the converter rebuilds the waveform between the samples, its peaks included, so
the signal can pass full scale where no sample does, and whether the output clips depends on the headroom of the
converter and the stages after it, which the program does not know. A level that keeps the waveform's peak under
0 dBFS avoids both. In a headless Edge the note fits its bubble, 460 by 318 px, without scrolling, and with a width of
10 µs at 1000 Hz the Duty field reads 1 and takes no typing (`scripts_archive/pulse_check/render_pulse_dialog.py`).

**Checks.** The Linux computer could not be reached, so the checks ran on this Windows computer, as the user had asked
for the probe: `build.ps1 -RunChecks` into a build folder of its own, with no compiler warning. All 11 engine
diagnostic programs, all 41 gateway checks and all 30 Node page checks pass. New among them: `dsp_checks`' edges on
frames (four checks), `mod_checks`' section 13 (seven), `command_checks`' two refusals of the duty's ends, `gen_check`'s
section 11 on the pulse width (eight: the duty sent and kept for one sample, the width kept at 250 Hz, 10 µs, the
refusal with nothing sent, the triangle's duty as given, the width cleared), `preset_check`'s width saved and loaded
back (four), and in the pages the duty's ends refused, the range of 0 to 100 on the main page, the duty a width gives,
the width sent with its unit, the width past the period refused and the triangle's fields (`page_logic_check`, eight;
`generator_page_check`, six). `usability_interactions_check.py`, which needs a running program, was not run.
