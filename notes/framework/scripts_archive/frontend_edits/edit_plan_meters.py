"""Adds Section 23 (the meters) to notes/framework/framework_plan.md and updates the parity status of Section 20
(the counts, Figure 17's caption, the two rows of Table 29 and the paragraph on the next major item).
Hash-guarded; keeps CRLF."""
import hashlib
import pathlib

P = pathlib.Path(r"notes\framework\framework_plan.md")
EXPECT = "32d3db619d7f73da"

raw = P.read_bytes()
h = hashlib.sha256(raw).hexdigest()[:16]
assert h == EXPECT, f"framework_plan.md changed since it was read: {h}"
t = raw.decode("utf-8").replace("\r\n", "\n")

edits = [
    # Figure 17's caption
    ("with the state of each in this program as committed\nup to 83347a6: built",
     "with the state of each in this program as committed\nup to 83347a6, with the meters of Section 23: built"),
    # the counts and what is built
    ("Of the 59 features, 27 are built and offered to the user.",
     "Of the 59 features, 29 are built and offered to the user."),
    ("The capture's gap records report\nlost input buffers, and the test source simulates an input.",
     "The Meters page gives the true-RMS voltmeter and the sound level meter with A, C and Z weighting, Fast\n"
     "and Slow time weighting, the equivalent level and the largest levels, in units of full scale until the calibration\n"
     "exists (Section 23). The capture's gap records report\nlost input buffers, and the test source simulates an input."),
    ("The remaining 26 are still to build.", "The remaining 24 are still to build."),
    # the next major item
    ("Four more of the missing features\ndepend on them: the true-RMS voltmeter (9 of 16), the sound level meter (7.5), "
     "the loopback calibration of the\ninterface (7.5) and the impedance with a reference resistor (8.5, all four "
     "programs surveyed in full), whose ratio of\ntwo channels needs their gains matched. Step A1 of Table 30 builds "
     "the calibration, and step A2 the meters on top of it.",
     "Two more of the missing features\ndepend on them: the loopback calibration of the interface (7.5) and the "
     "impedance with a reference resistor (8.5, all\nfour programs surveyed in full), whose ratio of two channels "
     "needs their gains matched. Table 30 put the\ncalibration (step A1) before the meters (step A2); the meters were "
     "built first instead, at the user's request,\nin full-scale units (Section 23), and the calibration turns their "
     "readings into volts and pascals by one factor\nor offset per channel (Eq. 40), with nothing to change in the "
     "engine."),
    # Table 29
    ("| True-RMS voltmeter | VA [M1, calibration]; ARTA [M2, §§9.2–9.6]; Daqarta [M5, dw_ll0m]; partly REW, as level "
     "meters [M8, slide 12] | To build | Calibration in volts |",
     "| True-RMS voltmeter | VA [M1, calibration]; ARTA [M2, §§9.2–9.6]; Daqarta [M5, dw_ll0m]; partly REW, as level "
     "meters [M8, slide 12] | Built, in FS | `src/meters.cpp`, the Meters page (Section 23); calibration in volts for "
     "readings in volts |"),
    ("| Sound level meter with A, C and Z weighting | VA [M1, level-meter]; ARTA [M2, §9.2, p. 170]; Daqarta [M5, "
     "dw_ll11]; REW [M6, splmeter.html] | To build | Weighting filters, microphone calibration |",
     "| Sound level meter with A, C and Z weighting | VA [M1, level-meter]; ARTA [M2, §9.2, p. 170]; Daqarta [M5, "
     "dw_ll11]; REW [M6, splmeter.html] | Built, in dB re FS | `src/meters.cpp`, the Meters page (Section 23); the "
     "microphone calibration for SPL |"),
]
for old, new in edits:
    assert t.count(old) == 1, old[:80]
    t = t.replace(old, new)

SECTION = r"""## 23. The meters

A meter tells how large a signal is over time: the true rms value of every sample, the sound level with a frequency
and a time weighting, the equivalent level over a measurement, and the largest values since a reset. The established
programs offer this as a true-RMS voltmeter (9 of the 16 programs of Section 20, a partial offer counted as half) and
as a sound level meter (7.5 of 16). The user asked for a page of such basic measurements (true rms, weighted sound
level, peak to peak and peak frequency), each shown in a small panel that can be closed, set and moved on its own, as
the numerical panels of laboratory instrument software are. The gateway already computed the true rms value of the
trace on view; this section explains why that is not a meter, where the meters run, how the engine computes them,
how the page shows them and how they were checked. Calibration in volts and pascals is left for later; the meters
are built so that it adds one factor or offset per channel and changes nothing in the engine. The figures and the
filter numbers come from `scripts_archive/fig_meters.py`, which designs the weighting filters as the engine does.

**Three places for the meters were compared.** Table 39 lists them. The engine sees every frame of every channel in
its processing thread, where the scope, the spectrum and the lock-in already run, and publishes into the results
mapping, which the gateway, the recorder and scripts can all read (Figure 33). The gateway could compute the same
quantities from the input ring with array operations on each block it reads (Figure 34), but frames it misses while
it is busy, which its reader counts, would leave gaps in the equivalent level, and only the gateway's pages would see
the values. The figures of the trace (Figure 35) are the third place, and the one that existed. The engine was chosen,
as Section 19 decided for the scope and the spectrum: one implementation in the engine, with Python as its reference
in the checks.

*Table 39. Where the meters could run.*

| Place | Frames measured | Who sees the values | Verdict |
|---|---|---|---|
| The engine, on every frame (Figure 33) | All, also while the gateway is busy | Every client of the results mapping | Chosen |
| The gateway, from the input ring (Figure 34) | Those the gateway reads in time | The gateway's pages | Limited |
| The figures of the trace on view (Figure 35) | The span of each trace, a share $T_s/T_r$ of them (Eq. 33) | The gateway's pages | Rejected as a meter |

![Figure 33](figures/framework_meters_engine.png)

*Figure 33. The meters as built: per channel the engine sums each update interval (rms, mean, ac rms, peak, maximum,
minimum, peak to peak, crest factor), weights the signal with the A and C filters, smooths the squares with the Fast
and Slow time weightings, sums them since the reset for the equivalent levels and keeps the largest values, and
publishes one row per channel at the end of each interval; the gateway forwards the rows, and the page shows them
beside the gateway's own spectrum and waveform figures. Drawing: `scripts_archive/fig_meters.py`.*

![Figure 34](figures/framework_meters_gateway.png)

*Figure 34. The limited alternative: the gateway computes the meters in Python from the input ring. Drawing:
`scripts_archive/fig_meters.py`.*

![Figure 35](figures/framework_meters_trace.png)

*Figure 35. The rejected alternative: the figures of the trace on view, read as a meter. Drawing:
`scripts_archive/fig_meters.py`.*

**The figures of the trace measure a share of the frames.** The gateway computes the true rms value, the mean, the
peak-to-peak value and the crest factor of each input channel over the frames of the newest trace, once per readout
(interface note, Section 18). With a trace span $T_s$ shorter than the readout period $T_r = 0.2$ s, the share of the
frames measured is

$$
\eta = \frac{T_s}{T_r}, \tag{33}
$$

so a span of 10 ms measures $\eta = 0.01\ \mathrm{s}/0.2\ \mathrm{s} = 5$ % of the frames. A triggered trace also
chooses its frames around trigger events, so an intermittent signal reads high, and no time weighting or equivalent
level can be formed over frames that were never seen. These figures stay as the readout of the trace.

**The engine sums each interval.** For the $N = \mathrm{round}(f_s T)$ frames $x_i$ (in full-scale units, FS) of an
update interval $T$, set from the page between 50 ms and 1 s (0.1 s at start-up), with $f_s$ the sample rate, the
engine forms

$$
x_\mathrm{rms} = \sqrt{\frac{1}{N}\sum_i x_i^2}, \qquad \bar{x} = \frac{1}{N}\sum_i x_i, \qquad
x_\mathrm{ac} = \sqrt{x_\mathrm{rms}^2 - \bar{x}^2}, \tag{34}
$$

the true rms value, the mean and the rms value without the mean, with the peak $\max_i |x_i|$, the largest and the
smallest sample, their difference (peak to peak) and the crest factor $\max_i |x_i| / x_\mathrm{rms}$. At 48 kHz and
$T = 0.1$ s, $N = \mathrm{round}(48\,000 \times 0.1) = 4800$ frames. The rms value is that of the samples, whatever the
waveform; nothing assumes a sine.

**The sound level weights the signal in frequency and in time.** The signal $x$ passes through a frequency weighting
(Z: none; A or C: the filters below) to give $x_w$, and its square is smoothed by the exponential time weighting

$$
\overline{x_w^2}[n] = \overline{x_w^2}[n-1] + k\left(x_w[n]^2 - \overline{x_w^2}[n-1]\right), \qquad
k = 1 - e^{-1/(f_s \tau)}, \tag{35}
$$

the discrete form of a first-order low-pass filter of time constant $\tau$, with $\tau = 0.125$ s for the time
weighting Fast and 1 s for Slow, as sound level meters define them [A11]. At 48 kHz, Fast has
$k = 1 - e^{-1/(48\,000 \times 0.125)} = 1 - e^{-1/6000} = 1.6665 \times 10^{-4}$, and Slow
$k = 1 - e^{-1/48\,000} = 2.0833 \times 10^{-5}$. The level is

$$
L = 10 \log_{10}\left(2\,\overline{x_w^2}\right)\ \mathrm{dB}, \tag{36}
$$

relative to a full-scale sine, whose mean square is $1/2$, so that it reads 0 dB, as the rms level of the interface
note's Section 18 does (the dBFS of AES17). After a signal stops, the mean square decays as $e^{-t/\tau}$ and the level
falls at $10 \log_{10}(e)/\tau$ dB per second: $4.343/0.125 = 34.7$ dB/s for Fast and $4.343/1 = 4.34$ dB/s for Slow.
The equivalent continuous level since the last reset is

$$
L_\mathrm{eq} = 10 \log_{10}\left(\frac{2}{M}\sum_{n=1}^{M} x_w[n]^2\right)\ \mathrm{dB} \tag{37}
$$

over the $M$ frames since the reset, and the largest Fast level is the level of the largest Fast mean square reached
since the reset. The page names the levels by the symbols that sound level meters show: $L_\mathrm{AF}$ is the
A-weighted level with the time weighting Fast, $L_\mathrm{Ceq}$ the C-weighted equivalent level and $L_\mathrm{AFmax}$
the largest A-weighted Fast level.

**The weighting filters follow the analytic curves.** The A and C weightings are

$$
A(f) = 20 \log_{10} \frac{f_4^2 f^4}{(f^2 + f_1^2)\sqrt{(f^2 + f_2^2)(f^2 + f_3^2)}\,(f^2 + f_4^2)} - A_{1000},
\qquad
C(f) = 20 \log_{10} \frac{f_4^2 f^2}{(f^2 + f_1^2)(f^2 + f_4^2)} - C_{1000}, \tag{38}
$$

with the published pole frequencies $f_1 = 20.598997$ Hz, $f_2 = 107.65265$ Hz, $f_3 = 737.86223$ Hz and
$f_4 = 12\,194.217$ Hz of IEC 61672-1, Annex E [A11], and $A_{1000} = -2.000$ dB and $C_{1000} = -0.062$ dB the values
of the two fractions at 1 kHz, which set both curves to 0 dB there. The A curve has four zeros at 0 Hz and six poles,
double at $f_1$ and $f_4$ and single at $f_2$ and $f_3$; the C curve has two zeros at 0 Hz and four poles, double at
$f_1$ and $f_4$. The engine maps each real pole $s = -2\pi f_k$ by the bilinear transform $s = c\,(z - 1)/(z + 1)$ to

$$
z_k = \frac{c - 2\pi f_k}{c + 2\pi f_k}, \tag{39}
$$

with $c = 2 f_s$ for $f_1$, $f_2$ and $f_3$, and $c = 2\pi f_4 / \tan(\pi f_4 / f_s)$ for the double pole at $f_4$, which
puts that pole's corner at its own frequency in spite of the transform's compression of the frequency axis. At
48 kHz, $\pi f_4/f_s = \pi \times 12\,194.217/48\,000 = 0.79811$, so
$c = 2\pi \times 12\,194.217/\tan(0.79811)\ \mathrm{s^{-1}} = 76\,618.5/1.02575\ \mathrm{s^{-1}} = 74\,695\ \mathrm{s^{-1}}$
and $z_4 = (74\,695 - 76\,618.5)/(74\,695 + 76\,618.5) = -0.01271$; without the prewarping, $c = 96\,000\ \mathrm{s^{-1}}$
would give $z_4 = 0.1123$. The zeros at 0 Hz go to $z = 1$, and the two zeros that each curve has at infinite
frequency (six poles less four zeros for A, four less two for C) go to $z = -1$. The filters are cascades of biquad
sections in transposed direct form II, three for A and two for C, in double precision, normalised to a gain of 1 at
1 kHz.

**The filters deviate from the curves only in the top octaves.** Table 40 and Figure 36 compare the filters with
Eq. (38). The A and C filters deviate alike, within 0.003 dB of each other from 1 to 20 kHz, because the deviation
comes from the double pole at $f_4$ and the zeros at $z = -1$, which both share. At 48 kHz the deviation grows from
+0.17 dB at 3 kHz to +0.70 dB near 8.3 kHz, where the prewarped pole lifts the response, and then falls steeply
towards half the sample rate, where the zeros at $z = -1$ pull the response to nothing: $-3.04$ dB at 16 kHz and
$-11.75$ dB at 20 kHz. At 96 kHz it stays within 0.16 dB up to 12.5 kHz and is $-1.36$ dB at 20 kHz. Whether these
deviations lie within the tolerance limits of a class 1 or class 2 sound level meter is not checked here, because
the standard's table of limits was not read [A11]. If that check asks for more, a sample rate of 96 kHz, where the
interface offers it, brings the filters close to the curves across the audio band, and a correcting section for
44.1 and 48 kHz is the alternative.

*Table 40. The weighting filters' deviation from Eq. (38), the same for A and C within 0.003 dB.*

| Sample rate | Largest deviation up to 12.5 kHz | At 10 kHz | At 12.5 kHz | At 16 kHz | At 20 kHz |
|---|---|---|---|---|---|
| 44.1 kHz | +0.85 dB, near 8.4 kHz | +0.73 dB | $-0.20$ dB | $-4.17$ dB | $-19.33$ dB |
| 48 kHz | +0.70 dB, near 8.3 kHz | +0.59 dB | $-0.16$ dB | $-3.04$ dB | $-11.75$ dB |
| 96 kHz | +0.16 dB, near 8.0 kHz | +0.12 dB | $-0.03$ dB | $-0.48$ dB | $-1.36$ dB |

![Figure 36](figures/framework_meters_weighting.png)

*Figure 36. (a) The A and C weightings of Eq. (38) and the engine's filters at 48 kHz; (b) the filters' deviation from
the curves between 1 and 20 kHz at three sample rates. Drawing and numbers: `scripts_archive/fig_meters.py`.*

**Calibration adds one offset per channel.** The meters stay in full-scale units. A calibration maps them to physical
units later without touching the engine. With an acoustic calibrator of 94 dB SPL (1 Pa rms, $20 \log_{10}(1/(20\
\mu\mathrm{Pa})) = 93.98$ dB) on the microphone and the meter reading $L_\mathrm{cal}$ on its channel,

$$
L_\mathrm{SPL} = L + \left(94\ \mathrm{dB} - L_\mathrm{cal}\right) \tag{40}
$$

for every level of that channel, and with a sine of known rms voltage $V_\mathrm{cal}$ reading $x_\mathrm{cal}$ FS rms,
every amplitude of that channel scales by $V_\mathrm{cal}/x_\mathrm{cal}$ volts per FS. This assumes the microphone's
response is flat over the band of interest; a correction curve for the microphone is a separate feature (Table 29).

**The page shows each reading as a panel.** The Meters page at `/meters` (Figure 37) shows a grid of panels, each with
one reading of one channel in a large number, its unit, a gear button for its settings (channel, unit, the weighting
and time weighting of a sound level, digits, a line of the recent history), and a close button; dragging a panel
moves it, and the browser keeps the layout. The readings of the engine's meters are the rms and ac rms values (in
dBFS or FS), the mean, maximum, minimum, peak to peak, peak and peak hold, the crest factor, and the sound level with
A, C or Z weighting and Fast, Slow, the equivalent level or the largest Fast level. The peak frequency, THD, THD+N,
SNR and the frequency from crossings come from the gateway's measurements of the spectrum and the trace, so they
follow the main page's settings. The interface note's Section 19 gives the result's columns, the commands 80
(interval) and 81 (reset) and the messages.

![Figure 37](figures/framework_meters_page.png)

*Figure 37. The Meters page in a headless Edge against the engine, with this computer's microphone on its input: the
four default panels ($L_\mathrm{AF}$ titled "LAF" as on a sound level meter) with the history line on the first two,
and a fifth panel with its settings open. Screenshot from `frontend/checks/meters_page_render_check.py`.*

**The cost is small.** Per frame and channel the engine runs five biquad sections (five multiplications and four
additions each), six exponential averages (two operations each), three sums and the comparisons of the holds, about
70 floating-point operations; at 48 kHz on two channels that is $48\,000 \times 2 \times 70 = 6.7 \times 10^{6}$
operations per second, and at 192 kHz on 16 channels $2.15 \times 10^{8}$. These are counts, not timings; the
processing thread's load was not measured with the meters on.

**The checks.** Three levels of checks pass. The engine's `meters_checks` (in the engine diagnostics, 32 checks)
compares the filters with Eq. (38) (the largest deviation up to 12.5 kHz within 0.75 dB at 48 kHz and 0.25 dB at
96 kHz, and $-3.04 \pm 0.1$ dB at 16 kHz), feeds a 1 kHz tone of amplitude 0.5 (rms $0.5/\sqrt{2}$ within $10^{-4}$,
every level $20\log_{10}0.5 = -6.02$ dB within 0.02 dB, and $L_\mathrm{ZS}$ after 2 s lower by
$10 \log_{10}(1 - e^{-2}) = -0.63$ dB, as Eq. (35) gives for a step), a 100 Hz tone (the A and C levels below the Z
level by $A(100\ \mathrm{Hz}) = -19.14$ dB and $C(100\ \mathrm{Hz}) = -0.30$ dB within 0.05 dB), the decay after a tone
stops (34.7 and 4.34 dB/s within 0.05 dB over 0.5 s), a tone on for half the time ($L_\mathrm{eq}$ 3.01 dB below the
tone's level) with the holds and a reset, white noise ($L_\mathrm{Aeq} - L_\mathrm{Zeq}$ against the A filter's noise
bandwidth within 0.1 dB) and a break in the data. The page's script runs in Node against a stand-in document in
`frontend/checks/meters_page_check.js` (47 checks: the default panels, the messages sent, each reading and unit, adding,
setting, closing and moving panels, the history line and the layout after a reload). The live check
`frontend/checks/meters_page_render_check.py` runs the page in a headless Edge against the engine and the gateway with
this computer's two-channel microphone input and no output. The meters arrived at the 0.1 s interval with frames
spanning exactly 0.1 s, the capture time and the equivalent level's integration time both advanced 3.00 s in 3.00 s
of wall time, each channel's ac rms value, peak to peak, peak and crest factor agreed with its rms value, mean,
maximum and minimum within the rounding of 32-bit floats, the first panel showed the newest rms value as the page
formats it, a 500 ms interval and a reset reached the engine, and no JavaScript error occurred. The room read about
$-49$ dBFS rms and $L_\mathrm{AF}$ about $-64$ dB on channel 1, the A weighting taking some 15 dB off a noise whose
strongest line lay near 60 Hz.

**What this section leaves open.** Table 41 lists what is not built, and Table 42 the one setting fixed in the code.

*Table 41. What the meters do not do yet.*

| Item | What it needs | Consequence until then |
|---|---|---|
| Calibration in volts and pascals | A factor per channel for amplitudes and an offset for levels (Eq. 40), entered or measured with a known sine or a 94 dB calibrator; the step A1 of Table 30 | Readings are in FS and dB relative to full scale |
| The tolerance check of the weightings | The table of limits of IEC 61672-1 [A11] against Table 40 | No class can be claimed for the sound level |
| The C-weighted peak level, $L_\mathrm{Cpeak}$ | The largest magnitude of the C-weighted signal, one more comparison per frame | Not offered; the peak hold is unweighted |
| Meters of the output | The same bank on the output ring, as the generator page's preview reads it | The output's levels are read from the generator page's table |
| Logging of the meters | A CSV of the rows over time, and the long-term logging with alarms of Table 29 | Only the history line of a panel (the newest 300 values) |
| The peak frequency in the engine | The strongest line from the engine's spectrum, independent of the main page's measurement band | The peak frequency, THD, THD+N and SNR follow the main page's spectrum settings |

*Table 42. A setting of the meters fixed in the code.*

| Setting | Cases | Consequence |
|---|---|---|
| Length of a panel's history line (`HISTORY` in `meters.js`, 300 values now) | 300 values; or more, such as 3000 | 300 values span 15 s at a 50 ms interval and 5 min at 1 s; more values show a longer stretch but draw more points at every update |

"""
assert t.count("\n## References\n") == 1
t = t.replace("\n## References\n", "\n" + SECTION + "## References\n")

out = t.replace("\n", "\r\n").encode("utf-8")
P.write_bytes(out)
print("written; sha", hashlib.sha256(out).hexdigest()[:16])
