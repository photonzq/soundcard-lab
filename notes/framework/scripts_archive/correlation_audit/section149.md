## 149. The correlation of one noise on two inputs goes negative at some lags: the computation audited, and why

The user saw the correlation page's cross-correlation of one noise, sent to two channels, go negative at some lags, and
asked for an audit of the computation. The computation is right: the engine computes the estimators of Section 145
exactly, and the gateway and the page pass its values on unchanged (Section 149.1). The negative values are what the
correlation of a real noise holds. Its correlation is the noise's own autocorrelation; where that is 0, a finite
average scatters around it with either sign (Eq. 531); and a noise band-limited by the converters' anti-alias filters
has an autocorrelation that rings around its peak, its sign alternating from one lag to the next (Eq. 532, Table 351,
Figure 435; Section 149.2). Section 149.3 says how to read the page. Nothing was run on a device: the numbers come from
a model with the engine's definitions and a stand-in filter.

### 149.1 The computation, read from the record to the plotted value

Each step was read in the code and set beside the estimators' mathematics.

- **The records** (`engine/src/correlation.cpp`, `process_record`). Each record of $N$ frames has its mean removed; the
  circular estimator then multiplies it by the periodic Hann window $w_j=(1-\cos 2\pi j/N)/2$ (`window_fill_d` in
  `engine/src/spectrum.cpp`), and the linear estimator pads it with $N$ zeros, so that its transform has $M=2N$ points.
- **The products.** Each pair adds $\overline{X_a}X_b$ to its average, written out as
  $(a_r b_r+a_i b_i)+i(a_r b_i-a_i b_r)$, which is that product; an inverted pair adds its negative. The plain mean
  (`AVG_LINEAR`), the exponential mean and the latest record each weight a record's products and its energies alike.
- **Back to lags** (`corr_rows`). The inverse transform divides by $M$ (`fft_reald_inverse` in `engine/src/fft.cpp`),
  so its value at index $j$ is $\sum_n x_a[n]\,x_b[n+j]$, $j$ modulo $M$: a positive lag means that $b$ is later, as
  the header states.
- **The coefficient.** The plain form divides by $\sqrt{E_aE_b}$, the square root of the two signals' mean record
  energies, so that one signal on both reads exactly 1 at lag 0; the circular estimator then divides by the window's
  own circular autocorrelation over its value at lag 0, and the linear one by the $N-\lvert\tau\rvert$ products of its
  lag (Eq. 527).
- **The phase transform** divides each bin of the average by its magnitude, sets a bin below $10^{-12}$ of the largest
  to 0, transforms back and divides by nothing else.
- **An output signal's fraction of a frame.** The output's frame for input frame $n$ is $n-\Delta$, $\Delta$ the
  loop's delay in frames; the engine reads it from $n-\lfloor\Delta\rfloor$, which lies the fraction
  $\phi=\Delta-\lfloor\Delta\rfloor$ of a frame after it, and multiplies the transform's bin $k$ by
  $e^{-i2\pi k\phi/M}$, which delays the record by $\phi$: the sign it needs (`offset_frac` and `rot`).
- **The gateway and the page.** The gateway's automatic peak takes a pair's value of largest magnitude and an
  autocorrelation's largest value past its first zero crossing (`gateway/src/correlation.cpp`); the page draws each
  row's values as they are, signed, at the lags $(i-c)/f_s$, $c$ the row's lag 0 (`frontend/web/correlation.js`).
  Neither changes a value.

One bias was found, and it is small. The circular estimator divides by the window's circular autocorrelation, which
also counts the products that wrap around the record's end, while a broadband signal correlates nothing across that
wrap. At $\lvert\tau\rvert=N/4$, the end of its lags, the wrapped products are 1.13 % of the window's sum, so a
correlation there reads 1.13 % low; at the automatic peak's search limit, $0.7\,N/4$, they are 0.16 %. It scales a
value and never changes its sign.

### 149.2 Why the correlation of one noise goes negative

With the same noise $x$ on both inputs, the cross-correlation is the noise's own autocorrelation,
$\rho(\tau)=R(\tau)/R(0)$. Three things make it negative at some lags, and none of them is an error.

**The scatter of a finite average.** Where $R(\tau)=0$, as at every lag but 0 for white noise, the estimate is a sum of
products of independent samples and scatters around 0, half of the lags negative. For the linear estimator each lag
averages $N-\lvert\tau\rvert$ products in each of $K$ independent records, so its standard deviation is

$$
\sigma_\rho(\tau) = \frac{1}{\sqrt{K\,(N - \lvert\tau\rvert)}},
\tag{531}
$$

with $N$ the record's frames and $K$ the records averaged (an equivalent count when they overlap). For $N=8192$,
$K=32$ and $\tau=512$: $\sigma_\rho = 1/\sqrt{32\times(8192-512)} = 1/\sqrt{245760} = 0.0020$; over the lags 64 to
1023 it runs from $1/\sqrt{32\times8128}=0.0020$ to $1/\sqrt{32\times7169}=0.0021$, and the model below finds 0.0021
there for the linear estimator. The circular estimator's window gives the ends of each record less weight, which raises
the scatter, at lags small beside $N$, by the factor $\sqrt{N\sum_j w_j^4/(\sum_j w_j^2)^2}$; for the Hann window
$\sum_j w_j^2=3N/8$ and $\sum_j w_j^4=35N/128$, so the factor is $\sqrt{(35/128)/(3/8)^2}=\sqrt{35/18}=1.39$, and
$1.39\times0.0020=0.0028$, against the model's 0.0027. The page's value at such a lag is this scatter, and it falls as
$1/\sqrt{K}$ with more records. Removing each record's mean adds a bias at every lag but 0: two samples of white noise
with their record's mean $\bar{x}$ removed have $E[(x_n-\bar{x})(x_m-\bar{x})]=-\sigma^2/N$ for $n\neq m$, $\sigma^2$
the noise's variance, so $\rho$ reads low by $1/N=0.00012$ at $N=8192$, which is far smaller still. The model's means
over the lags 64 to 1023, $-0.00004$ to $-0.00006$, agree with it within their own uncertainty, about
$0.0021/\sqrt{960}=0.00007$.

**A noise band-limited by the converters.** An analogue loop passes the noise through the output's reconstruction
filter and the input's anti-alias filter, which cut it off near $0.45\,f_s$. A noise flat from 0 to a cut-off $f_c$ and
nothing above has the autocorrelation

$$
\rho(\tau) = \frac{\sin(2\pi f_c \tau)}{2\pi f_c \tau},
\tag{532}
$$

with $\tau$ in seconds. At the integer lags of frames and $f_c=0.454\,f_s$, the argument is
$2\pi\times0.454\times m$ for lag $m$ frames: at $m=1$, $\sin(2.8526)/2.8526=0.2850/2.8526=+0.0999$; at $m=2$,
$\sin(5.7051)/5.7051=-0.5464/5.7051=-0.0958$; at $m=3$, $\sin(8.5577)/8.5577=+0.7624/8.5577=+0.0891$. The stand-in
filter of Table 351, whose transition band is not a brick wall, gives $+0.1045$, $-0.0997$ and $+0.0921$ there; a real
converter's filter gives values of its own, in the same pattern. The sign alternates from frame to frame, since the
cut-off lies near half the rate, and the size falls as $1/(2\pi f_c\tau)$. This is a property of the noise that reached
the inputs, and the averaging converges to it rather than averaging it away. With the noise sent digitally, never
through a converter, it is absent.

**The phase transform.** It gives every bin the same weight, those above the cut-off included. There each input's own
noise rules, independent between the inputs, so those bins add phases at random: the peak falls below 1 and the lags
around it ring as the band's edges dictate. How much depends on the converter's stop band and noise floor, which were
not measured; with the stand-in below it is a peak of 0.990 and a ringing of about $\pm0.010$, a tenth of the plain
form's.

Two other causes would also make values negative and are not about the estimator: two paths that differ (another
cable, another filter), whose cross-correlation is that of the two paths' responses, and a path that inverts the
signal, whose peak is near $-1$ (the entry's Invert second sets it right).

*Table 351. The correlation of one noise on both signals, by the engine's definitions ($N=8192$, $K=32$ independent
records, 48 kHz): A white noise; B the same through a linear-phase low-pass at $0.454\,f_s$ (255 taps, Kaiser
$\beta=8$), a stand-in for the converters' filters; C noise B with each input's own noise added, independent, 100 dB
below, whose plain form equals B's to four places and is not repeated. Exact: the low-pass's own normalised
autocorrelation, which B converges to. Script: `scripts_archive/correlation_audit/corr_negative_model.py`.*

| Lag (frames) | A circular | A linear | B circular | B linear | C phase transform | B exact |
|---|---|---|---|---|---|---|
| 0 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0.9897 | 1.0000 |
| 1 | 0.0032 | 0.0016 | 0.1061 | 0.1044 | 0.0101 | 0.1045 |
| 2 | −0.0007 | −0.0020 | −0.0983 | −0.1003 | −0.0100 | −0.0997 |
| 3 | 0.0039 | 0.0019 | 0.0948 | 0.0924 | 0.0098 | 0.0921 |
| 4 | −0.0034 | −0.0033 | −0.0838 | −0.0843 | −0.0095 | −0.0820 |
| 5 | −0.0036 | −0.0004 | 0.0642 | 0.0684 | 0.0092 | 0.0700 |
| 6 | 0.0016 | 0.0013 | −0.0538 | −0.0544 | −0.0089 | −0.0567 |
| 7 | 0.0032 | 0.0021 | 0.0448 | 0.0447 | 0.0085 | 0.0429 |
| 8 | −0.0044 | −0.0008 | −0.0331 | −0.0295 | −0.0081 | −0.0291 |
| rms, lags 64 to 1023 | 0.0027 | 0.0021 | 0.0029 | 0.0022 | | |

![Figure 435](figures/framework_corr_negative_lags.png)

*Figure 435. The correlation of one noise on two signals near its peak, by the engine's definitions (Table 351): (a)
the low-passed noise B, its values alternating in sign around the peak as the filter's own autocorrelation does
(dashed), beside white noise A, which scatters about 0; (b) the whole peak, B by the plain form and C, with each
input's own noise, by the phase transform. Script: `scripts_archive/correlation_audit/corr_negative_model.py`.*

### 149.3 How to read negative values on the page

- **Within some ten frames of a sharp peak**, values that alternate in sign and fall off with the lag are the band
  limit of the noise that reached the inputs, about $\pm0.1$ next to the peak for converters cut off near $0.45\,f_s$
  (Eq. 532). They belong to the signal and stay as the average grows.
- **Farther out**, values within about three times $1/\sqrt{K(N-\lvert\tau\rvert)}$ of 0 are the average's scatter
  (Eq. 531); they shrink as $1/\sqrt{K}$ with more records, and the linear estimator's grow towards the ends of its
  lags, where fewer products enter each sum.
- **A value well outside both**, such as a negative peak or a dip that stays as the records grow, is a property of the
  paths: an inverted path, or two paths that differ.
