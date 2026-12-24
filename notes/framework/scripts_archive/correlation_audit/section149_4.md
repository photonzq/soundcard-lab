### 149.4 Noise with its power at low frequencies: the generator's pink noise and each record's own mean

Sections 149.2 and 149.3 hold for white noise and for any noise whose correlation dies out within a few frames. The
generator's pink noise does not: most of its power lies at low frequencies, and its correlation stays well above 0 for
longer than any record the page uses. Its estimate still goes negative, over a broad region of larger lags, because
the engine removes each record's own mean. This is a property of every estimate from records of finite length with
their means removed, and it holds exactly (Eq. 533).

**The pink noise's own correlation.** The generator's pink noise (`gen_add_pink` in `engine/src/generator.h`; the
Voss-McCartney comment in `generator.cpp`, line 674) adds 16 rows and a white one, each uniform with rms 1; row $k$
holds its value for $2^{k+1}$ frames. Averaged over where a record starts, row $k$ has the triangular autocorrelation
$\max(0,\,1-\lvert m\rvert/2^{k+1})$ at a lag of $m$ frames, so the noise has
$R(m)=\delta_{m0}+\sum_{k=0}^{15}\max(0,\,1-\lvert m\rvert/2^{k+1})$, with $R(0)=17$. At $m=2048$ only the rows
$k=11$ to 15 still count: $0.5+0.75+0.875+0.9375+0.96875=4.031$, and $4.031/17=0.237$ (0.239 through the stand-in
low-pass of Section 149.2, which takes part of the white row's power away and none of the slow rows'). Over the lags of
any record up to $2^{16}$ frames the noise's own coefficient stays positive: at least 0.126 out to $N=8192$.

**What each record's own mean does.** The linear estimator's sum at lag $\tau$ is
$r(\tau)=\sum_n y_n\,y_{n+\tau}$, with $y_n=x_n-\bar{x}$ and $\bar{x}$ the record's mean. Summed over every lag, these
sums give the square of the record's sum, $\sum_{\tau=-(N-1)}^{N-1} r(\tau)=\left(\sum_n y_n\right)^2=0$. The page's
coefficient is $\hat\rho(\tau)=N\,r(\tau)/\big((N-\lvert\tau\rvert)\,r(0)\big)$ (Eq. 527), so

$$
\sum_{\tau=-(N-1)}^{N-1}\left(1-\frac{\lvert\tau\rvert}{N}\right)\hat\rho(\tau)=0,
\tag{533}
$$

with $N$ the record's frames and $\tau$ the lag in frames. It holds for every record, not only on average (the model
below finds 0 to double precision for one record of the pink noise), and for every average of the page, which weights
a record's sums and its energy alike. Whatever positive area the estimate holds around its peak is therefore matched by
negative values among its other lags. For white noise the peak is one lag wide, and the matching negative values are
the $-1/N$ at every lag of Section 149.2; for pink noise the positive area spans hundreds of frames, and the negative
values form a broad region of a few hundredths to a tenth. The circular estimator obeys the same balance inexactly:
over all its $N$ lags $\sum_j \mathrm{wcorr}(j)\,\hat\rho(j)=\left(\sum_n w_n y_n\right)^2/\sum_n w_n^2y_n^2$, which is
small and positive, since the window comes after the mean is removed, and the page shows only the lags up to $N/4$.

**The expected estimate.** With $x_n$ stationary of autocorrelation $R$, the mean-removed samples have

$$
E[y_n y_m]=R(m-n)-a_n-a_m+c,\qquad a_n=\frac{1}{N}\sum_{k=0}^{N-1}R(n-k),\qquad c=\frac{1}{N}\sum_{n=0}^{N-1}a_n,
\tag{534}
$$

since $E[x_n\bar{x}]=a_n$ and $E[\bar{x}^2]=c$. Summing Eq. 534 with the estimators' weights gives each estimate's
expectation over many records: for the linear one $\sum_{n<N-\tau}E[y_ny_{n+\tau}]/(N-\tau)$ over $\sum_nE[y_n^2]/N$;
for the circular one $\sum_n w_nw_mE[y_ny_m]$, with $m=n+j$ modulo $N$, over $\sum_n w_n^2E[y_n^2]$ and divided by the
window's own correlation. Table 352 gives them for the pink noise beside one run of 32 records of the simulated
generator, and Figure 436 draws them.

- **Below the noise's own correlation at every lag.** The expected estimates lie below the noise's own coefficient at
  every lag from 1 on: 0.854 against 0.895 at lag 1, and 0.109 against 0.356 at lag 512 for the circular one. A record
  of $N$ frames cannot hold the noise's content slower than itself, and removing its mean takes most of that away.
- **Negative from about a sixth of the record on.** The circular expectation crosses 0 at lag 1402 (29.2 ms) and is
  $-0.048$ at its last lag, $N/4=2048$ (42.7 ms); the linear one crosses 0 at lag 1665 (34.7 ms) and is least,
  $-0.101$, at lag 5504 (114.7 ms). In the run 27 % of the circular lags are negative.
- **The region moves with the record.** For records of 2048, 8192 and 32 768 frames the circular expectation crosses 0
  at $0.172N$, $0.171N$ and $0.169N$ and reads $-0.058$, $-0.048$ and $-0.041$ at $N/4$; the linear one crosses 0 at
  $0.205N$, $0.203N$ and $0.199N$ and is least, $-0.122$, $-0.101$ and $-0.081$, near $0.64N$ to $0.68N$. On the page
  this is the test: a negative region that moves when the Record length changes comes from the records, one that stays
  at its lag comes from the paths.

*Table 352. The correlation of the generator's pink noise on both signals, by the engine's definitions ($N=8192$,
48 kHz), through the stand-in low-pass of Table 351: the noise's own coefficient $R(\tau)/R(0)$; the expected estimate
(Eq. 534); and one run of $K=32$ consecutive records, not overlapping. The circular estimator gives lags up to
$N/4=2048$. Script: `scripts_archive/correlation_audit/corr_pink_model.py`.*

| Lag (frames) | Lag (ms) | The noise's own | Circular, expected | Circular, one run | Linear, expected | Linear, one run |
|---|---|---|---|---|---|---|
| 0 | 0 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| 1 | 0.02 | 0.8946 | 0.8542 | 0.8537 | 0.8590 | 0.8590 |
| 4 | 0.08 | 0.7648 | 0.6745 | 0.6734 | 0.6853 | 0.6848 |
| 64 | 1.33 | 0.5329 | 0.3537 | 0.3494 | 0.3743 | 0.3777 |
| 256 | 5.33 | 0.4147 | 0.1903 | 0.1995 | 0.2140 | 0.2243 |
| 512 | 10.7 | 0.3557 | 0.1089 | 0.1195 | 0.1327 | 0.1340 |
| 1024 | 21.3 | 0.2970 | 0.0286 | 0.0088 | 0.0508 | 0.0378 |
| 1536 | 32.0 | 0.2678 | −0.0102 | −0.0148 | 0.0100 | 0.0186 |
| 2048 | 42.7 | 0.2387 | −0.0484 | −0.0278 | −0.0294 | −0.0185 |
| 3072 | 64.0 | 0.2100 | | | −0.0648 | −0.0537 |
| 4096 | 85.3 | 0.1813 | | | −0.0951 | −0.1384 |
| 6144 | 128.0 | 0.1536 | | | −0.0994 | −0.0985 |
| 8000 | 166.7 | 0.1284 | | | −0.0687 | −0.0735 |

![Figure 436](figures/framework_corr_pink_lags.png)

*Figure 436. The correlation of the generator's pink noise on two signals (Table 352): the noise's own coefficient
(dashed), the expected estimate from Eq. 534 and one run of 32 records, (a) by the circular estimator over its lags to
$N/4$, (b) by the linear one over its lags to $N-1$. The kinks of the dashed line at powers of two are the ends of the
rows' triangles. Script: `scripts_archive/correlation_audit/corr_pink_model.py`.*

**An interface's coupling high-pass.** A path that passes no DC gives the noise's own correlation an integral of zero
as well, $\int\rho(\tau)\,d\tau=S(0)/R(0)=0$ with $S$ the power spectral density, so past a lag of about
$1/(2\pi f_h)$, $f_h$ the high-pass's corner, the noise itself goes negative. For white noise band-limited at $f_c$, a
first-order high-pass makes the density $S_0f^2/(f^2+f_h^2)=S_0\big(1-f_h^2/(f^2+f_h^2)\big)$; the second term's
transform is $\pi f_h e^{-2\pi f_h\lvert\tau\rvert}$, and with $R(0)\approx2f_cS_0$ the tail is
$\rho(\tau)\approx-\big(\pi f_h/(2f_c)\big)\,e^{-2\pi f_h\lvert\tau\rvert}$. For any corner up to 10 Hz and
$f_c=0.454\times48$ kHz $=21.8$ kHz it is at most $\pi\times10/(2\times21\,792)=7.2\times10^{-4}$ in size, within the
scatter of Eq. 531. For pink noise, whose power lies at low frequencies, the coupling adds to the record's own effect
at lags of the order of $1/(2\pi f_h)$: 16 ms for a corner of 10 Hz, 160 ms for 1 Hz. The corner was not measured, and
the model leaves the coupling out.
