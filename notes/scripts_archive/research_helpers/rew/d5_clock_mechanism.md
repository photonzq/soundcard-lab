- **How the adjustment is found and applied, in the developer's words.**
  - With the acoustic reference: "There are two timing signals, both from the reference speaker", and "REW uses the time between the signals to work out the difference between the replay and record clock rates." [S29, post 86602, 21 Dec 2022]. Each signal is the 5 kHz to 20 kHz sweep of about 700 ms (D.4).
  - Only the ratio of the two clocks is found: "all that can be determined is how the clocks relate to each other" [S29, post 86619].
  - With a loopback: "the loopback signal is analysed to calculate any clock adjustment required". Also: "It may not be possible to calculate the adjustment if the input doesn't have good low frequency extension", and the acoustic reference can then be used instead [S28, 7 Jul 2019].
  - What the correction repairs: "That doesn't have much effect on the frequency response magnitude", but "it will affect the phase response and the appearance of the impulse response" [S29, post 86617].
  - The manual adjustment is a slider from −500 to +500 ppm with a live preview, applied again for more. The help warns that "clock adjustment is a computationally intensive task", and it is "enabled for log sweep measurements made with REW V5.20 beta 2 or later" [BH:graph_impulse.html].
  - When the second signal is missed: "If the second timing chirp is intermittent it is possible something in the replay path is truncating the output" [S30, post 83699, 7 Oct 2022]. The same code finds the signals in live and in imported sweeps [S30, post 91362, 6 May 2023].
  - On a loopback through two devices, the developer pointed to the measurement's Info panel, which "will show any clock adjustment (in ppm)", and wrote: "It is generally best to use the same device for input and output when making stepped sine measurements." [S31, 19 May 2021].
  - The limits moved. In the V5.20.14 early-access builds a warning above 200 ppm was added on 8 January, and on 25 January "The maximum clock adjustment has been reduced to 400 ppm, adjustments larger than 200 ppm are likely to be due to dropouts" [S11]. The year is 2023: the thread ran from October 2022 to November 2023. V5.30's 250 ppm warning and V5.30.9's 1500 ppm limit followed (above).
  - Not published: how the time between the two signals is measured, how the loopback is analysed and why its sweep must cover 1 kHz to 10 kHz, and whether the correction resamples the capture or corrects the phase.

**What a clock difference does to a log sweep (my analysis, not the developer's).** REW measures with an exponential (log) sweep. Write it as $x(t) = \sin\bigl(2\pi f_1 L\,(e^{t/L} - 1)\bigr)$ for $0 \le t \le T$, with $L = T/\ln(f_2/f_1)$, so that the frequency $f$ is played at

$$
\tau(f) = L \ln\frac{f}{f_1}. \tag{1}
$$

Let the capture's clock run $1 + \varepsilon$ times as fast as the replay's. On the program's nominal time axis the recording is then the played sweep stretched by $1 + \varepsilon$, $y(t) = x\bigl(t/(1 + \varepsilon)\bigr)$, after the path's delay. Its instantaneous frequency at $t$ is $f_1 e^{t/((1 + \varepsilon)L)}/(1 + \varepsilon)$, so the frequency $f$ arrives at $t_\mathrm{c}(f) = (1 + \varepsilon)\bigl(\tau(f) + L\ln(1 + \varepsilon)\bigr)$. Deconvolution with the nominal sweep places each frequency at the time it arrived less the time it was played (the stationary-phase picture of the sweep), so the impulse response gains, to first order in $\varepsilon$, the delay

$$
\Delta t(f) = t_\mathrm{c}(f) - \tau(f) \approx \varepsilon\,\bigl(\tau(f) + L\bigr). \tag{2}
$$

The term $\varepsilon L$ is a delay common to every frequency, which a timing reference or the impulse's peak takes up. The term $\varepsilon\,\tau(f)$ grows with the logarithm of the frequency, and it is what spreads the impulse response. Take a 256k sweep at 48 kHz from 20 Hz to 20 kHz: $T = 262\,144/48\,000 = 5.461$ s and $L = 5.461/\ln 1000 = 0.791$ s. At 100 ppm, Eq. (2) gives 388 µs at 1 kHz and 570 µs at 10 kHz, so 10 kHz arrives 182 µs, 8.7 samples, after 1 kHz. That is a phase of $2\pi \times 10^4 \times 182 \times 10^{-6} = 11.4$ rad at 10 kHz, and $\varepsilon T = 546$ µs across the whole sweep (Figure 1). The magnitude barely moves, since each frequency is only re-timed and its level changes by a fraction of order $\varepsilon$, under 0.001 dB at 100 ppm. That matches the developer's remark. Eq. (2) also shows why longer sweeps suffer more, since $\Delta t$ scales with $L$ and so with $T$.

![Figure 1](../figures/rew_clock_drift.png)

*Figure 1. The extra delay that Eq. (2) puts on each frequency of a log sweep, for clock differences of 20 and 100 ppm, with a 256k sweep at 48 kHz from 20 Hz to 20 kHz. The dots mark the two frequencies of REW's loopback rule. My illustration, from `scripts_archive/fig_rew_clock_drift.py`; REW's own method is not published.*

**How the two estimates can work (my analysis).** With two markers, REW plays the first and the second $N_\mathrm{p}$ replay samples apart, a number it knows because it writes the output. It finds them $N_\mathrm{c}$ capture samples apart by correlating the recording with the 5 to 20 kHz chirp. The path's delay is the same for both markers, so it cancels:

$$
1 + \varepsilon = \frac{N_\mathrm{c}}{N_\mathrm{p}}, \qquad
\sigma_\varepsilon = \frac{\sqrt{2}\,\sigma_t}{T_\mathrm{sep}}, \tag{3}
$$

with $\sigma_t$ each marker's timing scatter and $T_\mathrm{sep}$ the time between the markers. That time is about 7 s for a 256k sweep at 48 kHz, being the sweep's 5.46 s, the first marker's 0.7 s and the gaps (my estimate). A user's UMIK-2 read 19.1 to 19.2 ppm in every sweep once a USB problem was fixed [S12, another user, 17 May 2024]. A scatter of 0.1 ppm over 7 s needs each marker within $0.1 \times 10^{-6} \times 7/\sqrt{2} = 0.49$ µs, 0.024 samples at 48 kHz, which a correlation peak interpolated between samples can give. Eq. (3) also explains the dropout warnings. Frames lost between the markers add to $N_\mathrm{c} - N_\mathrm{p}$ as if the clock were off, by $B/(T_\mathrm{sep} f_s)$ for $B$ lost frames. One lost buffer of 512 frames therefore reads as $512/(7 \times 48\,000) = 1524$ ppm, and one of 256 as 762 ppm, while the clean readings in S12 were 19.2 and 28.8 ppm. That is why REW treats more than 200 to 250 ppm as a likely dropout and caps the correction.

A loopback is a pure delay, so by Eq. (2) any change of its delay with frequency comes from the clocks. Its delay measured at two frequencies $f_a < f_b$, divided by the time the sweep took between them, gives

$$
\varepsilon = \frac{\Delta t(f_b) - \Delta t(f_a)}{\tau(f_b) - \tau(f_a)}
= \frac{\Delta t(f_b) - \Delta t(f_a)}{L \ln(f_b/f_a)}. \tag{4}
$$

REW's rule that the sweep start below 1 kHz and end above 10 kHz reads as $f_a = 1$ kHz and $f_b = 10$ kHz, a decade that the example sweep crosses in $L \ln 10 = 1.82$ s, 182 µs per 100 ppm. It also explains the remark on low-frequency extension, because the loopback's own group delay at $f_a$ enters the numerator of Eq. (4). A first-order high-pass at $f_c$ delays the frequency $f$ by $f_c/\bigl(2\pi(f^2 + f_c^2)\bigr)$: 1.59 µs at 1 kHz for $f_c = 10$ Hz and 15.8 µs for $f_c = 100$ Hz. Those delays bias Eq. (4) by $-0.87$ and $-8.6$ ppm. This is my reading of the rule; REW's own analysis is not published.

**How the correction can be applied (my analysis).** Two ways fit what is published. Neither is confirmed.

- **Resampling the capture** by $1/(1 + \varepsilon)$, then deconvolving again. This undoes the stretch exactly, for every part of the response. On a capture of several seconds it is costly, which fits "computationally intensive".
- **Multiplying the transfer function** by $e^{\,\mathrm{i}2\pi f\,\varepsilon(\tau(f) + L)}$, the inverse of Eq. (2). This changes the phase alone, which fits the help's "magnitude is not affected". It needs the sweep's law, which fits the restriction to log sweeps.

The manual adjustment's limit to measurements made with V5.20 beta 2 or later suggests that from then on REW keeps something the correction needs, but which of the two it uses is not published.
