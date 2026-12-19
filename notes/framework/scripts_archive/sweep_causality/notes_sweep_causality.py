"""framework_plan.md, Section 103: what the harmonics' responses of a synchronised sweep mean, why they lie ahead of the
linear response, and why that does not break causality (Eqs. 411 to 418, Figure 292); and a sentence at the end of
Section 46's paragraph "Where each harmonic lies" that points to it. The numbers are those printed by
../fig_sweep_harmonics_causality.py (L, the time the sweep plays 1 kHz, the leads L ln k) and checked by
causality_numbers.py in this folder. The plan's line endings are kept. Each anchor must occur exactly once.

Run:  python notes_sweep_causality.py <repository root>
"""
import sys
from pathlib import Path

PLAN = Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"

POINTER_OLD = r"""$h_1$ at its place, and the response of the $k$-th harmonic $h_k$ at $L \ln k$ ahead of it, each in phase because $n$
is whole [A5, p. 6; A6, equations 10 and 33]."""
POINTER_NEW = POINTER_OLD + r""" Section 103 explains what these responses mean, and why their place ahead of the linear
response, the cause of the harmonics, does not break causality."""

END_OLD = r"""Built: Sections 101.1 and 101.2, and case C of Section 101.3, which the user chose. Open: the complex compensation of
Section 101.4.
"""

SECTION = r"""
## 103. A sweep's harmonic responses lie ahead of the linear response without breaking causality

The FRA page's impulse plot of a synchronised sweep marks the places of the 2nd to the 5th harmonic, H2 to H5, ahead of
the linear response's peak, H1, and before time zero whenever the path's delay is shorter than $L\ln 2$ (Section 46;
interface note, Section 13.3). Read as a time line, that is an output before the input that causes it. This section
sets out what each of these responses is (Section 103.1), why the deconvolution puts it ahead of the linear response
(Section 103.2), and why the negative time breaks no causality, while a linear, causal device can put nothing there
(Section 103.3). It matters for reading the plot: what stands ahead of the linear response is the device's distortion,
and what follows it is linear. The figure comes from `scripts_archive/fig_sweep_harmonics_causality.py`, and the
numbers are checked by `scripts_archive/sweep_causality/causality_numbers.py`.

### 103.1 Each harmonic's response is the response of the path that harmonic takes

Eq. (166) says what the $k$-th response holds: the transform of $h_k$ at $kf$, over that of $h_1$ at $f$, is the
amplitude of the $k$-th harmonic that the device makes from a sine at $f$ over the amplitude of that sine at the
output, at the sweep's amplitude $A$. So $h_k$ is an impulse response in its own right, that of the route from a sine
at $f$ at the input to its $k$-th harmonic at $kf$ at the output, for every $f$ of the band at once; the stepped sine
reads the same quantity one frequency at a time. A simple model makes its content concrete: a distortion without
memory, a polynomial $P$, followed by a linear filter $G$ with the impulse response $g$ (a Hammerstein model), such as
an amplifier's clipping ahead of a loudspeaker's acoustic path,

$$
y = g * P(x), \qquad P(x) = \sum_m a_m x^m, \tag{411}
$$

with $*$ the convolution and $a_m$ the polynomial's coefficients. A sine $x = A\cos\theta$ turns $P(x)$ into
$\sum_k c_k(A)\cos k\theta$, the coefficients $c_k(A)$ following from the powers of the cosine, and $G$ then weights the
$k$-th harmonic by its response at the harmonic's own frequency, $G(kf)$. The $k$-th harmonic at the output thus has the
amplitude $\lvert c_k(A)\rvert\,\lvert G(kf)\rvert$, and Eq. (166) reads

$$
\lvert H_k(kf)\rvert = \frac{\lvert c_k(A)\rvert}{A}\,\lvert G(kf)\rvert, \qquad
\mathrm{HD}_k(f) = \frac{\lvert c_k(A)\rvert}{\lvert c_1(A)\rvert}\,\frac{\lvert G(kf)\rvert}{\lvert G(f)\rvert}. \tag{412}
$$

For a small distortion, $P(x) = x + a_2x^2 + a_3x^3$, the powers $\cos^2\theta = \tfrac{1}{2}(1 + \cos 2\theta)$ and
$\cos^3\theta = \tfrac{1}{4}(3\cos\theta + \cos 3\theta)$ give $c_2 = a_2A^2/2$ and $c_3 = a_3A^3/4$, with
$c_1 = A + \tfrac{3}{4}a_3A^3 \approx A$, so that

$$
\mathrm{HD}_2(f) \approx \frac{a_2A}{2}\,\frac{\lvert G(2f)\rvert}{\lvert G(f)\rvert}, \qquad
\mathrm{HD}_3(f) \approx \frac{a_3A^2}{4}\,\frac{\lvert G(3f)\rvert}{\lvert G(f)\rvert}. \tag{413}
$$

For the prototype's polynomial of Section 46 at $A = 0.5$, without a filter, Eq. (413) gives
$\mathrm{HD}_2 \approx 0.02 \times 0.5/2 = 0.0050$, or $-46.0$ dB, against the exact $-45.07$ dBc; the rest comes from
the term in $x^4$, which adds $a_4A^4/2$ to $c_2$. Three things follow. First, the responses ahead of the linear one
hold at the sweep's level only: 6 dB more level raises a 2nd harmonic of this kind by 6 dB and a 3rd by 12 dB, while
$h_1$ stays as it is, so the distortion read belongs to the level played, as Section 46 says. Second, a filter after the
distortion weights each harmonic at its own frequency (Eq. 412): a loudspeaker whose response falls by 10 dB from $f$ to $2f$
lowers the 2nd harmonic read at its output by 10 dB, as a stepped sine at the output would read it too; the input
filter's correction after Eq. (170) removes this for the one filter that the program itself puts in the path. Third, a
pure delay $D$ anywhere in the path, before the distortion or after it, delays the fundamental and every harmonic
alike, so that every response moves by $D$ and the places $t_k = t_1 - L\ln k$, counted from the linear response's
peak $t_1$, hold whatever the delay; a group delay that differs between $f$ and $kf$ moves $h_k$ a little against its
place, which the window's $p$ before $t_k$ and $w$ after it take up (Eq. 167).

### 103.2 The deconvolution files each frequency under the time the sweep played it

The synchronised sweep of Eq. (164) plays the frequency $f(t)$ at the time $t$ from its start, and therefore a
frequency $\nu$ at the time $t_x(\nu)$:

$$
f(t) = f_1e^{t/L}, \qquad t_x(\nu) = L\ln\frac{\nu}{f_1}, \qquad f(t + L\ln k) = f_1e^{t/L}e^{\ln k} = k\,f(t). \tag{414}
$$

The last relation says that the sweep reaches $k$ times its present frequency after the time $L\ln k$, the time it
takes to climb $\log_2 k$ octaves at $L\ln 2$ per octave, wherever it is in the band. By the principle of stationary
phase, which Section 46 used for the levels, the sweep's spectrum at $\nu$ comes from the moment $t_x(\nu)$: its group
delay is $t_x(\nu)$, and the division by it in the deconvolution takes $t_x(\nu)$ off the time of every component of the
output at $\nu$. A component of the output at the frequency $\nu$ that leaves the device at the time $t_y(\nu)$ thus
lands in the deconvolved response at

$$
\tau(\nu) = t_y(\nu) - t_x(\nu), \tag{415}
$$

the time it left the device less the time the sweep played its frequency. For a path that only delays by $D$, the
fundamental leaves at $t_y(\nu) = t_x(\nu) + D$, and every frequency lands at $\tau = D$: the linear response. The
$k$-th harmonic at $\nu = kf(t)$ leaves with its fundamental $f(t) = \nu/k$, at $t_y(\nu) = t_x(\nu/k) + D$, and since
$t_x(\nu/k) = L\ln(\nu/(kf_1)) = t_x(\nu) - L\ln k$,

$$
\tau_k = t_x(\nu/k) + D - t_x(\nu) = D - L\ln k, \tag{416}
$$

the same for every $\nu$: the device made the harmonic $L\ln k$ before the sweep played its frequency, so the
deconvolution files it $L\ln k$ ahead of the linear response, and since the lead does not depend on $\nu$, the whole
harmonic gathers into one response there. Figure 292 shows it for the page's default sweep, 2 s from 100 Hz to
10 kHz, $L = 43/100\ \mathrm{s} = 0.43$ s (Section 46). The sweep plays 1 kHz at $t_x(1\ \mathrm{kHz}) =
0.43 \ln 10 = 0.990$ s, and the device sends out 2, 3, 4 and 5 kHz with it; the sweep plays these at 1.288, 1.463,
1.586 and 1.682 s, the leads $L\ln k$ being 298, 472, 596 and 692 ms, the places that the impulse plot marks H2 to H5.
Any other moment gives the same leads. In photonic terms the deconvolution is a pulse compressor: $1/X$ is a dispersive
line whose group delay, $-t_x(\nu)$, undoes the sweep's chirp and compresses it into a pulse at $D$; each harmonic is a
chirp of the same rate in $\ln\nu$ that runs $L\ln k$ ahead of the sweep's schedule, and the same line compresses it
into a pulse $L\ln k$ earlier.

![Figure 292](figures/framework_sweepharm_timefreq.png)

*Figure 292. The page's default sweep, 2 s from 100 Hz to 10 kHz ($L = 0.43$ s), and the 2nd to the 5th harmonic that
a distorting device sends out with it, in the time-frequency plane (Eq. 414). The dots mark what leaves the device while
the sweep plays 1 kHz; each arrow runs from a harmonic's dot to the time the sweep itself plays that frequency, $L\ln k$
later (Eq. 416). The deconvolution measures every frequency of the output from the moment the sweep played it, so each
harmonic lands that much ahead of the linear response, at the same place for every frequency, since the lines are
parallel on the logarithmic axis. Drawing: `scripts_archive/fig_sweep_harmonics_causality.py`.*

Only an exponential sweep gathers the harmonics in this way. A sweep whose frequency grows linearly,
$f(t) = f_1 + \beta t$ with the rate $\beta$, reaches $kf$ after the time $(k - 1)f/\beta$, so that

$$
\tau_k(f) = D - \frac{(k - 1)f}{\beta}, \tag{417}
$$

a lead that grows with $f$ (Eq. 417). For 2 s from 100 Hz to 10 kHz, $\beta = (10\,000 - 100)/2 = 4950$ Hz/s, and the 2nd
harmonic's lead runs from $100/4950 = 20$ ms at 100 Hz to $5000/4950 = 1.01$ s at 5 kHz: the harmonic is smeared over
a second, mixed with the others, and cannot be cut out with a window.

### 103.3 The negative time is a lag between two records, not an answer before the input

Nothing in the device runs ahead of its input. The $k$-th harmonic at the time $t$, $c_k\cos k\theta$ in the model of
Eq. (411), is made from the input at $t$, or with memory from the input up to $t$, and leaves the device at $t + D$,
after its cause. What the deconvolution's time measures is something else: the lag at which the output matches the
sweep, frequency by frequency (Eq. 415). The response is computed after the whole record is in, by dividing the
spectra of two complete records, the response's and the reference's, and between two complete records a negative lag
is as admissible as a positive one, as in a cross-correlation of two recordings.

The harmonic matches the sweep at a negative lag because of what a synchronised sweep is. Eq. (165) with $n$ whole
gives, for the $k$-th harmonic made from the sweep at $t$,

$$
\cos k\varphi(t) = \cos\varphi(t + L\ln k), \tag{418}
$$

so the $k$-th harmonic that the device makes from the input at $t$ is, sample for sample, the waveform that the sweep
itself plays $L\ln k$ later. The device does not know the future; the exponential sweep's harmonics happen to repeat
its own future (Eq. 418). The deconvolution compares waveforms and cannot tell the harmonic of the present from the sweep's
future, so it files the harmonic at $-L\ln k$. The two differ only where the sweep has no future to match: a
harmonic above $f_2$, made from a fundamental above $f_2/k$, has no counterpart in the sweep, finds no match and falls
outside the band of the regularized division, which is why Eq. (169) reads the $k$-th harmonic only up to
$f_2e^{-\tau/L}/k$.

Causality constrains a linear device, and there the deconvolution keeps to it. For a linear, time-invariant and causal
device, $y = g * x$ with $g(\tau) = 0$ for $\tau < 0$, the spectra obey $Y = GX$, and the deconvolution returns
$h = g$ exactly: nothing before time zero, and nothing before the path's delay, apart from the noise and the ringing of
the band-limited division at the band's edges (Figure 128). For a device that distorts, $Y/X$ is not the transfer
function of any system but the ratio of two spectra, and its transform is not a causal impulse response; the parts
of it at negative times are the signature that the output is not a linear function of the input. Whatever stands ahead
of the linear response is thus distortion, or something that changed during the record (a drift, or noise, which can
land anywhere), and whatever follows it, the device's decay, its reflections and a room's reverberation, is linear.
The deconvolution separates the two by time: the gate placed around the linear response (Section 20) keeps the
distortion out of the frequency response, and the windows of Eq. (167) pick out each harmonic. The harmonics' responses
pass the same acoustic path and carry its decay too; a decay longer than the window's $w$ is cut by the window, as the
gate cuts the linear response's, and one longer than the gap $L\ln(k/(k-1))$ to the next response runs into that
response's window, 96 ms between the 5th and the 4th for the default sweep. When the path's delay exceeds $L\ln 2$, the
2nd harmonic's response lies after time zero but still ahead of the linear response, by the same filing.

**For the linear response, the harmonics' responses are artefacts.** When the aim is the device's linear frequency
response, H2 to H5 are not part of it: they are its distortion, filed ahead of it, and the Impulse gate must stay clear
of them. A gate that starts before a harmonic's response has died away takes that response into the gated spectrum,
so that the Magnitude and Phase plots at $\nu$ include the $k$-th harmonic made from $\nu/k$, an error that changes
with the stimulus's level. The default gate, from 5 ms before the peak to 50 ms after it (the gateway's defaults,
`gateway/src/state_defaults.inc`), lies far from the 2nd harmonic's place for the default sweep, 298 ms ahead. A short
sweep over a wide band brings the places close: 0.5 s from 20 Hz to 20 kHz gives
$n = \max(1, \mathrm{round}(20 \times 0.5/\ln 1000)) = 1$ cycle, $L = 1/20$ s, and H2 only $L\ln 2 = 35$ ms ahead of
the peak, so that a 2nd harmonic's response ringing for more than about 30 ms reaches into the default gate; a longer
sweep moves the harmonics away in proportion to $L$. For the Distortion plot the same responses are the signal, and the
windows of Eq. (167) leave the linear response out of them.

The FRA page's Impulse response tip says this in brief, the artefacts' warning in a paragraph of its own. Nothing in
the computation changes.
"""


def main():
    raw = PLAN.read_bytes()
    crlf = b"\r\n" in raw
    t = raw.decode("utf-8").replace("\r\n", "\n")
    for anchor in (POINTER_OLD, END_OLD):
        n = t.count(anchor)
        if n != 1:
            raise SystemExit(f"{n} matches for {anchor[:60]!r}")
    if not t.endswith(END_OLD):
        raise SystemExit("Section 101.6 is no longer the plan's end: place Section 103 by hand")
    if "\n## 103. " in t:
        raise SystemExit("a Section 103 exists already")
    t = t.replace(POINTER_OLD, POINTER_NEW)
    t = t + SECTION
    if crlf:
        t = t.replace("\n", "\r\n")
    PLAN.write_bytes(t.encode("utf-8"))
    print("edited", PLAN.name)


if __name__ == "__main__":
    main()
