### 149.5 Bringing the pink noise's estimate closer to its own correlation: what can and cannot be done

The user asked whether the estimate of Section 149.4 can be brought closer to the pink noise's own correlation. It can,
though not by a correction applied after each record's mean is gone. This section says why (Eq. 535), what the
noise's own correlation depends on, the ways that do come closer with what each costs (Table 353, Figure 437), and the
cases for the user. Nothing was changed; the numbers come from a model with the engine's definitions.

**What no correction can restore.** Adding a constant $C$ to the noise's autocorrelation $R$ at every lag adds $C$ to
every $a_n$ and to $c$ of Eq. 534, and the covariance of the mean-removed samples is unchanged:

$$
\big(R(m-n)+C\big)-\big(a_n+C\big)-\big(a_m+C\big)+\big(c+C\big)=R(m-n)-a_n-a_m+c .
\tag{535}
$$

Every estimate built from records with their own means removed therefore has the same expectation for $R$ and for
$R+C$, whereas the coefficient wanted, $\big(R(\tau)+C\big)/\big(R(0)+C\big)$, depends on $C$. Over the lags of a
record, the noise's content slower than the record acts much like such a constant, so the records cannot tell how
much of it the noise holds; inverting Eq. 534 would recover $R$ only up to that unknown constant. Coming closer
therefore takes one of three things: keeping that content in the records, by removing a mean longer than a record;
records long beside the noise's slowest content; or that content taken out of the noise.

**What the noise's own correlation depends on.** For a Voss-McCartney noise of $r$ held rows and a white one, the
coefficient at a lag of $m\ge1$ frames counts only the rows held longer than $m$ frames,
$\rho(m)=\sum_{k:\,2^{k+1}>m}\big(1-m/2^{k+1}\big)/(r+1)$. At $m=2048$ frames (42.7 ms at 48 kHz) this is
$0.5/13=0.038$ for 12 rows, $(0.5+0.75+0.875)/15=0.142$ for 14 rows, $4.031/17=0.237$ for the generator's 16 rows,
and $8.002/21=0.381$ for 20 rows, whose slowest rows reach down to $f_s/2^{r+1}$: 5.9 Hz, 1.5 Hz, 0.37 Hz and
0.023 Hz. The value the page would approach at that lag is set mostly by how far below the record's resolution,
$f_s/N=5.86$ Hz at $N=8192$, the noise reaches, which is a choice made in the generator, and an interface's coupling
high-pass changes it again before the input (Section 149.4). Today's estimate is the correlation of the content the
record can hold.

**The ways closer.** Table 353 gives the circular estimate's expectation at four lags for each way, and for three of
them the spread over 40 simulated runs of 32 records; Figure 437 draws them.

- **Longer records** (the page's Record length, up to 524 288 frames; nothing to build). At 65 536 frames the estimate
  at 42.7 ms is 0.144, at 524 288 frames 0.227, against 0.239. A record then takes 1.37 s or 10.9 s, the first result
  comes after one record, and 32 records take 44 s or 5.8 min.
- **The run's mean removed instead of each record's** (a change of the engine). The expectation comes close, 0.216 at
  42.7 ms, but each run scatters three to four times as much as today: $\pm0.069$ against $\pm0.019$ at 42.7 ms, and
  $\pm0.061$ against $\pm0.021$ at 10.7 ms. The slow rows hold only a few independent values in the run's 5.5 s, and
  the spread falls only as the run grows past them. A converter's DC offset is still removed. The exponential and
  latest-record averages would need a mean of their own, for example one over the same time constant.
- **No mean removed**, the limit the run's mean tends to. Its expectation equals the noise's own correlation (0.2377
  against 0.2387 at 42.7 ms, the difference being the circular estimator's wrap) and its spread is that of the run's
  mean. A DC offset $\mu$ at an input, however, adds $\mu^2$ to $R$ at every lag and turns the coefficient into
  $\big(R(\tau)+\mu^2\big)/\big(R(0)+\mu^2\big)$; the converters' offsets were not measured, so it is no option on its
  own.
- **The noise band-limited at its low end** (the generator's filter, whose high-pass defaults to a second-order
  Butterworth at 20 Hz, `frontend/web/filterblocks.js`, line 31; nothing to build). The band-limited noise's own
  correlation and today's estimate at $N=8192$ agree within 0.0008 at every lag of the table. That correlation is
  itself negative from about 5 ms to 30 ms, which is the band-limited noise's, and the page shows it as it is. The
  high-pass also lowers the noise's level: for an ideal $1/f$ spectrum from $f_s/2^{17}=0.366$ Hz to 21 792 Hz the
  power below 20 Hz is $\ln(20/0.366)/\ln(21\,792/0.366)=4.000/10.994=36\,\%$, so the rms falls by
  $10\log_{10}(1-0.364)=-2.0$ dB. The generator's periodic noise, coloured pink between a lowest and a highest
  frequency (`gen_add_periodic_noise` in `engine/src/generator.h`), likewise holds nothing below its lowest frequency;
  it was not modelled.

*Table 353. The generator's pink noise on both signals by the circular estimator: the expectation at four lags for
each way of Section 149.5 (Eq. 534 with the mean that is removed), the spread over 40 simulated runs of 32 records at
2048 frames, and the time 32 records take; 48 kHz, through the stand-in low-pass of Table 351. Script:
`scripts_archive/correlation_audit/corr_pink_options.py`.*

| Way | Lag 1 (0.02 ms) | Lag 64 (1.33 ms) | Lag 512 (10.7 ms) | Lag 2048 (42.7 ms) | Spread at lag 2048, 40 runs | 32 records take |
|---|---|---|---|---|---|---|
| The noise's own correlation | 0.8946 | 0.5329 | 0.3557 | 0.2387 | | |
| Each record's mean, $N=8192$ (today) | 0.8542 | 0.3537 | 0.1089 | −0.0484 | ±0.019 | 5.5 s |
| Each record's mean, $N=65\,536$ | 0.8816 | 0.4750 | 0.2758 | 0.1443 | not run | 43.7 s |
| Each record's mean, $N=524\,288$ | 0.8930 | 0.5257 | 0.3458 | 0.2269 | not run | 349.5 s |
| The run's mean, $N=8192$ | 0.8916 | 0.5194 | 0.3372 | 0.2158 | ±0.069 | 5.5 s |
| No mean, $N=8192$ | 0.8946 | 0.5329 | 0.3557 | 0.2377 | ±0.070 | 5.5 s |
| High-passed at 20 Hz: its own correlation | 0.8141 | 0.1775 | −0.0562 | −0.0015 | | |
| High-passed at 20 Hz: each record's mean, $N=8192$ | 0.8142 | 0.1781 | −0.0555 | −0.0008 | not run | 5.5 s |

![Figure 437](figures/framework_corr_pink_options.png)

*Figure 437. The expected circular estimate of the generator's pink noise beside the noise's own correlation (dashed):
(a) with each record's mean removed at $N=8192$ (today) and $N=65\,536$, and with the run's mean removed; (b) the same
noise high-passed at 20 Hz, whose own correlation today's estimate meets (Table 353). Script:
`scripts_archive/correlation_audit/corr_pink_options.py`.*

**The cases for the user.**

- **Case A: nothing changes in the engine.** The Record box's information would say that the page shows the
  correlation of the content above about $f_s/N$, that pink noise reaches far below it (Section 149.4), and the two
  ways the page has today: a longer record, or a high-pass in the generator's filter.
- **Case B: the engine offers which mean is removed**, each record's (today) or the run's. The estimate of a noise
  with slow content comes closer in expectation, at three to four times the spread at the larger lags, and the
  exponential and latest-record averages need a mean of their own. It is a change in the correlation page's code.
- **Case C: the generator's pink noise gets a lowest frequency the user sets** (today fixed at $f_s/2^{17}$). Set
  above $f_s/N$, it leaves nothing below what the record holds, as the high-pass does, and its level can be set for
  the band it holds.
