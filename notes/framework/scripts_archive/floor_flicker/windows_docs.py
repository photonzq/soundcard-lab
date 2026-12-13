"""framework_plan.md Section 63 (Eqs. 239 to 244, Tables 121 to 123, Figures 160 and 161), Section 60.1's default
window, the references [A4] (its handle), [A12] to [A15], [D8] and [D9]; interfaces.md's window codes, names, the FFT
dialog's examples and the measurements' lobe widths; the rows of scripts_archive/README.md and
engine/diagnostics/README.md. Run from the repository root; each anchor must occur exactly once, and the files keep
their CRLF line ends."""
import sys
from pathlib import Path

ROOT = Path.cwd()
PLAN = "notes/framework/framework_plan.md"
IFACE = "notes/framework/interfaces.md"

SECTION = r"""## 63. The floor's flicker beside a tone, and flat-top windows whose ends do not step

The user saw the main page's noise floor flicker while a single tone played, and in loopbacks more phase noise
around the tone than expected, and asked whether that is expected, to check it with generated data, to consider
sampling artifacts and to check the implementation. A floor that moves from frame to frame and a skirt that looks like
phase noise both misreport a converter or a device under test, and the window that decides both is the main page's
default, from which every spectrum starts. This section shows, on generated data run through the engine's own code,
that both came from that default, SciPy's flat-top window: its value at a frame's ends is not zero, so the step that a
tone between bins makes there leaks into the whole band and changes with the tone's phase from frame to frame. It
then gives what sampling faults and jitter would look like instead, the flat-top windows of Heinzel et al. [A4] that
the user chose in its place, with HFT144D the default, and the source of every number in the windows' tables.

### 63.1 A window whose ends step leaks the tone's phase into the whole band

Every window of the engine is a periodic cosine sum, $w_n = \sum_{k=0}^{K-1} (-1)^k a_k \cos(2\pi k n / N)$ for
$n = 0, \dots, N-1$, with every $a_k \ge 0$ ([A4], Section C.7, Eqs. (84) and (85), p. 33, whose $c_k$ is
$(-1)^k a_k$). Its value at the frame's ends, $n = 0$ and, continued periodically, $n = N$, is

$$
w(0) = \sum_{k=0}^{K-1} (-1)^k a_k . \tag{239}
$$

For SciPy's flat top ($K = 5$, Table 122), $w(0) = 0.21557895 - 0.41663158 + 0.277263158 - 0.083578947 + 0.006947368
= -4.21051 \times 10^{-4}$; for the 4-term Blackman-Harris window $0.35875 - 0.48829 + 0.14128 - 0.01168 = 6.0 \times
10^{-5}$; for the 7-term window $5.91 \times 10^{-8}$. For Hann and for Heinzel's HFT90D, HFT116D and HFT144D it is
zero, which is the condition $1 + \sum_k c_k = 0$ of [A4], Eq. (161), p. 45, with $c_0 = 1$.

The transform of such a window at an angle $\theta$ is a sum of shifted transforms of the rectangular window,
$W(\theta) = \sum_k (c_k/2)\,[D(\theta - 2\pi k/N) + D(\theta + 2\pi k/N)]$ with $D(\theta) = \sum_{n=0}^{N-1}
e^{-i\theta n}$. Far from the main lobe, $\lvert\theta\rvert \gg 2\pi K/N$, every shifted $D$ is close to $D(\theta)$,
so that $W(\theta) \approx D(\theta)\sum_k c_k = w(0)\,D(\theta)$: far from a tone, a cosine-sum window leaks as the
rectangular window does, scaled by its value at the ends. The spectrum divides the power by $(\sum_n w_n)^2 = (a_0
N)^2$, and the rectangular window's by $N^2$, so in each FFT frame

$$
L_w(m) \approx L_\mathrm{rect}(m) + 20\log_{10}\left\lvert \frac{w(0)}{a_0} \right\rvert , \tag{240}
$$

where $L(m) = 10\log_{10}(2P_m)$ dBFS is bin $m$'s level as the page shows it (Section 60.1). For SciPy's flat top the
last term is $20\log_{10}(4.21051 \times 10^{-4}/0.21557895) = -54.19$ dB.

The rectangular window's leakage far above a tone comes from the step that the frame's ends make in the periodically
continued signal. A tone $x(t) = A\sin(2\pi f_0 t + \varphi)$ sampled at $f_s$, in a frame that starts at sample $s$,
where its phase is $\varphi_s$, steps by $x(s) - x(s+N)$ across the ends, and a step $J$ there puts $\lvert J\rvert /
(2\sin(\pi m/N))$ into bin $m$ (the transform of a sawtooth). The window multiplies the step by $w(0)$, so that far
above the tone, $m \gg \kappa$ with $\kappa = f_0 N/f_s$ the tone's position in bins,

$$
L(m) \approx 20\log_{10}\frac{\lvert w(0)\rvert\,\lvert x(s) - x(s+N)\rvert}{a_0 N \sin(\pi m/N)} , \qquad
\lvert x(s) - x(s+N)\rvert = 2A\,\lvert\sin(\pi\kappa)\rvert\,\lvert\cos(\varphi_s + \pi\kappa)\rvert . \tag{241}
$$

The step, and with it the leakage, is zero only for a tone on a bin, $\kappa$ whole. Otherwise it depends on the
tone's phase at the frame's start, which moves from frame to frame by $2\pi f_0 H/f_s$ for a hop of $H$ samples: that
is the flicker.

For the main page's default analysis ($N = 8192$, $f_s = 48$ kHz, 50 % overlap so that $H = 4096$, no averaging) and a
tone of 1000 Hz at $-20$ dBFS ($A = 0.1$): $\kappa = 1000 \times 8192/48\,000 = 170.667$, $\lvert\sin(\pi\kappa)\rvert
= \sin(0.667\pi) = 0.866$, and at 11 kHz ($m = 1877.3$) $\sin(\pi m/N) = 0.6593$. The largest step gives
$20\log_{10}[4.21051 \times 10^{-4} \times 2 \times 0.1 \times 0.866/(0.21557895 \times 8192 \times 0.6593)] =
20\log_{10}(7.293 \times 10^{-5}/1164.4) = -144.06$ dBFS. The phase advances by $1000 \times 4096/48\,000 =
85\tfrac{1}{3}$ cycles per hop, so that $\lvert\cos(\varphi_s + \pi\kappa)\rvert$ takes the values 1, 0.5 and 0.5 in
turn, and the band from 10 to 12 kHz should read $-144.06$, $-150.08$ and $-150.08$ dBFS in a cycle of three frames.
The engine reads $-144.0$, $-149.0$ and $-151.0$ dBFS; the $\pm 1$ dB is the step in the slope across the ends, which
Eq. (241) leaves out and Eq. (240) keeps. A tone of 997 Hz has $\kappa = 170.155$ and $\lvert\sin(\pi\kappa)\rvert =
0.4741$; its phase advances by 0.0773 cycles per hop, so that the cosine sweeps from 1 to 0 and back every 6.5 frames
(0.55 s), and the band swings between $-149.30$ dBFS, which Eq. (241) gives for the largest step, and $-171.7$ dBFS
(Figure 161); the engine's highest frame reads $-149.3$ dBFS.

Eq. (241) also gives the skirt's shape: $1/\sin(\pi m/N)$, a fall of 6 dB per octave away from the tone, which beside a
tone looks like the pedestal of phase noise (Figure 160). A window whose value at the ends is zero also has a zero
slope there, since every cosine's derivative vanishes at $n = 0$, so that its first step is in the second derivative
and its sidelobes fall as $f^{-3}$, 18 dB per octave ([A4], Section D.3, p. 45, the text after Eq. (161)).

### 63.2 Measured on generated data with the engine's code

`engine/diagnostics/floor_flicker_tool.cpp` renders the tone with the engine's generator (`gen_render`, in packets of
480 frames as the render thread renders them), feeds it in packets to the engine's spectrum (`welch_feed` and
`welch_power`, averaging `AVG_NONE` as the page's default), and reads the mean level of four bands in each of the
139 frames of 12 s. `scripts_archive/floor_flicker/flicker_reference.py` computes the same frames with NumPy and
SciPy's own windows: the engine agrees to $5 \times 10^{-5}$ dB in every frame and band above $-180$ dBFS and in every
bin of three frames' spectra above $-180$ dBFS, and its flat-top and 4-term Blackman-Harris coefficients give SciPy's
windows exactly (largest difference 0). Eq. (240), with the rectangular window's level in the same frame, reproduces
the flat top's level to a median difference of 0.00 dB from 3 kHz above the tone on, and of 0.28 dB at 300 to 500 Hz
above it. Table 121 gives two of the bands.

*Table 121. The mean level in two bands of each FFT frame, without averaging, for a tone at $-20$ dBFS ($N$ = 8192,
$f_s$ = 48 kHz, hop 4096, 139 frames in 12 s): the median over the frames in dBFS, and in brackets the spread from
the lowest frame to the highest in dB. Computed by `engine/diagnostics/floor_flicker_tool.cpp`; its output is in
`research_records/floor_flicker/floor_flicker_tool_output.txt`.*

| Window | $w(0)$ (Eq. 239) | 1000 Hz: 300 to 500 Hz above it | 1000 Hz: 10 to 12 kHz | 997 Hz: 300 to 500 Hz above it | 997 Hz: 10 to 12 kHz |
|---|---|---|---|---|---|
| Rectangular | 1 | $-68.0$ (2.1) | $-94.8$ (7.0) | $-72.8$ (2.8) | $-98.1$ (22.4) |
| Hann | 0 | $-139.3$ (0.0) | $-209.1$ (0.2) | $-144.7$ (0.1) | $-206.4$ (1.0) |
| Blackman-Harris, 4 terms | $6.0 \times 10^{-5}$ | $-144.7$ (2.3) | $-170.4$ (7.0) | $-149.4$ (3.2) | $-173.6$ (22.1) |
| SciPy's flat top | $-4.21 \times 10^{-4}$ | $-122.5$ (2.2) | $-149.0$ (7.0) | $-127.3$ (2.9) | $-152.2$ (22.4) |
| Blackman-Harris, 7 terms | $5.9 \times 10^{-8}$ | $-203.8$ (2.7) | $-206.7$ (0.1) | $-202.6$ (4.4) | $-204.0$ (1.5) |
| HFT90D | 0 | $-156.4$ (0.0) | $-205.0$ (0.0) | $-161.9$ (0.1) | $-202.3$ (1.6) |
| HFT116D | 0 | $-172.0$ (0.0) | $-204.7$ (0.0) | $-177.5$ (0.1) | $-202.0$ (1.6) |
| HFT144D | 0 | $-190.2$ (0.0) | $-204.3$ (0.0) | $-194.7$ (1.4) | $-201.7$ (1.7) |

Levels near $-200$ dBFS are the tone's own rounding to float32, not leakage: every window that leaks less reads the
same there, and its spread is the rounding's. Averaging steadies the flicker but keeps the skirt: the linear mean of
the 139 frames reads $-147.0$ dBFS from 10 to 12 kHz for SciPy's flat top and the 1000 Hz tone, between the frames'
$-151.0$ and $-144.0$ dBFS.

![Figure 160](figures/framework_floor_flicker_spectra.png)

*Figure 160. Three successive FFT frames of a $-20$ dBFS 1000 Hz tone through SciPy's flat top, and one through
HFT144D, without averaging ($N$ = 8192, $f_s$ = 48 kHz, hop 4096). The flat top's skirt falls 6 dB per octave away
from the tone and moves by 7 dB between frames (Eq. 241). HFT144D's highest sidelobe reads $-164.1$ dBFS, 144.1 dB below
the tone and 8.3 bins from it, and its sidelobes fall 18 dB per octave. The lines at the odd harmonics of 1 kHz,
from $-178.8$ to $-194.1$ dBFS, are the tone's own rounding to float32, periodic with its 48 samples, which the flat
top's skirt hid. Below 50 Hz, not drawn, both windows' main lobes at 0 Hz carry the mean each frame removes. Drawn by
`scripts_archive/fig_floor_flicker.py` from `research_records/floor_flicker`.*

![Figure 161](figures/framework_floor_flicker_frames.png)

*Figure 161. The mean level from 10 to 12 kHz in each FFT frame of a $-20$ dBFS 997 Hz tone, without averaging. SciPy's
flat top swings between $-149.3$ and $-171.7$ dBFS with the tone's phase at the frames' ends, and Eq. (240) gives
every frame; the 4-term Blackman-Harris window's smaller step swings 21 dB lower; HFT144D stays at the tone's float32
rounding, near $-202$ dBFS. Drawn by `scripts_archive/fig_floor_flicker.py`.*

### 63.3 What the samples and the clock would add

The generator is not the cause. Over $2^{21}$ samples of a 997 Hz tone at $-20$ dBFS, 915 differ from the exact sine
rounded to float32, each by one float32 step of $7.45 \times 10^{-9}$, as a double-precision sine rounded once can;
the error against the exact sine is $1.71 \times 10^{-9}$ FS rms, 152.3 dB below the tone, and through the 7-term
window with 65 536 points both read $-213.1$ dBFS per bin from 5 to 10 kHz.

A fault in the samples shows differently from the window's step. A slip that the capture path is not told of, one
sample lost or repeated or a packet of 480 frames, puts a step inside the data; the two frames that hold it read
$-122.5$ dBFS (one sample) and $-119.4$ dBFS (480 frames) from 10 to 12 kHz with HFT144D, against $-201.3$ dBFS in every
other frame: a flash in two frames each time it happens, not a steady skirt. Faults that the capture path records do
not reach a frame. With the synthetic source of Section 13 run through the ingest and the reader, the repeated packet
is dropped, and a gap of 2000 frames and a stale buffer become breaks at which the spectrum starts a new frame; the
highest level of any frame stays at $-203.7$ dBFS, as without a fault.

Sampling jitter adds a floor, not a skirt. A tone of amplitude $A$ sampled with white timing error of rms $\sigma$
carries an error $A\,2\pi f_0\,\delta t\cos(2\pi f_0 t + \varphi)$, whose variance $V = \tfrac{1}{2}A^2(2\pi
f_0\sigma)^2$ is spread evenly from 0 to $f_s/2$; one bin of the one-sided power then holds $2V\,\mathrm{NENBW}/N$,
and the level is

$$
L_\mathrm{jitter} = 10\log_{10}\frac{4V\,\mathrm{NENBW}}{N} , \qquad V = \frac{A^2}{2}\,(2\pi f_0\sigma)^2 . \tag{242}
$$

For $A = 0.1$, $f_0 = 997$ Hz, the 7-term window (NENBW = 2.6319 bins, Table 122) and $N = 8192$, $\sigma = 1$ ns gives
$V = 0.005 \times (6.264 \times 10^{-6})^2 = 1.962 \times 10^{-13}$ and $L_\mathrm{jitter} = 10\log_{10}(4 \times
1.962 \times 10^{-13} \times 2.6319/8192) = -156.0$ dBFS; the engine reads $-156.0$ dBFS from 10 to 12 kHz and
$-156.1$ dBFS beside the tone, and $-136.0$ and $-116.0$ dBFS for 10 and 100 ns, as Eq. (242) gives. White jitter is
flat across the band, and averaged it is steady.

In a loopback the output and the input normally run from one clock. A time error $\tau_c(t)$ of that clock moves the
output converted at $t$, and the input samples it a path delay $\tau_a$ later at $t + \tau_a$, so that the input sees
the difference $\tau_c(t) - \tau_c(t + \tau_a)$, whose spectrum is the clock's times $4\sin^2(\pi f \tau_a)$: small at
every offset $f$ well below $1/(\pi\tau_a)$, which for an analog path of a few microseconds is a hundred kilohertz or
more. Section 53.5 measured such a loopback through a Topping E2x2: its phase held to 24 nrad, 3.8 ps, at 1 s. The
skirt seen in loopbacks is therefore the window's. For a tone at $-1$ dBFS, 19 dB above Table 121's, SciPy's flat top
leaves $-103.5$ dBFS per bin 300 to 500 Hz above a 1 kHz tone and $-130.0$ dBFS from 10 to 12 kHz, flickering, where
HFT144D leaves $-171.2$ dBFS beside the tone and the float32 floor beyond. The test on any spectrum is to switch the
window to HFT144D or to the 7-term window: a skirt that falls by tens of dB was the window's, and one that stays is in
the signal. When the output and the input run on separate clocks, or something resamples between them, their phase
noise does add, and that test then shows it.

### 63.4 The windows and the source of every number

The user chose, on 13 December 2026, Heinzel's HFT144D as the spectrum's default, HFT90D, HFT116D and HFT144D in every
window list, and SciPy's flat top kept as "Flat top, SciPy". The code stores every window as $a_k \ge 0$ and applies
the alternating signs, $w_n = \sum_k (-1)^k a_k \cos(2\pi k n/N)$; a source that prints $w_j = \sum_k c_k \cos(k z)$,
$z = 2\pi j/N$, with signed $c_k$ ([A4], Eqs. (84), (85) and (159), (160)), gives $a_k = (-1)^k c_k$, its digits
without the signs. The scale is free, since the spectrum divides by $\sum w$ and $\sum w^2$ ([A4], Eqs. (23) and (24),
pp. 15 and 16), so Heinzel's windows keep their $c_0 = 1$.

The noise bandwidth of a periodic cosine sum follows from [A4], Eq. (21), p. 14, $\mathrm{NENBW} = N\sum_n w_n^2/(\sum_n
w_n)^2$: since $\sum_n \cos^2(2\pi k n/N) = N/2$ for $0 < k < N/2$ and the cross terms sum to zero,

$$
\mathrm{NENBW} = \frac{a_0^2 + \tfrac{1}{2}\sum_{k=1}^{K-1} a_k^2}{a_0^2} , \tag{243}
$$

the same at every length $N > 2(K - 1)$. For HFT144D, $1 + \tfrac{1}{2}(1.96760033^2 + 1.57983607^2 + 0.81123644^2 +
0.22583558^2 + 0.02773848^2 + 0.00090360^2) = 1 + \tfrac{1}{2}(3.871451 + 2.495882 + 0.658105 + 0.051002 + 0.000769
+ 0.000001) = 4.538605$ bins, against the 4.5386 that [A4] prints (Eq. (179), p. 47).

The window's response over one period, the limit of a long transform, relative to its value at 0 Hz, is

$$
W(f) = \frac{\sin \pi f}{\pi} \sum_{k=0}^{K-1} c_k \frac{f}{f^2 - k^2} , \qquad c_k = (-1)^k \frac{a_k}{a_0} , \tag{244}
$$

with $f$ in bins, each term being the transform of one cosine over the period. It vanishes at every whole $f \ge K$,
where $\sin \pi f = 0$ and no denominator does, and for these windows nowhere between 0 and $K$, which
`frontend/checks/processing_checks.py` checks; so the main lobe's half width, the $h$ that the measurements exclude
around a line, is $K$ bins for SciPy's flat top ($K = 5$) and the 7-term window ($K = 7$), and [A4] prints the
others. Eq. (244) also gives the highest sidelobes that `flicker_reference.py` compares with [A4]'s printed values.

*Table 122. The windows: their code and name, the coefficients as the code stores them ($a_k$, Eq. 243's), and the
source of each number. Pages of [A4] are its printed page numbers. "Computed" values come from Eqs. (243) and (244)
with the stored coefficients (`flicker_reference.py`; its output is in
`research_records/floor_flicker/flicker_reference_output.txt`).*

| Code, name | $a_k$ as stored | Source of the coefficients | NENBW (bins): Eq. (243); printed | First zero (bins) | Highest sidelobe | Ends, fall-off |
|---|---|---|---|---|---|---|
| 0, `rect` | 1 | [A4], Section C.1, p. 30, Eq. (55) | 1; 1.0000 (Eq. 56) | 1.00 ([A4], p. 30) | $-13.3$ dB at 1.43 bins ([A4], p. 30) | step 1; $f^{-1}$ ([A4], p. 30) |
| 1, `hann` | 0.5, 0.5 | [A4], Section C.4, p. 31, Eq. (70); [D8], `hann`, line 876 | 1.5; 1.5000 (Eq. 71) | 2.00 ([A4], p. 31) | $-31.5$ dB at 2.36 bins ([A4], p. 31) | continuous; $f^{-3}$ ([A4], p. 31) |
| 2, `blackmanharris` | 0.35875, 0.48829, 0.14128, 0.01168 | [A4], Section C.6, p. 32, Eq. (80), from [A12]; [D8], `blackmanharris`, line 613 | 2.0043529; 2.0044 (Eq. 81) | 4.00 ([A4], p. 33) | $-92.0$ dB at 4.52 bins ([A4], p. 33) | step $6.0 \times 10^{-5}$; $f^{-1}$ ([A4], p. 33) |
| 3, `flattop` ("Flat top, SciPy") | 0.21557895, 0.41663158, 0.277263158, 0.083578947, 0.006947368 | [D8], `flattop`, line 682, which cites [A15], p. 70 (not read) | 3.7702464; none printed | 5 (Eq. 244) | $-93.0$ dB at 18.5 bins (computed) | step $-4.21051 \times 10^{-4}$; $f^{-1}$ (Eq. 241) |
| 4, `blackmanharris7` | 0.27105140069342, 0.43329793923448, 0.21812299954311, 0.06592544638803, 0.01081174209837, 0.00077658482522, 0.00001388721735 | [D9], lines 45 to 51; usually credited to [A13] (not read) | 2.6319050; none printed | 7 (Eq. 244) | $-180.0$ dB at 7.29 bins (computed); [D9]: "up to 180 dB" | step $5.91 \times 10^{-8}$ |
| 5, `hft90d` | 1, 1.942604, 1.340318, 0.440811, 0.043097 | [A4], Section D.3.3, p. 46, Eq. (170) | 3.8831672; 3.8832 (Eq. 171) | 5.00 ([A4], p. 46) | $-90.2$ dB at 5.58 bins ([A4], p. 46) | continuous (Eq. 161); $f^{-3}$ ([A4], p. 46) |
| 6, `hft116d` | 1, 1.9575375, 1.4780705, 0.6367431, 0.1228389, 0.0066288 | [A4], Section D.3.4, p. 47, Eq. (174) | 4.2186103; 4.2186 (Eq. 175) | 6.00 ([A4], p. 47) | $-116.8$ dB at 7.52 bins ([A4], p. 47) | continuous; $f^{-3}$ ([A4], p. 47) |
| 7, `hft144d` (the default) | 1, 1.96760033, 1.57983607, 0.81123644, 0.22583558, 0.02773848, 0.00090360 | [A4], Section D.3.5, p. 47, Eq. (178) | 4.5386048; 4.5386 (Eq. 179) | 7.00 ([A4], p. 47) | $-144.1$ dB at 7.07 bins ([A4], p. 47) | continuous; $f^{-3}$ ([A4], p. 47) |

The flat tops read a tone between two bins within a few thousandths of a dB: the largest deviation within half a bin
is 0.0039, 0.0028 and 0.0021 dB for HFT90D, HFT116D and HFT144D ([A4], Eqs. (173), (177) and (181)), equiripple, $+e$
near 0.32 bins and $-e$ at half a bin, and 0.0098 dB for SciPy's flat top (computed); the 7-term window loses 0.48 dB
at half a bin (computed), which is why it is no flat top. Table 122's last three rows add 0.13, 0.49 and 0.81 dB to
the noise per bin against SciPy's flat top, $10\log_{10}$ of the ratio of their NENBW to 3.7702464, and widen the
main lobe from 5 bins to 5, 6 and 7.

Three of the sources could not be checked against their primary text. SciPy is the source of its flat top's numbers;
its docstring cites [A15], p. 70, which was not read. The 7-term coefficients are those of [D9], an FPGA project's
README, which prints them with their signs ($a_1 = -0.43329793923448$, ...) and gives "up to 180 dB side lobe level"
without naming a source; they are usually credited to Albrecht's 2001 paper [A13], whose table was not read (no copy
at hand). Albrecht's later catalog [A14] lists a different 7-term set with sidelobes at 180.46 dB, window
w-06-00-18046 on its p. 161 ($a_0 = 0.2712203605850387605610$), which is the one pyfda uses. Eq. (244) gives the
engine's set $-180.05$ dB at 7.288 bins, as [D9] says.

Heinzel's HFT169D was not added: its printed coefficients ([A4], Eq. (182), p. 47, eight decimals) sum to
$1 + \sum_k c_k = 2 \times 10^{-8}$ rather than 0 (Eq. (161)) and reach $-167.9$ dB at 10.42 bins rather than the
printed $-169.5$ dB at 10.41 bins. That is within what eight decimals allow: $\pm 5 \times 10^{-9}$ on each of seven
coefficients changes $W$ near 10.41 bins by up to $5 \times 10^{-9} \times 0.858/\pi = 1.37 \times 10^{-9}$, against the
printed sidelobe's $10^{-169.5/20} = 3.35 \times 10^{-9}$, from $+3.0$ to $-4.6$ dB; with $c_7 = -0.00010601$, which
meets Eq. (161), the sidelobe is $-170.6$ dB. HFT196D, HFT223D and HFT248D ([A4], Eqs. (186), (190) and (194), p. 48)
were not added either: with float32 samples their sidelobes lie below the samples' own rounding, about $-201$ dBFS per
bin for a $-20$ dBFS tone at 8192 points (Table 121).

The page's table of noise bandwidths (`FftDialog.ENBW_BINS`) held 2.004352935723232, 3.770290104008657 and
2.631905310326395 bins for the 4-term, the flat-top and the 7-term windows, values that no length of these windows
gives, periodic or symmetric. Eq. (243) gives 2.0043529382170475, 3.7702464474434287 and 2.6319050184450474, which the
gateway and the client already used; the page now holds those, and `processing_checks.py` recomputes every entry from
the coefficients. What the page shows, 3.77 bins and 22.09 Hz for the flat top at 8192 points, does not change.

### 63.5 What changed

- **Engine.** Window codes 5, 6 and 7 (`WIN_HFT90D`, `WIN_HFT116D`, `WIN_HFT144D`, `kWindowKinds` = 8 in
  `engine/src/spectrum.h`), their coefficients with their sources in `window_fill_d` (`engine/src/spectrum.cpp`), and
  command 33 taking codes 0 to 7.
- **Gateway.** The windows' names, coefficients, noise bandwidths and lobe half widths (`gateway/src/processing.cpp`),
  the spectrum CSV's window names (`files.cpp`), the spectrum's default window `hft144d` wherever a message or the
  state names none (`main_page.cpp`, `kSpectrumDefaultWindow`) and in the state at start-up (`state_defaults.inc`).
- **Client.** `WINDOWS`, `LOBE_HALF_WIDTH` and the default in `frontend/scm_client/processing.py`, `WINDOW_CODES` in
  `layout.py`, `LOBE_BY_CODE` in `measure.py`.
- **Pages.** The main page's spectrum list reads "Flat top, HFT144D" (selected), "Flat top, HFT116D", "Flat top,
  HFT90D", "Flat top, SciPy", then the Blackman-Harris windows, Hann and rectangular; the spectrogram's list and the
  Generator page's preview list gain the three after the 4-term and the 7-term window, their defaults (Hann, 7-term
  Blackman-Harris) unchanged; the FFT dialog's bubble says what the flat tops differ in; `FftDialog.ENBW_BINS` holds
  Eq. (243)'s values. The Sweeps page's Window (whole periods or Hann) is the stepped sine's measuring taper, not an
  FFT window, and is unchanged.
- **Reference data.** `gateway/checks/data`: `main_gateway.json` (23 states and 4 spectrum commands that take the
  default window, and 20 noise bandwidths), `main_processing.json` (the three windows' noise bandwidths, lobe half
  widths and 16-point values), `files_traces.json` and `files_snapshots.json` (2 and 4 spectrum CSVs whose settings
  name the default window).

### 63.6 What was checked

*Table 123. The checks of the windows. All passed.*

| Check | Program | What it shows | Result |
|---|---|---|---|
| The windows against their sources | `engine/diagnostics/dsp_checks.cpp`, "the windows against their sources" | Each window's NENBW against [A4]'s printed values to half a unit of the last digit, or Eq. (243)'s for SciPy's flat top and the 7-term window; Heinzel's ends at zero; a tone between bins leaking $-150.95$ dBFS from 10 to 12 kHz through SciPy's flat top ($-151.0$ in Table 121) and below $-190$ dBFS through HFT144D | 13 of 13 |
| The tables agree with their sources and each other | `frontend/checks/processing_checks.py`, "window tables against their sources" | NENBW against [A4]; the HFT ends; the response of Eq. (244) positive up to the lobe half width and changing sign there for all eight windows; the page's ENBW table against Eq. (243) to $10^{-15}$; the coefficients equal in the engine, the gateway, the sweep's copy and the client; the codes, names and lobe half widths equal in the engine, the gateway, the client and the measurements | All passed |
| Heinzel's windows as transcribed | `scripts_archive/floor_flicker/flicker_reference.py` | For HFT95 and HFT90D to HFT248D: NENBW, the largest deviation within half a bin, the sidelobe at the printed offset and no higher one, and Eq. (161), each against [A4]'s printed value; HFT169D within the bounds its eight decimals allow | 0 failed |
| The engine against SciPy | the same | Every frame and band, and three frames' spectra bin by bin, $5 \times 10^{-5}$ dB above $-180$ dBFS | 0 failed |
| The pages | `frontend/checks/page_logic_check.js` | The spectrum's and the spectrogram's lists, HFT144D selected in `index.html`, the spectrum's line with HFT144D, "bin 5.859 Hz · ENBW 26.59 Hz" | All passed |
| Every other check | all | The engine's diagnostics, every gateway check program (`main_check` with the new reference data, 937 checks), the client's checks and the 23 page checks | All passed |

`engine_link_check` and `recorder_check` create the engine's shared directory and need it free. They passed on this
branch before main was merged; after the merge another session's engine held the directory on the Windows machine,
and the Linux test machine was kept free for another project's loopback, so they were not run on the merged code.

### 63.7 Choices made, which the user may change

The user chose HFT144D as the default, kept SciPy's flat top, and added HFT90D, HFT116D and HFT144D to every window
list. Left as they were: the main page's averaging default, None (the latest FFT frame), under which noise also
scatters from frame to frame, as one periodogram's bins do, whatever the window; and the tone's "Lock to a spectrum
bin", which already plays the centre of the main page's bin nearest the frequency asked for, so that $\kappa$ is whole
and Eq. (241)'s step is zero for every window. Left open: the same comparison on a real loopback, SciPy's flat top
against HFT144D on the Topping E2x2's analog loop and its digital loopback channels; the user held it back while
another project uses that loopback.

"""

REFS_A = r"""- [A12] F. J. Harris, "On the use of windows for harmonic analysis with the discrete Fourier transform", Proc. IEEE
  66(1), 51–83 (1978). doi:10.1109/PROC.1978.10837 (the source [A4] gives for the 4-term Blackman-Harris window; the
  paper itself was not read).
- [A13] H.-H. Albrecht, "A family of cosine-sum windows for high-resolution measurements", Proc. IEEE ICASSP 2001,
  vol. 5, pp. 3081–3084. doi:10.1109/ICASSP.2001.940309 (not read; no copy at hand).
- [A14] H.-H. Albrecht, "Tailoring of Minimum Sidelobe Cosine-Sum Windows for High-Resolution Measurements", The Open
  Signal Processing Journal 3, 20–29 (2010), https://benthamopen.com/DOWNLOAD-PDF/TOSIGPJ-3-20; and H.-H. Albrecht,
  "Tailored Minimum Sidelobe and Minimum Sidelobe Cosine-Sum Windows. A Catalog", Version 1.0, Physikalisch-Technische
  Bundesanstalt, 1 November 2012, doi:10.7795/110.20121022AA (window w-06-00-18046 on p. 161).
- [A15] G. D'Antona, A. Ferrero, Digital Signal Processing for Measurement Systems: Theory and Applications, Springer,
  2006. doi:10.1007/0-387-28666-7 (cited by [D8] for its flat top, p. 70; not read).
"""

REFS_D = r"""- [D8] SciPy 1.18.1, `scipy/signal/windows/_windows.py`: `blackmanharris` (its coefficients on line 613), `flattop`
  (line 682) and `hann` (`general_hamming(M, 0.5)`, line 876). BSD-3-Clause licence.
- [D9] A. Kapitanov, blackman_harris_win, README.md at commit c40ce8078ebe962a15b3f82b6f933950a98685b7 (14 August
  2020), lines 45 to 51, "Example: 7-term Blackman-Harris window coefficients". GPL-3.0 licence.
  https://github.com/hukenovs/blackman_harris_win/blob/c40ce8078ebe962a15b3f82b6f933950a98685b7/README.md
"""

EDITS = [
    (PLAN, "## References\n", SECTION + "## References\n"),
    (PLAN,
     "read as V/√Hz does. For the default spectrum, the flat-top window (NENBW = 3.7703 bins) with 8192 points at 48 kHz\n"
     "($\\Delta f = 48\\,000/8192 = 5.859375$ Hz), $B_N = 3.7703 \\times 5.859375 = 22.09$ Hz and every value moves by\n"
     "$-10\\log_{10}22.09 = -13.44$ dB.",
     "read as V/√Hz does. For the default spectrum, HFT144D (NENBW = 4.5386 bins, Section 63) with 8192 points at 48 kHz\n"
     "($\\Delta f = 48\\,000/8192 = 5.859375$ Hz), $B_N = 4.5386 \\times 5.859375 = 26.59$ Hz and every value moves by\n"
     "$-10\\log_{10}26.59 = -14.25$ dB; with SciPy's flat top (NENBW = 3.7703 bins), the default before Section 63,\n"
     "$B_N = 22.09$ Hz and the shift is $-13.44$ dB."),
    (PLAN,
     "  Max-Planck-Institut für Gravitationsphysik, 15 February 2002. https://holometer.fnal.gov/GH_FFT.pdf\n",
     "  Max-Planck-Institut für Gravitationsphysik (Albert-Einstein-Institut), Teilinstitut Hannover, 15 February 2002. No\n"
     "  DOI; handle hdl:11858/00-001M-0000-0013-557A-5 (the Max Planck Society's repository). Read from\n"
     "  https://holometer.fnal.gov/GH_FFT.pdf; page numbers are the report's printed ones.\n"),
    (PLAN,
     "- [A11] IEC 61672-1:2013, Electroacoustics — Sound level meters — Part 1: Specifications, Table 3 and Annex E (the\n"
     "  standard's text was not read).\n",
     "- [A11] IEC 61672-1:2013, Electroacoustics — Sound level meters — Part 1: Specifications, Table 3 and Annex E (the\n"
     "  standard's text was not read).\n" + REFS_A),
    (PLAN,
     "- [D7] R. Bristow-Johnson, Audio EQ Cookbook, W3C Working Group Note, 8 June 2021: the peaking and shelving\n"
     "  biquads. https://www.w3.org/TR/audio-eq-cookbook/\n",
     "- [D7] R. Bristow-Johnson, Audio EQ Cookbook, W3C Working Group Note, 8 June 2021: the peaking and shelving\n"
     "  biquads. https://www.w3.org/TR/audio-eq-cookbook/\n" + REFS_D),
    # interfaces.md
    (IFACE,
     "`window` (`rect`, `hann`, `blackmanharris`, `blackmanharris7` (7 terms) or `flattop`)",
     "`window` (`hft144d`, the default, `hft116d` or `hft90d` (Heinzel's flat tops), `flattop` (SciPy's flat top), "
     "`blackmanharris7` (7 terms), `blackmanharris`, `hann` or `rect`; framework_plan.md, Section 63, Table 122)"),
    (IFACE,
     "| 88 | `window` | 32-bit unsigned | Spectrum: 0 rectangular, 1 Hann, 2 Blackman-Harris (4 terms), 3 flat-top, "
     "4 Blackman-Harris (7 terms) |",
     "| 88 | `window` | 32-bit unsigned | Spectrum: 0 rectangular, 1 Hann, 2 Blackman-Harris (4 terms), 3 SciPy's flat "
     "top, 4 Blackman-Harris (7 terms), 5 HFT90D, 6 HFT116D, 7 HFT144D (Heinzel's flat tops; framework_plan.md, Section "
     "63) |"),
    (IFACE, "`iargs[1]` window code (0 to 4)", "`iargs[1]` window code (0 to 7)"),
    (IFACE, "`window` (as for the spectrum, and `blackmanharris7`)", "`window` (as for the spectrum; `blackmanharris7` at first)"),
    (IFACE,
     "the length (\"8192 points\") and the window (\"Flat top\"), with a\n"
     "line under them giving the bin spacing and the noise bandwidth at the current rate (\"bin 5.859 Hz · ENBW 22.09 Hz\"):",
     "the length (\"8192 points\") and the window (\"Flat top, HFT144D\"),\n"
     "with a line under them giving the bin spacing and the noise bandwidth at the current rate (\"bin 5.859 Hz · ENBW\n"
     "26.59 Hz\"):"),
    (IFACE, "\"At 48000\nHz (input); Flat top, ENBW 3.77 bins; overlap 50 %.\"",
     "\"At 48000\nHz (input); Flat top, HFT144D, ENBW 4.54 bins; overlap 50 %.\""),
    (IFACE, "with 8192 points, a flat-top window and 50 % overlap as the\nexample.*",
     "with 8192 points, HFT144D and 50 % overlap as the\nexample.*"),
    (IFACE, "| ENBW | the equivalent noise bandwidth, the width a noise density is read in | $B_\\mathrm{EN} = E \\, f_s / N$ | 22.09 Hz |",
     "| ENBW | the equivalent noise bandwidth, the width a noise density is read in | $B_\\mathrm{EN} = E \\, f_s / N$ | 26.59 Hz |"),
    (IFACE,
     "Rectangular\n"
     "1.000, Hann 1.500, Blackman-Harris, 4 terms 2.004, Blackman-Harris, 7 terms 2.632, Flat top 3.770\n"
     "(`FftDialog.ENBW_BINS`, which keeps them to 16 digits). The example's ENBW is $3.7703 \\times 48000/8192 = 3.7703\n"
     "\\times 5.8594 = 22.09$ Hz.",
     "Rectangular\n"
     "1.000, Hann 1.500, Blackman-Harris, 4 terms 2.004, Blackman-Harris, 7 terms 2.632, Flat top, SciPy 3.770, Flat\n"
     "top, HFT90D 3.883, Flat top, HFT116D 4.219, Flat top, HFT144D 4.539 (`FftDialog.ENBW_BINS`, which keeps them to 16\n"
     "digits, from framework_plan.md, Eq. (243)). The example's ENBW is $4.5386 \\times 48000/8192 = 4.5386 \\times 5.8594\n"
     "= 26.59$ Hz."),
    (IFACE, "(\"8192 points · Flat top · ENBW 22.09 Hz\")", "(\"8192 points · Flat top, HFT144D · ENBW 26.59 Hz\")"),
    (IFACE, "(5.859 Hz and 22.09 Hz for 8192 points with the flat top; 23.44 Hz and 35.16 Hz",
     "(5.859 Hz and 22.09 Hz for 8192 points with SciPy's flat top, 26.59 Hz with HFT144D; 23.44 Hz and 35.16 Hz"),
    (IFACE,
     "(1 rectangular, 2 Hann, 4 and 7 for the 4- and\n7-term Blackman-Harris windows, 5 flat top, the number of cosine terms):",
     "(1 rectangular, 2 Hann, 4 and 7 for the 4- and\n7-term Blackman-Harris windows, 5 SciPy's flat top, 5, 6 and 7 HFT90D, HFT116D and HFT144D: the first zero of\n"
     "each window's response, framework_plan.md, Section 63, Table 122):"),
    (IFACE,
     "With the flat-top window the noise\nreads 0.48 dB high, and a guard of 20 bins still leaves 0.33 dB: its far sidelobes lie above a floor about 104 dB\n"
     "below the tone. The 4-term Blackman-Harris window needs the guard of $h$ bins to come within 0.02 dB. Noise, SNR and\n"
     "THD+N next to a strong tone are therefore measured with the 7-term window, and the levels of the lines, where the\n"
     "flat-top window's flat top matters, with either (`frontend/checks/processing_checks.py`).",
     "With SciPy's flat top the noise\nreads 0.48 dB high, and a guard of 20 bins still leaves 0.33 dB: its far sidelobes lie above a floor about 104 dB\n"
     "below the tone, since its ends step (framework_plan.md, Section 63). The 4-term Blackman-Harris window needs the\n"
     "guard of $h$ bins to come within 0.02 dB. Noise, SNR and THD+N next to a strong tone are therefore measured with a\n"
     "window whose ends do not step, HFT144D (the default) or the 7-term window, and the levels of the lines, where a flat\n"
     "top's flatness matters, with a flat top (`frontend/checks/processing_checks.py`)."),
    # the archive's indexes
    ("notes/framework/scripts_archive/README.md",
     "| `limits/notes_spot_disk.py` | Plan Section 57's paragraph on the spot CSV, the contract's sentences, the review's row and these rows. | Historical |\n",
     "| `limits/notes_spot_disk.py` | Plan Section 57's paragraph on the spot CSV, the contract's sentences, the review's row and these rows. | Historical |\n"
     "| `fig_floor_flicker.py` | Three FFT frames of a 1 kHz tone through SciPy's flat top and one through HFT144D, and the level from 10 to 12 kHz in every frame of a 997 Hz tone for SciPy's flat top with Eq. (240), the 4-term Blackman-Harris window and HFT144D, from `../research_records/floor_flicker`. | Figures 160 and 161 of Section 63, `framework_floor_flicker_spectra`, `framework_floor_flicker_frames` |\n"
     "| `floor_flicker/flicker_reference.py` | Plain checks: the engine's flat-top and 4-term Blackman-Harris coefficients against SciPy's windows; Heinzel's HFT95 and HFT90D to HFT248D as transcribed against every value [A4] prints for them (NENBW, flatness, the sidelobe at the printed offset and no higher one, Eq. 161), HFT169D within its printed precision; the engine's frames and spectra (`floor_flicker_tool`) against NumPy and SciPy; then every window's band levels. Arguments: the tool's output folder. | `../research_records/floor_flicker/flicker_reference_output.txt` |\n"
     "| `floor_flicker/archive_records.py` | Copies `floor_flicker_tool`'s per-frame levels, the spectra Figure 160 draws and the two printed outputs into `../research_records/floor_flicker/`. Arguments: the tool's output folder and the two printed outputs. | `../research_records/floor_flicker/` |\n"
     "| `floor_flicker/windows_code.py` | Heinzel's HFT90D, HFT116D and HFT144D in the engine, the gateway, the client and the pages, HFT144D the default, SciPy's flat top kept as \"Flat top, SciPy\"; every coefficient, noise bandwidth and lobe width with its source. Run from the repository root. | Historical |\n"
     "| `floor_flicker/windows_checks.py` | The window checks in `dsp_checks.cpp`, `processing_checks.py` and `page_logic_check.js` (Table 123). Run from the repository root before the diagnostics moved to `engine/diagnostics`. | Historical |\n"
     "| `floor_flicker/windows_reference.py` | `main_processing.json` gains the three windows; `main_gateway.json`'s states and commands that take the default window get `hft144d`. Run from the repository root on the files before the change. | Historical |\n"
     "| `floor_flicker/windows_files_reference.py` | The spectrum CSVs' settings in `files_traces.json` and `files_snapshots.json` name `hft144d`. | Historical |\n"
     "| `floor_flicker/windows_merge.py` | After merging main: the default window in `state_defaults.inc`'s own line and `windows_reference.py` on main's reference data. | Historical |\n"
     "| `floor_flicker/windows_section63.py` | This branch's references moved from Section 61 to Section 63, only on the lines it added. | Historical |\n"
     "| `floor_flicker/windows_docs.py` | Section 63, Section 60.1's default, the references [A4], [A12] to [A15], [D8] and [D9], `interfaces.md`'s window passages and these rows. | Historical |\n"),
    ("engine/diagnostics/README.md",
     "| `filter_feed_tool` | Runs the engine's ingest with its input filter on packets from a script and an input file, and writes the filtered ring and its block records, for `input_filter_check.py` |\n",
     "| `filter_feed_tool` | Runs the engine's ingest with its input filter on packets from a script and an input file, and writes the filtered ring and its block records, for `input_filter_check.py` |\n"
     "| `floor_flicker_tool` | Runs tones from the engine's generator through its spectrum frame by frame with every window, against the model of a window's step at the frame's ends; the generator's purity; unrecorded and recorded faults in the samples; sampling jitter (`notes/framework/framework_plan.md`, Section 63). Argument: an output folder for its CSV files |\n"),
]


def main():
    texts = {}
    for path, old, new in EDITS:
        p = ROOT / path
        if path not in texts:
            raw = p.read_bytes().decode("utf-8")
            if "\r\n" not in raw:
                sys.exit(f"{path}: expected CRLF line ends")
            texts[path] = raw
        crlf_old, crlf_new = old.replace("\n", "\r\n"), new.replace("\n", "\r\n")
        n = texts[path].count(crlf_old)
        if n != 1:
            sys.exit(f"{path}: anchor found {n} times: {old[:100]!r}")
        texts[path] = texts[path].replace(crlf_old, crlf_new)
    for path, text in texts.items():
        (ROOT / path).write_bytes(text.encode("utf-8"))
        print("edited", path)


if __name__ == "__main__":
    main()
