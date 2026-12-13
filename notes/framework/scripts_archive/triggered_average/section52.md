## 52. Triggered averaging of the scope and the spectrum

A signal that repeats with a trigger, a pulse, a tone burst or the response to the generator's own tone, can be
recovered from noise much larger than itself by averaging the records that the trigger starts, sample by sample: the
part locked to the trigger is the same in every record, and noise that is not averages away. HP's analysers called
this time averaging (`hp_dsa_comparison.md`, Table 1). The user asked for it with a careful choice of how it is
switched on, and chose, of the designs offered: each panel its own switch, next to what it changes; the waveform
measurements of the averaged trace; every record aligned to its trigger to a fraction of a sample; and the averaging
kinds of the spectrum's Averaging box. This section gives the definitions, the design and the checks; the contract is
in interfaces.md, Section 31.

### 52.1 The scope's average of triggered records

Let the scope's span be $S$ frames with $P$ of them before the trigger, and let trigger $j$ fall at the fractional input
index $t_j$ (Section 11 of interfaces.md: the edge trigger interpolates its crossing between frames; the generator
trigger computes it from the tone's phase). The record of trigger $j$ is the signal at the times

$$
x_j[i] = x(t_j - P + i) , \qquad i = 0, \ldots, S - 1 , \tag{202}
$$

so that sample $P$ of every record lies on its trigger. The linear average of $m$ records and the exponential one with
the time constant $N$ records are, with the weights of the spectrum's averages (Section 11.2 of interfaces.md),

$$
\bar x_m = \bar x_{m-1} + \frac{x_m - \bar x_{m-1}}{m} \quad (m \le N \text{ or linear}) , \qquad
\bar x_m = \bar x_{m-1} + \frac{x_m - \bar x_{m-1}}{N} \quad (m > N,\ \text{exponential}) , \tag{203}
$$

the first being the plain mean $\frac{1}{m}\sum_{j=1}^m x_j$. If each record is the locked waveform $s[i]$ plus noise
$n_j[i]$ of rms $\sigma$, independent between records, the mean holds $s[i]$ and noise of variance $\sigma^2/m$:

$$
\bar x_m[i] = s[i] + \frac{1}{m}\sum_{j=1}^{m} n_j[i] , \qquad
\sigma_{\bar x} = \frac{\sigma}{\sqrt m} , \tag{204}
$$

64 records lowering the noise by $20\log_{10}\sqrt{64} = 18.1$ dB and 1024 by 30.1 dB. The exponential average settles
at the variance of $2N - 1$ records (interfaces.md, Section 14.5). Only triggered traces are added: in Auto mode the
traces taken without a trigger are left out, and free running adds nothing. While the average runs the scope takes every
trigger whose trace does not overlap the one before, as for the persistence (interfaces.md, Section 24.1), rather than
one at a time.

### 52.2 Aligning each record to its trigger

The input is read at whole frames, while $t_j - P$ is fractional. Each record is therefore resampled: with
$t_0 = t_j - P$, $\mu = t_0 - \lfloor t_0 \rfloor$ and $H = 16$,

$$
x_j[i] = \sum_{k=-H+1}^{H} x\bigl[\lfloor t_0 \rfloor + i + k\bigr]\, h(k - \mu) , \qquad
h(u) = \frac{\sin \pi u}{\pi u} \cdot \frac{I_0\!\bigl(\beta\sqrt{1 - (u/H)^2}\bigr)}{I_0(\beta)} , \tag{205}
$$

a windowed sinc of 32 taps with Kaiser's window, $\beta = 7$, $I_0$ the modified Bessel function of order zero. For a
component $e^{i 2\pi f n}$ ($f$ in cycles per frame) the result is the wanted $e^{i 2\pi f (t_0 + i)}$ times

$$
G(f, \mu) = \sum_{k=-H+1}^{H} h(k - \mu)\, e^{\,i 2\pi f (k - \mu)} , \tag{206}
$$

whose magnitude lies within 0.003 dB of 1 up to $f = 0.40$ at every shift $\mu$, and is at worst $-0.39$ dB at
$0.45$ (the gateway's and the engine's checks, Figure 146). Aligning to the nearest frame instead leaves each record
shifted by $u_j$, spread evenly over $\pm\tfrac12$ frame, and the average keeps of each component the mean
$\mathrm{E}\,e^{i 2\pi f u}$:

$$
\int_{-1/2}^{1/2} e^{\,i 2\pi f u}\, du = \frac{\sin \pi f}{\pi f} , \tag{207}
$$

$\sin(\pi/4)/(\pi/4) = 0.900$, $-0.91$ dB, at a quarter of the sample rate and $-3.1$ dB at $0.45$, however many records
are averaged: an error the resampling removes, at the cost of $2H = 32$ multiplications per sample of each record. The
records need $H$ frames beyond the trace, so their triggers wait in a queue of 64 until those frames have arrived; a
record whose frames contain a break or were overwritten is left out and counted (`skipped`).

The trigger's own jitter is not removed. An edge trigger on a signal with noise of rms $\sigma_n$ crosses its level
with the slope $\dot x$ at a time off by about $\sigma_t = \sigma_n/\dot x$, and a component at frequency $f$ (Hz) then
keeps, for Gaussian jitter, $\mathrm{E}\,e^{i 2\pi f \delta} = e^{-(2\pi f \sigma_t)^2/2}$:

$$
g_\mathrm{jitter}(f) = e^{-(2\pi f \sigma_t)^2 / 2} , \qquad \sigma_t = \frac{\sigma_n}{\dot x} . \tag{208}
$$

For a tone of amplitude $A$ at $f_0$, $\dot x = 2\pi f_0 A$ at its zero crossing; 0.5 FS at 1 kHz with 0.02 FS of noise
gives $\sigma_t = 0.02/(2\pi \times 1000 \times 0.5) = 6.4\ \mu$s and at 1 kHz $e^{-(2\pi \times 1000 \times 6.4 \times
10^{-6})^2/2} = 0.9992$, $-0.007$ dB, but at 10 kHz $-0.70$ dB. The generator trigger follows the tone's phase and has
none of this jitter, so the bubble recommends it for a signal buried in noise.

![Figure 144](figures/framework_tavg_engine.png)

*Figure 144. The chosen design: the engine takes every trigger, copies its record with the margin from the input ring,
resamples it to its trigger's time and adds it; the scope's slot shows the average reduced to pixels, and slot 9 holds
it at full rate for the gateway's measurements. Drawing: `scripts_archive/triggered_average/fig_triggered_average.py`.*

![Figure 145](figures/framework_tavg_page.png)

*Figure 145. The rejected design: averaging in the page the traces it receives. They are the newest of each poll, not
every trigger, and reduced to pairs of minimum and maximum for drawing, so that neither the noise nor the alignment
could be right.*

![Figure 146](figures/framework_tavg_alignment.png)

*Figure 146. The gain the alignment leaves on the average, Eq. (206) at its worst shift and Eq. (207) for alignment to
the nearest frame.*

### 52.3 The spectrum's vector average

With "Trigger with scope" ticked the spectrum already takes one FFT frame of $N$ samples per trigger, starting at the
first whole frame at or after the trigger, $\lceil t_j \rceil$, a fraction $d_j = \lceil t_j \rceil - t_j$ of a frame
late. The vector averages average the frames' complex spectra, each rotated back by that fraction:

$$
\bar X_k = \frac{1}{m} \sum_{j=1}^{m} X_k^{(j)}\, e^{-i 2\pi k d_j / N} , \tag{209}
$$

with the weights of Eq. (203) for the exponential one, and the row shows $|\bar X_k|^2$ in the spectrum's scaling. The
rotation follows from the shift theorem: frame $j$ holds $s(n + d_j)$, whose transform is $S_k\, e^{+i 2\pi k d_j / N}$
for the component at bin $k$, so that the factor in Eq. (209) brings every frame to the trigger. Since the transform is
linear, $\bar X_k$ is the transform of the time-averaged frame. With noise of power $\sigma_X^2$ per bin and frame,

$$
\mathrm{E}\,|\bar X_k|^2 = |S_k|^2 + \frac{\sigma_X^2}{m} , \tag{210}
$$

so the floor of noise not locked to the trigger falls by $10\log_{10} m$ dB, 18.1 dB for 64 frames, while a locked tone
keeps its level; the power average only steadies the floor at $\sigma_X^2$. Without the rotation the frames would
disagree by up to a frame in time, which lowers a tone at frequency $f$ as in Eq. (207). The engine's check shows both
(Table 103). The cross row keeps the average of each frame's products. Peak hold has no vector form, and a vector
average needs the triggered frames; the gateway and the engine refuse it otherwise. The averaging line states the fall,
$10 \log_{10} m_\mathrm{eq}$ dB with $m_\mathrm{eq}$ the equivalent count.

### 52.4 How it is switched on and shown

*Table 102. The controls and what they send (interfaces.md, Section 31).*

| Panel | Control | Sends | Shows |
|---|---|---|---|
| Scope | Averaging: Off; Linear, triggers; Linear, until stopped; Exponential, triggers; with Triggers (the count) | `scope_average`: `mode`, `length_by`, `count`, then code 48 action 0 | The count in the Scope's heading, in a slot of 22 em: "averaged 37 of 64 traces", "averaging: waiting for a trigger", "averaging: no trigger in free running" |
| Scope | Restart averaging, Stop/Continue averaging | `action`: `restart`, `stop`, `continue`; code 48 actions 3, 1, 2 | ", stopped" or ", complete" after the count |
| Scope | Single trace | With a linear count: armed again until the average is complete | The scope then stops |
| Spectrum | Averaging, Mode: Vector, FFT frames; Vector, until stopped; Vector, exponential (listed only with Trigger with scope) | `spectrum`: `average` linear or exponential, `vector` true; code 33 bit 18 | "Vector: 64 of 64 FFT frames; noise not locked to the trigger about 18.1 dB down" |

The Scope's list follows the gateway's state, not the page's own memory, so that every page shows the average that
runs. Unticking "Trigger with scope" turns a vector mode into its power counterpart. While the average is shown the
waveform measurements and the scope's CSV are of it (the gateway reads slot 9), and the measurements' source line says
so; the persistence still draws every trace. The average starts again when the trigger, the span or the trigger
position change, but not when only the plot's width does.

### 52.5 What was checked

*Table 103. The checks of the triggered averages. All passed.*

| Check | Program | What it shows | Result |
|---|---|---|---|
| The interpolation's gain, Eq. (206), at 20 shifts | `triggered_average_checks` | Flat to 0.40 fs; at 0.45 fs | Within 0.0024 dB; loss at most 0.39 dB |
| A tone at 0.4 cycles per frame, 64 records at random fractional trigger times | `triggered_average_checks` | The average keeps the tone | Largest error $4.5 \times 10^{-5}$ FS of 0.5 FS |
| Noise only, 16 and 256 records | `triggered_average_checks` | Eq. (204), times the interpolation's noise gain $\sqrt{\sum h^2} = 0.985$ | Ratios 1.02 and 1.04 against 0.985, within 0.15 |
| Linear count, exponential weights, hold | `triggered_average_checks` | Eq. (203) | 10 of 15 taken; 2.000 exactly; none taken while held |
| A tone off the bin grid, 64 frames at random fractions, vector | `triggered_average_checks` | Eq. (209): the level kept; without the rotation lower | 0.00 dB; 1.32 dB lower without |
| Noise floor, vector against power average, 64 frames | `triggered_average_checks` | Eq. (210), $-10\log_{10}64 = -18.06$ dB | $-18.14$ dB |
| Live: a tone with noise through ingest and the live processor, 16 records | `triggered_average_checks` | `RESF_AVERAGED`, `ScopeResultInfo`, slot 9 equal to slot 0, residual $0.2/\sqrt{16} \times 0.985$ | All; residual 0.0476 against 0.0493 FS |
| Live: the triggered vector spectrum, 16 frames | `triggered_average_checks` | 16 frames, the tone at its level | 16; $-6.024$ against $-6.02$ dBFS |
| The results mapping of ten slots, slot 9 after slot 8 | `command_checks`, `layout_check.py` | Layout version 5, `ScopeResultInfo` | All; 249 comparisons, no problem |
| Code 48's arguments; bit 18 only for triggered vector averages without peak hold | `main_check` | The gateway's commands | All |
| The page's list, buttons, heading count, vector modes and averaging line | `page_logic_check.js` | Messages sent and text shown | All |

### 52.6 Choices made, which the user may change

*Table 104. The choices made in building the triggered averages.*

| Choice | Made | Other cases |
|---|---|---|
| The interpolation | 32 taps, Kaiser $\beta = 7$: flat to 0.40 fs | Longer for a flat band nearer 0.5 fs, at more cost per sample |
| Auto mode | Only triggered traces added | Untriggered traces too (they do not line up) |
| Persistence while averaging | Every raw trace, as before | The averages, one picture per update |
| When the average starts again | Trigger, span or position changed | Also at any scope setting |
| Single with averaging | A linear count completes, then the scope stops; other modes take one trace | Single disabled while averaging |
| The vector average's cross row | The average of each frame's products, as before | From the averaged spectra, $\bar X_a^* \bar X_b$ |
| The triggered spectrum's frames | One per scope trace published, as before | One per trigger, as the scope's average takes |
