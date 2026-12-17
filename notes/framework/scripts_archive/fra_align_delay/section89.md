## 89. A delay alignment kept for stepped runs with one input

The stepped sine with one input finds the path's delay from a 0.35 s noise pilot played before its steps, and refuses
the run when it does not find it (Section 24.6). On a weak path the run then fails, although its steps, each measured
in a narrow band over its dwell, would have had signal enough. The offset the pilot finds stays the same while both
streams run (Section 24.6). The user therefore asked for an Align delay button that measures it at the drive level over
a time of its own, kept for the runs that follow. Without a delay kept, a run is to align once by itself; with a
reference input nothing is to change. While this was built, the pilot's acceptance turned out not to be a test of
significance (Section 89.3), and the user chose a limit that falls with the pilot's length. It is built: the engine keeps
the delay (Section 89.2), a pilot counts as found above $6/\sqrt{N}$ (Section 89.3), the gateway and the page show and
set it (Section 89.4); Section 89.5 says what a kept delay does not follow, and Section 89.6 lists the checks.

### 89.1 What the user chose

- **Align delay** in the Run panel, beside Run and Cancel, with an **Align time (s)** field (default 1 s, at least
  0.1 s; kept with the setup as `align_s`, and in presets). It plays a noise pilot of that length at the Stimulus peak
  on the Stimulus outputs, finds it on the Response input, and keeps the delay found.
- A stepped run with one input uses the delay kept and plays no pilot. Without one it aligns on its own 0.35 s pilot as
  before and keeps what it finds, so that only the first run on a pair of streams aligns.
- With a reference input (Two channels) nothing changes: each run aligns on its pilot on the Reference input, and
  neither uses nor replaces the delay kept. The impulse methods align on their excitation as before, and the Impedance
  page's runs, which always have a reference input (U1), are not affected.
- The delay kept is dropped only when either stream reopens. The user chose this over also dropping it after a break, an
  underrun, or a change of output or Response input.
- A run with a delay kept skips its pilot and starts its first step about 0.35 s sooner.
- A line under the buttons gives the delay kept in ms and in frames, its quality and when it was taken, and × forgets
  it. The field, the button and the line are hidden for two channels and for the impulse methods.
- A pilot counts as found when its quality reaches $6/\sqrt{N}$ (Section 89.3), for Align delay and for a run's own
  pilot alike.

### 89.2 The engine keeps the delay

The delay is the run's `offset_frames`: the input index at which the pilot's first frame arrives, less the output index
at which it was played. It is the streams' index offset, random at each opening, plus the path's delay (Section 24.6).
The engine keeps it in the FRA run's state (`FraAlignment` in `engine/src/fra_run.h`), with the generation and session
of both streams (`FraStreamKeys`, as `StreamStatus` gives them), the output and the Response input, whether it was taken
on the filtered input, its quality, the pilot's length, whether a run's own pilot or Align delay took it, and the time.
Code 79 (`CMD_FRA_ALIGN`) reads it, measures it, or forgets it (interfaces.md, Section 13.5).

**Align delay.** `fra_align_start` builds the pilot alone with `gen_add_pilot`: a stepped-sine schedule without steps,
whose prelude holds the pilot and 0.10 s of silence, after which the source has ended. The pilot has the seed and the
5 ms raised-cosine edges of a run's pilot, uniform noise of peak $A_g = 10^{L/20}$ for the Stimulus peak $L$ (dBFS), so
its rms is $A_g/\sqrt{3}$. It goes through the FRA slot's filter as a run's pilot does. The worker (`run_align`) reads
the pilot as the output ring holds it and the input from the moment of the start, over the pilot's length plus the
search (the streams' buffering plus 0.5 s). It finds the pilot on the Response input, refuses on an underrun or on
the output's level limit as a run does, keeps the delay, and ends with "Delay aligned.". It counts no steps (its total
is 0, by which the status marks an alignment) and publishes no result, so the result shown stays.

**A stepped run without a reference input.** `fra_start` takes the delay kept when its keys equal the streams' keys
now; one kept for other keys is dropped there (`fra_alignment_now`). With a delay kept, the schedule has no pilot: 0.10 s
of silence, then the first step. `run_steps` puts the excitation's first frame at input index
$n_0 = s + \mathrm{round}(o)$, $s$ the output index of the start and $o$ the delay kept, and turns each point's phase by
the fraction $o - \mathrm{round}(o)$ as it did with the pilot's. Without a delay kept, the run aligns on its pilot as
before and keeps what it found. The first window then begins
$0.10\ \mathrm{s} + t_\mathrm{settle}$ after $n_0$ rather than $0.35\ \mathrm{s} + 0.10\ \mathrm{s} + t_\mathrm{settle}$:
at 48 kHz with the default settling of 70 ms, $4800 + 3360 = 8160$ frames rather than $16800 + 4800 + 3360 = 24960$.

The worker writes a delay it found into the run's state and then sets a flag; the command thread moves it into the delay
kept at the next start, or when code 79 reads it. A new run starts only after the previous worker has been joined, so
the two never write it at once.

### 89.3 When a pilot counts as found

The engine's quality is the correlation at the peak of the cross-correlation of the pilot $x$ as played with the input
$y$,

$$
q = \frac{\left|\sum_{n} x(n)\,y(n+\ell)\right|}{\sqrt{\sum_{n} x(n)^2 \sum_{n} y(n+\ell)^2}},
$$

$\ell$ the lag of the peak and the sums over the $N$ frames of the pilot: 1 for a scaled, delayed copy (`estimate_delay`
in `engine/src/xcorr.cpp`). Until now a run accepted $q \geq 0.02$ whatever $N$.

**Unrelated noise.** Let $y = w$ be white noise of variance $\sigma_w^2$, independent of the pilot of variance
$\sigma_x^2$. At any lag the sum $\sum_n x(n)\,w(n+\ell)$ has mean 0 and variance $N\sigma_x^2\sigma_w^2$, and the
denominator is about $\sqrt{N\sigma_x^2 \cdot N\sigma_w^2} = N\sigma_x\sigma_w$. The correlation at one lag therefore
scatters with the standard deviation

$$
\sigma_q = \frac{\sqrt{N}\,\sigma_x\sigma_w}{N\,\sigma_x\sigma_w} = \frac{1}{\sqrt{N}}.\tag{328}
$$

Over $L$ lags, each nearly independent for a white pilot, the largest magnitude is about

$$
q_\mathrm{noise} \approx \frac{\sqrt{2\ln L}}{\sqrt{N}}.\tag{329}
$$

The search spans the streams' buffering plus 0.5 s; with an assumed 0.1 s of buffering, $L = 0.6\ \mathrm{s} \times f_s$,
28800 lags at 48 kHz and 115200 at 192 kHz, and $\sqrt{2\ln 28800} = 4.53$. A run's pilot of 0.35 s at 48 kHz has
$N = 16800$, $\sigma_q = 1/\sqrt{16800} = 0.00772$, and $q_\mathrm{noise} = 4.53 \times 0.00772 = 0.035$, above the
former limit 0.02. That limit lay $0.02/0.00772 = 2.59$ standard deviations up, and the expected number of lags above
it is

$$
2L\,Q(k) = 2 \times 28800 \times Q(2.59) = 275,\tag{330}
$$

with $Q(k) = \tfrac{1}{2}\mathrm{erfc}(k/\sqrt{2})$ the Gaussian tail and $k$ the limit in standard deviations. So a
run on a path whose pilot was lost took the largest noise peak as its delay instead of refusing. The engine check
confirms it: unrelated noise against a 0.35 s pilot reached $q = 0.031$ over 24000 lags.

**The limit chosen.** A pilot counts as found when $q \geq k/\sqrt{N}$ with $k = 6$ (the user's choice, from 5, 6 and
7; `kFraPilotSigmas` in `engine/src/fra_run.h`). By Eq. (330) with $Q(6) = 9.87 \times 10^{-10}$, unrelated noise passes
it in $2 \times 28800 \times 9.87 \times 10^{-10} = 5.7 \times 10^{-5}$ of the alignments at 48 kHz and
$2.3 \times 10^{-4}$ at 192 kHz.

**What a longer pilot reaches.** Let $y(n) = a\,x(n - \ell_0) + w(n)$, with the per-sample signal-to-noise ratio
$b = a^2\sigma_x^2/\sigma_w^2$ at the input. At $\ell_0$ the numerator is about $aN\sigma_x^2$ and the denominator about
$\sqrt{N\sigma_x^2 \cdot N(a^2\sigma_x^2 + \sigma_w^2)}$, so

$$
q \approx \frac{a\,\sigma_x}{\sqrt{a^2\sigma_x^2 + \sigma_w^2}} = \sqrt{\frac{b}{1+b}},\tag{331}
$$

whatever $N$: against a fixed limit a longer pilot reaches no weaker path, and the former 0.02 asked for
$b \geq 4.0 \times 10^{-4}$, $-34$ dB, at any length. Against $6/\sqrt{N}$, Eq. (331) reaches the limit at

$$
b = \frac{k^2}{N - k^2},\tag{332}
$$

where half the alignments find the pilot, since $q$ scatters by $1/\sqrt{N}$ about its mean. For 1 s at 48 kHz,
$b = 36/(48000 - 36) = 7.5 \times 10^{-4}$, $-31.2$ dB; for 10 s, $-41.2$ dB. A run's own 0.35 s pilot at 48 kHz now
needs $-26.7$ dB, where it needed $-34$ dB before; below $-27$ dB the former rule's peak could already be noise's
(Eq. 329). At 192 kHz the run's own pilot is accepted from 0.023, close to the former 0.02. Table 211 gives the numbers,
and Figure 231 draws the limit against the pilot's length.

*Table 211. The pilot's acceptance against its length $T$: $N = Tf_s$, the limit $6/\sqrt{N}$ (Eq. 328), the largest
correlation of unrelated noise over $L = 0.6\ \mathrm{s} \times f_s$ lags (Eq. 329), the expected number of those lags
above the former 0.02 (Eq. 330), the chance per alignment that noise passes $6/\sqrt{N}$, and the weakest per-sample
signal-to-noise ratio found in half the alignments (Eq. 332). From `scripts_archive/fra_align_delay/fig_align_threshold.py`.*

| $f_s$ | $T$ (s) | $N$ | $6/\sqrt{N}$ | Largest noise $q$ | Lags above 0.02 | Noise passes $6/\sqrt{N}$ | $b$ reached |
|---|---|---|---|---|---|---|---|
| 48 kHz | 0.35 | 16800 | 0.0463 | 0.0350 | 275 | $5.7 \times 10^{-5}$ | −26.7 dB |
| 48 kHz | 1 | 48000 | 0.0274 | 0.0207 | 0.34 | $5.7 \times 10^{-5}$ | −31.2 dB |
| 48 kHz | 3 | 144000 | 0.0158 | 0.0119 | $9 \times 10^{-10}$ | $5.7 \times 10^{-5}$ | −36.0 dB |
| 48 kHz | 10 | 480000 | 0.0087 | 0.0065 | $3 \times 10^{-39}$ | $5.7 \times 10^{-5}$ | −41.2 dB |
| 192 kHz | 0.35 | 67200 | 0.0231 | 0.0186 | 0.025 | $2.3 \times 10^{-4}$ | −32.7 dB |
| 192 kHz | 1 | 192000 | 0.0137 | 0.0110 | $2 \times 10^{-13}$ | $2.3 \times 10^{-4}$ | −37.3 dB |
| 192 kHz | 3 | 576000 | 0.0079 | 0.0064 | $6 \times 10^{-47}$ | $2.3 \times 10^{-4}$ | −42.0 dB |
| 192 kHz | 10 | 1920000 | 0.0043 | 0.0035 | $6 \times 10^{-164}$ | $2.3 \times 10^{-4}$ | −47.3 dB |

With 0.34 lags expected above 0.02 for 1 s at 48 kHz, unrelated noise would have passed the former limit in
$1 - e^{-0.34} = 29$ % of the alignments. A path that passes only part of the pilot's band lowers $b$ as Section 24.6
says, and a longer Align time makes up for it by Eq. (332): each doubling of $T$ halves the $b$ reached, 3 dB.

![Figure 231](figures/framework_fra_align_threshold.png)

*Figure 231. The pilot's acceptance against its length: the limit $6/\sqrt{N}$ (solid) and the largest correlation of
unrelated noise over 0.6 s of lags (dashed), at 48 kHz (blue) and 192 kHz (red), and the former limit 0.02 (dotted);
grey lines at 0.35 s (a run's own pilot) and 1 s (the Align time's default). From
`scripts_archive/fra_align_delay/fig_align_threshold.py`.*

### 89.4 The gateway and the page

The page sends `{type: "fra", action: "align"}` with the Align time, the stimulus peak, the outputs Run would drive, the
Response input and the filtered input's box, and `{action: "forget"}` for ×. The gateway answers each with `fra_reply`,
refuses Align delay while the Sweeps page runs a sweep as it refuses Run, and reads the delay kept with code 79 whenever
the FRA's phase changes, after forget, when either stream's generation or session changes, and once after it starts.
It sends `fra_align` to the pages that show the FRA when the delay kept changed, and to a page that opens. The status of
an alignment carries `kind: "align"`, so that the page shows "Delay aligned." where a run's "Measurement complete." is
left to the result bar (interfaces.md, Section 13.5).

On the page (Figure 232), Align time (s) sits in the setup's grid after Minimum dwell, in a form of its own, so that Run
does not refuse a run for it; Align delay is enabled when Run would be; the line has a fixed room of two lines, so that
nothing below moves when a delay is kept or forgotten, and its title adds the output, the input and how the delay was
taken. The Align time's information tip gives Eqs. (328) to (332) in short; the magnitude's, the phase's and the
setup's tips now say that the path's delay is the one kept, or else one found from the 0.35 s pilot.

![Figure 232](figures/framework_fra_align_panel.png)

*Figure 232. The Measurement setup panel with the stepped sine on one input: Align time (s) after Minimum dwell, Align
delay beside Run and Cancel, and the line of the delay kept, with none kept (left, × disabled) and one kept (right).
Rendered by headless Edge from the page's markup and style sheets, the line's text as `web/fra.js` writes it. From
`scripts_archive/fra_align_delay/render_align_panel.py`.*

### 89.5 What a kept delay does not follow

The delay kept holds the path's delay as it was when it was taken, and the user chose to drop it only when a stream
reopens. A run whose path differs therefore uses it as it is:

- **Another output, Response input or the filtered input.** The phase differs from what the run's own pilot would have
  given by $360^\circ \times f \times \Delta o / f_s$, $\Delta o$ the difference between the delay kept and the one the
  run would find. One frame at 48 kHz turns the phase at 10 kHz by $360^\circ \times 10000 \times 1/48000 = 75^\circ$;
  the gain is unaffected. The filtered input's ring has the input's indices, and its broadband pilot arrives later by the
  filter's delay.
- **A step the engine does not see.** The E2x2's steps of 48 frames at 192 kHz (Section 24.6) leave the streams' keys as
  they were. A run's own pilot would have found the new offset; the delay kept does not, and turns the phase by
  $360^\circ \times 1000 \times 48/192000 = 90^\circ$ at 1 kHz.

Align delay again, or ×, after a change of path, or when the phase of a known device looks turned. A run still refuses
a window with a break in it, as before.

### 89.6 Checks

- `engine/diagnostics/dsp_checks.cpp`, "FRA delay alignment": the check plays the render and capture threads, through a
  device of gain 0.5 and a delay of 137 frames, with the input's indices 5000 ahead of the output's. The first run, with
  no delay kept, finds the offset 5137 frames exactly, starts its first window 24960 frames after the excitation's input
  index, plays its pilot at an rms of 0.05766 against $0.1/\sqrt{3} = 0.05774$, and keeps the delay with quality 1.000.
  The second run, on the same streams, uses that offset, starts after 8160 frames with silence before its first step,
  and finds none of its own. Both measure every point at $-6.0206$ dB within $7 \times 10^{-8}$ dB and 0° within
  $4 \times 10^{-9}$°. A third run, after a reopen (other keys), aligns again and keeps the new delay. A run with a
  reference input aligns on its own pilot and leaves the delay kept as it was. Align delay of 0.5 s ends with "Delay
  aligned.", counts no steps, measures no table, plays nothing after its pilot, and keeps 5137 frames; × forgets it.
  0.05 s, 20 s and a Response input of 6 of 2 are refused with their causes. Unrelated noise against a 0.35 s pilot
  reaches 0.0313, above 0.02 and below 0.0463; a run with no path ends "No alignment signal found." and keeps nothing.
  A path at $-30$ dB per sample is found by a 3 s Align delay, at 5136.991 frames and quality 0.0311 against
  $\sqrt{10^{-3}/1.001} = 0.0316$. All 737 checks pass.
- `gateway/checks/fra_check.cpp`: code 79 with the level, the time, the packed outputs and the Response input;
  `fra_reply` with the run and a total of 0; the alignment's status with `kind: "align"`, a stepped run's without; the
  read when the phase changes, none when nothing changed; `fra_align` with every field from the packed word, its time
  kept for the same delay read again; forget's code 79 and the message that none is kept; Align delay refused while a
  sweep runs. The first poll now sends five messages, the alignment among them, where the reference said four. 167
  checks pass.
- `frontend/checks/fra_page_check.js`, "Align delay and the delay kept": shown for the stepped sine on one input and
  hidden otherwise; the message Align delay sends; the button and Run while it aligns; "Delay aligned." on the run's
  line; the line with a delay kept, by Align delay and by a run, and none after ×; `align_s` sent with the setup and
  followed; the line cleared by an engine restart. The FRA-17 check follows the setup tip's new wording. All 27 page
  checks pass.
- `build.ps1 -RunChecks`: the 8 engine diagnostics, the 32 gateway check programs and the 27 page checks pass, with no
  compiler warning.
- Not tried live: a run with the engine on a device, and the page in a browser; the Linux build.
