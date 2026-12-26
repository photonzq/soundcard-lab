# Generator input pass-through, delay and acoustic feedback

25 December 2026 · Original source revision `208bc831` · Windows, silent offline tests

## Status after follow-up

The findings below describe the original revision. The follow-ups describe the local engine under review on 25 December, including concurrent work on resume and buffer lifetime. Only the explicitly cited revisions pin a change to a commit.

For a bench test, start with [the two signed correlation peaks](#reading-the-two-correlation-peaks). For an existing recording of feedback, see [mode spacing](#estimating-delay-from-a-family-of-modes). For the interface alone, see [the electrical test](#measuring-input-jack-to-output-jack).

| Finding | Current status |
| --- | --- |
| 1. Filtered publication | Fixed in `4bfd6467`. Timing uses the minimum write count of the selected rings, including modulation inputs. |
| 2. Filter phase | Open. The software offset still excludes filter group delay. |
| 3. Offset validity | The engine rechecks the margin on resume and remeasures when a new output starts. The calibration freshness policy remains open. |
| 4. Buffer lifetime | Fixed. The render thread acknowledges a particular input replacement after the block has consumed or dropped its borrowed buffers. |

The [pass-through checks](../../engine/diagnostics/pass_checks.cpp) exercise these paths in memory.
See [the engine interface](interfaces.md#234-what-the-engine-does) for the current behavior.

## Scope and principal result

The Generator's Input rows use `SRC_PASS`. The level, route and filters are set through the gateway. The audio path stays in the engine. The fast lock-in controller in `feedback.cpp` is a separate path. An acoustic loop closes only if an output returns to an input through the physical setup or another mixer route.

**The software offset is reproducible on a synchronized stream. The displayed latency alone cannot establish propagation delay, filter phase or stability margin.** For a direct physical check, route the return to an unused output and measure the open loop as described below.

## Timing model

The engine publishes raw input samples and then the filtered input, including any input equalisation. Before each playback block it reads the selected ring, applies the missing-frame gate, source gain and envelope, runs the row's own streaming filter if enabled, applies any modulation, sums the output routes and limits the samples. The output monitor reads the resulting samples. Raw bypasses the input filter. It still passes through the row's own filter.

For block $k$, let $n_k$ be its initial output index, $B_k$ its length, and $w_k$ the number of input frames already available. An offset $L$ reads input frame $n-L$ for output frame $n$. The last required input frame must satisfy

$$
n_k+B_k-1-L\le w_k-1
\quad\Longrightarrow\quad
L\ge n_k+B_k-w_k.
$$

With automatic latency the engine observes about one second of blocks, takes the maximum required offset, then adds the margin $M$ in frames.

$$
L_{\min}=\max_k(n_k+B_k-w_k),\qquad
M=\operatorname{round}(f_s T_m),\qquad
L=L_{\min}+M.
$$

The initial silence is a startup cost. The lookahead for the gate reads already available data without waiting. Neither adds a second continuous delay. The maximum is an empirical estimate for that second, with no guarantee against later stalls. All pass-through rows share $L$.

Suppose a test sample sent at output index $n$ returns at input index $n+\Delta$ during the same sessions. Its next appearance in the output ring through the unfiltered pass-through is at $n+\Delta+L$. The estimated loop delay is therefore $(\Delta+L)/f_s$. A requested latency $T$ selects $L=\operatorname{round}(f_sT-\Delta)$, subject to $L\ge L_{\min}+M$. The app refuses a lower request. $L$ can be signed because the rings have separate time origins.

A cable measurement of $\Delta$ estimates the transport and converter contribution, allowing for any delay in the cable test path. With speaker and microphone, the offset also includes the acoustic path at the measured peak. Count each contribution once. A broadband correlation peak can describe the dominant arrival without matching group delay at a particular frequency.

Source map at the reviewed revision

- `engine/src/ingest.cpp` lines 349–385 and `input_filter.cpp` lines 238–267 handle input publication.
- `engine/src/passthrough.cpp` lines 219–358 select the offset, prepare samples and report status.
- `engine/src/output.cpp` lines 108–173 and `generator.cpp` lines 1094–1158 process and monitor the output.
- `engine/apps/engine_main.cpp` lines 2964–2983 and 3499–3542 handle calibration and settings.
- `gateway/src/generator.cpp` lines 1644–1676 and `frontend/web/generator.js` lines 1824–1855 report the result.

## Audit findings

### 1. The default filtered route can run out of samples despite positive headroom

**Reproduced with controlled publication order.** At `passthrough.cpp` line 260, $w_k$ always comes from `PASS_RAW`. At line 324 the copy uses the selected ring. The filtered ring advances only after its packet is processed. With independent capture and render threads, rendering can occur between those two publications. With the single ASIO callback, `asio_core.cpp` lines 238–277 finish ingest and filtering before rendering the corresponding half.

In a synthetic 48 kHz test with 480-frame blocks, every tenth render ran after the raw publication and before the matching filtered publication. Both streams carried identical data. With a 2 ms margin, the engine reported 96 frames of minimum headroom. The filtered stream was actually 384 frames short at each affected render. It silenced 3,840 samples on the selected output in the final simulated second. The raw control and the filtered control with ordered publication had zero missing frames. This deliberately forces a possible interleaving. It does not estimate the frequency of dropouts on a device.

**Recommendation.** Use the least advanced write count of the distinct rings actually consumed, including modulators and the raw fallback. Use the same rule for startup, headroom and drift. On adding a slower ring, revalidate the offset before unmuting. Keep a fixed delay while playing and make any necessary realignment explicit.

**Follow-up.** With every tenth filtered packet late, a 2 ms margin now gives 576 frames at 48 kHz, including the 480-frame packet. A 0.5 ms margin gives 504 frames. Both runs had zero missing frames. The raw route and an on-time filtered route kept 96 frames at 2 ms. The extra packet is a consequence of the simulated ordering, not a fixed cost per route.

### 2. The latency display excludes filter phase

**Reproduced through the simulated ASIO core.** Each FIR below had a single unit coefficient at its centre. These deliberately chosen filters give exact known delays. The last 8,192 samples of each case matched the predicted delayed input times gain exactly. There were no missing frames.

| Rate | Callback frames | Margin | Input FIR delay | Row FIR delay | Reported L | Actual digital shift |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 192 kHz | 256 | 2 ms | 0 | 0 | 384 | 384 |
| 192 kHz | 256 | 0.5 ms | 0 | 0 | 96 | 96 |
| 192 kHz | 32 | 0.5 ms | 0 | 0 | 96 | 96 |
| 48 kHz | 64 | 2 ms | 127 | 0 | 96 | 223 |
| 48 kHz | 64 | 2 ms | 0 | 511 | 96 | 607 |
| 48 kHz | 64 | 2 ms | 127 | 511 | 96 | 734 |

The final case gives $734/48000=15.292$ ms in the digital path. The 2 ms setting describes 96 of those frames. A symmetric $N$-tap FIR contributes $(N-1)/2$ frames of group delay away from phase discontinuities. General FIRs and IIRs require the actual phase response. The digital shift above excludes the physical interface.

**Recommendation.** Separate transport, calibration status and filter group delay in the display. Show filter phase at the frequency of interest. Preserve any known polarity inversion even if the group delay is zero.

### 3. Calibration and the fixed offset need an explicit validity policy

**Source finding.** `gateway/src/delta.cpp` lines 94–115 check freshness using the stream pair. A stale calibration can be flagged in the interface while its numerical value remains in the engine's fixed-latency arithmetic. `main_page.cpp` line 443 can also resend the stored offset when connecting to an engine. A fresh hand-entered value and a measured value share the Generator's availability flag. ASIO latency-change notifications update the driver data without an explicit pass-through recalibration at `engine_main.cpp` lines 5066–5075.

The consequences follow directly from the fixed-latency equation. At 48 kHz a stale offset error of 240 frames creates a 5 ms target error if the request is accepted. A synthetic 10 ms request gave $L=480$ with zero calibration, $L=240$ with a 240-frame calibration, and refusal with 432 frames against a 96-frame reserve.

**Reproduced separately.** `passthrough.cpp` lines 244–247 retain the playing offset with no active sources. During a simulated one-second idle interval the input fell behind by one 480-frame packet. Restoring the source with that relative shift retained $L=96$ and produced negative headroom and missing samples. This is a stress case with a persistent counter shift.

**Recommendation.** Keep automatic offset available with an explicit uncalibrated status. Require a current measured or deliberately supplied offset for a target expressed in physical milliseconds. Recheck feasibility on resume, device restart, changes of latency and changes of selected rings. Do not silently move a live loop in time.

**Follow-up.** On the first block after idle, the engine tests whether the saved offset still covers the selected rings and the requested margin. A feasible offset plays immediately. Otherwise the normal one-second measurement runs in silence. With the 480-frame shift above, automatic mode selected 576 frames instead of 96 and played with no missing frames. A fixed 5 ms request was refused. A new output also invalidates the offset because its frame index restarts at zero even if capture continues. An isolated late block during continuous playback still reports a deficit without changing the offset.

### 4. Input handover has a possible buffer lifetime race

**Static interleaving, no crash reproduced.** `pass_swap_input` reads the epoch before exchanging the input pointer at `passthrough.cpp` lines 85–95. The render thread publishes the epoch at the end of `pass_block`. The generator still consumes the input's data and gate pointers afterwards in `gen_render`. If the swapping thread pauses between reading the epoch and exchanging the pointer, one block can finish and another can take the old input. The second epoch increment can then release the old input while the generator is still using it. The existing timeout check covers a stalled render thread but misses this ordering.

**Recommendation.** Acknowledge replacement only after the last consumer of the old buffers finishes. Use an explicit handover generation observed by the render thread, with acknowledgement after rendering or muting the block. Keep this nonblocking on the audio side. Add a test pausing the swapping thread before exchange and the renderer before sample consumption.

**Follow-up reproduction.** A controlled replay on `4bfd6467` split the old swap into its individual operations. The old counter read 110. One full render and preparation of the next block advanced it to 112 before the pointer exchange. The old release condition was now true. Both pointers in the generator still belonged to the old input, and the subsequent render consumed the expected sample. The test kept the allocation alive throughout.

**Why the new ordering works.** The main thread installs the pointer and then publishes a generation with release ordering. The single render thread acquires the generation before loading the pointer. A block that observes the new generation must also observe its pointer exchange or a later one. A block interrupted between these two loads can use the new input but can acknowledge only the earlier generation. After rendering or muting, the renderer clears the borrowed pointers and releases the generation it observed. The main thread acquires that acknowledgement before reclaiming the old buffers. On a detach timeout the engine restores the input and refuses the reopen. During shutdown it joins the renderer before retrying the detach.

## Physical interpretation

For a single active return, include the sign of the entire path in its complex open-loop response $G(f)$. Let $u$ be an injected signal and $y$ the signal driving the speaker. With a positive summing convention,

$$
y=u+Gy,\qquad (1-G)y=u,\qquad \frac{y}{u}=\frac{1}{1-G}.
$$

Writing $G=r e^{j\phi}$ gives

$$
|1-G|^2=1+r^2-2r\cos\phi=(1-r)^2+4r\sin^2(\phi/2).
$$

At a linear oscillation threshold $G=+1$. A peak below threshold can occur with $r<1$ and alone supplies no phase margin. A sustained tone can also reflect clipping, gain control or a transducer resonance. At a unity-gain crossing, check the phase relative to $0^\circ$ modulo $360^\circ$ for positive summation. In the conventional negative-feedback convention use $-G$ and the critical point $-1$. Inspect all crossings and the Nyquist plot, particularly with reflections. If the open path is stable and $|G|<1$ everywhere, there is no unity-gain crossing at which to report a classical phase margin.

For $G(f)=A(f)e^{-j2\pi fT}$, a reinforcing mode at $f_m$ satisfies $\arg A(f_m)-2\pi f_m T=-2\pi m$. Both the integer $m$ and the residual phase are unknown. Even with a positive phase-flat $A$, 1 kHz is compatible with 1, 2, 8 or 20 ms. Moving the microphone closer changes coupling, propagation and reflections, and can select another mode.

For two **adjacent** reinforcing phase crossings on a monotone phase branch, define $\tau_g=-(1/2\pi)d\phi/df$. The drop in unwrapped phase is $2\pi$, so

$$
\int_{f_m}^{f_{m+1}}\tau_g(f)\,df
=-\frac{\phi(f_{m+1})-\phi(f_m)}{2\pi}=1,\qquad
\overline{\tau_g}=\frac{1}{f_{m+1}-f_m}.
$$

A spacing of 125 Hz suggests 8 ms of average loop group delay under these conditions. Two audible peaks can skip modes. This estimate includes all components of the return. A high-risk frequency is better identified by small $|1-G|$ together with a reliable complex measurement.

### Estimating delay from a family of modes

Use an existing spectrum of ringing or predict the modes from the measured open-loop phase below. Leave the loop open for new measurements. There is no need to induce sustained feedback.

1. Look for several peaks in a band where the return magnitude varies slowly. Resolve them with a record long enough that $1/T_{\rm record}$ is small compared with their spacing. A single tone and its distortion harmonics can also form a regularly spaced series.
2. List the frequencies in order and inspect **each gap**. For example, 870, 995, 1120, 1245 and 1370 Hz give four intervals across 500 Hz. With consecutive crossings the phase falls by $4\times 2\pi$, so the band-average delay is $4/500=0.008$ s. If 1120 Hz is invisible, interpreting the 250 Hz gap as one interval gives a spurious 4 ms.
3. Check the assignment against the unwrapped phase of the open-loop transfer. Each interval should contain one full turn and the candidate frequencies should lie near reinforcing phase. Reject ambiguous gaps, deep nulls and bands where phase reverses direction. A room resonance can move a magnitude peak away from a phase crossing.
4. As a control, leave the geometry fixed and add a known delay in the open return. Verify the actual change in $L$ after settling. An extra 48 frames at 48 kHz adds 1 ms. A delay-dominated 8 ms family should then have predicted phase crossings about $1/0.009=111.1$ Hz apart. Peaks in the speaker-to-microphone response alone should stay put.

Report the band, assumed number of intervals and spread of the individual spacings. With a single peak or uncertain mode count, use correlation. The spacing estimates a phase slope. Phase margin also requires the loop magnitude and the absolute phase at each unity-gain crossing.

## Measuring the path while leaving the loop open

1. Use a single drive channel and a spare output. Disconnect the spare from any speaker and disable direct monitoring or mixer routes that would close the loop. Keep the microphone input row off the speaker output.
2. Drive Output 1 with a low-level broadband test signal. Route Input 1 only to unused Output 2 with the gain and filters to be evaluated. Keep all gains fixed and signals below clipping. Wait for a steady playing state and check missing frames and drift.
3. On **Correlation**, select **Out 1 × In 1** and **Out 2 × In 1**, with the same offset. Use a sufficiently long record and aperiodic excitation. For a pure-delay check, bypass filtering and use linear correlation. With a common offset $a$, a drive-to-input lag $d$ and return delay $L$, the two signed peaks are $d-a$ and $-L-a$. Subtraction gives $d+L$. Under strong dispersion or multipath a peak difference can depart from the phase-derived delay.
4. For loop gain and phase, save **Generator → Output in time → Save CSV**. `gateway/src/files.cpp` lines 494–511 export the synchronized full-rate output channels. Use a span much longer than the loop impulse response and average the cross- and auto-spectra over multiple records. With $X$ the drive and $Y$ the digital return, the H1 estimate and magnitude-squared coherence are

$$
\widehat G(f)=\frac{\langle X^*Y\rangle}{\langle |X|^2\rangle},\qquad
\gamma^2(f)=\frac{|\langle X^*Y\rangle|^2}{\langle |X|^2\rangle\langle |Y|^2\rangle}.
$$

Use the exact return gain and polarity intended for the speaker route. This measures up to the digital summing point, so the unused output's DAC adds no delay. Keep absolute gain and propagation phase. Avoid normalisation, time alignment that removes the loop delay, and phase estimates across deep nulls. The ratio assumes a single linear, time-invariant loop with the excitation independent of other microphone noise.

**Synthetic verification of step 3.** With $d=300$ frames and $L=96$ at 48 kHz, the engine's linear correlation produced peak pairs $(300,-96)$, $(50,-346)$ and $(0,-396)$ to the nearest frame for offsets 0, 250 and 300. All three differences recovered 396 frames, or 8.25 ms.

### Reading the two correlation peaks

With the wiring above, enable both outputs and the input in Settings. Open both correlation rows together so they share a time origin. For a first pass at 48 kHz use **Estimator → Linear, zero-padded**, **Record length → 8192**, **Offset → None**, and **Averaging → Linear, records** with 16 records. Restart averaging after every routing or delay change. Use a fresh offset record if the page reports that the output is behind. Increase the record length if either peak approaches the shaded area. The automatic search covers the central $70\%$ of the linear lag range, or about $\pm119.5$ ms at these settings.

Read the **signed lag** of each peak in frames. The sign of its height describes polarity and is independent of the lag sign. A drive sample at output index $n$ reaches the input at $n+d$ and the return output at $n+d+L$. The page subtracts the same pairing offset $a$ from both lags. Thus

$$
\begin{aligned}
p_1&=(n+d)-n-a=d-a,\\
p_2&=(n+d)-(n+d+L)-a=-L-a,\\
T_{\rm loop}&=\frac{p_1-p_2}{f_s}=\frac{d-a-(-L-a)}{f_s}=\frac{d+L}{f_s}.
\end{aligned}
$$

For example, $[50-(-346)]/48000=8.25$ ms. If the table is already in milliseconds, just subtract the second lag from the first. The difference already includes the pass-through offset and the measured physical return. Adding the calibration or $L$ again would double count it.

Repeat with independent noise records and record the median and range. Inspect the curves for competing reflections. Use the plot's region selection to follow the same arrival across runs and state whether it is the earliest credible arrival or the strongest. With filters enabled, also compare the direct Output 1 to Output 2 correlation from the synchronized CSV. For a frequency-specific result use the slope of the unwrapped H1 phase over a coherent band. A filtered broadband peak and that local group delay can legitimately differ.

### Measuring input jack to output jack

To isolate the generator path, split a broadband electrical source between the input jack under test and channel A of a simultaneous two-channel recorder or oscilloscope. Route that input to the output jack under test and connect the output to channel B of the same recorder. Disconnect the speaker and disable hardware monitoring. Match the recorder channels and first feed the same signal to both to measure their relative skew.

For real signals define $R_{AB}[k]=\sum_n A[n]B[n+k]$. If $B[n]=gA[n-D]$, then $R_{AB}[k]=gR_{AA}[k-D]$. The largest absolute peak is at $k=D$ for a unique broadband autocorrelation peak, even with inverted polarity. With the same channel order for both measurements,

$$
T_{\rm jack}=\frac{k_{\rm through}-k_{\rm skew}}{f_{\rm recorder}}.
$$

Use the recorder's sample rate. This result includes the input ADC, buffering, selected DSP and output DAC. Compare it with the software prediction first with both filters bypassed, then with the intended filters. The speaker and microphone are outside this test. An unexpected near-zero copy alongside the delayed peak suggests a parallel direct-monitor route.

## Historical hardware evidence and acceptance checks

At 192 kHz and 256 ASIO frames the repository's E2x2 test measured 1,163.29 frames (6.059 ms) over an analog cable. The driver reported 1,216 frames (6.333 ms). The 52.71-frame discrepancy corresponds to 98.8 degrees at 1 kHz. With aligned input and output origins and no filters, adding 2 or 0.5 ms to the historical measured return gives **8.059 or 6.559 ms**. These are estimates for that configuration. A different driver, buffer, path or session needs its own measurement. See `notes/framework/framework_plan.md` lines 26888–26911 and `notes/framework/research_records/asio_plan/asio_stream_e2x2_noise.txt`.

Existing `pass_checks`, `asio_core_checks` and `generator_page_check.js` passed. The additional tests used the real engine code with simulated data and no audio device. No microphone, speaker, feedback oscillation or current interface latency was measured. For a low-delay configuration verify under sustained load that missing frames, drift, clipping and overruns stay acceptable and that the measured return remains stable over restarts.

### References

The positive-feedback phase condition and spacing of potential feedback frequencies are discussed in [Rane, Understanding Acoustic Feedback and Suppressors](https://www.ranecommercial.com/legacy/note158.html). For gain and phase crossover definitions, multiple crossings and feedback polarity, see [Assessing Gain and Phase Margins](https://www.mathworks.com/help/control/ug/assessing-gain-and-phase-margins.html) and [allmargin](https://www.mathworks.com/help/control/ref/dynamicsystem.allmargin.html). The H1 transfer estimate is described in [Transfer Function Estimate](https://www.mathworks.com/help/signal/ref/tfestimate.html).
