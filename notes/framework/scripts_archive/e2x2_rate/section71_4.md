### 71.4 How often an idle input gives a run by chance, for 16-bit and 24-bit converters

The check is useful only while it stays silent without a fault, and whether it does depends on how the converter's
noise compares with its step. An input that carries a signal is safe: a tone passes through zero within one sample, and
a 1 kHz tone at $-10$ dBFS sampled at 48 kHz changes by $2\pi \times 1000 \times 0.316 / 48\,000 = 0.0414$ of full
scale per sample at its zero crossings, about 1360 steps of 16 bits. The risk is an idle input, whose noise arms the
check with its first non-zero sample and then alone decides how long its runs of zeros are. This subsection estimates
how often such a run comes on converters of 16 and 24 bits. No 16-bit interface is at hand, so the choice it leads to
stays open until one is (Table 17).

**The model.** Take white, zero-mean Gaussian noise of standard deviation $\sigma_a$ ahead of a converter of $B$ bits,
whose step $q$ is $2^{1-B}$ of full scale (Eq. 20's $q = 2V_\mathrm{FS}/2^{B}$ with $V_\mathrm{FS} = 1$): $2^{-15}$ for
16 bits and $2^{-23}$ for 24 bits. A rounding converter codes a sample as zero when the noise lies within half a step of
zero, which happens with the probability

$$
p_0 = \mathrm{erf}\left(\frac{q}{2\sqrt{2}\,\sigma_a}\right) \tag{256}
$$

and a run of $L$ or more zeros begins after a non-zero sample at the rate

$$
r = f_s\,(1 - p_0)\,p_0^{L} \tag{257}
$$

where $f_s$ is the sample rate; the check reports the runs with $L = 11$, more than 10 zeros. The rate is largest,
$f_s \times \tfrac{1}{12} \times \left(\tfrac{11}{12}\right)^{11} = 0.032 f_s$ or 1536 a second at 48 kHz, at
$p_0 = 11/12$; with still less noise the runs merge into long silences and their count falls again.

**From a measured noise level to steps.** A noise reading of the input gives its level $N$ in dB below a full-scale sine,
as Eq. (20)'s SNR, unweighted over the stream's whole band from 0 to $f_s/2$ and with the rounding's own noise in it.
A full-scale sine has the rms value $1/\sqrt{2}$, so the noise in steps is

$$
\frac{\sigma}{q} = \frac{2^{B}}{2\sqrt{2}}\,10^{-N/20} \tag{258}
$$

and the rounding adds the power $q^2/12$ of Eq. (20) to the analog noise, which leaves

$$
\frac{\sigma_a}{q} = \sqrt{\left(\frac{\sigma}{q}\right)^2 - \frac{1}{12}} . \tag{259}
$$

Rounding alone, $N = 98.09$ dB for 16 bits by Eq. (20), gives
$\sigma/q = 23\,170 \times 10^{-98.09/20} = 0.2887 = 1/\sqrt{12}$ and so $\sigma_a = 0$, as it should. Eq. (259)
holds while the analog noise is at least about half a step, so that the rounding error spreads evenly over a step;
Table 139 and Figure 172 stay within that range.

**16 bits.** At 48 kHz, a 16-bit converter whose noise lies $N = 90$ dB below a full-scale sine has by Eq. (258)
$\sigma/q = 23\,170 \times 10^{-4.5} = 0.733$, by Eq. (259) $\sigma_a/q = \sqrt{0.537 - 0.083} = 0.673$, by Eq. (256)
$p_0 = \mathrm{erf}(0.525) = 0.542$, and by Eq. (257) with $L = 11$

$$
r = 48\,000\ \mathrm{s^{-1}} \times 0.458 \times 0.542^{11} = 26\ \mathrm{s^{-1}},
$$

about $9.4 \times 10^{4}$ an hour. At 84 dB the analog noise is 1.43 steps and the rate 78 an hour, and only at about
73 dB, with 5.1 steps of analog noise, does it fall to one a year (Table 139). A 16-bit converter whose analog noise lies
between half a step and two steps, levels of 92 to 81 dB, would therefore give an idle input between about 2 and
800 000 reported runs an hour.

**24 bits.** The step is $2^{8} = 256$ times smaller, 48.2 dB, so the same rates come at levels 48.2 dB further below
full scale. The Scarlett 2i2 4th Gen's noise, measured in a loopback at 192 kHz as 110.4 dB below full scale from 20 Hz
to 20 kHz [S2] (Section 25, Table 46 and Eq. 48), gives by Eq. (258)
$\sigma/q = 5\,931\,642 \times 10^{-110.4/20} = 17.9$ steps, by Eq. (256) $p_0 = \mathrm{erf}(0.0197) = 0.0223$, and
by Eq. (257)

$$
r = 192\,000\ \mathrm{s^{-1}} \times 0.978 \times 0.0223^{11} = 1.3 \times 10^{-13}\ \mathrm{s^{-1}},
$$

about $4.5 \times 10^{-10}$ an hour. Its noise over the whole band up to 96 kHz is larger than over 20 Hz to 20 kHz,
which lowers the rate further. A 24-bit converter reaches one chance run a year only when its noise over the whole band
lies about 120 dB below a full-scale sine (5.7 steps of analog noise at 192 kHz, 121 dB and 5.1 steps at 48 kHz), and
at 130 dB it would give 22 an hour. The premise of the rule, that an interface does not give runs of exact zeros, thus
holds for 24-bit converters whose noise over the stream's band lies less than about 120 dB below a full-scale sine, and
fails for 16-bit converters unless their analog noise exceeds about 5 steps, 73 dB below a full-scale sine.

*Table 139. Chance runs of exact zeros on an idle input, from its noise level $N$ by Eqs. (258), (259), (256) and
(257): 16-bit converters at 48 kHz, and 24-bit converters at 192 kHz, which gives four times as many runs an hour as
48 kHz for the same noise in steps. The 110.4 dB row is the level measured from 20 Hz to 20 kHz; over the whole band
the noise is larger and the rate lower. The last column is one of the open cases below. Script:
`scripts_archive/e2x2_rate/fig_chance_runs.py`.*

| Converter and rate | Noise below a full-scale sine, $N$ | $\sigma/q$ (Eq. 258) | $\sigma_a/q$ (Eq. 259) | $p_0$ (Eq. 256) | Runs of more than 10 zeros an hour (Eq. 257) | Runs of 48 zeros or more an hour |
|---|---|---|---|---|---|---|
| 16-bit, 48 kHz | 81 dB | 2.07 | 2.04 | 0.193 | 1.9 | $7.4 \times 10^{-27}$ |
| 16-bit, 48 kHz | 84 dB | 1.46 | 1.43 | 0.273 | 78 | $1.0 \times 10^{-19}$ |
| 16-bit, 48 kHz | 87 dB | 1.03 | 0.994 | 0.385 | 2934 | $1.4 \times 10^{-12}$ |
| 16-bit, 48 kHz | 90 dB | 0.733 | 0.673 | 0.542 | $9.4 \times 10^{4}$ | $1.4 \times 10^{-5}$ |
| 16-bit, 48 kHz | 92 dB | 0.582 | 0.505 | 0.678 | $7.7 \times 10^{5}$ | 0.43 |
| 24-bit, 192 kHz | 110.4 dB (the Scarlett 2i2 4th Gen, measured [S2]) | 17.9 | 17.9 | 0.0223 | $4.5 \times 10^{-10}$ | $3.3 \times 10^{-71}$ |
| 24-bit, 192 kHz | 120 dB | 5.93 | 5.92 | 0.0673 | $8.2 \times 10^{-5}$ | $3.5 \times 10^{-48}$ |
| 24-bit, 192 kHz | 125 dB | 3.34 | 3.32 | 0.120 | $4.4 \times 10^{-2}$ | $3.3 \times 10^{-36}$ |
| 24-bit, 192 kHz | 130 dB | 1.88 | 1.85 | 0.213 | 22 | $2.9 \times 10^{-24}$ |

![Figure 172](figures/framework_chance_runs.png)

*Figure 172. Chance runs of exact zeros on an idle input against its analog noise in steps of the converter (Eqs. 256
and 257): the check's runs of more than 10 zeros at 48 and 192 kHz, and runs of 48 zeros or more at 48 kHz, one of the
open cases; the dotted line is one run a year. The markers place converters on the curves through Eqs. (258) and (259):
16-bit ones at 48 kHz (circle and square), 24-bit ones at 192 kHz (triangle, and the diamond for the Scarlett 2i2 4th
Gen's measured 110.4 dB [S2]). Script: `scripts_archive/e2x2_rate/fig_chance_runs.py`.*

**What the estimate leaves out.** Four things move the rates by factors that Table 139 does not show.

*Correlated noise.* Eq. (257) takes the samples as independent. For any zero-mean Gaussian noise, whatever the
correlation between its samples, the probability that eleven given samples all lie within half a step of zero is at
least the product of their single probabilities, $p_0^{11}$ (Šidák's inequality [A16, Corollary 1, Eq. (4), p. 628]).
The factor $p_0^{11}$ of Eq. (257) is thus the least that the probability of eleven zeros in a row can be for a given
$\sigma_a$, and noise whose neighbouring samples are alike, as when most of it lies at low frequencies, gives runs more
often.

*An offset.* Eq. (256) takes the noise as centred on zero. An offset $d$ moves the window of the zero code against the
noise:

$$
p_0 = \frac{1}{2}\left[\mathrm{erf}\left(\frac{q/2 - d}{\sqrt{2}\,\sigma_a}\right)
+ \mathrm{erf}\left(\frac{q/2 + d}{\sqrt{2}\,\sigma_a}\right)\right] \tag{260}
$$

At $\sigma_a = q$, an offset of two steps gives

$$
p_0 = \tfrac{1}{2}\left[\mathrm{erf}(-1.061) + \mathrm{erf}(1.768)\right] = \tfrac{1}{2}(-0.866 + 0.988) = 0.061
$$

instead of 0.383, and a rate $2.4 \times 10^{-9}$ times as large. An offset of a few steps would thus remove the chance
runs, but a converter that removes its offset with a high-pass filter keeps the noise centred, and Eq. (256) then holds
as written.

*The zero code's place.* Eq. (256) takes the zero code as centred on zero. A converter whose zero code spans 0 to $q$
gives $p_0 = \tfrac{1}{2}\,\mathrm{erf}\left(q/(\sqrt{2}\,\sigma_a)\right) = 0.341$ at $\sigma_a = q$ instead of 0.383,
and a rate 0.30 times as large; the estimates are good to such factors and no better.

*The sample format.* The step that counts is the converter's, not the format's. A 16-bit converter whose samples arrive
in a wider format, 24 or 32 bits or floating point (a shared-mode stream on Windows carries the mix format, normally
32-bit float, Section 4, Table 3), keeps its step of $2^{-15}$, and a gain applied on the way keeps zero at zero. A
choice keyed to the stream's format (`FMT_I16`) would therefore not reach every 16-bit converter; the step can instead
be read off the samples, for example as the smallest non-zero magnitude over a second of an idle input.

**Open until a 16-bit interface is at hand.** When one is, its idle noise over the whole band, unweighted, at the gain it
will be used with, turned into steps by Eqs. (258) and (259), places it in Table 139 and Figure 172; or, more directly,
its inputs left idle for an hour with the program running give the count of zero runs on the Input panel, which is the
measurement itself. The cases, none chosen (Table 17):

- leave the rule as it is, and take the warnings that an idle 16-bit input gives as known;
- ask for a longer run when the step is $2^{-15}$: runs of 48 zeros or more fall to one a year at 0.64 steps of analog
  noise, 90.4 dB at 48 kHz (Figure 172), but let insertions shorter than 48 frames pass, up to seven packets at 48 kHz;
- leave converters with a step of $2^{-15}$ out of the check, found by the stream's format or by the step read off the
  samples;
- a level condition, which the user left out for every converter (Section 71.1), taken up again for 16 bits.
