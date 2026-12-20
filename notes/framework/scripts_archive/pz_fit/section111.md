## 111. A curve fit of poles and zeros to a measured response, kept in tables and synthesized, as on the 35670A and the SR785

The FRA page measures a device's complex response $H_m$ at the frequencies $f_m$, but a designer often wants what the
response is made of: the natural frequency and $Q$ of each resonance, the corners hidden under a slope, whether the
device has more poles than its slope suggests, and a model to compare with a design or to use elsewhere. The Agilent
35670A with its option 1D3 and the SRS SR785 fit a ratio of polynomials in $s$ to a measured response, list the fitted
poles and zeros in hertz in a table, and draw the table's response over the measurement, which their manuals call the
synthesis; a table can also be typed in, edited and converted to other forms. The user asked for this feature in their
style. Section 34 planned a smaller fit, of orders up to 8 by Tonebench's method in a Python gateway that has since been
retired, and nothing of it was built. This section replaces Section 34's design. It states what the instruments do, as
their manuals and HP's papers describe it (Section 111.1); the fitter, from the methods' papers (Section 111.2); a
comparison of the candidate fitters on responses of known poles and zeros (Section 111.3); how the order is found
(Section 111.4); the weights and the points (Section 111.5); the delay (Section 111.6); the tables and the synthesis
(Section 111.7); where the fit runs (Section 111.8); what the FRA page shows (Section 111.9); and the decisions, which
are the user's (Section 111.10). Section 111.11 lists the checks for when it is built. Nothing of it is built. The
numbers come from `scripts_archive/pz_fit/pz_fit_candidates.py` (about 8 s) and the figures from
`scripts_archive/pz_fit/fig_pz_fit.py`.

### 111.1 The instruments fit a ratio of polynomials in s, judge each fit against the noise, and keep the roots in tables

**The model and its size.** The 35670A fits a ratio of polynomials in $s$ with real coefficients, by weighted least
squares, to a response measured by its FFT or its swept sine; the roots are therefore real or come in conjugate pairs,
and $s$ is in hertz, so that a pole at $-250$ in the table is a corner at 250 Hz [H15, pp. 16-3, 15-3 and 15-5]. It fits
up to 20 poles and 20 zeros [H15, p. 16-2] with a fitter the guide calls non-iterative, so that the same data always
give the same fit [H15, p. 16-6]. The SR785 fits up to 20 poles and 20 zeros as well [H12, p. 4-149], "in a single pass"
[H12, p. 2-76], and its data sheet calls the fitter a non-iterative rational fraction fit [H17, p. 7]. The HP 3562A, an
earlier HP analyser whose fitter HP's papers describe, fitted up to 40 poles and 40 zeros [H9, p. 6].

**How the 3562A's fitter works.** Its designer's article and HP's patent on it describe the fitter [H9, pp. 33–36; H18].
It multiplies the error of the ratio $P/Q$ through by $Q$, which makes the least-squares problem linear, as Levy did
(Section 111.2), and solves it once; "non-iterative" means that no step of it is repeated. Because the product with $Q$
weights the points unevenly, it weights them before the fit from an estimate of where the poles lie, raised at the zeros
as well, so that the fit holds on a decibel scale, and lowered where the data are noisy [H9, p. 35]; the patent builds
that weight from the derivative of the phase, which is large near poles and zeros, times a factor of the coherence [H18,
col. 5 to 8, Eq. 20]. It writes $P$ and $Q$ in Chebyshev polynomials of the normalised frequency instead of powers,
because powers of the frequency make the least-squares matrix ill-conditioned, and it subtracts the noise variance from
$\lvert H \rvert^2$ in the denominator's block of the normal equations, because the noise on $H$ biases the fit
otherwise [H9, pp. 34–36; H18, col. 9 to 12, Eq. 46]. The roots come from the polynomials converted to powers of
$j\omega$ [H9, p. 36].

**The order.** In the 35670A's default mode, Max Order, the instrument fits one pole and one zero, compares the fit's
synthesis with the measurement, and raises both orders by one until the fit is good or each order reaches the bound the
user set; the bound reached first is held while the other order climbs, and if neither bound gives a good fit, the fit
that came closest is kept [H15, p. 16-7]. A good fit is one whose error-to-signal level lies below the noise-to-signal
level that the instrument computes from the coherence and the number of averages; a coherence of 0.99 stands for a noise
20 dB below the signal, and a swept sine uses a "pseudo coherence" that allows for its nonlinearity [H15, p. 16-9]. The
patent states the test: the weighted error-to-signal ratio $V_0$ may not exceed $S_0$ times the weighted noise-to-signal
ratio $R$, with $S_0 = 2$ chosen empirically and raised when the bounds are reached without a good fit, the data then
being judged contaminated [H18, col. 17, Eqs. 57 and 58]; the 35670A's description of a good fit matches this test.
After a good fit the 35670A lowers the orders, and raises them one at a time until the fit is good again (its Table 16-1
shows the sequences (5,5), (5,3), (5,1), and (6,6), (6,1), (6,2), (6,3), (6,2), (6,3)); it then factors the polynomials
into poles and zeros and cancels the pole-zero pairs that lie close enough together, the coherence setting how close
[H15, pp. 16-8 to 16-9]. In the patent only the numerator's order is lowered, to a threshold set by its Chebyshev
coefficients against the noise, and a reduction is undone when $V_0$ grows by 5 % [H18, col. 17 to 18, Eqs. 59 to 62].
The 35670A takes its starting estimates of the poles and zeros from the peaks of the second derivative of the real and
imaginary parts [H15, p. 16-8]. In its other mode, Fixed Order, the user sets both orders [H15, p. 16-5]. The SR785's
manual offers only that mode, the numbers of poles and zeros from 0 to 20, a complex pair counting as two [H12, p.
4-163], although its data sheet lists the order selection as "Auto or manual" [H17, p. 7].

**Weights, region, delay and fixed roots.** The 35670A's automatic weighting comes from the variance of the measurement
and from estimates of the poles and zeros, and emphasises the low frequencies and the peaks; the user can store a
weighting function instead [H15, p. 16-23]. The SR785 weights by the coherence of a live FFT measurement, by the
normalised variance of channel 2 of a live swept sine, uniformly for a measurement read back, or by a trace the user
chooses [H12, pp. 2-76 and 4-163]. Both fit the whole span or a region set by the user [H15, p. 16-17; H12, p. 4-163].
Neither fits a delay: the user enters it, the data are divided by $e^{-j2\pi fT}$ before the fit, and the synthesis
multiplies by it again [H15, pp. 16-24 and 15-20; H12, p. 2-75]; the patent does the same, so that a delay does not
inject "virtual" poles and zeros [H18, col. 4]. The 35670A keeps poles and zeros the user enters as fixed, for instance
an integrator at 0 Hz [H15, pp. 16-24 and 16-28], and both instruments scale the frequency by a factor that turns hertz
into radians or into another unit [H15, p. 15-21; H12, p. 2-75].

**Tables and synthesis.** The 35670A puts the fit in a curve-fit table, in pole-zero form, which it can copy into a
synthesis table [H15, p. 15-34]; a synthesis table holds up to 20 poles and 20 zeros in pole-zero, pole-residue or
polynomial form with a gain, a time delay and a frequency scale, and converts between the forms, the pole-zero form
being the most accurate [H15, pp. 15-4 and 15-13]. The SR785 has two such tables, the fit going to the first, with the
same three forms, a copy from one table to the other, and editing in which a typed "3 j 7" enters the pair $3 \pm 7j$
[H12, pp. 2-75 to 2-77 and 4-164 to 4-166]. Both synthesize a table's response: the 35670A over the measurement's span
with linear or logarithmic spacing into a data register [H15, pp. 15-25 and 15-29], the SR785 over the active display's
range into the other display [H12, pp. 2-76 and 4-162]. Both require a response with real coefficients, which the 35670A
calls Hermitian [H15, pp. 15-7 and 15-34].

**The 3563A.** HP's control-systems analyser fits in $s$ or in $z$, each with up to 40 poles and 40 zeros, a complex
pair counting two [H16, p. 16-48]. Its manual describes the fit as a weighted least-squares fit of a ratio of
polynomials, not iterative and the same for the same data and coherence [H16, pp. 16-2 to 16-3], and its Auto Order as
the 35670A's: the climb from one pole and one zero, the closest fit kept at the bounds, the reduction and the
cancellation, the coherence setting both tolerances [H16, pp. 16-3, 16-4 and 16-7 to 16-8]. A fit is good when its
error-to-signal level lies below a noise-to-signal level made from the coherence and the number of averages; the
coherence is not used for a swept sine, which gets a pseudo coherence, for synthesized data, which get a coherence of
1.0, or for fewer than four averages [H16, pp. 16-35 to 16-36 and 16-49]. Its automatic weighting comes from estimates
of the poles and zeros and from the variance and favours low frequencies, peaks and valleys, and a user weight from 0 to
1 is edited region by region [H16, pp. 16-37 and 16-56 to 16-57]. Fixed poles and zeros are synthesized and divided out
of the data before the fit [H16, p. 16-43]. In $s$ the numerator's order never exceeds the denominator's [H16, p. 16-3].
The $z$ fitter takes a sample frequency of its own, its region must stay below half of it, and it may return poles
outside the unit circle, which the table highlights [H16, pp. 16-26, 16-30 and 16-50]. A delay is entered by the user in
both domains, a fraction of a sample as a time delay and whole samples as fixed poles at the origin [H16, pp. 16-38 and
16-52]. Its synthesis tables hold 22 lines each, convert between the domains by the bilinear transform with an optional
prewarping frequency, by impulse or step invariance and by their inverses, and can model a zero-order hold between a $z$
and an $s$ table [H16, pp. 17-2, 17-9 to 17-11 and 17-48 to 17-53]. The manual warns against fitting a response that is
partly sampled and partly analog, such as a D/A converter followed by an analog filter, with either fitter [H16, p.
16-34]. An FRA measurement with one input is such a mixture, the digital stimulus against the captured response, which
is one reason the region stops below the converters' roll-off (Section 34.4); with a reference input the converters'
filters are common to both inputs and cancel in the ratio.

Table 274 lists these features side by side with what this plan takes from them, and Figure 349 draws the procedure the
plan takes from the 35670A.

*Table 274. The curve fit and the synthesis of the 35670A (option 1D3) and the SR785, from their manuals, and what this
plan takes.*

| Feature | 35670A option 1D3 | SR785 | This plan |
|---|---|---|---|
| Model | $K\,N(s)/D(s)$, real coefficients, $s$ in hertz [H15, pp. 16-3, 15-5] | The same [H12, p. 2-75] | The same (Eq. 449) |
| Orders | Up to 20 poles and 20 zeros [H15, p. 16-2] | Up to 20 and 20 [H12, p. 4-149] | D3 (Section 111.10) |
| Fitter | Non-iterative least squares [H15, p. 16-6] | A single pass [H12, p. 2-76] | Levy's problem in orthonormal polynomials, reweighted, then maximum likelihood (Section 111.2) |
| Order | Max Order, the default, or Fixed Order [H15, pp. 16-5, 16-7] | Fixed numbers only in the manual [H12, p. 4-163] | Both, Max Order judged against each point's noise (Section 111.4) |
| Good fit | Error-to-signal below noise-to-signal, from coherence and averages [H15, p. 16-9] | No test | Eq. 456 or Eq. 457 (D4) |
| Reduction and cancellation | Zeros lowered, then raised until good; pairs cancelled within the noise [H15, pp. 16-8, 16-9] | None | One zero fewer at a time, each fitted again; pairs cancelled while the fit stays good (D5, D6) |
| Weights | From the variance and the estimated roots, or stored by the user [H15, p. 16-23] | Coherence, normalised variance, uniform, or a trace [H12, pp. 2-76, 4-163] | From each point's SNR (Eq. 459), uniform, or relative (D7) |
| Region | Full span or the user's [H15, p. 16-17] | Set by the user [H12, p. 4-163] | The same |
| Delay | Entered, not fitted [H15, pp. 16-24, 15-20] | Entered, not fitted [H12, p. 2-75] | Entered, or fitted (D8) |
| Fixed roots | Kept as entered [H15, pp. 16-24, 16-28] | None found in the manual | Kept as entered |
| Tables | A curve-fit table and a synthesis table [H15, p. 15-34] | Two tables [H12, p. 4-149] | D9 |
| Forms | Pole-zero, pole-residue, polynomial [H15, p. 15-4] | The same [H12, p. 2-75] | The same (Eqs. 461 to 463) |
| Synthesis | Over the span, linear or logarithmic [H15, p. 15-25] | Over the active display's range [H12, p. 4-162] | At the measurement's frequencies and on a dense grid (D10) |

![Figure 349](figures/framework_pzfit_procedure.png)

*Figure 349. The fit as planned: the 35670A's climb in order, its reduction of the zeros and its cancellation of
pole-zero pairs, each fit judged against the noise of the measured points; a known delay is taken out first, the result
is refined by maximum likelihood (with the delay, if it is fitted), and the table's response is synthesized over the
whole span. Drawing: `scripts_archive/pz_fit/fig_pz_fit.py`.*

### 111.2 The fitter solves Levy's linearised problem in polynomials orthonormal over the data, reweighted, and refines the result by maximum likelihood

**The model.** The fitted response is the instruments' (Section 111.1), with $s = jf$ in hertz:

$$
\hat{H}(f) = K\,\frac{\prod_{i=1}^{Z} (jf - z_i)}{\prod_{k=1}^{P} (jf - p_k)}\; e^{-j 2\pi f T}, \tag{449}
$$

with $Z$ zeros $z_i$ and $P$ poles $p_k$ in hertz, each real or one of a conjugate pair, a real gain $K$ and a delay
$T$. A pole at $p = -\sigma + j\beta$ has the natural frequency $\lvert p \rvert$ and $Q = \lvert p \rvert / (2\sigma)$.
Fitted directly, Eq. 449 is a nonlinear problem in the roots, which needs a start; the linear methods below give one.

**Levy's linearisation.** Writing $\hat{H} = N/D$ with polynomials $N$ of degree $Z$ and $D$ of degree $P$ and
multiplying the error by $D$ gives a problem linear in the coefficients [MP1, Eq. (10), p. 38]:

$$
\min_{N,\,D}\ \sum_{m=1}^{M} w_m \left\lvert N(x_m) - H_m\, D(x_m) \right\rvert^2,
\qquad x_m = \frac{j f_m}{f_\mathrm{s}}, \tag{450}
$$

with $w_m$ the weight of point $m$, $f_\mathrm{s}$ a frequency scale (here the geometric mean of the band's ends) and
one coefficient of $D$ fixed, which Levy chose as $D(0) = 1$ and notes is not restrictive [MP1, p. 43]. The product with
$D$ makes Eq. 450 a fit of the response weighted by $\lvert D \rvert^2$ [MP1, p. 42]: that weight grows as $f^{2P}$, so
the solution favours the top of the band, and near a peak, where $\lvert D \rvert$ is small, the error grows with
$\lvert H \rvert$; Levy's remedy was more points there [MP1, pp. 42–43].

**Sanathanan and Koerner's reweighting.** Solving Eq. 450 again with the weights divided by $\lvert D \rvert^2$ from the
previous solution removes that weight as the iteration converges [MP2; read in the authors' report, Eq. (6), p. 6]:

$$
w_m^{(i)} = \frac{w_m}{\left\lvert D^{(i-1)}(x_m) \right\rvert^2}, \qquad D^{(0)} \equiv 1. \tag{451}
$$

The first pass is Levy's. The iteration is not guaranteed to converge [MP9, Section 3.6, citing Whitfield (1987)], and
its result stays biased by the noise on $H_m$, which enters through the product $H_m D$, a bias that does not shrink as
points are added [MP10, Theorem 1 and Table I]; HP's noise correction (Section 111.1) addresses the same bias.

**The basis.** In powers of $x$, the columns of Eq. 450 differ by many orders of magnitude and the problem is
ill-conditioned: Sanathanan and Koerner had to scale their matrix [MP2, report pp. 11 and 14], Richardson and Formenti
note that a twelfth-order term at 1 kHz is about $10^{36}$ [MP4, pp. 1–2], and Figure 350 shows the condition number of
Eq. 450's matrix in powers of $x$ passing $1/\varepsilon \approx 4.5 \times 10^{15}$ of double precision at 13 poles and
13 zeros. Richardson and Formenti wrote $N$ and $D$ in polynomials orthogonal over the data points instead, $N$'s with
the weights and $D$'s with the weights times $\lvert H_m \rvert^2$, which also separates the two sets of coefficients
[MP4, Eqs. (16) to (22), pp. 8–9]; the 3562A used Chebyshev polynomials, which do not depend on the data [H9, p. 34].
Both converted the result to powers before finding the roots [MP4, p. 10; H9, p. 36], which brings the ill-conditioning
back at high orders; finding the roots in the orthogonal basis itself avoids it [MP12, p. 4, on Vold (1990)].

This plan builds the orthonormal polynomials by the Arnoldi process over the points $x_m$ and their mirror images
$\bar{x}_m = -x_m$ (with $\bar{H}_m$), so that the polynomials have real coefficients: $\phi_0$ is the constant
normalised over the points, and each $\phi_{k+1}$ is $x\,\phi_k$ with its projections on $\phi_0, \dots, \phi_k$ removed
and normalised, which is the recurrence

$$
x\,\phi_k(x) = \sum_{l=0}^{k+1} h_{lk}\,\phi_l(x), \qquad
\sum_{m} \lvert v_m \rvert^2\, \overline{\phi_l(x_m)}\, \phi_k(x_m) = \delta_{lk}, \tag{452}
$$

with $v_m = \sqrt{w_m}$ for $N$'s basis and $v_m = \sqrt{w_m}\,H_m$ for $D$'s (each with its own coefficients $h_{lk}$).
With $N = \sum c_k \phi_k$ and $D = \sum d_k \psi_k$, Eq. 450 becomes $\min \lVert \Phi c - \Psi d \rVert$, the columns
of $\Phi$ and $\Psi$ orthonormal; the best $c$ for a given $d$ is $c = \Phi^{\mathrm{H}} \Psi d$, and with
$\lVert d \rVert = 1$ the best $d$ is the right singular vector of $(I - \Phi\Phi^{\mathrm{H}})\Psi$ for its smallest
singular value. The roots of $D = \sum_{k=0}^{P} d_k \psi_k$ follow from Eq. 452 without any conversion to powers: at a
root $x^\ast$, the row $\Psi^\ast = [\psi_0(x^\ast), \dots, \psi_{P-1}(x^\ast)]$ satisfies
$x^\ast \Psi^\ast = \Psi^\ast H_P + h_{P,P-1}\,\psi_P(x^\ast)\,e_{P-1}^{\mathrm{T}}$, and
$\psi_P(x^\ast) = -\Psi^\ast d_{0:P-1}/d_P$ since $D(x^\ast) = 0$, so that

$$
x^\ast\, \Psi^\ast = \Psi^\ast \left( H_P - \frac{h_{P,P-1}}{d_P}\, d_{0:P-1}\, e_{P-1}^{\mathrm{T}} \right), \tag{453}
$$

$H_P$ being the $P \times P$ block of the $h_{lk}$, $d_{0:P-1}$ the first $P$ coefficients as a column and $e_{P-1}$ the
last unit vector: the roots are the eigenvalues of the bracket, a Hessenberg matrix with its last column changed, and
the poles in hertz are $f_\mathrm{s}$ times them. The zeros follow in the same way from $N$. The gain comes last, by
least squares with the roots fixed. Each reweighting of Eq. 451 rebuilds the bases with the new weights.

**Vector fitting.** Gustavsen and Semlyen fit partial fractions over a set of poles, relocate the poles to the zeros of
a fitted weighting function, and repeat [MP3, Eqs. (2) to (8), pp. 1052–1053]; it is Sanathanan and Koerner's iteration
in a partial-fraction basis, and the relaxed form converges in a few iterations with noise [MP5, pp. 1587–1589]. Its
basis is well conditioned, but its numerator has one zero fewer than its poles, or as many with a constant term [MP3,
Eq. (2)], so the numbers of poles and zeros cannot be set apart as the instruments set them.

**AAA.** The AAA algorithm builds a barycentric rational function point by point and stops at a tolerance, which sets
the order itself [MP6, pp. 2–8]. It fits numerators and denominators of equal degree, breaks the real symmetry unless
modified [MP6, Sections 8 and 9, p. 22], and, with noise, follows the noise: in Gosea and Güttel's test with noise of
$10^{-2}$, vector fitting reached the noise and AAA stayed one to two orders of magnitude above it [MP7, Section 5.6,
pp. 13–16]. It is therefore not compared here.

**Maximum likelihood.** For Gaussian noise of known standard deviation $\sigma_m$ on each point, the maximum-likelihood
fit minimises

$$
V = \sum_{m=1}^{M} \frac{\left\lvert H_m - \hat{H}(f_m) \right\rvert^2}{\sigma_m^2} \tag{454}
$$

over $K$, the roots and, if wanted, $T$ [MP8, Eq. (22), p. 172, with noise on the output only; MP9, Eqs. (25) to (32)].
Its result is consistent, unlike the linear methods' [MP10, Theorem 1], and it is reached by Gauss–Newton steps from a
linear fit [MP8, pp. 172–173]. The gateway already has such a solver, the trust-region least squares ported from SciPy
for the calibration's equaliser (`gateway/src/lsq_trf.h`).

![Figure 350](figures/framework_pzfit_cond.png)

*Figure 350. The condition number of Levy's design matrix (Eq. 450) in powers of $s/f_\mathrm{s}$, $f_\mathrm{s}$ the
geometric mean of the band's ends, against the order, on response B's grid (Section 111.3); past 13 poles and 13 zeros
it exceeds what double precision resolves (dashed). In polynomials orthonormal over the data (Eq. 452) it is 1. Drawing:
`scripts_archive/pz_fit/fig_pz_fit.py`.*

### 111.3 On five responses of known roots, the reweighted fit in orthonormal polynomials reaches the noise at every order up to twenty, and the refinement removes its bias at a low SNR

`pz_fit_candidates.py` fits five synthetic responses whose poles and zeros are known, each with complex Gaussian noise
of a known standard deviation $\sigma_m$ at each point:

- Response A is Section 34's: a first-order high-pass at 20 Hz times a resonance at 1 kHz with $Q = 5$, behind a delay
  of 0.25 ms, measured at 128 log-spaced points from 20 Hz to 20 kHz with a noise of 1 % of $\lvert H \rvert$ at each
  point.
- Response B is a structure's mobility with five modes between 120 Hz and 3.3 kHz and $Q$ from 25 to 50 (ten poles, nine
  zeros), measured at 400 log-spaced points from 50 Hz to 10 kHz with a noise 60 dB below the highest peak, the same at
  every point, as a stepped sine's input noise gives it.
- Response C is an eighth-order Butterworth low-pass at 1 kHz (eight poles, no zero), measured at 200 points from 20 Hz
  to 20 kHz with a noise 100 dB below the passband, so that the stopband above about 4 kHz is noise alone.
- Response D is a resonance with $Q = 50$ at 1 kHz, measured on the FRA page's default grid (100 Hz to 10 kHz in 20
  points) with and without the automatic refinement of Section 108.10, with the noise 60 dB below the peak (Section
  111.5).
- Response E has ten modes from 40 Hz to 12 kHz (twenty poles and nineteen zeros, the 35670A's largest order), measured
  at 800 points from 20 Hz to 20 kHz with a noise 60 dB below the highest peak.

Each fit is judged by its weighted residual per degree of freedom,

$$
\chi^2_\nu = \frac{2}{\nu} \sum_{m=1}^{M} \frac{\left\lvert H_m - \hat{H}(f_m) \right\rvert^2}{\sigma_m^2},
\qquad \nu = 2M - (1 + P + Z), \tag{455}
$$

which is 1 when the fit follows the points within their noise: each complex point has two real degrees of freedom and
the model $1 + P + Z$ real parameters, a conjugate pair counting two, so that the expected value of the sum in Eq. 454
is $M - (1 + P + Z)/2$ for the right model [MP8, Eq. (30), p. 174]. The other measures are the worst relative error of a
pole's natural frequency and of a pole's $Q$, and the poles and zeros in the right half-plane within a decade of the
band. Table 275 gives the results at each response's own orders, with the known delay of A entered, and Figure 351 shows
the fits of E.

*Table 275. The candidate fitters at each response's own orders: $\chi^2_\nu$ (Eq. 455, 1 at the noise), the worst
relative error of a pole's natural frequency and of a pole's $Q$, the poles and zeros in the right half-plane within a
decade of the band, the condition number $\kappa$ of the design matrix in powers, the iterations (for the refinement,
the evaluations of the residual), and the time in Python on this computer. "Powers" is Eq. 450 in powers of $x$ with
$D(0) = 1$; "orthonormal" is Eqs. 450, 452 and 453; a single pass is Levy's, "reweighted" adds Eq. 451; "+ refinement"
minimises Eq. 454 from the fitter's result. Vector fitting's numerator has one zero fewer than its poles, so it fits A
with 3 poles and 2 zeros and C with 8 and 7.*

| Response | Fitter | Poles / zeros | $\chi^2_\nu$ | Frequency error | $Q$ error | Right half-plane, poles / zeros | $\kappa$ | Iterations | Time (ms) |
|---|---|---|---|---|---|---|---|---|---|
| A | Powers, single pass | 3 / 1 | 3430 | 65 | 0.21 | 0 / 0 | $4.9 \times 10^{3}$ | 1 | 22 |
| | Powers, reweighted | 3 / 1 | 0.834 | $4.8 \times 10^{-3}$ | $6.5 \times 10^{-4}$ | 0 / 0 | 110 | 9 | 3 |
| | Orthonormal, single pass | 3 / 1 | 1800 | 35 | 0.67 | 0 / 0 | 1 | 1 | 12 |
| | Orthonormal, reweighted | 3 / 1 | 0.829 | $1.0 \times 10^{-3}$ | $3.7 \times 10^{-4}$ | 0 / 0 | 1 | 6 | 3 |
| | Reweighted + refinement | 3 / 1 | 0.829 | $1.1 \times 10^{-3}$ | $3.5 \times 10^{-4}$ | 0 / 0 | | 3 | 2 |
| | Vector fitting | 3 / 2 | 0.832 | $9.8 \times 10^{-4}$ | $4.9 \times 10^{-4}$ | 0 / 0 | | 6 | 3 |
| B | Powers, single pass | 10 / 9 | 22 500 | 7.6 | 0.66 | 2 / 4 | $3.8 \times 10^{10}$ | 1 | 3 |
| | Powers, reweighted | 10 / 9 | 0.997 | $1.9 \times 10^{-5}$ | $3.0 \times 10^{-3}$ | 0 / 0 | $1.3 \times 10^{3}$ | 13 | 15 |
| | Orthonormal, single pass | 10 / 9 | 23 500 | 2.0 | 0.67 | 0 / 0 | 1 | 1 | 6 |
| | Single pass + refinement | 10 / 9 | 0.997 | $1.9 \times 10^{-5}$ | $3.0 \times 10^{-3}$ | 0 / 0 | | 343 | 838 |
| | Orthonormal, reweighted | 10 / 9 | 0.997 | $1.9 \times 10^{-5}$ | $2.9 \times 10^{-3}$ | 0 / 0 | 1 | 7 | 16 |
| | Vector fitting | 10 / 9 | 0.997 | $1.9 \times 10^{-5}$ | $3.0 \times 10^{-3}$ | 0 / 0 | | 5 | 13 |
| C | Powers, single pass | 8 / 0 | $5.0 \times 10^{9}$ | 0.49 | 17 | 2 / 0 | $4.1 \times 10^{6}$ | 1 | 1 |
| | Powers, reweighted | 8 / 0 | 0.967 | $1.0 \times 10^{-3}$ | $4.7 \times 10^{-4}$ | 0 / 0 | 180 | 6 | 3 |
| | Orthonormal, single pass | 8 / 0 | $2.7 \times 10^{9}$ | 0.54 | 7.7 | 0 / 0 | 1 | 1 | 1 |
| | Single pass + refinement | 8 / 0 | 1.05 | $6.3 \times 10^{-3}$ | $3.4 \times 10^{-3}$ | 0 / 0 | | 400 | 323 |
| | Orthonormal, reweighted | 8 / 0 | 0.967 | $1.0 \times 10^{-3}$ | $4.7 \times 10^{-4}$ | 0 / 0 | 1 | 6 | 5 |
| | Vector fitting | 8 / 7 | 0.959 | $4.8 \times 10^{-2}$ | $1.4 \times 10^{-2}$ | 0 / 4 | | 12 | 6 |
| E | Powers, single pass | 20 / 19 | 34 700 | 260 | 1.0 | 9 / 9 | $1.8 \times 10^{29}$ | 1 | 8 |
| | Powers, reweighted | 20 / 19 | 28 500 | 77 | 1.3 | 6 / 6 | $6.5 \times 10^{20}$ | 30 | 148 |
| | Orthonormal, single pass | 20 / 19 | 36 300 | 0.97 | 1.9 | 11 / 6 | 1 | 1 | 16 |
| | Orthonormal, reweighted | 20 / 19 | 0.972 | $2.2 \times 10^{-5}$ | $2.5 \times 10^{-3}$ | 0 / 0 | 1 | 11 | 120 |
| | Reweighted + refinement | 20 / 19 | 0.972 | $2.2 \times 10^{-5}$ | $2.5 \times 10^{-3}$ | 0 / 0 | | 3 | 75 |
| | Vector fitting | 20 / 19 | 0.972 | $2.2 \times 10^{-5}$ | $2.5 \times 10^{-3}$ | 0 / 0 | | 5 | 20 |

![Figure 351](figures/framework_pzfit_twenty.png)

*Figure 351. Response E, ten modes, fitted with twenty poles and nineteen zeros by Sanathanan and Koerner's reweighting
in powers (dashed) and in polynomials orthonormal over the data (solid). The fit in powers, whose design matrix has a
condition number of $6.5 \times 10^{20}$, loses the modes below 2 kHz; the orthonormal fit follows the points within
their noise. Drawing: `scripts_archive/pz_fit/fig_pz_fit.py`.*

**A single pass of Levy's problem with plain weights is not a fit of the response.** In either basis its residual is
1800 to $5 \times 10^{9}$ times the noise, and its poles are off by up to 65 times their frequency (A's pole at 20 Hz):
the weight $\lvert D \rvert^2$ of Eq. 450 hands the fit to the top of the band, as Levy found. The 3562A's single pass,
by its designer's account, gives results close to those of the unlinearised fit because its weights, set from an
estimate of the poles before the fit, undo that weight in advance [H9, p. 35], which a reweighting does after the fact.

**The reweighting reaches the noise in 5 to 13 iterations, in an orthonormal basis at every order.** In powers it works
up to ten poles, where the reweighted matrix's condition number stays near $10^{3}$, but at twenty poles the condition
number is $6.5 \times 10^{20}$ and the fit loses the lower modes (Figure 351). In the orthonormal basis the reweighted
fit reaches the noise at every order up to twenty, with E's ten modes within $2.2 \times 10^{-5}$ in frequency and
$2.5 \times 10^{-3}$ in $Q$.

**Vector fitting matches it where its numerator has the right degree.** On B and E, with one zero fewer than poles, it
gives the same residual and the same modes in 5 iterations. Where the device has fewer zeros it must still fit $P - 1$
of them: on C it puts four of its seven zeros in the right half-plane within the band and misses the poles by 4.8 % in
frequency.

**At 40 dB and more, the refinement adds nothing to a converged reweighting; at 20 dB it removes a bias of 16 % in
$Q$.** Started from the reweighted fit, the refinement of Eq. 454 stops after 3 evaluations with the same residual;
started from a single pass, it needs 343 evaluations on B and stops unconverged after 400 on C. Table 276 repeats two
fits 50 times with fresh noise at an SNR of 20 dB. With A's relative noise of 10 %, the reweighted fit and its
refinement agree and neither is biased beyond the scatter. With D's noise the same at every point, 20 dB below the peak,
so that most points away from the resonance lie below the noise, the reweighted fit's $Q$ is 16.3 % low on average, the
noise's bias that Section 111.2 expects of the linearised fit, and the refinement's is right within its standard error
of 0.7 %. In 4 of the 50 draws the reweighting ended with no good fit, in 2 of them with two real poles instead of the
resonance; a refinement started from the response's largest peak, as the 35670A takes its starting estimates from peaks
[H15, p. 16-8], found the resonance in all 50.

*Table 276. The mean error of the resonance's natural frequency and $Q$ over 50 noise draws at an SNR of 20 dB, with its
standard error; responses A (noise 10 % of $\lvert H \rvert$, delay entered) and D (with the refinement's 74 points, the
noise 20 dB below the peak at every point).*

| Response | Fit | Draws with a resonance | Frequency error | $Q$ error |
|---|---|---|---|---|
| A | Reweighted | 50 of 50 | $(-0.2 \pm 4.2) \times 10^{-4}$ | $(+3.5 \pm 4.0) \times 10^{-3}$ |
| | + refinement | 50 of 50 | $(+0.5 \pm 4.3) \times 10^{-4}$ | $(+4.4 \pm 4.1) \times 10^{-3}$ |
| D | Reweighted | 48 of 50 | $(-2.3 \pm 4.7) \times 10^{-5}$ | $(-16.3 \pm 0.7) \times 10^{-2}$ |
| | + refinement | 48 of 50 | $(-0.8 \pm 4.4) \times 10^{-5}$ | $(-0.15 \pm 0.70) \times 10^{-2}$ |
| | + refinement, from the peak where no good fit | 50 of 50 | $(-1.7 \pm 4.2) \times 10^{-5}$ | $(-0.08 \pm 0.68) \times 10^{-2}$ |

**The time is small.** The reweighted orthonormal fit takes 3 to 120 ms in Python, the largest for twenty poles at 800
points, and the refinement 2 to 75 ms after it. Compiled code takes less, so even a climb through twenty orders (Section
111.4) stays within a few seconds. The plan's fitter is therefore Eqs. 450 to 453 with the reweighting of Eq. 451,
followed by the refinement of Eq. 454, with a second start from the largest peaks when the reweighting ends without a
good fit (D2, Section 111.10).

### 111.4 The order is found as the 35670A finds it, each fit judged against the noise of the measured points

**The test of a good fit.** The plainest test compares Eq. 455 with its spread: for the right model $\chi^2_\nu$ has the
mean 1 and the standard deviation $\sqrt{2/\nu}$, so a fit is good when

$$
\chi^2_\nu \;\le\; 1 + k \sqrt{\frac{2}{\nu}}, \tag{456}
$$

with $k$ a setting. The $\chi^2$ distribution's tail is heavier than a normal one's, so at $k = 3$ a right model fails
once in 387 fits at $\nu = 251$ (response A, where the limit is 1.27) and once in 555 at $\nu = 1560$ (response E). The
patent's test, with its weights $W_m$, is [H18, col. 17, Eqs. 57 and 58]

$$
V_0 = \sqrt{\frac{\sum_m W_m \lvert \hat{H}(f_m) - H_m \rvert^2}{\sum_m W_m \lvert H_m \rvert^2}}
\;\le\; S_0\, R, \qquad
R = \sqrt{\frac{\sum_m W_m\, \sigma_m^2}{\sum_m W_m \lvert H_m \rvert^2}}, \qquad S_0 = 2. \tag{457}
$$

With the weights $W_m = 1/\sigma_m^2$ of this plan, Eq. 457 reads
$\sum_m \lvert \hat{H} - H_m \rvert^2/\sigma_m^2 \le S_0^2 M$, that is about $\chi^2_\nu \le S_0^2 = 4$: a residual up
to twice the noise passes, the margin the patent chose for data whose noise is not all in $\sigma_m$, and raises further
when the bounds are reached without a good fit.

**The climb and the reduction.** The script climbs as the 35670A does, from one pole and one zero, both bounds at 20.
The patent's reduction lowers the numerator to a threshold computed from its Chebyshev coefficients [H18, Eqs. 59 to
62], whose meaning as printed is not certain and which has no counterpart in an orthonormal basis; the script instead
removes one zero at a time, fitting again at each order, while the fit stays good, and keeps the denominator, as the
patent does. Table 277 lists the climbs and Figure 352 draws those with the test of Eq. 456.

*Table 277. The 35670A's Max Order on responses A, B, C and E (A with its delay entered), bounds 20 and 20, the fitter
of Section 111.2 without the refinement, the zeros reduced one at a time: where the climb is first good, where it ends,
the number of fits, the time in Python, and the end's worst frequency error and $\chi^2_\nu$.*

| Response (its own orders) | Test | Good first at | Ends at | Fits | Time (ms) | Worst frequency error | $\chi^2_\nu$ |
|---|---|---|---|---|---|---|---|
| A (3 / 1) | Eq. 456, $k = 3$ | 3 / 3 | 3 / 1 | 6 | 19 | $1.0 \times 10^{-3}$ | 0.829 |
| | Eq. 457, $S_0 = 2$ | 3 / 3 | 3 / 1 | 6 | 20 | $1.0 \times 10^{-3}$ | 0.829 |
| B (10 / 9) | Eq. 456 | 10 / 10 | 10 / 9 | 12 | 358 | $1.9 \times 10^{-5}$ | 0.997 |
| | Eq. 457 | 10 / 10 | 10 / 9 | 12 | 375 | $1.9 \times 10^{-5}$ | 0.997 |
| C (8 / 0) | Eq. 456 | 8 / 8 | 8 / 0 | 16 | 171 | $1.0 \times 10^{-3}$ | 0.967 |
| | Eq. 457 | 8 / 8 | 8 / 0 | 16 | 179 | $1.0 \times 10^{-3}$ | 0.967 |
| E (20 / 19) | Eq. 456 | 20 / 20 | 20 / 19 | 22 | 2710 | $2.2 \times 10^{-5}$ | 0.972 |

![Figure 352](figures/framework_pzfit_climb.png)

*Figure 352. The 35670A's Max Order with the test of Eq. 456 and one zero fewer at a time: each fit's $\chi^2_\nu$ over
its limit, in decibels, in the order the fits are made. Each climb falls below the line at the device's number of poles,
and the reduction stops one zero below the device's. Drawing: `scripts_archive/pz_fit/fig_pz_fit.py`.*

Both tests find every response's orders: the climb is good as soon as the number of poles is the device's, with one or
more zeros too many, and the reduction removes them until one more would spoil the fit. The tests differ in the
cancellation below.

**The cancellation of pole-zero pairs.** In Fixed Order, or when the bounds stop the climb above the device's order, the
fit spends its extra roots on the noise, often as a pole and a zero close together. Table 278 fits A with 6 poles and 6
zeros: besides the device's roots, the fit has a pair of poles at 4920 Hz in the right half-plane next to a pair of
zeros at 4926 Hz, a real pole at 28.9 kHz next to a real zero at 26.3 kHz, and a pair of zeros at 105 kHz. Three rules
for the cancellation are compared. The first cancels a pole $p$ with the nearest zero $z$ of its kind when the pair's
effect on the response stays within $k_c$ times each point's relative noise; removing the pair multiplies the response
by $(jf - p)/(jf - z)$, which differs from 1 by $(z - p)/(jf - z)$, so the rule is

$$
\frac{\lvert p - z \rvert}{\lvert j f_m - p \rvert} \;\le\; k_c\, \frac{\sigma_m}{\lvert H_m \rvert}
\quad \text{at every } f_m. \tag{458}
$$

The second and third cancel a pair when the fit without it, its gain fitted again, still passes Eq. 457 or Eq. 456, the
pair doing least harm first, until none can go.

*Table 278. Response A (delay entered) in Fixed Order at 6 poles and 6 zeros, before and after the cancellation by each
rule; the resonance's pole, 999.90 Hz with $Q = 4.993$, is the same in every row.*

| Cancellation | Pairs cancelled | Ends at | $\chi^2_\nu$ |
|---|---|---|---|
| None (the fit) | | 6 / 6 | 1.14 |
| Eq. 458, $k_c = 1$ | none | 6 / 6 | 1.14 |
| Eq. 458, $k_c = 3$ | the pairs at 4.9 kHz | 4 / 4 | 0.94 |
| Kept good by Eq. 457, $S_0 = 2$ | those and the real pair at 26 to 29 kHz | 3 / 3 | 2.97 |
| Kept good by Eq. 456, $k = 3$ | the pairs at 4.9 kHz | 4 / 4 | 0.94 |

The pair at 4.9 kHz changes the response by up to 2.4 % where the noise is 1 %, so Eq. 458 keeps it at $k_c = 1$ and
removes it at $k_c = 3$; the test of Eq. 456 removes it as well. The test of Eq. 457 goes further and removes the real
pair near 27 kHz, whose effect lies at the top of the band: $\chi^2_\nu$ rises to 2.97, three times the noise, which Eq.
457's margin of $S_0^2 = 4$ lets pass. The pair of zeros at 105 kHz, five times the band's top, has no pole to cancel
and stays; Section 111.7's editing removes such a root by hand, with the gain corrected (Eq. 464).

**The settings.** The thresholds are the user's, as cases: the margin $k$ of Eq. 456 ($k = 2$, a right model failing
once in 37 to 41 fits for $\nu$ from 251 to 1560; $k = 3$, once in 387 to 555; $k = 5$, once in $2 \times 10^{5}$ or
fewer, at the cost of accepting slightly poorer fits), or $S_0$ of Eq. 457 (2 as the patent, or larger); the bounds on
the orders; and the cancellation's rule.

### 111.5 The weights and the test come from each point's noise, which the FRA already measures, and the points must resolve the resonances

**The noise of each point.** The weights $w_m = 1/\sigma_m^2$ and the tests of Eqs. 455 to 458 need the standard
deviation of each point's noise. The FRA gives each point an SNR (Section 45): the stepped sine from the scatter of its
window's segments (Section 45.2, Eq. 157), the sweeps from the noise after the impulse (Sections 45.4 and 45.6). So

$$
\sigma_m = \lvert H_m \rvert\, \max\!\left(10^{-\mathrm{SNR}_m/20},\ \epsilon\right), \tag{459}
$$

with $\mathrm{SNR}_m$ in decibels as a power ratio and $\epsilon$ a floor on the relative noise. The floor plays the
part of the 35670A's pseudo coherence [H15, p. 16-9] and of the patent's margin $S_0$: an SNR counts only the noise,
while a device's distortion, a drift of the level or a converter's ripple leave errors the SNR does not see, and with
distortion present the variance that linear theory predicts is too small [MP11, p. 35]. With no floor, a fit right to
0.01 dB would fail the test of Eq. 456 at an SNR of 80 dB. The floor is a setting, as cases: $\epsilon = 0$ (the noise
alone), $10^{-3}$ (0.009 dB and $0.06^\circ$), $10^{-2}$ (0.09 dB and $0.6^\circ$). The SR785's coherence and normalised
variance [H12, p. 2-76] measure the same quantity another way; the FRA's SNR exists for every method, with one input or
two, so the fit needs no coherence.

**The weights matter.** Table 279 fits A, whose noise is relative (1 % of $\lvert H \rvert$), and C, whose noise is the
same at every point, with three weightings: from the noise, uniform, and relative ($w_m = 1/\lvert H_m \rvert^2$, every
point alike in decibels).

*Table 279. Responses A (delay entered) and C at their own orders, the reweighted orthonormal fit, with three
weightings; the residual is judged with the true noise.*

| Response | Weights | $\chi^2_\nu$ | Worst frequency error | Worst $Q$ error |
|---|---|---|---|---|
| A (noise 1 % of $\lvert H \rvert$) | From the noise, $1/\sigma_m^2$ | 0.829 | $1.0 \times 10^{-3}$ | $3.7 \times 10^{-4}$ |
| | Uniform | 0.846 | $9.4 \times 10^{-3}$ | $1.8 \times 10^{-3}$ |
| | Relative, $1/\lvert H_m \rvert^2$ | 0.829 | $1.1 \times 10^{-3}$ | $3.1 \times 10^{-4}$ |
| C (noise the same everywhere) | From the noise | 0.967 | $1.0 \times 10^{-3}$ | $4.7 \times 10^{-4}$ |
| | Uniform | 0.967 | $1.0 \times 10^{-3}$ | $4.7 \times 10^{-4}$ |
| | Relative | $1.9 \times 10^{9}$ | 0.92 | 11 |

Each simple weighting is right for one kind of noise and wrong for the other: uniform weights let the peak dominate A
and miss its high-pass corner ninefold, and relative weights give C's stopband, which is noise alone, the largest
weights of all and wreck the fit. Weights from each point's noise are right in both.

**The points must resolve what is fitted.** The 35670A asks for at least eight spectral lines across the half-power
bandwidth of a resonance and no more than 0.2 dB from one line to the next [H15, p. 16-25], and Richardson and Formenti
list too coarse a resolution among the causes of a poor fit [MP4, p. 12]. The FRA page's default stepped sine, 20 points
from 100 Hz to 10 kHz, puts its points 26 % apart, so a resonance with $Q = 50$, whose half-power bandwidth is 2 % of
its frequency, may have none inside it. Table 280 and Figure 353 fit such a resonance (response D) on the default grid
and with the automatic refinement of Section 108.10 at its defaults (2 dB, finest spacing 1/200 of the grid's, $k = 3$).

*Table 280. Response D, a low-pass resonance with $Q = 50$ at 1 kHz, SNR 60 dB at the peak, fitted with two poles.*

| Points | Inside the half-power band | Natural frequency | $Q$ | Largest error of the fit's magnitude |
|---|---|---|---|---|
| The default grid, 20 | 0 | 999.42 Hz | 52.99 | 0.65 dB |
| With the refinement, 74 | 7 | 999.998 Hz | 49.95 | 0.006 dB |

![Figure 353](figures/framework_pzfit_grid.png)

*Figure 353. Response D on the FRA page's default grid (circles) and with the points the automatic refinement adds
(squares), each fitted with two poles; below, each fit's magnitude minus the device's. The grid has no point within the
peak's half-power band, and its fit errs by up to 0.65 dB there; with the refinement the fit is within 0.006 dB.
Drawing: `scripts_archive/pz_fit/fig_pz_fit.py`.*

The refinement places the points the fit needs: with 7 points inside the half-power band, close to the 35670A's 8, the
fitted $Q$ is within 0.1 %. A fit of a stepped sine with sharp resonances therefore wants the refinement on; the page
can say so when a fitted resonance's half-power band holds fewer points than a set number (Section 111.9).

### 111.6 A delay is entered as on the instruments, or fitted from the phase's slope

A pure delay $e^{-j2\pi fT}$ is not a ratio of polynomials. Left in the data, it is fitted as extra poles and zeros with
the zeros in the right half-plane, and the device's own roots move (Section 34.3, Figure 80). With one input the FRA's
alignment by its pilot removes the converters' own delay (Sections 24.6 and 89), and with a reference input the delay
common to both inputs cancels in the ratio, so what remains is the device's: a digital device's latency, an acoustic
path, a long cable. The instruments leave the delay to the user (Section 111.1). Section 34.3 proposed fitting it by a
scan over $T$ of about 160 fits; De Tommasi and Gustavsen estimate it as the phase in excess of the minimum phase
computed from the magnitude, then optimise it by repeated fits [MP13, Eqs. (13) and (14)]. A cheaper start is the
phase's slope over the top octave of the region, where most devices' own phase changes slowly,

$$
T_0 = -\frac{1}{2\pi}\, \frac{\mathrm{d}\varphi}{\mathrm{d}f}, \tag{460}
$$

taken as the slope of a straight line fitted to the unwrapped phase $\varphi(f)$ in radians against $f$ over that
octave; the fit is made on $H_m e^{j2\pi f_m T_0}$, and the refinement of Eq. 454 then carries $T$ as a further
parameter, as McKelvey notes a delay is easily included [MP9, Conclusions]. Table 281 compares the cases on response A.

*Table 281. Response A, its delay of 0.25 ms ignored, entered, and fitted from Eq. 460's start.*

| Delay | Poles / zeros | $\chi^2_\nu$ | Zeros in the right half-plane | Resonance | Delay found |
|---|---|---|---|---|---|
| Ignored | 3 / 1 | 6360 | 1 | 2080 Hz, $Q = 1.94$ | |
| Ignored | 3 / 3 | 5030 | 3 | 971 Hz, $Q = 9.80$ | |
| Entered, 0.25 ms | 3 / 1 | 0.829 | 0 | 999.83 Hz, $Q = 4.998$ | |
| Entered, 0.25 ms | 3 / 3 | 0.827 | 0 | 999.90 Hz, $Q = 4.995$ | |
| Fitted | 3 / 1 | 0.832 | 0 | 999.83 Hz, $Q = 4.998$ | 0.2501 ms from Eq. 460, then 0.2500 ms |

The slope alone comes within 0.04 % of the delay, and the refinement finds it to the digits shown. A device whose phase
still turns over the top octave (a resonance near the band's top, a high-order low-pass) biases Eq. 460's start; the
refinement then has to move further, and De Tommasi and Gustavsen's minimum-phase estimate or a typed start serves
instead.

### 111.7 The tables hold poles and zeros in hertz, convert to the two other forms, and synthesize over the span

**The forms.** A table holds the gain $K$, the delay $T$, the frequency scale $f_\mathrm{scale}$ and the roots, in the
pole-zero form of Eq. 449. The pole-residue form is the partial fractions of the same function [H15, p. 15-6]:

$$
K\,\frac{\prod_{i=1}^{Z} (s - z_i)}{\prod_{k=1}^{P} (s - p_k)}
= \sum_{l=0}^{Z-P} c_l\, s^l + \sum_{k=1}^{P} \frac{r_k}{s - p_k}, \qquad
r_k = K\,\frac{\prod_{i=1}^{Z} (p_k - z_i)}{\prod_{l \ne k} (p_k - p_l)}, \tag{461}
$$

for distinct poles, the polynomial part $c_l$ present only when $Z \ge P$; repeated poles need the powers
$1/(s - p_k)^n$, which the 35670A writes as such [H15, p. 15-6]. The 35670A's example checks the residue: for
$H(s) = 10^{6}(s + 600)/((s + 250)(s + 500 - 2000j)(s + 500 + 2000j))$, Eq. 461 gives at $s = -250$
$r = 10^{6} \times 350/(250^2 + 2000^2) = 86.154$, as its table does [H15, p. 15-7]. The polynomial form multiplies out
the products,

$$
K\,\frac{\prod_{i=1}^{Z} (s - z_i)}{\prod_{k=1}^{P} (s - p_k)} = K\,\frac{a_0 + a_1 s + \dots + a_Z s^Z}{b_0 + b_1 s + \dots + b_P s^P}. \tag{462}
$$

In hertz the coefficients of a twentieth-order polynomial span a range of about $f^{20}$, which is why the 35670A calls
the pole-zero form the most accurate and warns that conversions are not exact [H15, pp. 15-4 and 15-13]; the 3562A's
conversions estimate their own rounding and set terms at that level to zero [H9, p. 27]. The frequency scale divides
every root by $f_\mathrm{scale}$ and keeps the coefficients near one:

$$
K\,\frac{\prod (s - z_i)}{\prod (s - p_k)} = K'\,\frac{\prod (s' - z_i/f_\mathrm{scale})}{\prod (s' - p_k/f_\mathrm{scale})},
\qquad s' = \frac{s}{f_\mathrm{scale}}, \qquad K' = K\, f_\mathrm{scale}^{\,Z - P}. \tag{463}
$$

**Editing.** A root is added, changed or deleted in a table, a pair entered by its upper half as $a \pm bj$, as the
SR785 takes "3 j 7" [H12, p. 4-166]. Deleting a root far above the band would change the gain inside it, so the gain is
corrected as the 35670A advises [H15, p. 16-25]:

$$
K \to -\frac{K}{p}\ \text{when a pole } p \text{ is deleted}, \qquad K \to -K z\ \text{when a zero } z \text{ is deleted}, \tag{464}
$$

since $s - z \approx -z$ and $1/(s - p) \approx -1/p$ for $\lvert s \rvert \ll \lvert z \rvert, \lvert p \rvert$.

**The synthesis.** A table's response is computed at the measurement's own frequencies, so that it can be subtracted
from or divided into the measurement, and on a dense logarithmic grid for a smooth curve. The 35670A synthesizes over
the whole span after fitting a region [H15, pp. 16-17 to 16-18], which shows where the model stops holding outside the
region.

### 111.8 The fit belongs in the gateway, beside the filter editor's design

The fit could run in the gateway or in the page's script (Figures 354 and 355). Section 34.5 weighed the same two places
when the gateway was in Python. Since then the gateway has been written in C++ and holds most of the numerical parts the
fit needs: the trust-region least squares ported from SciPy (`gateway/src/lsq_trf.h`, `lsq_trf`), a thin singular value
decomposition (`lsq_svd`), polynomial roots by the Aberth–Ehrlich iteration (`gateway/src/filter_design.h`,
`poly_roots`) and LAPACK's $2 \times 2$ eigenvalue step (`gateway/src/genfilter_design.cpp`). It lacks the eigenvalues
of a general real matrix, which Eq. 453 needs; a port of the Hessenberg QR algorithm from EISPACK (`hqr`, in the public
domain) or from LAPACK (`dhseqr`, under a BSD licence) supplies them in a few hundred lines. The filter editor's design
already runs this way: the page sends its blocks, a worker thread of the gateway designs them and replies with the
response and the roots (`genfilter_view`, Section 32.6).

![Figure 354](figures/framework_pzfit_gateway.png)

*Figure 354. Suggested: the page sends a measurement with each point's noise and the fit's settings; a worker thread of
the gateway fits it and replies with the table, the climb and the synthesized curve; the gateway's checks run the fitter
in C++. Drawing: `scripts_archive/pz_fit/fig_pz_fit.py`.*

![Figure 355](figures/framework_pzfit_page.png)

*Figure 355. The alternative: the page's script fits the measurement it holds in a Web Worker, with no message, the
eigenvalues and the singular value decomposition from ml-matrix and the least squares written in JavaScript (Section
111.13), and checks in Node apart from the gateway's. Drawing: `scripts_archive/pz_fit/fig_pz_fit.py`.*

In the gateway the page sends the measurement it shows (the frequencies, $H_m$ and each point's SNR; 1000 points make
about 80 kB of JSON) with the fit's settings, and the gateway replies with the table, the sequence of the climb, the
residual and the synthesized curve. The fit then serves the FRA page, the Python library and the program interface
(Section 50) alike, and its checks run in C++ beside the gateway's others. In the page the fit needs no message, but the
page's script must carry its own linear algebra (the bases of Eq. 452, a singular value decomposition, eigenvalues and
the refinement's solver), which nothing else in the page needs, and its checks run in Node, apart from any fit a script
outside the page wants. Section 111.13 looks at the libraries the page could take these from.

### 111.9 The FRA page gains a curve-fit panel, the synthesized curves on its plots, and the map of the roots

The FRA page would gain a panel, "Curve fit", beside "Limits" and "Impulse gate", or a non-modal dialog opened from the
measurements' list (D11). Its controls, each explained behind an info icon and kept terse:

- the measurement to fit, which is the one picked last in the measurements' list;
- the region, which is the whole span or from and to, typed or taken from the plot's cursors;
- the order, which is Max Order with the bounds for poles and zeros, or Fixed Order with the numbers;
- the weights, from the noise, uniform or relative, and the floor $\epsilon$ of Eq. 459;
- the delay, which is none, entered or fitted;
- the fixed poles and zeros, typed as in the table;
- the buttons Fit, Synthesize and Copy to the other table, and the table's form (pole-zero, pole-residue, polynomial);
- a status line of fixed size, which gives the orders reached, $\chi^2_\nu$, and why a fit stopped (good, bounds
  reached, no points in the region).

The table lists each root on one line, a pair as $a \pm bj$ as the instruments do, with its natural frequency and $Q$
beside it, as the filter editor's list of roots does (`frontend/web/polezero.js`); roots more than a decade outside the
region are dimmed, since the data hardly determine them (Section 34.4). The synthesized response is drawn over the
measurement on the magnitude, phase and group-delay plots, and the roots on the map of `polezero.js` in the s-plane with
a logarithmic radius. When a fitted resonance's half-power band holds fewer than a set number of points, the status line
says so and suggests the automatic refinement (Section 111.5). The synthesized curve could also become an entry of the
measurements' list, as the 35670A stores it in a data register [H15, p. 15-29], so that it can be marked as the
reference, divided into another measurement, exported and kept (D10). The fit's settings are kept with the FRA page's
other settings in the gateway and in presets (Section 86), as the automatic refinement's are (Section 108.10).

### 111.10 The decisions left to the user

Table 282 lists the decisions, each with its cases, what each does, and a suggestion where the section's numbers support
one; the thresholds of Eqs. 456 to 459 are stated as cases without a suggestion.

*Table 282. The decisions of the curve fit, their cases and what each does; the suggestion is a suggestion only.*

| Decision | Cases | What each does | Suggestion |
|---|---|---|---|
| D1. Where the fit runs | (a) the gateway, in C++ (Figure 354); (b) the page, with ml-matrix for the eigenvalues and the singular value decomposition and the least squares written in JavaScript (Figure 355, Section 111.13); (c) the page, with Pyodide's NumPy and SciPy | (a) one fit for the page, the REST interface and the Python library, checked in C++, with a message each way and a port of the Hessenberg QR eigenvalues; (b) no message and a small MIT library, but the least squares written in JavaScript, a Web Worker, and the fit for the page alone; (c) the least numerical code, at about 29 MB loaded and some seconds to start | (a) if programs other than the page are to fit; (b) for the page alone |
| D2. The fitter | (a) the reweighted orthonormal fit, then the refinement of Eq. 454 every time, with a second start from the largest peaks when the reweighting ends without a good fit; (b) the same with the refinement only when a delay or fixed roots are fitted; (c) vector fitting, then the refinement | (a) unbiased at a low SNR (Table 276) for a few milliseconds more; (b) keeps the 16 % bias of Table 276 at 20 dB; (c) cannot set the zeros apart from the poles (Table 275, C) | (a) |
| D3. The largest orders | (a) 20 poles and 20 zeros, as the 35670A and the SR785; (b) 40 and 40, as the 3562A | (a) the instruments' size, a climb of at most 20 fits and a reduction of at most 20 more; (b) more modes at once, with more points needed (at least as many as parameters) and a climb twice as long | (a) |
| D4. The test of a good fit | (a) Eq. 456 with the margin $k$ (cases: 2, 3, 5); (b) Eq. 457 with $S_0$ (cases: 2, as the patent, raised when the bounds are reached without a good fit; or larger) | Both find the orders of Table 277; (b) also cancels the pair that raises $\chi^2_\nu$ to 2.97 in Table 278 | (a) as the test; the margin is the user's |
| D5. The reduction after a good fit | (a) one zero fewer at a time, each fitted again, while the fit stays good; (b) none, the climb's orders kept | (a) ends at the device's zeros in Table 277 for up to 20 fits more; (b) keeps the extra zeros, which then lie where the data are silent | (a) |
| D6. The cancellation | (a) a pair whose removal keeps the fit good by the chosen test; (b) Eq. 458 with $k_c$ (cases: 1, 3); (c) none, pairs deleted by hand | (a) and (b) at $k_c = 3$ remove the noise's pair in Table 278; (b) at $k_c = 1$ keeps it; (c) leaves it to the user, as the SR785 does | (a), in Max Order and as a button in Fixed Order |
| D7. The weights | (a) from each point's SNR (Eq. 459) with the floor $\epsilon$ (cases: 0, $10^{-3}$, $10^{-2}$), uniform and relative selectable; (b) uniform only, as a read-back measurement on the SR785 | (a) right for both kinds of noise in Table 279; (b) misses A's corner ninefold | (a); the floor is the user's |
| D8. The delay | (a) entered only, as the instruments; (b) entered, or fitted from Eq. 460's start by the refinement | (a) the user must know the delay; (b) finds Table 281's 0.2500 ms, with a typed start where the phase still turns at the top | (b) |
| D9. The tables | (a) each measurement keeps its own fit, and two free tables as on the SR785 take typed or copied models; (b) the SR785's two tables only, the fit going to the first; (c) the 35670A's curve-fit table and one synthesis table | (a) a fit travels with its measurement and two models can be compared; (b) and (c) keep one fit at a time, as the instruments did | (a) |
| D10. The synthesized curve | (a) drawn over the measurement only; (b) also an entry of the measurements' list | (b) lets a model be the reference, be divided into a measurement and be exported, as the 35670A's data register did | (b) |
| D11. Where the controls sit | (a) a "Curve fit" panel on the FRA page beside "Limits"; (b) a non-modal dialog opened from the measurements' list | (a) always in view, a longer page; (b) out of the way, movable, opened when needed | (a) |
| D12. The forms and the map | (a) the three forms of Eqs. 461 to 463 with the frequency scale, and the roots on the map of `polezero.js`; (b) the pole-zero form only, the others exported | (a) everything the instruments offer; (b) less to build, the conversions only in files | (a) |
| D13. The z domain | (a) $s$ only, as the 35670A and the SR785; (b) $s$, and a table converted to $z$ by the bilinear transform with prewarping or by impulse invariance, for the filter editor; (c) also a fit in $z$, as the 3563A | (a) the features of the two instruments the user named; (b) lets a fitted model become a generator or input filter (Sections 31 and 32); (c) fits a digital device in its own terms, with a region below half its sample frequency and poles that may lie outside the unit circle [H16, pp. 16-26 and 16-30] | (a), with (b) as a later step |

### 111.11 The checks when it is built

The fitter in C++ is checked against `pz_fit_candidates.py`, which writes it again in Python: on responses A to E with
fixed noise, the roots within $10^{-9}$ relative of the script's, the climbs of Table 277 fit for fit, the cancellations
of Table 278, and the bias of Table 276 within its standard error. The eigenvalue routine is checked on companion
matrices of polynomials with known roots and against NumPy's on random Hessenberg matrices. The conversions are checked
on the 35670A's examples: the residue 86.154 of Eq. 461 [H15, p. 15-7] and the pole at $-6.28318$ with a frequency scale
of 0.159155 equal to a pole at $-1$ Hz [H15, p. 15-21]. The message's refusals are checked: orders beyond the bounds, a
region with fewer points than parameters, no SNR. The page's panel, table and overlay are checked in Node with the page
checks' stand-ins. Then a loopback through the generator's filter (Section 31), as Section 34.7 proposed: a peaking
section at 1 kHz with $Q = 5$ and +12 dB on the FRA's slot, measured through a cable with the refinement on, whose poles
and zeros are known from the section and should come back within the bilinear transform's warping at 1 kHz. The digital
section's response at $f$ is an analog one's at $(f_s/\pi)\tan(\pi f/f_s)$, and $\tan x \approx x\,(1 + x^2/3)$, so the
warping is about $(\pi f_0/f_s)^2/3 = 0.14$ % at 48 kHz (Section 34.7 gave $(\pi f_0/f_s)^2 = 0.4$ %, three times too
large). Then a real device, a filter or an amplifier, against its own model.

### 111.12 The first decisions: the fitter, the orders, the tests, the reduction, the cancellation, the weights and the delay; where the fit runs waits for a look at JavaScript's libraries

The user answered seven of the decisions of Table 282 and asked for D1 to be examined further.

- D2 is (a): the reweighted fit in orthonormal polynomials, followed every time by the maximum-likelihood refinement of
  Eq. 454, with a second start from the largest peaks when the reweighting ends without a good fit.
- D3 is (a): at most 20 poles and 20 zeros.
- D4 is a setting rather than a choice: the fit's settings offer both tests, Eq. 456 with its margin $k$ and Eq. 457
  with its $S_0$, and the user picks the test and its value.
- D5 is (a): after a good fit, one zero fewer at a time, each fitted again, while the fit stays good.
- D6 is (a): a pole-zero pair is cancelled when the fit without it still passes the chosen test, in Max Order and as a
  button in Fixed Order.
- D7 is (a) with the floor $\epsilon$ of Eq. 459 at 0 by default: the weights come from each point's SNR alone, uniform
  and relative weights are selectable, and the floor is a setting.
- D8 is (b): the delay is none, entered, or fitted from Eq. 460's start by the refinement.

D1 stays open: before choosing between the gateway and the page, the user asked whether ready-made linear-algebra
routines exist in JavaScript, which Section 111.13 examines. D9 to D13 remain to be answered.

### 111.13 JavaScript offers the eigenvalues and the singular value decomposition, but no sound least-squares solver for a plain page

Before choosing where the fit runs (D1), the user asked whether ready-made linear-algebra routines exist in JavaScript.
A fit in the page needs the eigenvalues of a general real matrix of up to about 45 rows (Eq. 453), the singular value
decomposition of a tall real matrix of up to about 5000 rows and 45 columns (the solution of Eq. 452), a nonlinear
least-squares solver for about 45 parameters and 5000 residuals (Eq. 454), and complex arithmetic. The pages load plain
scripts, without a bundler or modules (`frontend/web/fra.html`), and the project is under the MIT licence, so a library
must ship a file a script tag can load, under a licence that allows it in the project. The libraries' documentation,
source files and issue trackers were read on the web on 20 December 2026; nothing was installed or run. The page already
holds each point's SNR with each measurement (`snrValues` in `frontend/web/fra.js`), so the weights need nothing from
the gateway.

**ml-matrix covers the eigenvalues and the singular value decomposition.** It is MIT-licensed and maintained (version
6.15.1, October 2026), and its browser file `matrix.umd.js` (70 407 bytes, about 17 kB compressed) defines a global
`mlMatrix` [JS1]. Its `EigenvalueDecomposition` is JAMA's port of EISPACK's reduction to Hessenberg form and Francis
double-shift QR (`orthes`, `hqr2`), returning the real and imaginary parts of the eigenvalues, with no balancing step
and no limit on the iterations [JS1, `src/dc/evd.js`]; its own tests of a nonsymmetric matrix are a 3 × 3 and a 2 × 2.
Its `SingularValueDecomposition` is LINPACK's Golub–Kahan routine as JAMA ported it, which serves a tall matrix and
computes the right singular vectors alone on request [JS1, `src/dc/svd.js`].

**No plain-script package offers a sound least-squares solver.** The only Levenberg–Marquardt that loads from a script
tag is version 4 of `ml-levenberg-marquardt` inside the maintainers' "ML" bundle (274 kB); it forms and inverts the
normal equations, which squares the condition number, keeps no rejected step, stops only on an absolute sum of squares,
and differentiates with a fixed step of 0.1; version 5 improves some of this but ships only as an ES module [JS2]. Other
packages offer quasi-Newton or simplex minimisers without the least-squares structure, or are under the GPL.

**Pyodide brings NumPy and SciPy into the page.** It loads from a script tag and gives LAPACK's eigenvalues and singular
value decomposition and SciPy's `least_squares`, so the fit of `pz_fit_candidates.py` would run nearly as written, at
the cost of about 29 MB loaded at first use, a start of some seconds, and files to serve from the gateway if the program
is to work without the internet [JS3].

**The others fall short.** mathjs computes the eigenvalues of a general matrix since version 9.4 (2021), but by
explicitly shifted QR with a full dense QR at every sweep, which its documentation calls not high-precision, and it has
no singular value decomposition [JS4]. numeric.js has both, but its last release was in 2012 and its singular value
decomposition has open bugs [JS5]. stdlib's LAPACK has no driver routine yet, neither `dgeev` nor `dgesvd` [JS7]. Eigen
compiled to WebAssembly (1 MB) needs a shim to load from a script tag and its memory freed by hand [JS8]. A JavaScript
translation of reference LAPACK, with `dgeev` (with balancing) and `dgesvd`, appeared in December 2026, ships ES modules
only and is labelled experimental by its author [JS6].

Table 283 sets out what each place for the fit takes from a library and what it must write. In every place the fit's own
logic is written once: the bases of Eq. 452 (complex arithmetic in pairs of arrays), the climb, the reduction, the
cancellation, the forms of Eqs. 461 to 463 and the synthesis. A fit in the page also has to run in a Web Worker, which
loads `matrix.umd.js` with `importScripts`, so that a climb of a few seconds does not stall the page and a decomposition
that does not converge can be stopped; and EISPACK's balancing (`balanc`, about 40 lines) is worth adding before the
eigenvalues, which ml-matrix leaves out.

*Table 283. What each place for the fit takes from a library and what it must write; the fit's own logic (bases, climb,
reduction, cancellation, forms, synthesis) is written in all three.*

| Place | From a library | Written for the fit | Other costs |
|---|---|---|---|
| (a) The gateway, C++ | The project's own least squares (`lsq_trf`), singular value decomposition (`lsq_svd`) and roots (`poly_roots`) | The eigenvalues of a general matrix (a port of EISPACK's `hqr` or LAPACK's `dhseqr`, a few hundred lines); the message each way | One fit for the page, the REST interface and the Python library; a message each way |
| (b) The page, with ml-matrix | Eigenvalues and singular value decomposition, ml-matrix (MIT, about 17 kB compressed) [JS1] | The least squares (a port of the gateway's `lsq_trf` to JavaScript, or a Levenberg–Marquardt on ml-matrix's decomposition); balancing; the Web Worker | The first third-party script the pages load, kept with its licence as the fonts are; the fit only in the page |
| (c) The page, with Pyodide | NumPy and SciPy, everything numerical [JS3] | The exchange of arrays between the page and Python; the fit of `pz_fit_candidates.py` adapted | About 29 MB loaded at first use and served by the gateway for offline use; a start of some seconds |

### 111.14 The curve fit as decided: in the gateway, s only, each fit kept with its measurement, the controls in a dialog

The user answered every decision of Table 282: D2 to D8 in Section 111.12, then D1 after Section 111.13's look at
JavaScript's libraries, D9 to D13, and the default of D4's test. Table 284 lists the answers, and the design that
follows from them is this.

**Where the fit runs.** The fit runs in the gateway, in C++, on a worker thread, as the filter editor's design does
(Section 32.6). The page sends a request with the measurement it shows (the frequencies, $H_m$ and each point's SNR,
which it already holds) and the fit's settings, and the gateway replies with the table, the sequence of the climb, the
residual and the synthesized curve. The eigenvalues of Eq. 453 come from a port of EISPACK's `hqr` (in the public
domain) or of LAPACK's `dhseqr` (under a BSD licence), preceded by EISPACK's balancing (`balanc`), beside the gateway's
existing `lsq_svd` and `lsq_trf`. The fit then also serves the REST interface and the Python library.

**The fit.** Each fit solves Levy's problem in polynomials orthonormal over the data (Eqs. 450 to 453), reweighted by
Eq. 451 until the poles stop moving, and then refines it by maximum likelihood (Eq. 454, with `lsq_trf`) every time;
when the reweighting ends without a good fit, the refinement starts a second time from the largest peaks of the
response, and the better of the two is kept. The weights come from each point's SNR (Eq. 459) with the floor $\epsilon$
a setting, 0 by default; uniform and relative weights can be chosen instead. The delay is none, entered, or fitted,
starting from the phase's slope over the top octave (Eq. 460) and refined with the roots.

**The order.** At most 20 poles and 20 zeros. Max Order, the default, climbs from one pole and one zero within the
bounds; a fit is good by the test chosen in the settings, Eq. 456 with its margin $k$ (3 by default) or Eq. 457 with its
$S_0$ (2, as the patent); after a good fit one zero fewer is tried at a time, each fitted again, while the fit stays
good, the denominator kept; then a pole and a zero are cancelled together while the fit without them stays good. Fixed
Order fits the numbers given and offers the cancellation as a button. Poles and zeros the user enters as fixed are kept.

**Tables and the synthesized curve.** Each measurement keeps its own fit: its table and the settings that made it. Two
free tables, as the SR785's, take models typed in or a fit copied into them with "Copy to table 1" and "Copy to table
2", to be edited by hand; any table is shown in pole-zero, pole-residue or polynomial form with its gain, delay and
frequency scale (Eqs. 461 to 463), and a root deleted far from the band corrects the gain (Eq. 464). A table's response
is drawn over the measurement on the magnitude, phase and group-delay plots and is also added to the measurements' list
as an entry of its own, marked as synthesized with the table that made it, so that it can be the reference, divide a
measurement, be exported and kept. The roots are drawn on the map of `polezero.js` in the s-plane. There is no $z$
domain: no fit in $z$ and no conversion of a table to $z$.

**The controls.** The fit's controls sit in a non-modal dialog opened from the measurements' list, which opens with
`show()` and closes with Escape and Close, as the program's other settings dialogs do. It holds the setup of Section
111.9, the table, the buttons, and a status line of fixed size; each control is explained behind an info icon. The fit's
settings are kept with the FRA page's other settings in the gateway and in presets (Section 86), and the request and the
reply are written into `interfaces.md` when they are built.

*Table 284. The decisions of Table 282 as the user answered them.*

| Decision | Answer |
|---|---|
| D1. Where the fit runs | (a) the gateway, in C++ |
| D2. The fitter | (a) the reweighted orthonormal fit, then maximum likelihood every time, a second start from the peaks |
| D3. The largest orders | (a) 20 poles and 20 zeros |
| D4. The test of a good fit | Both tests as a setting; Eq. 456 with $k = 3$ by default |
| D5. The reduction | (a) one zero fewer at a time while the fit stays good |
| D6. The cancellation | (a) a pair whose removal keeps the fit good; a button in Fixed Order |
| D7. The weights | (a) from each point's SNR, the floor $\epsilon$ a setting with 0 by default |
| D8. The delay | (b) none, entered, or fitted |
| D9. The tables | (a) each measurement's own fit, and two free tables a fit can be copied into |
| D10. The synthesized curve | (b) also an entry of the measurements' list |
| D11. Where the controls sit | (b) a non-modal dialog |
| D12. The forms and the map | (a) the three forms with the frequency scale, and the map |
| D13. The z domain | (a) $s$ only |

**The order of the build.** First the gateway's numerics: the eigenvalues with balancing, the bases, the reweighting,
the refinement, the climb, the reduction and the cancellation, checked against `pz_fit_candidates.py` on responses A to
E (Section 111.11). Then the request and the reply, the dialog and the table. Then the two free tables, the three forms,
the synthesis and the measurement entry. Then the presets and the exports, and last the loopback through the generator's
filter and a real device.

### 111.15 The curve fit as built: the gateway fits as the Python reference does, to rounding, and the FRA page keeps each measurement's fit

The curve fit decided in Section 111.14 is built: the fit in the gateway, its request and reply among the FRA page's
messages (`interfaces.md`, Section 13.8), and the page's dialog. This section says what was built, what the build chose
where Section 111.14 left a detail open, how it was checked, and what is left.

**The gateway makes the fit.** `gateway/src/pz_fit.cpp` holds it. The eigenvalues of the confederate matrices of Eq. 453
come from ports of EISPACK's `balanc`, `elmhes` and `hqr` [MP14], whose loops, convergence test, exceptional shifts and
limit of $30n$ iterations the port keeps; the radix of the balancing is 2 where EISPACK's is 16, since both scale
exactly in binary arithmetic and 2 balances in finer steps. The bases of Eqs. 450 to 452 come from Arnoldi's process
over the points mirrored to $-f$, reweighted by Eq. 451 until no pole moves by more than $10^{-9}$ of its modulus, in 30
passes at most, as `pz_fit_candidates.py` did. The refinement of Eq. 454 eliminates the gain, which for each set of
roots is its weighted least-squares value, and moves the roots in units of $f_s$ within $\pm 10^4$, a pair's imaginary
part from 0; `lsq_trf` stops at SciPy's tolerances of $10^{-8}$ or after 100 evaluations. The fit that ends Max Order's
climb without a good fit, and a fit of Fixed Order, are refined a second time from the largest peak when their
reweighted start is not good, and the better of the two is kept (way (b) below); the climb's other fits and the zeros'
reduction keep the reweighted start alone. A Refine (below) runs the refinement alone, from roots the page gives, at
their orders, with no reweighted fit, no climb and no second start. The tests of Eqs. 456 and 457, Max Order's climb,
the zeros reduced one at a time, the cancelled pairs, Fixed Order, the weights, the delay and the fixed roots follow
Section 111.14. `gateway/src/fra_fit.cpp` answers the page's request on a task of its own, with the gateway's lock
released and a progress message after each fit.

**The refinement's Jacobian is computed, not differenced.** With $q_m$ the model's shape at point $m$ (Eq. 449 with
$K = 1$), $N = \sum_m w_m \operatorname{Re}(\bar{q}_m H_m)$, $D = \sum_m w_m \lvert q_m \rvert^2$ and $K = N/D$, the
residual $r_m = \sqrt{w_m}\,(H_m - K q_m)$ has the derivatives

$$
\frac{\partial r_m}{\partial x_j} = -\sqrt{w_m}\,\left(\frac{\partial K}{\partial x_j} + K g_{mj}\right) q_m, \qquad
\frac{\partial K}{\partial x_j} = \frac{1}{D} \sum_m w_m \operatorname{Re}\left(\overline{q_m g_{mj}}\, H_m\right)
- \frac{2K}{D} \sum_m w_m \lvert q_m \rvert^2 \operatorname{Re} g_{mj}, \tag{465}
$$

where $g_{mj} = \partial \ln q_m / \partial x_j$ for the parameter $x_j$, a root in units of $f_s$ or the delay times
$f_s$, at $s_m = j f_m$:

$$
g_{mj} = \begin{cases}
-\epsilon f_s / (s_m - r) & \text{for a real root } r, \\
-\epsilon f_s \left[ 1/(s_m - r) + 1/(s_m - \bar{r}) \right] & \text{for the real part of a pair } r, \bar{r}, \\
j \epsilon f_s \left[ 1/(s_m - \bar{r}) - 1/(s_m - r) \right] & \text{for its imaginary part}, \\
-j 2 \pi f_m / f_s & \text{for the delay},
\end{cases} \tag{466}
$$

with $\epsilon = +1$ for a zero and $-1$ for a pole. The real and imaginary parts of Eq. 465 make the rows of the
Jacobian. `lsq_trf` takes it where SciPy's `least_squares` takes a callable `jac`, at the start and after each step
taken; the calibration's equaliser keeps the forward differences, and its check is unchanged (0 of 124 failed). The
Jacobian agrees with SciPy's central differences within $3 \times 10^{-7}$ to $3 \times 10^{-6}$ of its largest entry on
responses A and B (`scripts_archive/pz_fit/pzfit_jacobian_check.py`), which is the error of the differences themselves.
With it the climb of response E took 5.3 s in the gateway rather than 8.4 s with forward differences, both with the
second start at every fit (way (a) below), and the gateway's path stays with the Python reference's to about $10^{-14}$,
where with forward differences a step's score parted by up to $5.5 \times 10^{-3}$.

**The gateway agrees with the Python reference to rounding.** `scripts_archive/pz_fit/pzfit_reference.py` is the same
algorithm in Python, function by function, with the eigenvalues from NumPy and the refinement from SciPy's
`least_squares` on the path that `lsq_trf` ports. It writes `gateway/checks/data/pzfit_reference.json`: responses A to E
of Section 111.3 with each point's SNR, ten test matrices with NumPy's eigenvalues, the reweighted fit of A, B, C and E
at their own orders, and the whole fit for fourteen settings and three Refines. `gateway/checks/pzfit_check.cpp`
compares the gateway with it: the eigenvalues within $10^{-10}$ of the largest modulus, the climb's fits and its outcome
exactly, each step's score within 5 % of the scatter of $\chi^2_\nu$ itself, $\sqrt{2/\nu}$, then $\chi^2_\nu$ within
$10^{-4}$, the fitted response within 1 % of each point's noise, and the roots within a decade of the region within
$10^{-4}$ of their modulus; then the request and the reply of `interfaces.md`, Section 13.8, and the interface's rules.
Table 285 gives the fits. In release on Windows 0 of 324 checks failed
(`research_records/pz_fit/pzfit_check_release_windows.txt`), in debug with `--quick`, which leaves out the twenty-pole
climb, 0 of 310, and on the Linux test computer, built with GCC 13.3 for release, 0 of 324, where all 39 gateway check
programs, the 11 engine diagnostics and the 29 page checks passed without a warning, among them `engine_link_check`,
`recorder_check` and `rec_trigger_check`, which on Windows could not run beside the engine there; the climb of E takes
3.7 s on that computer. The agreement is far closer than the tolerances: the fitted responses differ by
$2 \times 10^{-15}$ to $4 \times 10^{-9}$ of the noise and the roots by at most $1.3 \times 10^{-12}$ of their modulus.
Only two fits differ in a score, both where a refinement stops at its 100 evaluations in a flat valley of Eq. 454: Fixed
Order 6/6 on A, whose nearly cancelling pairs make the valley, by $2.4 \times 10^{-3}$, and the steps of C's climb with
more zeros than the data need, 8/8 to 8/3, by $6.7 \times 10^{-4}$ (`scripts_archive/pz_fit/pzfit_nfev_census.py`,
`--case C` and `--case A66`).

*Table 285. The fit as built against the Python reference on responses A to E (Section 111.3), with the second start of
way (b) below, and three Refines: the outcome, the fits made, the free poles and zeros kept and the poles cancelled,
$\chi^2_\nu$, the largest difference of the gateway's fitted response from the reference's in units of each point's
noise, and the time of the gateway (release, Windows) and of the reference. The delay is entered as 0.25 ms on A unless
the row says otherwise.*

| Response and setting | Outcome | Fits | Poles / zeros | Cancelled | $\chi^2_\nu$ | Response difference | Gateway | Python |
|---|---|---|---|---|---|---|---|---|
| A | Good | 6 | 3 / 1 | 0 | 0.8294 | $3.4 \times 10^{-14}$ | 4 ms | 50 ms |
| A, delay fitted | Good | 6 | 3 / 1 | 0 | 0.8316 | $8.8 \times 10^{-14}$ | 8 ms | 135 ms |
| A, test of Eq. 457 | Good | 6 | 3 / 1 | 0 | 0.8294 | $3.4 \times 10^{-14}$ | 4 ms | 41 ms |
| A, Fixed Order 6/6 with the cancellation | Fixed Order | 1 | 3 / 3 | 3 | 0.8275 | $4.4 \times 10^{-9}$ | 11 ms | 104 ms |
| A, region 100 Hz to 10 kHz | Good | 6 | 3 / 1 | 0 | 0.8737 | $4.4 \times 10^{-14}$ | 2 ms | 34 ms |
| A, a fixed pole at -20 Hz | Good | 4 | 2 / 1 | 0 | 0.8263 | $6.5 \times 10^{-14}$ | 1 ms | 22 ms |
| A, uniform weights, Fixed Order 3/1 | Fixed Order | 1 | 3 / 1 | 0 | 0.9035 | $5.0 \times 10^{-14}$ | 0 ms | 4 ms |
| A, floor 2 % | Good | 6 | 3 / 1 | 0 | 0.2073 | $8.0 \times 10^{-14}$ | 4 ms | 42 ms |
| A, no SNR, Fixed Order 3/1 | Fixed Order | 1 | 3 / 1 | 0 | – | $4.4 \times 10^{-13}$ of $\lvert H \rvert / 1000$ | 1 ms | 6 ms |
| B | Good | 12 | 10 / 9 | 0 | 0.9967 | $7.6 \times 10^{-13}$ | 314 ms | 1016 ms |
| C | Good | 16 | 8 / 0 | 0 | 0.9666 | $1.1 \times 10^{-10}$ | 151 ms | 825 ms |
| A, relative weights, Fixed Order 3/1 | Fixed Order | 1 | 3 / 1 | 0 | 0.8295 | $1.1 \times 10^{-13}$ | 0 ms | 5 ms |
| D, Fixed Order 2/0 | Fixed Order | 1 | 2 / 0 | 0 | 0.6008 | $2.2 \times 10^{-15}$ | 0 ms | 3 ms |
| E | Good | 22 | 20 / 19 | 0 | 0.9718 | $7.6 \times 10^{-12}$ | 3234 ms | 5273 ms |
| A, Refine from the 6/6 fit with its two extra zeros removed | Refined | 1 | 3 / 1 | 0 | 0.8294 | $8.2 \times 10^{-14}$ | 0 ms | 2 ms |
| A, Refine with the delay fitted from 0.245 ms | Refined | 1 | 3 / 1 | 0 | 0.8316 | $5.6 \times 10^{-14}$ | 0 ms | 3 ms |
| E, Refine from its fit with its highest pair removed | Refined | 1 | 18 / 19 | 0 | 1612.6411 | $1.6 \times 10^{-11}$ | 54 ms | 130 ms |

**Where the time goes.** A fit is cheap: each of A's fits in Table 285 takes at most 11 ms in the gateway, B's climb 0.3
s and C's 0.15 s. With the second start at every fit whose reweighted fit is not good, way (a) below, the twenty-pole
climb of E took 5.3 s, and Figure 356 shows where it went. At every order below twenty the reweighted fit cannot be
good, so the second start from the largest peak ran, and from that start, one pair and real poles for a response of ten
modes, the refinement used all its 100 evaluations: 19 of E's 22 fits ran such a start, 18 of them to the limit, and the
second starts took 4.9 s of the 7.5 s the refinements took in Python. Each evaluation's cost grows with the points, so
in proportion a gated impulse response's 1800 points would have made the same climb about 2.3 times as long, some 12 s.
Three ways were open, and the build first kept the first, as Section 111.14 decided:

- (a) the second start at every fit whose reweighted fit is not good, as now: a fit at a low SNR whose reweighting fails
  is refined from the peak at whatever order the climb has reached (Table 276), and a long climb costs about twice the
  time;
- (b) the second start only for the fit that ends the climb, and in Fixed Order: one refinement more in all, but where
  at the right order only the peak's start would make the fit good, as in Table 276's draws whose reweighting failed,
  the climb goes on to a higher order;
- (c) the second start with a budget of 30 evaluations: the starts that converge need fewer (28 at 2/2 in Figure 356),
  and the second starts' share falls by about two thirds.

The user first kept (a), since the order stays in the user's hands: Fixed Order fits exactly the numbers of poles and
zeros typed, so one pole fewer than Max Order found is one number changed and Fit, and a pole can be deleted by hand in
a free table, with Eq. 464's correction of the gain when it lies more than ten times above the band. Then the user chose
(b), since a fit of twenty poles is hard without a good start, whatever its second start: the second start now runs
where it can change the outcome, for the closest fit that ends a climb without a good fit and for Fixed Order, and when
it makes that fit good, the zeros are reduced and the pairs cancelled as for any good fit. A start the user gives, a
table edited by hand, is fitted again with Refine (below). The climb of E now takes 3.2 s in the gateway rather than 5.3
s (release, Windows; Table 285) and 3.7 s on the Linux test computer rather than 6.2 s; in Python 5.3 s, and run back to
back on the same PC 5.6 to 6.3 s against 11.1 to 11.3 s with (a). Its fits and outcome are those of (a), as are every
other setting's in Table 285: every climb there ends good and so runs no second start, and the rows of Fixed Order run
it as before.

![Figure 356](figures/framework_pzfit_census.png)

*Figure 356. Response E's climb with Max Order (ten modes, 800 points, Section 111.3) with the second start of way (a),
at every fit whose reweighted fit is not good: for each fit, the evaluations of the refinement from the reweighted fit
and, where that fit is not good, from the largest peak; with way (b) no second start runs, since the climb ends good;
the dashed line is the limit of 100. From 3/3 on every second start reaches the limit. Data:
`research_records/pz_fit/pzfit_nfev_census.json` (`scripts_archive/pz_fit/pzfit_nfev_census.py`); drawing:
`scripts_archive/pz_fit/fig_pzfit_built.py`.*

**The FRA page's dialog.** `frontend/web/fra_fit.js` builds the dialog that Fit… under the measurements' list opens
(Figure 357); it is not modal, and Close and Escape shut it. It fits the measurement picked last, $H_1$ as measured (a
normalised result's 1 kHz value added back) with each point's SNR. Its setup is the order (Max Order with the bounds, or
Fixed Order with the numbers), the region, the test with $k$ or $S_0$, the weights with the floor, the delay (none,
entered in ms, or fitted) and the fixed poles and zeros typed as `-20; -500 ± 2000j`, each explained behind an
information icon. A status line of one line gives the progress and the outcome: good or not, the roots kept,
$\chi^2_\nu$, the fits made, the poles cancelled, and a resonance with fewer than 8 points in its half-power band, the
35670A's number [H15, p. 16-25], with a pointer to the automatic refinement. The table shows the measurement's own fit,
which the browser's history keeps with the measurement, or one of two free tables, into which Copy to table 1 or Copy to
table 2 puts the table shown to be edited: roots typed in place, added or deleted, a root deleted more than ten times
above the band corrected for by Eq. 464, and the gain and the delay typed. Refine fits the table shown again: its roots
not marked fixed are the start and the marked ones stay fixed, the refinement of Eq. 454 runs alone at the table's
orders, from the table's delay when the setup fits one, and the result, which the status line calls Refined, replaces
the table, or the measurement's fit when that is shown (`interfaces.md`, Section 13.8). So a pole knocked off a fit by
hand, or one added, is fitted again with the others. A free table keeps its roots' fixed marks: a copy takes them along,
and a deleted root takes its mark with it. Each table reads in the pole-zero, pole-residue or polynomial form with the
frequency scale; the pole-residue form gives the 35670A's example residue of Section 111.7, 86.154, and the scale
0.159155 shows a pole at $-1$ Hz as $-6.28318$, the 35670A's rad/s (`frontend/checks/fra_fit_check.js`). The roots are
drawn on the map of `polezero.js`, which now takes roots in the s-plane in hertz, its logarithmic radius ending a decade
above the band. While Show on the plots is ticked, the table's response is drawn dashed over the measurement picked last
on the magnitude, phase and group-delay plots, normalised as that measurement is shown. Add to the list adds it, at the
measurement's own frequencies, as an entry of its own, "fit of #N" or "table 1", which can be the reference, be saved
(its CSV names the table in a comment line) and be kept. The setup's settings travel in the kept form,
`fra_settings.fit`, and in presets; the region and the fixed roots belong to a fit and are kept with it.

![Figure 357](figures/framework_pzfit_dialog.png)

*Figure 357. The FRA page with the curve-fit dialog, rendered without engine or gateway
(`scripts_archive/pz_fit/pzfit_dialog_render.py`): response A of Section 111.3 in the measurements' list, the fit the
page asked for and the gateway's own code made (`pzfit_check --reply`): three poles and one zero with the delay entered,
the zero at 0.083 Hz greyed as far below the region, the fit dashed over the measured points, and the roots on the map.*

**Checked without a gateway.** No gateway ran for the page's checks: an engine this build did not start ran on the
Windows PC throughout, and a gateway would have attached to it. `scripts_archive/pz_fit/pzfit_dialog_render.py` serves
the page from a static server to a headless Edge with a stand-in WebSocket: response A and the reference's fit of it are
put into the list, and the dialog is drawn in its three forms and with a free table. Then Fit is clicked with the delay
entered as 0.25 ms, the request the page sent (128 frequencies, SNRs and the settings) is answered by
`pzfit_check --reply`, which reads, fits and writes the reply with the gateway's own functions in 0.05 s, and the reply
is handed back to the page: $\chi^2_\nu = 0.8293921574194995$, against the reference's 0.8293921574195005, and the
dialog of Figure 357. Refine was rendered the same way: A's fit at Fixed Order 6/6 with Cancel pairs, 3 poles and 3
zeros left, copied to table 1, its pair of zeros deleted and Refine clicked; the page sent a start of a pair and a real
pole, one zero and the delay of 0.25 ms, and the reply, refined at 3 poles and 1 zero with
$\chi^2_\nu = 0.8293921574195227$, replaced table 1. Every Node page check passes, 29 programs, `fra_page_check.js` with
the dialog's stand-in.

**A page message may be 1 MiB.** The page's request carries the measurement: response A's 128 points make 10 kB and a
gated impulse response's 1800 about 80 kB, more than the 64 KiB a page message could be. The WebSocket and
`POST /api/v1/message` now take 1 MiB (`interfaces.md`, Sections 13.8 and 39.2), and the REST front end's wait also
waits for a fit.

**Choices the build made.** Where Section 111.14 left a detail open, the build chose as follows. Each is a constant of
`pz_fit.cpp` or `fra_fit.js` and can be changed:

- The second start takes the largest peak only: one pair at its frequency with $Q$ from the points around it within 3 dB
  of it, at least 0.6, the other poles real and spread over the region. Section 111.3's start counted every point above
  the half-power level, which on a response of several modes takes in the other modes' points.
- A point's relative noise is at least $10^{-15}$, so that no weight is infinite.
- The table's 20 poles and 20 zeros include the fixed ones, so the bounds of the free roots shrink by them.
- A fixed complex root stands for its pair; the fixed roots are divided out of the data and are no parameters.
- The fitted delay starts from the phase of $H$ divided by the fixed roots' response.
- The half-power warning counts the points for each pair with $Q$ above 2 inside the region, against 8.
- Eq. 464 corrects the gain when the deleted root lies more than ten times above the band's top: the fitted region's, or
  for a typed table the span of the measurement picked last.
- The drawn response takes 600 logarithmically spaced points over the measurement's span, and stays while Show on the
  plots is ticked, whether the dialog is open or not.
- A synthesized entry does not become the measurement picked last, so that the dialog stays with the measurement it
  fits.

**What is left.** The loop through a real device is measured and fitted in Section 111.16, the E2x2's analog loop; the
loop through the generator's filter, whose roots are known, is not measured yet. The warning's number, 8, and the
floor's default (Section 111.16) wait for the user's word.

### 111.16 The E2x2's analog loop fitted live: its corners at 4.50 Hz and 89.3 kHz are four high-pass poles and the converters' filter edge

Section 111.14's order of the build ends with a loop through a real device. The user asked for the E2x2's analog loop,
recalling two poles near 5 Hz and 90 kHz, and freed the interface for it. The loop was measured through the engine and
the gateway as the FRA page measures and fitted by the gateway's code. This section gives the runs, the fits of Table
286 and Figure 358, and what they say about the loop and about the floor of Eq. 459.

**The runs.** `scripts_archive/pz_fit/pzfit_loopback_live.py` starts the engine in exclusive mode at 192 kHz on the
E2x2's endpoints Analog 1/2 and Playback 1/2, with line output 1 cabled to line input 1, and the gateway on a port and a
home folder of its own, and sends the FRA page's messages over the WebSocket. A pilot run of five points at $-30$ dBFS
read the loop's gain, $-33.67$ dB at mid band, so the runs played at $-10$ dBFS and the input stayed below $-43$ dBFS.
The first session's stepped run took 81 points from 2 Hz to 95 kHz in 83 s, with an SNR of 63 dB at 2 Hz, 99 to 108 dB
from 100 Hz to 20 kHz and 68 dB at 95 kHz, and its fits were asked for as the dialog asks
(`research_records/pz_fit/loopback_live_first_session.txt`). Its two highest points lie on a steep edge and its lowest
on the high-pass's slope, so a second session added 12 points from 0.5 to 20 Hz, with the engine's ring at 40 s for the
32 s that the lowest point dwells, and 25 points from 60 to 95.9 kHz (`loopback_live_second_session.txt`). Output 1 to
input 1 answered at once; the script would have tried the second pair had the pilot found no signal.

**The second session's phase carried one USB packet.** A stepped run takes the delay kept from the session's first
alignment (Section 89). In the second session the loop's delay changed by one USB packet after the pilot run had
aligned, 24 frames at 192 kHz, a step that the kept delay does not follow (Section 89.5): against the first session, the
top band's phase carries an advance of 23.9956 frames, and the two sessions' kept delays, 9931.3588 and 9907.3625
frames, differ by 23.9963. Shifted by that difference, the second session agrees with the first within 0.0016 dB and
0.19° from 63 to 83 kHz, and within 0.015 dB and 0.23° from 2.7 to 20 Hz, where the first session's points are
interpolated between their neighbours (`scripts_archive/pz_fit/pzfit_loopback_merge.py`,
`research_records/pz_fit/loopback_merged_fits.txt`). The merged measurement takes the second session's points below 2 Hz
and from 60 kHz and the first's between them: 107 points from 0.5 Hz to 95.9 kHz, each with its SNR.

**The corners lie where the user recalled them, but neither is one pole.** The gain is 3 dB below its mid-band value at
4.50 Hz and at 89.3 kHz, interpolated in $\log f$ between points (Figure 358a). Below 1 Hz it falls by 16 dB per octave
and its phase reaches 240.3° at 0.5 Hz, where one pole gives at most 6 dB per octave and 90°. Above 88.7 kHz it falls by
12.7 dB to $-15.5$ dB at 95.9 kHz, 222 dB per octave over the last step, while the phase turns from $-100^\circ$ to
$-287^\circ$: the edge of the converters' digital filters below the Nyquist frequency of 96 kHz, which no pole of an
analog circuit gives.

**At a floor of 0 the fit follows departures of thousandths of a dB.** With the dialog's defaults, Max Order with the
bounds 20 and 20, SNR weights and a floor of 0, the first session's 81 points ended at the bounds: the closest fit, 20
poles and 20 zeros with $\chi^2_\nu = 67.9$, made in the gateway in 1.1 s and within 0.051 dB and 0.09° of every point
(Table 286). No rational function of that order follows the filters' edge within the noise of its points. Without the
edge, up to 50 kHz, the fit is good, but at 18 or 19 poles and as many zeros, most of them pairs of a pole and a zero
within 0.3 % of each other: at 21, 101 and 408 Hz and at 7.3, 14.3, 24.4 and 33.6 kHz in the first session's fit. At an
SNR of 100 dB the test of Eq. 456 asks the fit to stay within about $10^{-5}$ of each point, 0.0001 dB, and these pairs
follow departures from a fit of few roots of up to 0.014 dB and 0.1°, which a measurement at that SNR resolves (Figure
358c). None of the pairs is cancelled: without any one of them the fit no longer passes the test.

**A floor of $10^{-3}$ gives the loop's own roots.** The floor of Eq. 459 bounds each point's relative noise from below.
At $10^{-3}$, 0.0087 dB and 0.057°, Max Order ends good at 6 poles and 5 zeros up to 50 kHz in 0.05 s, within 0.014 dB
and 0.10° of every point, and at 13 poles and 12 zeros over all 107 points. Each Max Order fit at a floor of $10^{-3}$
or $10^{-2}$ has the same three lowest poles within 0.2 %, 0.83, 1.56 and 3.81 Hz, and three zeros within 0.2 Hz of the
origin, at $+0.187$ Hz and $0.023 \pm j0.191$ Hz, below the lowest point.

**The zeros near the origin stand for a fourth pole below the band.** Three zeros at $+a$ and $\pm ja$ make
$(s - a)(s^2 + a^2) = s^3 - a s^2 + a^2 s - a^3$, which is $s^4/(s + a)$ without its remainder $a^4/(s + a)$; at 0.5 Hz
with $a = 0.19$ Hz the remainder is $(0.19/0.5)^4 = 2$ % of $s^3$. Three zeros so placed are thus the fit's stand-in for
four zeros at the origin and a fourth pole near $-a$. With four zeros fixed at the origin, Fixed Order with four poles
passes the test from 0.5 Hz to 1 kHz ($\chi^2_\nu = 1.13$ at the floor $10^{-3}$), and Max Order up to 50 kHz and over
all points ends good with the same four poles within 0.3 % (Table 286). The fit over all points, drawn in Figure 358,
gives the high-pass

$$
H_\mathrm{HP}(f) = \prod_{i=1}^{4} \frac{jf}{jf + p_i}, \qquad
p_i = 0.269,\ 0.762,\ 1.608,\ 3.795\ \mathrm{Hz}, \tag{467}
$$

with $p_i$ the poles of Table 286's last row in hertz. At the measured corner, $f = 4.499$ Hz, its gain is

$$
\begin{aligned}
\lvert H_\mathrm{HP}(f) \rvert^2 &= \prod_{i=1}^{4} \frac{f^2}{f^2 + p_i^2} \\
&= 0.99644 \times 0.97214 \times 0.88671 \times 0.58425 = 0.50183,
\end{aligned} \tag{468}
$$

which is $-2.994$ dB. At 0.5 Hz Eq. 467 gives $-34.54$ dB and a phase of $\sum_i \arctan(p_i/f) = 240.2^\circ$, against
the measured $-34.56$ dB and 240.31°. The pole near 5 Hz is thus the corner of four poles, of which the highest, 3.795
Hz, gives $-2.33$ dB of the $-2.99$ dB at the corner. Which part of the loop each pole belongs to, the fit cannot say.

**The edge takes pairs of high $Q$ near the Nyquist frequency.** Over all points the fit also needs 7 poles and 11 zeros
above 38 kHz (Table 286's last row): pole pairs of $Q$ 13.6 and 9.5 at 91.3 and 95.1 kHz, a zero pair of $Q$ 46 at 96.0
kHz, the Nyquist frequency, and a real pole and a pole pair in the right half-plane at 56 and 68 kHz. Such pairs crowd a
sharp filter's edge, as an elliptic filter's do; they describe the converters' filters as measured, not an analog pole
near 90 kHz. Below the edge the gain falls by 0.58 dB at 48.5 kHz while the phase leads by up to 18° at 42 kHz, after
the alignment; a pole in the left half-plane would lag. The fits take that with roots in the right half-plane, which,
with zeros near their mirror images about the imaginary axis, act much as all-pass sections, and the fitted delay trades
with them: it lies between $-0.77$ and $+2.85$ frames across Table 286 and is not the loop's latency, which is the kept
delay, 9907.36 frames or 51.60 ms.

**What follows for the settings.** The floor's default of 0 suits the synthetic responses of Section 111.3, whose noise
is their only departure from the model, and measurements of modest SNR. A stepped sine at 100 dB resolves departures of
0.01 dB, and Max Order then climbs to near-cancelling pairs or to the bounds. Three cases, for the user to choose:

- (1) the default stays 0, and the user raises the floor when a fit ends at the bounds or keeps near-cancelling pairs;
- (2) a default of $10^{-3}$, which here gives the loop's high-pass poles in one Fit, and which a measurement whose
  noise lies above it, such as Section 111.3's at an SNR of 20 dB, does not feel;
- (3) the default stays 0, and the status line names the floor when Max Order ends at the bounds or keeps pairs whose
  pole and zero lie within 1 % of each other.

*Table 286. Fits of the E2x2's analog loop (line output 1 to line input 1, 192 kHz): the data and region, the setting
(SNR weights and the delay fitted unless the row says otherwise), the outcome, the fits made, the free poles and zeros,
$\chi^2_\nu$, the fit's largest deviation from the points of its region in gain and phase, and the poles below 5 Hz in
hertz (a pair by its modulus and $Q$). The first two rows were fitted in the gateway during the run, the others by
`pzfit_check --reply`, the gateway's own code; every root is in
`research_records/pz_fit/loopback_refit_first_session.txt` and `loopback_merged_fits.txt`.*

| Data | Setting | Outcome | Fits | Poles / zeros free | $\chi^2_\nu$ | Largest deviation | Poles below 5 Hz |
|---|---|---|---|---|---|---|---|
| First session, 2 Hz to 95 kHz | Max Order, floor 0 (in the gateway) | Closest within the bounds | 20 | 20 / 20 | 67.9 | 0.0514 dB, 0.086° | 1.919, 3.686 |
| First session, 2 Hz to 95 kHz | Max Order, floor 0, no delay (in the gateway) | Closest within the bounds | 20 | 20 / 20 | 21.7 | 0.0490 dB, 0.092° | 1.936, 3.670 |
| First session, to 50 kHz | Max Order, floor 0 | Good | 19 | 18 / 18 | 0.959 | 0.0018 dB, 0.013° | 1.60 (pair, $Q$ 0.53), 3.837 |
| Merged, 0.5 Hz to 50 kHz | Max Order, floor 0 | Good | 20 | 19 / 19 | 1.11 | 0.0031 dB, 0.052° | 0.264, 0.728, 1.669, 3.725 |
| Merged, 0.5 Hz to 50 kHz | Max Order, floor $10^{-3}$ | Good | 8 | 6 / 5 | 0.958 | 0.0137 dB, 0.099° | 0.828, 1.565, 3.810 |
| Merged, 0.5 Hz to 86 kHz | Max Order, floor $10^{-3}$ | Good | 9 | 8 / 8 | 1.28 | 0.0138 dB, 0.141° | 0.829, 1.564, 3.810 |
| Merged, all points | Max Order, floor $10^{-3}$ | Good | 15 | 13 / 12 | 0.781 | 0.0133 dB, 0.099° | 0.828, 1.566, 3.809 |
| Merged, 0.5 Hz to 50 kHz | Max Order, floor $10^{-2}$ | Good | 6 | 5 / 5 | 0.0666 | 0.0175 dB, 0.667° | 0.830, 1.563, 3.811 |
| Merged, 0.5 Hz to 1 kHz | Fixed Order 3/0, three zeros fixed at 0 Hz, floor 0 | Fixed Order | 1 | 3 / 0 | 3903 | 1.6084 dB, 13.011° | 1.33 (pair, $Q$ 0.60), 4.276 |
| Merged, 0.5 Hz to 1 kHz | Fixed Order 3/3, floor $10^{-3}$ | Fixed Order | 1 | 3 / 3 | 1.04 | 0.0120 dB, 0.101° | 0.824, 1.571, 3.804 |
| Merged, 0.5 Hz to 1 kHz | Fixed Order 4/0, four zeros fixed at 0 Hz, floor $10^{-3}$ | Fixed Order | 1 | 4 / 0 | 1.13 | 0.0119 dB, 0.111° | 0.269, 0.759, 1.612, 3.791 |
| Merged, 0.5 Hz to 50 kHz | Max Order, floor $10^{-3}$, four zeros fixed at 0 Hz | Good | 6 | 4 / 3 | 1.17 | 0.0139 dB, 0.118° | 0.269, 0.762, 1.608, 3.795 |
| Merged, all points | Max Order, floor $10^{-3}$, four zeros fixed at 0 Hz | Good | 12 | 11 / 11 | 1.01 | 0.0138 dB, 0.118° | 0.269, 0.762, 1.608, 3.795 |

![Figure 358](figures/framework_pzfit_loopback.png)

*Figure 358. The E2x2's analog loop, line output 1 to line input 1 at 192 kHz, as measured in two sessions (the second
shifted by 23.9963 frames, one USB packet), and the fit over all 107 points (Max Order, floor $10^{-3}$, four zeros
fixed at 0 Hz; 11 poles and 11 zeros free, $\chi^2_\nu = 1.01$): (a) the gain against its mid-band value of $-33.67$ dB,
with the points 3 dB down at 4.50 Hz and 89.3 kHz and the four high-pass poles of Eq. 467 as ticks; (b) the phase; (c)
the relative deviation $\lvert H_\mathrm{fit} / H - 1 \rvert$ of this fit and of the fit at a floor of 0 up to 50 kHz
(19 poles and 19 zeros), against each point's noise $10^{-\mathrm{SNR}/20}$ and the floor. Roots:
`research_records/pz_fit/loopback_merged_fits.txt`; drawing: `scripts_archive/pz_fit/fig_pzfit_loopback.py`.*
