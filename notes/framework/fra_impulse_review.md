# FRA impulse response review

Reviewed on 2026-12-26 against `84487306`. The FRA sources were unchanged at `d737079f`. The source
changes accompanying this note are comments only. The numerical examples below are independent
calculations on synthetic signals. No hardware measurements or timing tests were made for this review.

**Keep the regularised deconvolution, period averaging, saved impulse and adjustable gate.** The
largest accuracy concern is the interaction between the excitation band and the time gate. Even a
unity loopback can read about 3.5 dB low at a band edge. A separate display issue can reverse the
sign of group delay. The table distinguishes changes worth making from limitations to keep documented.

| Finding | Effect | Disposition |
| --- | --- | --- |
| 1. Gating a band-limited impulse | Apparent roll-off and phase shift near the excitation limits | High priority for accuracy. Quantify before changing the defaults. |
| 2. Group delay on the reduced grid | Whole turns lost, sometimes giving negative delay for a positive delay | Fix the phase calculation. Check loop margins too. |
| 3. External trigger after Align delay | A completed measurement can publish no new impulse | Fix the run initialisation. |
| 4. Input-filter correction | Artificial 360° steps in unwrapped phase | Fix the correction before using this phase for delay. |
| 5. Periodic sequence order | Command 73 rejects settings the page offers | Reconcile the command, period capacity and gate limits. |
| 6. Concurrent gating | The cached response can belong to a superseded impulse | Check the impulse generation when saving the gate. |
| 7. Identification of H1 | A dominant harmonic can take the place of the linear response | **Known limitation.** Keep automatic peak selection for ordinary use. |
| 8. Periodic noise estimate | Approximate reference-noise propagation in weak bins | **Known limitation.** Retain the estimator for well-excited bins. |

## Acquisition and analysis

The [interface description, Section 13](interfaces.md#13-frequency-response-measurements) gives the
commands and results. Here $X$ is the transform of the reference and $Y$ that of the response.

| Excitation | Record used by the engine | Meaning of time zero |
| --- | --- | --- |
| [Logarithmic or linear sweep](../../engine/src/fra_run.cpp#L803) | Whole record including the tail, padded to a power of two at least twice the record length | Zero lag from the recorded reference, or the rendered source placed on the input timeline |
| [Periodic noise or MLS](../../engine/src/fra_run.cpp#L963) | Discard one lead-in period, average the next $P$ periods sample by sample, then divide on the period's own bins | Zero lag modulo the period |
| [External trigger](../../engine/src/fra_run.cpp#L1157) | One input keeps the recorded pulse directly. Two inputs divide by the recorded trigger channel. | Trigger sample with one input, zero relative lag with two |

For single-input generated measurements the engine uses the tied rings or stream timestamps.
With a filter on the FRA generator slot, the engine [reconstructs the excitation before the filter](../../engine/src/fra_run.cpp#L1580)
so that the filter remains in the measurement. A periodic result includes exactly one period,
including the odd length $2^m-1$ of an MLS of order $m$. A response extending into the next period
folds back into the first. Raising the order increases the time available before that happens.

The [engine](../../engine/src/fra.cpp#L19) computes in double precision, then stores the impulse as
float32 samples in signed-lag order. For sweeps it reads negative lags from the end of the inverse
FFT. When a noise estimate is available, a second row has the same frame coordinates. The
[gateway](../../gateway/src/fra_calc.cpp#L111) can therefore apply the same gate to both rows and
recompute the response and SNR without a new acquisition. The [harmonic windows](../../gateway/src/sweep_harmonics.cpp#L61)
and [room analysis](../../gateway/src/room_acoustics.cpp#L244) use the retained impulse independently
of the adjustable gate.

The page [remembers gate edges relative to the peak](../../frontend/web/fra.js#L1039) and sends the
actual edges relative to frame zero. **Phase relative to peak** selects the phase origin. Changing
it leaves the samples in the gate unchanged.

## 1. Magnitude and phase errors near the band edges

### What a unity loopback measures

The regularised division uses $P_{\max}=\max_j |X[j]|^2$ over all reference bins and

$$
\varepsilon[k]=P_{\max}
\begin{cases}
10^{-8} & f_1\le f_k\le f_2,\\
1 & \text{otherwise}.
\end{cases}
$$

For a noiseless linear system with $Y[k]=H[k]X[k]$,

$$
\begin{aligned}
\widehat H[k]
&=\frac{Y[k]X^*[k]}{|X[k]|^2+\varepsilon[k]}\\
&=H[k]\frac{|X[k]|^2}{|X[k]|^2+\varepsilon[k]}\\
&=H[k]B[k].
\end{aligned}
$$

With $H=1$, the impulse is $b=\mathcal F^{-1}\{B\}$. For periodic white noise with equal
power in the excited bins and zero elsewhere, $B$ is $1/(1+10^{-8})$ in band and zero elsewhere.
A sweep has a different $B$ because its spectrum extends through the fades and beyond the limits.

The continuous-time counterpart for an ideal unit rectangular band and its negative-frequency mirror is

$$
\begin{aligned}
b(t)&=\int_{f_1}^{f_2}e^{i2\pi ft}\,df+\int_{-f_2}^{-f_1}e^{i2\pi ft}\,df\\
&=2\int_{f_1}^{f_2}\cos(2\pi ft)\,df\\
&=\frac{\sin(2\pi f_2t)-\sin(2\pi f_1t)}{\pi t},\qquad b(0)=2(f_2-f_1).
\end{aligned}
$$

The ringing extends on both sides of zero. A gate $w$ truncates it. On a common $N$-point DFT
grid, with $W$ the transform of the gate and indices taken modulo $N$, the unity result becomes

$$
\begin{aligned}
H_g[k]
&=\sum_{n=0}^{N-1}w[n]b[n]e^{-i2\pi kn/N}\\
&=\frac{1}{N}\sum_{\ell=0}^{N-1}B[\ell]
  \sum_{n=0}^{N-1}w[n]e^{-i2\pi(k-\ell)n/N}\\
&=\frac{1}{N}\sum_{\ell=0}^{N-1}B[\ell]W[k-\ell].
\end{aligned}
$$

Near the band limits this sum mixes excited and suppressed bins. Cutting the two tails unequally
also breaks the even symmetry of $b$, introducing an imaginary component and hence a phase error.
Padding the gated samples changes the spacing at which this spectrum is evaluated. It cannot
restore the discarded tails.

### Calculated example at 48 kHz

Use the [initial FRA settings](../../gateway/src/state_defaults.inc#L64) with a unity path, zero
delay, no noise, no input filter, no calibration and no smoothing. The band is 100 Hz to 10 kHz.
The gate spans $[-5,50)$ ms about the peak, with a 1 ms half-Hann taper per edge. Its 2,640 samples
give a nominal $1/T=18.18$ Hz resolution. The 32,768-point gate FFT samples this at 1.46484375 Hz
intervals. The table gives the first, a mid-band and the last returned frequency.

| Frequency | Log sweep gain | Log sweep phase | Periodic white gain | Periodic white phase |
| ---: | ---: | ---: | ---: | ---: |
| 101.074 Hz | −3.220 dB | +29.80° | −3.503 dB | +32.91° |
| 999.023 Hz | −0.011 dB | −0.07° | −0.011 dB | −0.06° |
| 9,999.023 Hz | −3.499 dB | −34.33° | −3.610 dB | −35.16° |

The [synchronised sweep](../../engine/src/generator.cpp#L323) requested for 2 s has
$L=\operatorname{round}(100\cdot2/\ln 100)/100=0.43$ s and
$\operatorname{round}(48000L\ln 100)=95051$ samples. The example uses a $2^{20}$-point
deconvolution FFT. The actual length depends on the recorded interval, including any extra frames
for the noise estimate. Periodic white noise uses an order-15 period of 32,768 samples.

For comparison, excite 20 Hz to 12 kHz, use $[-50,50)$ ms with a 10 ms taper per edge and
evaluate the returned points in the original 100 Hz to 10 kHz interval. Both the bandwidth and
the gate change together in this example.

| Excitation | Minimum gain error | Maximum gain error | Largest absolute phase error |
| --- | ---: | ---: | ---: |
| Logarithmic sweep | −0.046 dB | +0.031 dB | 0.0018° |
| Periodic white noise | −0.049 dB | +0.033 dB | 0.0019° |

This is an illustration for a unity path. A wider gate can include unwanted reflections or
harmonic responses. Excitation outside the requested band should be an explicit choice.

### Reproducing the tables

This standalone NumPy calculation uses the [generator's sweep phase and fades](../../engine/src/generator.cpp#L798)
and the extra 5 ms starting ramp. With $X=Y$, periodic white noise only requires its ideal equal-power
spectrum. The loopback peak is at zero, so negative indices in the gate FFT place each sample at
its signed lag, equivalent to the gateway's phase shift. The selected bins are the unique rounded
logarithmically spaced indices. The calculation does not depend on audio drivers or a running gateway.

```python
import numpy as np

fs = 48000
M = 32768  # gate FFT length for both examples at 48 kHz

def rise(u):
    return 0.5 - 0.5 * np.cos(np.pi * np.clip(u, 0, 1))

def loopback(f1, f2, pre_ms, taper_ms):
    L = max(1, round(f1 * 2 / np.log(f2 / f1))) / f1
    n = round(fs * L * np.log(f2 / f1))
    i = np.arange(n)
    x = 10**(-24/20) * np.sin(2*np.pi*f1*L * np.expm1(i/fs/L))
    x *= rise(i/240) * rise(np.minimum(i, n-i)/960)
    power = abs(np.fft.rfft(x.astype('float32').astype(float), 2**20))**2
    f = np.arange(len(power)) * fs / 2**20
    eps = power.max() * np.where((f >= f1) & (f <= f2), 1e-8, 1.)
    sweep = power / (power + eps)

    lo, hi = int(np.ceil(f1*M/fs)), int(np.floor(f2*M/fs))
    white = np.zeros(M//2 + 1)
    white[lo:hi+1] = 1 / (1 + 1e-8)
    bins = np.unique(np.rint(np.geomspace(lo, hi, 1800)).astype(int))
    bins = bins[(bins*fs/M >= 100) & (bins*fs/M <= 10000)]
    lag = np.arange(-pre_ms*48, 50*48)
    w = rise((np.minimum(lag-lag[0], lag[-1]-lag) + 0.5) / (48*taper_ms))
    for name, B in [('log', sweep), ('white', white)]:
        gated = np.zeros(M)
        gated[lag] = np.fft.irfft(B)[lag].astype('float32') * w
        H = np.fft.rfft(gated)[bins]
        db, deg = 20*np.log10(abs(H)), np.angle(H, deg=True)
        if f1 == 100:
            for j in (0, np.argmin(abs(bins*fs/M - 1000)), -1):
                print(name, bins[j]*fs/M, db[j], deg[j])
        else:
            print(name, db.min(), db.max(), abs(deg).max())

loopback(100, 10000, 5, 1)
loopback(20, 12000, 50, 10)
```

### Options for a future change

1. Let the user select an excitation band wider than the analysis band. Compare gate length,
   symmetry and taper separately, with the same excitation, to isolate their effects.
2. Calculate a reference impulse from $B$ and apply the same gate at the same delay. Its complex
   spectrum $C_g$ measures the gate's own error on a unity path. It could mark unreliable
   frequencies, even if no correction is applied.
3. Consider optional division by $C_g$ where its magnitude is adequate. Writing $*$ for convolution
   on the frequency grid, the estimate is $[(HB)*W]/[B*W]$. A constant gain factors out exactly
   when the delay is matched. A rapidly varying response stays mixed with its neighbours. A small
   denominator can amplify noise. Test resonances and nulls before offering such a correction.

## 2. Whole turns lost in group delay and loop margins

The [gateway](../../gateway/src/fra_calc.cpp#L194) takes the FFT with its first sample at gate
start $s$. It moves the origin to $c$, the peak if inside the gate or its midpoint otherwise.
With $r$ the requested phase origin and $\omega=2\pi f/f_s$, the two factors are

$$
e^{-i\omega(s-c)}e^{-i\omega(c-r)}=e^{-i\omega(s-r)}.
$$

Unwrapping the residual phase around $c$ on the full FFT grid before restoring the second factor
keeps a long known delay from obscuring the remaining phase variation. The gateway starts another
segment at a gap in valid phase and sends both wrapped and unwrapped phase after reducing the grid.

The [page](../../frontend/web/fra.js#L2457) uses the wrapped row for group delay.
[`groupDelay`](../../frontend/web/fra_math.js#L15) wraps every adjacent difference again, so even
passing in the unwrapped row alone would lose turns. For a pure delay $\tau$,

$$
\begin{aligned}
H(f)&=e^{-i2\pi f\tau},\\
\phi(f)&=-360f\tau\quad\text{in degrees},\\
\Delta\phi&=-360\tau\Delta f,\\
|\Delta\phi|<180^\circ &\iff |\tau|<\frac{1}{2\Delta f}.
\end{aligned}
$$

Take a pure delay of 480 samples at 48 kHz, phase relative to frame zero, 20 Hz to 20 kHz and
the 32,768-point gate FFT. The last two of the 1,800 requested log-spaced points round to bins
13,601 and 13,653. The one-sided derivative at the last point gives

$$
\begin{aligned}
\Delta f&=(13653-13601)\frac{48000}{32768}=76.171875\ \mathrm{Hz},\\
\Delta\phi&=-360(0.010)(76.171875)=-274.21875^\circ,\\
\operatorname{wrap}(\Delta\phi)&=-274.21875^\circ+360^\circ=85.78125^\circ,\\
\widehat\tau&=-\frac{85.78125}{360(76.171875)}=-3.1282\ \mathrm{ms}.
\end{aligned}
$$

The correct value is **+10 ms**. The initial peak-relative setting removes this particular delay.
Residual delay and measurements relative to a reference can still exceed the limit.

**Proposed fix.** Differentiate continuous phase within each valid segment, preferably before grid
reduction. Keep the wrapped-difference path for data available only as wrapped phase. Preserve the
continuous phase difference for [relative measurements](../../frontend/web/fra.js#L1805) too.
The [loop-margin calculation](../../frontend/web/fra_math.js#L37) follows the shortest arc, so it can
also miss crossings. Check every critical phase plus an integer multiple of 360° traversed on a
continuous segment. A gap in valid phase must break the segment.

## 3. External trigger immediately after Align delay

[The command loop](../../engine/apps/engine_main.cpp#L4683) reuses one `FraRun`. An alignment sets
`align_only = true`. A generated measurement resets it, but
[`fra_start_external`](../../engine/src/fra_run.cpp#L1809) leaves it untouched.
[`fra_poll`](../../engine/src/fra_run.cpp#L1850) joins the completed worker and skips publication
while that flag is set. An external pulse can therefore complete successfully with the previous
impulse still in the results slot.

**Proposed fix.** Clear `align_only` on external start. Consider a shared initialisation routine for
per-run flags and buffers, retaining the separately stored stream alignment. Exercise Align delay
followed immediately by an external pulse on the same engine and verify the new impulse run ID
and samples as well as completion status.

## 4. Input-filter correction can break phase continuity

[`fra_gate_divide`](../../gateway/src/fra_calc.cpp#L399) removes the complex input-filter ratio
$F=F_{\rm response}/F_{\rm reference}$. It subtracts the principal value of $\arg F$ from both
phase rows. For a unity device whose measured phase is entirely due to the filter, consider the
following values in degrees.

| Measured continuous phase | Principal filter phase | Current corrected continuous phase | Expected |
| ---: | ---: | ---: | ---: |
| −170 | −170 | 0 | 0 |
| −179 | −179 | 0 | 0 |
| −181 | +179 | −360 | 0 |
| −190 | +170 | −360 | 0 |

The wrapped plot looks correct while the unwrapped trace and its export contain a spurious turn.

**Proposed fix.** Subtract the continuous phase of the correction from the unwrapped row, following
[`cal_gate_correct`](../../gateway/src/calibration.cpp#L2953). For long FIR delays, evaluate the
filter on a sufficiently dense grid or remove its known delay analytically before unwrapping.
Check fourth- and eighth-order filters and a delayed FIR before using the corrected phase for
group delay.

A separate limitation remains when the filter rings beyond the gate. With $H$ the response before
the filter, the current operation gives $[(HF)*W]/F$. The desired gated result would be $H*W$.
Division after gating only agrees in special cases, for example when $F$ is effectively constant
across the frequencies mixed by the gate. Increasing the gate to include the filter's response
can help where the measurement permits it.

## 5. Sequence order differs across the page, command and engine

The [page](../../frontend/web/fra.html#L99) offers integer orders 4 through 20. The
[command 73 decoder](../../engine/apps/engine_main.cpp#L4650) maps values outside 10 through 17
to zero and truncates fractional values inside that interval. The
[period preparation](../../engine/src/fra_run.cpp#L1450) then checks 4 through 20.
A valid order of 18 can consequently receive the message `Sequence order: 4 to 20.`

Two other constraints matter when reconciling these ranges.

- The [impulse slot](../../engine/src/results_layout.h#L127) holds 524,288 frames. Periodic noise
  needs $2^m$ and MLS needs $2^m-1$. Order 19 fits both, subject to ring capacity. Order 20 fits
  neither.
- The [gate](../../gateway/src/fra_calc.cpp#L131) needs at least 16 samples. An order-4 MLS has
  only 15. Order-4 periodic noise has exactly 16 and also needs a usable excitation bin.

**Proposed fix.** Check that the command carries an integer and pass supported orders through to
the period and buffer checks. Make the page reflect which combinations can yield a gated curve.
Test through command 73, including orders 4, 5, 9, 10, 17, 18, 19 and 20, a fractional order and a
short ring. Calling `prepare_sweep` directly bypasses the conflicting decoder.

## 6. A stale gate can replace the response kept for export

[`fra_handle`](../../gateway/src/fra.cpp#L758) copies impulse A and releases the gateway lock while
computing its FFT. This allows [the poller](../../gateway/src/fra.cpp#L420) to receive impulse B
and clear the old gated response. If A finishes afterwards, the gate handler reacquires the lock
and stores A's result in `g_gated_json`. The [Files page](../../gateway/src/files.cpp#L636) and
snapshots can then pair the newest impulse with an older gated response.

This is a possible ordering inferred from the code. The page's revision check protects its own
reply handling. The shared cache is written independently. Successive partial averages of a
periodic run have the same run ID, so checking the run alone leaves this case open.

**Proposed fix.** Capture the impulse generation with the copy and check it under the lock before
publishing to the shared cache. Include the mapping lifetime because `g_impulse_number` resets on
[results closure](../../gateway/src/fra.cpp#L649). For competing gates on the same impulse, define
whether the newest request or the last completion should win. A gateway-wide request counter can
enforce request order independently of each page's revisions. Test by deliberately releasing an
older calculation after a new run, a later partial average and a competing gate.

## 7. Known limitation — H1 identification in a synchronised sweep

**Keep the strongest-sample rule for ordinary use.** For this analysis H1 means the response at
the fundamental. The [engine](../../engine/src/fra_run.cpp#L931) finds the largest absolute sample
over the entire retained interval, including negative lags. The
[harmonic analysis](../../gateway/src/sweep_harmonics.cpp#L107) assumes the selected sample is
the linear peak $t_1$. It places all subsequent windows from this one estimate.

For an exponential sweep $f(t)=f_1e^{t/L}$,

$$
\begin{aligned}
f(t+\Delta t)&=k f(t),\\
f_1e^{(t+\Delta t)/L}&=k f_1e^{t/L},\\
e^{\Delta t/L}&=k,\\
\Delta t&=L\ln k.
\end{aligned}
$$

The harmonic reaches a given output frequency that much earlier than the fundamental. Division by
the sweep therefore places its response at $t_k=t_1-L\ln k$. For the example above, H2 precedes
H1 by $0.43\ln 2=0.29805$ s. The harmonic at drive frequency $f$ is read at $kf$ and compared
with the fundamental at $f$.

A predominantly quadratic device illustrates the ambiguity. With $x=A\sin\phi$ and $A>0$,

$$
\begin{aligned}
y&=a_1x+a_2x^2\\
 &=a_1 A\sin\phi + a_2 A^2\sin^2\phi\\
 &=a_1 A\sin\phi + \frac{a_2 A^2}{2}-\frac{a_2 A^2}{2}\cos(2\phi).
\end{aligned}
$$

H2 exceeds H1 in sinusoidal amplitude when $|a_2|A^2/2>|a_1|A$, or $|a_2|A>2|a_1|$.
Whether its impulse peak also dominates depends on bandwidth and the frequency response of
each path. If it does, the default gate and every harmonic marker can move about 298 ms early in
this example. A strong reflection can likewise put the peak later than the first acoustic arrival.

**How to recognise it.** Inspect **Full record** for plausible arrival times and harmonic spacings.
If a much later peak lies about $L\ln 2$ after the H1 marker, check the result at lower drive
or with a stepped sine. In the quadratic example halving $A$ halves the H2/H1 amplitude ratio.
Moving the gate can isolate a different part of the record, but the automatic harmonic windows
and the peak phase origin still use the detected peak. Keep this limitation documented unless
measurements justify a manual H1 selection or a constrained search.

## 8. Known limitation — propagation of periodic reference noise

For $P$ periods and $P'=2\lfloor P/2\rfloor>0$, [the engine](../../engine/src/fra_run.cpp#L1032)
forms the alternating sum

$$
d_y[n]=\frac{1}{\sqrt{P'P}}\sum_{p=1}^{P'}(-1)^p y_p[n].
$$

Each coherent pair cancels. For independent period noise of variance $\sigma^2$ the variance of
the sum before scaling is $P'\sigma^2$. Dividing by $P'P$ gives $\sigma^2/P$, the variance of
the mean of all $P$ periods, including odd $P$. One period alone supplies no noise estimate.
A recorded reference gives $d_x$ in the same way. A generated reference has $d_x=0$.

[`fra_periodic_noise`](../../engine/src/fra.cpp#L64) uses Eq. 160 of the
[framework plan](framework_plan.md#453-the-periodic-excitations-the-alternating-sum-of-the-periods).
Write $X,Y$ for the complex mean spectra in one bin, $D=XX^*+\varepsilon$ and $H=YX^*/D$.
The full first-order variation wherever the regulariser is differentiable is

$$
\begin{aligned}
dD &= X^*dX+X\,dX^*+d\varepsilon,\\
dH &= \frac{X^*dY+Y\,dX^*}{D}-\frac{YX^*}{D^2}dD\\
   &= \frac{X^*(dY-HdX)}{D}
      +\frac{Y-HX}{D}dX^*-\frac{H}{D}d\varepsilon,\\
Y-HX &= Y\left(1-\frac{|X|^2}{D}\right)=\frac{Y\varepsilon}{D},\\
dH &= \frac{X^*(dY-HdX)}{D}
      +\frac{Y\varepsilon}{D^2}dX^*
      -\frac{H}{D}d\varepsilon.
\end{aligned}
$$

The implementation retains the first term. The second vanishes for a generated reference and is
small for a strong reference bin with $|X|^2\gg\varepsilon$. The third accounts for a change of
the maximum reference power used to set the regulariser. Both omitted terms vanish when the
reference is fixed. Treat the SNR as approximate in deep reference nulls. Revisit the derivative
if those bins become important, using a noisy recorded reference and controlled nulls.

## Verification priorities

The [periodic DSP checks](../../engine/diagnostics/fra_periodic_checks.cpp),
[noise checks](../../engine/diagnostics/fra_snr_checks.cpp), [gateway checks](../../gateway/checks/fra_check.cpp),
[harmonic checks](../../gateway/checks/sweep_harmonics_check.cpp) and
[page calculations](../../frontend/checks/fra_math_check.js) cover individual stages.
The [live periodic comparison](../../frontend/checks/fra_periodic_live_check.py#L174) checks
median gain between 300 Hz and 5 kHz. A shared error at the excitation limits can escape both
a mid-band check and a comparison between two methods with the same gate.

For an end-to-end test, start from known reference and response samples and carry them through
deconvolution, float32 storage, gating, phase correction and the page's reduced grid. Record the
worst gain and phase errors and their frequencies, including both edges. Include integer and
fractional delays with both phase origins, a first-order high-pass and low-pass, a narrow resonance,
a direct path plus an echo and a polynomial response. Keep the state-transition and concurrency
tests separate so that success requires publication of the correct samples as well as a plausible
curve.

## The findings checked against the code

Each finding was read against the code on main (`fe8cb824`), not against the comments added with the review, and the
calculation of finding 1 was run again. The table gives the verdict, what was checked, and where each finding stands.

*Table R1. The findings, their verdicts and where they stand.*

| Finding | Verdict | What was checked | Where it stands |
| --- | --- | --- | --- |
| 1. Gating a band-limited impulse | Confirmed | The review's calculation gives its table to the last digit. The engine's regulariser (`regularised_divide`, `engine/src/fra.cpp`) is the one it models, and the page's Start and Stop set both the excitation band and the analysis band | Built: B and D. The excitation may play beyond Start and Stop by a margin for each end (0 by default), and the gated curve carries the gate's own error, which the page shades in grey at 0.1 dB or 1° (interfaces.md, Section 13.12; What was built, below). dsp_checks, fra_check, sweep_harmonics_check, preset_check, fra_math_check and fra_page_check check it; it has not been tried on a sound card yet |
| 2. Group delay on the reduced grid | Confirmed | `groupDelay` (`frontend/web/fra_math.js`) wraps every step, and the page passes it the wrapped row although the gateway sends `unwrapped_phase_deg`. `relativeTo` (`fra.js`) wraps the relative phase to ±180°. `loopMargins` follows the shortest arc between neighbouring points | Fixed: `groupDelay` and `loopMargins` (`fra_math.js`) gain a continuous mode, which the page uses for the gateway's unwrapped row and what it derives from it (`continuousPhase` in `fra.js`), and for the difference of two such rows in the relative delay; legacy stored entries and stepped results keep the wrapped path; fra_math_check gives the review's 10 ms example 10 ms (−3.13 ms on the wrapped path) and finds both crossings of a phase passing −180° and −540° between two points |
| 3. External trigger after Align delay | Confirmed | `fra_start_external` never resets `align_only`. It also keeps the previous run's table, frame range, window request and excitation | Fixed: a shared reset (`clear_run_outputs`, `fra_run.cpp`) clears what a run leaves for the next on the same FraRun, `align_only` among them, at every start; dsp_checks runs Align delay and then an external pulse on the same run, and the pulse is published with the new run's ID |
| 4. Input-filter correction | Confirmed | `fra_gate_divide` subtracts the principal value of the filter's phase from the unwrapped row | Fixed: `fra_gate_divide` subtracts the filter's continuous phase from the unwrapped row (`filter_ratio_phase_continuous`, `gateway/src/fra_calc.cpp`: the FIR delays taken out analytically, the rest followed at most 2 Hz apart), and the row keeps its first point within half a turn of its wrapped value; fra_check corrects a unity device seen through an 8th-order low-pass and a 201-tap FIR, on the response and on the reference, to 0 degrees within 1e-10. The separate limitation of a filter ringing beyond the gate stays as the review describes it |
| 5. Periodic sequence order | Confirmed | Command 73 maps an order outside 10 to 17 to 0, while interfaces.md Section 13 documents 4 to 20. An order of 20 never fits the impulse result of 524,288 frames, and an order-4 MLS gives 15 samples, one below the gate's minimum of 16 | Fixed: command 73 passes any whole order to the run, which takes 4 to 19 and 5 to 19 for the MLS (`fra_run.cpp`), and the page's field follows (19 at most, 5 for the MLS); dsp_checks refuses order 20 and an order-4 MLS by name, fra_page_check checks the field; a run through command 73 itself was not tried (it needs a running engine) |
| 6. Concurrent gating | Confirmed | The gate handler copies the impulse, releases the lock for the FFT and writes `g_gated_json` afterwards without checking that the poller kept the same impulse | Fixed: the impulse kept carries a generation that never resets and each gate request a number (`g_impulse_gen`, `g_gate_requests`, `gateway/src/fra.cpp`); the gate cache takes a result only for the impulse still kept and only from the newest request to finish; fra_check replaces the impulse while a gate runs, and runs a newer gate that finishes first |
| 7. Identification of H1 | Confirmed as described | The peak is the largest absolute sample of the whole retained interval (`fra_run.cpp`), and the harmonic windows follow it | Kept as a documented limitation, as the review advises |
| 8. Periodic noise estimate | Confirmed as described | `fra_periodic_noise` keeps the first-order term $X^*(dY-H\,dX)/D$ of Eq. 160 | Kept as a documented limitation, as the review advises |

### What decides the error at the band ends

The review's comparison changed the excitation band and the gate together. Table R2 varies them separately for a unity
loopback, with the same model as the review's calculation: the engine's regularised division, the generator's
synchronised sweep and ideal periodic white noise, the gateway's gate with half-Hann tapers and its 1,800 points of a
32,768-point FFT at 48 kHz. The analysis band is the default 100 Hz to 10 kHz throughout; its first point is 101.07 Hz
and its last 9,999.02 Hz. Each cell gives the log sweep's value, then the periodic white noise's. The calculation is
`scripts_archive/fra_review/band_edge_cases.py`.

*Table R2. Gain and phase of a unity loopback at the ends of the analysis band.*

| Excitation | Gate before / after the peak, taper | Gain at 101 Hz (dB) | Phase at 101 Hz | Gain at 10 kHz (dB) | Phase at 10 kHz |
| --- | --- | ---: | ---: | ---: | ---: |
| 100 Hz to 10 kHz (as now) | 5 / 50 ms, 1 ms (as now) | −3.22 / −3.50 | +29.8° / +32.9° | −3.50 / −3.61 | −34.3° / −35.2° |
| 100 Hz to 10 kHz | 50 / 50 ms, 10 ms | −4.01 / −4.95 | 0.0° / 0.0° | −4.63 / −4.95 | 0.0° / 0.0° |
| 100 Hz to 10 kHz | 20 / 50 ms, 1 ms | −4.10 / −4.78 | +12.1° / +14.5° | −4.66 / −4.89 | −14.3° / −15.0° |
| 70 Hz to 12 kHz | 5 / 50 ms, 1 ms | −0.92 / −0.92 | −4.9° / −5.0° | 0.00 / 0.00 | 0.0° / 0.0° |
| 50 Hz to 14 kHz | 5 / 50 ms, 1 ms | −0.47 / −0.49 | −6.3° / −6.1° | 0.00 / 0.00 | 0.0° / 0.0° |
| 50 Hz to 14 kHz | 20 / 50 ms, 1 ms | −0.09 / −0.08 | −0.2° / +0.2° | 0.00 / 0.00 | 0.0° / 0.0° |
| 50 Hz to 14 kHz | 50 / 50 ms, 10 ms | +0.03 / +0.01 | 0.0° / 0.0° | 0.00 / 0.00 | 0.0° / 0.0° |

Two causes act separately.

- **The gain error comes from analysing up to the edge of the excited band.** The gate's spectrum spreads the edge of
  $B$ over neighbouring bins, so the last points read 3 to 5 dB low whatever the gate. A longer gate alone makes the
  edge point slightly worse, not better. Exciting beyond the analysis band removes the error at the top end entirely
  and leaves about 0.5 to 0.9 dB at the bottom end with the default gate.
- **The phase error comes from the gate's asymmetry.** The default 5 ms before the peak cuts the slow ringing that the
  band limit puts before the peak, most of all at the low edge. A symmetric gate removes the phase error; 20 ms before
  the peak removes most of it.

With the excitation from 50 Hz to 14 kHz and 20 ms before the peak, the whole band stays within ±0.12 dB and 0.9°.

### The choice for finding 1

The options, how each works, and what can happen:

- **A. Excite beyond the analysis band by default.** The engine plays the excitation from $f_1/r$ to $\min(r f_2, f_\mathrm{max})$,
  $f_\mathrm{max}$ a limit below Nyquist, and keeps the analysis band $f_1$ to $f_2$. This removes the gain error. What can happen: the
  device receives energy outside the band the user chose; a tweeter measured from 2 kHz would receive energy down to
  1 kHz, which can damage it. The in-band signal-to-noise ratio falls by the ratio of the bandwidths: for the default
  band and 50 Hz to 14 kHz, by $10\log_{10}(\ln 280/\ln 100)=0.9$ dB for the log sweep and by
  $10\log_{10}(13950/9900)=1.5$ dB for periodic white noise.
- **B. The same as a setting, off by default.** A page setting "Excite beyond the band" with a margin in octaves.
  Nothing changes unless the user chooses it, so no device receives energy it was not asked to take, but the ends of
  the curve keep reading low until the user switches it on.
- **C. A longer gate before the peak by default**, for example 20 ms instead of 5 ms. This removes most of the phase
  error at the low end but leaves the gain error. The gate then keeps more of the noise, and any pre-echo, before the
  peak.
- **D. Mark the unreliable ends.** The gateway computes the gated response of a unity path from $B$ with the same gate
  ($C_g$ in the review) and the page shades the frequencies where it deviates by more than a set amount, for example
  0.1 dB or 1°. The measurement is unchanged; the user sees which part of the curve the gate distorts.
- **E. Divide by $C_g$ where its magnitude is adequate.** This removes the gate's edge error for a smooth response.
  What can happen: a resonance or a null near an edge is corrected wrongly, and a small $C_g$ amplifies noise.
- **F. Leave it and document it** in interfaces.md and the page's information text.

Suggested: B together with D. D shows the distortion honestly in every measurement, and B lets the user remove it when
the device can take the wider excitation; C could follow if the phase at the low end matters.

### Building options B and D

The user chose B together with D. This is how both would work, and the choices left open.

**B, excitation beyond the analysis band, a setting off by default.**

- The page gets the setting in the impulse settings, with an information tip that names the risk to the device and
  the cost in signal-to-noise ratio.
- The gateway sends it with the start (command 73) and keeps it with the FRA settings and the presets.
- The engine plays the excitation from $f_1 2^{-m_\mathrm{low}}$ to $\min(f_2 2^{m_\mathrm{high}},\ 0.45 f_s)$ and
  regularises over that band, so that $B\approx1$ across the analysis band $f_1$ to $f_2$. The analysis band stays the
  user's. The impulse result carries both bands. The MLS is broadband already, so for it only the regulariser's band
  widens.
- The sweep keeps its length, so it spends less time per octave in the analysis band: the in-band signal-to-noise
  ratio falls by $10\log_{10}\bigl(\ln(f_{2,\mathrm{ex}}/f_{1,\mathrm{ex}})/\ln(f_2/f_1)\bigr)$, 0.9 dB for 50 Hz to
  14 kHz against 100 Hz to 10 kHz.

**D, the gate's own error marked.**

- The engine also computes the unity path's band-limited impulse $b=\mathcal F^{-1}\{|X|^2/(|X|^2+\varepsilon)\}$ on the
  same frames as the impulse, from the measurement's own reference spectrum (generated or recorded), and publishes it
  as a third row of the impulse result.
- The gateway gates $b$ with the same gate and phase origin as the impulse, which gives $C_g$ at the same frequencies,
  and sends its gain and phase with the gated curve. The snapshot keeps them.
- The page shades the frequencies of the gated curve, on the magnitude and the phase plots, where $C_g$ departs from
  unity by more than the threshold. An information tip says what the shading means.

Table R3 shows how much of the default band the shading would cover for a unity loopback with the default gate (50 ms
after the peak, 1 ms tapers), for three thresholds. "None" means no shading at that end. The calculation is
`scripts_archive/fra_review/shading_extent.py`.

*Table R3. The frequencies shaded at each end of the band 100 Hz to 10 kHz.*

| Excitation | Gate before the peak | 0.1 dB or 1° | 0.5 dB or 5° | 1 dB or 10° |
| --- | --- | --- | --- | --- |
| 100 Hz to 10 kHz (as now) | 5 ms (as now) | up to 330 Hz, from 9,648 Hz | up to 142 Hz, from 9,974 Hz | up to 125 Hz, from 9,974 Hz |
| 100 Hz to 10 kHz (as now) | 20 ms | up to 202 Hz, from 9,872 Hz | up to 114 Hz, from 9,999 Hz | up to 106 Hz, from 9,999 Hz |
| 50 Hz to 14 kHz (B) | 5 ms (as now) | up to 624 Hz, none at the top | up to 182 Hz, none at the top | none |
| 50 Hz to 14 kHz (B) | 20 ms | up to 123 Hz, none at the top | none | none |

With B and the default gate, a small phase error spreads further up from the low end than without B. The wider band
rings more slowly before the peak, and 5 ms cuts that ringing. 20 ms before the peak removes most of it.

**The choices made.** Each of the four details had options; the user chose one of each.

1. **The form of the margin: separate low and high margins, in octaves.** The low end is where extra excitation can
   harm a driver, while the top end needs only about half an octave and is usually safe to extend, so the two are set
   apart. The options not chosen were one margin for both ends, and a checkbox with a fixed margin of one octave at both
   ends.
2. **The threshold of the shading: 0.1 dB or 1°.** The curve outside the shading is then accurate to laboratory
   standard; without B the shading is wide (Table R3, first row). The options not chosen were 0.5 dB or 5°, and a page
   setting.
3. **The gate before the peak when B is on: left as the user sets it.** D shows any error that remains. The options
   not chosen were a default of 20 ms before the peak when B is on, and 20 ms always (option C).
4. **Where to build it: in the Drive checkout, committing each part as soon as its checks pass.** The option not chosen
   was a clone on C: merged by fast-forward.

**What was built.** The engine, the gateway and the page were changed in three commits, each after all checks passed;
interfaces.md, Section 13.12, describes the result. Some details were not among the four choices and were decided
while building; each can be changed.

- **The margins' range and resolution.** 0 to 4 octaves each, in hundredths of an octave, in command 73's `iargs[0]`
  (bits 17 to 26 below, 27 to 36 above). A larger or negative margin is refused by name, "Excitation margins: 0 to 4
  octaves."; the gateway passes a margin outside what the bits hold as 10.23 octaves, so that the engine's refusal is
  the one message. Four octaves is more than any measurement needs at the top, which stops at $0.45 f_s$, and lets
  the bottom reach a sixteenth of Start.
- **The external trigger ignores the margins.** Its excitation is the device's own, so the engine cannot widen it,
  and widening only the regulariser over frequencies the device may not excite would amplify noise there. The page
  hides the two fields in that mode.
- **The speech-shaped noise** holds the seven octaves of IEC 60268-16 at most, so for it the margins widen the band
  only within them.
- **The unity path's impulse is computed after the impulse, in the same buffer.** A long sweep's transform can hold
  millions of values; the unity path costs one more forward and inverse transform of the reference instead of a second
  buffer of that size.
- **The gate's error is sent only when the gate holds the peak.** The reference for the error is a unity path delayed
  to the peak; an echo gated without the peak has no such reference.
- **The shading** is drawn for the measurement picked last, on the magnitude and the phase plots (not the group
  delay), in a light grey behind the curves; each span reaches halfway, on a log scale, to the next point within the
  limits. The magnitude's and the phase's information texts say what it means.
- **The harmonics of a synchronised sweep** take the sweep's rate, the highest harmonic and each harmonic's range from
  the band played, and their frequencies from the analysis band, so that a sweep played beyond the band is read as
  before.

## 9. The engine's console repeats the last run's end message

This finding is of the kind of finding 3, something a run leaves for the next on the same `FraRun`, and was seen in
use rather than in the review. The user reported the engine's console during two FRA runs in a row:

```
[20:16:16] [engine] cmd FRA_SWEEP_START (target 0): ok - Waiting for excitation.
[20:16:16] [engine] FRA state -> aligning
[20:16:16] [engine] FRA state -> measuring
[20:16:23] [engine] FRA state -> analyzing
[20:16:23] [engine] FRA state -> complete: Measurement complete.
[20:17:40] [engine] cmd FRA_SWEEP_START (target 0): ok - Waiting for excitation.
[20:17:40] [engine] FRA state -> aligning: Measurement complete.
[20:17:40] [engine] FRA state -> measuring: Measurement complete.
[20:17:47] [engine] FRA state -> analyzing: Measurement complete.
[20:17:47] [engine] FRA state -> complete: Measurement complete.
```

**The cause.** The command loop in `engine/apps/engine_main.cpp` writes a line at each change of the FRA's state,
"FRA state -> " and the state's name, followed by the run's `message` whenever that is not empty. `FraRun::message`
(`engine/src/fra_run.h`) is the run's end text: the worker sets it together with the run's last state (`finish_with`
and the external mode's ends in `engine/src/fra_run.cpp`), and nothing clears it when the next run starts.
`clear_run_outputs`, which every start calls (`fra_start`, `fra_align_start`, `start_hits` for the averaged external
hits, `fra_start_external` and `fra_start_free`), resets the impulse, the noise, the unity path, the frame range, the
table, the window asked for, `align_only` and `xmode`, but not the message. The first run after the engine starts
has the empty message and prints its states bare; every later run prints the end text of the run before after
aligning, measuring and analyzing, until its own end sets its own.

**What it does not touch.** The pages read the FRA's state through code 72, `CMD_FRA_STATUS`. Its reply is a text of
the phase while the run aligns, measures or analyzes ("Waiting for excitation.", "Recording the response.",
"Computing the impulse response." and the others, chosen in `engine_main.cpp`), and the run's `message` only once it
has ended. The pages' status therefore never showed the stale text; the console line is the only reader that takes
the message during a run. The starts' own refusals return `run.message` only after `finish` has set it.

The cases:

- *F2, clear the message at every start*: `run.message = "";` in `clear_run_outputs`, so that a run carries no text of
  the one before, and the console prints the states of every run as it prints the first run's. The command thread
  clears it before it starts the worker thread, so no other thread writes the message then; and since every start
  calls `clear_run_outputs`, Align delay and the external mode are covered too.
- *F1, the console prints what code 72 replies*: the line takes the phase's text, as the status command chooses it,
  and the message only once the run has ended, so that the console says "aligning: Waiting for excitation." as the
  pages do. It repeats the status command's choice in a second place, unless both call one function, and it leaves
  the stale message in the run for any later reader.

F2 is proposed, as the fix at the source, with a check in `dsp_checks` that a second run on the same `FraRun` has an
empty message until its own end. F1 could follow it if the console should also name the phases.

**Fixed, as the user chose (F2).** `clear_run_outputs` sets `run.message` to the empty text first, so that every start
clears the end text of the run before. `dsp_checks` checks it on the run of finding 3, which starts an external run
right after Align delay and a second external run after the first, all on one `FraRun`: right after each start, while
the run waits for its trigger, the message is empty, where it held "Delay aligned." and "Measurement complete." before
the start. `dsp_checks`, built with MSVC from the working tree in a build folder of its own
(`fra_run_message/dsp_checks_windows.ps1` in the scripts archive), passed all its 1211 checks, the build without a
warning. Not tried with the engine running a measurement; the console's line is the same code with the message
cleared.
