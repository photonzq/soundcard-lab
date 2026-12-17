"""framework_plan.md Section 87: reading the J-test (what the reading needs, what the spectrum resolves, the reading
itself, where it belongs, and the choices left to the user), with Figures 225 to 227 (fig_jtest_reading.py) and the
numbers of jtest_numbers.py. Appended at the end of the plan.

Argument: the repository root.
"""
import sys
from pathlib import Path

P = Path(sys.argv[1]) / "notes/framework/framework_plan.md"

TEXT = r"""

## 87. Reading the J-test: its lines and the jitter they show, among the main page's measurements

The Generator page plays the J-test bit for bit (Section 48.3), but nothing in the program reads it: the user looks at
the converter's analog output in the main page's spectrum, finds the lines of Table 99 by eye, and turns a sideband into
a jitter with Eq. (188) by hand. A reading would mark the lines the J-test must produce, measure each against the level
Eq. (187) gives it, say which lines stand above or below the input's floor, and turn what stands above the expected
level into a jitter. This section sets out what such a reading needs to know (Section 87.1), what the spectrum can
resolve, which turns out to be set by the input's noise rather than by the window (Section 87.2), how each line becomes
a jitter (Section 87.3), where the reading belongs (Section 87.4), and the choices left to the user (Section 87.5).
Nothing is built. The numbers come from `scripts_archive/jtest_reading/jtest_numbers.py` and the figures from
`scripts_archive/fig_jtest_reading.py`.

### 87.1 What the reading has to know about the stimulus

The J-test tests a converter only when its words arrive unchanged, so the reading must first know whether they did. The
gateway's state already holds everything needed:

- **That a J-test plays, and which.** A source of kind arbitrary table whose preset is `jtest16` or `jtest24`, on which
  outputs, at what level. Its words are exact only at a level of 0 dB, with normalisation off (which the gateway
  enforces for these presets), with no filter on the source (Section 31's filters change every word), and with no other
  source on the same outputs, since the output carries the sum.
- **That the output passes them unchanged.** The state's output carries `share_mode` and `format`: the words reach the
  converter bit for bit only in exclusive mode at the preset's word length or longer (16 bits for `jtest16`, 24 or 32
  for `jtest24`), and only with the output's level limit at 0 dBFS (Section 48.3; the default since Table 18's
  decision). A shared output passes the mixer, whose volume and format conversion change the words.
- **At what rate.** The lines lie at $f_s/4$ and at the odd multiples $k f_s/192$ of the output's rate $f_s$. The input
  measures them on its own clock. When the converter recovers its clock from the interface that also clocks the input,
  as in a loop through the interface's own digital output, the lines fall exactly where Eq. (187) puts them; when the
  converter or the input runs on a clock of its own, they move by the clocks' difference (a few parts per million,
  under a bin at the lengths of Table 201), so the reading searches a few bins about each expected frequency.

None of these is a reason to refuse the reading: a J-test played through a shared output still shows the converter's
lines, only not Dunn's. The reading says which conditions fail (Section 87.5, decision 7).

### 87.2 What the spectrum can resolve: the input's floor, not the window, sets the limit

A J-test line is visible when it stands above the floor of its bin and above the tone's leakage at its frequency. The
lines nearest the tone, at $f_s/4 \mp f_s/192$, are the hardest: they are the weakest of the lines in the window that
Stereophile reads (Table 200), and they lie closest to the tone.

**The floor per bin.** An input whose noise is white over a band $B$ with a dynamic range $D$ (dB below a full-scale
sine in that band) has the noise density $N_0 = -D - 10\log_{10}(B/1\,\mathrm{Hz})$ dBFS/Hz, and a bin of an $N$-point
spectrum with a window of normalised noise bandwidth $\nu$ (bins) holds

$$
F = N_0 + 10\log_{10}\!\left(\frac{\nu f_s}{N}\right) = -D - 10\log_{10}B + 10\log_{10}\frac{\nu f_s}{N}\ \ \mathrm{dBFS}.
\tag{323}
$$

For a converter of $D = 120$ dB over $B = 20$ kHz, $N_0 = -120 - 43.01 = -163.01$ dBFS/Hz; with the 7-term
Blackman-Harris window ($\nu = 2.6319$, Table 123) at 48 kHz and $N = 65\,536$, $\nu f_s/N = 2.6319 \times
48\,000/65\,536 = 1.928$ Hz and $F = -163.01 + 2.85 = -160.16$ dBFS. $D$ is a case here, not a measured device: the
input's own floor is what the main page's spectrum shows, and the reading takes it from there (Section 87.3). HFT144D,
the default window, has $\nu = 4.5386$ and so a floor $10\log_{10}(4.5386/2.6319) = 2.37$ dB higher. Averaging more
frames narrows the floor's spread about its mean but does not lower the mean.

*Table 200. The J-test's lines relative to the tone at $f_s/4$ (Eq. 187 less the tone's $-3.01$ dBFS), dBc. Lines
$k = 35$ to $61$ lie within $\pm 13 f_s/192$ of the tone, $\pm 3.25$ kHz at 48 kHz, the band Stereophile reads (Section
48.3, [J4]).*

| $k$ | Frequency | 16 bit (dBc) | 24 bit (dBc) |
|---|---|---|---|
| 1 | $f_s/192$ | $-91.22$ | $-139.39$ |
| 3 | $3 f_s/192$ | $-100.76$ | $-148.92$ |
| 35 | $f_s/4 - 13 f_s/192$ | $-121.62$ | $-169.79$ |
| 41 | $f_s/4 - 7 f_s/192$ | $-122.82$ | $-170.98$ |
| 45 | $f_s/4 - 3 f_s/192$ | $-123.49$ | $-171.65$ |
| 47 | $f_s/4 - f_s/192$ | $-123.79$ | $-171.95$ |
| 49 | $f_s/4 + f_s/192$ | $-124.07$ | $-172.24$ |
| 51 | $f_s/4 + 3 f_s/192$ | $-124.34$ | $-172.50$ |
| 55 | $f_s/4 + 7 f_s/192$ | $-124.82$ | $-172.99$ |
| 61 | $f_s/4 + 13 f_s/192$ | $-125.43$ | $-173.60$ |

**The 16-bit J-test reads; the 24-bit one shows only what stands above the floor.** At $D = 120$ dB, 48 kHz and the
7-term window, the 16-bit lines $k = 47$ and $49$ ($-126.80$ and $-127.08$ dBFS, Table 99) stand 33.4 and 33.1 dB above
the floor at 65 536 points and 39.4 and 39.1 dB at 262 144; the 24-bit lines ($-174.96$ and $-175.25$ dBFS) lie 14.8
and 15.1 dB below it at 65 536 points and 8.8 and 9.1 dB below it at 262 144, the program's longest spectrum (`interfaces.md`,
Section 8.7). To reach them the floor would have to fall to about $-178$ dBFS, an equivalent noise bandwidth of
$10^{(-178 + 163.01)/10} = 0.032$ Hz, or $N = 2.6319 \times 48\,000/0.032 \approx 4 \times 10^6$ points. So the 24-bit
J-test's own lines stay hidden on a converter of 120 dB, and what it shows is any sideband that rises above the floor:
which is how a reading must treat a line below its floor (Section 87.3).

**The jitter at the floor.** A sideband just at the floor, $R = F - L_{f_s/4}$ dBc, is by Eq. (188) the jitter

$$
J_F = \frac{4 \times 10^{R/20}}{\omega_i}, \qquad \omega_i = 2\pi \frac{f_s}{4},
\tag{324}
$$

which is the smallest jitter at that offset the reading can see. At $D = 120$ dB, 48 kHz, the 7-term window and
65 536 points, $R = -160.16 + 3.01 = -157.15$ dBc and $J_F = 4 \times 1.388 \times 10^{-8}/(2\pi \times 12\,000) =
0.74$ ps; Table 201 gives the other cases.

*Table 201. The floor per bin (Eq. 323) and the jitter at the floor (Eq. 324) for a converter of dynamic range $D$
over 20 kHz, 7-term Blackman-Harris window ($\nu = 2.6319$); HFT144D's floor is 2.37 dB higher and its jitter at the
floor 1.31 times larger.*

| $D$ | $f_s$ | $N$ | $\nu f_s/N$ (Hz) | Floor $F$ (dBFS) | $J_F$ (ps peak to peak) |
|---|---|---|---|---|---|
| 110 dB | 44.1 kHz | 65 536 | 1.771 | $-150.53$ | 2.43 |
| 110 dB | 48 kHz | 65 536 | 1.928 | $-150.16$ | 2.33 |
| 110 dB | 48 kHz | 262 144 | 0.482 | $-156.18$ | 1.17 |
| 120 dB | 44.1 kHz | 65 536 | 1.771 | $-160.53$ | 0.77 |
| 120 dB | 48 kHz | 65 536 | 1.928 | $-160.16$ | 0.74 |
| 120 dB | 48 kHz | 262 144 | 0.482 | $-166.18$ | 0.37 |

**The window's leakage is below the lines at 65 536 points.** The tone's own skirt at the nearest line, $N/192$ bins
away, computed from the engine's coefficients (Table 123) by the window's transform, is in Table 202. HFT144D at 16 384
points leaves $-177.7$ dB there, only 5.8 and 5.5 dB below the 24-bit lines $k = 47$ and $49$; at 65 536 points both windows are
more than 20 dB below them. The window matters far less than the floor, but a reading should ask for 65 536 points or
more (Section 87.5, decision 5).

*Table 202. The tone's leakage at the nearest J-test line ($f_s/4 \pm f_s/192$, $N/192$ bins away), relative to the
tone, from the transform of the window as the engine builds it.*

| Window | 16 384 points (85.3 bins) | 65 536 points (341.3 bins) |
|---|---|---|
| 7-term Blackman-Harris | $-184.3$ dB | $-195.2$ dB |
| HFT144D | $-177.7$ dB | $-213.5$ dB |

### 87.3 The reading: each line against its expected level, and the jitter it allows

For each line $j$ of the set (Section 87.5, decision 2) the reading measures its level $M_j$ as the gateway measures
the intermodulation products (Section 18 of the contract; `meas_intermod`): the power in the window's main lobe about
the line, divided by the window's noise bandwidth in bins, taken relative to the tone's, so that the converter's gain
cancels. Its expected level $E_j$ is Table 200's for the preset's word length. Its floor $F_j$ is the median of the bins
between it and its neighbours, outside both main lobes, relative to the tone.

A sideband $S_j$ of the converter's jitter at that frequency adds to the J-test's own line as a vector, with a phase the
spectrum does not give, so the measured magnitude bounds it from both sides. With $M_j$ and $E_j$ as amplitude ratios to
the tone,

$$
\lvert M_j - E_j \rvert \le S_j \le M_j + E_j, \qquad
J_j \in \left[\frac{4\,\lvert M_j - E_j \rvert}{\omega_i},\ \frac{4\,(M_j + E_j)}{\omega_i}\right],
\tag{325}
$$

the second from Eq. (188) with $\omega_i = 2\pi f_s/4$. A line within the floor ($M_j \le F_j$ plus a margin) is
reported as "within the floor", with $S_j \le F_j + E_j$ and Eq. (324)'s bound. A line well above its expected level
is a jitter of at least $J_j$'s lower end at that offset; a line at its expected level says only that any jitter there
is below the upper end. The reading lists, for each line: its frequency, $E_j$, $M_j$, $F_j$, and the range of $J_j$,
and marks the expected lines on the spectrum.

### 87.4 Where the reading belongs

Three places were weighed (Table 203).

*Table 203. Where the J-test reading could go.*

| Design | How | Consequence | Verdict |
|---|---|---|---|
| Among the main page's measurements | The gateway reads the lines from the input spectrum's bins, as it reads the intermodulation products, and the Measurements panel lists them, with markers on the spectrum; the conditions of Section 87.1 come from the state | The spectrum's length, window and averaging serve the reading as they serve every other measurement; the gateway already has the full-resolution bins and the main-lobe and noise-bandwidth arithmetic (`measure.cpp`); one panel the user already reads | Good (Figure 225) |
| On the Meters page, with the engine's demodulators | One demodulator per line, referenced to $k f_s/192$, measures each line coherently in a narrow band | A narrower band than any FFT the program makes, so a lower floor; but at most eight demodulators, so fourteen lines need stepping, the lines are coherent only when the converter runs on the interface's own clock, and the engine and gateway need new work | Limited (Figure 226) |
| A page of its own, or the Generator page | A J-test page with its own spectrum display, or the reading beside the J-test preset on the Generator page | A page of its own repeats the spectrum's settings and averaging and makes the user switch pages; the Generator page's preview shows the output as sent, not the converter's analog output | Bad (Figure 227) |

![Figure 225](figures/framework_jtest_measurements.png)

*Figure 225. The J-test reading among the main page's measurements: the preset's words leave through an exclusive
output at their word length, the converter turns them into its analog output, the input's spectrum is averaged with a
long FFT and a low-sidelobe window, and the gateway reads each line against its expected level, its floor and the
jitter it allows, with the conditions of the stimulus from the state; the main page lists the lines in its Measurements
table and marks them on the spectrum.*

![Figure 226](figures/framework_jtest_meters.png)

*Figure 226. The J-test lines measured by the engine's demodulators: one demodulator per line, at most eight at a
time, which the gateway steps through and the Meters page lists; the lines are coherent only when the converter follows
the interface's clock.*

![Figure 227](figures/framework_jtest_page.png)

*Figure 227. A page of its own or the Generator page: the J-test page repeats the spectrum's FFT settings and averaging
and makes the user switch pages, and the Generator page's preview shows the output as sent, not as the converter turns
it into sound.*

### 87.5 Choices left to the user

*Table 204. The choices the reading leaves open, each with its cases and their consequences.*

| Decision | Cases | Consequence |
|---|---|---|
| 1. Where | Among the main page's measurements; on the Meters page with demodulators; a page of its own | Section 87.4 |
| 2. Which lines | The lines within $\pm 13 f_s/192$ of the tone ($k = 35$ to $61$) and $k = 1$ and $3$; every odd $k$ below $f_s/2$ | Stereophile's band and the LSB square wave's fundamental, 16 lines; or 48 lines, most of them far from the tone, where jitter sidebands of a 12 kHz tone are small |
| 3. When it runs | Whenever a J-test preset plays on an output; when the user chooses "J-test" in the Measurements panel | Automatic, but on every input then; or one more choice for the user, on the input the user names |
| 4. The jitter shown | The range of Eq. (325) per line; its upper end only; a single figure, the largest lower end over the lines | Honest about the vector sum; shorter; one number that hides which line |
| 5. The spectrum's setup | A "set for the J-test" action (65 536 points or more, the 7-term window, a linear average); advice in the reading only | One click, which changes the spectrum the user had; nothing changed behind the user's back |
| 6. Sidebands unrelated to the J-test | Also the largest sideband within the band at any other offset, as a jitter by Eq. (188); the J-test's lines only | Shows a converter's other jitter (mains, its PLL); keeps the reading to what the J-test provokes |
| 7. A stimulus that is not exact | Read and warn (shared output, short word length, level not 0 dB, a filter, another source, a limit below 0 dBFS); refuse to read | The lines of what did arrive, labelled; no reading until the conditions hold |
"""

s = P.read_text(encoding="utf-8")
nl = "\r\n" if "\r\n" in s else "\n"
if "## 87." in s:
    sys.exit("Section 87 is already there")
s = s.rstrip("\r\n") + TEXT.replace("\n", nl).rstrip("\r\n") + nl
P.write_text(s, encoding="utf-8", newline="")
print("appended Section 87")
