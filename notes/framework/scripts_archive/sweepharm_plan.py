r"""framework_plan.md, Section 43: the harmonics from a synchronised sweep (Figures 116 to 119, Table 83, Eqs. 143 to
150), inserted before the References; refuses when the section is there already.

    python sweepharm_plan.py REPOSITORY_ROOT"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
p = ROOT / "notes" / "framework" / "framework_plan.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
if "## 43. " in s:
    raise SystemExit("Section 43 is there already")
anchor = "\n## References\n"
if s.count(anchor) != 1:
    raise SystemExit("References heading not found once")

SECTION = r"""
## 43. Harmonics from a synchronised sweep

A device's harmonic distortion against frequency is the measurement that audio programs draw most often after the
frequency response, and one exponential sweep of a few seconds gives it for every harmonic at once. ARTA and REW draw
their distortion graphs this way [M2, §6.1.8, pp. 104–107; M6, graph_distortion.html], and the feature comparison
counts it as "Harmonic responses from a sweep" (Table 29). The program already measures the same quantity by steps:
the frequency-response page's stepped sine and the Sweeps page read the harmonics of a tone held at each frequency
(Sections 33 and 35), more slowly and more accurately [M3, pp. 3–5]. The engine's swept sine deconvolves the whole
recording, and the harmonics' responses are in that deconvolution, but the run keeps only the window around the linear
response (Section 20). This section adds what is missing: the engine keeps the part of the response that holds the
harmonics, the gateway turns each harmonic's response into its level against frequency, and the page draws it.

**Where each harmonic lies.** The engine's synchronised sweep (excitation 0, `gen_sweep_phase`) has the phase

$$
\varphi(t) = 2\pi f_1 L \left(e^{t/L} - 1\right), \qquad L = \frac{n}{f_1}, \tag{143}
$$

for the band $f_1$ to $f_2$, with $L$ the rate constant and $n$ a whole number of cycles chosen so that the sweep lasts
about the length asked for (interface note, Section 13). Its frequency is $f(t) = f_1 e^{t/L}$. A device that distorts
turns the sweep into the sum of its harmonics, the $k$-th carrying the phase $k\varphi(t)$. Shifted by $L \ln k$, the
sweep's phase is

$$
\varphi(t + L\ln k) = k\varphi(t) + 2\pi f_1 L\,(k - 1), \tag{144}
$$

so that the $k$-th harmonic at the time $t$ is the sweep itself $L \ln k$ later, less $n(k - 1)$ whole cycles. After
the deconvolution by the sweep, the response is therefore the sum $h(t) = \sum_k h_k(t + L\ln k)$: the linear response
$h_1$ at its place, and the response of the $k$-th harmonic $h_k$ at $L \ln k$ ahead of it, each in phase because $n$
is whole [A5, p. 6; A6, equations 10 and 33]. Figure 119 shows them for a simulated device.

**The level of a harmonic.** A sine of amplitude $A$ at the frequency $f$ through the device gives harmonics of the
amplitudes $A_k(f)$, and the harmonic distortion of order $k$ is $A_k/A_1$, as the stepped sine reads it. The $k$-th
harmonic of the sweep is itself a sweep of amplitude $A_k$ with the same rate constant: its frequency $k f(t)$ grows
by the factor $e$ in the time $L$, as the sweep's does. By the principle of stationary phase, the spectrum of such a
sweep at the frequency $\nu$ has the magnitude $\tfrac{1}{2} A_k \sqrt{L/\nu}$, that of the sweep itself
$\tfrac{1}{2} A \sqrt{L/\nu}$, and their ratio leaves $A_k/A$ at every $\nu$. The transform $H_k$ of the windowed
$h_k$ thus holds at $\nu = kf$ the harmonic that the input made at $f$, and

$$
\mathrm{HD}_k(f) = \frac{A_k(f)}{A_1(f)} = \frac{\lvert H_k(kf)\rvert}{\lvert H_1(f)\rvert}. \tag{145}
$$

This is the ratio of the harmonic responses that Section 21 takes from the same sweep [A6, equations 10 and 34].

The level holds at the sweep's amplitude, as a stepped sine's holds at its level, and like it includes the
interface's own distortion.

**The windows.** The gateway cuts each response out of the impulse result with a window around

$$
t_k = t_1 - L\ln k, \qquad w = 0.8\,L\ln\frac{K}{K - 1}, \qquad p = \frac{w}{5}, \tag{146}
$$

from $t_k - p$ to $t_k + w$, with half-Hann tapers of $p$ at both ends, for $k = 1$ to $K$: $t_1$ is the linear
response's peak, $w$ the part after $t_k$, four fifths of the smallest gap between two harmonics' places (that between
$K$ and $K - 1$), and $p$ the part before it. Every response, the linear one included, has the same window, so that
their spectra are smoothed alike. The harmonics read are 2 to $K = \min(5, \lfloor f_2/f_1 \rfloor)$, as many as the
band allows up to the 5th, the harmonics that the Sweeps page and the Meters page read. Each window is transformed
with zero padding to a power of two of at least twice its length and half the sample rate, as the gate is.

**The frequencies read.** The levels are read on a grid of 24 frequencies per octave from $f_1$, each from the mean
power over its band of a 24th of an octave,

$$
P_k(\nu) = \left\langle \lvert H_k \rvert^2 \right\rangle_{\nu\,2^{-1/48}}^{\,\nu\,2^{1/48}}, \qquad
\mathrm{HD}_k(f) = \sqrt{\frac{P_k(kf)}{P_1(f)}}, \tag{147}
$$

or from the power interpolated at $\nu$ where the band holds fewer than two bins of the transform. Every point thus
stands for its own band, and the grid leaves no frequency out. Three things limit the range. The sweep starts and
ends with raised-cosine fades of $\tau = 20$ ms (`prepare_sweep`), over which the reference is weaker than the
device's output assumes; a harmonic read where its fundamental or the harmonic itself lies in a fade reads too high
or too low. The window's short length smooths the response's edge at $f_1$ over a few multiples of its resolution
$1/(w + p)$. A level is therefore read only where

$$
f \ge \max\!\left(f_1\,e^{\tau/L},\; f_1 + \frac{5}{w + p}\right), \qquad f \le \frac{f_2\,e^{-\tau/L}}{k}. \tag{148}
$$

The total harmonic distortion is that of the harmonics read at $f$,

$$
\mathrm{THD}(f) = \sqrt{\sum_{k} \mathrm{HD}_k(f)^2}, \tag{149}
$$

over every $k$ from 2 to $K$ with a level at $f$, as the stepped sine sums the harmonics in band; it holds no noise.
With the input filter on, each level is corrected by the filter at both frequencies, $\mathrm{HD}_k
\lvert F(f)\rvert / \lvert F(kf)\rvert$, with $F$ the filter's response ratio of the response input to the
reference (interface note, Section 20.4), as the stepped sine's harmonics are.

**What the engine keeps.** The run keeps the deconvolved response from

$$
b = \max\!\left(0.1\ \mathrm{s},\; L\ln(K + 1)\right) \tag{150}
$$

ahead of the reference origin for the synchronised sweep, instead of 0.1 s, so that the window of the $K$-th
harmonic and the place of the next one are in the impulse result; the other excitations keep 0.1 s. The capture is
unchanged: the response ahead of the origin comes from the circular deconvolution, whose length of at least twice
the record leaves the harmonics clear of the causal part. The impulse result holds at most 524 288 frames
(`kImpulseMaxFrames`); where $b$ with the search and the tail would pass it, $b$ is shortened to fit, and the
harmonics whose windows no longer fit are reported as cut, with the remedy (a shorter tail or sweep).

**Where it is computed.** Three designs were weighed (Figure 116, Figure 117 and Figure 118). The gateway already
transforms windows of the impulse result for the page's gate, off its event loop, and corrects them for the input
filter; cutting out the harmonics' responses is the same work at $K + 1$ places, once per run (Figure 116). The page
fetches the impulse's samples and could do it too, but the levels would then live in that page alone, without the
input filter's correction and out of the Files page's reach (Figure 117). The engine could do it after the
deconvolution, but that would need rows of its own in a results slot, in the program that keeps the real-time
streams, for work that needs no real time (Figure 118).

![Figure 116](figures/framework_sweepharm_gateway.png)

*Figure 116. The chosen design: the engine keeps the deconvolved response from ahead of the last harmonic; the
gateway cuts out each harmonic's response with a window, transforms it and divides its level by band by the linear
response's; the FRA page draws the harmonics and the THD against frequency. Drawing:
`scripts_archive/fig_sweep_harmonics.py`.*

![Figure 117](figures/framework_sweepharm_page.png)

*Figure 117. A limited design: the page computes the levels from the impulse samples it fetches, so that they live in
that page only, without the gateway's input-filter correction. Drawing: `scripts_archive/fig_sweep_harmonics.py`.*

![Figure 118](figures/framework_sweepharm_engine.png)

*Figure 118. The design not taken: the engine computes the levels after the deconvolution and publishes them in a
results slot of a new layout. Drawing: `scripts_archive/fig_sweep_harmonics.py`.*

**The method checked in a prototype.** `scripts_archive/sweep_harmonics_prototype.py` plays the engine's synchronised
sweep, with its fades, at $A = 0.5$ FS through the polynomial $x + 0.02x^2 + 0.04x^3 + 0.01x^4 + 0.02x^5$, each
harmonic synthesised at the sweep's amplitude and faded out between 0.40 and 0.45 of the sample rate as a converter
passes it, deconvolves the response by the engine's regularised division and reads the levels by Eqs. (146) to (148).
The exact levels follow from the polynomial: $-45.07$, $-50.85$, $-76.20$ and $-82.22$ dBc for the 2nd to the 5th
harmonic. Over each harmonic's range of Eq. (148), from 20 Hz to 20 kHz at 48 kHz, the levels read lie within
0.16 dB of these for sweeps of 0.5, 2 and 8 s, and within 0.28 dB for 1 s, the largest errors at the ends of
the ranges. Without the limits of Eq. (148), the fades put errors of 0.4 dB at the top of a 2 s sweep's range and of
25 dB at that of a 0.5 s sweep, whose last 20 ms cover everything above 13 kHz. Figure 119 shows the deconvolved
response with the windows.

![Figure 119](figures/framework_sweepharm_response.png)

*Figure 119. The deconvolved response of the simulated device for a sweep of 2 s from 20 Hz to 20 kHz at 48 kHz
($L = 0.3$ s), its magnitude against time from the linear response's peak, with the window of every response shaded:
the 2nd to the 5th harmonics' responses lie at $-L\ln k$, and the floor near $-90$ dB is the ringing of the
deconvolution's band edges at $f_1$ and $f_2$, outside the bands read. Drawing:
`scripts_archive/fig_sweep_harmonics.py`, from the prototype's data.*

For the page's default sweep, 2 s from 100 Hz to 10 kHz, Eq. (143) gives $n = \mathrm{round}(100 \times 2 / \ln 100)
= 43$ cycles and $L = 0.43$ s; Eq. (146) gives $w = 0.8 \times 0.43 \times \ln 1.25 = 76.8$ ms and $p = 15.4$ ms, a
resolution of $1/(92.1\ \mathrm{ms}) = 10.9$ Hz; and Eq. (148) reads the levels from
$\max(100\,e^{0.02/0.43},\, 100 + 5 \times 10.9) = 154$ Hz up to $10\,000\,e^{-0.02/0.43}/k = 9550/k$ Hz: 4.8 kHz
for the 2nd harmonic and 1.9 kHz for the 5th. The engine keeps $b = 0.43 \ln 6 = 0.77$ s ahead of the origin.

**The settings.** Table 83 lists the choices with their cases and the one taken; the user asked for the feature and
may change any of them.

*Table 83. The harmonics from a synchronised sweep: the choices, their cases and the one taken.*

| Setting | Cases | Taken |
|---|---|---|
| Where the levels are computed | The gateway, from the impulse result; the page, from the samples it fetches; the engine, in a results slot | The gateway (Figure 116) |
| Harmonics | 2 to 5, as the Sweeps and Meters pages read them; 2 to 9 | 2 to $K = \min(5, \lfloor f_2/f_1 \rfloor)$ |
| Windows | One length for all, from the smallest gap (Eq. 146); a length per harmonic from its own gap | One length for all, the linear response's included |
| Frequencies | 24 per octave, each the mean power of its band (Eq. 147); the transform's bins | 24 per octave |
| Range | Limited by the fades and the window's resolution (Eq. 148); the whole band | Limited by Eq. (148) |
| THD | The harmonics read at each frequency (Eq. 149); only where all are read | Those read at each frequency |
| When | Once per run, when a synchronised sweep's impulse arrives; on the page's request | Once per run |
| Where shown | The FRA page's distortion plot, with the impulse plot marking the harmonics' places | The distortion plot, and the marks in the impulse plot |
| Corrections | The input filter at $f$ and $kf$, as for the stepped sine; the loopback compensation | The input filter only, as for the stepped sine |

The levels come to the pages in a message of their own, `fra_harmonics`, with the run, the frequencies, the levels in
dBc and the THD, the harmonics read and those cut, and the windows; the page's Save CSV writes them beside the gated
response. The contract is in the interface note, Section 13.3.

**Checks.** `gateway/checks/sweep_harmonics_check.cpp` plays the synchronised sweep through the same polynomial with
band-limited harmonics, deconvolves it by the engine's regularised division and checks the levels against the exact
ones, the range of Eq. (148), the THD of Eq. (149), the harmonics cut when the response kept is short, the input
filter's correction and the message. The FRA page's check draws the levels and the marks. A live check through the
built-in speaker and microphone runs a sweep through the gateway and compares its harmonics with the stepped sine's
at the same level.
"""
s = s.replace(anchor, SECTION.rstrip("\n") + "\n" + anchor, 1)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("inserted Section 43")
