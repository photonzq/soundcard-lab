# Tonebench, an open-source audio analyser: its stack, its features, its intensity-graded scope and its filters

Tonebench is an open-source analyser with an aim close to ours, written for QuantAsylum's QA402 and QA403 analysers and
for sound cards. Its goals differ from ours and nothing here proposes to join the two efforts. It is worth reading for
two things our program does not have: a scope whose picture is graded by how often the trace passes through each
pixel, as a digital-phosphor oscilloscope draws it, and filter definitions that go well beyond our input filter's
high-pass and low-pass. This note describes its software stack and its features against ours (Sections 1 and 2),
explains its intensity-graded scope and what it would take in our program (Section 3), explains its filters and what
of them would suit us (Section 4), and gathers the choices it raises in Section 5; nothing in it is decided.

The repository was read on 9 December 2026 at commit `299c2cc` of 8 December 2026 (version 0.12.1)
[T1], through GitHub's public interface; nothing of it was built or run. **The repository states no licence**: there is
no licence file and GitHub reports none, so its code is all rights reserved by default. We may study its methods and
write our own code from them, but we copy none of its code; the descriptions below are in our words. Every statement
about Tonebench carries a file and line locator in `research_records/tonebench_findings.md`.

## 1. Tonebench is one .NET process serving a Vue page; ours is a C++ engine, a Python gateway and plain pages

Both programs put the user interface in a browser page served by a local process, and both keep the signal processing
out of the page. They differ in what sits behind the page. Tonebench is a single .NET 10 process written in C#, which
reads the device, processes the samples, keeps the projects and serves the page; our program splits the same work
between a C++ engine, which owns the audio streams and their ring buffers in shared memory and computes the scope,
spectra, meters and lock-in, and a Python gateway, which reads the engine's results and serves the pages. Table 1 sets
the two side by side.

*Table 1. The software stacks of Tonebench [T1] and of our program (the interface contract,
`framework/interfaces.md`, Sections 1 to 3 and 9).*

| Layer | Tonebench | Ours |
|---|---|---|
| Hardware it is written for | QuantAsylum QA402 and QA403 over USB; sound cards second | Sound cards and USB audio interfaces |
| Processes | One: `Tonebench.App`, an ASP.NET Core host that also acquires and processes | Two: the engine (C++, C-like) and the gateway (Python, aiohttp) |
| Language of the processing | C# on .NET 10, in a `Tonebench.Dsp` assembly | C++ in the engine, NumPy and SciPy in the gateway |
| Device access | LibUsbDotNet for the QA40x (the device is driverless); PortAudio 19.8, built by the project with ASIO, for sound cards | WASAPI, shared and exclusive, timer-driven; ASIO planned |
| How the page gets data | HTTP and JSON, a long-poll that returns the newest record | WebSocket with JSON messages and binary frames |
| Page | Vue 3 and TypeScript, built with Vite; charts with uPlot | Plain JavaScript; plots drawn on canvases by our own code |
| FFT | FftFlat, FftSharp and MathNet.Numerics | pocketfft in the engine, NumPy in the gateway |
| Storage | A project is one SQLite file (`.tbench`) with measurements, results, captures and notes | Files: recordings (raw, WAV, RF64, HDF5), snapshots, CSV, calibration and impedance sets |
| Reports | CSV, PNG and PDF (QuestPDF), with a report builder | CSV and HDF5 |
| Tests | xUnit for C#, Vitest for the page, BenchmarkDotNet | Plain check scripts that print value, reference, error and tolerance |
| Platforms and packages | Windows installer and zip, Linux .deb and tar.gz, macOS from source only | Windows, run from the source |

Two findings of theirs touch our own plans. Their sound-card path uses ASIO because, on their bench, ASIO was the only
host API that presented a card as one full-duplex device: WASAPI in exclusive mode would not run a duplex stream across
the card's two endpoints, WDM-KS refused a duplex open, and DirectSound and MME resample [T1, `packaging/native/
portaudio.md`]. Our engine runs the input and output as two independent WASAPI streams and measures the offset between
them instead of relying on a duplex device, so that finding does not block us; it does say that ASIO, which we plan,
is the route that gives a single clock domain without a measured offset. And their measurement runs each compose their
own stimulus and switch the analysis filter off, so that no stored measurement is ever filtered; our frequency response
can instead measure the filtered input and divide the filter's known response out, which is a different choice for the
same problem.

## 2. Its features overlap ours, with a wider set of measurements and no lock-in

Tonebench offers eleven measurement kinds, each with its own settings and stored results, and a set of tools around
them [T1, `README.md`]. Table 2 lists them against ours; where a row says "none" for ours, the program does not have
it today.

*Table 2. Features of Tonebench and of our program.*

| Feature | Tonebench | Ours |
|---|---|---|
| Spectrum with THD, THD+N, SNR, harmonics | Yes, with IMD (SMPTE, DIN, CCIF), multitone TD+N and weighted noise | Yes, with IMD (SMPTE, DIN, CCIF) when two tones are present, multitone TD+N, crosstalk and A-weighted noise |
| Spectrogram | Beside the FFT screen | Yes, waterfall or classic, four colour maps |
| THD against frequency | Stepped tone, D2 to D5 and D6+ | Through the stepped-sine frequency response (THD, HD2 to HD4) |
| THD against level | Against output voltage, power or input voltage | The level sweep on the FRA page |
| IMD against level | Two-tone pair stepped | None |
| Frequency response | Periodic chirp deconvolved; Bode, Nyquist, Nichols, pole-zero and H(s)-surface views | Swept and stepped sine; Bode, loop margins, group delay |
| Impulse response | Gated, with harmonic distortion against frequency, cumulative spectral decay and burst decay | Gated impulse of the swept measurement |
| Oscilloscope triggers | Edge, pulse width, window, dropout, runt, generator repeat | Edge with hysteresis, window, pulse width, the generator's tone |
| Oscilloscope views | Intensity grading, averaging, envelope, cursors, math channel, X-Y, eye, pass/fail mask | Intensity grading in the engine (Section 3.3), cursor readouts |
| Impedance | Series reference resistor, open/short calibration, Thiele-Small parameters | Series and shunt fixtures with thru, open, short and load steps |
| Output impedance, crosstalk sweeps | Yes | None (crosstalk as a spectrum readout) |
| Lock-in amplifier and PLL | None | Eight demodulators, PLL, a feedback controller |
| Level meters | Metric tiles on the FFT screen | A Meters page with A, C, Z weighting and a trend |
| Recording | Captures kept with results | A recorder of the raw streams, with WAV, RF64 and HDF5 export |
| Calibration | Loopback and impedance-fixture calibrations | Volts, sound pressure, response curves compensated in the engine |
| Filters | A patch editor with nine block kinds in six places (Section 4) | High-pass and low-pass on the input, the calibration's equaliser, and a filter on each generator source (Section 4.3) |
| Pass-through | From input to output, with a filter patch on each channel | A pass-through source of the generator, filtered by its slot's filter, and control outputs of the lock-in |
| Projects, history, reports | SQLite projects, result history and overlays, PDF reports | Snapshots and files |
| Simulation | A simulated analyser with synthetic devices; LTspice and QSpice import | None |
| Help | A built-in manual (15 and 55 pages), 37 calculators | The notes |

Two of their scope details are worth keeping in mind whatever we do with the intensity display. Averaged scope records
are shifted onto a common fractional-sample grid before they are averaged, by a windowed-sinc interpolator, because a
misalignment spread uniformly over ±½ sample lowers a sinusoid by $\mathrm{sinc}(f\,\Delta t)$, 0.9 dB at a quarter of
the sample rate [T1, `src/Tonebench.Dsp/FractionalDelay.cs`]. And every accumulated picture is thrown away the moment a
setting changes what a pixel means (Section 3.1), a rule worth applying to any display of ours that accumulates.

## 3. The intensity-graded scope counts how often the trace passes through each pixel

### 3.1 Tonebench counts each record once per pixel and lets old records fade

An ordinary scope draws the newest record over the last, so a glitch that occurs in one record out of fifty is on
screen for one update and then gone. A digital-phosphor display keeps the records: every pixel counts how many recent
records passed through it, and the picture is coloured by that count, so the stable part of the waveform burns in and a
rare glitch or a jittering edge shows as a faint haze around it. Figure 1 shows the difference on a made-up signal.

![Figure 1](figures/tonebench_intensity_demo.png)

*Figure 1. A synthetic 1 kHz sine at 48 kHz with 0.01 FS of noise, triggered on its rising zero crossing; one record in
40 carries a glitch of +0.6 FS over three samples near 1.02 ms. (a) The newest record, which has no glitch, as an
ordinary scope draws it. (b) The same signal accumulated over 300 records by Tonebench's rule with a persistence of
128 records (Eqs. 1 and 2), drawn in the channel's colour with the opacity of Eq. 3: the glitch shows as a faint trace
above the rising edge. Script `scripts_archive/fig_tonebench_intensity.py`.*

Tonebench builds this picture in the page [T1, `web/src/scope/persistence.ts`]. It keeps a buffer of hit counts the
size of the plot in CSS pixels, a quarter of the work of device pixels on a high-resolution screen. For each record
that arrives it first multiplies every count by a decay factor $d$, then adds one to every pixel between the record's
minimum and maximum in each column, so that a steep edge lights every pixel it crosses once per record and an edge that
jitters reads as a wedge. The decay is set from a persistence of $N$ records (8, 32, 128, or infinite, for which nothing
decays) so that a pixel hit once has faded to one step of a 256-level ramp after $N$ records:

$$
d = \left(\frac{1}{255}\right)^{1/N} \tag{1}
$$

where $d$ is the factor applied to every count per record and $N$ the persistence in records. For $N = 8$, 32 and 128
it gives $d = 255^{-1/8} = 0.500$, $255^{-1/32} = 0.841$ and $255^{-1/128} = 0.958$. A time constant of $N$ records,
a fall to $1/e$, would instead leave 37 % of a hit after $N$ records and need $N \ln 255 = 5.5\,N$ records to reach the
same last step, so the setting would read much longer than it says; the 1/255 rule makes $N$ the length of the visible
tail. Persistence is a number of records rather than a time because records arrive at a rate set by the record length,
the trigger and the signal.

A pixel that the trace crosses in every record settles where the decay and the additions balance, and a glitch that
returns once in $M$ records settles lower. Summing the decayed hits over all past records gives the two steady counts
and their ratio:

$$
S_\mathrm{trace} = \sum_{k=0}^{\infty} d^{k} = \frac{1}{1-d}, \qquad
S_\mathrm{glitch} = \sum_{j=0}^{\infty} d^{jM} = \frac{1}{1-d^{M}}, \qquad
I_\mathrm{glitch} = \frac{S_\mathrm{glitch}}{S_\mathrm{trace}} = \frac{1-d}{1-d^{M}} \tag{2}
$$

where $S_\mathrm{trace}$ is the count of a pixel hit in every record, $S_\mathrm{glitch}$ the count of a pixel hit once
in $M$ records just after a hit, and $I_\mathrm{glitch}$ the glitch's share of the brightest pixel, the quantity the
picture is coloured by. With $N = 128$ ($d = 0.958$) and $M = 40$ as in Figure 1, $d^{40} = e^{40 \ln 0.958} = 0.177$,
so $I_\mathrm{glitch} = 0.042/0.823 = 0.051$.

The count is shown as a share $I$ of the brightest pixel, and Tonebench offers two ways to paint it. In the channel's
own colour the opacity is

$$
\alpha_\mathrm{single} = \sqrt{I}, \qquad \alpha_\mathrm{map} = \min(1,\ I/0.2) \tag{3}
$$

where $\alpha_\mathrm{single}$ is the opacity in the channel's colour (the square root makes the haze visible beside a
trace that dominates the counts) and $\alpha_\mathrm{map}$ the opacity under a colour map, which reaches full at a share
of 0.2 and leaves the rest to the colour; a pixel never hit is transparent, never the map's lowest colour. The glitch
of Figure 1 is drawn at $\sqrt{0.051} = 0.23$ of full opacity in the channel's colour, or at $0.051/0.2 = 0.26$ in the
map's lowest colours. The newest record is not drawn on top of the haze, which already shows it brightest. X-Y figures
are accumulated as lines between consecutive points, each pixel counted once per line, so that a fast part of a
Lissajous figure is not drawn as dashes.

What makes the feature trustworthy is the rule for throwing the picture away. A count is only meaningful while a pixel
stands for the same time and the same level, so the buffer is cleared when the plot's size or either axis window
changes, when the record's sample rate or length changes (a retune changes the axes a moment before the records of the
new length arrive, and a few old records would otherwise burn a band into an infinite-persistence picture), and when
any capture setting changes: the trigger's kind, source, slope, level, hysteresis and widths, the pre-trigger
fraction, the holdoff, the averaging and the channels. The generator is deliberately left out, so that a user sweeping
the stimulus level to find where a device clips keeps the accumulated picture while doing so.

### 3.2 Counting in the page misses every record the page does not fetch

The limitation is where the counting happens. The page asks the server for the newest record, one request at a time,
held until a new record is committed, and fetches that record's slice for its window [T1,
`web/src/composables/useOscilloscope.ts`]; records committed between two fetches are never drawn and never counted.
Figure 2 shows this arrangement. A bench digital-phosphor scope is valued for counting a large share of all triggers;
a page can count at most one record per display update.

![Figure 2](figures/intensity_in_page.png)

*Figure 2. Intensity grading in the page, as Tonebench does it: the acquisition side triggers on every record, but only
the newest is sent when the page asks, and the page accumulates what it receives. Records between two requests are
neither drawn nor counted. Script `scripts_archive/fig_tonebench_designs.py`.*

How much this costs depends on how often records trigger and how often the page updates. When records trigger at a
rate $R_t$ and the page counts at most $R_d$ records a second, the share of records counted and the time before an event
that occurs once in $M$ records first shows are

$$
\eta = \min\!\left(1,\ \frac{R_d}{R_t}\right), \qquad T_\mathrm{show} = \frac{M}{\eta\,R_t} \tag{4}
$$

where $\eta$ is the share of triggered records that reach the counts and $T_\mathrm{show}$ the expected time until a
record carrying the event is counted (each record is equally likely to be the one fetched). For a 1 kHz tone and
records of 2.5 ms, if each record must end before the next trigger and there is no holdoff, a record starts on every
third rising crossing, $R_t = 1/(3\ \mathrm{ms}) = 333\ \mathrm{s^{-1}}$; our
gateway sends 30 updates a second by default, $R_d = 30\ \mathrm{s^{-1}}$, so $\eta = 30/333 = 0.09$. A glitch once in
$M = 1000$ records then takes $T_\mathrm{show} = 1000/30 = 33$ s to appear in the page's counts, against
$1000/333 = 3.0$ s if every record is counted.

### 3.3 In our program the engine can count every record

Our engine evaluates the trigger over all the data, in time order, and the page draws the newest record, which the
gateway forwards at the display rate as a minimum-maximum pair per pixel column when the record holds more than two
samples per pixel (`framework/interfaces.md`, the `scope` message). Building the display in the page would therefore
give the arrangement of Figure 2, with the same limit. The engine is the better place, and the suggestion is now built
there (`framework/interfaces.md`, Section 24): while the persistence is on, the scope keeps every accepted trigger
in a queue until its post-trigger frames have arrived, takes records that do not overlap (each must start at or after
the end of the one before, the rule assumed in Eq. 4's example; with the persistence off it takes one trigger at a
time, as before), adds each record to a hit buffer per channel, and publishes a snapshot of
the buffer at the display rate, which the gateway forwards as an image and the page paints in the channel's colour or
with the spectrogram's colour maps (Figure 3). The page then only paints, and the counting no longer depends on how
fast the page updates: with the generator trigger on a 1 kHz tone and records of 2 ms, the engine counted 498.5
records a second against the 500 that the rule gives.

![Figure 3](figures/intensity_in_engine.png)

*Figure 3. Intensity grading in the engine, as suggested here: the engine adds every triggered record to a hit buffer,
rescales the buffer now and then so that its weights stay finite (Eq. 5), and publishes an 8-bit snapshot per channel
at the display rate; the gateway forwards it and the page paints it. Script `scripts_archive/fig_tonebench_designs.py`.*

Decaying a whole buffer for every record, as the page does, costs one multiply per pixel per record, which at 333
records a second on a 1200 by 400 buffer is $1.6 \times 10^{8}$ multiplies a second per channel; the engine need not
pay it. Decaying every count by $d$ per record is the same as weighting the hits of record $k$ by $d^{\,n-k}$ when the
picture is read after record $n$, so the engine can add a weight that grows instead and apply the decay once per
snapshot:

$$
C_n(p) = \sum_{k \le n} d^{\,n-k}\, h_k(p) = d^{\,n} \sum_{k \le n} w_k\, h_k(p), \qquad w_k = d^{-k},
\qquad K_\mathrm{r} = \frac{\ln W_\mathrm{max}}{\ln(1/d)} \tag{5}
$$

where $C_n(p)$ is the decayed count of pixel $p$ after record $n$, $h_k(p)$ is 1 when record $k$ crosses pixel $p$ and 0
otherwise, $w_k$ the weight added for record $k$, and $K_\mathrm{r}$ the number of records after which the weights reach
a bound $W_\mathrm{max}$ and the buffer must be rescaled by $d^{\,n}$ and the weights restarted at 1. With double
precision and $W_\mathrm{max} = 10^{200}$, $\ln W_\mathrm{max} = 460.5$: for $N = 8$, $\ln(1/d) = \ln 255 / 8 = 0.693$
and $K_\mathrm{r} = 460.5/0.693 = 664$ records; for $N = 128$, $\ln(1/d) = 0.0433$ and $K_\mathrm{r} = 10\,600$ records.
A record then costs only the pixels its trace crosses, and the whole buffer is touched once per snapshot and once per
$K_\mathrm{r}$ records. Infinite persistence ($d = 1$) is a plain count.

The snapshot's size sets the load on the gateway and the WebSocket:

$$
B = W\,H\,C\,R_d \tag{6}
$$

where $B$ is the data rate in bytes per second of 8-bit snapshots, $W$ and $H$ the buffer's width and height in pixels,
$C$ the number of channels and $R_d$ the snapshot rate. For $W = 1200$, $H = 400$, $C = 2$ and $R_d = 15\ \mathrm{s^{-1}}$
it gives $B = 1200 \times 400 \times 2 \times 15 = 1.44 \times 10^{7}$ bytes per second, 14 MB/s, which a local
WebSocket carries; at 30 snapshots a second it doubles, so the rate is worth a setting of its own.

Counting in the engine also allows a second rule that the page cannot apply. Tonebench counts a pixel once per record,
so the picture shows how often the trace visits each pixel across records, which is what shows jitter and rare events;
it does not show how long the waveform dwells at each level within a record, because the page receives only a minimum
and a maximum per column. The engine has every sample, so it could also add one per sample (interpolating between
samples on steep parts), which draws the slow parts of a waveform brighter than its fast edges, as an analog scope
does. The two are different measurements; Section 5 lists them as cases.

## 4. Tonebench's filters are blocks of nine kinds, wired as a patch and placed in six positions

### 4.1 The block kinds

A Tonebench filter is a set of blocks stored as specifications (kind, frequency, Q, gain, order) rather than
coefficients, so that a stored filter means the same thing at any sample rate [T1, `src/Tonebench.Dsp/Biquad.cs`].
Table 3 lists the kinds and how each is realised.

*Table 3. Tonebench's filter blocks [T1].*

| Block | What it does | How it is realised |
|---|---|---|
| Low-pass, high-pass | Butterworth of any order | Audio EQ Cookbook pole pairs with the Q of Eq. 7, and a first-order section by the bilinear transform for an odd order; corners up to 0.45 of the sample rate |
| Peaking | A boost or cut at a centre with a Q | Cookbook peaking section |
| Notch | A notch at a centre with a Q | Cookbook notch section |
| Graphic equaliser | 10 octave bands from 31.25 Hz or 31 third-octave bands, ±18 dB | Peaking sections with the Q of Eq. 8; a band at 0 dB is left out, exactly |
| Response | A magnitude drawn as points, linear in dB against log frequency, the edge value held outside | Linear-phase FIR by oversampled frequency sampling and a symmetric Hann window, 15 to 4095 taps (odd), 255 by default |
| Convolution | A measured impulse response read from a WAV file | FIR of 16 to 8192 taps (2048 by default), optionally scaled so its loudest frequency is 0 dB, run by overlap-save |
| Gain | A level, with an optional polarity flip | One section with only $b_0$ |
| Delay | A pure delay in seconds | A ring buffer read through a 32-tap Lanczos interpolator; rounded to whole samples below 16 samples |
| Bypass (on any block) | Kept in the patch and contributing nothing | An empty cascade |

The biquads run as a cascade in direct-form II transposed with double-precision state, which is what our engine's input
filter stage does as well. The Butterworth pole pairs take the Q

$$
Q_k = \frac{1}{2\sin\!\left(\dfrac{(2k+1)\pi}{2n}\right)}, \qquad k = 0, 1, \ldots, \lfloor n/2 \rfloor - 1 \tag{7}
$$

where $Q_k$ is the Q of pair $k$ and $n$ the order. For $n = 4$ it gives $1/(2 \sin(\pi/8)) = 1/(2 \times 0.383) = 1.307$
and $1/(2 \sin(3\pi/8)) = 1/(2 \times 0.924) = 0.541$; for $n = 3$ it gives one pair with $1/(2 \sin(\pi/6)) = 1.000$
and the real pole. Their code notes that an earlier version used the cosine instead of the sine, which gives the same
set for an even order but 0.577 for $n = 3$ and $-7.8$ dB at the corner instead of $-3$ dB. Our input filter designs
its Butterworth sections with SciPy, which places the same poles. The graphic equaliser's bands take a Q set by their
spacing, so that neighbouring bands meet at their $-3$ dB points:

$$
Q = \frac{\sqrt{2^{\,b}}}{2^{\,b} - 1}, \qquad b = \frac{1}{n_b} \tag{8}
$$

where $b$ is the spacing of the bands in octaves and $n_b$ the number of bands per octave. One band per octave gives
$\sqrt{2}/(2-1) = 1.414$; three give $2^{1/6}/(2^{1/3}-1) = 1.122/0.260 = 4.32$.

The response block's FIR is linear phase, which no biquad can be, at the price of a delay of half its length:

$$
\tau = \frac{L-1}{2 f_s} \tag{9}
$$

where $\tau$ is the delay of a symmetric FIR of $L$ taps (odd) at the sample rate $f_s$. The default $L = 255$ at
48 kHz delays by $254/(2 \times 48\,000) = 2.65$ ms, and the longest, $L = 4095$, by 42.6 ms.

### 4.2 Patches and positions

The blocks are wired on a canvas rather than stacked in a list: a junction adds whatever arrives at it, so a split and a
rejoin need no sum block, and a gain block that inverts turns a sum into a difference, which makes a notch out of a
band-pass or a residual out of a reference [T1, `src/Tonebench.Dsp/FilterChain.cs`,
`src/Tonebench.Dsp/FilterGraphProcessor.cs`]. The graph is processed node by node in topological order a block of
samples at a time, every node returning a block of the same length with no latency, so that two branches that rejoin
add the same moment; a plain chain of biquads keeps the original cascade path unchanged.

A patch can sit in six places, three per channel (Figure 4): on the generator, where it shapes the stimulus before the
output converter; on a pass-through that plays the input back out, which turns the analyser into an insert in a
signal chain; and on the analysis path, between the input converter and the FFT. Measurement runs compose their own
stimulus and switch the analysis patch off. The generator patch is applied without any per-sample work in the output
path [T1, `src/Tonebench.App/Services/StimulusFilter.cs`]: tones and DC exactly in closed form (each tone scaled by
$|H(f)|$ and turned by $\arg H(f)$), every periodic stimulus (the chirp, the switched waveforms, bursts, periodic noise)
by filtering one period circularly and playing it in a loop, an arbitrary waveform's table in pieces, and continuous
white and pink noise refused. Its loss is not normalised away, so a set level keeps meaning the level before the
filter, and the filter's own response can be measured through a loopback.

![Figure 4](figures/filters_tonebench.png)

*Figure 4. Where Tonebench's filter patches sit: on the generator, on a pass-through from the input back to the
output, and on the analysis path before the FFT, each for the left and the right channel. Measurement runs switch the
analysis patch off. Script `scripts_archive/fig_tonebench_designs.py`.*

The page designs and evaluates the same arithmetic in TypeScript so that a curve can follow a slider without a round
trip to the server; a fixture written by the C# tests and checked by the page's tests keeps the two in agreement. They
report that a QA403 in loopback read every Butterworth from order one to six within 0.0002 dB of its closed form at
the corner.

### 4.3 Ours is narrower in kinds and places, and richer in low-pass and high-pass families

Our input filter (`framework/interfaces.md`, Section 20) runs in the engine's capture thread on each input channel and
writes a filtered ring beside the raw one; the scope, the spectra, the spectrogram and the meters read the filtered
ring, while the lock-in reads the raw ring and the frequency response and the recorder read it raw unless asked
otherwise. It offers a high-pass and a low-pass with a wider choice of families than Tonebench: Butterworth, Bessel by
the bilinear transform, Bessel by step invariance (low-pass only, a parallel group from the analog residues) and a
Gaussian FIR (low-pass only, up to 255 taps), orders 1 to 8, corners from 0.1 Hz to 0.45 of the sample rate, designed in
the gateway with SciPy and run in 64-bit sections in the engine. It reports when a new filter has settled and marks a
break in the filtered ring there and at the start. The calibration's equaliser, peaking and shelving biquads fitted to
a response curve, runs in the same stage (`framework/interfaces.md`, Section 22.2). The generator has a filter on each
of its sources, taken from Tonebench's generator patch and described below. There is no pass-through, no notch or
peaking block on the input, no linear-phase FIR from a drawn or measured response on the input, no delay block and no
graph. Figure 5 shows our filter places with the additions that Section 5 suggests drawn dotted.

![Figure 5](figures/filters_ours.png)

*Figure 5. Our filter places as built: each generator source passes through its own filter on the way to the output,
exactly for periodic sources and by a streaming filter for sweeps and noise, and the input filter stage (high-pass,
low-pass and the calibration's equaliser) sits between the raw ring and the scope, spectra and meters, while the lock-in,
the frequency response and the recorder read the raw ring. Dotted: notch, peaking and linear-phase FIR blocks in the
input stage. Script `scripts_archive/fig_tonebench_designs.py`.*

Notch and peaking blocks would fit our stage without new engine code: they are sections like the ones it already runs,
up to 16 per channel with the equaliser's. A notch at the mains frequency and its harmonics is the obvious use on a
measurement input. A linear-phase FIR from a drawn response or a CSV would reuse the engine's FIR path, which runs a
direct-form FIR of up to 255 taps today; its cost per second is

$$
P = L\,f_s\,C \tag{10}
$$

where $P$ is the number of multiply-adds per second of a direct-form FIR of $L$ taps on $C$ channels at the sample rate
$f_s$. For $L = 255$, $f_s = 192$ kHz and $C = 2$, $P = 255 \times 192\,000 \times 2 = 9.8 \times 10^{7}$ per second,
which the capture thread carries; for $L = 4095$ it is $1.6 \times 10^{9}$, which needs the overlap-save convolution
that Tonebench uses, new engine code. A measured impulse response as a filter would serve the case our calibration set
aside: a microphone or loopback correction that keeps the file's own phase instead of a minimum-phase fit. The graph
itself is the one part that does not seem to fit our aim, which is measurement rather than signal shaping.

The generator's filter takes Tonebench's method into the engine and adds a streaming path
(`framework/interfaces.md`, Section 25; `framework/framework_plan.md`, Section 31). Each of the 13 generator slots (four
tones, eight sources and the frequency response's excitation) carries its own filter of up to 48 sections and a
linear-phase FIR of up to 4095 taps, which the gateway designs from blocks: high-pass and low-pass of the input filter's
families, peaking, notch and shelving sections, a graphic equaliser of 10 octave or 31 third-octave bands, and a FIR made
from a wanted response. Periodic sources are filtered exactly when they are built, as Tonebench filters its stimuli: a
tone by the magnitude and phase of the response at its frequency, a wave by its harmonics times the response, and a
table of periodic noise, a multitone or a maximum-length sequence circularly. They therefore start in the filter's steady
state. Sweeps and continuous noise, which Tonebench refuses, pass through a streaming filter in the render thread, with
at most 1023 taps. Unlike Tonebench's runs, which compose their own stimuli, our measurement runs play through the
filter, and nothing divides it out; the level set is the level before the filter, as in Tonebench.

## 5. The choices this analysis raises

Table 4 gathers the choices, each with its cases and what follows from them. The user decided the intensity-graded
scope, built in the engine with both counts and both kinds of length, and the filter on the stimulus, built as Section
4.3 describes; the others are open, and none needs to be taken before another.

*Table 4. Choices raised by Tonebench, with their cases.*

| Choice | Cases | Consequence |
|---|---|---|
| Whether to add an intensity-graded scope, and where | In the page, from the trace it already receives (Figure 2) | Page code only; counts at most one record per display update, 9 % of the records in the example of Eq. 4 |
| | In the engine, every record (Figure 3) (decided, built) | New engine code (hit buffer, Eq. 5) and a snapshot frame of Eq. 6's size; counts every record |
| | Not now | Nothing changes |
| What a pixel counts | Once per record (Tonebench); both, selectable (decided, built) | Shows how often the trace visits each pixel: jitter and rare events |
| | Once per sample, engine only | Shows where the waveform dwells, as an analog scope does; a different measurement |
| How persistence is set | In records: 8, 32, 128, infinite (Tonebench); both, selectable (decided, built) | Means the same whatever the trigger rate |
| | In seconds | Reads like a bench scope's setting; its depth in records varies with the trigger rate |
| Notch and peaking blocks on the input | Add them to the input filter stage | Gateway design and page controls; no engine change; mains hum removable before the spectrum and meters |
| | Not now | Nothing changes |
| A linear-phase FIR from a drawn response or a CSV | Up to 255 taps, the engine's FIR path | Gateway design and page; delay of Eq. 9 |
| | Up to 4095 taps | Overlap-save in the capture thread (Eq. 10), new engine code |
| A measured impulse response as a filter | Add a convolution block | Keeps a correction's own phase; FIR cost as above |
| A filter on the stimulus | Exact for periodic sources and a streaming filter for sweeps and noise, one filter per source, in the engine (decided, built) | Every source can be filtered; periodic sources start in steady state; runs play through it uncorrected |
| | Closed form for tones, circular filtering of periodic tables, in the gateway (Tonebench's way) | No engine change; sweeps and continuous noise refused |
| | A streaming filter in the render thread for every source | Serves every source with one path; a transient at each start and retune |
| A patch graph with junctions | Build it | Signal shaping beyond what measurement needs; a large page and engine change |
| | Leave it out | Filters stay a fixed chain per channel |

## 6. What we still lack against Tonebench, largest first

With the intensity-graded scope, the filter on each generator source and the pass-through built, Table 2 still has rows
where our program is narrower. The gaps differ in how many measurements need them, in how much of Tonebench's way of
working they carry, and in what they cost us. Table 5 ranks them by the first two and states the third. The ranking is
a suggestion for the user, who picks what comes next.

*Table 5. The gaps that remain against Tonebench [T1], largest first.*

| Rank | Gap | Tonebench | Ours today | What building it takes |
|---|---|---|---|---|
| 1 | Keeping and comparing results | Projects in SQLite, a history of results, earlier results overlaid on the plots, PDF reports | Snapshots written as files, downloads as CSV; no page overlays an earlier result | A result store in the gateway (the snapshots' history of the Files page is a start), overlays in the shared plot code, a list of results on each page; no engine change |
| 2 | Distortion and decay from the swept impulse | Harmonic distortion against frequency, cumulative spectral decay and burst decay from the gated impulse | Harmonics only from the stepped sine (second to fourth, one frequency at a time); the swept impulse gives the linear response alone | DSP in the gateway on the synchronized sweep's impulse, in which each harmonic's response arrives at its own time ahead of the linear one [S1; S2]; views on the frequency-response page; no engine change |
| 3 | Scope tools | Averaging on a common fractional-sample grid, envelope, math channel, X-Y, eye, pass/fail mask; dropout and runt triggers | Intensity grading and cursor readouts; edge, window, pulse-width and generator triggers | Averaging and the two triggers in the engine's scope; math, X-Y and envelope in the page |
| 4 | Sweeps of other quantities | IMD against level, output impedance, crosstalk against frequency | THD against level (the level sweep); crosstalk as a spectrum reading | Runners in the gateway in the level sweep's form |
| 5 | More views and models of a response | Nyquist, Nichols, pole-zero and H(s) views; Thiele–Small parameters | Bode, loop margins and group delay; impedance with component values | Nyquist and Nichols in the page; fits in the gateway |
| 6 | Notch, peaking and FIR blocks on the input | Any block in the analysis position | High-pass and low-pass, and the equaliser | The generator filter's designs (`frontend/scm_client/genfilter.py`) loaded through the input filter's codes 90 to 92; a FIR longer than 255 taps needs engine code (Eq. 10) |
| 7 | Simulation and help | A simulated analyser with synthetic devices, SPICE import, a manual and 37 calculators | Stand-ins inside the checks; the notes | A stand-in engine for users, and pages of help |

The first gap is the largest because it touches every measurement kind. A frequency response, a spectrum or an
impedance is rarely read alone. It is read against something: the same device before and after a change, a second
unit, a datasheet curve or a loopback. Tonebench builds its way of working around stored results it can lay over one
another [T1, `README.md`]. In our program today, a user compares two runs by downloading their CSV files and plotting them
elsewhere. The second gap is the largest among the measurements themselves: one
synchronized sweep gives in seconds the harmonic distortion against frequency that the stepped sine collects point by
point, and the decay views are standard in loudspeaker work. The sixth is now the cheapest, because the designs it
needs were written for the generator's filter and the input filter's engine stage already runs sections.

## References

- [T1] breedj, Tonebench - Audio Equipment Analyzer, GitHub repository, commit
  `299c2cc5bec9f83b17dea873c3d4487e9863b36f` (8 December 2026, version 0.12.1), read on 9 December 2026.
  https://github.com/breedj/tonebench-audio-equipment-analyzer/tree/299c2cc5bec9f83b17dea873c3d4487e9863b36f.
  Files and lines cited are listed in `research_records/tonebench_findings.md`.
- [S1] A. Farina, "Simultaneous measurement of impulse response and distortion with a swept-sine technique", 108th AES
  Convention, Paris, February 2000, preprint 5093. http://www.angelofarina.it/Public/Papers/134-AES00.PDF
- [S2] A. Novak, L. Simon, P. Lotton, "Synchronized Swept-Sine: Theory, Application, and Implementation", J. Audio
  Eng. Soc. 63(10), 786–798 (2015). https://doi.org/10.17743/jaes.2015.0071
