## 105. The modulation in the generator as built: code 88, a warning band rule, and the diagram above the preview

This section records the build of the modulation that Section 100.11 decided: the three software settings the user
chose while it was built,
where the build differs from the plan and why, the numbers its checks measured, and the place of the preview's
measurements, which the user chose during the build.
The interfaces are in `interfaces.md`, Section 42 (the rows, the parts, codes 88 and 77, the message `genmod`, the
state, the page), with the preview's changes in Sections 8.1 and 8.10 and the separator in Section 9.5.

**The three software settings.** The user chose the band rule's floor at $-140$ dBc, its action "warn and play", and
the modulator's phase origin at output frame 0, as the tones' phases are. So a modulation set again repeats exactly, a
setting that would fold lines above the floor plays with a warning, and a frequency modulation by the row's own
oscillator fades its deviation in rather than starting it at once (below).

**The engine takes code 88.** Section 100.9 named the free codes 85 to 89; the zoom spectrum took 85 to 87 before this
build (`interfaces.md`, Section 40.2), so a row's modulation is code 88, `GEN_MOD_SET`, with the row as its target, a
part's depth, frequency, phase and band in four doubles each and the two parts packed into two integers (Section 42.2).
Code 77 gains kind 3, a row's own modulator's phase reference. While any row is modulated, `gen_render` renders in
chunks of 256 frames with the rows in the order they take one another, a modulating row before the rows it modulates,
and keeps what each row plays in a block of its own of about 95 KB, made outside the render thread. A wave whose row is
modulated in angle plays from its harmonics, as a filtered wave does (Section 25.2 of `interfaces.md`). A harmonic
costs about 3.4 ns a frame on the Linux test computer (`performance_review.md`, C14), so that a wave played from its
up to 2047 harmonics below about 56 Hz at 192 kHz, modulated or filtered, takes that computer's render thread longer
than a frame; the cap on harmonics is the performance review's open setting.

**The corrected integrator is 15 frames late, not 16.** Sections 100.10 and 100.11 and Table 238 said that the running
sum followed by a symmetric FIR of even length $L$ integrates $L/2$ frames late. The running sum leads the integral by
half a frame, so the delay is half a frame less than the FIR's own:

$$
\frac{1}{1 - e^{-i\omega}} = \frac{e^{i\omega/2}}{2i\sin(\omega/2)}, \qquad
e^{-i\omega (L-1)/2} A(\omega)\,\frac{e^{i\omega/2}}{2i\sin(\omega/2)} = \frac{e^{-i\omega (L/2 - 1)}}{i\omega}
\quad\text{for}\quad A(\omega) = \frac{2\sin(\omega/2)}{\omega}, \tag{{E1}}
$$

with $\omega = 2\pi f/f_s$ in radians per frame, $1/(1 - e^{-i\omega})$ the running sum's response, $e^{-i\omega (L-1)/2}
A(\omega)$ the symmetric FIR's, and $1/(i\omega)$ the integral's. The whole is the integral delayed by $L/2 - 1$ frames:
15 for $L = 32$, which the engine's check measures (`mod_checks`, check 7). Table 237's delays, 1 to 16, are corrected to
0 to 15, and the "16 frames late" of Sections 100.10 and 100.11 and of Table 238 to 15
(`scripts_archive/modulation/notes_modulation_built.py`).

**The built FIR is fitted to $0.30\,f_s$.** Table 237 fitted each band's top on its own. The engine has one FIR, fitted
by least squares from 0 to $0.30\,f_s$, the band Section 100.11 quotes (`engine/src/gen_mod_coeffs.h`, written by
`scripts_archive/modulation/integrator_coefficients.py`). It errs by less than $10^{-9}$ up to $0.30\,f_s$, as Table 237
promised there, and by 1.5 % up to $0.40\,f_s$, where Table 237's own fit to $0.40\,f_s$ errs by $4.2 \times 10^{-5}$
(Table {T1}). Frequency modulation by another row or an input is therefore exact to $4.4 \times 10^{-10}$ for
modulating components up to $0.30\,f_s$, 14.4 kHz at 48 kHz, and a component between $0.30$ and $0.40\,f_s$ has its
deviation wrong by up to 1.5 %.

*Table {T1}. The integrator of frequency modulation by another row or an input as built (one FIR of 32 taps fitted from
0 to $0.30\,f_s$) against Table 237's row for $L = 32$ (a fit to each band's top): the largest relative error against
the integral up to each band's top, and the delay. From `integrator_coefficients.py` and
`modulation_design_numbers.py`, part 9.*

| Band's top | As built, fitted to $0.30\,f_s$ | Table 237, fitted to the band's top |
|---|---|---|
| $0.10\,f_s$ | $4.5 \times 10^{-11}$ | $9.0 \times 10^{-13}$ |
| $0.20\,f_s$ | $5.7 \times 10^{-11}$ | $1.5 \times 10^{-13}$ |
| $0.30\,f_s$ | $4.4 \times 10^{-10}$ | $4.3 \times 10^{-10}$ |
| $0.40\,f_s$ | $1.5 \times 10^{-2}$ | $4.2 \times 10^{-5}$ |
| Delay | 15 frames | 15 frames (16 before the correction) |

**A frequency modulation's fade.** A change fades from the old setting to the new over the command queue's ramp; a
frequency modulation by the row's own oscillator fades over at least one period of its modulating frequency $f_m$, at
most 10 s, because its phase term is a closed form of the output index and the fade's weight $w(t)$ multiplies it. On a
start, the phase term is $w(t)\,\Phi(t)$ with $\Phi(t) = 2\pi(\Delta f/f_m)\,S(x)$, and the instantaneous frequency
gains the fade's own term $w'(t)\,\Phi(t)/2\pi$. The raised cosine $w(t) = \tfrac{1}{2}\big(1 - \cos(\pi t/T)\big)$ of
length $T$ has the largest slope $\pi/(2T)$, so

$$
\delta f \le \frac{\pi}{2T}\,\frac{\Delta f}{f_m}\,S_\mathrm{max} = \frac{\pi}{2}\,S_\mathrm{max}\,\Delta f
\quad\text{for } T = 1/f_m, \tag{{E2}}
$$

with $\delta f$ the fade's own frequency deviation, $\Delta f$ the deviation set and $S_\mathrm{max}$ the largest
$\lvert S\rvert$ of the shape's integral over a cycle with zero mean: $1/(2\pi)$ for a sine, $1/8$ for a triangle, $1/6$
for a sawtooth and $1/4$ for a square. Substituted, $\delta f \le 0.25\,\Delta f$ for a sine, $0.196\,\Delta f$ for a
triangle, $0.262\,\Delta f$ for a sawtooth and $0.393\,\Delta f$ for a square; an end gives the same, and a change
between two settings at most the sum of the two. Below $f_m = 0.1$ Hz the fade stops at 10 s, shorter than a period,
and the bound grows as $1/(f_m T)$. The engine's header first said "at most a quarter" for every shape; it now gives
Eq. ({E2})'s values.

**The gateway checks, sends again and warns.** The message `genmod` sets a row; the gateway refuses what the engine
would refuse and what makes no sense for the row (DC, an angle part without a carrier, a modulating input beyond the
input stream's channels), sends the setting again when the output, the row's carrier or kind, or a sweep's hold of the
row changes, and keeps each row's setting, warning and reply in the state. The band rule finds the highest line at or
above $-140$ dBc: the amplitude part's sidebands from the series' coefficients, the angle part's from one period of its
complex envelope transformed. For a sine it gives the orders of Table 229, 7 for $\beta = 1$, 23 for $\beta = 10$ and
126 for $\beta = 100$ (`genmod_check`). A highest line above $0.45\,f_s$ gives a warning, and the setting plays.

**The page warns before the level limit clips.** The level set stays the carrier's (Section 100.11, item 5), so an
amplitude modulation raises the row's peak. The page computes

$$
P_\mathrm{mod} = P\,(1 + m\,S_s) \ \text{(AM)}, \qquad P_\mathrm{mod} = P\,m\,S_s \ \text{(AM, carrier suppressed)},
\tag{{E3}}
$$

with $P$ the row's peak in FS as its level gives it, $m$ the depth and $S_s$ the modulating signal's peak, and warns
when $P_\mathrm{mod}$ passes 1 FS. $S_s$ is 1 for a sine and for a shape that the edge kernel band-limits; a triangle,
square or sawtooth of fewer than 32 harmonics has its series' own peak, $4/\pi = 1.273$ for a square of one harmonic;
another row's peak, or 1 FS for an input. A tone at $-1$ dBFS with an AM of 30 % has $P = 10^{-1/20} = 0.8913$ FS and
$P_\mathrm{mod} = 0.8913 \times 1.3 = 1.159$ FS, $20\log_{10} 1.159 = +1.28$ dBFS, which the page says on the row's
box, in the dialog and on the warnings line under the diagram. A row of noise, an input's row and a played file have no
peak the page knows, and are not checked.

**The page as built** (Figure {F1}). The block diagram stands in a panel across the page, at most 55 % of the page's
height until the separator under it is moved, and scrolls inside it; each row but the FRA stimulus has its modulation
box 20 px after its filter box, 200 px wide, so that the buses move right by 220 px as Eq. (399) foresaw. The separator
lies across the page in the 6 px gap, as the side bars' separators do (`interfaces.md`, Section 9.5, item 6), and its
height is kept per page. Under it the preview's settings and its measurements fold on one line, with the Snapshot
button at its right, above Output in time and Output spectrum, which stand side by side, half the width each; unfolded,
the settings take the line's width and stand in as many columns as it holds. The time span runs to 10 s, and the
trigger offers each row's own modulators.

![Figure {F1}](figures/framework_mod_page_built.png)

*Figure {F1}. The Generator page as built, rendered by `frontend/checks/generator_render_check.py` in a headless Edge
against a stand-in gateway with synthetic output (no engine, no interface): the block diagram across the page with a
modulation box after each filter box (Input 1 modulated in amplitude by Input 2; Source 3, below the panel's edge, by its
own 10 Hz sine in amplitude and 5 Hz sine in frequency), the preview's settings folded above the two plots, which stand
side by side, half the width each, the Snapshot button at the right of the folds' line, and Source 3's modulation dialog
open, which covers the measurements' fold.*

**The measurements fold above the plots, as the user chose.** Section 100.11 put the two plots side by side, half the
width each, with the preview's settings folded above them; it did not place the Snapshot button and the table of
measurements (RMS, peak, DC, crest factor, frequency and the largest tone of each output), which stood under the plots
before. The build first put them in a column 345 px wide beside the plots, which left each plot 621 px of a
1600-pixel window, 39 % of its width. Of the cases of Table {T2} the user chose the fold: the Measurements fold beside
the settings' fold, in a column 360 px wide, the Snapshot button stands at the right of the same line, and the plots
take half the width each, 789 px in a 1600 × 1000 window, and 378 px of height while the folds are shut. Unfolded, the
measurements leave the plots 199 px of height; the settings, unfolded, take the line's width and move the other two
under them.

*Table {T2}. The place of the Snapshot button and the measurements' table under the block diagram, with what each case
gives in a 1600 × 1000 window.*

| Place | Consequence |
|---|---|
| A column beside the plots, built first | Both plots keep the lower panel's height; each takes 621 px, 39 % of the window's width; the readings always in view |
| Folded beside the preview's settings, above the plots, chosen | The plots half the width each, 789 px, and 378 px high while the folds are shut; the readings one click away, and unfolded they leave the plots 199 px of height |
| Under the plots, as before the build | The plots half the width each; the table takes about 190 px of the lower panel's height |

**The preview keeps a longer history.** The output monitor's scope keeps the newest 2.2 s of every output for a span up
to 1 s, and the span and 1.2 s more for a longer one, so that a phase trigger finds a trigger time and a slow
modulation's trace is whole. Its buffer, since Section 104, holds a quarter more than that and is written forward, the
frames that stay moving to its start only when that slack is full, so that a poll costs about the frames it adds and
not the whole history; the build first wrote its own buffer of twice the length and took Section 104's at the merge.
The build adds the growth: a longer span reserves the history it needs, keeping the newest frames. It holds

$$
B = 4\ \text{bytes} \times C \times f_s \times \tfrac{5}{4}\,\max(2.2\ \text{s},\ T_\mathrm{span} + 1.2\ \text{s})
\tag{{E4}}
$$

with $C$ outputs at the rate $f_s$ and the span $T_\mathrm{span}$: for two outputs at 48 kHz and a span of 10 s,
$B = 4 \times 2 \times 48\,000 \times 1.25 \times 11.2 = 5.4$ MB; for eight outputs at 192 kHz, $B = 4 \times 8 \times
192\,000 \times 1.25 \times 11.2 = 86.0$ MB, given back when the monitor closes. A trace of a span above a second takes
the minimum and maximum of each pixel's frames over the whole span, so it is made at most every hundredth of the span,
every 0.1 s for 10 s.

**The checks.** `mod_checks` (12 groups: the lines of AM, PM and FM by a sine against Eqs. (390) and (393) to $2 \times
10^{-9}$ of the carrier, the shapes by the series and by the kernel, AM on noise as the product, continuity through
changes, the corrected integrator 15 frames late, the rows' order and loops, a wave in PM from its harmonics, AM by an
input, the modulators' references, FM of a sawtooth without an alias), `genmod_check` (44), `preview_check` (788, with
the modulators' references, a span of 10 s and the history over its moves), `gen_check` (1813; its reference data
maintained for the state's two new fields), the page checks (`generator_page_check.js` with a section on the
modulation, `generator_render_check.py`, and `splitter_check.py` with the Generator page's separator) pass. On Windows
every check program passed but `engine_link_check`, `rec_trigger_check` and `recorder_check`, which could not make the
engine's directory while another session's engine held it; on the Linux test computer `build.sh --run-checks` passed in
full, those three included, and so did the render and separator checks in a headless Chrome. No modulation was played
on an interface.
