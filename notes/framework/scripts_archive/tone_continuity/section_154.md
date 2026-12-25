## 154. Knob steps of a tone without a blend: the engine's retune exists, and the choice is what the phase field shows

The user asked how difficult it would be to make the manual frequency tuning of the Generator page's tones phase
coherent. The term already has a meaning in this program: `interfaces.md` Section 8.6, "Phase-coherent sources", counts
the phase of every tone from output frame 0, so that two tones of one frequency keep the difference of their set phases
whenever each started. In that sense the knob's steps are coherent now: each lands the tone on its phase from frame 0.
That is exactly why each step is a short blend of two tones instead of a seamless change. What the steps are not is
phase-continuous, the way a bench generator built on direct digital synthesis moves its frequency: the phase running on
through the step without a jump and without a blend. This section reads the code paths, measures what a step does now,
shows that the engine already holds the phase-continuous retune that such steps need, and sets out the designs as cases
for the user, with what each one takes. Nothing in the code was changed.

### 154.1 A step now blends two tones on the frame-0 grid, and the level dips by chance

The tone dialog's frequency knob (`t-freq-knob` in `frontend/web/generator.js`, `KNOB_TONE`; the main page's `freq-knob`
in `frontend/web/app.js` sends the same message for tone 1) sends the whole tone message, frequency, level and the phase
field as typed, at most once per 50 ms and always the last value (`Knob.throttle`, `interfaces.md` Section 8.8). The
gateway turns it into `TONE_SET` (code 20) with the phase at output frame 0 in `args[2]` (`gen_tone_message` and
`tone_send` in `gateway/src/generator.cpp`). The engine's render thread applies it at the first frame $n_k$ of its next
block (`tone_set` in `engine/src/gen_commands.cpp`): for a new frequency or phase it starts a new tone at that frequency
whose phase is counted from frame 0 (`count_from_origin`), stops the old one at $n_k$, and the two raised-cosine ramps
of $R$ frames add to one (`envelope` in `engine/src/generator.cpp`); $R$ is the engine's ramp, 10 ms by default
(`o->ramp_ms = 10` in `engine/apps/engine_main.cpp`), 480 frames at 48 kHz. Section 8.6's rule 3 chose this, so that a
tone keeps its relation to the other sources; when the knob was built the user kept it for the tones ("a tone keeps its
cross-fade, Section 8.6", Section 8.8), while a step of a lock-in demodulator's fixed oscillator retunes it continuously
(Section 16.8). The knob's own line says so: "Each step retunes the tone (a short cross-fade)." Figure 446 draws the
path.

![Figure 446](figures/framework_tonecont_now.png)

*Figure 446. Case A, as now: a knob step sends the tone message, the engine starts a tone at the new frequency on the
frame-0 grid and cross-fades into it; what follows the tone takes the new grid. The two frequencies blend over the ramp,
and the level dips by an amount that the phase difference at the step decides. From
`scripts_archive/fig_tone_continuity.py`.*

During the ramp the output holds two tones at once. With the same phase $\varphi$ at frame 0, $f_\mathrm{s}$ the
output's rate and $s = f\,2^{64}/f_\mathrm{s}$ each tone's 64-bit step (`nco_step` in `engine/src/nco.h`), their phases
at the step's frame $n_k$ differ by

$$
\begin{aligned}
\Delta\theta_k &= 2\pi\,\frac{(s_\mathrm{new} - s_\mathrm{old})\, n_k \bmod 2^{64}}{2^{64}} \\
&\approx 2\pi\,\frac{\Delta f\, n_k}{f_\mathrm{s}} \pmod{2\pi} ,
\end{aligned} \tag{539}
$$

with the difference of the set phases added when the phase changes too. $n_k$ counts the frames since the output stream
opened, so $\Delta\theta_k$ is decided by when the step happens, not by the user. Over the ramp, $u = (n - n_k)/R$
running from 0 to 1, the old tone has the weight $w_\mathrm{out} = (1 + \cos \pi u)/2$ and the new one
$w_\mathrm{in} = (1 - \cos \pi u)/2$, which add to 1. As long as $\Delta\theta$ moves little within the ramp
($\Delta f\, R / f_\mathrm{s} \ll 1$, which holds for steps well below 100 Hz at $R = 480$ and 48 kHz), the envelope of
their sum follows from $\lvert a e^{i\alpha} + b e^{i\beta} \rvert^2 = a^2 + b^2 + 2ab\cos(\alpha - \beta)$, which is
$(a + b)^2 - 2ab\,(1 - \cos(\alpha - \beta))$, with $a + b = 1$:

$$
\begin{aligned}
E(u) &= \sqrt{1 - 2\, w_\mathrm{out} w_\mathrm{in} \left( 1 - \cos \Delta\theta_k \right)} , \\
E_\mathrm{min} &= E\!\left(\tfrac{1}{2}\right) = \sqrt{\frac{1 + \cos \Delta\theta_k}{2}}
= \left\lvert \cos \frac{\Delta\theta_k}{2} \right\rvert ,
\end{aligned} \tag{540}
$$

the deepest point at mid-ramp, where both weights are $1/2$; the dip is
$D_k = -20\log_{10} \lvert \cos(\Delta\theta_k/2) \rvert$ dB, from nothing at $\Delta\theta_k = 0$ to the whole level at
$\Delta\theta_k = \pi$. With $\Delta\theta_k$ uniform over the circle, $x = \Delta\theta_k/2$ is uniform over
$[0, \pi)$, and a step dips by $D$ dB or more when $\lvert \cos x \rvert \le 10^{-D/20}$:

$$
P(D_k \ge D) = 1 - \frac{2}{\pi} \arccos\!\left( 10^{-D/20} \right) . \tag{541}
$$

For $D = 3$ dB: $10^{-3/20} = 0.7079$, $\arccos 0.7079 = 0.7846$ rad, and $1 - (2/\pi)(0.7846) = 1 - 0.4995 = 0.50$, so
the median step dips by 3.0 dB. For $D = 20$ dB: $\arccos 0.1 = 1.4706$ rad and $1 - 0.9362 = 0.064$, one step in
sixteen. Table 361 gives Eq. (541) beside the dips of 4000 steps at random output indices, computed with the engine's
64-bit grids and ramps, for the knob's digits from 1 mHz to 100 Hz at 1 kHz. Up to 10 Hz the two agree within the
scatter of 4000 trials; at 100 Hz the phase difference turns a whole cycle within the 10 ms ramp, every step passes
through opposition, and the dips are deeper (median 5.7 dB).

*Table 361. The share of steps whose cross-fade dips by $D$ or more at its deepest point, for a 1 kHz tone with the
engine's 10 ms ramp at 48 kHz: Eq. (541), and 4000 steps of each size at random output indices between 21 s and 58 h
into the output session. From `scripts_archive/tone_continuity/tone_step_numbers.py`.*

| $D$ | Eq. (541) | 1 mHz | 10 mHz | 0.1 Hz | 1 Hz | 10 Hz | 100 Hz |
|---|---|---|---|---|---|---|---|
| 1 dB | 0.700 | 0.688 | 0.698 | 0.696 | 0.698 | 0.696 | 1.000 |
| 3 dB | 0.501 | 0.489 | 0.483 | 0.493 | 0.503 | 0.494 | 0.726 |
| 6 dB | 0.334 | 0.334 | 0.321 | 0.318 | 0.331 | 0.327 | 0.483 |
| 10 dB | 0.205 | 0.207 | 0.194 | 0.195 | 0.205 | 0.200 | 0.295 |
| 20 dB | 0.064 | 0.063 | 0.054 | 0.067 | 0.061 | 0.061 | 0.097 |
| 40 dB | 0.006 | 0.006 | 0.006 | 0.006 | 0.010 | 0.007 | 0.013 |
| Median dip | 3.01 dB | 2.85 dB | 2.82 dB | 2.89 dB | 3.03 dB | 2.91 dB | 5.73 dB |

The steps of one turn of the knob are not independent draws, though. Steps of $\Delta f$ every $P$ frames advance
$\Delta\theta$ by $2\pi \Delta f P / f_\mathrm{s}$ each. Figure 447 turns the knob for one second: a 1 kHz tone, 1 Hz up
every 50 ms, from 600 s into the session. Each step advances $\Delta\theta$ by
$2\pi \times 1 \times 2400 / 48000 = 2\pi \times 0.05$, so the twenty steps go once round the circle, and their dips run
from 0.0 dB up to 36.1 dB and down again (median 3.0 dB), one step in the second near opposition. On the finest digit
the advance is $2\pi \times 0.001 \times 0.05$ per step, so every step of a turn dips by about the same amount, which
the time since the output opened decides: at 600 s, $\Delta\theta = 2\pi \times 0.001 \times 600 = 2\pi \times 0.6$ and
$\lvert \cos(0.6\pi) \rvert = 0.309$, so every step dips by 10.2 dB, a flutter at the knob's rate; it comes round every
$1/\Delta f = 1000$ s. Figure 448 draws Table 361 against Eq. (541).

![Figure 447](figures/framework_tonecont_knob.png)

*Figure 447. A knob turned for one second: a 1 kHz tone stepped up by 1 Hz every 50 ms from 600 s into the output
session. Its envelope through the engine's cross-fades as now (red), with the dips the steps' phase differences give,
against phase-continuous steps (blue), which keep the level. From `scripts_archive/fig_tone_continuity.py`.*

![Figure 448](figures/framework_tonecont_dips.png)

*Figure 448. The share of steps that dip by $D$ or more at their deepest point within the ramp: Eq. (541) (line), steps
of 1 Hz (circles) and of 100 Hz (squares) at random output indices, 4000 each. The 100 Hz steps dip deeper because their
phase difference turns a cycle within the ramp. From `scripts_archive/fig_tone_continuity.py`.*

What a step does to the measurements follows from the same blend. Everything that reads the tone's phase restarts at the
step anyway (Section 154.2), but the level that the meters and the scope see dips at each step, and the dip passes
through a row's filter and its modulation like the tone itself.

### 154.2 The engine already has a phase-continuous retune, and everything that follows a tone copes with it

`gen_retune` (`engine/src/generator.cpp`) changes a tone's or a wave's frequency at a chosen output index and keeps its
phase: the tone's state holds the 64-bit phase `phase0` at `index0` and the step, a change waits as `pending_index`,
`pending_step` and `pending_jump` (zero for a continuous retune), `tone_phase_at` already gives the new phase law from
the change on within the block being rendered, and `tone_fold` makes it the tone's own once rendering has passed it. One
change can wait at a time. The lock-in's feedback controller uses it every time it acts on a tone's frequency or phase
(`ACT_FREQUENCY` and the phase actuator in `engine/src/feedback.cpp`), setting the queue's frequency for the tone and
leaving the commanded phase as it was, which Section 8.6's rule 3 records: "that tone then follows the controller until
it is set again". The same function is therefore exercised in the program's own control loop, at most once per render
block.

A phase-continuous step is still a tone on the frame-0 grid. Folded at $n_k$, its phase at frame $n$ is
$p(n_k) + (n - n_k)\, s'$, which rearranges, in 64-bit arithmetic with wrapping, to

$$
p(n) = \varphi_0' + n\, s' , \qquad \varphi_0' = p(n_k) - n_k\, s' \pmod{2^{64}} , \tag{542}
$$

so after the step the tone is exactly a tone counted from frame 0 whose phase there is $\varphi_0'$, and Section 8.6's
description holds with a new value of the phase. `tone_step_numbers.py` checks Eq. (542) in integers as the engine folds
the change: in 100000 random cases (any phase, frequencies of 1 Hz to 23999 Hz, steps up to $2^{40}$ frames into the
session) the continuous phase and the frame-0 form agree in all 64 bits up to $2^{33}$ frames after the step, and
$\varphi_0'$ written in degrees as a double and sent back in radians as `TONE_SET` takes it comes back within
$1.7 \times 10^{-15}$ rad.

Everything that follows a tone reads the reference the render thread publishes after every batch of commands
(`publish_tone` in `engine/src/gen_commands.cpp`: the phase at the change's frame from `gen_tone_phase`, which counts a
waiting change, and the new step), so it does not matter to them whether the new grid came from a cross-fade or from a
retune. Table 362 goes through each of them.

*Table 362. What follows a tone's change, how it follows it now, and what a phase-continuous step would mean for it.
From the code named in each row.*

| What follows the tone | How it follows a change now | A phase-continuous step |
|---|---|---|
| The scope's generator trigger and the recording trigger (`follow_tone` in `engine/apps/engine_main.cpp`) | The new grid from the change's input frame on, the old grid kept for the frames before it (`switch_generator_reference`; `race_audit.md`, RACE-8) | Followed as now |
| A lock-in demodulator referenced to the tone (`REF_GENERATOR`) | Any change of the published reference sets the demodulator again (`lockin_set_demod`): its filters start again | Starts again too, unless add-on E (Section 154.3) |
| A fast demodulator referenced to a tone (`engine/src/feedback.h`) | A history of 64 reference points per tone, written by the render thread, gives the tone's phase at each input frame across changes | Followed as now; built for the controller's continuous retunes |
| The harmonic meters (command 82, `meters_harmonics_follow`) | The new reference from the change's input frame; no reading over the change and the ramp after it | Followed as now |
| The row's filter (`gf_tone_sin` in `engine/src/gen_filter.cpp`) | The new tone attaches at its own step's response | The response moves from the old frequency's to the new one's over the ramp; built for the controller |
| The row's modulation (`engine/src/gen_mod.h`) | The carrier's phase term is added after the filter's response | Unchanged: the term is added to whatever phase the tone has |
| Clients of `GEN_REFERENCE` (code 77: the Generator page's preview, the Sweeps page) | Read the exact reference when they need it | Read the new grid |
| The gateway's state, the page's phase field and the presets | `phase_deg` as typed; a step sends it unchanged | Depends on the case: stale in B, written back in B2, kept in C |

The sources' waves (square, pulse, triangle, sawtooth) accept `gen_retune` too, but their band-limited edges are placed
with one period over the whole kernel around a frame (`blep_sum` in `engine/src/generator.cpp`), so edges within the
kernel's reach of a retune would sit slightly off; the knob steps only the tones' frequencies, so this stays out of
every case below.

Three statements in the documents no longer match the code. They describe the tones as they were before Section 8.6,
which kept a tone's phase continuous on a change of frequency (Section 8.6, "Before"), and still say so: `interfaces.md`
Section 6 ("Frequency changes use the generator's phase-continuous retune"), the row of code 20 in Section 5's table
("changes a playing tone: frequency phase-continuously"), and the opening comment of `engine/src/gen_commands.h` ("a
frequency change is the phase-continuous retune"). `tone_set` and Section 8.6's rule 3 cross-fade.

### 154.3 The designs, as cases

**Case A, as now** (Figure 446). Every step lands on the tone's phase from frame 0 at the set phase; the phase field
always describes the tone, and the relation to the other rows is kept; each step blends two frequencies over the ramp
and dips by chance (Eq. 541, Table 361).

**Case B: phase-continuous steps, the phase field free until it is set again** (Figure 449). The knob marks its message
as a continuous step; the gateway passes the mark on in `TONE_SET`, and the engine takes no phase from a marked step;
`tone_set` calls `gen_retune` at the block's first frame instead of starting a new tone, and keeps the commanded phase
as it was, as the controller does. No blend and no dip. The phase field, the presets and the row's label keep the typed
phase, which no longer describes the tone; the tone's relation to the other rows is unknown until a phase is typed,
which cross-fades it back to its phase from frame 0, or until an Align action does the same with the typed phase. The
page would have to mark the field as no longer in force.

![Figure 449](figures/framework_tonecont_free.png)

*Figure 449. Case B: the phase runs on through each step and the output keeps its level, but the phase field keeps the
typed phase, which no longer describes the tone until a phase is typed or Align is pressed. From
`scripts_archive/fig_tone_continuity.py`.*

**Case B2: phase-continuous steps, the field showing the tone's new phase from frame 0** (Figure 450). As case B, and
after each step the gateway reads the tone's reference with `GEN_REFERENCE` (code 77, as `gateway/src/preview.cpp` and
`gateway/src/sweeper.cpp` already do), works out $\varphi_0'$ by Eq. (542) in integers, and keeps it as the tone's
`phase_deg`; the reference to read is the first one whose frame lies at or past the frame that `TONE_SET`'s reply gives,
since the render thread applies the step at its next block. The page's phase field already follows the state
(`followTone` in `frontend/web/generator.js`), so it shows the new phase; the presets save what plays; the row's label
shows it. Section 8.6's property, a defined phase from frame 0 for every tone, holds after every step; what changes is
its value, so a relation the user set between two rows has to be typed again after tuning one of them, and then it
cross-fades once.

![Figure 450](figures/framework_tonecont_shown.png)

*Figure 450. Case B2: the phase runs on through each step, and the gateway works out the tone's new phase from frame 0
from the published reference, so that the phase field shows it. From `scripts_archive/fig_tone_continuity.py`.*

**Case C: phase-continuous steps that glide back to the set phase** (Figure 451). As case B, and the render thread then
brings the tone back to its set phase from frame 0 by a small frequency offset. At the step the phase error against the
frame-0 grid of the new frequency is $e = p(n_k) - (\varphi + n_k s')$, taken in $(-\pi, \pi]$; an offset $\delta$ held
for a time $T$ removes it when $2\pi\delta T = -e$, so that

$$
\delta = -\frac{e}{2\pi T} , \qquad \lvert \delta \rvert \le \frac{\pi}{2\pi T} = \frac{1}{2T} , \tag{543}
$$

after which a second retune ends the offset, carrying the integer remainder of $\delta$ (at most $T f_\mathrm{s}/2$
units of $2^{-64}$ of a cycle) as its phase jump, so that the tone lands exactly on the frame-0 grid at the set phase.
For $T = 0.5$ s, $\lvert\delta\rvert \le 1/(2 \times 0.5) = 1$ Hz, which at 1 kHz is $1200 \log_2(1 + 1/1000) = 1.73$
cents. The phase field, the presets and the relation to the other rows keep the typed phase and are true again after
$T$. The costs are the offset itself, which a tone locked to an FFT bin shows as leakage for $T$ and which every
follower sees as a second change at the glide's end (so its readings wait $T$ longer), and the glide's state in the
render thread: one change can wait in `gen_retune` at a time, so the glide's end waits there while a new step must
replace it, and a level change during a glide must take the glide over into the new tone. $T$ may be a fixed time or a
number of the tone's cycles; Table 363 gives both; it is a software parameter for the user.

*Table 363. Case C: the largest frequency offset of a glide by Eq. (543), in hertz and in cents at three frequencies,
for a fixed glide time $T$, and as a share of the frequency for a glide over a number of the tone's cycles. From
`scripts_archive/tone_continuity/tone_step_numbers.py`.*

| Glide time $T$ | Largest offset | At 20 Hz | At 1 kHz | At 20 kHz |
|---|---|---|---|---|
| 0.1 s | 5.00 Hz | 386.3 cents | 8.63 cents | 0.433 cents |
| 0.25 s | 2.00 Hz | 165.0 cents | 3.46 cents | 0.173 cents |
| 0.5 s | 1.00 Hz | 84.5 cents | 1.73 cents | 0.087 cents |
| 1 s | 0.50 Hz | 42.7 cents | 0.87 cents | 0.043 cents |
| 2 s | 0.25 Hz | 21.5 cents | 0.43 cents | 0.022 cents |
| 10 cycles | 5 % of $f$ | $T$ = 0.5 s | $T$ = 10 ms | $T$ = 0.5 ms |
| 100 cycles | 0.5 % of $f$ | $T$ = 5 s | $T$ = 0.1 s | $T$ = 5 ms |
| 1000 cycles | 0.05 % of $f$ | $T$ = 50 s | $T$ = 1 s | $T$ = 50 ms |

![Figure 451](figures/framework_tonecont_glide.png)

*Figure 451. Case C: the phase runs on through each step, a small frequency offset then brings the tone back onto its
set phase from frame 0, and a second retune ends the offset there. The offset lasts the glide's time after each step,
and what follows the tone sees two changes per step. From `scripts_archive/fig_tone_continuity.py`.*

**Case D: the step waits for the moment the two grids agree** (Figure 452). Two frame-0 grids of one set phase differ by
$d(n) = n\,(s_\mathrm{old} - s_\mathrm{new}) \bmod 2^{64}$, which advances by
$\lvert s_\mathrm{new} - s_\mathrm{old} \rvert$ per frame and so passes zero once every
$2^{64}/\lvert s_\mathrm{new} - s_\mathrm{old} \rvert = f_\mathrm{s}/\lvert\Delta f\rvert$ frames. A step that waits for
the frame nearest the zero and switches there with what is left as a phase jump is seamless and keeps the set phase:

$$
\begin{aligned}
t_\mathrm{wait} &\le \frac{1}{\lvert \Delta f \rvert} , \\
\lvert \theta_\mathrm{left} \rvert &\le \frac{\pi \lvert \Delta f \rvert}{f_\mathrm{s}} .
\end{aligned} \tag{544}
$$

For a step of 10 Hz the wait is at most $1/10 = 0.1$ s and the phase left at most
$\pi \times 10/48000 = 6.5 \times 10^{-4}$ rad; for the finest digit, 1 mHz, the wait is up to $1/0.001 = 1000$ s. Table
364 gives each of the knob's digits. The engine part is small (the waiting change is `gen_retune` at a future index,
with its jump), but a knob whose fine digits answer after seconds or minutes is no knob; case D fits steps of 20 Hz and
more only, and a mixed rule (D where the wait is short, B or B2 elsewhere) would give the phase field two meanings.

*Table 364. Case D: the longest wait for the two grids to agree and the largest phase left at the switch, by Eq. (544)
at 48 kHz, for each of the knob's frequency digits. From `scripts_archive/tone_continuity/tone_step_numbers.py`.*

| Step $\Delta f$ | Longest wait | Phase left at most |
|---|---|---|
| 1 mHz | 1000 s | $6.5 \times 10^{-8}$ rad ($3.7 \times 10^{-6}$ degree) |
| 10 mHz | 100 s | $6.5 \times 10^{-7}$ rad ($3.7 \times 10^{-5}$ degree) |
| 0.1 Hz | 10 s | $6.5 \times 10^{-6}$ rad ($3.7 \times 10^{-4}$ degree) |
| 1 Hz | 1 s | $6.5 \times 10^{-5}$ rad (0.0037 degree) |
| 10 Hz | 0.1 s | $6.5 \times 10^{-4}$ rad (0.037 degree) |
| 100 Hz | 10 ms | $6.5 \times 10^{-3}$ rad (0.37 degree) |
| 1 kHz | 1 ms | 0.065 rad (3.7 degrees) |

![Figure 452](figures/framework_tonecont_wait.png)

*Figure 452. Case D: the engine waits for the frame at which the old and new frame-0 grids agree and switches there
without a blend, keeping the set phase; the wait reaches one beat period, seconds to minutes for the fine digits. From
`scripts_archive/fig_tone_continuity.py`.*

**Add-on E: a lock-in referenced to the tone follows a continuous step** (Figure 453). With B, B2 or C, a lock-in
demodulator referenced to the tone still starts again at every step, because the engine's loop sets it again on any
change of the tone's reference. It could instead move its reference, as `lockin_retune` does for a fixed oscillator
(Section 16.8): the old grid for the input frames before the step's input frame $n_k + \Delta$, the new grid after it,
the filters running on and the settled flag waiting a settling time. X and Y would then go on through the tuning, as
they do when the fixed oscillator is stepped. It needs a reference in two parts in the lock-in bank, like the trigger's,
and checks of its own.

![Figure 453](figures/framework_tonecont_lockin.png)

*Figure 453. Add-on E: a lock-in demodulator referenced to the tone keeps the old grid up to the step's input frame and
the new one after it, so its filters run on through a phase-continuous step; now every change of the tone starts it
again. From `scripts_archive/fig_tone_continuity.py`.*

### 154.4 What each case takes, the recommendation and the questions for the user

The engine's part is small because the retune exists, is exercised by the controller, and everything that follows a tone
already copes with it; the rest is a mark carried from the knob through the gateway, and the decision about the phase
field. Table 365 sets the cases side by side. The sizes are rough estimates from reading the code paths, not counted
from a build; each case also needs the documents: Section 8.6's rule 3, Section 8.8's rows for the two frequency knobs,
and the knob's status line.

*Table 365. The cases side by side: what a step does, what the phase field says after tuning, the tone's relation to the
other rows, and a rough size of the work in lines of code. From Sections 154.1 to 154.3.*

| Case | At a step | The phase field after tuning | Relation to the other rows | Work, roughly |
|---|---|---|---|---|
| A, as now | Two frequencies blend over 10 ms; the level dips by chance, 3.0 dB at the median (Eq. 541) | The typed phase, true | Kept | None |
| B | No blend, no dip | The typed phase, no longer true until a phase is typed or Align is pressed | Unknown until then | Engine 40 to 60 (a mark in `TONE_SET`, a continuous branch in `tone_set`, a change waiting at the same frame replaced, the re-alignment), gateway 10 to 20, pages 20 to 40 (the mark, Align, the field's note), checks 100 to 150 |
| B2 | No blend, no dip | The tone's new phase from frame 0, true (Eq. 542) | Shown by the fields; typing a phase sets one again with one blend | Engine 30 to 50, gateway 30 to 50 (code 77 read back, Eq. 542 in integers), pages 10 to 20, checks 100 to 150 |
| C | No blend, no dip; an offset of at most $1/(2T)$ for $T$ after each step (Eq. 543) | The typed phase, true again after $T$ | Restored after $T$ | Engine 150 to 250 (the glide in the render thread, its replacement by a new step and by a level change), gateway and pages 10 to 20 (and $T$, if the user sets it), checks 150 to 250 |
| D | No blend, no dip, the typed phase kept | The typed phase, true | Kept | Engine 40 to 60, but a step waits up to $1/\lvert\Delta f\rvert$ (Table 364) |
| E, with B, B2 or C | A lock-in referenced to the tone runs on | As in the case it joins | As in the case it joins | Engine 60 to 120 (a reference in two parts in the lock-in bank), checks 80 to 120 |

The recommendation is case B2. It removes the blend and the dip with the smallest change, since the engine's retune and
every follower are already in place; it keeps Section 8.6's property that every tone has a defined phase from frame 0
and that the field shows it, so nothing on the page or in a preset is ever stale; and it needs no new timing parameter.
What it gives up is the value the user typed: after a knob step the phase from frame 0 is whatever the step left, and a
relation set between two rows is typed again once tuning is done. Case C keeps that value as well, at the price of a
frequency offset after every step and the most state in the render thread; case B is smaller than B2 but leaves a field
that says what is no longer true; case D is exact but cannot serve the fine digits. Add-on E is independent of the
choice and worth it only if tuning with a running lock-in referenced to the tone matters.

The questions for the user:

1. Which case: A (as now), B, B2 (recommended), C or D; and add-on E or not. 2. Which changes are continuous: the knob's
steps only (recommended, since a typed frequency is a deliberate jump at which the typed phase may be wanted), or every
change of a playing tone's frequency that does not also change its phase. 3. Whether the main page's tone knob and the
Generator page's tone dialog follow the same rule (recommended, as they set one tone 1 with one message). 4. For case C
only, the glide time $T$ as a fixed time or as a number of the tone's cycles, and its value (Table 363). 5. Whether to
correct the three statements that still call a tone's frequency change phase-continuous (Section 154.2), whichever case
is chosen.

The Sweeps page steps tone 1 by `TONE_SET` without the mark (`gateway/src/sweeper.cpp`) and the frequency response's
excitation has a source of its own, so neither changes in any case; a knob step that stays within one bin of a tone
locked to an FFT bin leaves the tone as it is, since the engine sees the same frequency.
