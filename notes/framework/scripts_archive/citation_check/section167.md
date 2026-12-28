## 167. The citations in the DSP code's comments, checked against the papers and the code they name

Three commits on main, a39b2600, a8e2a7f2 and 8a355c19, added citations to the comments of the engine's and the
gateway's signal-processing code: papers, standards, books, and open-source files said to implement the same
algorithm. a39b2600 also replaced several written constants by their computation. The commit messages call the
citations verified. The user asked for an independent check of each one: whether the bibliographic data are right,
whether the algorithm in the repository matches the cited implementation, and, for a39b2600, whether each computed
constant equals the one it replaced. The user then asked that the imprecise citations be fixed. The check also covers
the references that the FRA minimum-phase commits of the day before (46dd81e9, 430906b9, 6bb6f591, b1666f04 and
49bd76ca) put into `gateway/src/fra_calc.cpp`, because 8a355c19 edits that block too.

### 167.1 Each claim was read against its source, not against the comment's summary of it

The bibliographic data of the fifteen cited works that have a DOI were taken from Crossref, with no personal data in
the requests. All fifteen match in authors, title, journal, volume, issue, pages and year. The cited open-source files
were fetched from their main branches and read function by function:

- pyroomacoustics `experimental/localization.py` and `experimental/rt60.py`;
- pyfar `dsp/dsp.py` and pyrato `edc.py`;
- QD's `include/qd/inline.h` and `dd_inline.h`;
- GSL's `linalg/svd.c`, Reference-LAPACK's `dgesvj.f`, `dgsvj0.f` and `dlahqr.f`, and EISPACK's `hqr.f`;
- SciPy's `linalg/_matfuncs.py` and `signal/_filter_design.py`;
- S. Vigna's `splitmix64.c`.

Books and papers were read wherever the cited page could be reached:

- Abramowitz and Stegun's p. 887, from a page scan, and the start of Table 25.4, from the Internet Archive's text of
  the 1968 printing;
- Bode's Chapter XIV, from the Internet Archive's text of the Digital Library of India's scan of the 1945 edition;
- the SplitMix paper's Fig. 16 on p. 465, Åström and Murray's chapter PDF (v3.1.5), Bechhoefer's arXiv version, and
  Ogita, Rump and Oishi's preprint;
- the contents list of IEC 61672-1:2013, from VDE's preview.

Web pages were read too: the AIJ benchmark A-21, DLMF §3.5, the two arXiv abstracts, Stafford's post, D. H. Bailey's
software page, and the MATLAB, SciPy and REW pages. The AES e-library and Ingenta refuse automated reading, so their
records were taken from search results. The constants were recomputed in double precision and compared with SciPy
(`scripts_archive/citation_check/constants_check.py`).

### 167.2 The constants a39b2600 computes equal the old ones, except two that were wrong

$\sqrt{2}$ and $1/\sqrt{17}$, now computed at startup, are bit for bit the literals they replaced. The 4-point
Gauss–Legendre nodes and weights from the closed forms $x = \pm\sqrt{(15 \mp 2\sqrt{30})/35}$ and
$w = (18 \pm \sqrt{30})/36$ differ from the old literals by at most one unit in the last place. The closed forms round
to the double nearest the exact value except for the inner weight, which lands one unit above it; the old literals had
the inner node and the outer weight one unit off. The ENBW factors $1/4$, $1/8$, $3/32$ and $5/64$ are exact and
unchanged.

The A-weighting poles from Annex E's expressions are 20.59899706, 107.65264864, 737.86223074 and 12 194.21714800 Hz.
The constants 20.598997, 107.65265, 737.86223 and 12 194.217 are those values to eight significant figures: the largest
relative difference is $1.3\times10^{-8}$, which moves the normalised weighting by at most $1.5\times10^{-7}$ dB from
10 Hz to 20 kHz.

The lock-in's settling factors are the exception. The time for $n$ cascaded first-order sections to reach 99 % of a
step, counted in time constants, is the 0.99 quantile of the Erlang($n$, 1) distribution. SciPy's `gamma.ppf(0.99, n)`
gives 4.605170185988, 6.638352067994, 8.405946914885 and 10.045117514832 for $n = 1$ to 4, and the Newton solution
that a39b2600 put in agrees with these within $2\times10^{-15}$. The old literals for three and four poles,
8.405947762 and 10.04512069, were $8.5\times10^{-7}$ and $3.2\times10^{-6}$ too large: at those times the step
response stands at $1 - 0.0099999933$ and $1 - 0.0099999767$ instead of $1 - 0.01$. So a39b2600 shortened the
reported settling time for three and four poles by $1.0\times10^{-7}$ and $3.2\times10^{-7}$ of itself. Its message
does not mention this correction. No user will see it at the displayed precision.

The other numbers in the new comments hold:

- $10\log_{10}2 = 3.0102999566$ dB, and $10^{-3.0103/20}$ differs from $1/\sqrt{2}$ by $5\times10^{-9}$ of itself.
  Keeping 3.0103 is needed: `gateway/checks/gen_check.cpp` compares `gfd_gaussian_sigma` to $10^{-10}$ with values
  from `frontend/scm_client/input_filter.py`, which uses $10^{-3.0103/20}$.
- The speech-shaped noise's band-pass peaks at $\sqrt{150 \cdot 500} = 273.86$ Hz.
- The exceptional shift's quadratic $\lambda^2 - \tfrac{3}{2} s\lambda + s^2$ has the roots $(3 \pm j\sqrt{7})s/4$,
  of modulus $s$.
- The matrix exponential's Taylor remainder at $\lVert A\rVert \le 1/4$ is $7.2\times10^{-22}$. Its leading term is
  $(1/4)^{15}/15! = 7.1\times10^{-22}$.
- SplitMix64's increment 0x9E3779B97F4A7C15 is $\lfloor 2^{64}/\varphi \rfloor$.

### 167.3 Eleven of the twenty-nine claims hold, fourteen were imprecise and four were wrong

Table 391 lists each claim, what was read for it, the verdict and the outcome. A claim counts as imprecise when it names
a counterpart as "the implementation" although that counterpart differs in settings or in method, or when it cites a
correct paper for something the paper is not about. Four claims were wrong: the SplitMix64 attribution, the salts
called odd, the masking table's lower limit of 46 dB, and Bode's section and equation number. Every imprecise or
wrong comment was corrected. No line of code changed.

| # | Code | Claim | Read | Verdict | Outcome |
|---|---|---|---|---|---|
| 1 | `correlation.cpp`, GCC-PHAT | Knapp & Carter, IEEE Trans. ASSP 24(4), 320–327, 1976 | Crossref | Holds | None |
| 2 | same | pyroomacoustics `tdoa(..., phat=True)` as the implementation | `localization.py` | Imprecise: it divides the two spectra of one record by their magnitudes, averages nothing and does not guard empty bins; this equals $G_{ab}/\lvert G_{ab}\rvert$ only for one record | Corrected |
| 3 | `fra.cpp`, regularised division | Farina 2000 and Novak et al. 2015 for the division, called "(Wiener)" | Crossref; the AES record of preprint 5093 | Imprecise: the citations are right but are about the stimuli; a fixed fraction of $\max\lvert X\rvert^2$ makes the division Tikhonov's, not Wiener's | Corrected |
| 4 | same | pyfar `regularized_spectrum_inversion` and `deconvolve` | `dsp.py` | Imprecise: the same formula, the same normalisation to $\max\lvert X\rvert^2$ and 1 outside the band; pyfar's default is $10^{-10}$ inside (here $10^{-8}$) with a half-octave raised-cosine fade beyond each edge (here a step), and both functions are marked for deprecation in pyfar 0.10.0 | Corrected |
| 5 | `generator.cpp` and `fra_calc.cpp`, Gauss–Legendre | A&S "§25.4.29 (p. 887)" and Table 25.4 (p. 916); DLMF §3.5(v) "Gaussian Quadrature" | Page scans; DLMF | Imprecise: 25.4.29 is a formula number, on p. 887, with these weights; Table 25.4 starts on p. 916; DLMF's heading is "Gauss Quadrature" (Eq. 3.5.21) | Corrected |
| 6 | `generator.cpp`, `mix64` | SplitMix64 of Steele, Lea & Flood 2014 with Stafford's Mix13 | The paper, Fig. 16, p. 465; `splitmix64.c`; Stafford's post | Wrong: the paper's mix64 is MurmurHash3's finaliser (shifts 33) and Mix13 is only its mix64variant13 for new gammas; the function is line for line Vigna's `splitmix64.c` `next()` | Corrected |
| 7 | same, pink rows | "odd 64-bit domain salts" | The code | Wrong: $(k+1) \cdot$ 0xD6E8FEB86659FD93 is even for the eight odd $k$ | Corrected |
| 8 | same, speech-shaped noise | First-order 150 Hz high-pass and 500 Hz low-pass, peak at 274 Hz, distinct from Table A.4 (Section 106.2) | The code; Section 106.2 | Holds | None |
| 9 | `lockin.cpp`, settling | The Erlang quantile; SciPy `gamma.ppf(0.99, n)` | SciPy | Holds; the old literals were wrong (Section 167.2) | None |
| 10 | same, ENBW | $\Gamma(n - \tfrac{1}{2})/(4\sqrt{\pi}\,\Gamma(n)\,\tau)$ | Recomputed | Holds | None |
| 11 | `meters.cpp` and `measure.cpp` | IEC 61672-1:2013 Annex E "Analytical expressions for frequency-weightings C, A, and Z"; clause 5.8, F and S | The standard's contents list | Holds | None |
| 12 | same | "The printed Annex E nominal values" | Recomputed (Section 167.2) | Imprecise: Annex E's text was not available; the constants are the expressions' values to eight figures | Corrected |
| 13 | `genfilter_design.cpp` and `input_filter.cpp` | −3.0103 dB kept for parity with the reference tables | `gen_check.cpp`; `input_filter.py` | Holds | None |
| 14 | `pz_fit.cpp`, `hqr` | Martin, Peters & Wilkinson 1970; EISPACK HQR and LAPACK DLAHQR with DAT1 = 3/4, DAT2 = −7/16 | Crossref; `hqr.f`; `dlahqr.f` | Imprecise: the code is EISPACK's `hqr.f` line for line; DLAHQR keeps the constants but takes the shift every 10 iterations since the last deflation, at the block's bottom or top | Corrected |
| 15 | `sti.cpp`, constants | IEC 60268-16:2020 Tables A.1, A.3 and A.4 via AIJ A-21 | A-21 | Holds: every value | None |
| 16 | same, masking | Table A.2 "piecewise-linear across [46, 63), ..." | A-21 | Wrong: the table has no lower limit and neither has the code; the values at 63 and 67 dB come from the formulas, not from the table | Corrected |
| 17 | `filter_design.cpp`, `campos_zeros` | Campos & Calderón, arXiv:1105.0957; the SciPy port; "O(1/n^2)-accurate" | The abstract; `_filter_design.py` | Imprecise: the port is line for line; the abstract states O(1/n^2) convergence for a fixed root index | Corrected |
| 18 | same, double-double | QD `two_sum` and `two_prod` in `dd_inline.h`; Knuth §4.2.2 Theorem B; Dekker 1971 for the FMA product | `inline.h` and `dd_inline.h`; Ogita, Rump & Oishi 2005; Crossref | Imprecise: both functions are in `inline.h`; the FMA product is Ogita, Rump & Oishi's TwoProductFMA (Algorithm 3.5), and Dekker's product works by splitting; Theorem B rests on secondary sources | Corrected |
| 19 | same | "Plain double loses ~3 digits near n = 8" | No measurement | Imprecise: added without a measurement; the earlier comment's "about 1e-13 off" is restored | Corrected |
| 20 | same, Aberth | Aberth 1973; a port of SciPy's `_aberth` | Crossref; `_filter_design.py` | Imprecise: the step is SciPy's, but SciPy iterates on $e^{1/x}K_{n+1/2}(1/x)$ and raises an error after 50 iterations; Ehrlich 1967 added | Corrected |
| 21 | `lsq_trf.cpp`, TRF | Branch, Coleman & Li 1999 | Crossref | Holds | None |
| 22 | same, Jacobi | Hestenes 1958; GSL and LAPACK as implementations | Crossref; `svd.c`; `dgsvj0.f` | Imprecise: GSL is Nash's sorting variant with half-angle formulas; LAPACK shares the tangent formula but pivots and uses other tolerances; Rutishauser's title and DOI added; the overflow bound restated as 1.3e154 | Corrected |
| 23 | `pz_fit.cpp`, `mat_expm` | Moler & Van Loan 2003, Method 3; SciPy `expm` as the counterpart; "14-term" | Crossref; the paper; `_matfuncs.py` and `_matfuncs_expm.c` | Imprecise: Method 3 is scaling and squaring (the paper's Section 3); SciPy uses Al-Mohy & Higham's Padé algorithm, now in C; the series has 15 terms (degree 14) | Corrected (Section 167.6) |
| 24 | same, step response | Van Loan 1978, the block exponential | Crossref; the code | Holds | None |
| 25 | `room_acoustics.cpp`, Lundeby | Acustica 81(4), 344–355, 1995; pyrato `intersection_time_lundeby` | A search record; `edc.py` | Imprecise: the same steps with other settings (first window, fit ranges, stop rule) | Corrected |
| 26 | same, Schroeder | JASA 37(3), 409–412, 1965; pyrato `energy_decay_curve_truncation`; pyroomacoustics `measure_rt60` | Crossref; `edc.py`; `rt60.py` | Imprecise: the compensated curve is pyrato's `energy_decay_curve_lundeby`, whereas `energy_decay_curve_truncation` has no compensation and pyroomacoustics integrates the whole record | Corrected |
| 27 | `ts_params.cpp` | Thiele 1971, Parts I and II; Small 1972 | AES records via search | Holds for Part I, 19(5), 382–392, and for Small, 20(5), 383–395; Part II's 19(6), 471–483 not confirmed | None |
| 28 | `fra_calc.cpp`, Bode | Bode 1945, Ch. XIV, §14.7, Eq. (14-14), p. 313 | The 1945 scan's text | Wrong: the integral is Eq. (14-11) in §14.5, p. 313; Eq. (14-14) on p. 316 is the phase of a single step | Corrected |
| 29 | same, the rest | FBS v3.1.5 §10.4, p. 10-19, Eqs. (10.9)–(10.10); Bechhoefer 2011; `genphase`, SciPy and pyfar `minimum_phase`, REW | The PDF; arXiv; the pages | Holds; Bechhoefer's DOI and equations added | Corrected |

*Table 391. The citations of the DSP code's comments, each read against its source: the claim, what was read, the
verdict, and what was done (sources in Section 167.1; the corrected comments in the files of the first column).*

### 167.4 Five points rest on what could not be read

Five points could not be confirmed against a primary source, and the corrected comments now say so where it matters:

- Knuth's TwoSum as Theorem B of §4.2.2: the book was not seen. Ogita, Rump and Oishi credit TwoSum to Knuth (their
  Algorithm 3.1), and other sources name Theorem B.
- The digits Annex E of IEC 61672-1 prints: only the contents list was available.
- The pages of Thiele's Part II.
- Kirkeby and Nelson's 1999 paper, which pyfar cites for its formula.
- The contents of Rutishauser's, Farina's and Novak's papers beyond their records. Farina and Novak are now cited only
  for the stimuli.

### 167.5 What changed

Comment lines changed in `engine/src/correlation.cpp`, `fra.cpp`, `generator.cpp` and `meters.cpp`, and in
`gateway/src/filter_design.cpp`, `fra_calc.cpp`, `lsq_trf.cpp`, `measure.cpp`, `pz_fit.cpp`, `room_acoustics.cpp` and
`sti.cpp`. The diff holds no other line, so the build and the runnable package need no refresh. The scripts that
fetched the sources and recomputed the numbers are in `scripts_archive/citation_check/`.

### 167.6 The Taylor exponential is less accurate than SciPy's, by up to 700 times in the matrix, but no step response shows it

The user then supplied Moler and Van Loan's paper and asked whether `mat_expm` is better than SciPy's `expm`. The paper
confirms that Method 3 is scaling and squaring (its Section 3), with the scaled exponential taken from either a Taylor
or a Padé approximant; its own rule scales until $\lVert A\rVert/2^s \le 1$. Its Table 1 compares the two at equal
accuracy: Padé needs about half the work of Taylor when $\lVert A\rVert$ is small, and the advantage shrinks as the
scaling grows. The same section names the rounding of the squarings as the method's weakest point: a computed square
errs relative to $\lVert R\rVert^2$, not to $\lVert R^2\rVert$, which matters when $R$ is far from normal.

SciPy's `expm` follows Al-Mohy and Higham (2009). It chooses a Padé degree of 3, 5, 7, 9 or 13 from
$\eta_p = \lVert A^p\rVert_1^{1/p}$, scales to $\theta_{13} = 4.25$, and adds squarings only where its bound asks for
them (`pick_pade_structure_d` in `scipy/linalg/src/batched_linalg/_matfuncs_expm.c`; the Python file
`scipy/linalg/_matfuncs.py` only calls it). The repository's routine scales by the largest row sum to $1/4$ and sums
the Taylor series to degree 14. Its truncation, $7.2\times10^{-22}$ at most, lies far below rounding, so truncation is
not where it loses. It loses in the squarings: it takes about $\log_2(4.25/0.25) \approx 4$ more of them when $\eta_p$
is close to $\lVert A\rVert$, and many more for the companion matrices of `pz_time_response`, whose $\eta_p$ lies far
below $\lVert A\rVert$. The gap is widest for the repeated poles that send the step response down this path. The
companion matrix of $(s+1)^8$ has a largest row sum of $2^8 - 1 = 255$ and a spectral radius of 1, while SciPy's
$\eta_8$ and $\eta_{10}$ are 4.9 and 4.0. At a step of 0.1 in its time unit the routine therefore squares 7 times where
SciPy squares none, and at a step of 1, 10 times against 1 (before SciPy's correction;
`scripts_archive/citation_check/companion_eta.py`, which also gives $P = 4$ and 12). The extra matrix products cost
nothing that matters for the few poles of a fit. The routine's only advantages are that it needs no linear solve and
no norm estimates.

So the answer is no: for a general matrix SciPy's algorithm is the better one, by the paper's own comparison and by its
scaling. The marching of the state by one transition matrix per sample is what the paper's update describes for
EigTool's graph of $\lVert e^{tA}\rVert$ (its Section 12): the errors are the approximant's truncation and the rounding
of the repeated products.

The user then asked for the comparison to be run. `scripts_archive/citation_check/expm_compare.py` ports `mat_expm`,
`mat_mul_sq`, `real_monic_poly` and the march of `pz_time_response` operation for operation into Python, whose
floating-point operations round as the compiled code's do without fused multiply-adds. It builds $A_\mathrm{aug}$ for
16 sets of scaled poles in which some poles coincide, which is when the step response takes this path: $(s+1)^P$ for
$P = 2$ to 12, one to four coinciding pole pairs of damping ratio 0.1 and 0.01 at modulus 1, and four sets that mix a
repeated pole with a pole a hundred or a thousand times slower or faster. Each set is tried at the steps
$h = \omega_\mathrm{scale}\,\Delta t$ of 0.01, 0.1, 1, 10 and 100. The FRA page asks for 1000 samples from $-t_\mathrm{pre}$ to
$t_\mathrm{post}$ (`frontend/web/fra.js`), so $h = 1$ is a pole at 1 kHz shown over 160 ms, and $h = 10$ a pole at 10 kHz
over 160 ms.

For each case the script exponentiates $hA_\mathrm{aug}$ with the port and with SciPy 1.18.1. It compares both against
mpmath's exponential of the same double matrix at 50 digits (70 digits agree with it in every case), then marches
1000 samples in double from each matrix and from the reference rounded to double, against a 50-digit march. The march
from the rounded reference is the floor that no exponential can beat. The step errors are taken relative to the step
response's largest value, because four coinciding resonances with a damping ratio of 0.01 ring to $2.8\times10^{4}$
times the final value.

| Poles (scaled) | $h$ | $s$ | $\lVert hA_\mathrm{aug}\rVert_1$ | Matrix, `mat_expm` | Matrix, SciPy | Step, `mat_expm` | Step, SciPy | Step, floor |
|---|---|---|---|---|---|---|---|---|
| $(s+1)^8$ | 0.1 | 7 | 7.1 | $5.9\times10^{-15}$ | $9.9\times10^{-17}$ | $6.9\times10^{-14}$ | $1.8\times10^{-15}$ | $1.6\times10^{-15}$ |
| $(s+1)^8$ | 1 | 10 | 71 | $5.0\times10^{-14}$ | $7.8\times10^{-16}$ | $2.7\times10^{-14}$ | $1.9\times10^{-15}$ | $3.4\times10^{-16}$ |
| $(s+1)^8$ | 10 | 14 | 710 | $5.0\times10^{-13}$ | $3.1\times10^{-15}$ | $6.9\times10^{-14}$ | $6.6\times10^{-16}$ | $1.2\times10^{-16}$ |
| $(s+1)^{12}$ | 1 | 14 | 925 | $5.8\times10^{-13}$ | $8.0\times10^{-16}$ | $1.6\times10^{-14}$ | $6.6\times10^{-15}$ | $5.2\times10^{-16}$ |
| $(s+1)^{12}$ | 10 | 18 | 9250 | $8.4\times10^{-13}$ | $2.2\times10^{-15}$ | $5.8\times10^{-15}$ | $4.9\times10^{-15}$ | $4.4\times10^{-16}$ |
| Four pairs, $\zeta = 0.1$ | 0.1 | 4 | 0.75 | $1.4\times10^{-15}$ | $1.1\times10^{-16}$ | $1.5\times10^{-11}$ | $1.5\times10^{-12}$ | $9.8\times10^{-13}$ |
| Four pairs, $\zeta = 0.1$ | 10 | 10 | 75 | $4.4\times10^{-14}$ | $1.9\times10^{-15}$ | $2.4\times10^{-11}$ | $4.3\times10^{-12}$ | $1.4\times10^{-12}$ |
| Four pairs, $\zeta = 0.01$ | 0.1 | 3 | 0.70 | $5.9\times10^{-16}$ | $1.5\times10^{-16}$ | $6.0\times10^{-11}$ | $8.0\times10^{-12}$ | $3.7\times10^{-12}$ |
| Four pairs, $\zeta = 0.01$ | 1 | 7 | 7.0 | $6.5\times10^{-15}$ | $4.8\times10^{-16}$ | $1.2\times10^{-7}$ | $3.6\times10^{-9}$ | $1.0\times10^{-9}$ |
| Four pairs, $\zeta = 0.01$ | 10 | 10 | 70 | $1.5\times10^{-13}$ | $4.3\times10^{-15}$ | $2.2\times10^{-7}$ | $2.2\times10^{-8}$ | $1.5\times10^{-8}$ |
| Four pairs, $\zeta = 0.01$ | 100 | 13 | 700 | $1.4\times10^{-9}$ | $1.0\times10^{-9}$ | $9.7\times10^{-4}$ | $2.4\times10^{-4}$ | $6.6\times10^{-7}$ |
| $-0.001$ three times, $-1$ | 10 | 7 | 20 | $7.0\times10^{-15}$ | $8.0\times10^{-16}$ | $3.5\times10^{-12}$ | $7.6\times10^{-14}$ | $1.4\times10^{-14}$ |

*Table 392. The exponential of $hA_\mathrm{aug}$ from `mat_expm` and from SciPy's `expm` for a selection of the 80
cases: the squarings $s$ that `mat_expm` takes, the relative error of each matrix in the 1-norm against the 50-digit
reference, and the largest error of the 1000-sample step response over its largest value, marched from each matrix and
from the reference rounded to double (the floor). All 80 rows: the output of
`scripts_archive/citation_check/expm_compare.py`.*

![Figure 492](figures/framework_expm_compare.png)

*Figure 492. The relative error of $e^{hA_\mathrm{aug}}$ from `mat_expm` and from SciPy's `expm` for all 80 cases of
Table 392's run, against the number of squarings `mat_expm` takes: its error grows with its squarings, while SciPy's
stays near $10^{-16}$ to $10^{-15}$. The two points of each method near $10^{-9}$ are four coinciding pairs at
$h = 100$, where the exponential itself is ill-conditioned. Drawing: `scripts_archive/fig_expm_compare.py`.*

The matrix errors bear out the mechanism of the paper's Table 1 and its remark on the squarings. `mat_expm`'s error
grows with its squarings, to $5.0\times10^{-13}$ for $(s+1)^8$ at $h = 10$ and $8.4\times10^{-13}$ for $(s+1)^{12}$, while
SciPy's stays at or below $7\times10^{-15}$ in every case with $h \le 10$. SciPy's is the smaller in 62 of those 64
cases, by up to 725 times ($(s+1)^{12}$ at $h = 1$); `mat_expm`'s is the smaller in one (a single pair of damping ratio
0.1 at $h = 10$) and the two are equal in one. At $h = 100$ the four coinciding pairs leave both near $10^{-9}$, an
exponential that no algorithm gets much better.

The step responses do not show the difference. With $h \le 10$ SciPy's matrix keeps every step response within 20 times
the floor (46 of the 64 cases within 3 times), and `mat_expm`'s within 600 times. `mat_expm`'s step error is at most
$2.2\times10^{-7}$ of the largest value, in the case of four
coinciding resonances with a damping ratio of 0.01, where SciPy reaches $2.2\times10^{-8}$ and the floor
$1.5\times10^{-8}$. Every other case stays below $4\times10^{-11}$ with either exponential. A plot resolves a few parts in $10^{4}$, so no step
response drawn on the FRA page changes. The one case that reaches a part in $10^{3}$ is the same quadruple resonance at
$h = 100$, sampled every 16 periods of its ringing: `mat_expm` errs by $9.7\times10^{-4}$ and SciPy by
$2.4\times10^{-4}$, both far above the floor of $6.6\times10^{-7}$, and the samples show nothing of the response.

So `mat_expm` is the less accurate exponential, by up to 700 times, and it would gain that back by following
Al-Mohy and Higham. The step responses it serves do not need it. The user nevertheless chose to replace it
(Section 167.7).

### 167.7 `mat_expm` replaced by a port of SciPy's code, which gives SciPy's degree, squarings and result

The user then asked for SciPy's algorithm in the program, written here and checked to give SciPy's result.
`pz_expm` in `gateway/src/pz_fit.cpp`, declared in `pz_fit.h`, replaces `mat_expm`. It follows SciPy's C code on its
main branch step by step (`scipy/linalg/src/batched_linalg/_matfuncs_expm.c`):

- `pick_pade_structure_d` chooses the degree $m$ and the squarings $s$;
- `pade_UV_calc_d` forms $U$ and $V$, and $r_m = I + 2(V-U)^{-1}U$ follows;
- `matrix_exponential_d` squares, with its shortcut for a diagonal matrix and Code Fragment 2.1 for a triangular one.

That code is Al-Mohy and Higham's Algorithm 6.1 (their p. 988: Algorithm 5.1 without the accuracy test (5.6) and the
return to Algorithm 3.1), with exact norms of $A^4$ to $A^{10}$ where the paper estimates them, which is SciPy's path for
$n < 400$. The constants are SciPy's: $\theta_m$ from Table 3.1, the Padé coefficients $b_j = (2m-j)!/(j!\,(m-j)!)$, and
$u/|c_{2m+1}|$ for the test $\ell(m) = 0$. Where SciPy calls BLAS and LAPACK the port has loops: the products in the
order $i, k, j$, and Gaussian elimination with partial pivoting for $(V-U)X = U$, where SciPy solves the transposed
system. These round in another order. `pz_time_response` calls `pz_expm` where it called `mat_expm`. An exponential
that fails, which can happen only for a matrix that is not finite, now returns an error instead of a matrix.

Two things turned up in SciPy's code on the way:

- SciPy's double-precision $u/|c_{2m+1}|$ for $m = 7$, 9 and 13 are the float32 roundings of
  $2^{-53}(2m)!\,(2m+1)!/(m!)^2$, off by $3.0\times10^{-8}$, $1.35\times10^{-8}$ and $1.5\times10^{-10}$ of themselves; for
  $m = 3$ and 5 the float32 value is exact. They move the threshold of $\ell(m) = 0$ by as much and no more. The port
  keeps them, so that its choices are SciPy's.
- The installed release, SciPy 1.18.1 (`scipy/linalg/src/_matfuncs_expm.c` at v1.18.1), has $\beta = 1$ in the last
  product of $U$ for $m = 13$ and so adds $A^6$ to $U$; the main branch has $\beta = 0$. A mirror of the C code in Python,
  which makes SciPy's BLAS and LAPACK calls through `scipy.linalg.blas` and `scipy.linalg.lapack`, reproduces the
  installed `scipy.linalg.expm` bit for bit in all 39 test cases when it keeps 1.18.1's $\beta = 1$, together with
  1.18.1's triangular superdiagonal $(e^{b}-e^{a})/(b-a)$, which main computes without cancellation. The flaw costs
  little: 1.18.1's error against 50 digits reaches $1.7\times10^{-14}$ where main's is $2.6\times10^{-15}$. Table 392's
  SciPy column comes from 1.18.1, so its cases with $m = 13$ carry the flaw; their errors stay at or below
  $7\times10^{-15}$.

`scripts_archive/pz_fit/expm_reference.py` runs the main-branch mirror on 39 matrices and writes
`gateway/checks/data/expm_reference.json`: for each matrix the exponential, the degree $m$, the squarings $s$, and a
50-digit reference, with which 70 digits agree in every case. The matrices are:

- the $A_\mathrm{aug}$ of `pz_time_response` for $(s+1)^P$ with $P$ = 2, 4, 8 and 12 at $h$ = 0.01 to 100, for four
  coinciding pairs of damping ratio 0.01, and for a repeated slow pole beside a fast one;
- random matrices of $\lVert A\rVert_1$ from $10^{-3}$ to 50, chosen so that each degree 3, 5, 7, 9 and 13 occurs, and
  one of norm near $10^{3}$ shifted to eigenvalues at $-1$ and below ($s = 8$);
- upper and lower triangular matrices, among them Al-Mohy and Higham's examples (1.2) with $b = 10^{3}$ and $10^{8}$,
  and (1.9);
- Moler and Van Loan's nilpotent example and their Taylor example, a diagonal matrix, and a $1\times1$ one.

`gateway/checks/expm_check.cpp` runs `pz_expm` on each. It checks $m$ and $s$ exactly. It also checks the difference
from SciPy's result and the port's own error against the reference, both within ten times SciPy's own error and never
tighter than $10^{-14}$. All 156 checks pass:

- the degree and the squarings are SciPy's in every case;
- the largest difference from SciPy's result is $6.9\times10^{-14}$, for the matrix of norm $10^{3}$, whose exponential
  SciPy itself gets to $3.4\times10^{-14}$; in six cases the two results are equal;
- against the 50-digit reference, the port's error is at or below SciPy's in 24 cases and at most 4.9 times it in the
  others, a few units in the last place.

Accumulating the products with fused multiply-adds lowered that factor only to 4.3. The user asked to take
fused multiply-adds if they made the code faster, and they do not, as the gateway is built: with no `/arch` flag
`std::fma` is a library call, and a $13\times13$ product takes 2.80 µs with it against 0.84 µs without, 3.3 times as
long. Only with `/arch:AVX2`, which the build does not use, would it be 9 % faster (0.67 against 0.73 µs;
`scripts_archive/citation_check/fma_bench.cpp`). Either way the exponential is small beside the march of a time
response: at most about 25 products, 21 µs, against 279 µs for the 1000 samples. The plain product was therefore kept.
On Android's arm64 build, clang's default contraction (`-ffp-contract=on`) fuses `c += a * b` into one instruction. `pzfit_check`, whose time responses
go through `pz_expm`, passes all 454 checks. On `pz_time_response`'s matrices the new exponential
is up to 75 times more accurate than `mat_expm` was: $1.1\times10^{-14}$ against $8.4\times10^{-13}$ for $(s+1)^{12}$ at
$h = 10$.
