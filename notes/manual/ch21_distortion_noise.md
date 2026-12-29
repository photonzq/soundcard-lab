# Distortion and noise {#sec:distortion}

A device that added nothing would return a tone as the same tone. What else comes back, harmonics, the products of two
tones, hum and noise, is what this chapter measures. The main page's Measurements panel reads these figures from the
input spectrum of [@sec:spectrum], with the controls that [@sec:main-page] describes; the Meters page and the
frequency-response page's stepped sine fit the harmonics of a known tone instead; and the Sweeps page steps the level or
the frequency and reads each step. This chapter defines each figure, derives what the program computes and the floor
below which it cannot read, and ends with the J-test's reading of jitter.

## The figures of one tone {#sec:distortion-figures}

A tone at $f_0$ through a device returns as

$$
y(t) = A_1 \cos(2\pi f_0 t + \varphi_1) + \sum_{k=2}^{K} A_k \cos(2\pi k f_0 t + \varphi_k) + n(t) ,
$$ {#eq:dist-model}

with $A_1$ the fundamental's amplitude, $A_k$ that of harmonic $k$ up to the highest harmonic counted, $K$, and $n(t)$
the noise and every other component. The total harmonic distortion relative to the fundamental is

$$
\mathrm{THD} = \frac{\sqrt{\sum_{k=2}^{K} A_k^2}}{A_1}
$$ {#eq:dist-thd}

[@ieee1241, §8.8.1, p. 51]. Relative to the total instead, $\mathrm{THD}/\sqrt{1 + \mathrm{THD}^2}$, it reads lower by
a factor of 0.99995 at 1 % and 0.995 at 10 %, so that the two forms differ only for a device near clipping; the program
gives the form relative to the fundamental everywhere. THD+N replaces the harmonics by everything except the
fundamental in a band from $f_\mathrm{lo}$ to $f_\mathrm{hi}$,

$$
\mathrm{THD{+}N} = \sqrt{\frac{P_\mathrm{band} - P_1}{P_1}} , \qquad
\mathrm{SINAD} = -20\log_{10}\mathrm{THD{+}N}\ \mathrm{dB} ,
$$ {#eq:dist-thdn}

with $P_\mathrm{band}$ the power in the band and $P_1 = A_1^2/2$ the fundamental's [@ieee1241, §9.2, pp. 65–66;
@kester_mt003, p. 3]. The signal-to-noise ratio leaves the harmonics out of the noise as well
[@kester_mt003, pp. 5–6; @metzler2005, p. 116].

The yardstick for all of these is an ideal converter. With $B$ bits over a full scale of $\pm V_\mathrm{FS}$, the step
is $q = 2V_\mathrm{FS}/2^B$, the quantisation noise $q^2/12 = V_\mathrm{FS}^2/(3 \cdot 2^{2B})$ and a full-scale sine's
power $V_\mathrm{FS}^2/2$, so that

$$
\mathrm{SNR}_\mathrm{ideal} = 10\log_{10}\frac{V_\mathrm{FS}^2/2}{q^2/12} = 10\log_{10}\left(\tfrac{3}{2}\,2^{2B}\right)
= 6.02\,B + 1.76\ \mathrm{dB} :
$$ {#eq:dist-snr-ideal}

$6.0206 \times 16 + 1.761 = 98.09$ dB at 16 bits and $6.0206 \times 24 + 1.761 = 146.26$ dB at 24 bits. The effective
number of bits inverts it,

$$
\mathrm{ENOB} = \frac{\mathrm{SINAD} - 1.76\ \mathrm{dB}}{6.02\ \mathrm{dB}}
$$ {#eq:dist-enob}

[@kester_mt003, Eq. 1, p. 5]: a SINAD of 110 dB gives $(110 - 1.76)/6.02 = 18.0$ bits.

### What the Measurements panel computes {#sec:distortion-measured}

The panel takes every figure from each channel's spectrum as the gateway receives it, the one-sided power $P_k$ in FS²
of bin $k$ ([@eq:spec-power]), with the spectrum's window, length and averaging. A line's power is the sum over its
main lobe divided by the window's noise bandwidth in bins, $\nu$, the NENBW of [@eq:spec-nenbw]:

$$
P_\mathrm{line} = \frac{1}{\nu} \sum_{\lvert k - k_\mathrm{c}\rvert \le h} P_k ,
$$ {#eq:dist-lobe}

with $k_\mathrm{c}$ the line's bin and $h$ the main lobe's half width, its first zero in bins ([@tbl:spec-windows]: 7
for HFT144D). A sine's shares of power over all the bins sum to $\nu$ times its power ([@sec:spectrum-band-power]), and
for a window whose sidelobes lie far below the line its lobe holds all of them, so that [@eq:dist-lobe] reads a sine's
power wherever the sine lies between two bins, without the scalloping loss of [@sec:spectrum-window-table]. The band
runs from bin $k_\mathrm{lo}$ to bin $k_\mathrm{hi}$,

$$
k_\mathrm{lo} = \max\left(h + 1, \left\lceil \frac{f_\mathrm{lo}}{\Delta f} \right\rceil\right) , \qquad
k_\mathrm{hi} = \min\left(\frac{N}{2}, \left\lfloor \frac{\min(f_\mathrm{hi}, f_s/2)}{\Delta f} \right\rfloor\right) ,
$$ {#eq:dist-band}

which leaves out the lobe at 0 Hz, the segment's offset spread by the window; the figures need at least $2h + 2$ bins
in the band. **Band from (Hz)** and **Band to (Hz)** default to 20 Hz and 20 kHz, and **Harmonics** to 9, the second
to the tenth harmonic, the count that IEEE 1241 takes [@ieee1241, §8.8.1, p. 52]. At 48 kHz and the main page's 8192
points the bins lie 5.859375 Hz apart, and the band runs from bin $\max(8, \lceil 20/5.859375\rceil) = 8$, at
46.875 Hz, to bin $\lfloor 20\,000/5.859375 \rfloor = 3413$, at 19 998.05 Hz: 3406 bins. A band that starts lower
needs a longer FFT.

From these the panel computes the following rows.

- **Fundamental.** The largest bin in the band, $k_1$; its power $P_1$ from [@eq:dist-lobe], its level
  $10\log_{10}(2P_1)$ dBFS, and its frequency $f_1$, the power-weighted centre of its lobe.
- **Harmonic 2** to **Harmonic $H + 1$**, with $H$ the count. Each is the lobe at the bin nearest $n f_1$, clipped to
  the band, given as $10\log_{10}(P_n/P_1)$ dBc. The harmonics stop at the band's top, and a harmonic whose lobe
  overlaps one already counted is left out.
- **THD**, **THD+N** and **SINAD.** $\mathrm{THD} = \sqrt{\sum_n P_n/P_1}$, and THD+N and SINAD from [@eq:dist-thdn]
  with $P_\mathrm{band} = \nu^{-1}\sum_{k_\mathrm{lo}}^{k_\mathrm{hi}} P_k$; THD and THD+N in % and in dB.
- **SNR**, **Noise in band** and **Noise density**, from the noise below.
- **ENOB, full scale**, below.

For the noise, the bins within $2h$ of the fundamental and of each harmonic counted are left out, and the mean of the
$n_\mathrm{free}$ bins left is taken over the band's $n_\mathrm{band}$ bins:

$$
P_N = \frac{n_\mathrm{band}}{n_\mathrm{free}} \cdot \frac{1}{\nu} \sum_\mathrm{free} P_k .
$$ {#eq:dist-noise}

This takes the floor as flat between the lines; harmonics beyond the count, hum and spurs stay in it. SNR is
$10\log_{10}(P_1/P_N)$, Noise in band $10\log_{10}(2P_N)$ dBFS, and Noise density
$10\log_{10}\left(2P_N/(n_\mathrm{band}\,\Delta f)\right)$ dBFS/√Hz, a full-scale sine's power in 1 Hz being 0 dB
([@sec:spectrum-density]). ENOB is referred to full scale,

$$
\mathrm{ENOB} = \frac{\mathrm{SINAD_{FS}} - 1.76}{6.02} , \qquad
\mathrm{SINAD_{FS}} = 10\log_{10}\frac{0.5}{P_\mathrm{band} - P_1} ,
$$ {#eq:dist-enob-fs}

which is [@eq:dist-enob] for a full-scale tone [@ieee1241, §9.4.2, Eq. 71, p. 67; @kester_mt003, Eq. 2, p. 6] and does
not fall when the tone lies below full scale. A band narrower than $f_s/2$ leaves out part of a converter's white noise
and so reads higher than a measurement over all of 0 to $f_s/2$, by $10\log_{10}(f_s/(2W))$ dB for a band $W$ wide:
$10\log_{10}(48\,000/39\,960) = 0.8$ dB, or 0.13 bits, for 20 Hz to 20 kHz at 48 kHz.

**Noise, A-weighted** and **SNR, A-weighted** weight each bin's power by the A-weighting's power gain, 0 dB at 1 kHz,

$$
W_A(f) = \left(\frac{R_A(f)}{R_A(1000\ \mathrm{Hz})}\right)^2 , \qquad
R_A(f) = \frac{f_4^2 f^4}{(f^2 + f_1^2)\sqrt{(f^2 + f_2^2)(f^2 + f_3^2)}\,(f^2 + f_4^2)} ,
$$ {#eq:dist-a-weight}

with $f_1 = 20.598997$ Hz, $f_2 = 107.65265$ Hz, $f_3 = 737.86223$ Hz and $f_4 = 12\,194.217$ Hz, the frequencies of
IEC 61672-1's A-weighting [@iec61672, Annex E] to eight figures. The weighted noise scales the free bins to the band by
the weighting's share rather than by their count,

$$
P_{N,A} = \frac{1}{\nu}\sum_\mathrm{free} P_k W_A(f_k) \cdot
\frac{\sum_\mathrm{band} W_A(f_k)}{\sum_\mathrm{free} W_A(f_k)} ,
$$ {#eq:dist-noise-a}

since scaling by the count read 0.12 dB low for a 1 kHz tone in white noise; the weighted SNR weights the fundamental
too, $10\log_{10}\left(P_1 W_A(f_1)/P_{N,A}\right)$. White noise reads 2.05 dB lower A-weighted than flat over 20 Hz to
20 kHz: the weighting's noise bandwidth is 12 467 Hz, and $10\log_{10}(12\,467/19\,980) = -2.05$ dB.

**Dynamic range, tone at −60 dBFS (AES17)** is the THD+N of a tone at −60 dBFS referred to full scale
[@metzler2005, pp. 137–138],

$$
\mathrm{DR} = 10\log_{10}\frac{0.5}{P_\mathrm{band} - P_1} ,
$$ {#eq:dist-dr}

the $\mathrm{SINAD_{FS}}$ of [@eq:dist-enob-fs], which takes the tone's level as measured rather than as a nominal
60 dB. The panel shows it, with **Dynamic range, A-weighted** from the weighted powers, while the fundamental lies from
−61 to −59 dBFS.

With two or more input channels, **Crosstalk** takes the channel $c^*$ with the strongest line in the band, at that
line's bin $k^*$, and gives each other channel's lobe power there relative to the line,

$$
X_c = 10\log_{10}\frac{P_c(k^*)}{P_{c^*}(k^*)}\ \mathrm{dB} ,
$$ {#eq:dist-crosstalk}

where it lies 20 dB or more below the line, so that a second driven channel is not taken for crosstalk. One spectrum
reads one direction; driving each channel in turn gives both.

The window matters for every figure that sums bins near a strong tone. A check with a 997 Hz tone of 0.5 FS, harmonics
of 0.005 and 0.0005 FS and white noise of $10^{-4}$ FS rms, over 4 s at 16 384 points, read THD 1.00497 % against
1.00499 % expected and THD+N 1.00533 % against 1.00532 %, with the noise within 0.02 dB through the 7-term
Blackman–Harris window. Through SciPy's flat top the noise read 0.48 dB high, and still 0.33 dB high with a guard of
20 bins, because that window's stepped ends leave far sidelobes about 104 dB below the tone
([@sec:spectrum-end-step]); the 4-term Blackman–Harris window needed the guard of $h$ bins to come within 0.02 dB.
Noise, SNR and THD+N near a strong tone therefore want HFT144D, the default, or the 7-term window. With the latest FFT
frame alone the noise scatters from frame to frame as one segment's bins do ([@sec:spectrum-averaging]); an average
steadies it.

### Why THD reads lower than THD+N {#sec:distortion-thd-floor}

THD sums the harmonics' lobes and THD+N the whole band, so that white noise in the band enters THD only through the bins
of the harmonics' lobes. With $n_h$ harmonics of $2h + 1$ bins each and $N_b$ bins in the band, THD's share of the noise
lies

$$
\Delta = 10\log_{10}\frac{n_h\,(2h + 1)}{N_b}\ \mathrm{dB}
$$ {#eq:dist-thd-floor}

below THD+N's. At the main page's defaults, nine harmonics through HFT144D ($2h + 1 = 15$) in 3406 bins,
$\Delta = 10\log_{10}(9 \times 15/3406) = 10\log_{10} 0.0396 = -14.0$ dB; on a block of 0.5 s at 48 kHz, with 2 Hz
bins and 9991 of them in the band, the 7-term window gives $10\log_{10}(135/9991) = -18.7$ dB. Below the level where
THD+N's noise meets the harmonics, THD reads the noise in the harmonics' bins rather than the device;
[@fig:dist-levels] shows both curves.

### The floor the analysis sets {#sec:distortion-analysis-floor}

A pure tone reads a THD+N of its own when the window leaks part of it out of the lobe that the measurement takes as the
fundamental. On a bin centre nothing leaks through any window. A tone from another clock, an external generator or a
second interface, drifts off the centre by

$$
\delta = \frac{\epsilon f_0 N}{f_s}\ \mathrm{bins} ,
$$ {#eq:dist-clock-offset}

with $\epsilon$ the clocks' fractional difference: 100 ppm at 1 kHz with 65 536 points at 48 kHz gives
$\delta = 10^{-4} \times 1000 \times 65\,536/48\,000 = 0.137$ bins. [@fig:dist-floor] and [@tbl:dist-floor] give the
floor that this sets through each window, beside the floors of the number formats and of ideal converters.

| Case | Lobe taken (bins) | On a bin centre | 0.137 bins off | 0.5 bins off |
|---|---|---|---|---|
| Rectangular | ±1 | below $-250$ dB | $-16.3$ dB | $-7.7$ dB |
| Hann | ±2 | below $-250$ dB | $-42.8$ dB | $-33.0$ dB |
| Blackman-Harris 4 terms | ±4 | below $-250$ dB | $-94.4$ dB | $-86.5$ dB |
| Flat top SciPy | ±5 | below $-250$ dB | $-87.3$ dB | $-79.7$ dB |
| Blackman-Harris 7 terms | ±7 | below $-250$ dB | $-169.1$ dB | $-161.5$ dB |
| Flat top HFT144D (the default) | ±7 | below $-250$ dB | $-143.6$ dB | $-136.2$ dB |
| Samples rounded to 32-bit floats, transform in double | ±1 | $-154.5$ dB | | |
| Samples and transform in 32-bit floats | ±1 | $-136.7$ dB | | |
| Ideal 24-bit converter ([@eq:dist-snr-ideal]) | | $-146.3$ dB | | |
| Ideal 16-bit converter ([@eq:dist-snr-ideal]) | | $-98.1$ dB | | |

: The THD+N that the analysis alone sets for a pure full-scale tone near 1 kHz ($f_s$ = 48 kHz, $N$ = 65 536, band 20 Hz
to 20 kHz), with the window's main lobe taken as the fundamental, at three distances from a bin
centre. {#tbl:dist-floor}

The program's own tone, locked to a bin ([@sec:spectrum-coherent]), therefore sets no floor through any window. A tone
from another clock is read deepest through the 7-term Blackman–Harris window, 23 dB below an ideal 24-bit converter at
100 ppm; through the default HFT144D it reads −143.6 dB there, close to that converter's −146.3 dB, which matters only
for the best converters. The engine's samples are 32-bit floats, so that a full-scale tone carries a floor of
−154.5 dB however it is analysed; the spectrum itself computes in double precision.

![The THD+N floor that the analysis sets for a pure full-scale tone near 1 kHz ($f_s$ = 48 kHz, $N$ = 65 536, band
20 Hz to 20 kHz), against the tone's distance from a bin centre, through five windows, each with its main lobe taken as
the fundamental: ±1 bin for the rectangular window, 2 for Hann, 4 and 7 for the 4- and 7-term Blackman–Harris windows,
5 for SciPy's flat top. The shaded band marks the distance that 100 ppm gives at 1 kHz ([@eq:dist-clock-offset]); the
dashed and dotted lines are ideal 16- and 24-bit converters ([@eq:dist-snr-ideal]). HFT144D, not drawn, lies at
$-143.6$ dB at that distance ([@tbl:dist-floor]).](../framework/figures/framework_leakage_floor.png){#fig:dist-floor
width=80%}

## Intermodulation and multitone signals {#sec:distortion-imd}

Harmonics show a nonlinearity only where they fall within the band. Two tones show it at their sums and differences
too, which lie in the band even when the harmonics of a high tone do not, and several tones load a device more as music
does. [@tbl:dist-imd] lists the methods that the panel reads, and [@fig:dist-imd] shows the products of three of them.

| Method | Tones | Products read | Figure |
|---|---|---|---|
| SMPTE | 60 Hz and 7 kHz, 4:1 | $f_2 \pm f_1$, $f_2 \pm 2f_1$ | Root-sum-square of the sidebands over the upper tone [@metzler2005, pp. 36–38; @schiffner2014, §5.3, p. 18] |
| DIN | 250 Hz and 8 kHz, or 70 Hz and 7 kHz, 4:1 | As SMPTE | As SMPTE [@metzler2005, pp. 36–38] |
| AES17 modulation distortion | 41 Hz and 7993 Hz, 4:1 | As SMPTE | As SMPTE [@schiffner2014, p. 18; @fadgi2016, p. 21] |
| CCIF twin tone | 19 and 20 kHz, or 13 and 14 kHz, 1:1 | $d_2$ at $f_2 - f_1$; $d_3$ at $2f_1 - f_2$ and $2f_2 - f_1$ | $d_2$ over the sum of the tones' amplitudes; $d_3$ adds the two third-order products [@metzler2005, pp. 38–40; @mateljan_arta, §2.8.1, p. 49] |
| AES17 difference-frequency distortion | 18 and 20 kHz, 1:1 | 2 kHz; 16 and 22 kHz | As CCIF [@fadgi2016, p. 22] |
| DIM 30, DIM 100 | A 3.15 kHz square through one pole at 30 or 100 kHz, and a 15 kHz sine at a quarter of its amplitude | Nine products from 0.75 to 13.35 kHz | Root-sum-square of the nine over the sine [@schiffner2014, §5.5, pp. 20–21] |
| Multitone TD+N | Three tones or more | Everything in the band outside the tones' lobes | Root of that power over the tones' [@metzler2005, pp. 74–75] |

: The intermodulation methods that the Measurements panel reads, with the figure each gives and its sources. The panel
gives AES17's difference-frequency pair the CCIF figure; AES17's own form, each product measured over 500 Hz and
referred to the first tone, is not computed. {#tbl:dist-imd}

![The tones and the products that three methods read, for tones on bin centres through
$y = x + 10^{-3}x^2 + 10^{-3}x^3$: (a) SMPTE around its upper tone, the 60 Hz tone lying off the left edge; (b) the
CCIF twin tone; (c) DIM 30 at 96 kHz. The nonlinearity acts on a signal oversampled four times, so that no product
above half the rate folds back.](../framework/figures/framework_imd_methods.png){#fig:dist-imd width=80%}

**Two tones.** The panel takes the largest bin in the band as the first tone. It hides that tone's lobe with a guard,
$2h$ bins on either side, and the lobes of its harmonics 2 to 5, and takes the largest bin left as the second tone,
which must lie within 20 dB of the first, or the panel gives no intermodulation; the band needs $4h + 4$ bins. The rows
**Tone 1** and **Tone 2** give the two tones, at their lobes' power-weighted centres $f_a < f_b$ with the powers $P_a$
and $P_b$, and **IMD method** the method that their ratio selects, as ARTA selects it
[@mateljan_arta, §2.8.1, p. 50]. Above a ratio of 7 the modulation method reads the sidebands of the upper tone,

$$
\mathrm{IMD} = \sqrt{\frac{P(f_b - f_a) + P(f_b + f_a) + P(f_b - 2f_a) + P(f_b + 2f_a)}{P_b}} ,
$$ {#eq:dist-imd-mod}

with **Second order, d2** and **Third order, d3** the same over each pair, and each product in dBc against $P_b$, as
Rohde & Schwarz describe it [@schiffner2014, §5.3, p. 18]. Below a ratio of 2 the difference method reads, with the
amplitudes $A = \sqrt{2P}$,

$$
d_2 = \frac{A(f_b - f_a)}{A_a + A_b} , \qquad d_3 = \frac{A(2f_a - f_b) + A(2f_b - f_a)}{A_a + A_b} ,
$$ {#eq:dist-imd-dfd}

and IMD as the root-sum-square of the three products over $\sqrt{P_a + P_b}$, each product in dBc against
$P_a + P_b$, as ARTA gives its DFD2 and DFD3 after IEC 60268-3 [@mateljan_arta, §2.8.1, p. 49]. In between, the power
method reads the products of orders 2 and 3, at $f_b \pm f_a$, $\lvert 2f_a - f_b\rvert$, $2f_a + f_b$ and
$2f_b \pm f_a$,

$$
\mathrm{IMD} = \sqrt{\frac{\sum P_\mathrm{products}}{P_a + P_b}} ,
$$ {#eq:dist-imd-power}

without $d_2$ and $d_3$. ARTA divides by the total power including the products [@mateljan_arta, §2.8.1, p. 48];
dividing by $P_a + P_b$ alone reads higher by $\sqrt{1 + P_\mathrm{products}/(P_a + P_b)}$, less than 0.05 dB while the
products stay below −20 dB, since $20\log_{10}\sqrt{1.01} = 0.043$ dB.

A product whose lobe leaves the band, or whose centre lies within $2h$ bins of a tone's, is left out and listed without
a value. The sources differ on how the two sidebands of one order add: ARTA and analog demodulators add their
amplitudes, while REW, Multi-Instrument and Rohde & Schwarz add their powers, as the program does; for two equal
sidebands the amplitude sum reads 3 dB higher. Through $y = x + 10^{-3}x^2 + 10^{-3}x^3$ the panel reads SMPTE, DIN and
CCIF within $10^{-11}$ % of the products' analytic values, $10^{-3}A_1A_2$ at $f_2 \pm f_1$ and
$\tfrac34 10^{-3}A_1^2A_2$ at $f_2 \pm 2f_1$.

**The band's top.** A tone or a product whose lobe crosses the band's top is not read. With the default band of 20 Hz
to 20 kHz the CCIF pair of 19 and 20 kHz, AES17's difference-frequency pair and the three-tone signals therefore read
nothing, since their top tone lies at or just below 20 kHz ([@tbl:dist-signals]): at 65 536 points and 48 kHz the
CCIF pair's 20 000.24 Hz is bin 27 307, above the band's last bin, 27 306, and at 8192 points its lobe of ±7 bins
crosses the last bin, 3413. Klingelnberg's top tone, 19 997.31 Hz, lies within the band, but its lobe crosses the top
as well. For these signals, set **Band to (Hz)** above the highest tone and the products that matter, for example to
half the rate at 48 kHz and above; the THD+N and the noise then count the wider band too.

**DIM.** A 3.15 kHz square wave band-limited by one pole at 30 kHz (DIM 30) or 100 kHz (DIM 100), with a 15 kHz sine
at a quarter of its amplitude, 12 dB below it, tests a device with fast edges [@schiffner2014, §5.5, pp. 20–21]. The
panel looks for it before it looks for two tones, and reads it when the following hold; apart from the signal itself,
these tests are the program's own choices.

- The band holds 3150 Hz less $h$ bins and 15 kHz plus $h$ bins, and a lobe, $(2h + 1)\,\Delta f$, is narrower than
  750 Hz, so that the sine and the square's fifth harmonic, 15.75 kHz, are told apart.
- One peak lies within 100 Hz of 3.15 kHz and one within 300 Hz of 15 kHz, each at least 20 dB above the band's median
  bin, their centres within 30 Hz and 80 Hz, or two bins, of those frequencies; and the 3.15 kHz peak lies within 6 dB
  of the band's strongest bin.
- The sine lies from −28 to +3 dB of the square's fundamental. A square of peak $A$ has a fundamental of peak $4A/\pi$,
  so that a sine of $A/4$ lies $20\log_{10}(\pi/16) = -14.14$ dB below it.
- The square's third harmonic lies from −22 to −3 dB of its fundamental, and its fifth, where it is in the band, from
  −28 to −6 dB. An ideal square gives $20\log_{10}(1/3) = -9.54$ and $20\log_{10}(1/5) = -13.98$ dB; through one pole
  at 30 kHz, $\lvert H(f)\rvert = (1 + (f/30\ \mathrm{kHz})^2)^{-1/2}$, they become −9.91 and −14.99 dB.

It then reads the nine products of the square's harmonics with the sine, at the frequencies measured,

$$
\mathrm{DIM} = \sqrt{\frac{\sum_{j=1}^{9} P(f_j)}{P(f_\mathrm{sin})}} ,
$$ {#eq:dist-dim}

over $5f_q - f_\mathrm{sin}$ (0.75 kHz), $f_\mathrm{sin} - 4f_q$ (2.40 kHz), $6f_q - f_\mathrm{sin}$ (3.90 kHz),
$f_\mathrm{sin} - 3f_q$ (5.55 kHz), $7f_q - f_\mathrm{sin}$ (7.05 kHz), $f_\mathrm{sin} - 2f_q$ (8.70 kHz),
$8f_q - f_\mathrm{sin}$ (10.20 kHz), $f_\mathrm{sin} - f_q$ (11.85 kHz) and $9f_q - f_\mathrm{sin}$ (13.35 kHz), with
$f_q$ the square's frequency and $f_\mathrm{sin}$ the sine's. **DIM d2** and **DIM d3** are the same over the five
products of the square's odd harmonics and the four of its even ones, a grouping of the program's own. A product within
$2h$ bins of $f_q$, of its harmonics 2 to 5, or of the sine is left out, and while DIM is read the two-tone rows are
not. The Generator page holds both signals as built-in presets of its arbitrary waveforms, and the panel's note
suggests the 7-term Blackman–Harris window at 96 kHz for DIM 30 and at 192 kHz for DIM 100.

**Multitone.** With three tones or more, the panel takes them largest first, each with its lobe and guard hidden in
turn, up to 64. A bin counts as a tone only at 100 times the band's median bin or more, which a bin of noise in one
frame passes with the probability $e^{-100\ln 2} = 2^{-100}$, since its power is exponential with the median $\ln 2$
times its mean; the search stops at the first tone more than 12 dB below the strongest. With $P_\mathrm{tones}$ the
tones' lobe powers,

$$
\mathrm{TD{+}N} = \sqrt{\frac{\max(0, P_\mathrm{band} - P_\mathrm{tones})}{P_\mathrm{tones}}} ,
$$ {#eq:dist-tdn}

as **Multitone TD+N** in % and dB, with **Multitone tones** their count; the band needs $6h + 6$ bins. Unlike the
multitone tests of bench analysers, which leave empty bins between fifteen tones or more [@metzler2005, pp. 74–75],
this reading needs no empty bins, and three tones suffice.

**The signals the generator plays.** [@tbl:dist-signals] lists the generator's two- and three-tone signals, and
[@fig:dist-signals] draws them. Each tone is placed on a bin of the period,

$$
f_\mathrm{played} = \mathrm{round}\left(\frac{f N}{f_s}\right)\frac{f_s}{N} ,
$$ {#eq:dist-played}

so that it repeats exactly: at 48 kHz with a period of 65 536 frames the bins lie 0.732 421 875 Hz apart, and
Klingelnberg's 10 504 Hz gives $10\,504 \times 65\,536/48\,000 = 14\,341.46$, bin 14 341 and 10 503.66 Hz. No tone
moves by more than 0.37 Hz at 48 or 44.1 kHz, and the products move with the tones. With the sum's peak $A$ and the
tones' ratios $r_i$, each tone's amplitude, the sum's rms value and its crest factor are

$$
a_i = A\,\frac{r_i}{\sum_j r_j} , \qquad x_\mathrm{rms} = \sqrt{\tfrac12 \sum_i a_i^2} , \qquad
C = 20\log_{10}\frac{A}{x_\mathrm{rms}}\ \mathrm{dB} :
$$ {#eq:dist-crest}

a 4:1 pair has $x_\mathrm{rms} = A\sqrt{(0.8^2 + 0.2^2)/2} = 0.5831\,A$, a crest factor of 4.69 dB; a 1:1 pair $0.5\,A$,
6.02 dB; three equal tones $A/\sqrt 6 = 0.4082\,A$, 7.78 dB. The level field of these signals is the peak of the sum,
so that 0 dBFS never clips; the sum's rms read as a sine's would clip by 1.68, 3.01 and 4.77 dB, and the strongest
tone's peak by 1.94, 6.02 and 9.54 dB. SMPTE at −20 dBFS, $A = 0.1$, thus plays $a_1 = 0.08$ (−21.94 dBFS) and
$a_2 = 0.02$ (−33.98 dBFS).

| Signal | Tones (Hz) | Ratio | Each tone (dB re the sum's peak) | Crest factor (dB) | Played at 48 kHz (Hz) |
|---|---|---|---|---|---|
| SMPTE | 60, 7000 | 4:1 | −1.94, −13.98 | 4.69 | 60.06, 6999.76 |
| DIN | 250, 8000 | 4:1 | −1.94, −13.98 | 4.69 | 249.76, 8000.24 |
| DIN, 70 Hz | 70, 7000 | 4:1 | −1.94, −13.98 | 4.69 | 70.31, 6999.76 |
| CCIF | 19 000, 20 000 | 1:1 | −6.02 each | 6.02 | 18 999.76, 20 000.24 |
| CCIF, 13 kHz | 13 000, 14 000 | 1:1 | −6.02 each | 6.02 | 12 999.76, 14 000.24 |
| AES17 MD | 41, 7993 | 4:1 | −1.94, −13.98 | 4.69 | 41.02, 7992.92 |
| AES17 DFD | 18 000, 20 000 | 1:1 | −6.02 each | 6.02 | 18 000.00, 20 000.24 |
| Borberly | 9000, 19 030, 20 000 | 1:1:1 | −9.54 each | 7.78 | 9000.00, 19 029.79, 20 000.24 |
| Cordell | 9000, 10 050, 20 000 | 1:1:1 | −9.54 each | 7.78 | 9000.00, 10 050.29, 20 000.24 |
| Klingelnberg | 10 504, 19 027, 19 997 | 1:1:1 | −9.54 each | 7.78 | 10 503.66, 19 026.86, 19 997.31 |

: The generator's two- and three-tone signals, with the frequencies played at 48 kHz with a period of 65 536 frames
([@eq:dist-played]) and the crest factors of [@eq:dist-crest]. Their sources: SMPTE and DIN through
[@metzler2005, pp. 36–38], CCIF [@metzler2005, pp. 38–40], AES17's pairs [@schiffner2014, p. 18; @fadgi2016, pp. 21
and 22], and the three-tone signals from REW's generator [@rew_siggen]. {#tbl:dist-signals}

![The ten signals of [@tbl:dist-signals], each tone at its frequency, the stem's height its level relative to the sum's
peak (the levels in dB at the right): blue the 4:1 pairs, red the 1:1 pairs, green the three-tone
signals.](../framework/figures/framework_multitone_presets_tones.png){#fig:dist-signals width=80%}

## Coherent readings of the harmonics {#sec:distortion-coherent}

A known tone's harmonics can be read with less noise than lobe sums give, by fitting them. The Meters page, the
frequency-response page's stepped sine and the Sweeps page do this; the main page's harmonics remain lobe sums. The fit
models a block of samples as a constant and $K$ harmonics of the reference tone's phase $\varphi(n)$,

$$
\min_{d,\,C_k,\,S_k}\ \sum_n w(n)\left[x(n) - d - \sum_{k=1}^{K}\left(C_k\cos k\varphi(n) + S_k\sin k\varphi(n)\right)
\right]^2 ,
$$ {#eq:dist-fit}

with $K \le 10$ harmonics below $0.49 f_s$ and the weight $w$ either 1 over the largest whole number of the tone's
periods in the block, the default, or Hann. Harmonic $k$ is $a_k = \sqrt{C_k^2 + S_k^2}$ with the phase
$\mathrm{atan2}(C_k, S_k)$, and $\mathrm{THD} = \sqrt{\sum_{k\ge2} a_k^2}/a_1$. This is IEEE 1241's sine fit
[@ieee1241, §5.2, Eq. 16, p. 28, and Annex B.1, pp. 108–109] widened to $2K + 1$ columns. Over whole periods it
equals the transform's bins [@ieee1241, §5.3, p. 29], and where the rate is not a whole multiple of the tone it still
removes the fundamental's and the constant's leakage that a plain mean leaves: at 1007.07 Hz a plain mean leaked
$1.76\times10^{-5}$ FS into the second harmonic, and the fit $7.3\times10^{-12}$ FS.

Every reading of the block is linear in its samples, $Z_k = \sum_n q(n)\,x(n)$ with $Z_k = (S_k + iC_k)/\sqrt 2$ the
rms phasor of harmonic $k$. White noise of one-sided density $S_e$ in FS²/Hz has the variance $\sigma^2 = S_e f_s/2$ per
sample, so that

$$
\mathrm{Var}\,Z_k = \sigma^2 \sum_n \lvert q(n)\rvert^2 = S_e\,\frac{f_s}{N}\,b , \qquad
b = \frac{N}{2}\sum_n \lvert q(n)\rvert^2 ,
$$ {#eq:dist-fit-var}

with $b$ the reading's noise bandwidth in bins of the block of $N$ samples. [@tbl:dist-fit] compares the fit with one
transform of the same block, and [@fig:dist-fit] the leakage of a line that a reading does not model.

| Reading | $b$ (bins) | Error of harmonics 1 to 5 (dB) | THD error (dB) | A line 1.5, 5.5 and 20.5 bins away (dB) | The fundamental's leak (dB) |
|---|---|---|---|---|---|
| Fit over whole periods (the default) | 1.007 | 0.000 | 0.000 | −13.4, −24.8, −37.0 | below −330 |
| Fit with Hann weights | 1.500 | 0.000 | 0.000 | −15.4, −54.1, −88.6 | below −330 |
| One transform, 4-term Blackman–Harris, nearest bin | 2.005 | −0.75 to +0.04 | −0.21 | −12.6, −105.5, −145.1 | −127.2 |
| One transform, flat top HFT248D | 5.651 | within 0.001 | 0.000 | −0.8, −29.5, −281.5 | −266.5 |
| Coherent average of 4-term Blackman–Harris frames, an eighth of the block, 75 % overlap | 1.079 | −0.70 to +0.03 | +0.69 | −13.5, −50.9, −51.4 | −125.4 |

: Readings of the harmonics of a 997 Hz tone from one block of 4800 frames at 48 kHz, the meters' 0.1 s default: the
noise bandwidth of [@eq:dist-fit-var], the errors of the levels, and the leakage into harmonic 2 of a line that the
reading does not model and of the fundamental. {#tbl:dist-fit}

![The leakage into the reading of harmonic 2 of a line that the reading does not model, against the line's offset from
$2f$ in bins of a block of 4800 frames (997 Hz at 48 kHz; rms over the line's phase; below −200 dB drawn at −200): the
fit over whole periods, the meters' default, and with Hann weights; one transform of the block through the 4-term
Blackman–Harris window; and a coherent average of 4-term Blackman–Harris frames an eighth of the block long at 75 %
overlap.](../framework/figures/framework_fit_vs_fft.png){#fig:dist-fit width=80%}

The fit over whole periods has the least noise that any reading of the block can have, and exact levels; Hann weights
cost $10\log_{10}(1.500/1.007) = 1.7$ dB of noise and leak a line a few bins away 30 to 50 dB less. Where the fit is
weak is a line it does not model, a harmonic of the mains, a product of two tones or a spur beside a harmonic, which
leaks into the harmonic's reading through the fit's weights; next to the harmonic, though, the fit over whole periods
tells close lines apart best, and no reading of a 0.1 s block separates a line less than about a bin, 10 Hz, from the
harmonic.

The fit's noise bandwidth is what lets it read deeper than a lobe sum. A lobe sum through a window of half width $h$
collects the noise of $2h + 1$ bins and the fit that of $b$ bins, so that a harmonic below the noise reads a floor lower
by

$$
\Delta_\mathrm{floor} = 10\log_{10}\frac{2h + 1}{b}\ \mathrm{dB} :
$$ {#eq:dist-coherent-floor}

$10\log_{10}(15/1.5) = 10.0$ dB for the 7-term window against the fit with Hann weights, and $10\log_{10} 15 = 11.8$ dB
against the fit over whole periods. On 200 blocks of 0.5 s, a 1 kHz tone of 0.1 FS in noise of $10^{-4}$ FS rms read an
absent third harmonic at −86.08 dBc as a lobe sum, against −86.02 dBc expected, and at −96.56 dBc from the fit, against
−96.02 dBc: 10.5 dB apart.

Averaging lowers such a floor only when it averages the phasors themselves. A power average of readings keeps the
noise's expected power,

$$
\mathrm{E}\,\lvert\hat Z_k\rvert^2 = \lvert Z_k\rvert^2 + S_e B ,
$$ {#eq:dist-power-bias}

with $B$ the reading's noise bandwidth in hertz, so that a THD from averaged powers keeps a floor of
$\sqrt{(K - 1)\,S_e B}/A_1$, while an average of phasors over a time $T$ narrows $B$ as $1/T$ and lowers that floor as
$T^{-1/2}$ in amplitude; the vector average of the main page's triggered spectrum is such an average
([@sec:spectrum-vector]). A phasor average needs a steady phase. A wander of rms $\sigma_\theta$, or a steady drift of
$\Delta\theta$ over the average, lowers it by

$$
\lvert\langle e^{i\theta}\rangle\rvert = e^{-\sigma_\theta^2/2} , \qquad
\lvert\langle e^{i\theta}\rangle\rvert = \left\lvert \frac{\sin(\Delta\theta/2)}{\Delta\theta/2} \right\rvert :
$$ {#eq:dist-wander}

a wander of 10° rms costs 0.13 dB and one of 30° 1.19 dB, and a drift of 90° costs 0.91 dB, 180° 3.92 dB and 270°
10.45 dB.

The program reads harmonics coherently in these places:

- The Meters page publishes, over each update interval, the fundamental's level and phase, THD from harmonics 2 to 10,
  harmonics 2 to 5 in dBc and the periods used, all from the fit, which runs only while the reference tone plays.
- The frequency-response page's stepped sine reads THD from harmonics 2 to 10 below $0.49 f_s$, and HD2 to HD4, from
  the fit with Hann weights.
- The Sweeps page reads the harmonics of each step with the fit ([@sec:distortion-sweeps]).
- The lock-in reads harmonics 2 to 8 with up to eight demodulators at multiples of its reference
  ([@sec:lockin-page-procedures]).

## Distortion against level and frequency {#sec:distortion-sweeps}

A distortion figure means little at one level, since noise dominates THD+N at low levels and the device's curvature at
high ones. Take a device $y = gx - cx^3$ driven by a tone of peak $A$. Since
$\cos^3\theta = \tfrac34\cos\theta + \tfrac14\cos 3\theta$, the fundamental comes out at

$$
B_1 = gA - \tfrac34 cA^3
$$ {#eq:dist-compression}

and the third harmonic at $\tfrac14 cA^3$, so that

$$
\mathrm{THD} = \frac{cA^2/4}{g - 3cA^2/4} ,
$$ {#eq:dist-cubic-thd}

which rises by 2 dB for each dB of level. White noise of variance $\sigma^2$ adds to THD+N

$$
\mathrm{THD{+}N} = 10\log_{10}\frac{P_H + P_N}{P_1} , \qquad
P_N = \sigma^2\,\frac{f_\mathrm{hi} - f_\mathrm{lo}}{f_s/2} ,
$$ {#eq:dist-thdn-model}

with $P_H$ the harmonics' power, a share that falls by 1 dB for each dB of level. The fundamental falls 1 dB below the
small-signal line, $10^{-1/20}\,gA$, at

$$
A_\mathrm{1dB} = \sqrt{\frac{4g}{3c}\left(1 - 10^{-1/20}\right)} :
$$ {#eq:dist-p1db}

for $g = 0.5$ and $c = 0.2$, $A_\mathrm{1dB} = \sqrt{3.333 \times 0.10875} = 0.602$ FS, −4.41 dBFS, where the output is
$0.5 \times 0.602 - 0.15 \times 0.602^3 = 0.268$ FS, −11.43 dBFS. [@fig:dist-levels] shows this device swept.

Two tones of peak $a$ each come out of the same device at $ga - \tfrac94 ca^3$, and each third-order product at
$\tfrac34 ca^3$, so that

$$
d_3 = \frac{\tfrac34 ca^2}{g - \tfrac94 ca^2} .
$$ {#eq:dist-ccif-d3}

At small levels each product lies $20\log_{10} 3 = 9.54$ dB above a single tone's third harmonic at the same $a$, and
2.50 dB below it when the pair is set against its combined peak $A = 2a$. The product and the tone, extended from small
levels, meet at the intercept

$$
a_\mathrm{IP3} = \sqrt{\frac{4g}{3c}} , \qquad \frac{A_\mathrm{1dB}}{a_\mathrm{IP3}} = \sqrt{1 - 10^{-1/20}} = 0.330 ,
$$ {#eq:dist-ip3}

which lies 9.64 dB above the compression point for any cubic device; for $g = 0.5$ and $c = 0.2$,
$a_\mathrm{IP3} = 1.826$ FS, +5.23 dBFS. At −60 dBFS the harmonics usually lie far below the noise, so that the dynamic
range of [@eq:dist-dr] becomes

$$
\mathrm{DR} = 60\ \mathrm{dB} - \mathrm{THD{+}N}(-60\ \mathrm{dBFS}) = 10\log_{10}\frac{g^2}{2P_N} :
$$ {#eq:dist-dr-model}

for $\sigma = 3\times10^{-6}$ FS rms in 20 Hz to 20 kHz at 48 kHz,
$P_N = 9\times10^{-12} \times 19\,980/24\,000 = 7.49\times10^{-12}$ FS², and
$\mathrm{DR} = 10\log_{10}\left(0.25/(2 \times 7.49\times10^{-12})\right) = 102.2$ dB for $g = 0.5$.

![One modelled device, $y = 0.5x - 0.2x^3$ with white noise of $3\times10^{-6}$ FS rms at its output, from −60 to
0 dBFS in 2 dB steps, each level read on 0.5 s at 48 kHz by the program's own measurement functions. (a) The received
level of a 1 kHz tone, with the small-signal gain extended and the compression point of [@eq:dist-p1db]. (b) THD+N and
the third harmonic of the 1 kHz tone, and the twin-tone $d_3$ of two equal tones at 13 and 14 kHz against their combined
peak ([@eq:dist-ccif-d3]). THD+N follows the noise down to its least value, −72.0 dB at −28 dBFS, and the curvature
above it.](../framework/figures/framework_levels_curves.png){#fig:dist-levels width=90%}

A power axis turns a received level $L$ in dBFS peak into the power in a load $R$,

$$
P = \frac{\left(K_\mathrm{in}\,10^{L/20}\right)^2}{2R} ,
$$ {#eq:dist-power-axis}

with $K_\mathrm{in}$ the input's volts per full scale: 0 dBFS into 8 Ω is $1^2/16 = 62.5$ mW at 1 V/FS and
$2^2/16 = 250$ mW at 2 V/FS.

How many harmonics THD counts matters for a hard nonlinearity. A square wave's harmonics fall as $1/n$, and its 7th and
9th hold $(1/49 + 1/81)/(1/9 + 1/25 + 1/49 + 1/81) = 17.8$ % of its THD power up to the 10th, so that THD to the 5th
reads −8.21 dB against −7.36 dB to the 10th, 0.85 dB low.

**The Sweeps page** steps the generator's level, its frequency, or both as a grid. Each step plays the tone or a
two-tone pair, waits the settle time and measures a block of the dwell time.

- The harmonics come from the fit of [@eq:dist-fit] on the response input, and optionally on the reference input. On
  the raw input they are corrected by the input equaliser's $\lvert H_\mathrm{eq}(kf)\rvert$; on the filtered input
  they are divided by the filters' $\lvert H(kf)\rvert$.
- THD+N, the noise and SNR come from the computation of [@sec:distortion-measured] on the same block, through the
  7-term Blackman–Harris window with the mean removed, in the main page's band and harmonic count. The tone must lie
  within 14 bins of the frequency played.
- With two tones the page reads the intermodulation up to $0.49 f_s$, and no THD+N, THD or SNR. The pair plays at zero
  phases with a period of the smallest power of two at or above $f_s$, 65 536 frames at 48 kHz, as
  $a_\mathrm{low} = Ar/(r + 1)$ and $a_\mathrm{high} = A/(r + 1)$ for the ratio $r$ and $A = 10^{L/20}$, and the
  received level is $a_\mathrm{low} + a_\mathrm{high}$. In a frequency sweep the CCIF pair is $f$ and $f + 1$ kHz,
  while SMPTE, DIN and AES17 keep their low tone fixed.

Each step dwells at least 16 periods of its lowest tone, and a sweep takes about

$$
T_k = \max\left(T_\mathrm{dwell},\ \frac{16}{f_{\mathrm{low},k}}\right) , \qquad
T_\mathrm{sweep} \approx \sum_{k=1}^{N} \left(T_\mathrm{s} + T_k + T_\mathrm{c}\right) ,
$$ {#eq:dist-dwell}

with $T_\mathrm{s}$ the settle time and $T_\mathrm{c}$ = 40 ms for each step's computation. A sweep of 20 Hz to 20 kHz
at 3 points per decade, 10 frequencies, with the page's 300 ms settle and 500 ms dwell, takes
$10 \times (0.3 + 0.5 + 0.04) + (0.8 - 0.5) = 8.70$ s, its 20 Hz step dwelling $16/20 = 0.8$ s. Each inner sweep of
level gives these readings:

- the 1 dB compression point, against the median gain of the steps whose SNR exceeds 40 dB, sought upward from the
  lowest such step;
- the level at a THD+N target, 1 % by default, interpolated linearly in dB and sought upward from the least THD+N;
- the least THD+N and its level;
- the dynamic range, $-L - \mathrm{THD{+}N}(L)$ at the step within 1 dB of −60 dBFS ([@eq:dist-dr-model]);
- the highest level before the input clipped.

An inner sweep of frequency gives the gain and the least THD+N. A sweep stops when the input reaches 0.999 FS, when
THD+N exceeds a limit, when the compression exceeds a limit (in a level sweep, from the fourth step whose SNR exceeds
40 dB), or when an output voltage or power limit would be passed, which it checks before the start from the output's
volts per full scale times the stimulus's rms value $V_\mathrm{rms}$, with $P = V_\mathrm{rms}^2/R$. The page opens
with a tone at 1000 Hz on the raw input, levels from −60 to 0 dBFS in 2 dB steps, 300 ms settle and 500 ms dwell, the
fit over whole periods with $K = 10$, and a THD+N target of 1 %.

Distortion against frequency comes from three places: the Sweeps page stepping the frequency, with THD+N at each step;
the frequency-response page's stepped sine, with THD and HD2 to HD4 from the fit; and the frequency-response page's
synchronised sweep, which separates each harmonic's response in time and reads harmonics 2 to 5 with no noise in them.

**The interface's own distortion.** A measurement through an interface carries the interface's distortion too.
Harmonics add as phasors, $A_k^\mathrm{total} = A_k^\mathrm{device} + A_k^\mathrm{interface}$, so that the interface's
reading cannot be subtracted as a power. Measure the loopback, the output wired to the input, and read the device's
figures beside it: a harmonic that lies well above the loopback's is the device's.

## The J-test {#sec:distortion-jtest}

Jitter that depends on the data that a digital link carries shows as sidebands around a tone. Dunn's J-test provokes it
with a signal whose low bits all change together, and reads the converter's analog output for its lines
[@dunn1994, §§2.5–2.6, pp. 3–4]; bench analysers generate it at exact data values, without dither, as the chapter on
the J-test of Audio Precision's manual describes [@ap_system_two{}, p. 9-14]. The 24-bit cycle is the words C00000
C00000 400000 400000, 24 times, then BFFFFF BFFFFF 3FFFFF 3FFFFF, 24 times [@dunn1994, §2.6, p. 4]; the 16-bit form
C000 C000 4000 4000 and BFFF BFFF 3FFF 3FFF follows the same pattern. As fractions of full scale, with $b$ the word
length,

$$
x[n] = \frac{s[n]\,2^{b-2} - \ell[n]}{2^{b-1}} , \qquad
s[n] = \begin{cases} -1 , & n \bmod 4 \in \{0, 1\} , \\ +1 , & n \bmod 4 \in \{2, 3\} , \end{cases} \qquad
\ell[n] = \begin{cases} 0 , & n \bmod 192 < 96 , \\ 1 , & n \bmod 192 \ge 96 : \end{cases}
$$ {#eq:dist-jtest-samples}

a square wave of ±0.5 FS at $f_s/4$, and a step of one LSB at $f_s/192$, at which the 23 low bits of every 24-bit word
change together, since C00000 and BFFFFF, like 400000 and 3FFFFF, differ by 7FFFFF (the 15 low bits of a 16-bit
word). With $a = 2^{-b}$, half an LSB, and $P = 192$, the tone and the lines read

$$
L_{f_s/4} = 20\log_{10}\left(\sqrt 2\,\frac{2^{b-2}}{2^{b-1}}\right) = -3.01\ \mathrm{dBFS} , \qquad
L_k = 20\log_{10}\frac{4a}{P\sin(\pi k/P)}\ \mathrm{dBFS} ,\ k\ \text{odd} ,
$$ {#eq:dist-jtest-lines}

as a sine's peak, with line $k$ at $k f_s/192$. For $k = 1$ in 24 bits,
$4 \times 2^{-24}/(192 \times \sin(\pi/192)) = 2.384\times10^{-7}/(192 \times 0.016\,362) = 7.59\times10^{-8}$,
−142.40 dBFS; in 16 bits −94.23 dBFS. [@tbl:dist-jtest-lines] gives the lines that matter relative to the tone, and
[@fig:dist-jtest-marks] the 16-bit pattern as the main page marks it.

| Line $k$ | Frequency at 48 kHz (Hz) | From the tone (Hz) | 16 bits (dBc) | 24 bits (dBc) |
|---|---|---|---|---|
| 1 | 250 | −11 750 | −91.22 | −139.39 |
| 3 | 750 | −11 250 | −100.76 | −148.92 |
| 35 | 8750 | −3250 | −121.62 | −169.79 |
| 41 | 10 250 | −1750 | −122.82 | −170.98 |
| 45 | 11 250 | −750 | −123.49 | −171.65 |
| 47 | 11 750 | −250 | −123.79 | −171.95 |
| 49 | 12 250 | +250 | −124.07 | −172.24 |
| 51 | 12 750 | +750 | −124.34 | −172.50 |
| 55 | 13 750 | +1750 | −124.82 | −172.99 |
| 61 | 15 250 | +3250 | −125.43 | −173.60 |

: Dunn's lines relative to the tone at $f_s/4$, which reads −3.01 dBFS, from [@eq:dist-jtest-lines], for ten of the 16
lines that the reading takes; at 48 kHz line $k$ lies at $k \times 250$ Hz. {#tbl:dist-jtest-lines}

![The 16-bit J-test pattern on a synthetic spectrum, with a floor at −150 dBFS per bin and every line at its level from
[@eq:dist-jtest-lines], on the main page at 8192 points: the tone at 12 kHz, the lines at odd multiples of 250 Hz, and a
triangle at each of the 16 lines that the reading takes, filled, its tip on its
line.](../framework/figures/framework_jtest_marks_16.png){#fig:dist-jtest-marks width=90%}

A sinusoidal jitter of $J$ peak to peak on a tone of angular frequency $\omega_i$ makes sidebands at the ratio

$$
R_j = 20\log_{10}\frac{J\,\omega_i}{4}\ \mathrm{dB}
$$ {#eq:dist-jitter-sideband}

[@dunn1994, §3.1, p. 5]: at 12 kHz, −120 dBc is $J = 4\times10^{-6}/(2\pi \times 12\,000) = 53$ ps.

**The floor and the jitter it hides.** An input of dynamic range $D$ over a band $W$ has the noise density
$N_0 = -D - 10\log_{10}(W/1\ \mathrm{Hz})$ dBFS/Hz, and a bin of the spectrum collects

$$
F = N_0 + 10\log_{10}\frac{\nu f_s}{N}\ \mathrm{dBFS}
$$ {#eq:dist-jtest-floor}

of it, $\nu$ being the window's noise bandwidth in bins. For $D$ = 120 dB over 20 kHz,
$N_0 = -120 - 43.01 = -163.01$ dBFS/Hz; through the 7-term window at 48 kHz and 65 536 points,
$\nu f_s/N = 2.6319 \times 0.7324 = 1.928$ Hz, and $F = -163.01 + 2.85 = -160.16$ dBFS. HFT144D, $\nu = 4.5386$, lies
$10\log_{10}(4.5386/2.6319) = 2.37$ dB higher. Averaging narrows the floor's scatter, not its mean. A sideband at the
floor, $R = F - L_{f_s/4}$ in dBc, is the jitter

$$
J_F = \frac{4\times10^{R/20}}{\omega_i} , \qquad \omega_i = 2\pi\,\frac{f_s}{4} :
$$ {#eq:dist-jitter-floor}

at 120 dB, $R = -160.16 + 3.01 = -157.15$ dBc and $J_F = 4 \times 1.388\times10^{-8}/(2\pi \times 12\,000) = 0.74$ ps.
[@tbl:dist-jtest-floor] gives other cases. At 120 dB the 16-bit lines 47 and 49 stand 33.4 and 33.1 dB above the floor
at 65 536 points, while the 24-bit lines lie 14.8 and 15.1 dB below it; reaching them needs a floor near −178 dBFS,
about $4\times10^6$ points. The window must not hide the lines either: the tone's own leakage at the nearest line,
250 Hz away, is −184.3 dB through the 7-term window at 16 384 points and −195.2 dB at 65 536, but through HFT144D
−177.7 dB at 16 384 points, only 5.8 and 5.5 dB below the 24-bit lines 47 and 49, and −213.5 dB at 65 536 points.

| Dynamic range $D$ | $f_s$ | Points $N$ | $\nu f_s/N$ (Hz) | Floor $F$ (dBFS) | $J_F$ (ps) |
|---|---|---|---|---|---|
| 110 dB | 44.1 kHz | 65 536 | 1.771 | −150.53 | 2.43 |
| 110 dB | 48 kHz | 65 536 | 1.928 | −150.16 | 2.33 |
| 110 dB | 48 kHz | 262 144 | 0.482 | −156.18 | 1.17 |
| 120 dB | 44.1 kHz | 65 536 | 1.771 | −160.53 | 0.77 |
| 120 dB | 48 kHz | 65 536 | 1.928 | −160.16 | 0.74 |
| 120 dB | 48 kHz | 262 144 | 0.482 | −166.18 | 0.37 |

: The floor per bin of [@eq:dist-jtest-floor] through the 7-term Blackman–Harris window over a 20 kHz band, and the
jitter at it from [@eq:dist-jitter-floor]; HFT144D gives 1.31 times these jitters. {#tbl:dist-jtest-floor}

**The reading.** A line measured at $M_j$ against the level $E_j$ that the pattern gives it, both as amplitudes relative
to the tone, holds a jitter sideband $S_j$ that may add in any phase, so that $\lvert M_j - E_j\rvert \le S_j \le
M_j + E_j$. The noise that the line's lobe may hold widens this,

$$
\max\left(0,\ \lvert M_j - E_j\rvert - f_{a,j}\right) \le S_j \le M_j + E_j + f_{a,j} , \qquad
J = \frac{4 S_j}{\omega_i} ,
$$ {#eq:dist-jtest-bounds}

with $f_{a,j} = \sqrt{10^{m/10} F_j}$, $F_j$ the floor's power at the line and $m$ the margin. In a 24-bit check under
noise 120 dB down, line 1 read $M_1 = -138.992$ dBc against $E_1 = -139.386$ dBc, 11.35 dB above its floor of
−150.341 dBc. As amplitudes $M_1 = 1.1231\times10^{-7}$ and $E_1 = 1.0732\times10^{-7}$ lie $4.98\times10^{-9}$ apart,
which without the floor's term would prove a jitter of 0.26 ps that the signal does not hold; with
$f_{a,1} = \sqrt{10 \times 10^{-15.0341}} = 9.615\times10^{-8}$ the lower bound is 0 and the upper bound
$4 \times 3.158\times10^{-7}/(2\pi \times 12\,000) = 16.75$ ps.

**On the main page.** **J-test** chooses the 16-bit pattern, the 24-bit pattern or Off. The reading takes the largest
line of the whole spectrum as the tone, at the power-weighted centre $f_t$ of its lobe, and the pattern's rate as
$4f_t$, so that line $k$ lies at $k f_t/48$ and the lines follow the converter's clock; it reads lines 1, 3 and 35 to
61, those within $13 f_t/48$ of the tone.

- A line's level $M$ is its lobe sum relative to the tone. It has no value when its lobe leaves the spectrum or lies
  within $2h$ bins of the tone or of the odd lines $k \pm 2$ and $k \pm 4$.
- Its floor $F$ is the median bin within $\lceil 2u/\Delta f\rceil$ of the line, $u = f_t/48$, outside every nearby lobe
  and its guard, times $(2h + 1)/\nu$, the power that a line's lobe would collect; it needs at least 8 bins. The median
  of one frame lies $10\log_{10}\ln 2 = -1.59$ dB below the mean, and approaches it as frames are averaged.
- A line counts when $M$ stands more than **Floor margin (dB)**, 10 dB by default, above $F$, and then has both bounds
  of [@eq:dist-jtest-bounds]; a line within the floor has only the upper bound $4(f_a + E)/\omega_i$.
- **Jitter, at least** is the largest lower bound over the lines that count, the least jitter the lines prove; when no
  line counts it reads "<" and the largest upper bound, the most jitter the lines allow.
- **Set for the J-test** sets the spectrum to 65 536 points or more, the 7-term Blackman–Harris window and a linear
  average until stopped. On the spectrum a triangle in the channel's colour marks each line at the level the pattern
  gives it, filled when the line counts and open when it lies within the floor.

The reading means what it should only when the converter receives Dunn's words exactly: the J-test preset of the
Generator page's arbitrary waveforms, 16 or 24 bit, which plays at 0 dB without normalisation; no filter on the source
and no other source on the same outputs; an output open in Exclusive mode at the pattern's word length or longer, 16
bits for the 16-bit pattern and 24 or 32 for the 24-bit one; and the output's level limit at 0 dBFS. The page warns of
a word length that does not match, an output shared with another source, or shorter words, but it cannot check that the
pattern reaches the converter unchanged.

The floor's reading, and a line near it, scatter by about

$$
\sigma_\mathrm{dB} \approx \frac{10\log_{10} e}{\sqrt M} = \frac{4.34}{\sqrt M}\ \mathrm{dB}
$$ {#eq:dist-jtest-scatter}

for $M$ averaged frames. At 65 536 points with half overlap, $M$ frames take $(M + 1) \times 32\,768/48\,000$ s, so that
32 frames take 22.5 s for 0.77 dB and 100 frames take 68.9 s for 0.43 dB. Where the converter and the input share one
clock, a jitter $J$ at the frequency $f_j$ reaches the measurement only through its change over the delay $\tau$ between
them,

$$
J_\mathrm{seen} = 2\,\lvert\sin(\pi f_j \tau)\rvert\, J :
$$ {#eq:dist-shared-clock}

with $\tau = 10$ µs, an assumed case, the factor is 0.0157 (−36.1 dB) at 250 Hz, 0.204 (−13.8 dB) at 3250 Hz and 0.72
(−2.8 dB) at 11 750 Hz. One interface looped to itself therefore hides most of its own jitter; a converter on the
interface's digital output shows the jitter that its receiver adds, and a converter on a clock of its own shows its
jitter and the input's together.
