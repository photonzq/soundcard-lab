## 108. A stepped sine can refine itself where the response changes fast, as the HP 3563A's auto resolution did

The user asked what the stepped sine's "automatic resolution" of Table 29 means, and then asked for a plan: a tick box
for automatic refinement on the FRA page and on the Sweeps page, taking the HP 3563A's rule, with its settings behind a
gear button that opens a popup. This section states the 3563A's rule (Section 108.1), how the two pages step their
points now (108.2), what the rule does on known responses and where it falls short (108.3), how a point's noise is kept
from splitting intervals for nothing (108.4), the rule as planned (108.5), where it can run on each page (108.6), the
controls (108.7), and the decisions left to the user (108.8). The numbers come from
`scripts_archive/auto_refinement/refinement_numbers.py` (its output in
`research_records/auto_refinement/refinement_numbers.txt`), the figures from
`scripts_archive/auto_refinement/fig_refinement.py`.

### 108.1 The 3563A splits an interval where the response changed by more than 2 dB

The 3563A's swept sine is a stepped sine: the source dwells on one frequency, the analyser measures the response there
with a single-point Fourier transform, and it moves to the next frequency. Its resolution is the spacing of those
frequencies. With auto resolution on, the analyser compares each point with the one before; where the response changed
by more than 2 dB, it measures again at a finer spacing, by a factor based on the transfer function's variance, up to
100 times the resolution set with the RESLTN softkey, which stays the coarsest spacing used; where the change is
smaller, it sets the spacing to anticipate the change at the next point [H14, p. 5-29, Figure 5-12]. The manual gives
the reason: a narrow resonance is not skipped, and the whole sweep does not pay for a resolution that only parts of it
need [H14, p. 5-29]. The spacing therefore follows the device's response, not a fixed law of frequency such as so many
points per decade. The same chapter's auto gain adjusts the source level at each point to hold a reference channel at a
set amplitude [H14, pp. 5-10 to 5-11]; it is the "level" half of Table 29's row and is not part of this plan.

### 108.2 The FRA plays a schedule fixed before the run; the Sweeps page measures one point at a time

**The FRA's stepped sine is one schedule in the engine.** `fra_start` (`engine/src/fra_run.cpp`) places the points
evenly on a logarithmic axis from the low to the high frequency, with the 1 kHz anchor for the normalization (Section
88), and hands the generator one stepped-sine source holding the whole schedule: each step's frequency, its settle, its
dwell (the longer of the minimum dwell and 16 periods, Eq. 335), its ramps and its gap. The render thread plays it
through, and the run's worker measures each step's window as it reaches the input ring, appending a column to the run's
table with the step's response and its SNR (Section 45.2, Eq. 157). A run without a reference input aligns on a noise
pilot before its first step or uses the alignment kept from an earlier one (Section 89). With the FRA page's defaults,
100 Hz to 10 kHz in 20 points, neighbours lie $r = (f_\mathrm{hi}/f_\mathrm{lo})^{1/(N-1)} = 100^{1/19} = 1.2743$ apart,
steps of 27.4 % and 9.5 points per decade, and the run takes 6.20 s of settle and dwell (70 ms and at least 240 ms a
point; the ramps and gaps left out).

**The Sweeps page's loop plays and measures one step at a time in the gateway.** `run_sweep` (`gateway/src/sweeper.cpp`)
takes its list of steps, levels inside frequencies or frequencies inside levels, and for each sets the stimulus, waits
for the settle and the dwell to reach the input ring, measures the step (gain, phase, THD+N and the rest of
`SweepPoint`), applies the stop rules, and moves on. Its frequencies are placed evenly on a logarithmic axis with a
number of points per decade (3 by default), its levels in steps of so many dB (2 dB by default).

**The FRA page already draws uneven grids.** Its stored-response math, its normalization at 1 kHz and its limit lines
interpolate against $\log f$ between neighbouring points (`frontend/web/fra_math.js`; `fra.js`, `interpLog`), so a run
with points added between the grid's needs no change there.

### 108.3 The rule finds most features at a fraction of a fine grid's cost, but misses one that lies between two points

**The rule splits an interval in proportion to its change.** For two neighbouring points $a$ and $b$ with levels $L_a$
and $L_b$ in dB, the 3563A's test and the points it inserts, evenly on a logarithmic axis, are

$$
\lvert L_b - L_a \rvert > T, \qquad m = \left\lceil \frac{\lvert L_b - L_a \rvert}{T} \right\rceil - 1, \qquad
f_j = f_a \left(\frac{f_b}{f_a}\right)^{j/(m+1)}, \quad j = 1 \ldots m, \tag{440}
$$

with $T = 2$ dB the 3563A's threshold, $m$ the points inserted (at least one), the "factor based on the transfer
function's variance" read as a factor that grows with the change, and no interval split below a hundredth of the grid's
logarithmic spacing. The passes repeat until no interval qualifies. Bisection, one point per interval and pass, is the
other way to insert.

**Where a narrow feature falls between two points decides whether it is caught.** Each feature below is placed at 64
frequencies spread evenly on a logarithmic axis across the grid's interval from 885.9 Hz to 1128.8 Hz, and Table 255
gives the mean of the points added and the median and the worst error of the feature's extreme over those positions. A
second-order resonance of $Q = 50$ (a peak of 33.98 dB, a half-power width of $f_0/Q$, 22 Hz at 1.1 kHz) gets 57 points
on average in up to 5 passes, its peak found within 0.41 dB at the median position, for 23.9 s in all; at 1.1 kHz the
rule adds 62 points and finds the peak within 0.13 dB (Figure 330). Bisection adds about as many points in more passes,
with a worse median. A flat response gets no point. But at the worst position, a peak at 1013 Hz, it is missed by 21.45
dB: the grid's points on either side, 886 Hz and 1129 Hz, read 12.53 dB and 12.32 dB, a change of 0.20 dB, and the
3563A's test, which only compares the two ends, does not split that interval.

*Table 255. The 3563A's test ($T = 2$ dB, finest a hundredth of the grid's spacing) on the FRA page's default grid, 100
Hz to 10 kHz in 20 points, each feature at 64 positions across 885.9 to 1128.8 Hz: the mean of the points added, the
most passes, the median and the worst error of the extreme (the true peak less the highest point measured, the lowest
point less the true notch depth), and the mean time of settle and dwell.*

| Response | Insertion | Points added (mean) | Passes (most) | Extreme's error, median (dB) | Extreme's error, worst (dB) | Time (s, mean) |
|---|---|---|---|---|---|---|
| Resonance, $Q = 10$ | In proportion | 39.4 | 3 | 0.246 | 8.201 | 18.42 |
| | Bisection | 45.6 | 4 | 0.887 | 8.201 | 20.33 |
| Resonance, $Q = 50$ | In proportion | 57.2 | 5 | 0.413 | 21.453 | 23.93 |
| | Bisection | 58.1 | 6 | 4.290 | 21.453 | 24.22 |
| Notch, 40 dB, $Q = 5$ | In proportion | 33.2 | 5 | 1.456 | 37.697 | 16.50 |
| | Bisection | 22.2 | 7 | 6.612 | 37.697 | 13.07 |
| Butterworth, 4th order | In proportion | 37.9 | 2 | | | 17.95 |
| | Bisection | 61.2 | 3 | | | 25.16 |
| Flat | Either | 0 | 0 | | | 6.20 |

![Figure 330](figures/framework_refine_resonance.png)

*Figure 330. A second-order low-pass resonance of $Q = 50$ at 1.1 kHz on the FRA page's default grid of 20 points, and
the 62 points the 3563A's test adds in proportion to the change, in 3 passes; the peak is found within 0.13 dB. Drawing:
`scripts_archive/auto_refinement/fig_refinement.py`.*

**A lower threshold does not cure the worst case.** On the resonance of $Q = 50$, a threshold of 1 dB adds 128 points on
average and brings the median error to 0.06 dB, but the worst position still misses the peak by 21.45 dB; at 3 dB and 6
dB the median grows to 0.90 dB and 13.75 dB (Table 256). The worst case is the same for every threshold, because two
ends that read alike show no change at all.

*Table 256. The threshold's cases on the resonance of $Q = 50$ at the same 64 positions, the 3563A's test, points
inserted in proportion to the change.*

| $T$ (dB) | Points added (mean) | Passes (most) | Peak's error, median (dB) | Peak's error, worst (dB) | Time (s, mean) |
|---|---|---|---|---|---|
| 1 | 127.7 | 5 | 0.060 | 21.453 | 45.80 |
| 2 | 57.2 | 5 | 0.413 | 21.453 | 23.93 |
| 3 | 33.6 | 5 | 0.900 | 21.453 | 16.63 |
| 6 | 8.0 | 4 | 13.747 | 21.453 | 8.68 |

**A notch half way between two points is missed altogether.** A notch of 40 dB with a pole $Q$ of 5 at 1 kHz lies half
way between the grid's points at 886 Hz and 1129 Hz on a logarithmic axis; both read $-2.25$ dB, so the 3563A's test
adds nothing and the notch is missed by 37.75 dB (Figure 331). The 3563A's rule only "reduces the possibility" of a skip
[H14, p. 5-29]: it cannot see what does not reach the points it has. Three further tests look past the two ends.

**The phase sees farther, but also sees a delay.** Across that notch the phase turns from $-39.0^\circ$ at 886 Hz to
$+39.0^\circ$ at 1129 Hz. A phase test,

$$
\left\lvert \operatorname{wrap}(\varphi_b - \varphi_a) \right\rvert > P, \qquad
\Delta\varphi_\tau = 360^\circ\,\tau\,(f_b - f_a), \tag{441}
$$

with $\operatorname{wrap}$ to the nearest turn and $P = 30^\circ$, keeps the notch's worst error to 2.94 dB and the
resonances' to 0.25 dB and 0.17 dB (Table 257). But a delay $\tau$ left in the response turns the phase by
$\Delta\varphi_\tau$ between neighbours: a reference input 34 cm nearer the loudspeaker than the microphone leaves
$\tau = 1$ ms, which turns the phase by $360^\circ \times 10^{-3} \times 2153 = 775^\circ$ across the grid's last step
below 10 kHz, and the phase test adds 106 points to a flat response for nothing. A run aligned on its pilot or on the
alignment kept (Section 89) measures from the delay found, so its phase holds no such delay; a run with a reference
input holds the delay between its two inputs, which the phase test would have to remove first.

**A trend test saves points on straight slopes but misses peaks.** Comparing each point with the value the previous
interval's slope predicts,

$$
\left\lvert L_b - \left(L_a + s\,\ln\frac{f_b}{f_a}\right) \right\rvert > T, \qquad
s = \frac{L_a - L_p}{\ln(f_a/f_p)}, \tag{442}
$$

with $p$ the point before $a$ (the first interval taking the 3563A's test), leaves a straight slope alone: the
fourth-order Butterworth's 80 dB per decade gets 1.9 points instead of 37.9. But its worst errors are 5.0 dB and 17.6 dB
on the resonances and 37.7 dB on the notch.

**A test for an extreme between two points catches what the 3563A's test misses.** When the outer neighbours of an
interval slope towards it from both sides, an extreme lies inside it:

$$
(L_a - L_p)(L_q - L_b) < 0, \qquad \min\left(\lvert L_a - L_p\rvert, \lvert L_q - L_b\rvert\right) > \frac{T}{4}, \tag{443}
$$

with $p$ the point before $a$ and $q$ the point after $b$, and the interval is then bisected. The margin of $T/4$, 0.5
dB, keeps a flat response's small wiggles from splitting it. Added to the 3563A's test, it keeps the resonances' worst
errors to 0.082 dB and 0.074 dB and the notch's to 3.10 dB, for 4 to 13 points more on average, and it is blind to a
delay and to a straight slope, which it leaves to the 3563A's test (Table 257). The notch at 1 kHz gets 53 points in 4
passes, its depth found exactly (Figure 331).

*Table 257. Four tests at the same 64 positions, points inserted in proportion to the change, $T = 2$ dB, the phase
test's $P = 30^\circ$, the extreme test's margin $T/4$. The flat response delayed by 1 ms does not depend on a
position.*

| Response | Test | Points added (mean) | Passes (most) | Extreme's error, median (dB) | Extreme's error, worst (dB) | Time (s, mean) |
|---|---|---|---|---|---|---|
| Resonance, $Q = 10$ | Magnitude (3563A) | 39.4 | 3 | 0.246 | 8.201 | 18.42 |
| | Magnitude or phase | 41.4 | 3 | 0.055 | 0.246 | 19.04 |
| | Trend | 17.5 | 4 | 0.059 | 4.995 | 11.62 |
| | Magnitude or extreme | 43.2 | 5 | 0.009 | 0.082 | 19.60 |
| Resonance, $Q = 50$ | Magnitude (3563A) | 57.2 | 5 | 0.413 | 21.453 | 23.93 |
| | Magnitude or phase | 63.0 | 4 | 0.038 | 0.170 | 25.72 |
| | Trend | 33.3 | 5 | 0.053 | 17.613 | 16.54 |
| | Magnitude or extreme | 64.4 | 6 | 0.012 | 0.074 | 26.15 |
| Notch, 40 dB, $Q = 5$ | Magnitude (3563A) | 33.2 | 5 | 1.456 | 37.697 | 16.50 |
| | Magnitude or phase | 44.3 | 4 | 0.859 | 2.943 | 19.94 |
| | Trend | 36.1 | 7 | 1.456 | 37.697 | 17.40 |
| | Magnitude or extreme | 45.9 | 5 | 1.456 | 3.095 | 20.44 |
| Butterworth, 4th order | Magnitude (3563A) | 37.9 | 2 | | | 17.95 |
| | Magnitude or phase | 39.1 | 2 | | | 18.31 |
| | Trend | 1.9 | 1 | | | 6.80 |
| | Magnitude or extreme | 37.9 | 2 | | | 17.95 |
| Flat | Any | 0 | 0 | | | 6.20 |
| Flat, 1 ms delay | Magnitude (3563A) | 0 | 0 | | | 6.20 |
| | Magnitude or phase | 106 | 4 | | | 39.06 |
| | Trend | 0 | 0 | | | 6.20 |
| | Magnitude or extreme | 0 | 0 | | | 6.20 |

![Figure 331](figures/framework_refine_notch.png)

*Figure 331. A notch of 40 dB with a pole $Q$ of 5 at 1 kHz, half way between two of the grid's points on a logarithmic
axis: the 3563A's test adds no point, since the two points beside the notch read alike; the test for an extreme between
two points adds 53 points in 4 passes and finds the notch's depth. Drawing:
`scripts_archive/auto_refinement/fig_refinement.py`.*

### 108.4 A noise margin from each point's SNR keeps noise from splitting intervals

The FRA's SNR of a point is $\mathrm{SNR} = \lvert H\rvert^2/v$, with $v$ the variance of its mean $\bar H$ (Section
45.2, Eq. 157). The in-phase part of that scatter, the part that moves the magnitude, has the variance $v/2$, so a
point's level and the difference of two points scatter by

$$
\sigma_L = \frac{20}{\ln 10}\,\frac{1}{\sqrt{2\,\mathrm{SNR}}} = \frac{6.142}{\sqrt{\mathrm{SNR}}}\ \mathrm{dB},
\qquad \sigma_\Delta = \sqrt{\sigma_{L,a}^2 + \sigma_{L,b}^2}, \tag{444}
$$

and the phase by $1/\sqrt{2\,\mathrm{SNR}}$ rad. At 20 dB SNR, $\sigma_L = 6.142/\sqrt{100} = 0.614$ dB, and two equal
points differ by more than 2 dB by noise alone with a probability of 2.1 %; at 30 dB SNR, $3.3 \times 10^{-13}$ (Table
258). Each test then asks for its change to pass its own threshold and $k\,\sigma_\Delta$ as well: for the 3563A's test
$\lvert L_b - L_a\rvert > \max(T, k\,\sigma_\Delta)$, and for the extreme test each side's change likewise. With $k = 3$
and two points of equal SNR, $3\sigma_\Delta = 3\sqrt 2 \times 6.142/\sqrt{\mathrm{SNR}}$ falls below 2 dB once
$\mathrm{SNR} > (3\sqrt 2 \times 6.142/2)^2 = 170$, 22.3 dB, so above that SNR the 3563A's test is unchanged, and below
it an interval splits only on a change the noise cannot explain. The Sweeps page measures its own SNR of each point
(`SweepPoint::snr_db`), the tone against the noise in the band, which gives the same kind of margin less exactly.

*Table 258. The scatter of a point's level, of the difference of two equal points and of the phase, from the FRA's SNR
(Eq. 444), and the chance that noise alone makes two equal points differ by more than 2 dB.*

| SNR (dB) | $\sigma_L$ (dB) | $\sigma_\Delta$ (dB) | $3\sigma_\Delta$ (dB) | Chance beyond 2 dB | Phase's scatter (°) |
|---|---|---|---|---|---|
| 10 | 1.942 | 2.747 | 8.240 | 0.47 | 12.81 |
| 20 | 0.614 | 0.869 | 2.606 | $2.1 \times 10^{-2}$ | 4.05 |
| 22.3 | 0.471 | 0.667 | 2.000 | $2.7 \times 10^{-3}$ | 3.11 |
| 30 | 0.194 | 0.275 | 0.824 | $3.3 \times 10^{-13}$ | 1.28 |
| 40 | 0.061 | 0.087 | 0.261 | 0 | 0.41 |

### 108.5 The rule as planned: the 3563A's test, a test for an extreme, and a noise margin

Figure 332 shows the rule as planned, on both pages. Each point is compared with its neighbour on each side; an interval
whose change passes the threshold (Eq. 440), or whose outer neighbours slope towards it (Eq. 443), past the two points'
scatter (Eq. 444), is split, in proportion to the change or by bisection; the points inserted are measured and compared
in their turn; and no interval is split below the finest spacing. The phase test (Eq. 441) and the trend test (Eq. 442)
are options the popup can turn on. The threshold, the finest spacing, the noise margin's $k$, the phase's $P$ and a cap
on the points added are its settings, the 3563A's values (2 dB and a hundredth of the grid's spacing) as defaults.

![Figure 332](figures/framework_refine_rule.png)

*Figure 332. The rule as planned: the 3563A's comparison of each point with its neighbour, the interval split where the
change passes the threshold or an extreme lies between the two points, past the points' scatter, never below the finest
spacing, and the points added compared in their turn. Drawing: `scripts_archive/auto_refinement/fig_refinement.py`.*

### 108.6 The Sweeps page refines in its loop; the FRA needs its run to take more passes

**The Sweeps page inserts points into its own queue (Figure 333).** After a step is measured, `run_sweep` compares it
with the inner sweep's neighbours and puts the points the rule inserts at the front of its queue, so that they are
measured next, the generator going back to a frequency or level between two measured ones, as the 3563A does. The rule
works inside one inner sweep, a sweep of frequency at one level or of level at one frequency, never across the outer
values. A point inserted lies between two points already measured, so the stop rules judge the list's points only. The
progress counts the points added beside the list's. The quantity the rule compares is the page's choice: the gain for a
sweep of frequency, as the 3563A's magnitude, or the THD+N for a sweep of level, which rises fast at the clipping point.

**The FRA can refine in passes inside one run (Figure 334, recommended).** When a pass's last step is measured, the
worker applies the rule to the run's table in frequency order and hands the command thread the points to insert; the
command thread, which owns the generator queue, builds a stepped-sine source of those frequencies with the run's settle,
dwells and ramps and no pilot, and posts it in the FRA's slot as the run's next schedule. The worker measures it as it
measured the first, and the passes end when no interval qualifies or the cap is reached. The run keeps its alignment,
its result slot and the engine's timing; the table grows and is kept in frequency order; the page shows the run as it
grows. The points added are measured after the grid's, seconds to a minute later, so a device that drifts meanwhile
shows it as a step between a point added and its neighbours.

**A schedule that grows while it plays keeps the 3563A's order but changes the generator (Figure 335).** The worker
would decide each next step from the last one measured and append it to a queue the render thread reads. That needs a
stepped sine whose schedule grows inside the render thread, with its memory handed over without allocating there, and
each decision waits for the step's window to come back through the output and the input, during which the generator
holds or plays a step that may be thrown away.

**Separate runs merged by the gateway leave the run alone but synthesize the result (Figure 336).** The gateway would
start a run for each pass and merge the results. A run's start command carries a low and a high frequency and a count
(eight numbers and four integers, `command_ring.h`), not a list, so a list needs a new command; and the history, the CSV
and the REST front end would see a merged run that no engine made.

![Figure 333](figures/framework_refine_sweeps.png)

*Figure 333. The Sweeps page: after each step, the rule compares it with the inner sweep's neighbours, and the points it
inserts go first in the queue. Drawing: `scripts_archive/auto_refinement/fig_refinement.py`.*

![Figure 334](figures/framework_refine_fra_passes.png)

*Figure 334. The FRA, recommended: passes inside one run. After a pass the worker hands the command thread the points to
insert, which it posts as the run's next schedule without a pilot. Drawing:
`scripts_archive/auto_refinement/fig_refinement.py`.*

![Figure 335](figures/framework_refine_fra_online.png)

*Figure 335. The FRA with a schedule that grows while it plays: the 3563A's order, at the cost of a generator change and
the loop's latency at each decision. Drawing: `scripts_archive/auto_refinement/fig_refinement.py`.*

![Figure 336](figures/framework_refine_fra_runs.png)

*Figure 336. The FRA by separate runs that the gateway starts and merges: no change to a run, but a new command for a
list of frequencies and a merged result no engine made. Drawing: `scripts_archive/auto_refinement/fig_refinement.py`.*

Table 259 compares where the refinement can run on each page.

*Table 259. Where the refinement runs on each page.*

| Page | Design | Order of the points | What changes | Cost |
|---|---|---|---|---|
| Sweeps | In the loop (Figure 333) | The 3563A's: inserted points next | `run_sweep`'s queue | Each point added costs its settle and dwell |
| FRA | Passes inside one run (Figure 334) | Added points after the grid's | The worker's rule and a hand-over to the command thread, as for the kept alignment | One schedule's start per pass, no pilot |
| FRA | A schedule that grows (Figure 335) | The 3563A's | The generator's stepped sine and the worker | The loop's latency at each decision |
| FRA | Separate runs (Figure 336) | Added points after the grid's | A command for a list, a merge in the gateway | A run's start per pass and a synthetic result |

### 108.7 A tick box on each page, the rule's settings behind a gear

As the user asked, each page gets an "Automatic refinement" tick box beside its grid's settings: on the FRA page beside
Log-spaced points, Settle and Minimum dwell, and on the Sweeps page beside its frequencies and levels. A gear button
beside the tick box opens a popup, non-modal like the other settings dialogs, with the rule's settings and an
information tip for each: the threshold (dB), the finest spacing (a fraction of the grid's), the insertion (in
proportion or by bisection), the extreme test, the noise margin's $k$, the phase test and its $P$, the trend test, the
cap on points added, and on the Sweeps page the quantity compared. The tick box and the popup's settings travel in the
presets (Section 86) and the REST front end (Section 50.10). A point added shows as the grid's do, or marked apart, and
the FRA's table and CSV can say which pass measured each point.

### 108.8 The decisions left to the user

Table 260 lists the decisions with their cases. Where the rule runs, how it inserts, which tests it applies, the noise
margin and the stop rules are hard to change once built and carry a recommendation where one is argued above; the
threshold, the finest spacing, $k$, $P$ and the cap are software settings, listed with their cases only, the 3563A's
values as defaults.

*Table 260. The decisions on automatic refinement, with their cases.*

| Decision | Cases | Consequence |
|---|---|---|
| Where the FRA refines | Passes inside one run (Figure 334), recommended | One alignment and one result; the points added after the grid's |
| | A schedule that grows while it plays (Figure 335) | The 3563A's order; a generator change; the loop's latency at each decision |
| | Separate runs merged by the gateway (Figure 336) | No change to a run; a new command; a synthetic merged result |
| Where the Sweeps page refines | In its loop (Figure 333), recommended | The 3563A's order; only `run_sweep` changes |
| How an interval is split | In proportion to the change (Eq. 440), recommended | A better median error than bisection for as many points |
| | Bisection | One point per interval and pass |
| Which tests split | The 3563A's test with the extreme test, the phase and trend tests offered in the popup, recommended | The 3563A's rule, with its worst cases caught: a resonance's peak within 0.08 dB, a notch's depth within 3.1 dB |
| | The 3563A's test alone | The 3563A's rule only: a peak or a notch half way between two points missed |
| The noise margin | From each point's SNR, $k$ standard deviations (Eq. 444), recommended | No split from noise; the 3563A's test unchanged above 22.3 dB SNR for $k = 3$ |
| | None | Splits from noise below about 22 dB SNR |
| | A noisy point measured again with a longer dwell first | Fewer false splits, more time |
| The Sweeps page's stop rules | Judged on the list's points only, recommended | A point added never ends an inner sweep |
| | Judged on every point | A point added may end an inner sweep |
| The quantity the Sweeps page compares | Chosen in the popup: gain, phase or THD+N | The 3563A's magnitude for frequency, THD+N for level |
| How a point added shows | As the grid's points | One look |
| | Marked apart, with its pass in the table and the CSV | What the rule added is seen |
| Threshold $T$ (software setting) | 1, 2 (the 3563A's), 3 or 6 dB | Table 256 |
| Finest spacing (software setting) | 1/10, 1/100 (the 3563A's) or 1/1000 of the grid's | The narrowest feature resolved, and the time |
| Noise margin $k$ (software setting) | 2, 3 or 5 | Table 258 |
| Phase test $P$ (software setting) | 10°, 30° or 45° | A smaller $P$ finds weaker phase swings and adds more points |
| Cap on points added (software setting) | 50, 200, or none | The longest run |
