## 85. The cross-spectrum takes inputs of unequal gain, but two of its forms assume the same polarity

The user asked whether the cross-spectrum works with two inputs set to different gains. This matters because the
method's use, measuring noise below a converter's own floor, often pairs two inputs that are not alike: one input
set to more gain than the other, or two inputs fed through different preamplifiers. This section answers from the
code (`engine/src/spectrum.cpp`, `engine/src/live.cpp`, `gateway/src/processing.cpp`, `gateway/src/measure.cpp`,
`frontend/web/app.js`) and from a check on synthetic frames through the same formulas. The answer has two parts.
Unequal gains are handled in every form, and the calibrated cross row lands on the common signal's true level. An
input that inverts the common signal is not handled by two forms: the real part draws nothing, and the
correlation's peak finder returns a wrong lag.

### 85.1 Unequal gains are divided out by the page's offsets

Let the two inputs of the pair, $a$ and $b$, read in full-scale units (FS)

$$
x_a = K_a\,c + e_a, \qquad x_b = K_b\,c + e_b, \tag{318}
$$

where $c$ is the common signal in volts, $K_a$ and $K_b$ are the inputs' gains in FS per volt (complex at a frequency
where the two paths differ in phase), and $e_a$ and $e_b$ are each converter's own noise in FS, independent of $c$ and
of each other. The engine averages $X_a^{*} X_b$ over the segments (`process_segment`, then `welch_cross`), and every
product that contains $e_a$ or $e_b$ has zero mean, so the average converges to

$$
\mathrm{E}\,\hat G_{ab} = K_a^{*} K_b\, G_{cc}, \tag{319}
$$

with $G_{cc}$ the common signal's one-sided spectrum. Nothing in the estimator assumes $K_a = K_b$. In dBFS the
cross row therefore reads $10\log_{10}(|K_a K_b|\,G_{cc})$, which is the mean of the two channels' rows in dB for the
common part: the cross trace lies between the two channel traces, not on either.

When both channels are converted to volts, each channel's row is shifted by its offset $o = 20\log_{10} v$, with
$v = 1/|K|$ the channel's volts per FS, and `crossOffset` in `app.js` shifts the cross row by the mean of the two
offsets. That mean removes the product of the gains:

$$
\begin{aligned}
10\log_{10}|\hat G_{ab}| + \frac{o_a + o_b}{2} &= 10\log_{10}|\hat G_{ab}| + 10\log_{10}(v_a v_b) \\
&= 10\log_{10}\frac{|\hat G_{ab}|}{|K_a K_b|} \;\to\; 10\log_{10} G_{cc}.
\end{aligned} \tag{320}
$$

For the check's case, $K_a = 1$ FS/V and $K_b = 10^{-10/20} = 0.3162$ FS/V, so $o_a = 0$ dB,
$o_b = 20\log_{10}(1/0.3162) = +10$ dB and the cross offset is $(0 + 10)/2 = +5$ dB; in dBFS the cross row reads
$10\log_{10} 0.3162 = -5$ dB relative to $G_{cc}$, and with the offset $-5 + 5 = 0$ dB. When only one of the two channels is converted, `crossOffset` returns
nothing and the cross row stays in dBFS, which is the only consistent choice, since Eq. (320) needs both gains. A
gain applied after the converter's noise, for example a digital gain, scales signal and noise alike: it shifts the
rows and cancels in the correlation, which is normalised by $\sqrt{P_a P_b}$ (`welch_correlation`).

A difference in phase between the two paths at one frequency, $\varphi = \arg(K_a^{*} K_b)$, does not affect the
magnitude form, but the real part reads $\cos\varphi$ of the common level. A coupling capacitor or filter that differs
between the inputs gives a $\varphi$ that varies with frequency: at $\varphi = 10^\circ$ the real part is low by
$10\log_{10}(\cos 10^\circ) = 10\log_{10} 0.9848 = -0.066$ dB, at $45^\circ$ by $10\log_{10} 0.7071 = -1.51$ dB.
A delay $\tau$ between the inputs gives $\varphi = 2\pi f\tau$.

### 85.2 The residue is set by the geometric mean of the two input-referred floors

The noise that the two inputs do not share leaves a residue whose expected magnitude for uncorrelated noise alone is
$\mathrm{E}\,|\hat G_{ab}| = \sqrt{\pi/(4m)}\,\sqrt{G_{aa} G_{bb}}$ after $m$ segments [X1, Section 6.2.1], with $G_{aa}$
and $G_{bb}$ the two channels' own spectra in FS². Referred to the input through Eq. (320), this becomes

$$
\begin{gathered}
\frac{\mathrm{E}\,|\hat G_{ab}|}{|K_a K_b|} = \sqrt{\frac{\pi}{4m}}\,\sqrt{N_a N_b}, \\
N_a = \frac{G_{e_a e_a}}{|K_a|^2}, \qquad N_b = \frac{G_{e_b e_b}}{|K_b|^2},
\end{gathered} \tag{321}
$$

where $N_a$ and $N_b$ are the two inputs' own floors referred to the input in V²/Hz. The floor that a given number of
segments reaches is therefore set by the geometric mean of the two input-referred floors, not by the better one. An
input set to less gain, whose converter noise is referred to a higher input level, raises the residue by half of its
excess in dB. The page's line "uncorrelated noise about $5\log_{10} m$ dB down" is measured from that geometric mean.
In the check's case both converters' own noise is 6 dB above $|K|^2 G_{cc}$ at $K = 1$ FS/V, so the input-referred
floors are $N_a$ at $+6$ dB and $N_b$ at $6 + 10 = +16$ dB relative to $G_{cc}$, their geometric mean at
$(6 + 16)/2 = +11$ dB, and after $m = 4000$ segments

$$
\begin{aligned}
10\log_{10}\sqrt{\frac{\pi}{4 \times 4000}} + 11\ \mathrm{dB} &= \frac{1}{2}\,10\log_{10}(1.963 \times 10^{-4}) + 11\ \mathrm{dB} \\
&= -18.53\ \mathrm{dB} + 11\ \mathrm{dB} = -7.53\ \mathrm{dB}
\end{aligned}
$$

relative to $G_{cc}$; the check measured $-7.54$ dB (Table 192).

### 85.3 An inverted input empties the real part and misleads the peak finder

An input that inverts the common signal has $K_a^{*} K_b < 0$, that is $\varphi = 180^\circ$. This happens when the hot and
cold legs of a balanced source go to the two inputs, or when one path has an inverting stage. The magnitude form is
unaffected. Two forms are not:

- **The real part.** By Eq. (319) the real part converges to $-|K_a K_b|\,G_{cc}$, negative wherever the common signal
  is above the residue. `live.cpp` writes $-300$ dB for every value that is not positive, and the gateway's own
  spectrum (`processing.cpp`, `spectrum_dbfs`) takes $\max(\mathrm{Re}\,G_{ab}, 0)$ the same way, so the page draws
  nothing where the common signal is. The per-channel calibration cannot undo the sign, because a channel's offset is
  a level in dB.
- **The correlation's peak.** `welch_correlation` gives the correlation coefficient against lag, which for an inverted
  input is $-\rho$ at the true lag, a negative peak, in the plain form and in the phase transform alike.
  `meas_correlation_peak` in `measure.cpp` takes the largest value and refuses one that is not positive, so it returns
  the largest positive value elsewhere, a lag set by the noise. The stepped FRA's pilot already handles this case: it
  takes the peak of the absolute correlation and keeps its sign for the delay fit (Section 24.6). The live
  correlation's finder does not.

### 85.4 The check on synthetic frames

`scripts_archive/cross_spectrum/cross_gain_polarity.py` makes $c$ as white noise of one-sided density
$G_{cc} = 10^{-12}$ V²/Hz ($-120$ dB re 1 V²/Hz), the inputs of Eq. (318) with $K_a = 1$ FS/V and $K_b = 0.3162$ FS/V,
converter noise 6 dB above $G_{cc}$ in both, as float32 frames at 48 kHz. It averages $m = 4000$ segments of
$n_\mathrm{fft} = 1024$ frames, Hann window, 50 % overlap, with the formulas of `spectrum.cpp`, which agree with
`scipy.signal.csd` to a relative $4.0 \times 10^{-15}$. It then applies the cross row's two forms of `live.cpp`, the
page's offsets of Eq. (320), the correlation of `welch_correlation` with channel $b$ 37 frames late, and the gateway's
peak finder. All 16 checks pass; Table 192 lists the results, and Figure 215 draws the spectra of the two inputs
and of the cross row.

The expected values in Table 192 follow from Eq. (318). Channel $a$'s row holds the common signal plus its own floor,
$10\log_{10}(1 + 10^{6/10}) = 10\log_{10} 4.981 = +6.97$ dB, and channel $b$'s row, its floor referred to the input
through $K_b^2 = 0.1$, $10\log_{10}(1 + 10^{6/10}/0.1) = 10\log_{10} 40.81 = +16.11$ dB. The correlation coefficient of
the two inputs is

$$
\begin{aligned}
\rho &= \frac{K_a K_b\,\sigma_c^2}{\sqrt{(K_a^2\sigma_c^2 + \sigma_e^2)(K_b^2\sigma_c^2 + \sigma_e^2)}} \\
&= \frac{0.3162}{\sqrt{(1 + 3.981)(0.1 + 3.981)}} = \frac{0.3162}{\sqrt{20.33}} = 0.0701,
\end{aligned} \tag{322}
$$

with $\sigma_c$ the common signal's rms in volts and $\sigma_e^2 = 10^{6/10}\,\sigma_c^2 = 3.981\,\sigma_c^2$ the converters'
noise variance in FS² at $K = 1$ FS/V.

*Table 192. The cross-spectrum of two inputs 10 dB apart in gain, the second in phase or inverted, input-referred
through the page's offsets, relative to the common signal's density $G_{cc}$; means over bins 1 to 511 of the
linear values. Script: `scripts_archive/cross_spectrum/cross_gain_polarity.py`.*

| What the page shows | Checked | Expected |
|---|---|---|
| Channel $a$'s row (gain 0 dB) | +6.97 dB | +6.97 dB, from Eq. (318) |
| Channel $b$'s row (gain −10 dB) | +16.11 dB | +16.11 dB, from Eq. (318) |
| Cross, real part, $b$ in phase | +0.02 dB, bins spread ±0.17 of $G_{cc}$ | 0 dB, Eq. (320) |
| Cross, magnitude, $b$ in phase | +0.07 dB | slightly above 0 dB, the residue's bias |
| Cross, magnitude, $b$ inverted | +0.11 dB | as in phase |
| Cross, real part, $b$ inverted | negative in 100 % of bins, none drawn | $-\lvert K_aK_b\rvert\,G_{cc}$, written as $-300$ dB |
| Residue with no common signal | −7.54 dB | −7.53 dB, Eq. (321) |
| Correlation, $b$ in phase | peak at lag 36.99 frames, height 0.0696 | lag 37, height 0.0701, Eq. (322) |
| Correlation, $b$ inverted | finder: lag 184.86 frames, height +0.0022 | −0.0713 at lag 37, a negative peak |
| Phase transform, $b$ in phase | peak at lag 36.99 frames, height 0.994 | lag 37 |
| Phase transform, $b$ inverted | finder: lag −215.89 frames, height +0.023 | −0.994 at lag 37, a negative peak |
| Correlation, $b$ scaled by 0.3162 after its noise | differs from unscaled by $9 \times 10^{-11}$ | unchanged |

![Figure 215](figures/framework_cross_gain.png)

*Figure 215. Two inputs 10 dB apart in gain with a common signal at −120 dB re 1 V²/Hz below both inputs' own floors,
input-referred through the page's offsets: channel $a$ (gain 0 dB) and channel $b$ (gain −10 dB, its floor referred
10 dB higher), the cross-spectrum's real part with $b$ in phase and its magnitude with $b$ inverted, both on the
common signal, and the residue of Eq. (321). The real part with $b$ inverted is negative in every bin and is written as
−300 dB, below the scale. Script: `scripts_archive/cross_spectrum/cross_gain_polarity.py`.*

### 85.5 What could be changed for an inverted input, for the user to choose

Nothing in the code was changed. The cases are:

1. **No change.** The Cross box's information tip says that the real part and the correlation's peak assume the
   common signal arrives with the same polarity at both inputs, and that the magnitude form serves an inverted pair.
   The cost is the magnitude form's bias: where the common signal is below the residue, the magnitude reads the
   residue of Eq. (321), while the real part keeps averaging towards the common level.
2. **The peak finder takes the largest magnitude.** `meas_correlation_peak` finds the largest $|r|$, refines it as now,
   and reports the signed height, so that an inverted pair gives the right lag with a negative height, as the stepped
   FRA's pilot does (Section 24.6). The real part stays as it is.
3. **Case 2, plus an "input $b$ inverted" choice in the Cross box.** The engine negates $G_{ab}$ before taking the real
   part (code 37 gains an argument), so that the unbiased form also serves an inverted pair. Choosing the sign from the
   data instead, bin by bin, would amount to $|\mathrm{Re}\,G_{ab}|$, which brings back the residue's bias.
