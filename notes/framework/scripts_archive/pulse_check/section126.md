## 126. The square wave plays any duty as a band-limited pulse, but the pages limit the duty differently

The user asked whether the generator's square wave takes duty cycles other than 50 %, and whether it plays pulses,
ideally down to one sample and band-limited. The engine plays any duty, each edge band-limited at its exact time
(Section 126.1), though a pulse one frame wide rings into its neighbours rather than filling one sample, and an exact
one-sample pulse comes from the arbitrary waveform instead (Section 126.2). The pages limit the duty differently, and
two edge values go wrong (Section 126.3). A band-limited edge overshoots, which costs headroom (Section 126.4).
Section 126.5 gives the cases left for the user. Nothing is changed yet.

### 126.1 The engine plays any duty, each edge band-limited at its exact time

The wave source's square (`wave_value` in `engine/src/generator.cpp`) is a pulse of duty $d$ with zero mean: $2A(1 - d)$
while the phase lies below $d$, and $-2A d$ otherwise, $A$ being the level set. Each edge, the rising one at phase 0 and
the falling one at phase $d$, gets the band-limited step's correction $J\, r(n - t_e)$, $r = H - u$, placed at its exact
time $t_e$ from the 64-bit phase. $H$ is the integral of $h$, a windowed sinc with its cutoff at $0.45 f_s$ and a Kaiser
window of $\beta = 14.5$ over 48 frames on each side, which keeps aliases about 140 dB down (the file's own derivation).
The engine takes any duty $0 < d < 1$ (`gen_add_wave`). The two edges' corrections add, so a pulse narrower than the
kernel, even narrower than one frame, is still a band-limited pulse, $2A\,[H(t) - H(t - w)]$ above its baseline for a
width $w$ in frames, and its area is exactly the naive pulse's, $2A\, w$, for every width from 0.25 to 100 frames
(`scripts_archive/pulse_check/pulse_edges.py`; Table 315, Figure 381). A width $w$ in frames at the frequency $f$ needs
the duty

$$
d = \frac{w f}{f_s} ,
\tag{492}
$$

so a pulse one frame wide at 10 Hz and 48 kHz needs $d = 1 \times 10 / 48\,000 = 2.08 \times 10^{-4}$, that is
0.0208 %.

*Table 315. The band-limited pulse of width $w$ frames: its peak above the baseline and its area, as shares of the
step $2A$ between its levels (`pulse_edges.py`).*

| Width $w$ (frames) | Peak above the baseline ($2A$ = 1) | Area (frames) |
|---|---|---|
| 0.25 | 0.223 | 0.250 |
| 0.5 | 0.438 | 0.500 |
| 1 | 0.806 | 1.000 |
| 2 | 1.168 | 2.000 |
| 3 | 1.088 | 3.000 |
| 5 | 1.096 | 5.000 |
| 10 | 1.079 | 10.000 |
| 48 | 1.089 | 48.000 |
| 100 | 1.089 | 100.000 |

![Figure 381](figures/framework_pulse_shapes.png)

*Figure 381. The band-limited pulse above its baseline for widths of 0.5, 1, 2 and 10 frames, as a share of the step
$2A$, against time from the rising edge; the circles are the samples of the one-frame pulse whose edges fall on sample
instants.*

### 126.2 A one-frame band-limited pulse is not a single sample; the arbitrary waveform gives that exactly

The kernel's cutoff lies at $0.45 f_s$, below the Nyquist frequency, so that edges at any time alias only about 140 dB
down; a pulse one frame wide therefore rings into its neighbours. With its edges on sample instants it plays as two
samples of $0.584 \times 2A$ with $-0.121 \times 2A$ on either side and smaller ringing beyond; centred on a sample, as
one sample of $0.806 \times 2A$ with $0.141 \times 2A$ on either side (Figure 381, `pulse_edges.py`). An exact single
sample, full height with zeros around it, is what the arbitrary waveform source plays from a table at the table's own
rate (`SRC_TABLE` in `engine/src/generator.h`): Paste samples, or a file, holding 1 followed by $N - 1$ zeros, played
in the Loop mode, repeats it every $N$ frames unchanged, with a spectrum flat to $f_s / 2$.

### 126.3 The pages limit the duty differently, and 0 % and 100 % go wrong

The Generator page's Duty or symmetry (%) takes 0 to 100 in any step (`d-duty` in `generator.html`), the main page's
1 to 99 (`src-duty` in `index.html`). The Generator page therefore reaches any width. On the main page the narrowest
pulse is 1 % of the period, $w = 0.01 f_s / f$ by Eq. 492, 480 frames divided by the frequency in hertz at 48 kHz: one
frame at 480 Hz, 48 frames (1 ms) at 10 Hz.

The Generator page's two ends go wrong. At 0 % the engine reads the duty as its default and plays a 50 % square,
saying so only on its console (`engine/apps/engine_main.cpp`, "0 or less means the default"; interfaces.md, Section 5,
code 40: "`args[2]` duty (0 means 0.5)"). At 100 % `gen_add_wave` refuses a duty of 1, and the build reports every such
failure as "no room for another source" (`gen_commands_build` in `engine/src/gen_commands.cpp`), so the page gives a
wrong reason.

### 126.4 A band-limited edge overshoots by 8.9 % of its step

The kernel's window stays close to 1 over the sinc's first lobes, so each edge keeps Gibbs' overshoot: $H$ reaches
1.0891 and $-0.0891$ (`pulse_edges.py`), 8.91 % of the step beyond each level. A 50 % square of level $A$, whose step is
$2A$, therefore peaks at $A + 0.0891 \times 2A = 1.178\,A$, that is $20 \log_{10} 1.178 = 1.42$ dB above its level; a
sawtooth, with the same step, alike; a wide pulse at $2A(1 - d) + 0.178\,A$; and a pulse two frames wide, where both
edges' overshoots meet, at $1.168 \times 2A = 2.34\,A$ above its baseline. A square at 0 dBFS thus clips its overshoot
at the output's level limit; the Generator page shows that afterwards, through the engine's count of held samples, not
beforehand. A pulse two frames wide stays within full scale while $2.34\,A \le 1$, that is $A \le 0.43$, or
$20 \log_{10} 0.43 = -7.4$ dBFS, its baseline $-2A d$ being close to 0.

### 126.5 The cases left for the user

*Table 316. What could change about the square and the pulse: the cases of each item and what follows.*

| Item | Cases | What follows |
|---|---|---|
| Duty 0 % and 100 % on the Generator page | (a) The page refuses both, saying the duty lies between 0 and 100 % with both left out; (b) the engine refuses a duty of 1 or more with that reason instead of "no room for another source"; (c) both | (a) The page is right, a script's request still gets the wrong reason; (b) the page sends them and shows the engine's reason; (c) both paths say why |
| The main page's floor of 1 % | Kept; opened to the Generator page's range | Narrow pulses at low frequencies from the Generator page only; one range on both pages |
| A pulse set by its width | The duty only, as now; a width field in frames or microseconds for the square, turned into the duty by Eq. 492 and kept when the frequency changes | The user works out the duty; a width that stays put when the frequency changes, the duty following |
| The edges' overshoot | Left as it is; said in the level's information note with the headroom it needs | Clipping found only afterwards; the user knows beforehand to stay 1.4 dB, or 7.4 dB for a short pulse, under full scale |
