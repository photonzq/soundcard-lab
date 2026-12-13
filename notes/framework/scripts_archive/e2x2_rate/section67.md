## 67. Two hours at 192 kHz on the E2x2 without a slip of the alignment

Section 65.4 found that the output-to-input alignment of the E2x2 can slip by two USB packets, and Section 24.6 that
the lock-in's phase can step. Every measurement that relies on a fixed alignment, a single-channel frequency response,
a lock-in phase or the offset of Section 24.5, is only as good as the time the alignment holds. This section analyses a
lock-in record of 2.15 h taken with the program running on the E2x2 at 192 kHz. It uses the protocol of Section 53
(`scripts_archive/lockin_gain_stability.py`), extended by a search for steps in the phase and a figure of the phase
over the whole record.

### 67.1 The record is one stream of 7735 s, never reopened

The program ran on the Linux computer of Section 65 with both streams of the E2x2 in exclusive mode at 192 kHz; it was
started once and the streams were not reopened during the record. Demodulators 1 and 2 read inputs 1 and 2 at 1 kHz
with four filter sections of $\tau = 0.1$ s at 10 Sa/s. The levels were $-20.72$ and $-20.97$ dBFS ($R$ = 0.065102
and 0.063228 FS rms). The Lock-in page's history covers 237.6 to 7972.1 s of the lock-in stream, 77 346 frames over
7735 s with no frame missing. The file does not record which outputs played the tone. The record, the protocol's
printed output and the fit of Section 67.3 are in `research_records/lockin_stability/`.

### 67.2 The phase never stepped, and the alignment held to a fraction of a nanosecond

Figure 164 shows both phases over the record. The step search of Section 53, applied to the phase, takes at each frame
the mean over the 2 s after it (from 0.5 s on) minus the mean over the 2 s before it (to 0.5 s before), less the drift
over that spacing, and calls a step any local extreme beyond five robust standard deviations of that statistic. It found
none in either phase or in their difference. The thresholds were 1.01 µrad (input 1), 1.03 µrad (input 2) and 1.71 µrad
(the difference), and the largest values 0.68, 0.96 and 1.44 µrad.

Eq. (252) inverted gives the change of the alignment, in frames, that a phase step $\Delta\theta$ (rad) at the frequency
$f$ means at the sampling rate $f_s$:

$$
\Delta N = \frac{\Delta\theta \, f_s}{2\pi f} . \tag{255}
$$

With the larger threshold, $\Delta\theta = 1.03$ µrad, $f_s = 192$ kHz and $f = 1$ kHz, Eq. (255) gives
$\Delta N = 1.03 \times 10^{-6} \times 192\,000 / (2\pi \times 1000) = 3.1 \times 10^{-5}$ frames, or 0.16 ns: no lasting
change of the alignment larger than that occurred in 7735 s. A slip of two packets, 48 frames, would have stepped the
phase by $-90^\circ$, 1.5708 rad, $1.5 \times 10^{6}$ times that threshold. Over the record the phases moved smoothly,
by 5.81 µrad on input 1 (from $+6.19$ to $+12.00$ µrad) and 6.95 µrad on input 2, which Eq. (255) turns into
$5.81 \times 10^{-6} / (2\pi \times 1000) = 0.92$ ns and 1.11 ns of delay. The two phases drifted together, by $+38.2$
and $+44.0$ nrad/min with a correlation of 0.96, and their difference by $-5.8$ nrad/min.

Once running, the streams therefore held their alignment for 2.15 h. The record does not cover the stream's first
237.6 s, and both slips seen so far came soon after the streams were opened: the FRA run's within about a minute after
the page had reopened both streams at 192 kHz (Section 65.4), the lock-in run's 26.8 s after its stream started
(Section 24.6). Whether slips happen only in the first minutes after an opening is open; records that start with the
stream, repeated over several openings, would tell; Section 69.3 has five such records.

![Figure 164](figures/framework_lockin_stab_phase_e2x2_192k.png)

*Figure 164. The phase of demodulators 1 and 2 and their difference over the 7735 s of the record, the E2x2 at
192 kHz, 1 kHz, four filter sections of $\tau = 0.1$ s, 10 Sa/s. No lasting step; a slip of two USB packets would step
the phase by $-90^\circ$. Script: `scripts_archive/lockin_gain_stability.py`.*

### 67.3 The level's floor is a gain fluctuation; the phase carries a line with a period of 114 s

Figure 165 shows the levels. Input 1 falls by about 700 ppm over the record, steeply at first ($-2349$ ppm/h over the
first 100 s, $+448$ ppm/h over the last 100 s), input 2 by about 300 ppm; neither level stepped (thresholds 10.3 and
10.2 ppm). Figure 166 shows one minute with each trace's straight line removed, and Figure 167 the Allan deviations.
Table 132 compares the record with the first one of Section 53.

*Table 132. The two lock-in records through the E2x2 at 1 kHz with four filter sections of $\tau = 0.1$ s.*

| Quantity | First record (Section 53) | This record |
|---|---|---|
| Setup | Headphone output to the instrument inputs; sample rate not recorded | 192 kHz, exclusive (Section 65) |
| Levels | $-1.57$, $-1.53$ dBFS | $-20.72$, $-20.97$ dBFS |
| Length | 600 s | 7735 s |
| Drift of the level, straight line over the record | $-700$ ppm/h, common to both | $-290$ and $-160$ ppm/h, falling as the interface warms |
| Allan deviation of the level near 1 s | 0.97 and 1.32 ppm at 1.1 s | 1.05 and 1.08 ppm at 0.9 s, 1.14 and 1.15 ppm at 1.3 s |
| Allan deviation of the phase near 1 s and 10 s | 24 and 15 nrad, 29 and 23 nrad | 131 and 73 nrad, 169 and 96 nrad |
| Short excursions of the level beyond six robust standard deviations | 2 and 14 in 600 s | 13 and 3 in 7735 s |
| Lasting steps | Input 2's level, $-14.3$ ppm; the phase not searched | None, in the levels or the phases |

The level's floor near 1 s is about the same in both records although the second record's signal is 19.2 dB smaller,
so that floor is a relative fluctuation of the gain, not a noise added to the signal. The phase deviation at 1 s grew
5.5 times on input 1 (131 against 24 nrad) and 5.8 times on input 2 (169 against 29 nrad). A noise added to the signal
alone would give a phase deviation $\sigma_\theta = \sigma_n / R$ for a noise $\sigma_n$ in quadrature with the
signal's amplitude $R$, so it would grow with $0.590 / 0.0651 = 9.1$. The records also differ in the output used, so
the smaller growth is not attributed further.

The phase deviation has a bump near 35 s on both inputs and on their difference (Figure 167, right). The phases'
spectra (Welch, Hann, 16 384 frames) hold one line between 4 and 50 mHz that stands 124 to 195 times above the band's
median, at 8.5 mHz, and a least-squares sinusoid with a smooth drift (`scripts_archive/e2x2_rate/phase_line_fit.py`)
puts it at 8.78 mHz, a period of 114 s, with 90 nrad on input 1 and 121 nrad on input 2, nearly opposite in phase
($196^\circ$ apart), so that the difference carries 209 nrad. A change of a delay or a clock that both inputs share
turns both phases the same way, so this line is not one; a small signal added at a frequency 8.78 mHz from 1 kHz would
modulate the level by the same relative amount, about 0.1 ppm, which the level's flicker (5 ppm rms about the fitted
drift) hides. The line's cause is open.

![Figure 165](figures/framework_lockin_stab_record_e2x2_192k.png)

*Figure 165. The levels of inputs 1 and 2 relative to their means, and their ratio, over the record of Figure 164. The
shaded minute is drawn in Figure 166. Script: `scripts_archive/lockin_gain_stability.py`.*

![Figure 166](figures/framework_lockin_stab_minute_e2x2_192k.png)

*Figure 166. One minute of the record, from 5027 s, each trace with its own straight-line fit over the minute removed:
the levels (ppm) and the phases (µrad) on one scale. Script: `scripts_archive/lockin_gain_stability.py`.*

![Figure 167](figures/framework_lockin_stab_adev_e2x2_192k.png)

*Figure 167. Overlapping Allan deviation (Eq. 216) of the level (left) and of the phase (right) of inputs 1 and 2, of
the ratio of the two levels and of the difference of the two phases; dashed, the levels with their straight-line drift
removed; dotted, the common drift's $|D|\,\tau/\sqrt{2}$ (Eq. 217); shaded, the averaging times the lock-in's filter
shapes. Error bars: 68 % intervals with the degrees of freedom of flicker noise [N1, Table 5, p. 40]. Script:
`scripts_archive/lockin_gain_stability.py`.*
