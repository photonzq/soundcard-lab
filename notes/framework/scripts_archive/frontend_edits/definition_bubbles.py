"""Definitions with equations in information bubbles (interfaces.md, Section 9.3), for the quantities whose meaning
can confuse: what the program computes, from its code. The equations are written in LaTeX here and converted to MathML
(latex2mathml) when the script runs, so the pages carry plain MathML that the browser renders itself. Each entry
names a page, an anchor that occurs once in it, and the markup that replaces the anchor: the anchor's text with an
information icon and its bubble. Run once on the state before the change; it stops at the first anchor that is not
found exactly once.

    python definition_bubbles.py <repository root>
"""
import re
import sys
from pathlib import Path

from latex2mathml.converter import convert

WEB = Path(sys.argv[1]) / "frontend" / "web"


def math(text):
    """Prose with $...$ (inline) and $$...$$ (block) LaTeX, to HTML with MathML."""
    text = text.replace("\\arg", "\\mathrm{arg}\\,")  # the converter does not know \arg
    def block(m):
        return convert(m.group(1).strip(), display="block")

    def inline(m):
        return convert(m.group(1).strip())
    text = re.sub(r"\$\$(.+?)\$\$", block, text, flags=re.S)
    text = re.sub(r"\$(.+?)\$", inline, text, flags=re.S)
    return " ".join(text.split())


def icon(pid):
    return f'<button type="button" class="info" id="{pid}-i" data-info="{pid}" aria-label="Information">&#xE946;</button>'


def bubble(pid, text, tag="span"):
    """A bubble with equations: a span inside a heading, a summary or a label, a div beside a plot's heading."""
    return f'<{tag} id="{pid}" class="info-pop info-math" popover="manual">{math(text)}</{tag}>'


# ---- the main page ----------------------------------------------------------------------------------------------------

SPECTRUM = r"""Each FFT frame takes $N$ samples $x[n]$ of one channel (full scale is 1), removes their mean $\bar{x}$ and
applies the window $w[n]$:
$$X_k=\sum_{n=0}^{N-1}\left(x[n]-\bar{x}\right)w[n]\,e^{-2\pi i k n/N},\qquad k=0,\ldots,N/2.$$
The power of bin $k$ and the level plotted are
$$P_k=\frac{c_k\,\langle|X_k|^2\rangle}{S_1^2},\qquad L_k=10\log_{10}\left(2P_k\right)\ \mathrm{dBFS},$$
with $S_1=\sum_n w[n]$, $c_k=2$ (1 at 0 Hz and at $f_s/2$, the one-sided spectrum) and $\langle\cdot\rangle$ the
average chosen under Averaging. A sine of peak amplitude $A$ at a bin's centre reads $20\log_{10}A$: 0 dBFS is a
full-scale sine (AES17). Between two bins its highest bin reads lower by the window's scalloping loss, up to 1.42 dB
with Hann and 0.01 dB with the flat top. Noise of one-sided density $G$ (FS²/Hz) reads
$$L=10\log_{10}\left(2\,G\,B\,\Delta f\right),\qquad B=\frac{N\sum_n w[n]^2}{S_1^2},\qquad \Delta f=\frac{f_s}{N},$$
so the floor falls by 3 dB for each doubling of $N$ and rises with the window's noise bandwidth $B$ in bins: 1
rectangular, 1.5 Hann, 2.00 Blackman-Harris (4 terms), 2.63 Blackman-Harris (7 terms), 3.77 flat top."""

AVERAGING = r"""Each new FFT frame $m$ updates the average power of every bin with a weight $w_m$:
$$\bar{P}_k\leftarrow\bar{P}_k+w_m\left(P_k^{(m)}-\bar{P}_k\right).$$
Linear: $w_m=1/m$, the arithmetic mean of the frames since the start, of $N_a$ frames, or of the frames that fit in
the duration $T$, $N_a=\lfloor(Tf_s-N)/h\rfloor+1$. Exponential: $w_m=1/m$ for the first $N_a$ frames, then $1/N_a$,
a time constant of $N_a$ frames or $N_a h/f_s$ seconds; given in seconds, $N_a$ comes from $T$ as above. Peak hold:
$\bar{P}_k=\max_m P_k^{(m)}$. None: the newest frame. The hop between frames is $h=\mathrm{round}(N(1-o))$ for the
overlap $o$. The number of frames the average is worth, which sets how far the scatter of a noise floor falls, is
$$m_\mathrm{eq}=\frac{1}{\sum_m v_m^2},$$
with $v_m$ each frame's share of the average now: $m$ for a linear average, tending to $2N_a-1$ for an exponential
one. Overlapping frames are counted as independent, which overstates it a little."""

CROSS = r"""From the same windowed frames of channels $a$ and $b$ (Spectrum's bubble):
$$\bar{G}_{ab,k}=\frac{c_k\,\langle X_{a,k}^{*}X_{b,k}\rangle}{S_1^2},$$
averaged as a complex number with the weights of Averaging (linearly under peak hold). The row drawn is
$10\log_{10}(2g_k)$ dBFS, with $g_k=\mathrm{Re}\,\bar{G}_{ab,k}$ (real part) or $g_k=|\bar{G}_{ab,k}|$ (magnitude). A
signal common to both channels keeps its level; noise that the two channels do not share averages towards zero, as
the mean of $m_\mathrm{eq}$ phasors of random phase, so its level falls by about
$$\Delta=5\log_{10}m_\mathrm{eq}\ \mathrm{dB}$$
below one channel's own floor. The real part has no bias from that noise but needs the common signal in phase on both
channels; where it is negative the row has a gap. The magnitude is never negative but keeps a residue of the noise.
Noise the channels share, from a common source or ground, stays."""

WAVEFORM = r"""From the samples $x_i$, $i=1,\ldots,L$, of the scope's trace:
$$\mathrm{DC}=\bar{x}=\frac{1}{L}\sum_i x_i,\qquad \mathrm{RMS}=\sqrt{\frac{1}{L}\sum_i x_i^2},\qquad
\mathrm{AC\ RMS}=\sqrt{\mathrm{RMS}^2-\bar{x}^2},$$
$$\mathrm{RMS}_\mathrm{dBFS}=20\log_{10}\left(\sqrt{2}\,\mathrm{RMS}\right),$$
$$\mathrm{crest\ factor}=\frac{\max\left(|x_\mathrm{max}|,|x_\mathrm{min}|\right)}{\mathrm{RMS}}.$$
The RMS includes the DC. The dBFS follows AES17: a full-scale sine reads 0 dBFS, a full-scale square +3.01 dBFS. The
frequency counts the rising crossings of the trace after the mean over one period is removed, with a hysteresis of 10 %
of half the peak-to-peak value, each crossing interpolated between samples:
$f=(n_c-1)f_s/(t_\mathrm{last}-t_\mathrm{first})$ for $n_c$ crossings; with fewer than two it is the spectrum's
fundamental."""

SPECTRAL = r"""From the averaged spectrum's powers $P_k$ (FS² per bin, Spectrum's bubble), with $B$ the window's noise
bandwidth in bins and $h$ its main lobe's half width (1 rectangular, 2 Hann, 4 Blackman-Harris with 4 terms, 5 flat top,
7 Blackman-Harris with 7 terms), over the band's bins $k_\mathrm{lo}$ to $k_\mathrm{hi}$. The fundamental is the
largest bin $k_1$:
$$P_1=\frac{1}{B}\sum_{|k-k_1|\le h}P_k,\qquad \mathrm{Level}=10\log_{10}\left(2P_1\right)\ \mathrm{dBFS},$$
and its frequency the lobe's power-weighted centre. The harmonics $n=2,\ldots,H+1$ for Harmonics $=H$ (so 9 means the
2nd to the 10th), each at the bin nearest $nf_1$ and up to the band's top, give $P_n$ in the same way and
$10\log_{10}(P_n/P_1)$ dBc. With $P_\mathrm{band}=\frac{1}{B}\sum_{k_\mathrm{lo}}^{k_\mathrm{hi}}P_k$:
$$\mathrm{THD}=\sqrt{\frac{\sum_n P_n}{P_1}},\qquad \mathrm{THD{+}N}=\sqrt{\frac{P_\mathrm{band}-P_1}{P_1}},$$
$$\mathrm{SINAD}=10\log_{10}\frac{P_1}{P_\mathrm{band}-P_1},\qquad \mathrm{SNR}=10\log_{10}\frac{P_1}{P_\mathrm{noise}}.$$
THD and THD+N in % are 100 times these ratios, in dB $20\log_{10}$ of them. For the noise the bins within $2h$ of the
fundamental and of each harmonic counted are left out, and the rest is scaled to the whole band by the number of bins:
$P_\mathrm{noise}=\frac{n_\mathrm{band}}{n_\mathrm{free}}\cdot\frac{1}{B}\sum_\mathrm{free}P_k$. Noise in band:
$10\log_{10}(2P_\mathrm{noise})$ dBFS; noise density: $10\log_{10}\left(P_\mathrm{noise}/(n_\mathrm{band}\Delta f)\right)$
dB re FS²/Hz. A-weighted: each bin weighted by $W_A(f_k)$ of IEC 61672-1 (0 dB at 1 kHz), the noise scaled to the band
by $\sum_\mathrm{band}W_A/\sum_\mathrm{free}W_A$, and the SNR taken against $P_1W_A(f_1)$. ENOB:
$(\mathrm{SINAD}_\mathrm{FS}-1.76)/6.02$ with $\mathrm{SINAD}_\mathrm{FS}=10\log_{10}\left(0.5/(P_\mathrm{band}-P_1)\right)$,
which is also the dynamic range, shown for a tone near −60 dBFS (AES17)."""

RTA = r"""Bands of IEC 61260-1, base 10: with $G=10^{0.3}$ and $b$ bands per octave, the centres are
$f_c=1000\,G^{(m+s)/b}$ Hz ($s=0$ for odd $b$, $\tfrac{1}{2}$ for even $b$) and the edges $f_c\,G^{\pm 1/(2b)}$.
Each band sums the spectrum's bins it covers, a bin counting with the share $o_k$ of its width inside the band:
$$P_\mathrm{band}=\frac{1}{B}\sum_k o_k\,2P_k,\qquad L=10\log_{10}P_\mathrm{band}\ \mathrm{dBFS}.$$
A full-scale sine reads 0 dBFS in its band; white noise rises by 3 dB per octave, and pink noise is flat."""

ENTRIES = [
    ("index.html", '<div class="plot-head"><h2>Spectrum</h2>',
     '<div class="plot-head"><h2>Spectrum</h2>' + icon("spec-scale-help") + bubble("spec-scale-help", SPECTRUM, "div")),
    ("index.html", '<summary id="avg-sum">Averaging: latest FFT frame only</summary>',
     '<summary><span id="avg-sum">Averaging: latest FFT frame only</span>' + icon("avg-help")
     + bubble("avg-help", AVERAGING) + "</summary>"),
    ("index.html", '<summary id="cross-sum">Cross-spectrum: off</summary>',
     '<summary><span id="cross-sum">Cross-spectrum: off</span>' + icon("cross-help") + bubble("cross-help", CROSS)
     + "</summary>"),
    ("index.html", '<summary><h2>Measurements</h2> <span id="sum-measure" class="small"></span></summary>',
     '<summary><h2>Measurements</h2>' + icon("m-wave-help") + bubble("m-wave-help", WAVEFORM)
     + ' <span id="sum-measure" class="small"></span></summary>'),
    ("index.html", '<summary id="m-sum">Band: 20 to 20000 Hz, 9 harmonics</summary>',
     '<summary><span id="m-sum">Band: 20 to 20000 Hz, 9 harmonics</span>' + icon("m-spec-help")
     + bubble("m-spec-help", SPECTRAL) + "</summary>"),
    ("index.html", '<label for="rta-on" title="Sums the spectrum into fractional-octave bands (IEC 61260-1, base 10) and '
                   'draws them as bars over it, as a real-time analyser shows them">Octave bands (RTA)</label>',
     '<label for="rta-on">Octave bands (RTA)' + icon("rta-help") + bubble("rta-help", RTA) + "</label>"),
]

# ---- the lock-in page -------------------------------------------------------------------------------------------------

DEMODS = r"""Each demodulator mixes its input $x[n]$ (one channel, or the difference A − B; full scale is 1) with its
reference and filters the product:
$$u[n]=\sqrt{2}\,x[n]\,e^{-i\theta[n]},\qquad Z=X+iY=\mathrm{LP}\{u\},$$
$$R=|Z|,\qquad \theta_Z=\arg Z,$$
with $\theta[n]=h\,\varphi_\mathrm{ref}[n]-\pi/2+\varphi_0$ for an oscillator or a generator tone and
$\theta[n]=h\,\varphi_\mathrm{ref}[n]+\varphi_0$ for a PLL, $h$ the harmonic and $\varphi_0$ the phase offset. For
$x=\sqrt{2}\,A\sin(h\varphi_\mathrm{ref}+\psi)$ it gives $X=A\cos(\psi-\varphi_0)$ and $Y=A\sin(\psi-\varphi_0)$: $R$
is the component's rms value (FS rms), $X>0,\ Y=0$ means in phase with the reference's sine (with the reference input's
cosine for a PLL), and a component that leads has a positive θ. A generator tone is taken at the output frame
$n-\Delta$ (Output-to-input offset); an oscillator's phase is 0 at input frame 0. R (dB) is
$20\log_{10}(\sqrt{2}R)$ dBFS, 0 dBFS for a full-scale sine. With Ratio to $q$, $Z'=Z/Z_q$: the amplitude ratio
$R/R_q$ and the phase difference, R (dB) then $20\log_{10}(R/R_q)$, without the $\sqrt{2}$. Overload: an input sample
reached $|x|\ge0.999$ within the hold before the latest output: 7 time constants of the sections, or for the synchronous mean its length and the means', while the filter still carries the clipped sample. The lock-in reads the unfiltered input: the
input filter of the Filters page does not act here."""

FILTER = r"""LP is $n$ equal first-order sections ($n=1$ to 4), each $z\leftarrow z+\alpha(u-z)$ with
$\alpha=1-e^{-1/(f_s\tau)}$; or the synchronous mean, $y[n]=\frac{1}{L}\sum_{j=0}^{L-1}u[n-j]$ over
$L=\mathrm{round}(m f_s/(h f_r))$ frames, $m$ periods of the demodulation frequency, whose zeros fall on $2hf_r$ and its
multiples. Each output is then $K$ means over the $D$ frames before it (Output rate). The output rate is at least the
rate at which the filter is 40 dB down at half of it: $\sqrt{100^{2/n}-1}/(\pi\tau)$ for sections, $2/T$ for a mean over
$T=L/f_s$. The noise bandwidth is one-sided,
$$B=\int_0^{f_s/2}|H(f)|^2\,df,$$
$\Gamma(n-\tfrac{1}{2})/(4\sqrt{\pi}\,\Gamma(n)\,\tau)$ for the sections alone ($1/(4\tau)$ for one section) and
$1/(2T)$ for the mean, a little less with the means. White input noise of one-sided density $G$ (FS²/Hz) scatters $X$
and $Y$ each by $\sqrt{G\,B}$. The settling time is that of the whole chain to 99 % of a step: $4.6\tau$ for one
section and $10.0\tau$ for four, before the means."""

STATS = r"""Over the statistics window $W$ (the strip chart's time span), from the newest $m$ outputs,
$m\le Wf_s/D$:
$$\bar{X}=\frac{1}{m}\sum_i X_i,\qquad s_X=\sqrt{\frac{1}{m-1}\sum_i\left(X_i-\bar{X}\right)^2},$$
and the same for $Y$, from the outputs after any ratio. The statistics start again at Clear, at a Set of the demodulator itself, and when the output rate changes, which a Set or Off of another demodulator can cause. Consecutive outputs are correlated through the filter, so
$s_X/\sqrt{m}$ understates the uncertainty of the mean unless the outputs lie further apart than the settling time.
Auto phase adds $\arg(\bar{X}+i\bar{Y})$ to the phase offset, so that the mean phase becomes 0."""

FAST = r"""A fast demodulator mixes as the demodulators do, $u=\sqrt{2}\,x\,e^{-i\theta}$, in the capture thread on
every frame, and filters with one first-order section of $\tau$, or with a mean over one period of the demodulation
frequency $f_d=hf_r$, $L=\mathrm{round}(f_s/f_d)$ frames, followed by one section. The mean's zeros at every multiple of
$f_d$ keep the $2f_d$ term from the controller's reads; $L$ follows a retuned tone, and the mean is exact when $f_s/f_d$
is a whole number, otherwise it leaves at most about $1/(2L)$ of that term. The output counts as valid after $L$ frames
and the section's settling time, $4.6\tau$."""

CONTROLLER = r"""At each block the output renders, the controller reads the newest fast output, forms the quantity $q$
($X$, $Y$, $R$ or θ) and the error $e=q_\mathrm{set}-q$ (θ wrapped to ±180°), and sets the actuator $u$, the tone's
peak amplitude, phase or frequency:
$$I\leftarrow I+k_i\,e\,\Delta t,\qquad u=u_0+k_p\,e+I,$$
with $u_0$ the actuator's value when the controller started and $\Delta t$ the time between the fast outputs used, on
the input's clock. $u$ is held within the limits, with the integral set back so that it does not wind up, and its change
is limited to the slew limit times $\Delta t$. $k_p$ is in actuator units per unit of the quantity (FS peak per FS rms
for the amplitude), $k_i$ the same per second. Held: no valid fast output; not started: the tone's present value lies
outside the limits."""

PLL = r"""The PLL locks an oscillator to the cosine of its reference input. Its phase detector forms
$p=r\,e^{-i\theta}$ from the reference sample $r$ and the oscillator's phase $\theta$, filters it with two first-order
sections at $f_\mathrm{pd}=\min(10B_L,f_\mathrm{ref}/5)$, and takes the angle $e=\arg p$. A proportional-integral loop
with damping $\zeta=1/\sqrt{2}$ and natural frequency $\omega_n=2B_L/(\zeta+1/(4\zeta))\approx1.886\,B_L$ (rad/s) has
the loop bandwidth $B_L$, its one-sided noise bandwidth. Shown: the frequency from the loop's integrator; the phase error
$\sqrt{\langle e^2\rangle}$, averaged with a time constant of $1/B_L$; the amplitude $\sqrt{2}\,|p|$ (FS rms). Locked:
the phase error below the lock limit and the amplitude at least the minimum amplitude, without a break for $2/B_L$
seconds; any frame that fails clears it. With start frequency 0 the frequency is first found from zero crossings."""

OFFSET_MORE = r""" Measure plays a noise burst on the outputs. The offset $\Delta$ (frames, $n_\mathrm{in}=n_\mathrm{out}+\Delta$)
starts from the streams' time stamps, $\Delta_c$, and is refined by the cross-correlation of the burst's middle half $x$
(the samples played) with the input $y$ around $\Delta_c$:
$$r[l]=\sum_m x[m]\,y[m+l],\qquad \Delta=\Delta_c-W+l^{*}+\delta,$$
with $l^{*}$ the lag of the largest $|r|$ within $\pm W$ ($W$ = 0.25 s, widened to 1 s if needed) and $\delta$ the
fraction of a frame from the slope of the cross-spectrum's phase. Quality is the normalized correlation at the peak,
$|r[l^{*}]|/\sqrt{\sum x^2\sum y^2}$, 1 for a scaled copy; the peak ratio is $|r[l^{*}]|$ over the largest $|r|$ more
than 2 ms from the peak. The offset is accepted when that ratio is at least 2."""

LI_D_OLD = ('<span id="li-d-about" class="info-pop" popover="manual">A demodulator with the generator as reference needs '
            'the offset between the output\'s and the input\'s frame numbers; one offset serves the lock-in and the '
            'scope\'s generator trigger. Measure it through a loopback cable, or through the room for acoustic tests.</span>')
LI_D_NEW = ('<span id="li-d-about" class="info-pop info-math" popover="manual">A demodulator with the generator as reference '
            'needs the offset between the output\'s and the input\'s frame numbers; one offset serves the lock-in and the '
            'scope\'s generator trigger. Measure it through a loopback cable, or through the room for acoustic tests. '
            + math(OFFSET_MORE) + '</span>')

ENTRIES += [
    ("lockin.html", '<div class="plot-head"><h2>Demodulators</h2>',
     '<div class="plot-head"><h2>Demodulators</h2>' + icon("li-demod-help") + bubble("li-demod-help", DEMODS, "div")),
    ("lockin.html", '<label for="li-poles">Filter</label>',
     '<label for="li-poles">Filter' + icon("li-filter-help") + bubble("li-filter-help", FILTER) + "</label>"),
    ("lockin.html", '<div class="plot-head"><h2>Strip chart</h2>',
     '<div class="plot-head"><h2>Strip chart</h2>' + icon("li-stats-help") + bubble("li-stats-help", STATS, "div")),
    ("lockin.html", "<h2>Fast demodulator</h2>",
     "<h2>Fast demodulator" + icon("li-fast-help") + bubble("li-fast-help", FAST) + "</h2>"),
    ("lockin.html", "<h2>Controller</h2>",
     "<h2>Controller" + icon("li-ctl-help") + bubble("li-ctl-help", CONTROLLER) + "</h2>"),
    ("lockin.html", "<h2>PLL</h2>", "<h2>PLL" + icon("li-pll-help") + bubble("li-pll-help", PLL) + "</h2>"),
    ("lockin.html", LI_D_OLD, LI_D_NEW),
]

# ---- the meters page --------------------------------------------------------------------------------------------------

METERS = r"""Each meter works on every input sample $x[n]$ of its channel (the filtered input when an input filter is
on). The frequency weightings are filters from the analytic curves of IEC 61672-1 (bilinear transform), set to exactly
0 dB at 1 kHz: A, C, and Z (no filter). At 48 kHz the A weighting follows its curve within 0.7 dB up to 12.5 kHz and
falls below it above (−11.8 dB at 20 kHz); below a sample rate of 27.1 kHz the pole at 12.2 kHz takes the plain transform, which keeps the filter stable. The time weightings are
$$P[n]=P[n-1]+k\left(x_w[n]^2-P[n-1]\right),\qquad k=1-e^{-1/(f_s\tau)},$$
with $\tau$ = 0.125 s (Fast, F) or 1 s (Slow, S), and a level is $L=10\log_{10}(2P)$ dBFS: 0 dBFS for a full-scale sine
(AES17). The equivalent level and Max (Fast) run since Reset Leq and holds:
$$L_\mathrm{eq}=10\log_{10}\left(\frac{2}{N}\sum_n x_w[n]^2\right),\qquad L_\mathrm{Fmax}=10\log_{10}\left(2\max_n P_F[n]\right).$$
Over each update interval of $N_I$ frames: RMS $=\sqrt{\frac{1}{N_I}\sum x^2}$ (with the DC), AC RMS
$=\sqrt{\mathrm{RMS}^2-\bar{x}^2}$, peak $=\max|x|$, crest factor $=$ peak/RMS. In dBFS an RMS reads
$20\log_{10}(\sqrt{2}\,\mathrm{RMS})$ and a peak $20\log_{10}(\mathrm{peak})$, so a full-scale sine's RMS and peak both
read 0 dBFS and its crest factor 3.01 dB. Peak frequency, frequency, THD, THD+N and SNR are the main page's
measurements, with its spectrum settings."""

ENTRIES += [
    ("meters.html", '<button type="button" id="mt-reset">Reset Leq and holds</button>',
     '<button type="button" id="mt-reset">Reset Leq and holds</button>' + icon("mt-help") + bubble("mt-help", METERS)),
]

# ---- the generator page -----------------------------------------------------------------------------------------------

TONE = r"""A tone is $x[n]=A\,e[n]\sin\theta[n]$ with the peak amplitude $A=10^{L/20}$ for the peak level $L$ in dBFS
(a full-scale sine is 0 dBFS; its rms is $A/\sqrt{2}$), $e[n]$ the raised-cosine ramp, and the phase counted from output
frame 0, $\theta[n]=\varphi+2\pi fn/f_s$, so that tones of one frequency keep their phase difference whenever each
starts. The frequency is that of a 64-bit oscillator, $f_s\,\mathrm{round}(2^{64}f/f_s)/2^{64}$. Lock to a spectrum bin
plays $f=kf_s/N$, $k=\mathrm{round}(fN/f_s)$, with $N$ the main page's FFT length. The engine holds $A$ at the level
limit."""

KINDS = r"""The level means the peak, $a=10^{L/20}$, for a wave, a sweep and an MLS, and for each tone of a multitone;
for white, pink and periodic noise it means the rms, $\sigma=10^{L/20}/\sqrt{2}$, so that noise at L dBFS has the rms of
a sine of peak level L. White noise has that rms over 0 to $f_s/2$ (one-sided density $2\sigma^2/f_s$), Gaussian or
uniform (crest factor $\sqrt{3}$); pink noise (Voss-McCartney) falls by 3 dB per octave. A multitone is
$\sum_i a\cos(2\pi k_in/N+\varphi_i)$, every tone on a bin of the period $N$; Schroeder phases,
$$\varphi_i=-2\pi\sum_{l<i}(i-l)\,p_l,\qquad p_l=\frac{a_l^2}{\sum_m a_m^2},$$
($-\pi i(i+1)/M$ for $M$ equal tones, in the order typed) keep its crest factor low. Periodic noise has every bin of
its period $N$ in the band at the same magnitude (white) or at $1/\sqrt{k}$ (pink), random phases and the rms σ within
the band; an FFT of length $N$ aligned to it sees no leakage. An MLS of order $m$ is $\pm a$ with period $2^m-1$. A
sweep from $f_1$ to $f_2$ in $T$: exponential $\phi(t)=2\pi f_1L(e^{t/L}-1)$ with $L=T/\ln(f_2/f_1)$; synchronized the
same with $f_1L$ made whole and the length adjusted; linear $\phi(t)=2\pi(f_1t+(f_2-f_1)t^2/(2T))$. A square of duty
$d$ runs from $-2ad$ to $2a(1-d)$: zero mean, peak to peak $2a$."""

ENTRIES += [
    ("generator.html", '<label for="d-kind">Kind</label>',
     '<label for="d-kind">Kind' + icon("d-kind-help") + bubble("d-kind-help", KINDS) + "</label>"),
    # the tone's level label is rewritten by generator.js for calibrated units, so the bubble sits on the frequency's
    ("generator.html", '<label for="t-freq">Frequency (Hz)</label>',
     '<label for="t-freq">Frequency (Hz)' + icon("t-tone-help") + bubble("t-tone-help", TONE) + "</label>"),
]

# ---- the FRA page -----------------------------------------------------------------------------------------------------

MAGNITUDE = r"""Stepped sine with one input: each step plays $A_g\sin\varphi(n)$, $A_g=10^{L/20}$ for the stimulus level
$L$ (dBFS), and fits the response over the step's measuring window, with Hann weights, to $A_y\sin(\varphi+\theta_y)$:
$$H(f)=\frac{A_y}{A_g}\,e^{i\theta_y}\,e^{i2\pi f\tau_a},$$
input full scale over output full scale (0 dB: the input reads the level played), with the path's delay $\tau_a$, found
from a noise pilot before the steps, removed. Normalize at 1 kHz divides every point by $H(1\,\mathrm{kHz})$. With two
inputs the reference $X$ and the response $Y$ are fitted in four segments of the window (Coherence's bubble):
$$H_1=\frac{G_{xy}}{G_{xx}},\qquad H_2=\frac{G_{yy}}{G_{xy}^{*}};$$
$H_1$ (solid) is unbiased by noise on the response, $H_2$ (dashed) by noise on the reference, and they agree where the
coherence is 1. The impulse methods give $H$ as the spectrum of the gated impulse (Impulse gate). The gain is
$20\log_{10}|H|$. Smoothing $1/b$ octave takes the power mean $10\log_{10}(\sum_j w_j|H_j|^2/\sum_j w_j)$ with a
raised-cosine weight over $\pm1/(2b)$ octave around each point, on the magnitude only."""

PHASE = r"""The phase $\arg H$ in degrees, positive when the response leads. With one input the delay $\tau_a$ of the
whole path is removed, so a pure delay shows as a flat phase; with two inputs it is the response's phase relative to the
reference input; for an impulse it is relative to time zero, or with Phase relative to peak to the impulse's peak.
Unwrapped (the default) adds ±360° wherever neighbouring points differ by more than 180°, starting again after a
missing point; with Normalize at 1 kHz the branch keeps 1 kHz at its wrapped value."""

GROUP = r"""$$\tau_g(f_i)=-\frac{1}{360^\circ}\cdot\frac{\varphi_{i+1}-\varphi_{i-1}}{f_{i+1}-f_{i-1}},$$
the secant across the two neighbouring points (one-sided at the ends), each phase step wrapped to ±180° first, so the
wrapped and the unwrapped phase give the same delay while neighbours differ by less than 180°. Like the phase, it
excludes the delay removed there ($\tau_a$ with one input). Smoothing averages it linearly with the magnitude's weights;
the phase itself is not smoothed."""

DIST = r"""Stepped sine: at each step the response alone is fitted, with one Hann window over the measuring window, to its
fundamental $A_1$ and its harmonics $A_k$ at $k\varphi$, $k=2,\ldots,K$ with $K=\min(5,\lfloor0.49f_s/f\rfloor)$:
$$\mathrm{HD}_k=20\log_{10}\frac{A_k}{A_1}\ \mathrm{dBc},\qquad
\mathrm{THD}=20\log_{10}\sqrt{\sum_{k=2}^{K}\left(\frac{A_k}{A_1}\right)^2}\ \mathrm{dB},$$
relative to the response's fundamental. The THD includes the 5th harmonic, which is not drawn, and no noise. Above
$0.245f_s$ no harmonic lies in band. On the filtered input the harmonics are corrected for the filter at their own frequencies, and the THD follows from the corrected 2nd to 4th harmonics, with the 5th as measured."""

LEVELDIST = r"""At each level $L_g$ (dBFS peak) the tone plays at $f$; after the settle time a block of the dwell is taken
from the response input (unfiltered), its mean removed, windowed with the 7-term Blackman-Harris window and transformed.
With the main page's measurement band and harmonics, as there (Measurements' bubble), and lobes of ±7 bins: $P_1$ the
fundamental's power, $P_n$ the harmonics', $P_\mathrm{band}$ the band's,
$$\mathrm{HD}_n=10\log_{10}\frac{P_n}{P_1},\quad \mathrm{THD}=10\log_{10}\frac{\sum_n P_n}{P_1},\quad
\mathrm{THD{+}N}=10\log_{10}\frac{P_\mathrm{band}-P_1}{P_1}.$$
THD+N includes noise, hum and spurs in the band. A clipped block is ringed and ends the sweep."""

LEVELGAIN = r"""$$G=10\log_{10}\left(2P_1\right)-L_g\ \mathrm{dB},$$
the fundamental's level at the response input (dBFS, from the same block as Distortion against level) over the level
played: input full scale over output full scale, the fundamental only. Compression shows as a falling $G$."""

IMPULSE = r"""The excitation $x$ (a sweep, periodic noise or an MLS) and the response $y$, one block each, give by
regularized division
$$H_k=\frac{Y_k\,X_k^{*}}{|X_k|^2+\epsilon_k},\qquad h[n]=\mathrm{IFFT}\{H_k\},$$
$\epsilon_k=10^{-8}\max|X|^2$ inside the band and $\max|X|^2$ outside it: the band-limited impulse response, response
over reference. With two inputs $x$ is the recorded reference input; with one, the samples rendered for the output,
placed on the input's time line by the streams' time stamps, which sets time zero. A periodic excitation is divided as
one block, not averaged period by period; the harmonics of a logarithmic sweep fall at negative times, outside the
window. External trigger: with one input the impulse is the recorded response itself from the trigger sample on; with
two, the division above. On the filtered input the impulse is shown as measured, through the filter; its gated response (Impulse gate) is divided by the filter's response."""

GATE = r"""The gate keeps the impulse from its start to its end (ms on the impulse's time axis), with raised-cosine tapers
of the given length $T$ at both edges, $w_m=\tfrac{1}{2}-\tfrac{1}{2}\cos(\pi(m+\tfrac{1}{2})/T)$. Its spectrum,
zero-padded to at least $2n$ samples, is the response shown, $20\log_{10}|H|$ dB, with a frequency resolution of $f_s/n$
for a gate of $n$ samples. The phase is taken relative to time zero or, with Phase relative to peak, to the impulse's
peak, which removes the pure delay up to it. On the filtered input the gated response is divided by the filter's response as it was set for the measurement."""

MARGINS_OLD = "The response must not move by 180° or more between neighbouring points.</span>"
MARGINS_NEW = ("The response must not move by 180° or more between neighbouring points. Each crossing is placed by "
               "interpolation against log f. With several crossings the smallest margin of each kind is shown. With two "
               "inputs the margins use H1, unsmoothed; with one input the path's delay removed from the phase does not "
               "reduce them. With Normalize at 1 kHz the 0 dB crossing has no meaning.</span>")

ENTRIES += [
    ("fra.html", '<h2>Magnitude</h2><span id="fra-magnitude-cursor"',
     '<h2>Magnitude</h2>' + icon("fra-mag-help") + bubble("fra-mag-help", MAGNITUDE, "div") + '<span id="fra-magnitude-cursor"'),
    ("fra.html", '<h2>Phase</h2><span id="fra-phase-cursor"',
     '<h2>Phase</h2>' + icon("fra-phase-help") + bubble("fra-phase-help", PHASE, "div") + '<span id="fra-phase-cursor"'),
    ("fra.html", '<h2>Group delay</h2><span id="fra-delay-cursor"',
     '<h2>Group delay</h2>' + icon("fra-delay-help") + bubble("fra-delay-help", GROUP, "div") + '<span id="fra-delay-cursor"'),
    ("fra.html", '<h2>Distortion</h2><span id="fra-distortion-cursor"',
     '<h2>Distortion</h2>' + icon("fra-dist-help") + bubble("fra-dist-help", DIST, "div")
     + '<span id="fra-distortion-cursor"'),
    ("fra.html", '<h2>Distortion against level</h2><span id="fra-leveldist-cursor"',
     '<h2>Distortion against level</h2>' + icon("fra-ldist-help") + bubble("fra-ldist-help", LEVELDIST, "div")
     + '<span id="fra-leveldist-cursor"'),
    ("fra.html", '<h2>Gain against level</h2><span id="fra-levelgain-cursor"',
     '<h2>Gain against level</h2>' + icon("fra-lgain-help") + bubble("fra-lgain-help", LEVELGAIN, "div")
     + '<span id="fra-levelgain-cursor"'),
    ("fra.html", '<h2>Impulse response</h2><span id="fra-impulse-info"',
     '<h2>Impulse response</h2>' + icon("fra-ir-help") + bubble("fra-ir-help", IMPULSE, "div") + '<span id="fra-impulse-info"'),
    ("fra.html", "<h2>Impulse gate</h2>", "<h2>Impulse gate" + icon("fra-gate-help") + bubble("fra-gate-help", GATE) + "</h2>"),
    ("fra.html", MARGINS_OLD, MARGINS_NEW),
]

# ---- the impedance page -----------------------------------------------------------------------------------------------

REPRESENTATIONS = r"""With $Z=R_s+jX_s$, $Y=1/Z=G_p+jB_p$ and $\omega=2\pi f$:
$$C_s=-\frac{1}{\omega X_s},\quad L_s=\frac{X_s}{\omega},\quad R_p=\frac{1}{G_p},\quad C_p=\frac{B_p}{\omega},\quad
L_p=-\frac{1}{\omega B_p},$$
$$Q=\frac{|X_s|}{R_s}=\frac{|B_p|}{G_p},\qquad D=\frac{1}{Q}.$$
Series values (s) model the device as a resistor in series with a capacitor or an inductor, parallel values (p) as the
two in parallel; both describe the same $Z$ at each frequency. A capacitor reads a positive $C$ and a negative $L$, an
inductor the reverse; the phase $\arg Z$ is positive for an inductive device. $Q$ and $D$ take the sign of $R_s$."""

FIXTURE_MORE = r""" The measured ratio is $H_m=U_2/U_1$, the stepped sine's $H_1$ with U1 as the reference. Before the
calibration
$$Z=Z_R\,\frac{H_m}{1-H_m}\ \text{(series)},\qquad Z=Z_R\,\frac{1-H_m}{H_m}\ \text{(shunt)},$$
with $Z_R$ the reference as entered ($R$, $R\parallel C$ or $R+L$): the dashed, uncorrected trace. The input type does
not correct $Z$: it stands in, as the input's loading $1/R_\mathrm{in}$, for the open step (series) or the load step
(shunt) when that step is skipped."""

FLAGS_MORE = r""" The flags: ratio, $|Z|/R$ below 0.01 or above 100; no signal; coherence below 0.9; suppression, $Q$
or $D$ above 10, where the smaller of the pair is poorly determined (marked on the representation's plots only); strong
compensation, $|Z-Z_\mathrm{raw}|/|Z|>0.5$; near a standard, $|Z|<10|Z_L|$; input loading, $|Z|\,|Y_\mathrm{sh}|>0.1$
(series); band edge, below 20 Hz or above $0.4f_s$; outside the calibration; negative resistance."""

FIXTURE_END = "Each probe connects at the device's clip, and every ground meets at one point.</span>"

ENTRIES += [
    ("impedance.html", '<label class="small imp-rep-pick">Representation',
     '<label class="small imp-rep-pick">Representation' + icon("imp-rep-help") + bubble("imp-rep-help", REPRESENTATIONS)),
    ("impedance.html", '<span id="imp-fixture-help" class="info-pop" popover="manual">',
     '<span id="imp-fixture-help" class="info-pop info-math" popover="manual">'),
    ("impedance.html", FIXTURE_END, FIXTURE_END[:-len("</span>")] + " " + math(FIXTURE_MORE) + "</span>"),
    ("impedance.html", "is flagged &#x201C;coherence&#x201D;.</div>",
     "is flagged &#x201C;coherence&#x201D;. " + math(FLAGS_MORE) + "</div>"),
]


def apply(entries):
    pages = {}
    for page, a, b in entries:
        s = pages.get(page)
        if s is None:
            s = (WEB / page).read_text(encoding="utf-8").replace("\r\n", "\n")
        assert s.count(a) == 1, (page, a[:70], s.count(a))
        pages[page] = s.replace(a, b)
    for page, s in pages.items():
        (WEB / page).write_text(s, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    apply(ENTRIES)
    print("done")
