## 155. Between the samples: the scope's trace and the meters' peaks from a band-limited reconstruction

The user reported that the scope display has neither a sinc interpolation nor equivalent-time sampling, so that the
trace at short time bases looks ugly and a trace of a high-frequency signal at longer time bases can show a strong
moiré. The user asked for possible solutions, an efficient interpolation algorithm, and when it should take over: the
page should offer it as an option, on by default at short time bases. As a first step the user asked for a dots display,
which was built: the Scope panel's list Draw offers Lines or Dots (`interfaces.md` Section 9.13). The user then asked to
weigh the operation costs of every reconstruction filter. Next, the user pointed out that the ITU's discussion of peak
meters applies to the Meters page too: its peak readings should offer oversampling, or a more efficient method, set
behind a gear button. Finally the user ruled that only the Meters page needs to use the 4× interpolation, the parabola
or another method, and that everything else may keep showing raw samples, for performance. This section reads the code
paths, measures what the trace and the meters miss, prices each reconstruction filter and each place it could run, and
sets out the designs as cases for the user. Nothing in the code changed for it beyond the dots.

### 155.1 The scope draws straight lines between samples at short spans and the samples' extremes at long ones

The Scope panel sends `pixels`, the plot's width in device pixels, and the gateway asks the engine for at most twice as
many values per channel (`2 * pixels` in `gateway/src/main_page.cpp`, at most `kScopePoints` = 131072, the scope slot's
size). The engine's `publish_scope_values` (`engine/src/live.cpp`) sends the trace's $F$ frames as they are while $F$ is
no more than that; beyond it, it sends one minimum-maximum pair of the raw samples for each pixel column, pair $j$
covering frames $\lfloor jF/P \rfloor$ to $\lfloor (j+1)F/P \rfloor$ of $P$ pairs, with the flag `RESF_MINMAX`. The
page's `scopePath` (`frontend/web/plot.js`) joins the samples by straight lines, or draws each pair as a vertical stroke
joined to the next, and with Dots draws each value as a square of 2 px. The persistence picture
(`engine/src/persistence.h`) counts the same samples: per record, each column from its lowest to its highest level; per
sample, each interval's straight line. The trigger is already placed between samples: the engine interpolates the
crossing, the page draws sample $i$ at $x_0 + i\,\Delta x$, and the triggered average (Section 52) resamples every
record with the windowed sinc of Eq. (211). The page's measurements read the raw frames in the gateway. Figure 454 draws
the path.

![Figure 454](figures/framework_scopeint_now.png)

*Figure 454. Case A, as now: the engine sends the span's samples, or each column's raw minimum and maximum at long
spans; the page joins them or dots them, and the persistence counts the same samples' lines and extremes. Short spans
show straight lines instead of the waveform; at long spans the raw extremes miss peaks between samples, which beat into
a moiré. From `scripts_archive/fig_scope_interp.py`.*

With $W$ the plot's width in pixels, the span holds $s = F/W$ frames per pixel, which sets what the page receives. While
$s < 1$ the samples are farther apart than a pixel, and the straight lines between them show as a polygon. At a 0.5 ms
span at 48 kHz, 24 samples lie on 1200 px, one every 50 px. While $1 \le s \le 2$ the page still has every sample, one
or two per pixel. Above $s = 2$ it has only the pairs. Figure 455 shows the first case: a 15.37 kHz tone has 3.1 samples
per period, and the lines between them cut every peak and trough. The band-limited signal that the samples stand for is
read between them by the windowed sinc of Eq. (211) at any time $t$ (in frames):

$$
\begin{aligned}
y(t) &= \sum_{k=-H+1}^{H} x\bigl[\lfloor t \rfloor + k\bigr]\, h(k - \mu) , \\
\mu &= t - \lfloor t \rfloor ,
\end{aligned} \tag{545}
$$

with $H = 16$ (32 taps) and Kaiser's $\beta = 5$ in this section. In Figure 455 it lies within $1.7 \times 10^{-4}$ FS
of the tone itself, which is the tone the samples stand for. The triggered average uses $\beta = 7$, which is flatter up
to $0.40\,f_\mathrm{s}$ but loses 0.39 dB at $0.45\,f_\mathrm{s}$ (Section 52.2). $\beta = 5$ keeps the error within
0.019 dB up to $0.40\,f_\mathrm{s}$ and within 0.038 dB up to $0.45\,f_\mathrm{s}$ (Section 155.3), which suits a trace
that should be right up to the converter's band edge.

![Figure 455](figures/framework_scopeint_short.png)

*Figure 455. A 15.37 kHz tone of 0.8 FS over 0.5 ms at 48 kHz, 24 samples on a plot 1200 px wide: the samples (dots),
the straight lines drawn now, the windowed sinc of Eq. (545) with 32 taps, and the tone itself, which the reconstruction
covers to within $1.7 \times 10^{-4}$ FS. From `scripts_archive/fig_scope_interp.py`.*

### 155.2 At long spans the samples' extremes miss the peaks between them, and the miss beats into a moiré

Above two frames per pixel each column shows the largest and smallest sample among its frames. These are not the
waveform's extremes: the peaks fall between samples, and how far they fall varies from peak to peak in a regular
pattern. Near half the sample rate the pattern is a beat. With $f = f_\mathrm{s}/2 - \delta$,

$$
\begin{aligned}
x[n] &= A\cos\Bigl(2\pi \frac{f}{f_\mathrm{s}}\, n + \varphi\Bigr) \\
&= (-1)^n A\cos\Bigl(2\pi \frac{\delta}{f_\mathrm{s}}\, n - \varphi\Bigr) ,
\end{aligned} \tag{546}
$$

so the samples' magnitudes follow $\lvert\cos(2\pi \delta n / f_\mathrm{s} - \varphi)\rvert$, which repeats every
$f_\mathrm{s}/(2\delta)$ frames. For a 23.3 kHz tone at 48 kHz, $\delta = 0.7$ kHz and the beat repeats every
$48/1.4 = 34.3$ frames. With two frames per column, the column maxima run from 0.053 to 1.000 of the amplitude
(`scripts_archive/scope_interp/scope_interp_numbers.py`, part 3).

The miss does not need a tone near $f_\mathrm{s}/2$. A tone at $f_\mathrm{s}/m$ puts its samples at only $m$ phases,
$\varphi + 2\pi k/m$, and the one nearest the peak lies within $\pi/m$ of it, so

$$
\max_k \cos\Bigl(\varphi + \frac{2\pi k}{m}\Bigr) \ge \cos\frac{\pi}{m} , \tag{547}
$$

with equality when the peak falls midway between two of them. A tone at $f_\mathrm{s}/3$ can therefore read 0.500 of its
amplitude, $-6.02$ dB, in every column however wide, and one at $f_\mathrm{s}/4$ reads $\cos(\pi/4) = 0.707$, $-3.01$ dB
(Table 366). A tone close to $f_\mathrm{s}/m$ drifts slowly through these phases, so its column maxima swing between the
bound and the amplitude: that is the moiré. Figure 456 shows it for a 15.95 kHz tone, 50 Hz below $f_\mathrm{s}/3$. Over
200 ms on 1200 columns, eight frames each, the raw tops run from 0.512 to 1.000 of the amplitude. The reconstruction's
tops run from 0.9986 to 1.0013, read at four points per frame by Eq. (545) with the largest refined by Eq. (549) below.
Wider columns do not help: over all tones up to $0.45\,f_\mathrm{s}$ the raw maximum of a column of 8, 16 or 32 frames
still falls short of the waveform's maximum in that column by up to 0.49, 0.46 and 0.44 of the amplitude, each time just
below $f_\mathrm{s}/3$.

![Figure 456](figures/framework_scopeint_moire.png)

*Figure 456. A 15.95 kHz tone of 1 FS (50 Hz below $f_\mathrm{s}/3$) over 200 ms at 48 kHz on 1200 columns of eight
frames. Top: each column's extremes from the raw samples, as now; the tops swing between 0.51 and 1.00 of the amplitude
in a beat. Bottom: each column's extremes from the reconstruction of Eq. (545) at four points per frame with the
parabola of Eq. (549); the tops lie between 0.9986 and 1.0013. From `scripts_archive/fig_scope_interp.py`.*

*Table 366. The largest sample of a column against the tone's amplitude at worst: tones at $f_\mathrm{s}/m$, whose
samples repeat $m$ phases, at any column width (Eq. 547); and over every tone up to $0.45\,f_\mathrm{s}$, the largest
shortfall of the raw column maximum against the waveform's maximum in the same column, at three widths. From
`scripts_archive/scope_interp/scope_interp_numbers.py`, part 3b.*

| Tone, column | Raw column maximum at worst (of the amplitude) | In dB |
|---|---|---|
| $f_\mathrm{s}/3$, any width | 0.500 | $-6.02$ |
| $f_\mathrm{s}/4$, any width | 0.707 | $-3.01$ |
| $f_\mathrm{s}/5$, any width | 0.809 | $-1.84$ |
| $f_\mathrm{s}/6$, any width | 0.866 | $-1.25$ |
| Any tone up to $0.45\,f_\mathrm{s}$, 8 frames a column | 0.513 (shortfall 0.487, at $0.3325\,f_\mathrm{s}$) | $-5.8$ |
| Any tone up to $0.45\,f_\mathrm{s}$, 16 frames a column | 0.536 (shortfall 0.464, at $0.3325\,f_\mathrm{s}$) | $-5.4$ |
| Any tone up to $0.45\,f_\mathrm{s}$, 32 frames a column | 0.562 (shortfall 0.438, at $0.3325\,f_\mathrm{s}$) | $-5.0$ |

The same problem has a standard treatment for peak meters. ITU-R BS.1770-4 [A21], Appendix 1 to Annex 2, describes
peak-sample meters and their "under-reading and beating of metered tones" close to integer factors of the sampling
frequency, with a 3 dB under-read for a tone at a quarter of it (p. 18). The remedy is to oversample: points $1/L$ frame
apart miss a peak by at most half their spacing, so a tone at $f$ reads at worst

$$
U_L(f) = 20 \log_{10} \cos\frac{\pi f}{L f_\mathrm{s}}\ \mathrm{dB} , \tag{548}
$$

[A21, p. 19]. At $L = 4$ and $f = 0.45\,f_\mathrm{s}$, $\cos(0.1125\pi) = 0.9382$ and $U_4 = -0.554$ dB, the first row
of the Recommendation's table (p. 20). The samples themselves are $L = 1$: $\cos(0.45\pi) = 0.156$, $-16.1$ dB.

The miss left by a few points per frame shrinks a great deal when the largest point is refined by the parabola through
it and its two neighbours, $y_{-1}$, $y_0$, $y_{+1}$, whose top is

$$
\hat{y} = y_0 - \frac{(y_{+1} - y_{-1})^2}{8\,(y_{-1} - 2y_0 + y_{+1})} . \tag{549}
$$

For a tone $A\cos\theta$ read at the phases $\theta_0 - h$, $\theta_0$ and $\theta_0 + h$, with
$h = 2\pi f/(L f_\mathrm{s})$ and the largest point $\theta_0$ within $h/2$ of the peak,
$y_{+1} - y_{-1} = -2A\sin\theta_0 \sin h$ and $y_{-1} - 2y_0 + y_{+1} = -4A\cos\theta_0 \sin^2(h/2)$. With
$\sin h = 2\sin(h/2)\cos(h/2)$, Eq. (549) gives $\hat{y} = A\cos\theta_0 + A\sin^2\theta_0 \cos^2(h/2)/(2\cos\theta_0)$.
The worst place is $\theta_0 = h/2$, the peak midway between two points, where

$$
\begin{aligned}
\frac{\hat{y}}{A} &= \cos\frac{h}{2}\left(1 + \frac{1}{2}\sin^2\frac{h}{2}\right) , \\
h &= \frac{2\pi f}{L f_\mathrm{s}} .
\end{aligned} \tag{550}
$$

At $L = 4$ and $f = 0.45\,f_\mathrm{s}$, $h/2 = 0.3534$ rad, $\cos(h/2) = 0.9382$ and $\sin^2(h/2) = 0.1198$, so
$\hat{y}/A = 0.9382 \times 1.0599 = 0.9944$, $-0.049$ dB against $-0.554$ dB for the largest point alone. The parabola
never reads a tone above its peak:
$\hat{y} - A = -A(1 - \cos\theta_0)\bigl[\sin^2(h/2)(1 + \cos\theta_0) - (1 - \cos\theta_0)\bigr]/(2\cos\theta_0)$, and
the bracket is at least $2\sin^2(h/4)\bigl(4\cos^4(h/4) - 1\bigr) \ge 0$ for every tone below $f_\mathrm{s}/2$. A search
over the peak's place in `scripts_archive/scope_interp/scope_interp_numbers.py` (part 2) agrees with Eq. (550) to the
fourth decimal in dB. Table 367 and Figure 457 give both bounds for $L$ = 1, 2, 4 and 8.

*Table 367. The true peak of a tone missed at worst, in dB, read at points $1/L$ frame apart: the largest point (Eq.
548, before the slash) and the parabola through it and its neighbours (Eq. 550, after it). $L = 1$ is the samples
themselves. From `scripts_archive/scope_interp/meter_peak_numbers.py`, part 3.*

| $L$ | $f = 0.05\,f_\mathrm{s}$ | $0.10\,f_\mathrm{s}$ | $0.20\,f_\mathrm{s}$ | $0.25\,f_\mathrm{s}$ | $0.40\,f_\mathrm{s}$ | $0.45\,f_\mathrm{s}$ |
|---|---|---|---|---|---|---|
| 1 | $-0.108$ / $-0.002$ | $-0.436$ / $-0.031$ | $-1.841$ / $-0.457$ | $-3.010$ / $-1.072$ | $-10.200$ / $-6.960$ | $-16.113$ / $-12.663$ |
| 2 | $-0.027$ / $-0.0001$ | $-0.108$ / $-0.002$ | $-0.436$ / $-0.031$ | $-0.688$ / $-0.074$ | $-1.841$ / $-0.457$ | $-2.379$ / $-0.717$ |
| 4 | $-0.007$ / $0.0000$ | $-0.027$ / $-0.0001$ | $-0.108$ / $-0.002$ | $-0.169$ / $-0.005$ | $-0.436$ / $-0.031$ | $-0.554$ / $-0.049$ |
| 8 | $-0.002$ / $0.0000$ | $-0.007$ / $0.0000$ | $-0.027$ / $-0.0001$ | $-0.042$ / $-0.0003$ | $-0.108$ / $-0.002$ | $-0.136$ / $-0.003$ |

![Figure 457](figures/framework_scopeint_underread.png)

*Figure 457. The true peak of a tone missed at worst against its frequency, read at the samples and at two and four
points per frame: the largest point (solid, Eq. 548) and the parabola through it and its neighbours (dashed, Eq. 550);
dots, a search over the peak's place at four points per frame. From `scripts_archive/fig_scope_interp.py`.*

These bounds are for a single peak: a transient, or a tone whose peaks keep their place against the samples. A tone that
drifts against the samples is read over many peaks at many places, and a long enough window catches one near its top (p.
19). On the scope a column is too short a window for a tone near $f_\mathrm{s}/m$, whose phases drift slowly, and the
moiré is that under-read changing from column to column.

### 155.3 The reconstruction filters, their accuracy and their cost

Every filter that reads the samples between them computes a weighted sum of $T$ samples per point, $T$ multiply-adds
(MACs). Its error for a component at frequency $f$ is $\lvert G(f, \mu) - 1 \rvert$ of Eq. (212), the largest over the
shift $\mu$; it counts gain and phase together, as a fraction of the component's amplitude. An error $e$ changes the
amplitude by at most $-20\log_{10}(1 - e)$ dB: 0.019 dB for $e = 2.13 \times 10^{-3}$ and 0.038 dB for
$4.37 \times 10^{-3}$. Table 368 lists the filters from the straight lines drawn now to Kaiser-windowed sincs of 8 to 64
taps, with $\beta$ the best of a scan up to $0.45\,f_\mathrm{s}$. For a column's true extremes at four points per frame,
the fourth point is the sample itself, so a frame costs $3T$; the last column gives that cost for every frame at 48 kHz.

*Table 368. Reconstruction filters: taps $T$, the largest error $\lvert G - 1 \rvert$ of Eq. (212) over the shift up to
$0.40\,f_\mathrm{s}$ and up to $0.45\,f_\mathrm{s}$ (in brackets, in dB below the component), and the multiply-adds per
point, per frame at four points per frame, and per second for every frame of one channel at 48 kHz. From
`scripts_archive/scope_interp/scope_interp_numbers.py`, part 1.*

| Filter | $T$ | Error up to $0.40\,f_\mathrm{s}$ | Error up to $0.45\,f_\mathrm{s}$ | MACs a point | MACs a frame, 4 points | Millions a second |
|---|---|---|---|---|---|---|
| Straight lines, as now | 2 | 0.69 ($-3.2$) | 0.84 ($-1.5$) | 2 | 6 | 0.29 |
| Catmull-Rom cubic | 4 | 0.55 ($-5.2$) | 0.77 ($-2.3$) | 4 | 12 | 0.58 |
| Lanczos-3 | 6 | 0.36 ($-8.9$) | 0.65 ($-3.7$) | 6 | 18 | 0.86 |
| Lanczos-4 | 8 | 0.21 ($-13.7$) | 0.55 ($-5.2$) | 8 | 24 | 1.15 |
| Kaiser sinc, $H = 4$, $\beta = 0$ | 8 | 0.18 ($-14.7$) | 0.27 ($-11.5$) | 8 | 24 | 1.15 |
| Kaiser sinc, $H = 6$, $\beta = 1.5$ | 12 | $9.7 \times 10^{-2}$ ($-20.3$) | 0.13 ($-18.0$) | 12 | 36 | 1.73 |
| Kaiser sinc, $H = 8$, $\beta = 2$ | 16 | $4.2 \times 10^{-2}$ ($-27.6$) | $7.0 \times 10^{-2}$ ($-23.1$) | 16 | 48 | 2.30 |
| Kaiser sinc, $H = 12$, $\beta = 3.5$ | 24 | $1.1 \times 10^{-2}$ ($-39.4$) | $1.8 \times 10^{-2}$ ($-35.1$) | 24 | 72 | 3.46 |
| Kaiser sinc, $H = 16$, $\beta = 5$ | 32 | $2.1 \times 10^{-3}$ ($-53.4$) | $4.4 \times 10^{-3}$ ($-47.2$) | 32 | 96 | 4.61 |
| Kaiser sinc, $H = 24$, $\beta = 7.5$ | 48 | $1.4 \times 10^{-4}$ ($-77.4$) | $3.0 \times 10^{-4}$ ($-70.5$) | 48 | 144 | 6.91 |
| Kaiser sinc, $H = 32$, $\beta = 10$ | 64 | $1.0 \times 10^{-5}$ ($-99.9$) | $2.1 \times 10^{-5}$ ($-93.4$) | 64 | 192 | 9.22 |
| Eq. (211) of the triggered average, $H = 16$, $\beta = 7$ | 32 | $3.0 \times 10^{-4}$ ($-70.4$) | $4.3 \times 10^{-2}$ ($-27.2$) | 32 | 96 | 4.61 |
| BS.1770-4's 48-tap FIR [A21, p. 17], at its four places | 12 | $2.7 \times 10^{-2}$ ($-31.4$) | 0.24 ($-12.6$) | 12 | 48 | 2.30 |

The cheap local filters (straight lines, Catmull-Rom, Lanczos) lose several decibels near $0.40\,f_\mathrm{s}$, which is
the region where the trace needs help; the sinc needs 24 taps to stay within 0.1 dB up to $0.40\,f_\mathrm{s}$ and 32 up
to $0.45\,f_\mathrm{s}$. The windowed sinc with $H = 16$ and $\beta = 5$ is the choice here: 0.019 dB up to
$0.40\,f_\mathrm{s}$ and 0.038 dB up to $0.45\,f_\mathrm{s}$ for 32 MACs a point. With $H = 12$ it costs a quarter less
and stays within 0.093 and 0.16 dB; with $H = 24$ it costs half again as much for 0.003 dB. The taps come from a table
of the shifts a trace needs: a few phases when the points fall at the same places in every frame, or a table of, say,
256 phases of 32 taps (8192 values) for any place, where the nearest phase misplaces a point by at most 1/512 frame, at
most 0.6 % of the amplitude of a tone at $0.45\,f_\mathrm{s}$ in a picture. Computing the taps for each point instead
needs a sine and a Bessel function per tap, several times the multiply-adds.

The 48-tap FIR that BS.1770-4 prints as one set of coefficients that meets its requirements (Annex 2, p. 17) puts its
four points 0.125, 0.375, 0.625 and 0.875 of a frame after a sample: the prototype is symmetric, its centre 23.5 points
of the 4× rate from its first tap. None of its points is the sample, so it costs 48 MACs a frame. Its passband ripples
by $\pm 0.11$ dB up to $0.40\,f_\mathrm{s}$, it is 1.26 dB down at $0.45\,f_\mathrm{s}$, its images lie about 40 dB
down, and the gains of its phases at 0 Hz differ: the taps of phases 0 and 3 sum to 1.0016 and those of phases 1 and 2
to 0.9730 (`scripts_archive/scope_interp/meter_peak_numbers.py`, part 1). It is a filter for a display, as the
Recommendation intends: a meter that drives a reading or a bar graph probably needs less precision than a converter (p.
20). Section 155.7 shows what that does to a meter's reading.

A 4× oversampler is cheaper in two half-band steps. A sinc read at half a frame has symmetric taps, so its $2H_1$ taps
take $H_1$ multiplies once each symmetric pair of samples is added; the second step reads the 2× stream at its own half
points, where the band occupies less than 0.225 of its rate and eight taps suffice ($H_2 = 4$, $\beta = 7$: error
$7.5 \times 10^{-4}$, part 4 of `meter_peak_numbers.py`). The multiplies per frame are

$$
M = H_1 + 2 H_2 , \tag{551}
$$

$16 + 2 \times 4 = 24$ multiplies (48 MACs) for $H_1 = 16$, against $2H + H + 2H = 80$ multiplies (96 MACs) for the
points at $\mu = 1/4$, $1/2$ and $3/4$ in one step. The engine already builds equiripple half-band stages for its zoom
chain by Vaidyanathan and Nguyen's construction [A19], Eq. (373) of Section 99.4; a stage designed that way for this
band could need fewer taps still. That has not been computed here.

### 155.4 What a reconstruction costs per trace, and per second

Per channel, a trace drawn at two points per pixel costs $2W$ points of $2H$ taps whatever the span; a true-peak
envelope over a long span costs three new points per frame of the span:

$$
C_\mathrm{short} = 2W \cdot 2H , \qquad C_\mathrm{long} = F\,(L - 1) \cdot 2H . \tag{552}
$$

At $W = 1200$ and $H = 16$, $C_\mathrm{short} = 2400 \times 32 = 76\,800$ MACs, 0.12 of the operations of one
32768-point real FFT (about $2.5\,N\log_2 N$ = 1.23 million). A 10 s span at 48 kHz has $F = 480\,000$ and
$C_\mathrm{long} = 480\,000 \times 3 \times 32 = 46.1$ million MACs, the work of about 75 such FFTs. How often this runs
depends on the traces. The scope's traces never overlap: every frame belongs to at most one trace (`interfaces.md`
Section 24.1), so at most $f_\mathrm{s}/F$ traces of $F$ frames arrive per second, and reconstructing every one costs at
most

$$
R \le \frac{f_\mathrm{s}}{F}\, C . \tag{553}
$$

At long spans this is $f_\mathrm{s}(L - 1)\,2H = 48\,000 \times 96 = 4.61$ million MACs a second per channel, whatever
the span (2.30 million in two half-band steps). At short spans it grows as the span shrinks: 76.8 million at 1 ms and
153.6 million at 0.5 ms if every trace were reconstructed, as a persistence picture of the reconstruction would need.
Only the newest trace of each poll is published, and a page draws at most $R_\mathrm{page}$ frames a second, its Display
setting of 0 (no limit) to 120 (`interfaces.md`, the page's rate). Table 369 lists the spans.

*Table 369. Multiply-adds per channel at 48 kHz on a plot 1200 px wide, by Eqs. (552) and (553): the trace at two points
per pixel while the page receives samples (up to two frames per pixel), the true-peak envelope at four points per frame
beyond; per trace, as FFT equivalents (a 32768-point real FFT, two operations per MAC), and per second if every trace is
reconstructed. From `scripts_archive/scope_interp/scope_interp_numbers.py`, part 4.*

| Span | Frames $F$ | Frames per pixel $s$ | Computed | Millions of MACs a trace | FFTs | Millions a second, every trace |
|---|---|---|---|---|---|---|
| 0.5 ms | 24 | 0.02 | 2 points a pixel | 0.077 | 0.12 | 153.6 |
| 1 ms | 48 | 0.04 | 2 points a pixel | 0.077 | 0.12 | 76.8 |
| 10 ms | 480 | 0.40 | 2 points a pixel | 0.077 | 0.12 | 7.68 |
| 25 ms | 1200 | 1.00 | 2 points a pixel | 0.077 | 0.12 | 3.07 |
| 100 ms | 4800 | 4.0 | envelope, 4 points a frame | 0.46 | 0.75 | 4.61 |
| 1 s | 48 000 | 40 | envelope, 4 points a frame | 4.61 | 7.5 | 4.61 |
| 10 s | 480 000 | 400 | envelope, 4 points a frame | 46.1 | 75 | 4.61 |

Two consequences follow. A drawn trace at short spans is cheap wherever it is computed, since its cost is set by the
pixels. A true-peak envelope at long spans costs about as much as running a filter on the input all the time, and if it
is computed per trace it comes in a burst: 46 million MACs per channel in one poll when a 10 s trace completes.

### 155.5 The scope's designs, as cases

Case A is the scope as now (Figure 454). The other cases differ in where the reconstruction runs and what it covers.

**Case B: the page reconstructs the drawn trace at short spans.** While the page receives samples ($s \le 2$), it
evaluates Eq. (545) at its own pixels, two points per pixel, and draws the curve (Figure 458). It needs $H$ frames
beyond each end of the span, so the engine sends $F + 2H$ frames while it sends samples, with $x_0$ moved back by $H$
frames and a flag that says so (`publish_scope_values`, the scope slot's layout and `interfaces.md` Section 9.13). The
page keeps the samples, so Dots still shows them and Lines still joins them. A stopped trace that the user zooms into is
reconstructed at the zoomed pixels, smooth at any magnification. The cost is $C_\mathrm{short}$ per channel per drawn
frame in the page, 76 800 MACs at 1200 px, at most $R_\mathrm{page}$ times a second. Long spans, the persistence and the
measurements stay on the raw samples.

![Figure 458](figures/framework_scopeint_page.png)

*Figure 458. Case B: the engine sends the span's samples and a few frames past each end; the page reconstructs the trace
at its pixels by the windowed sinc. Long spans keep the raw extremes' moiré, and the persistence still counts the
samples' lines. From `scripts_archive/fig_scope_interp.py`.*

**Case C: the engine reconstructs each trace.** At short spans the engine publishes the reconstruction at the pixels
instead of the samples, and at long spans each column's true extremes, four points per frame refined by Eq. (549)
(Figure 459). The persistence can count the same reconstruction. The page draws what it gets as now. Its Dots would then
show reconstructed points, unless the samples are sent beside them. The cost per published trace at short spans equals
case B's, but in the engine. At long spans it is $C_\mathrm{long}$ per trace, in a burst when the trace completes. The
persistence of the reconstruction at short spans costs up to the last column of Table 369, 153.6 million MACs a second
per channel at 0.5 ms.

![Figure 459](figures/framework_scopeint_trace.png)

*Figure 459. Case C: the engine reconstructs each trace, points between the samples at short spans and each column's
true extremes at long spans; the persistence counts the same reconstruction, and the cost per trace grows with the span.
From `scripts_archive/fig_scope_interp.py`.*

**Case D: a peak summary kept as the frames arrive.** For long spans, the engine keeps beside the input the extremes of
the 4× reconstruction refined by Eq. (549), for each block of two frames, as the frames arrive (Figure 460). A long
span's column then takes the extremes of the blocks it covers, its edges rounded to whole blocks, so that a column
starts at most one frame early or late, under half a pixel above two frames per pixel. The cost is even, 96 MACs per
frame per channel (48 in two half-band steps), 4.61 million (2.30 million) a second at 48 kHz, whatever the traces. It
runs only while a long span is shown, and both the trace and the persistence can read it. Short spans go as in case B or
C.

![Figure 460](figures/framework_scopeint_summary.png)

*Figure 460. Case D: the engine keeps each short block's reconstructed extremes as the frames arrive, once per input
frame and whatever the traces; long spans take their columns from that summary, short spans are reconstructed per trace
as in case B or C. From `scripts_archive/fig_scope_interp.py`.*

**Case E: equivalent-time sampling.** The engine knows every trigger's time to a fraction of a frame. Merging the
samples of many triggers on a fine grid by that fraction would be random interleaved sampling, the equivalent-time
method of sampling oscilloscopes (Figure 461). That method recovers detail between the samples of a repetitive signal
only because an oscilloscope's front end passes content far above its sample rate. A sound card's converter removes that
content with a fixed digital filter in the converter chip, the decimation filter of its delta-sigma modulator, before
the samples are made. The samples of a band-limited signal describe it completely, and Eq. (545) reads it between them
from a single trace; merging triggers adds only an average, which the triggered average of Section 52 already gives. For
a signal locked to the sample clock, such as the generator's own tones on the same interface, the fraction repeats at
every trigger and no new instants appear at all. Case E is rejected, as the user suspected.

![Figure 461](figures/framework_scopeint_ets.png)

*Figure 461. Case E: triggers at random fractions of a frame, their samples merged on a fine grid by each trigger's
fraction. The converter's filter has already removed the content such sampling could add, and locked tones give the same
fraction at every trigger. From `scripts_archive/fig_scope_interp.py`.*

**The reconstruction can take over by the frames per pixel.** The page knows $F$ and $W$, so the rule for an automatic
setting can be stated in frames per pixel, with two cases for its threshold:

- The reconstruction takes over below one frame per pixel ($s < 1$, spans under 25 ms at 48 kHz on 1200 px), where the
  straight lines show as a polygon. From one to two frames per pixel the lines stay, and the beat of Eq. (546) still
  shows there for tones near $f_\mathrm{s}/2$.
- The reconstruction takes over whenever the page has the samples ($s \le 2$, spans up to 50 ms), which also removes
  that beat, at the same cost per drawn frame.

Above two frames per pixel the page has only the pairs, and only case C or D can draw the true extremes.

**The Draw list would gain the reconstruction.** The Scope panel's list now offers Lines, the default, and Dots. One way
to extend it: Auto, the new default (the reconstruction where the rule above says, lines elsewhere), Lines, Dots, and
possibly the reconstruction with the samples dotted on it. The explanation goes behind the list's information icon
(`button.info`, as on the other controls). The reconstruction rings near a step or a clipped stretch, since it shows the
band-limited signal the samples stand for, which is what an oscilloscope's sinc interpolation shows too; Lines and Dots
show the samples alone.

Table 370 sets the scope's cases side by side.

*Table 370. The scope's cases side by side. From Sections 155.1 to 155.5.*

| Case | Short spans (the page has the samples) | Long spans | Persistence | Where it runs and its cost per channel | What changes |
|---|---|---|---|---|---|
| A, as now | Straight lines or dots | Raw extremes; the moiré, down to $-6.02$ dB near $f_\mathrm{s}/3$ | The samples' lines and extremes | Nothing | Nothing |
| B | The windowed sinc at the plot's pixels, at any zoom; Lines and Dots kept | As now | As now | The page: 76 800 MACs per drawn frame at 1200 px, at most $R_\mathrm{page}$ a second | Engine: $2H$ frames more while it sends samples, $x_0$ and a flag; page: the reconstruction in `plot.js` and the Draw list; `interfaces.md` Section 9.13 and the scope slot |
| C | The engine's points at the pixels; the samples not in the page unless sent too | True extremes per trace | Can count the reconstruction | The engine: as B per published trace; at long spans 96 MACs per frame of each trace, in a burst when it completes; up to 153.6 million a second for a persistence of the reconstruction at 0.5 ms | Engine: the reconstruction in the publish path and the persistence; page: the flags |
| D | As B or C | The columns from a peak summary kept as the frames arrive | Can read the summary | The engine: 96 MACs a frame (48 in two half-band steps), 4.61 (2.30) million a second at 48 kHz, evenly, while a long span is shown | Engine: a summary ring per channel and the columns read from it |
| E | Rejected: the converter's filter leaves nothing for it to add | | | | |

### 155.6 The Meters page reads its peaks from the samples, as the ITU describes peak-sample meters

The engine's meter bank (`engine/src/meters.cpp`, `meters_feed`) reads every frame of every channel. Per channel and
interval it keeps the largest magnitude (Peak), the largest and smallest sample (Maximum, Minimum, and their difference,
Peak to peak) and the crest factor (peak over rms); since the last reset it keeps the Peak hold, Max hold and Min hold;
and it flags an interval in which a sample reached full scale (`MC_FLAGS` bit 2, `interfaces.md` Section 19.2). All of
these are the samples' (Figure 462). Each frame costs about 35 multiply-adds and 20 additions and comparisons per
channel: the A filter's three biquad sections and the C filter's two, the squares, and Fast, Slow and $L_\mathrm{eq}$
for Z, A and C. `interfaces.md` Section 19.3 measured the bank at 5.5 % of the engine's time on a mini PC at default
settings. The bank runs only while a page or a program shows the meters (Sections 19.3 and 50.12).

![Figure 462](figures/framework_meterpeak_now.png)

*Figure 462. Case P-a, as now: the meter bank takes each interval's largest and smallest sample and keeps the holds; the
Meters page shows Peak, Max, Min, Pk-pk, Crest and the holds; the Clipped flag marks a sample at full scale. Peaks
between samples read low. From `scripts_archive/fig_scope_interp.py`.*

The Meters page's Peak is a peak-sample meter in BS.1770-4's sense, with its three anomalies (Appendix 1 to Annex 2, p.
18). Readings differ from play to play, because the samples fall on different parts of the waveform. Overloads go
unseen: a sampled signal may exceed full scale between samples while no sample reaches it, and later stages such as a
DAC's interpolation filter or a sample-rate converter then clip. Tones near integer factors of the sampling frequency
under-read, and their reading beats. These are the scope's moiré in a meter's terms: Eq. (547) and Table 366 bound the
under-read of a tone at $f_\mathrm{s}/m$, and Table 367's first row that of a transient. A tone that drifts against the
samples puts many peaks at many places within an interval of 50 ms or more, and reads near its amplitude (p. 19). A tone
locked to a simple fraction of the rate does not drift: a generator tone of 12 kHz at 48 kHz, on the same interface's
clock, read at its worst phase, reads 3.01 dB low in every interval.

### 155.7 The true peak on the Meters page: a parabola, oversampling, or oversampling near the peak only

Three ways to read the true peak follow from Sections 155.2 and 155.3; Table 371 gives each one's reading of a single
peak, simulated with the real filters, and its cost.

**Case P-b: a parabola through each local largest sample.** At each sample whose magnitude exceeds both neighbours' and
comes near the running peak, the bank refines the peak by Eq. (549) through the sample and its neighbours (Figure 463).
Only those samples get the ten or so operations of the parabola, so the cost is close to nothing. By Eq. (550) with
$L = 1$ it misses a tone's peak by at most 0.031 dB up to $0.10\,f_\mathrm{s}$, 1.07 dB at $0.25\,f_\mathrm{s}$ and 12.7
dB at $0.45\,f_\mathrm{s}$, and it never reads above the peak. Good results need a high rate for the signal's band: up
to 4.8 kHz at 48 kHz, or up to 19.2 kHz at 192 kHz.

![Figure 463](figures/framework_meterpeak_parabola.png)

*Figure 463. Case P-b: the bank finds each local largest sample near the running peak and refines it by the parabola
through it and its neighbours; next to free, close to the true peak only well below half the sample rate. From
`scripts_archive/fig_scope_interp.py`.*

**Case P-c: four points per frame and a parabola.** The bank oversamples each channel by four with the 32-tap sinc of
Eq. (545) and refines the largest point by Eq. (549) (Figure 464). Simulated with the filter itself, a single peak reads
between $-0.081$ and $+0.033$ dB up to $0.45\,f_\mathrm{s}$, where the largest point alone reads down to $-0.580$ dB;
the $+0.033$ dB is the filter's ripple. It costs 96 MACs per frame per channel in one step. In two half-band steps (Eq.
551) it costs 48 MACs (24 multiplies) and reads between $-0.085$ and $+0.033$ dB, the same accuracy for half the
multiply-adds. Two points per frame and a parabola cost 32 MACs but miss up to 0.73 dB at $0.45\,f_\mathrm{s}$.

![Figure 464](figures/framework_meterpeak_oversample.png)

*Figure 464. Case P-c: four points per frame by a windowed sinc, in one step or two half-band steps, the largest refined
by the parabola through its neighbours; close to the true peak up to near half the sample rate, at a cost of
multiply-adds on every frame and a lag of a few frames. From `scripts_archive/fig_scope_interp.py`.*

BS.1770-4's own procedure is 4× oversampling by its printed 48-tap FIR and the largest point (Annex 2, pp. 16 and 17).
With those taps a single peak reads between $-0.51$ and $+0.22$ dB up to $0.40\,f_\mathrm{s}$, and down to $-3.06$ dB at
$0.45\,f_\mathrm{s}$ (Figure 465). The over-read comes from the passband ripple and the images 40 dB down, the
under-read at the top from the filter's edge, which lies near 20 kHz at 48 kHz. A parabola on its points narrows the
under-read but widens the over-read, since its phases' gains differ by 2.9 %. The Recommendation gives these
coefficients as one set that meets its requirements, not the only one, so a meter that follows its procedure may use a
better filter. With the 32-tap sinc its largest point reads within the 0.58 dB that four points allow, and with the
parabola within 0.1 dB of the true peak up to $0.45\,f_\mathrm{s}$.

![Figure 465](figures/framework_meterpeak_range.png)

*Figure 465. The reading of a single peak against the true peak, the band from the lowest to the highest reading over
the peak's place, against the tone's frequency: four points per frame by the 32-tap sinc with the parabola, the same in
two half-band steps (dashed), and BS.1770-4's printed 48-tap FIR (largest point), which falls to $-3.1$ dB at
$0.45\,f_\mathrm{s}$, below the plot. From `scripts_archive/fig_scope_interp.py`, with the reading of
`scripts_archive/scope_interp/meter_peak_numbers.py`.*

**Case P-d: oversampling near the peak only.** The bank runs the oversampler only around samples that come within a
margin of the running peak, for instance the 16 dB that the samples can miss at $0.45\,f_\mathrm{s}$ (Figure 466). For
music, speech or noise, where most samples lie far below the peak, it saves most of the work. A loud tone near
$f_\mathrm{s}/2$, the case the true peak is for, passes the gate at every frame. The worst case therefore costs as much
as case P-c, and the engine must keep up with the worst case, so the gate saves CPU on average but not in the budget.

![Figure 466](figures/framework_meterpeak_candidates.png)

*Figure 466. Case P-d: a gate passes the samples within a margin of the running peak, and only around them does the bank
oversample and refine; a loud high tone passes the gate at every frame, so the worst case costs as much as case P-c.
From `scripts_archive/fig_scope_interp.py`.*

*Table 371. The Meters page's peak by each method: the lowest and highest reading of a single peak against the true
peak, in dB, over the tones up to each frequency and over the peak's place, simulated with the filters themselves; and
the cost per channel, in multiply-adds per frame (multiplies, with symmetric pairs of samples added first) and in
millions of MACs a second at 48 kHz with two channels and at 384 kHz with eight. From
`scripts_archive/scope_interp/meter_peak_numbers.py`, parts 2 and 5.*

| Method | Up to $0.10\,f_\mathrm{s}$ | Up to $0.25\,f_\mathrm{s}$ | Up to $0.40\,f_\mathrm{s}$ | Up to $0.45\,f_\mathrm{s}$ | MACs a frame (multiplies) | 48 kHz, 2 ch | 384 kHz, 8 ch |
|---|---|---|---|---|---|---|---|
| The samples (P-a, as now) | $-0.436$ to 0 | $-3.010$ to 0 | $-10.200$ to 0 | $-16.113$ to 0 | 0 | 0 | 0 |
| A parabola through the samples (P-b) | $-0.031$ to 0 | $-1.072$ to 0 | $-6.959$ to 0 | $-12.663$ to 0 | about 0 | about 0 | about 0 |
| 2 points a frame and a parabola | $-0.006$ to $+0.006$ | $-0.076$ to $+0.008$ | $-0.448$ to $+0.018$ | $-0.731$ to $+0.033$ | 32 (16) | 3.07 | 98.3 |
| 4 points a frame, the largest | $-0.023$ to $+0.006$ | $-0.174$ to $+0.008$ | $-0.429$ to $+0.018$ | $-0.580$ to $+0.033$ | 96 (80) | 9.22 | 294.9 |
| 4 points a frame and a parabola (P-c) | $-0.006$ to $+0.006$ | $-0.012$ to $+0.008$ | $-0.034$ to $+0.018$ | $-0.081$ to $+0.033$ | 96 (80) | 9.22 | 294.9 |
| The same in two half-band steps (P-c) | $-0.006$ to $+0.007$ | $-0.014$ to $+0.008$ | $-0.030$ to $+0.018$ | $-0.085$ to $+0.033$ | 48 (24) | 4.61 | 147.5 |
| BS.1770-4's printed FIR, the largest point | $-0.047$ to $+0.220$ | $-0.305$ to $+0.220$ | $-0.510$ to $+0.221$ | $-3.058$ to $+0.221$ | 48 (48) | 4.61 | 147.5 |
| BS.1770-4's printed FIR and a parabola | $-0.045$ to $+0.249$ | $-0.254$ to $+0.249$ | $-0.254$ to $+0.249$ | $-2.569$ to $+0.249$ | 48 (48) | 4.61 | 147.5 |

**Four points per frame at every rate keep the accuracy.** BS.1770-4 oversamples a 48 kHz signal to 192 kHz and lets
higher rates oversample proportionally less, 2× at 96 kHz (p. 17). That rule assumes that programme material holds
little above 20 kHz. A measurement at 96 kHz can hold a tone at 43 kHz, where two points per frame and a parabola miss
up to 0.72 dB (Table 367), so four points per frame at every rate keeps the accuracy of Table 371 at any rate. The cost
grows with the rate: 147.5 million MACs a second at 384 kHz with eight channels in two half-band steps. The
Recommendation's unit dB TP is for meters that follow its guidelines at an oversampled rate of at least 192 kHz (p. 17),
which four points per frame reach at 48 kHz and above but not at 44.1 kHz (176.4 kHz).

**The oversampler also brings a lag, a restart after a break, and DC.** It needs $H$ frames after a point before it can
compute it, so the true peaks of an interval come from points that end that many frames before the interval's last frame
and begin as many before its first. In two half-band steps this is $16 + 2 = 18$ frames, 0.375 ms at 48 kHz, 0.75 % of
the page's shortest interval of 50 ms; alternatively the interval's result can wait those 18 frames. After a break in
the data the filter starts afresh, and its first frames are read as samples. DC passes the filter unchanged (its gain at
0 Hz is within $2.1 \times 10^{-3}$ of 1), as BS.1770-4 asks of a meter used against overload (p. 20). The peaks stay
unweighted, as now (Section 23's table: a C-weighted peak is not offered).

Table 372 sets the Meters page's cases side by side.

*Table 372. The Meters page's cases side by side. From Sections 155.6 and 155.7.*

| Case | Reading of a single peak up to $0.45\,f_\mathrm{s}$ | Cost per frame per channel | Lag | What changes |
|---|---|---|---|---|
| P-a, as now | $-16.1$ to 0 dB | None | None | Nothing |
| P-b, a parabola through the samples | $-12.7$ to 0 dB; $-0.031$ to 0 dB up to $0.10\,f_\mathrm{s}$ | About nothing: a parabola at each local largest sample near the peak | One frame | The bank's loop; the gear, the setting's command and a result column (Section 155.8) |
| P-c, four points a frame and a parabola | $-0.085$ to $+0.033$ dB (two half-band steps) | 48 MACs (24 multiplies); 96 in one step | 18 frames in two steps | The bank: a history of $2H$ samples per channel and the two steps; as P-b otherwise |
| P-d, as P-c near the peak only | As P-c | As P-c in the worst case (a loud high tone), less on average | As P-c | As P-c, and the gate |

### 155.8 A gear on the Meters page sets how the peaks are read

The user asked for a gear button. The Meters page's toolbar would gain one, the icon font's settings glyph as on the
FRA, Sweeps and Impedance pages' gears (`refine-gear`). Its popup is not modal, like those pages' (`auto_level_ui.js`):
`show()`, with Close and Escape shutting it. It holds one list, "Peaks from", with the methods the user chooses to
offer, for instance: the samples (as now); a parabola through the samples; four points per frame and a parabola. The
list's information icon (`button.info` with `span.info-pop`) explains each one's accuracy, cost and lag, and the visible
text stays short.

The setting belongs to the bank and applies to every channel, like the update interval. The gateway keeps it in the
state beside `meters_interval` and `meters_harmonics` and sends it whenever the bank comes on, as a new argument of code
80 or a code of its own (`interfaces.md` Section 19.3). Each result row records the method in one of the free columns
(36 to 47 are zero now), so that the trend, the CSV log and a snapshot say how each peak was read.

The method changes the Peak, Maximum, Minimum, Peak to peak and Crest factor of each interval and the three holds. It
leaves the rms, mean and ac rms values and every sound level unchanged. As the user ruled, everything outside the Meters
page stays on the samples: the Clipped flag (a sample at full scale); the main page's Input panel's Peak and Headroom
(`input_levels` in `gateway/src/gw_core.cpp`, the newest quarter second); the header's Input clipping badge; the
measurements' clip checks; the readout's waveform measurements; and the scope, apart from what Section 155.5's cases
decide. Two things the user may want with the true peak: a label that tells it from the samples' peak, such as "True
peak" in the panel's title or the unit dBTP of BS.1770-4; and a flag for an interval whose true peak exceeds full scale
while no sample reaches it, the overload between samples that p. 18 warns of.

### 155.9 The recommendation and the questions for the user

For the scope, case B is recommended at short spans, with the automatic setting as the Draw list's new default. It
answers the report about short time bases at a cost bounded by the plot's pixels. It keeps the samples in the page for
Dots and Lines and for zooming into a stopped trace. In the engine it changes only the frames sent at short spans. The
rest of the scope stays on raw samples, as the user ruled for performance. The long-span moiré therefore stays; it is an
artefact of the samples' extremes near $f_\mathrm{s}/m$ (Figure 456), and the Meters page's true peak or the spectrum
gives the true amplitude. If it is to be removed later, case D removes it at 2.30 million MACs a second per channel at
48 kHz in two half-band steps, evenly and only while a long span is shown; case C does the same work in bursts at the
end of each trace.

For the Meters page, case P-c in two half-band steps is recommended: within $-0.085$ and $+0.033$ dB of the true peak up
to $0.45\,f_\mathrm{s}$ for 48 multiply-adds per frame per channel, of the order of the bank's present 35. The gear
would offer the samples, case P-b and case P-c. Case P-d's gate saves nothing in the worst case, and BS.1770-4's printed
filter reads up to 0.22 dB high and 3 dB low near the band's top. The filter is the 32-tap sinc with $\beta = 5$ (Table
368), at four points per frame at every rate.

The questions for the user:

1. The scope at short spans: case B (recommended), case C, or as now. 2. The automatic setting's threshold: below one
frame per pixel, or whenever the page has the samples (up to two frames per pixel). 3. The Draw list: Auto (the new
default), Lines, Dots, and whether to add the reconstruction with the samples dotted on it. 4. The scope at long spans:
raw extremes as now (recommended, as the user's ruling on performance implies), or case D as an option, off by default.
5. The Meters page's gear: which methods it offers (the samples, case P-b, case P-c in two half-band steps; BS.1770-4's
printed filter for conformance), and which one is the default. 6. The rate: four points per frame at every rate
(recommended), or BS.1770-4's rule of fewer points at higher rates. 7. The true peak's label: "Peak" with the method in
the panel's title and its information text, "True peak", or the unit dBTP. 8. Whether to flag an interval whose true
peak exceeds full scale while no sample reaches it. 9. The filter: $H = 16$ with $\beta = 5$ (recommended), $H = 12$ (a
quarter cheaper, within 0.16 dB), or $H = 24$ (half as dear again, within 0.003 dB).
