## Excitation from elsewhere: the averages per FFT bin {#sec:fr-external}

With no output ticked, or with the External trigger given more than one hit, the program plays nothing and measures
a device excited by something else: a shaker on another generator, the device's own operation, an impact hammer. Its
two inputs are cut into records, transformed, and averaged at every FFT bin $k$ of the band from Start to Stop,

$$
G_{xx}[k] = \frac{1}{m}\sum_{i=1}^{m} \lvert X_i[k]\rvert^2 , \qquad
G_{yy}[k] = \frac{1}{m}\sum_{i=1}^{m} \lvert Y_i[k]\rvert^2 , \qquad
G_{xy}[k] = \frac{1}{m}\sum_{i=1}^{m} \overline{X_i[k]}\,Y_i[k] ,
$$ {#eq:fr-x-averages}

with $x$ the Reference input, the signal that excites the device, and $y$ the Response input. $H_1$, $H_2$ and the
coherence follow from these as from the stepped sine's segments in [@eq:fr-h12], their biases as in [@eq:fr-h12-bias];
the averages are Herlufsen's over $n_d$ records [@herlufsen1984, Eqs. (2.4), (2.5) and (2.7), pp. 8 and 9], here at
every bin rather than at one test frequency. The program's own Hann segments, overlap and linear mean are SciPy's
defaults for `welch` and `csd`, with each segment's mean removed [@scipy_spectral].

### Running free

The Stepped sine with no output ticked runs free. Each segment is the power of two of samples at or above the Minimum
dwell times the sample rate, at most $2^{18}$ (5.461 s at 48 kHz), weighted by the periodic Hann window, and the
segments start half a segment apart, so that the bins lie $f_s/n_\mathrm{fft}$ apart: 5.859 Hz for a Minimum dwell of
100 ms at 48 kHz, which rounds up to 8192 samples. The run averages until Cancel and keeps the average. Two segments
half a segment apart share half their samples, and under the Hann window their powers correlate by
$\rho = \mathrm{OC}(N/2)^2 = 1/36$ ([@sec:spectrum-overlap]): from $w_n = \sin^2(\pi n/N)$,

$$
\mathrm{OC}\!\left(\tfrac{N}{2}\right)
= \frac{\sum_{n=0}^{N/2-1} \sin^2(\pi n/N)\cos^2(\pi n/N)}{\sum_{n=0}^{N-1} \sin^4(\pi n/N)}
= \frac{N/16}{3N/8} = \frac{1}{6} ,
$$ {#eq:fr-x-oc}

and segments a whole segment or more apart share nothing. The average of $m$ segments in one unbroken run is then
worth, by [@eq:spec-meq-equal],

$$
M = \frac{m}{1 + 2\left(1 - 1/m\right)/36} = \frac{m}{1 + \left(1 - 1/m\right)/18} \;\to\; \frac{18}{19}\,m ,
$$ {#eq:fr-x-equivalent}

independent ones: $10/1.05 = 9.52$ for ten segments, and 0.947 of a segment each in a long run, which still gives
$2 \times 18/19 = 1.89$ independent segments per segment length of input, against 1 without overlap. A break in the
input (a gap, a discontinuity, a new session of the device, samples lost) drops the segment being filled and starts
a new run after it, and a segment in which either input reaches 0.999 FS is left out of the average; runs apart from
each other count as independent, so that for runs of $r_j$ segments, $m = \sum_j r_j$,
$M = m^2/\sum_j \left(r_j + (r_j - 1)/18\right)$.

**The delay.** A response that lags its excitation by $\tau$ pairs part of each response segment with excitation
outside its own segment, and lowers the coherence of white noise to about

$$
\hat\gamma^2 \approx \left(1 - \frac{\tau}{T}\right)^2 \gamma^2
$$ {#eq:fr-x-delay}

for segments of length $T$ [@herlufsen1984, p. 24, after his Ref. 4]: a sound's 10 ms through 3.4 m of air in
segments of 0.1 s reads at most $0.9^2 = 0.81$ for a perfect device. The Delay (ms) field holds the reference back by
that time before the segments are cut, its whole samples by a delay line and the fraction of a sample left as a phase
$e^{2\pi i f\delta/f_s}$ at each bin, so that each response segment meets the excitation that caused it. A delay of
$k/f_s$ seconds is taken as exactly $k$ samples. The correlation page shows the delay as the lag of the
cross-correlation's peak.

**The signal-to-noise ratio of the average.** With the response $Y_i = H X_i + N_i$ and noise $N_i$ at the output,
unrelated to the excitation, $H_1$'s error is $\sum_i \overline{X_i} N_i / \sum_i \lvert X_i\rvert^2$, whose mean
square for given records is $G_{NN}/\sum_i \lvert X_i\rvert^2 = G_{NN}/(m\,G_{xx})$. [@eq:fr-snr] then gives
$m\,\lvert H\rvert^2 G_{xx}/G_{NN} = m\,G_{VV}/G_{NN}$, with $G_{VV} = \lvert H\rvert^2 G_{xx}$ the output's power
linear in the input; and with noise at the output only, $\gamma^2 = G_{VV}/(G_{VV} + G_{NN})$
[@herlufsen1984, Eq. (4.15), p. 30], so that $G_{VV}/G_{NN} = \gamma^2/(1 - \gamma^2)$. The SNR row is

$$
\mathrm{SNR}(f) \approx M\,\frac{\gamma^2(f)}{1 - \gamma^2(f)} ,
$$ {#eq:fr-x-snr}

with $M$ of [@eq:fr-x-equivalent] for the segments' count, on the scale of the other methods' rows: a coherence of 0.99
over $M = 10$ gives 990, 30.0 dB, and a gain that scatters by $8.686/\sqrt{2 \times 990} = 0.20$ dB
([@eq:fr-snr-sigma]). Two cautions go with it. With a random excitation the segments' energies vary, and the expected
error puts $M - 1$ in place of $M$, 0.46 dB less at $M = 10$ and 0.04 dB at $M = 100$. And two signals with nothing in
common read $\mathrm{E}[\hat\gamma^2] = 1/M$, as in [@eq:fr-coh-bias], which [@eq:fr-x-snr] turns into
$M/(M - 1)$, about 0 dB: a bin whose response is noise reads near 0 dB, as [@eq:fr-snr] does when the error is as large
as the response. With one segment the coherence is 1 whatever the signals, so the coherence and the SNR are left
empty until two segments are averaged. The SNR is bounded to −30 dB and 200 dB, as the stepped sine's.

### A record per hit

The External trigger with more than one hit averages one record per hit. The trigger is the Reference input, the force,
crossing the Trigger level, armed by a sample on the other side first; the record runs from 0.1 s before the crossing
to the Decay tail after it, and the Trigger timeout counts from the start and again from each hit. Each input's offset,
the mean of the first half of those 0.1 s, is taken out first, since an offset under a window is a pulse of the
window's shape and adds to the lowest bins. The force is then weighted by a force window and the response by an
exponential window, and the record, padded with zeros to a power of two, is averaged as in [@eq:fr-x-averages], each
hit counting as one independent record: $M = m$.

The force window keeps the force's pulse and nothing else, so that the noise before and after the hit stays out
[@herlufsen1984, p. 52]. With $c$ the crossing's sample, the pulse's end $e$ is the first sample after its peak at
which the force is at most a tenth of the peak, and $m = e - c$; the window is 1 from $c - m$ to $e + m$, with half a
cosine over $m$ samples at either side and 0 beyond. A record in which the force reaches the Trigger level again after
its window holds a second hit and is left out, as is a record in which an input reaches 0.999 FS, or one that could
not be read whole; the result line counts them.

The exponential window weights the response by $e^{-t/\tau_w}$ from the crossing on, $\tau_w$ being the Window time
constant (s), and by 1 before it, so that it changes nothing at the hit. A lightly damped structure still ringing at
the end of the Decay tail would be cut off there, spreading each resonance over the neighbouring bins; the window lets
it die away within the record and gives the noise late in the record less weight. It multiplies the impulse response
by $e^{-t/\tau_w}$, which turns $H(s)$ into $H(s + 1/\tau_w)$: every pole and zero moves by $-1/\tau_w$, and a mode at
$f_0$ is measured with the decay rate and the damping ratio

$$
\hat\sigma = \sigma + \frac{1}{\tau_w} , \qquad \hat\zeta = \zeta + \frac{1}{2\pi f_0\,\tau_w}
$$ {#eq:fr-x-window}

[@herlufsen1984, pp. 52 and 53]. The correction holds while the structure's own damping is not small beside the
window's [@herlufsen1984, p. 53]: $\tau_w$ not short beside the mode's own decay time $1/\sigma$. A fifth of the Decay
tail leaves the response 0.7 % of its weight at the record's end. The curve fit's "Q, window out" column moves each
fitted root back by $1/(2\pi\tau_w)$ in its real part, the roots being in hertz ([@sec:fra-page-fit]); for a mode at
200 Hz with $\zeta = 0.01$ and $\tau_w = 0.2$ s the fit reads $Q = 35.8$ and the column the mode's
$Q = 1/(2\zeta) = 50$.

The coherence cannot warn of the leakage the windows leave: the hits repeat, so each record's leakage is alike and is
averaged like the response [@herlufsen1984, p. 53]. A coherence near 1 at the resonances says that the hits were
consistent, not that the windows were right.
