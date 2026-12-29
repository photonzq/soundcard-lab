# The spectrum {#sec:spectrum}

The main page's spectrum, its spectrogram, the 3D waterfall and the zoom window rest on one transform, and a level read
off any of them means something only when its scaling, its window and its averaging are known. This chapter derives what
each of them computes: the scaling of a bin to dBFS, the windows, the averages and the count of independent segments
behind them, the density view and band power, the linear level axis, the spectrogram's rows, the scope's trace between
its samples and its persistence, the zoom spectrum, and a background subtracted from the spectrum. The page's controls
are described in [@sec:main-page]; the distortion and noise figures that the gateway computes from the spectrum are
derived in [@sec:distortion].

## The transform and its scaling to dBFS {#sec:spectrum-scaling}

A level in dBFS is a statement about a sine: the program scales every bin so that a sine centred on it reads its own
peak amplitude, and a full-scale sine reads 0 dBFS. The live spectrum is Welch's method with the conventions of SciPy's
`scipy.signal.welch`: periodic windows, the mean of each segment removed before the window, segments of $N$ frames
advanced by a hop $h$, and the window, the transform and the averages computed in double precision, so that the
analysis adds a floor far below that of a 24-bit converter. The engine agrees with `scipy.signal.welch` to about
$10^{-10}$ of the largest value.

Each segment of samples $x_n$, with mean $\bar x$ and window $w_n$, is transformed as

$$
X_k = \sum_{n=0}^{N-1} w_n\,(x_n - \bar x)\,e^{-i 2\pi k n / N} ,
$$ {#eq:spec-dft}

and the one-sided power of bin $k$ is

$$
P_k = \frac{c_k\,\overline{\lvert X_k \rvert^2}}{\left(\sum_{n} w_n\right)^2} ,
\qquad c_k = \begin{cases} 2 , & 0 < k < N/2 , \\ 1 , & k = 0 \text{ and } k = N/2 , \end{cases}
$$ {#eq:spec-power}

where the bar is the average over segments of [@sec:spectrum-averaging]. This is the power spectrum of Heinzel,
Rüdiger and Schilling, with $S_1 = \sum_n w_n$ [@heinzel2002, Eqs. 19 and 23, pp. 12 and 15], except that the bins at
0 Hz and at half the rate are not doubled, as in SciPy. Bin $k$ lies at $k\,\Delta f$, with $\Delta f = f_s/N$, from
0 Hz to $f_s/2$, and its level is

$$
L_k = 10\log_{10}\left(2P_k\right)\ \mathrm{dBFS} .
$$ {#eq:spec-level}

For a sine of peak amplitude $A$ centred on bin $k_0$, $\lvert X_{k_0} \rvert = A\,S_1/2$, so that
$P_{k_0} = 2\,(A S_1/2)^2 / S_1^2 = A^2/2$ and $L_{k_0} = 10\log_{10} A^2 = 20\log_{10} A$: a full-scale sine ($A = 1$)
reads 0 dBFS, and a sine of $A = 0.1$ reads $-20$ dBFS. A sine between two bins reads lower by the window's scalloping
loss ([@sec:spectrum-window-table]). A bin with no power, $2P_k \le 10^{-30}$, reads $-300$ dBFS, so that the mapping
stays continuous there.

The main page's spectrum starts with 8192 points, the window HFT144D, an overlap of 50 % and no averaging (the latest
FFT frame). At 48 kHz the bins are $\Delta f = 48\,000/8192 = 5.859375$ Hz apart, and the hop of 4096 frames brings a
new segment every 85.3 ms.

### A tone on a bin centre {#sec:spectrum-coherent}

A tone leaks into its neighbours unless it makes a whole number of periods in the record. A record of $N$ frames sees a
tone without leakage when the tone lies on a bin centre,

$$
f_0 = \frac{k_0 f_s}{N} ,
$$ {#eq:spec-bin-centre}

with $k_0$ a whole number. The program's generator meets this exactly. Its tone is a 64-bit phase accumulator advanced
by $D = f_0\,2^{64}/f_s$ in each frame; with [@eq:spec-bin-centre], $D = k_0\,2^{64}/N$, a whole number whenever $N$ is
a power of two, so that the tone has exactly $k_0$ periods in every $N$ consecutive frames. The capture runs from the
same clock, so that any $N$ consecutive input frames hold exactly $k_0$ periods once the device has settled. The tone's
option **Lock to a spectrum bin** plays the centre of the main page's bin nearest the frequency asked for, the bin
$k = \mathrm{round}(f N / f_s)$ kept between 1 and $N/2 - 1$; the tone's position in bins is then whole, and the leakage
of [@eq:spec-end-step] is zero for every window.

The standard test frequency of 997 Hz [@schiffner2014, p. 21; @fadgi2016, p. 18] lies nearest bin $k_0 = 1361$ at
$f_s/N = 48\,000/65\,536$ Hz, a tone of 996.826 Hz; the same $k_0$ serves at 96 and 192 kHz with 131 072 and 262 144
points. A bin number with no factor in common with $N$, which for a power of two means an odd one, makes the tone pass
through all $N$ phases in a record and so exercise many converter codes [@ieee1241, §5.4.1, p. 29]. At 44.1 kHz and
65 536 points the nearest bin is 1482 (997.257 Hz), which is even, so that the samples repeat after $N/2$ frames;
asking for 996.584 Hz instead locks the tone to the odd bin 1481. Harmonic $j$ of such a tone lies on bin $j k_0$ while
that is below $N/2$, and otherwise on its alias, bin $\lvert j k_0 - pN\rvert$ for the nearest whole $p$.

### Noise in one bin {#sec:spectrum-noise-bin}

White noise of variance $V$ spreads its power evenly from 0 Hz to $f_s/2$, a one-sided density of $V/(f_s/2)$, and a
bin collects that density over the window's equivalent noise bandwidth, $\mathrm{NENBW}\,\Delta f$ ([@eq:spec-nenbw]):

$$
P_\mathrm{noise} = \frac{V}{f_s/2}\,\mathrm{NENBW}\,\frac{f_s}{N} = \frac{2V\,\mathrm{NENBW}}{N} ,
\qquad L_\mathrm{noise} = 10\log_{10}\frac{4V\,\mathrm{NENBW}}{N}\ \mathrm{dBFS} .
$$ {#eq:spec-noise-bin}

The floor of white noise therefore falls by 3 dB for every doubling of $N$ and moves with the window's noise bandwidth,
while a tone on a bin centre stays where it is. Sampling jitter of standard deviation $\sigma$ on a tone of amplitude
$A$ and frequency $f_0$ adds such noise, of variance

$$
V = \frac{A^2}{2}\,\left(2\pi f_0 \sigma\right)^2 .
$$ {#eq:spec-jitter}

For $A = 0.1$, $f_0 = 997$ Hz and $\sigma = 1$ ns, $V = 0.005 \times (6.264\times10^{-6})^2 = 1.962\times10^{-13}$, and
through the 7-term Blackman–Harris window (2.6319 bins) at 8192 points [@eq:spec-noise-bin] gives
$10\log_{10}(4 \times 1.962\times10^{-13} \times 2.6319 / 8192) = -156.0$ dBFS, the level the engine reads; jitter of
10 ns and 100 ns gives $-136.0$ and $-116.0$ dBFS.

## Windows {#sec:spectrum-windows}

The window decides how a tone between two bins reads, how far its skirt reaches across the spectrum, and how much noise
each bin collects. Every window the program offers is a periodic cosine sum,

$$
w_n = \sum_{k=0}^{K-1} (-1)^k a_k \cos\frac{2\pi k n}{N} , \qquad n = 0, \dots, N-1 , \quad a_k \ge 0
$$ {#eq:spec-cosine-sum}

[@heinzel2002, §C.7, Eqs. 84 and 85, p. 33, whose $c_k$ is $(-1)^k a_k$]. Its scale does not matter, since the
spectrum divides by $\left(\sum_n w_n\right)^2$ ([@eq:spec-power]) and the density by $\sum_n w_n^2$.

The equivalent noise bandwidth in bins is $\mathrm{NENBW} = N\sum_n w_n^2/\left(\sum_n w_n\right)^2$
[@heinzel2002, Eq. 21, p. 14], and in hertz it is $\mathrm{NENBW}\,\Delta f$ [@heinzel2002, Eq. 22, p. 14]. For a
cosine sum it is

$$
\mathrm{NENBW} = \frac{a_0^2 + \tfrac{1}{2}\sum_{k=1}^{K-1} a_k^2}{a_0^2} ,
$$ {#eq:spec-nenbw}

the same at every length $N > 2(K - 1)$; for HFT144D it gives 4.538605 bins, against the 4.5386 that Heinzel et al.
print [@heinzel2002, Eq. 179, p. 47]. In the limit of a long transform the window's response at $f$ bins from a tone is

$$
W(f) = \frac{\sin \pi f}{\pi} \sum_{k=0}^{K-1} c_k \frac{f}{f^2 - k^2} , \qquad c_k = (-1)^k \frac{a_k}{a_0} .
$$ {#eq:spec-window-response}

It vanishes at every whole $f \ge K$ and, for these windows, nowhere between 0 and $K$, so that the main lobe reaches
$K$ bins on either side of a tone: 5 bins for SciPy's flat top and 7 for the 7-term windows. The measurements of
[@sec:distortion] exclude that half width around each line.

### The windows offered {#sec:spectrum-window-table}

[@tbl:spec-windows] lists the windows with their figures. A tone on a bin centre reads its true level through every
window, since the spectrum divides by the window's sum: the window's coherent gain changes no reading. A tone half a
bin off a centre reads lower by the window's scalloping loss, $20\log_{10}\lvert W(0.5)/W(0)\rvert$ from
[@eq:spec-window-response]: $-3.922$ dB for the rectangular window, $-1.424$ dB for Hann and $-0.826$ dB for the
4-term Blackman–Harris window. The three flat tops HFT90D, HFT116D and HFT144D keep the largest deviation within half a
bin to 0.0039, 0.0028 and 0.0021 dB [@heinzel2002, Eqs. 173, 177 and 181, pp. 46 and 47], equiripple, high near 0.32
bins and low at half a bin; SciPy's flat top keeps it to 0.0098 dB. The 7-term Blackman–Harris window loses 0.485 dB at
half a bin and Albrecht's 0.48523 dB [@albrecht2001, Table 2], which is why neither is a flat top. The main page offers
all nine windows, HFT144D by default; the spectrogram offers all but the 7-term Blackman–Harris window, Hann by
default; the zoom window offers the spectrum's list, HFT144D by default.

| Code | Name on the page | NENBW (bins) | First zero (bins) | Highest sidelobe | End value $w(0)$; far fall-off | Source of the coefficients |
|---|---|---|---|---|---|---|
| 0 | Rectangular | 1 | 1 | $-13.3$ dB at 1.43 bins | 1; $f^{-1}$ | [@heinzel2002, §C.1, p. 30] |
| 1 | Hann | 1.5 | 2 | $-31.5$ dB at 2.36 bins | 0; $f^{-3}$ | [@heinzel2002, §C.4, p. 31] |
| 2 | Blackman-Harris 4 terms | 2.0043529 | 4 | $-92.0$ dB at 4.52 bins | $6.0\times10^{-5}$; $f^{-1}$ | [@heinzel2002, §C.6, p. 32] |
| 3 | Flat top SciPy | 3.7702464 | 5 | $-93.0$ dB at 18.5 bins | $-4.21051\times10^{-4}$; $f^{-1}$ | [@scipy_windows] |
| 4 | Blackman-Harris 7 terms | 2.6319050 | 7 | $-180.05$ dB at 7.29 bins | $5.91\times10^{-8}$ | [@kapitanov_bh7] |
| 5 | HFT90D | 3.8831672 | 5 | $-90.2$ dB at 5.58 bins | 0; $f^{-3}$ | [@heinzel2002, §D.3.3, p. 46] |
| 6 | HFT116D | 4.2186103 | 6 | $-116.8$ dB at 7.52 bins | 0; $f^{-3}$ | [@heinzel2002, §D.3.4, p. 47] |
| 7 | Flat top HFT144D (the default) | 4.5386048 | 7 | $-144.1$ dB at 7.07 bins | 0; $f^{-3}$ | [@heinzel2002, §D.3.5, p. 47] |
| 8 | Albrecht minimum sidelobe 7 terms | 2.6302513 | 7 | $-180.468$ dB at 11.48 bins | $6.33\times10^{-8}$ | [@albrecht2001, Table 1, p. 3084; @albrecht2012, p. 161] |

: The spectrum's windows: the equivalent noise bandwidth from [@eq:spec-nenbw], the first zero and the highest
sidelobe of the response, the value at the frame's ends ([@eq:spec-end-value]) with the rate at which the far
sidelobes fall, and the source of the coefficients. {#tbl:spec-windows}

The coefficients $a_k$ of [@eq:spec-cosine-sum], as the engine holds them, are these:

- Rectangular: 1.
- Hann: 0.5, 0.5.
- Blackman-Harris 4 terms: 0.35875, 0.48829, 0.14128, 0.01168.
- Flat top SciPy: 0.21557895, 0.41663158, 0.277263158, 0.083578947, 0.006947368.
- Blackman-Harris 7 terms: 0.27105140069342, 0.43329793923448, 0.21812299954311, 0.06592544638803,
  0.01081174209837, 0.00077658482522, 0.00001388721735.
- HFT90D: 1, 1.942604, 1.340318, 0.440811, 0.043097.
- HFT116D: 1, 1.9575375, 1.4780705, 0.6367431, 0.1228389, 0.0066288.
- Flat top HFT144D: 1, 1.96760033, 1.57983607, 0.81123644, 0.22583558, 0.02773848, 0.00090360.
- Albrecht minimum sidelobe 7 terms: 0.2712203605850388, 0.4334446123274422, 0.2180041228929303,
  0.06578534329560609, 0.01076186730534183, 0.0007700127105808265, 0.00001368088305992921.

The 7-term Blackman–Harris set (code 4) is a different window from Albrecht's (code 8): their coefficients differ
from the fourth decimal on, and their highest sidelobes lie at 7.29 and 11.48 bins. [@fig:spec-hft144d] shows the
default window's response as the engine computes it.

![HFT144D's response from the program's coefficients at $N = 8192$, with the levels the engine's spectrum gives for a
float32 tone (points) and the highest sidelobe and largest amplitude error that Heinzel et al. print (dashed). (a) The
response to 40 bins: the main lobe, the first zero at 7 bins and the nearly equiripple sidelobes near $-144$ dB.
(b) The amplitude error within half a
bin.](../framework/figures/framework_hft144d_check.png){#fig:spec-hft144d width=80%}

### Ends that step, and the skirt they leave {#sec:spectrum-end-step}

A cosine sum's value at the frame's ends,

$$
w(0) = \sum_{k=0}^{K-1} (-1)^k a_k ,
$$ {#eq:spec-end-value}

is zero for Hann, HFT90D, HFT116D and HFT144D, which meet the condition $1 + \sum_k c_k = 0$ of Heinzel et al.
[@heinzel2002, Eq. 161, p. 45], and small but not zero for the others: $-4.21051\times10^{-4}$ for SciPy's flat top,
$6.0\times10^{-5}$ for the 4-term Blackman–Harris window, $5.91\times10^{-8}$ for the 7-term one and $6.33\times10^{-8}$
for Albrecht's. Far from its main lobe a cosine-sum window then leaks as the rectangular window does, scaled by its end
value,

$$
L_w(m) \approx L_\mathrm{rect}(m) + 20\log_{10}\left\lvert \frac{w(0)}{a_0} \right\rvert ,
$$ {#eq:spec-far-leak}

which is $-54.19$ dB for SciPy's flat top. A tone between two bins makes a step across the frame's ends, and the step
leaks as

$$
L(m) \approx 20\log_{10}\frac{\lvert w(0)\rvert\,\lvert x(s) - x(s+N)\rvert}{a_0 N \sin(\pi m/N)} , \qquad
\lvert x(s) - x(s+N)\rvert = 2A\,\lvert\sin(\pi\kappa)\rvert\,\lvert\cos(\varphi_s + \pi\kappa)\rvert ,
$$ {#eq:spec-end-step}

with $\kappa = f_0 N/f_s$ the tone's position in bins, $\varphi_s$ its phase at the frame's first sample $s$, and $m$
the bin. The step is zero only for a tone on a bin centre. Otherwise it changes with the phase, which advances by
$2\pi f_0 h/f_s$ from one segment to the next, so that the skirt flickers from frame to frame; it falls 6 dB per octave
and, beside a tone, looks like the pedestal of phase noise. A window whose ends are zero also has zero slope there, and
its sidelobes fall as $f^{-3}$, 18 dB per octave [@heinzel2002, §D.3, p. 45].

Take 8192 points at 48 kHz, a hop of 4096, no averaging, and a 1000 Hz tone at $-20$ dBFS ($A = 0.1$) through SciPy's
flat top. The tone stands at $\kappa = 170.667$ bins, so that $\lvert\sin\pi\kappa\rvert = 0.866$. At 11 kHz, bin
$m = 1877.3$ with $\sin(\pi m/N) = 0.6593$, the largest step gives

$$
L = 20\log_{10}\frac{4.21051\times10^{-4} \times 2 \times 0.1 \times 0.866}{0.21557895 \times 8192 \times 0.6593}
= -144.06\ \mathrm{dBFS} .
$$

The phase advances by $85\tfrac{1}{3}$ cycles per hop, so that the band from 10 to 12 kHz reads $-144.06$, $-150.08$
and $-150.08$ dBFS in a cycle of three frames; the engine reads $-144.0$, $-149.0$ and $-151.0$ dBFS, the difference
of about 1 dB being the step in the window's slope, which [@eq:spec-end-step] leaves out. Averaging steadies the
flicker but keeps the skirt. [@fig:spec-flicker] shows three such frames beside one through HFT144D.

The test for a skirt follows from this. Switch the window to HFT144D or to the 7-term Blackman–Harris window: a skirt
that falls by tens of decibels was the window's, and one that stays is in the signal.

![Three successive FFT frames of a $-20$ dBFS 1000 Hz tone through SciPy's flat top, and one through HFT144D, without
averaging ($N = 8192$, $f_s = 48$ kHz, hop 4096). The flat top's skirt falls 6 dB per octave away from the tone and
moves by 7 dB between frames. HFT144D's highest sidelobe reads $-164.1$ dBFS, 144.1 dB below the tone, and its
sidelobes fall 18 dB per octave. The lines at the odd harmonics of 1 kHz, from $-178.8$ to $-194.1$ dBFS, are the
tone's own rounding to 32-bit floats, which the flat top's skirt
hid.](../framework/figures/framework_floor_flicker_spectra.png){#fig:spec-flicker width=80%}

## Averaging {#sec:spectrum-averaging}

One segment's bins scatter as much as their mean: the power of one segment in a bin of Gaussian noise is its mean times
$\chi^2_2/2$, an exponential distribution whose standard deviation equals its mean. Averaging steadies the bins, and
the count of independent segments in the average says by how much: the mean of $K$ independent segments has a standard
deviation of $1/\sqrt K$ of its mean.

The engine averages in four ways. The linear average is the mean of the segments since the last clear; with a count
$N_a > 0$ it stops at $N_a$ segments and holds. The exponential average is the mean while fewer than $N_a$ segments have
come, and then weighs each new segment by $1/N_a$. Peak hold keeps each bin's largest value since the last clear, and
the latest segment is shown alone when nothing is averaged. With the weights of the $m$-th segment,

$$
\bar x_m = \bar x_{m-1} + \frac{x_m - \bar x_{m-1}}{m} \quad (m \le N_a \text{ or linear}) , \qquad
\bar x_m = \bar x_{m-1} + \frac{x_m - \bar x_{m-1}}{N_a} \quad (m > N_a ,\ \text{exponential}) ,
$$ {#eq:spec-avg-weights}

the exponential average starts as the mean, which avoids a bias toward the zero it starts from. A held average keeps
forming segments on the hop grid but adds none, and its last result stays on the page.

The main page's Averaging list offers the linear average until stopped, over a count of FFT frames or over a duration;
the exponential average over a count of FFT frames or a time constant in seconds; peak hold; and none, the latest FFT
frame, which is the default. The count defaults to 100 FFT frames and the duration to 1 s. Three vector averages, over
a count, until stopped and exponential, are listed only while the spectrum is triggered with the scope
([@sec:spectrum-vector]).

### The equivalent count of an exponential average and of a duration

With the weight $\alpha = 1/N_a$ the exponential average of independent segments of variance $\sigma^2$ settles at the
variance

$$
\sigma_\infty^2 = \frac{\alpha}{2 - \alpha}\,\sigma^2 = \frac{\sigma^2}{2N_a - 1} ,
$$ {#eq:spec-exp-variance}

the variance of a linear mean of $2N_a - 1$ segments. A duration $T$ becomes a count through the hop $h$,

$$
N_a = \max\left(1,\ \left\lfloor \frac{T f_s - N}{h} \right\rfloor + 1\right) ,
$$ {#eq:spec-duration}

the number of segments whose samples lie within $T$ seconds of continuous data; for the linear average over a duration
and for the exponential average's time constant alike. At the defaults, 1 s gives
$\lfloor (48\,000 - 8192)/4096 \rfloor + 1 = 9 + 1 = 10$ segments.

### Overlap and the equivalent number of independent segments {#sec:spectrum-overlap}

Overlapping segments share samples, so that they are not independent and an average of them steadies the bins less
than their number suggests. Two segments $s$ samples apart correlate as

$$
\rho(s) = \left(\frac{L(s)}{L(0)}\right)^2 = \mathrm{OC}(s)^2 , \qquad L(s) = \sum_n w_n\,w_{n+s} ,
$$ {#eq:spec-overlap-rho}

with the sum over the samples where both lie in the frame and $\mathrm{OC}$ the overlap correlation
[@heinzel2002, Eq. 27, p. 19]. An average with weights $v$ of segments starting at samples $t$ then has the equivalent
count

$$
q = \sum_m \sum_l v_m v_l\, \rho(t_l - t_m) , \qquad m_\mathrm{eq} = \frac{1}{q} ,
$$ {#eq:spec-meq}

which for $m$ segments of equal weight on the hop grid is

$$
m_\mathrm{eq} = \frac{m}{1 + 2\sum_{j \ge 1} \left( 1 - j/m \right) \rho(j h)} .
$$ {#eq:spec-meq-equal}

The engine keeps $q$ as each segment enters with the weight $w$ of [@eq:spec-avg-weights],

$$
q' = (1 - w)^2\, q + w^2 + 2 w (1 - w) \sum_i v_i\, \rho(t - t_i) ,
$$ {#eq:spec-meq-update}

and reports $m_\mathrm{eq}$ with the spectrum; segments after a break, and the triggered frames of the vector average,
count as independent. For a periodic Hann window at 50 %, $\mathrm{OC}(N/2) = 1/6$ and $\rho = 1/36$, so that 19
segments count as $19/(1 + 1/19) = 18.05$. Per frame length of input the count is

$$
K_\mathrm{eff} = \frac{N/h}{1 + 2\sum_{m\ge1}\mathrm{OC}^2\left(1 - mh/N\right)} ,
\qquad \frac{\sigma_r}{\sigma_{50\,\%}} = \sqrt{\frac{K_\mathrm{eff}(50\,\%)}{K_\mathrm{eff}(r)}} ,
$$ {#eq:spec-keff}

and [@tbl:spec-overlap] gives it for HFT144D, the default window, at the overlaps the page offers.

| Overlap | Overlap correlation | $K_\mathrm{eff}$ per frame length | FFTs per frame length | Scatter against 50 % |
|---|---|---|---|---|
| None | 0.000 | 1.000 | 1 | 1.414 |
| 50 % (the default) | 0.001 | 2.000 | 2 | 1 |
| 75 % | $-0.049$ | 3.981 | 4 | 0.709 |
| 87.5 % | 0.465 | 5.556 | 8 | 0.600 |
| 93.75 % | 0.837 | 5.557 | 16 | 0.600 |
| 96.875 % | 0.957 | 5.557 | 32 | 0.600 |

: The independent segments per frame length of input through HFT144D, from [@eq:spec-keff], and the scatter of an
average over a given time against that at 50 % overlap. Beyond 87.5 % more segments add nothing. {#tbl:spec-overlap}

### The vector average of triggered frames {#sec:spectrum-vector}

With **Trigger with scope** the spectrum takes one FFT frame of $N$ samples for each scope trace, starting at the first
whole sample after the trigger, a fraction $d_j$ of a sample late. The vector averages rotate each frame back by that
fraction before averaging,

$$
\bar X_k = \frac{1}{m} \sum_{j=1}^{m} X_k^{(j)}\, e^{-i 2\pi k d_j / N} ,
$$ {#eq:spec-vector}

with the weights of [@eq:spec-avg-weights] for the exponential form, and show $\lvert \bar X_k \rvert^2$ in the
spectrum's scaling. By the shift theorem $\bar X_k$ is the transform of the time-averaged frame. With noise of power
$\sigma_X^2$ per bin and frame that is not locked to the trigger,

$$
\mathrm{E}\,\lvert\bar X_k\rvert^2 = \lvert S_k\rvert^2 + \frac{\sigma_X^2}{m} ,
$$ {#eq:spec-vector-noise}

so that its floor falls by $10\log_{10} m$ dB, 18.1 dB for 64 frames, while a power average only steadies the floor at
$\sigma_X^2$. Without the rotation, a tone at $f$ cycles per sample would be lowered on average by

$$
\int_{-1/2}^{1/2} e^{\,i 2\pi f u}\, du = \frac{\sin \pi f}{\pi f} ,
$$ {#eq:spec-vector-loss}

0.900 ($-0.91$ dB) at $f_s/4$ and $-3.1$ dB at $0.45 f_s$. Peak hold has no vector form, and a vector average needs
triggered frames: unticking **Trigger with scope** turns a vector mode into its power counterpart.

## Density units and band power {#sec:spectrum-density}

A tone's level does not depend on the bin width, but a noise floor's does ([@eq:spec-noise-bin]). The density view
divides the power by the window's noise bandwidth in hertz, $B_N = \mathrm{NENBW}\,\Delta f$
[@heinzel2002, Eqs. 21, 22 and 24, pp. 14 and 16], and takes a full-scale sine's power, 0.5 FS², in 1 Hz as 0 dB:

$$
L_\mathrm{d} = 10\log_{10}\frac{P_k / B_N}{0.5\ \mathrm{FS^2/Hz}} = L_k - 10\log_{10}\frac{B_N}{1\ \mathrm{Hz}} .
$$ {#eq:spec-density}

The value is the same in dBFS/Hz and in dBFS/√Hz [@heinzel2002, Eq. 25, p. 16]; relative to 1 FS²/Hz it would read
3.01 dB lower. At the defaults, $B_N = 4.5386 \times 5.859375 = 26.59$ Hz, so that every value moves by
$-10\log_{10} 26.59 = -14.25$ dB. Broadband noise then reads the same whatever the FFT length and the window, while a
tone reads lower by $10\log_{10} B_N$ and rises by 3 dB for each doubling of the FFT length. An octave or a
fractional octave band in the density view reads its mean density,

$$
L_\mathrm{band,d} = L_\mathrm{band} - 10\log_{10}\frac{f_\mathrm{hi} - f_\mathrm{lo}}{1\ \mathrm{Hz}} :
$$ {#eq:spec-band-density}

the third-octave band at 1 kHz runs from 891.25 to 1122.02 Hz, 230.77 Hz wide, and reads 23.63 dB below its band
power. With an input calibrated in volts, $K$ volts per full scale, the voltage noise density is

$$
e_n = K\,\frac{10^{L_\mathrm{d}/20}}{\sqrt{2}}\ \mathrm{V/\sqrt{Hz}} ;
$$ {#eq:spec-voltage-density}

for $K = 2$ V/FS and $L_\mathrm{d} = -138$ dBFS/√Hz, $e_n = 2 \times 1.259\times10^{-7}/\sqrt 2 = 178$ nV/√Hz.

The density view changes what the page draws, not what the engine and the gateway compute. The channels' rows and the
cross-spectrum row are shifted by [@eq:spec-density], the octave bands read their mean density, the spectrogram and its
slices take the shift of their own window and bin width, and the cursors and the peak list read the shifted values.
The measurements, the band power box and the peak finding stay in power, and the measurements' noise density is always
in dBFS/√Hz. Save CSV writes the shifted values only when the density view is on.

### Band power {#sec:spectrum-band-power}

A sine's power spreads over the bins around it as $P\lvert W(k - k_0)\rvert^2/\lvert W(0)\rvert^2$, and by Parseval's
theorem these shares sum to the window's noise bandwidth in bins,
$\sum_k \lvert W(k - k_0)\rvert^2 / \lvert W(0)\rvert^2 = N\sum_n w_n^2/\left(\sum_n w_n\right)^2 = \mathrm{NENBW}$.
Noise spreads the same way. The power in the band from
$f_1$ to $f_2$ is therefore

$$
L_\mathrm{band} = 10 \log_{10}\left( \frac{1}{\mathrm{NENBW}} \sum_{f_1 \le k\,\Delta f \le f_2} 10^{L_k/10} \right)
\ \mathrm{dBFS} ,
$$ {#eq:spec-band-power}

over the bins whose centres lie in the band, and its rms value is

$$
x_\mathrm{rms} = \frac{10^{L_\mathrm{band}/20}}{\sqrt 2}\ \mathrm{FS}
$$ {#eq:spec-band-rms}

times the channel's volts or pascals per full scale. Five bins at $-10$ dBFS between 900 Hz and 1.1 kHz through SciPy's
flat top give $10\log_{10}(5 \times 0.1 / 3.7703) = -8.774$ dBFS. A tone within a few bins of an edge counts only in
part, and the cross-spectrum row is not counted. The octave bands follow the base-ten octave ratio $G = 10^{0.3}$ of
IEC 61260-1, with band edges at $f_c G^{\pm 1/(2b)}$ for bands of $1/b$ octave; unlike the band power box, they weigh
the bins at their edges by the part of each bin inside the band.

### Clipped frames left out {#sec:spectrum-clipped}

One clipped segment that adds the power $P_c$ above a floor $P_0$ raises an average of $m$ segments by

$$
\Delta L = 10 \log_{10}\left(1 + \frac{P_c}{m P_0}\right)\ \mathrm{dB} ,
$$ {#eq:spec-clip-rise}

40.0 dB for $P_c/P_0 = 10^6$ and $m = 100$: a single clipped segment spoils a long average. With **Skip clipped frames**
on, the engine tests each segment as it completes, before the window and the removal of its mean, and leaves it out when

$$
\max_{c,\,n} \lvert x_c[n] \rvert \ge 0.999\ \mathrm{FS}
$$ {#eq:spec-clip-test}

on any channel of the stream; 0.999 FS is $-0.0087$ dBFS, and a sample that is not a number counts as clipped. The
segments left out keep their places on the hop grid, the Averaging box shows how many were left out, and switching the
test on or off starts the average again.

## The linear level axis {#sec:spectrum-linear}

The dB axis spans 160 dB; a linear axis shows only the top few tens of decibels, which is what makes it useful for
comparing tones by eye and useless for distortion and noise. On a linear amplitude axis a bin at level $L$ is drawn at
the amplitude $A$, and on a power axis at the power $P$,

$$
A = A_\mathrm{ref}\,10^{L/20} , \qquad P = A^2 = A_\mathrm{ref}^2\,10^{L/10} ,
$$ {#eq:spec-linear}

at the fraction $y = (A - A_\mathrm{b})/(A_\mathrm{t} - A_\mathrm{b})$ of the plot's height between the bottom
$A_\mathrm{b}$ and the top $A_\mathrm{t}$. With the bottom at zero and the plot $H$ pixels high, a level is one pixel
high at

$$
L_1 = L_\mathrm{t} - 20\log_{10} H \quad \text{(amplitude)} , \qquad L_1 = L_\mathrm{t} - 10\log_{10} H \quad
\text{(power)} ,
$$ {#eq:spec-linear-pixel}

so that a plot 300 pixels high shows the top 49.54 dB on the amplitude axis and the top 24.77 dB on the power axis.
[@fig:spec-linear] shows one spectrum on the three axes.

The program's linear axis is the amplitude in rms,

$$
A_\mathrm{rms} = \sqrt{P_k} = \sqrt{\frac{10^{L_k/10}}{2}} = \frac{10^{L_k/20}}{\sqrt{2}}\ \mathrm{FS} ,
$$ {#eq:spec-linear-rms}

so that $A_\mathrm{ref}$ is $1/\sqrt 2$ FS for dBFS, 1 V for dBV, $\sqrt{0.6}$ V for dBu and 20 µPa for dB SPL, per
√Hz in the density view: a full-scale sine reads 0.7071 FS rms, and a floor at $-140$ dBFS/√Hz reads
$7.07\times10^{-8}$ FS/√Hz. Top is Auto or one of 28 steps of 1, 2 and 5 from the channel's full-scale amplitude down to
$10^{-9}$ of it; Auto takes the step at or above the largest amplitude drawn and keeps it while the values stay under
it and fill at least a third of it. The cross-spectrum row is drawn signed, as $\mathrm{sgn}(x)\sqrt{\lvert x\rvert/2}$
FS rms of its real part $x$, on an axis from $-$Top to $+$Top.

On the spectrogram's dB scale a level takes the colour $j = \mathrm{round}\left(255\,(L - L_\mathrm{b})/(L_\mathrm{t} -
L_\mathrm{b})\right)$ of 256, clipped to 0 to 255; on its linear scale

$$
j = \mathrm{round}\left(255\,\frac{A}{A_\mathrm{t}}\right) ,
$$ {#eq:spec-linear-colour}

which is the bottom colour for every level more than 54.15 dB below Top. While the axis is linear, the measurements
show a ratio $R$ in dB of a part to its whole (harmonics, the J-test's lines, crosstalk) as $r = 100 \cdot 10^{R/20}$ %,
so that $-100$ dBc reads 0.001 %, and a signal-to-noise ratio as $q = 10^{R/20}$, so that 100 dB reads $1.00\times10^5$.
The measurements' own Save CSV stays in dB.

![One made-up spectrum (a tone at $-6$ dBFS, sidebands at $-32$ dBFS 100 Hz away, harmonics at $-70$ and $-90$ dBFS,
a white floor near $-147$ dBFS per bin; Hann window, 8192 points at 48 kHz) on the dB axis, as amplitude and as power
over Top's, Top at 0 dBFS. The tone reads 0.47 rather than 0.5 because it lies between two bins, which is the Hann
window's scalloping.](../framework/figures/framework_spec_linear_compare.png){#fig:spec-linear width=80%}

## The spectrogram and the 3D waterfall {#sec:spectrum-spectrogram}

The spectrogram's rows are made by the gateway, not the engine, with the spectrum's scaling. For each segment the mean
is removed, the window applied and the transform taken; the power of bin $k$ is $p_k = \lvert X_k\rvert^2/S_1^2$,
doubled for $0 < k < N/2$; and the level is $L = 10\log_{10}\left(\max(p, 0.5\times10^{-30})/0.5\right)$ dBFS, which is
[@eq:spec-level] with the floor at $-300$ dBFS. The overlaps offered are 0, 50, 75 and 87.5 %, and the hop is
$h = N(1 - o)$ rounded.

With $S$ segments a second and a limit of $L_r$ rows a second (100, 50, 25, 10 or 5; 100 by default), the gateway
combines

$$
k = \left\lceil \frac{S}{L_r} \right\rceil , \quad \text{at least } 1 ,
$$ {#eq:spec-sgram-combine}

segments into a row, either as their power mean or as each bin's largest, so that the rows come at $S/k$ a second,
between $L_r/2$ and $L_r$ whenever $S > L_r$, and a row covers $k\,h/f_s$ seconds. At the defaults (48 kHz, 2048
points, Hann, 75 %), $S = 48\,000/(2048 \times 0.25) = 93.75$ a second, $k = 1$ and a row comes every 10.67 ms; at a
limit of 25 rows a second, $k = 4$ and a row covers 42.7 ms. The power mean reads an event that fills one transform of
the $k$ by $10\log_{10} k$ dB low (6.0 dB at $k = 4$), while the floor's scatter falls as $1/\sqrt k$; the peak keeps
such an event's level and raises the floor's reading instead. The bin of the default spectrogram is
$48\,000/2048 = 23.4375$ Hz and its noise bandwidth $1.5 \times 23.4375 = 35.16$ Hz.

Each level travels to the page and is kept there as a 16-bit whole number of hundredths of a decibel, rounded to the
nearest: $-300$ to $+3$ dBFS become $-30\,000$ to $300$, and a level that is not a number, or lies below the range,
becomes $-32\,768$. The rounding is at most 0.005 dB, against a colour step of

$$
\Delta c = \frac{L_\mathrm{top} - L_\mathrm{bottom}}{255} ,
$$ {#eq:spec-colour-step}

0.549 dB at the default range of $-140$ to 0 dBFS and 0.0784 dB at the narrowest range of 20 dB; it changes no colour
that a 32-bit level would give. The page keeps up to 4096 rows.

The 3D waterfall draws the spectrogram's rows as a stack of spectra, the newest slice at the back (top right) and each
older one a step $(-\Delta x, \Delta y)$ further toward the front (bottom left). In the oblique view slice $k$ draws
point $j$ at

$$
x_{k,j} = x_j - k\,\Delta x , \qquad y_{k,j} = y_0 + k\,\Delta y - \eta H\,s(v_{k,j}) ,
\qquad s(v) = \min\left(1, \max\left(0, \frac{v - v_\mathrm{b}}{v_\mathrm{t} - v_\mathrm{b}}\right)\right) ,
$$ {#eq:spec-waterfall}

with $\eta$ the share of the height $H$ that one slice takes and $v_\mathrm{b}$, $v_\mathrm{t}$ the bottom and top of
the level range. The steps follow from the number of slices $N_s$ and the angle $\varphi$: $\Delta y = \max\left(1,
\lfloor (H - h_s)/(N_s - 1) \rfloor\right)$ with $h_s = \mathrm{round}(\eta H)$, and $\Delta x = \mathrm{round}(\Delta
y \tan\varphi)$, held to at most $W/(2(N_s - 1))$ of the width $W$. The window opens with 60 slices, one for every row,
at 45° with slices 55 % of the height, in the oblique view; with WebGL2 it also offers a perspective view.
[@fig:spec-waterfall] shows the oblique geometry.

![The geometry of [@eq:spec-waterfall]: 24 slices, the newest at the back (top right) and each older one a step
$(-\Delta x, \Delta y)$ further toward the front (bottom left); a slice takes the height $\eta H$. The slices are
made up, three decaying resonances over a falling floor, drawn back to front so that each covers what lies behind
it.](../framework/figures/framework_waterfall_geometry.png){#fig:spec-waterfall width=70%}

## The scope's trace between the samples, and its persistence {#sec:spectrum-scope}

A straight line between two samples is not the signal between them. Near half the sample rate it can miss a peak by
most of its height, and at long spans the samples' extremes beat against the pixels, which shows as moiré. For a tone at
$f_s/m$ the largest of the samples in a period reaches at least

$$
\max_k \cos\left(\varphi + \frac{2\pi k}{m}\right) \ge \cos\frac{\pi}{m}
$$ {#eq:spec-scope-beat}

of the peak, $-6.02$ dB at $f_s/3$ and $-3.01$ dB at $f_s/4$, whatever the phase $\varphi$; and points $1/L$ frame apart
miss a peak by at most

$$
U_L(f) = 20 \log_{10} \cos\frac{\pi f}{L f_s}\ \mathrm{dB} ,
$$ {#eq:spec-scope-underread}

[@itu_bs1770, p. 19], $-0.554$ dB at $L = 4$ and $0.45 f_s$. The scope therefore draws, by default, the band-limited
signal between the samples. The ideal reconstruction is

$$
y(t) = \sum_{k=-H+1}^{H} x\bigl[\lfloor t \rfloor + k\bigr]\, h(k - \mu) , \quad \mu = t - \lfloor t \rfloor ,
\qquad h(u) = \frac{\sin \pi u}{\pi u} \cdot \frac{I_0\left(\beta\sqrt{1 - (u/H)^2}\right)}{I_0(\beta)} ,
$$ {#eq:spec-scope-sinc}

a sinc shaped by a Kaiser window of half width $H$ and shape $\beta$, with $I_0$ the modified Bessel function of order
zero. The page reaches eight points between two samples in three half-band steps, each a Kaiser-windowed sinc of 32, 8
and 6 taps ($H = 16$, 4 and 3; $\beta = 5$, 7 and 7.25; each scaled to unit gain at 0 Hz), and joins the points by a
Catmull-Rom cubic. Together they stay within about $6.5\times10^{-3}$ of the amplitude, 0.057 dB, up to $0.45 f_s$. The
engine sends 20 frames beyond each end of the span, so that the curve is complete at the plot's edges. The curve is
drawn in the default Draw mode, Auto, whenever the page receives the span's samples (up to two frames a pixel); longer
spans, the persistence and the measurements use the raw samples. [@fig:spec-scope-sinc] shows a tone near a third of the
rate drawn both ways.

![A 15.37 kHz tone of 0.8 FS over 0.5 ms at 48 kHz, 24 samples on a plot 1200 pixels wide: the samples (dots), straight
lines between them, the windowed sinc of [@eq:spec-scope-sinc] with 32 taps, and the tone itself, which the
reconstruction covers to within $1.7\times10^{-4}$
FS.](../framework/figures/framework_scopeint_short.png){#fig:spec-scope-sinc width=80%}

The scope's persistence overlays successive traces. While it is on, the scope takes every trigger whose trace does not
overlap the one before; for a trigger every $P$ frames and a span of $S$ frames that is

$$
R = \frac{f_s}{P\,\lceil S/P \rceil}
$$ {#eq:spec-persist-rate}

traces a second, 500 a second for a 1 kHz trigger at 48 kHz ($P = 48$) and a span of 96 frames, and 333 a second for a
span of 120 frames. Each hit of a pixel weighs $w = e^{\lambda(u - u_0)}$ with $\lambda = \ln 255/L$, so that a hit $L$
traces or seconds older weighs 1/255 of a new one, and a pixel holding the share $h/h_\mathrm{max}$ of the largest
weight is drawn with the brightness

$$
b = \mathrm{round}\left(255 \sqrt{\frac{h}{h_\mathrm{max}}}\right) ,
$$ {#eq:spec-persist-brightness}

so that a pixel that 1 % of the traces cross reads 26 of 255. With a length in seconds the picture also fades between
traces, and it is dark after $\ln(4 \cdot 255^2)/\lambda = 2.25\,L$, 4.5 s for a length of 2 s. The lengths offered are
8, 32 and 128 traces, 0.5, 2 and 10 s, and infinite; a hit counts once per trace or for every sample in the pixel.

## The zoom spectrum {#sec:spectrum-zoom}

A finer spacing of lines needs a longer record, $1/\Delta f$ seconds for a spacing $\Delta f$, whatever the method; the
zoom spectrum only spends no work on the frequencies outside its span. It shifts a chosen centre frequency $f_z$ to
0 Hz, filters away what lies outside a span around it, keeps one sample in $D = 2^m$, and transforms $N$ of the
complex samples that remain. The shift is the IQ product of one of the lock-in's demodulators ([@sec:lockin-demod]),
taken before its filters,

$$
z[n] = \sqrt{2}\;x[n]\;e^{-i\,(h\,\varphi[n] - \varphi_0')} ,
$$ {#eq:spec-zoom-tap}

with $\varphi[n]$ the reference's phase, $h$ the harmonic and $\varphi_0'$ the demodulator's phase offset. The output
rate, the span, the spacing of the lines and the record are

$$
f_\mathrm{out} = \frac{f_s}{2^m} , \qquad S = \frac{25}{32}\,f_\mathrm{out} , \qquad
\Delta f = \frac{f_\mathrm{out}}{N} , \qquad T = \frac{N}{f_\mathrm{out}} :
$$ {#eq:spec-zoom-span}

at $m = 10$ and $N = 2048$ lines at 48 kHz, $f_\mathrm{out} = 46.875$ Hz, $S = 36.62$ Hz, $\Delta f = 22.9$ mHz and
$T = 43.7$ s. [@tbl:spec-zoom] gives the spans for 1600 lines.

Each of the $m$ steps of decimation is an equiripple half-band filter,

$$
H(z) = \tfrac{1}{2}\left(z^{-(2K-1)} + G(z^2)\right) ,
$$ {#eq:spec-zoom-halfband}

of length $4K - 1$, whose taps at even, nonzero distances from the centre are zero and whose centre tap is 1/2. The
filters are designed so that every alias that folds into the span lies at least 160 dB down, and the chain delays the
samples by

$$
\tau = \sum_{j=0}^{m-1} \frac{L_j - 1}{2}\,2^j
$$ {#eq:spec-zoom-delay}

input frames, with $L_j$ the length of step $j$, and settles after $2\tau$; at $m = 10$ the delay is 29.1 output periods
(0.62 s) and the settling 1.24 s. A span read without the converter's own roll-off lies within its flat band,

$$
\frac{S}{2} < f_z < f_\mathrm{flat} - \frac{S}{2} ,
$$ {#eq:spec-zoom-band}

with $f_\mathrm{flat} = 0.47 f_s$ for the decimation filter of the CS5381, for example [@cirrus_cs5381, p. 7]. The $n$
samples of a record are windowed and padded to $N$,

$$
Z_k = \sum_{i=0}^{n-1} w_i^{(n)}\, z_i\, e^{-i 2\pi k i/N} , \qquad
P_k = \frac{\lvert Z_k\rvert^2}{\left(\sum_i w_i^{(n)}\right)^2} , \qquad
G_k = \frac{\lvert Z_k\rvert^2}{f_\mathrm{out} \sum_i \left(w_i^{(n)}\right)^2} ,
$$ {#eq:spec-zoom-transform}

so that every partial record is already right in level and resolves $\mathrm{NENBW}\,f_\mathrm{out}/n$; the levels are
$10\log_{10}(2P_k)$ dBFS, and a full-scale sine on a line reads 0 dBFS. The window shows the lines $k = -(L-1)/2$ to
$(L-1)/2$ with $L = 25N/32 + 1$, per line, as a density, relative to the trace's centre line, or both. A component
outside the span that the chain leaves $R$ dB down shows above a line's floor $L_\mathrm{line}$ unless its level is
$L_c \le L_\mathrm{line} + R$.

| $m$ | Output rate (Hz) | Span (Hz) | Spacing | Record |
|---|---|---|---|---|
| 2 | 12 000 | 9375 | 5.86 Hz | 0.171 s |
| 4 | 3000 | 2344 | 1.46 Hz | 0.683 s |
| 6 | 750 | 585.9 | 0.366 Hz | 2.73 s |
| 8 | 187.5 | 146.5 | 91.6 mHz | 10.9 s |
| 10 | 46.88 | 36.62 | 22.9 mHz | 43.7 s |
| 12 | 11.72 | 9.155 | 5.72 mHz | 2.91 min |
| 14 | 2.930 | 2.289 | 1.43 mHz | 11.7 min |
| 16 | 0.7324 | 0.5722 | 0.358 mHz | 46.6 min |
| 18 | 0.1831 | 0.1431 | 89.4 µHz | 3.11 h |
| 20 | 0.04578 | 0.03576 | 22.4 µHz | 12.4 h |

: The zoom spectrum's output rate, span, line spacing and record for $N = 2048$ (1601 lines shown) at 48 kHz, from
[@eq:spec-zoom-span]. At 96 and 192 kHz the rates and spans double or quadruple and the records halve or
quarter. {#tbl:spec-zoom}

The decimation $m$ runs from 1 to 20 and the lines $N$ from 128 to 16 384. The window updates 10 times a second while
the lines lie more than 1 Hz apart and 3 times a second otherwise, by default, and from 0.1 to 30 times a second as set.
It averages completed records only, as rms, over a count or until cleared; a sample at or above 0.999 FS marks the
records it reaches as clipped.

## A background subtracted {#sec:spectrum-background}

Steady lines and the mean floor of a setup can be measured once and subtracted, so that what changes stands out. The
page measures the background as the mean or the median of the frames or rows that arrive over a set length, and draws
each new frame or row with it subtracted in power:

$$
\hat S_k = \hat P_k - \hat B_k , \qquad L_k = 10\log_{10}\hat S_k \quad \text{where } \hat S_k > 0 ,
$$ {#eq:spec-bg}

with the floor, $-300$ dBFS, where $\hat S_k$ is not positive. A subtraction removes the background's mean, not its
scatter. With the frame an average of $K$ equivalent segments and the background one of $K_b$, independent of each
other, the residue in a bin of background alone scatters about zero with a standard deviation of

$$
\frac{\sigma_k}{B_k} = \sqrt{\frac{1}{K} + \frac{1}{K_b}} , \qquad
10\log_{10}\frac{\sigma_k}{B_k} = 5\log_{10}\left(\frac{1}{K} + \frac{1}{K_b}\right)
$$ {#eq:spec-bg-scatter}

of the background, so that about half such bins go to the floor. The page takes frames until the time since the first
reaches the set length, so that 1 s of background holds about 13 frames of the default spectrum, which come every
85.3 ms. Measured on the latest FFT frame, these are independent segments, $K_b = 13$; with the latest frame alone
against it ($K = 1$), [@eq:spec-bg-scatter] gives $5\log_{10}(1 + 1/13) = +0.16$ dB, so that the subtraction turns the
floor into speckle rather than lowering it. A linear average over 10 s ($K = 116$, from [@eq:spec-duration]) against
10 s of background ($K_b = 119$) gives $5\log_{10}(1/116 + 1/119) = -8.8$ dB. [@tbl:spec-bg] gives other cases. The
background keeps its FFT settings but not the averaging, so that it can be measured on the latest FFT frame and used
under an average: frames of a running average share their segments, and a background measured from them holds fewer
independent segments than frames. A steady
line is removed down to its drift: a drift of 0.1 dB leaves $10\log_{10}(10^{0.01} - 1) = -16.3$ dB of the line. A
residue a thousandth of the background reads 30 dB below it, which is why the plot's Bottom goes to the background's
level: to the level below which 5 % of the background's bins over the frequencies shown lie.

| Plot | Live average ($K$) | Background of 1 s | Background of 10 s | Background of 60 s |
|---|---|---|---|---|
| Spectrum | Latest segment (1) | +0.2 dB | +0.0 dB | +0.0 dB |
| Spectrum | 1 s linear (10) | $-3.8$ dB | $-4.8$ dB | $-5.0$ dB |
| Spectrum | 10 s linear (116) | $-5.3$ dB | $-8.8$ dB | $-10.0$ dB |
| Spectrogram | A row (1) | +0.0 dB | +0.0 dB | +0.0 dB |

: The scatter of the residue in a bin of background alone, relative to the background, from [@eq:spec-bg-scatter] at
the default settings: a background measured on the latest FFT frame (13, 119 and 705 independent frames), and on the
spectrogram's rows (94, 938 and 5625 rows at 75 % overlap, equivalent to 49, 488 and 2923 independent
ones). {#tbl:spec-bg}

The median needs a correction that the mean does not. One segment's power in a bin of noise has its median at
$\ln 2 = 0.693$ of its mean ($-1.59$ dB), and a frame of $K_f$ equivalent segments has its median at 0.839 of the mean
for $K_f = 2$, 0.918 for 4 and 0.970 for 11. The page divides the median by $\ln 2$ for $K_f \le 1$ and otherwise by
Wilson and Hilferty's

$$
\frac{\mathrm{median}}{\mathrm{mean}} \approx \left(1 - \frac{1}{9K_f}\right)^3
$$ {#eq:spec-bg-median}

[@wilson1931], within 0.4 % from $K_f = 2$ on, so that noise is removed on average as by the mean. A steady line well
above the noise hardly scatters, so that its median is its mean, and the correction then takes it as up to
$1/\ln 2 = 1.44$ times its power: its bin goes to the floor, and a signal at that frequency loses up to 0.44 of the
line's power. $K_f$ is 1 for the latest segment and for a vector average, the spectrum's equivalent count for a linear
or an exponential average, and for a spectrogram row the number of segments the row combines; the cross-spectrum row and
peak-held frames are not corrected. The median keeps at most 256 frames.

The spectrogram is subtracted on its codes of hundredths of a decibel. With $q$ and $q_b$ the codes of the level and of
the background and $d = q - q_b$, the level less the background is

$$
q + 1000\log_{10}\left(1 - 10^{-d/1000}\right) ,
$$ {#eq:spec-bg-codes}

which a table of every $d$ gives, exact to one code where the level stands 3 dB or more above the background. The 3D
window follows the spectrogram's switch; it subtracts on the same codes, so that its floor is $-327.68$ dB. The
subtraction applies to the main page's spectrum and spectrogram as drawn, with their cursors, octave bands, band power
and pictures; Save CSV, the Measurements panel and the zoom window keep the raw levels. [@fig:spec-bg] shows how the
pieces fit.

![A background subtracted from the main page's spectrum and spectrogram. The gateway's frames and rows go on as before.
On a press, or when the switch is turned on without a background, the page averages them for the set length into a
background for each bin and row, held with the FFT settings it was measured with. Each frame or row is then drawn with
the background's power subtracted, the floor where nothing positive is left, and the plot's Bottom at the background's
bottom level. The 3D window follows the spectrogram; Save CSV, the Measurements panel and the zoom window keep the
raw levels.](../framework/figures/framework_bg_subtract.png){#fig:spec-bg width=80%}
