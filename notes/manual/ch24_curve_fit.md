# The curve fit of poles and zeros {#sec:curve-fit}

The FRA page's curve fit ([@sec:fra-page-fit]) describes a measured response by a rational model, a ratio of two
polynomials in the complex frequency times a delay, as the curve fit of the 35670A and SR785 dynamic signal analysers
does [@agilent35670a, chap. 16; @sr785{}, pp. 2-75 to 2-77]. The model's poles and zeros name what the response is
made of, a corner here and a resonance of a given quality factor there, and the model can be evaluated anywhere, at
the measurement's own frequencies, on a dense grid or as a step response in time. This chapter derives what the
gateway computes: the model, the linear fit that finds a first set of roots, the refinement by maximum likelihood, the
test that decides the order against each point's noise, the delay and the stable poles, and the tables, the synthesis
and the time response that the dialog gives.

## The model {#sec:fit-model}

The fit's model, in the 35670A's convention with the complex frequency $s = jf$ in hertz [@agilent35670a{}, p. 15-3],
is

$$
\hat H(f) = K\,\frac{\prod_{i=1}^{Z} (jf - z_i)}{\prod_{k=1}^{P} (jf - p_k)}\; e^{-j 2\pi f T} ,
$$ {#eq:fit-model}

with $Z$ zeros $z_i$ and $P$ poles $p_k$ in hertz, each real or one of a conjugate pair, a real gain $K$ and a delay
$T$ in seconds. $P$ and $Z$ count a pair as two. A pole at $-250$ in the table is a corner at 250 Hz, and a pair
$p = -\sigma + j\beta$ has the natural frequency $f_0 = \lvert p\rvert$ and the quality factor
$Q = \lvert p\rvert/(2\sigma)$. In radians per second, with $s = j\omega = j2\pi f$, each factor $jf - r$ is
$(s - 2\pi r)/(2\pi)$, so that each root is $2\pi$ times its value in hertz and the gain becomes

$$
K_\omega = K\,(2\pi)^{P - Z} ,
$$ {#eq:fit-rad}

while the delay stays in seconds; the export scripts carry this form ([@sec:fit-tables]).

The fit holds the model to a real impulse response and to nothing more. Each point is mirrored to $-f$ with the
conjugate response, so that the polynomials have real coefficients and every complex root comes with its conjugate;
the gain is the real number that fits best in least squares once the roots are known; and the half-plane of the roots,
the sign of the delay and the number of zeros against the number of poles are left free unless the dialog holds them
([@sec:fit-delay]). With $q_m$ the model of [@eq:fit-model] at $f_m$ with $K = 1$ and $w_m$ the point's weight,
setting the derivative of $\sum_m w_m \lvert H_m - K q_m\rvert^2$ with respect to a real $K$ to zero gives

$$
K = \frac{\sum_m w_m \operatorname{Re}\left(\overline{q_m}\, H_m\right)}{\sum_m w_m \lvert q_m\rvert^2} .
$$ {#eq:fit-gain}

A delay that the model leaves out has to be imitated by roots. Its Padé approximant
$e^{-sT} \approx (1 - sT/2)/(1 + sT/2)$ is a zero in the right half-plane at $s = 2/T$ and its mirror pole: for
$T = 0.25$ ms, $s = 2/(0.25\times10^{-3}\ \mathrm{s}) = 8000\ \mathrm{rad/s}$, that is $8000/(2\pi) = 1273$ Hz, inside
the band of an audio measurement. [@tbl:fit-delay] shows the cost on response A of [@tbl:fit-responses], a high-pass
corner at 20 Hz and a resonance at 1 kHz with $Q = 5$ behind 0.25 ms: left out, the delay is fitted as roots, and the
resonance comes out at 2080 Hz or 971 Hz; entered or fitted, the fit lies within the noise with the right resonance.

| Delay | Orders | $\chi^2_\nu$ | Resonance found |
|---|---|---|---|
| Left out | 3 poles, 1 zero | 6360 | 2080 Hz, $Q$ 1.94 |
| Left out | 3 poles, 3 zeros | 5030 | 971 Hz, $Q$ 9.80 |
| Entered, 0.25 ms | 3 poles, 1 zero | 0.829 | 999.83 Hz, $Q$ 4.998 |
| Fitted | 3 poles, 1 zero | 0.832 | 999.83 Hz, $Q$ 4.998; $T$ = 0.2500 ms |

: Response A of [@tbl:fit-responses] fitted with its delay of 0.25 ms left out, entered and fitted; $\chi^2_\nu$ is
[@eq:fit-chi2], 1 for a fit within the noise. {#tbl:fit-delay}

The design log tested the fit on five made-up responses with known roots and complex Gaussian noise of known size,
which the examples of this chapter use ([@tbl:fit-responses]).

| Response | What it is | Points | Noise | Its orders |
|---|---|---|---|---|
| A | $10^6\, jf/\left((jf + 20)((jf)^2 + 200\,jf + 1000^2)\right)\, e^{-j2\pi f\,0.25\ \mathrm{ms}}$ | 128, 20 Hz to 20 kHz | 1 % of $\lvert H\rvert$ | 3 poles, 1 zero |
| B | five resonances at 120, 310, 780, 1650 and 3300 Hz, $Q$ 25 to 50 | 400, 50 Hz to 10 kHz | 60 dB below the highest peak | 10 poles, 9 zeros |
| C | an eighth-order Butterworth low-pass at 1 kHz | 200, 20 Hz to 20 kHz | 100 dB below the pass band | 8 poles, no zero |
| D | one resonance at 1 kHz with $Q = 50$ | 20 or 74, 100 Hz to 10 kHz | 60 dB below the peak | 2 poles, no zero |
| E | ten resonances spread from 40 Hz to 12 kHz | 800, 20 Hz to 20 kHz | as B | 20 poles, 19 zeros |

: The design log's test responses, with their points on logarithmic grids and their own orders. {#tbl:fit-responses}

## The linear fit {#sec:fit-linear}

The model is not linear in its roots, but it is linear in the coefficients of its polynomials once the denominator
multiplies the data. Levy's fit [@levy1959] minimises

$$
\sum_{m=1}^{M} w_m \left\lvert N(x_m) - H_m\, D(x_m)\right\rvert^2 , \qquad x_m = \frac{j f_m}{f_\mathrm{g}} ,
$$ {#eq:fit-levy}

over the coefficients of the numerator $N$ and the denominator $D$, one of $D$'s coefficients held fixed so that the
answer is not the zero polynomial; $M$ is the number of points and $f_\mathrm{g}$ a frequency scale, the geometric
mean of the lowest and highest frequency of the points fitted, which keeps the powers of $x$ near 1. The minimum is
not the fit's real aim, since

$$
N(x_m) - H_m D(x_m) = D(x_m)\left(\frac{N(x_m)}{D(x_m)} - H_m\right) ,
$$

so that each point's true error is weighted by $\lvert D(x_m)\rvert^2$, which grows as $f^{2P}$ and favours the top
of the band. Sanathanan and Koerner [@sanathanan1963] divide that weight out with the denominator of the step before,

$$
w_m^{(i)} = \frac{w_m}{\left\lvert D^{(i-1)}(x_m)\right\rvert^2} , \qquad D^{(0)} \equiv 1 ,
$$ {#eq:fit-sk}

so that, once the denominators of two steps agree, [@eq:fit-levy] weighs the true errors. The iteration is not sure to
converge [@mckelvey2000, sec. 3.6], and it stays biased by the noise on $H_m$, by an amount that more points do not
shrink [@pintelon2021]; the gateway therefore refines its result ([@sec:fit-ml]).

In powers of $x$ the problem is ill-conditioned: with twenty poles the columns of the matrix span about twenty
decades, and the condition number of Levy's matrix passes what double precision resolves at 13 poles and 13 zeros
([@fig:fit-cond]). The gateway instead writes $N$ and $D$ in polynomials orthonormal over the points, as Richardson
and Formenti did with orthogonal polynomials [@richardson1982], built by the Arnoldi process [@brubeck2021]:

$$
x\,\phi_k(x) = \sum_{l=0}^{k+1} h_{lk}\,\phi_l(x) , \qquad
\sum_m \lvert v_m\rvert^2\, \overline{\phi_l(x_m)}\, \phi_k(x_m) = \delta_{lk} ,
$$ {#eq:fit-arnoldi}

over the points $x_m$ and their mirror images $-x_m$, with $v_m = \sqrt{w_m}$ for the numerator's basis $\phi_k$ and
$v_m = \sqrt{w_m}\,H_m$ for the denominator's basis $\psi_k$, each with its own coefficients $h_{lk}$. With
$N = \sum c_k \phi_k$ and $D = \sum d_k \psi_k$, the sum of [@eq:fit-levy] becomes $\lVert \Phi c - \Psi d\rVert^2$,
where the columns of $\Phi$ and $\Psi$ are the two bases at the points, weighted. For a given $d$ the best $c$ is the
projection $c = \Phi^\mathrm{H}\Psi d$, since $\Phi$'s columns are orthonormal, which leaves
$\lVert (I - \Phi\Phi^\mathrm{H})\Psi d\rVert$; under the condition $\lVert d\rVert = 1$ in place of Levy's fixed
coefficient, the best $d$ is the right singular vector of $(I - \Phi\Phi^\mathrm{H})\Psi$ for its smallest singular
value.

The roots follow without returning to powers. At a root $x^\ast$ of $D$ the recurrence [@eq:fit-arnoldi] gives
$x^\ast \Psi^\ast = \Psi^\ast H_P + h_{P,P-1}\,\psi_P(x^\ast)\, e_{P-1}^\mathrm{T}$, with
$\Psi^\ast = [\psi_0(x^\ast), \dots, \psi_{P-1}(x^\ast)]$ and $H_P$ the first $P$ rows and columns of the $h_{lk}$, and
$D(x^\ast) = 0$ gives $\psi_P(x^\ast) = -\Psi^\ast d_{0:P-1}/d_P$. Together,

$$
x^\ast\, \Psi^\ast = \Psi^\ast \left(H_P - \frac{h_{P,P-1}}{d_P}\, d_{0:P-1}\, e_{P-1}^\mathrm{T}\right) ,
$$ {#eq:fit-roots}

so that the roots of $D$ are the eigenvalues of the matrix in brackets, a Hessenberg matrix with its last column
changed, and the poles in hertz are $f_\mathrm{g}$ times them; the zeros come in the same way from $N$. The gain comes
last, from [@eq:fit-gain] with the roots fixed. Each pass of [@eq:fit-sk] builds the two bases again with the new
weights; the gateway makes at most 30 passes and stops when no pole moves by more than $10^{-9}$ of its modulus. A
leading coefficient below $10^{-10}$ of the coefficients' norm lowers the polynomial's degree, so that a linear fit can
return fewer roots than the orders asked for.

![The condition number of Levy's matrix in powers of $x$ against the order, on response B's grid of
[@tbl:fit-responses]: past 13 poles and 13 zeros it exceeds what double precision resolves (dashed); in polynomials
orthonormal over the points it is 1. The legend's $f_\mathrm{s}$ is the frequency scale $f_\mathrm{g}$ of
[@eq:fit-levy].](../framework/figures/framework_pzfit_cond.png){#fig:fit-cond width=85%}

On the test responses, at each one's own orders, a single pass of Levy's fit is no fit of the response, with
$\chi^2_\nu$ of [@eq:fit-chi2] between 1800 and $5\times10^9$; the reweighted fit in the orthonormal polynomials reaches
the noise in 6 to 11 passes at each response's own orders, and finds response E's ten resonances within
$2.2\times10^{-5}$ in frequency and $2.5\times10^{-3}$ in $Q$; in powers of $x$ the same fit fails at 20 poles and 19
zeros, where the condition number reaches $6.5\times10^{20}$ and $\chi^2_\nu$ 28 500.

## The refinement by maximum likelihood {#sec:fit-ml}

For Gaussian noise of known standard deviation $\sigma_m$ at each point, the most likely model minimises

$$
V = \sum_{m=1}^{M} \frac{\left\lvert H_m - \hat H(f_m)\right\rvert^2}{\sigma_m^2} ,
$$ {#eq:fit-ml}

which is consistent where the reweighted fit is not [@schoukens1989, p. 172]. Each point carries two real numbers,
the real and the imaginary part, and the model has $n_\mathrm{par}$ real parameters; for the right model the sum's
expected value is $M - n_\mathrm{par}/2$ [@schoukens1989, Eq. 30, p. 174], so that

$$
\chi^2_\nu = \frac{2}{\nu} \sum_{m=1}^{M} \frac{\left\lvert H_m - \hat H(f_m)\right\rvert^2}{\sigma_m^2} , \qquad
\nu = 2M - n_\mathrm{par} , \qquad n_\mathrm{par} = 1 + P + Z\ (+1\ \text{with the delay fitted}) ,
$$ {#eq:fit-chi2}

is 1 on average when the model follows the points within their noise. The count takes the gain, the free roots, a pair
as two, and the delay when it is fitted; roots that the user fixes are not parameters.

The gateway refines the linear fit's roots by a trust-region least-squares method for problems with bounds
[@branch1999], a port of SciPy's, with the gain eliminated: for each set of roots the residuals are
$r_m = \sqrt{w_m}\,(H_m - K q_m)$ with $K$ from [@eq:fit-gain]. A real root is one parameter and a pair two, its real
and imaginary parts, each divided by $f_\mathrm{g}$, and the delay is $T f_\mathrm{g}$; all are bounded by $\pm10^4$,
so that a pair may merge into a double real root. The derivative of a residual with respect to a parameter $x_j$ is

$$
\frac{\partial r_m}{\partial x_j} = -\sqrt{w_m}\left(\frac{\partial K}{\partial x_j} + K g_{mj}\right) q_m , \qquad
\frac{\partial K}{\partial x_j} = \frac{\sum_m w_m \operatorname{Re}\left(\overline{q_m g_{mj}}\, H_m\right)
- 2K \sum_m w_m \lvert q_m\rvert^2 \operatorname{Re} g_{mj}}{\sum_m w_m \lvert q_m\rvert^2} ,
$$ {#eq:fit-jacobian}

which follows from $K = \sum w \operatorname{Re}(\bar q H)/\sum w \lvert q\rvert^2$ with $\partial q_m/\partial x_j =
g_{mj} q_m$, where $g_{mj} = \partial \ln q_m/\partial x_j$ at $s_m = jf_m$ is, with $\eta = +1$ for a zero and $-1$
for a pole,

$$
g_{mj} = \begin{cases}
-\eta f_\mathrm{g}/(s_m - r) & \text{for a real root } r , \\
-\eta f_\mathrm{g} \left[1/(s_m - r) + 1/(s_m - \bar r)\right] & \text{for the real part of a pair } r, \bar r , \\
j\eta f_\mathrm{g} \left[1/(s_m - \bar r) - 1/(s_m - r)\right] & \text{for its imaginary part} , \\
-j2\pi f_m/f_\mathrm{g} & \text{for the delay} .
\end{cases}
$$ {#eq:fit-dlog}

The method stops at relative changes of $10^{-8}$ or after 100 evaluations of the residuals. When the reweighted fit of
at least two poles is not good by the test of [@sec:fit-order], or cannot be judged for want of noise, the refinement
also starts once from the response's largest peak: a pair of
poles at the frequency where $\lvert H\rvert$ is largest, with $Q$ from the width of the points above
$1/\sqrt 2$ of the peak (at least 0.6), the other poles real and spread evenly in $\log f$ over the band, and the zeros
of the reweighted fit; the better of the two results is kept. This second start serves Fixed Order and the last fit of
a Max Order climb that found no good fit.

The refinement is what makes the fit's $Q$ trustworthy. On response D at an SNR of 20 dB, in 50 draws, the reweighted
fit's $Q$ came out $(16.3 \pm 0.7)$ % low, and the refined one within $(-0.15 \pm 0.70)$ %; 4 of the 50 reweighted
fits ended without a good fit, while the start from the largest peak found the resonance in all 50.

## The order and each point's noise {#sec:fit-order}

The fit judges a model by each point's noise, which the measurement gives as a signal-to-noise ratio
([@sec:fr-snr]). A point's standard deviation is

$$
\sigma_m = \lvert H_m\rvert \max\left(10^{-\mathrm{SNR}_m/20},\ \epsilon\right) ,
$$ {#eq:fit-noise}

with $\mathrm{SNR}_m$ in dB as a power ratio and $\epsilon$ the dialog's Floor, the smallest relative noise a point is
given; it stands for what the linear theory leaves out, distortion and drift, and plays the part of the 35670A's pseudo
coherence for a swept sine [@agilent35670a{}, p. 16-9]. Its default, 0.003, is a deviation of
$20\log_{10}(1.003) = 0.026$ dB in magnitude or $0.003\ \mathrm{rad} \times 180°/\pi = 0.17°$ in phase. A point without
an SNR takes the median of the other points' relative noise; a measurement without any, such as an imported file, has
the noise $\lvert H\rvert\,\epsilon$, or none with the floor at 0, and then Max Order and the cancellation of pairs are
refused, since both need it. The weights of [@eq:fit-levy] and of the refinement are $1/\sigma_m^2$ by default ("From
the SNR"), or all 1 ("Uniform"), or $1/\lvert H_m\rvert^2$ ("Relative"). Only the first suits every response: uniform
weights make the error of response A's 20 Hz corner nine times larger, and relative weights leave response C, whose stop
band lies far below its noise, at $\chi^2_\nu = 1.9\times10^9$.

For the right model, $\chi^2_\nu$ has the mean 1 and the standard deviation $\sqrt{2/\nu}$ [@nist_handbook], so that
the default test calls a fit good when

$$
\chi^2_\nu \le 1 + k\sqrt{\frac{2}{\nu}} ,
$$ {#eq:fit-test}

with the margin $k = 3$: for response A at its own orders, $\nu = 2 \times 128 - 6 = 250$ and the limit is
$1 + 3\sqrt{2/250} = 1.268$. At $k = 3$ a right model fails about once in 390 to 555 fits; $k = 2$ fails once in about
40 and $k = 5$ less than once in $2\times10^5$. The dialog's other test is HP's [@adcock1987, col. 17, Eqs. 57 and 58]:

$$
V_0 = \left(\frac{\sum_m W_m \left\lvert \hat H(f_m) - H_m\right\rvert^2}{\sum_m W_m \lvert H_m\rvert^2}\right)^{1/2}
\le S_0\, R , \qquad
R = \left(\frac{\sum_m W_m\, \sigma_m^2}{\sum_m W_m \lvert H_m\rvert^2}\right)^{1/2} ,
$$ {#eq:fit-test-hp}

the error-to-signal ratio against the noise-to-signal ratio, with $S_0 = 2$ chosen empirically and $W_m$ the fit's
own weights; with $W_m = 1/\sigma_m^2$ it reads roughly $\chi^2_\nu \le S_0^2 = 4$.

**Max Order**, the default, climbs: it fits 1 pole and 1 zero, then raises both by one until the fit is good or both
reach their bounds, 20 and 20 by default; then it removes one zero at a time while the fit stays good, and cancels
each pole with its nearest zero of the same kind, real with real and pair with pair, while the fit without them stays
good. If no fit of the climb is good, the closest one gets the second start of [@sec:fit-ml], and the outcome is
either a good fit or "No good fit within the bounds: the closest". The climb also stops when the next fit would have
more parameters than the points allow, and then reports "No good fit before the points ran out: the closest"; a fit
that close to its points' number can follow each point with undamped resonances. [@fig:fit-climb] shows the climbs on
the test responses: each ends at its response's orders. **Fixed Order** makes one fit at the orders given, with the
second start, and cancels pairs only on request. On the RC network of [@fig:fra-page], 40 points from 100 Hz to 60 kHz,
Max Order with the defaults made 14 fits and kept a good one of 3 poles and 3 zeros with $\chi^2_\nu$ of 0.0505
([@fig:fra-fit]).

![The Max Order climb on the test responses A, B, C and E of [@tbl:fit-responses] with the test of [@eq:fit-test] at
$k = 3$: each fit's $\chi^2_\nu$ over its limit, in decibels, in the order the fits are made. Each climb falls below
the line at its response's number of poles, and the reduction of zeros stops at its response's number of
zeros.](../framework/figures/framework_pzfit_climb.png){#fig:fit-climb width=90%}

The floor decides how closely a real measurement has to be followed. On an interface's analog loop, line output to
line input at 192 kHz, measured with an SNR between 62 and 108 dB and fitted with the delay left out and the poles
free, the dialog's defaults then, the floor at 0 drives the climb to its bounds,
20 poles and 20 zeros with $\chi^2_\nu = 82$: the model follows every point within 0.036 dB and 0.22°, yet it overfits,
since fitted on the even points it reaches $\chi^2_\nu = 1.11$ there and 542 on the odd ones. With the floor at
$10^{-3}$ the fit is good at 8 poles and 8 zeros and holds between the points ([@fig:fit-floor]).

![The deviation of an interface's analog loop (line output to line input at 192 kHz, 100 points from 1 Hz to 95 kHz)
from its automatic fit, $\lvert H_\mathrm{fit}/H - 1\rvert$, with the delay left out and the floor of
[@eq:fit-noise] at 0, at the bounds of 20 poles and 20 zeros, and at $10^{-3}$, good at 8 poles and 8 zeros, against
each point's noise $10^{-\mathrm{SNR}/20}$ and the floor. These were the dialog's defaults before the floor's became
0.003 and the delay's Fitted
([@sec:fit-delay]).](../framework/figures/framework_pzfit_auto_loopback.png){#fig:fit-floor width=90%}

A resonance needs points across it. The 35670A asks for at least 8 points within the half-power band and at most 0.2 dB
between neighbours [@agilent35670a{}, p. 16-25]. On response D, the page's default grid of 20 points from 100 Hz to 10
kHz, without the 1 kHz point that Normalize at 1 kHz adds, has no point within $f_0 \pm f_0/(2Q) = 1000 \pm 10$ Hz, and
the fit finds 999.42 Hz with $Q$ 52.99 and errs by up to 0.65 dB between the points; with the automatic refinement's 74
points, 7 of them in that band, it finds 999.998 Hz with $Q$ 49.95 and errs by 0.006 dB. The dialog warns when a pole
pair with $Q > 2$ inside the band has fewer than 8 points within $f_0 \pm f_0/(2Q)$.

## The delay and stable poles {#sec:fit-delay}

The delay is fitted by default, from three starts. A start is the slope of the unwrapped phase $\varphi(f)$ in radians,
fitted by a straight line against $f$,

$$
T_0 = -\frac{1}{2\pi}\, \frac{\mathrm{d}\varphi}{\mathrm{d}f} ,
$$ {#eq:fit-delay-start}

since a delay $T$ contributes the phase $-2\pi f T$. The gateway takes it over the band's top octave and over the
octave below, each with at least 3 points, and adds a start at 0; each start runs a whole fit, the data turned by
$e^{j2\pi f T_0}$ and $T$ a parameter of the refinement. The fit kept is a good one before one that is not, among good
fits the one with the fewest free roots and then the lowest score, and among the others the lowest score. No single
start serves every response ([@tbl:fit-starts]): the top octave finds response A's delay, while on the analog loop its
slope lies on the converters' own roll-off and gives a start of the wrong sign.

| Data | Top octave | Octave below | Start at 0 | Kept |
|---|---|---|---|---|
| The analog loop, floor 0.003 | 12/12, $-8.29$ µs | 8/7, $-5.32$ µs | 8/8, $-4.76$ µs | 8/7 |
| Response A, floor 0 | 3/1, 250 µs | 3/1, 250 µs | 13/13, 61.7 µs | 3/1 |
| Response B, floor 0 | 10/9 | at the bounds | 10/9 | 10/9 |
| Response C, floor 0 | 8/4, $-78$ µs | 8/4, $-85.5$ µs | 8/0, 0.03 µs | 8/0 |
| Response E, floor 0 | at the bounds | at the bounds | 20/19 | 20/19 |

: The fits from the three starts of the delay, as poles/zeros and the delay found, and the one kept. {#tbl:fit-starts}

A delay can come out negative, an advance. The analog loop's response leads its alignment by a few microseconds, and
without a negative delay the fit places poles in the right half-plane, from 40 to 131 kHz, at the band's top of 95 kHz
and above it, to imitate the lead. For a
pole at $-a$ or its mirror image at $+a$, $a > 0$,

$$
\left\lvert \frac{a}{a \pm jf}\right\rvert = \frac{1}{\sqrt{1 + (f/a)^2}} , \qquad
\arg \frac{a}{a \pm jf} = \mp \arctan\frac{f}{a} ,
$$ {#eq:fit-mirror}

so that both droop alike while the mirror image leads. On the loop, a droop of $-0.4322$ dB at 42 243.8 Hz gives
$(f/a)^2 = 10^{0.04322} - 1 = 0.10464$, $f/a = 0.32348$ and $a = 42\,243.8/0.32348 = 130.59$ kHz, with a lead of
$\arctan 0.32348 = 17.93°$ against the 18.01° measured. Well below $a$, the lead $\arctan(f/a) \approx f/a$ is that of
an advance $1/(2\pi a)$: a right-half-plane pole at 92.13 kHz stands for $1/(2\pi \times 92\,130\ \mathrm{Hz}) = 1.73$
µs.

Such a model is stable but not causal. A partial fraction's inverse transform, in radians per second, is

$$
\mathcal{F}^{-1}\left\{\frac{r}{j\omega - p}\right\} =
\begin{cases}
r\, e^{pt}\, u(t) , & \operatorname{Re} p < 0 , \\
-r\, e^{pt}\, u(-t) , & \operatorname{Re} p > 0 ,
\end{cases}
$$ {#eq:fit-causal}

with $u$ the unit step: for $\operatorname{Re} p < 0$, $\int_0^\infty r e^{(p - j\omega)t}\, dt = r/(j\omega - p)$, and
for $\operatorname{Re} p > 0$ the integral converges only over $t < 0$, $-\int_{-\infty}^0 r e^{(p-j\omega)t}\, dt =
r/(j\omega - p)$. A model that is causal and stable has every pole in the left half-plane, no more zeros than poles,
and $T \ge 0$ relative to the measurement's time zero, which the alignment of the stepped sine sets
([@sec:fr-stepped-one]).

**Stable poles**, on by default, holds every pole in the left half-plane. After the reweighting a pole on the right is
replaced by its mirror image, $p \to -\bar p$, which leaves the reweighting's weights unchanged, since

$$
\lvert jf - p\rvert^2 = (\operatorname{Re} p)^2 + (f - \operatorname{Im} p)^2 = \lvert jf - (-\bar p)\rvert^2 ,
$$ {#eq:fit-flip}

as vector fitting moves unstable poles [@gustavsen1999, p. 1053]; the refinement then bounds each pole's real part above
by 0. Zeros may lie on either side: only the poles decide stability. With stable poles and an advance in the data, it is
the negative delay that carries the lead. On the analog loop, with nothing set by hand, the automatic fit is good at 8
poles and 7 zeros with $\chi^2_\nu = 0.13$ and $T = -5.32$ µs after 32 fits, three climbs, and lies within 0.0189 dB and
0.166° of every point; its poles are a double real pole at $-1.238$ Hz, a real pole at $-3.844$ Hz, pairs at 91.9 kHz
($Q$ 6.67) and 95.4 kHz ($Q$ 1.28) and a real pole at $-185$ kHz.

## The tables, the synthesis and the time response {#sec:fit-tables}

The dialog shows a model in three forms. The pole-zero form is [@eq:fit-model] itself, the most accurate of the three
[@agilent35670a{}, p. 15-4]. The pole-residue form expands it in partial fractions [@agilent35670a{}, p. 15-6]:

$$
K\,\frac{\prod_{i=1}^{Z} (s - z_i)}{\prod_{k=1}^{P} (s - p_k)}
= \sum_{l=0}^{Z-P} c_l\, s^l + \sum_{k=1}^{P} \frac{r_k}{s - p_k} , \qquad
r_k = K\,\frac{\prod_{i=1}^{Z} (p_k - z_i)}{\prod_{l \ne k} (p_k - p_l)} ,
$$ {#eq:fit-residue}

for distinct poles, the polynomial part present only when $Z \ge P$. For the 35670A's example
$H(s) = 10^6 (s + 600)/\left((s + 250)(s + 500 - 2000j)(s + 500 + 2000j)\right)$ the residue at $s = -250$ is
$10^6 \times 350/\left((250 - 2000j)(250 + 2000j)\right) = 3.5\times10^8/4\,062\,500 = 86.154$
[@agilent35670a{}, p. 15-7]. Two poles that coincide within $10^{-9}$ of their modulus would need terms in
$1/(s - p_k)^n$, which the form does not show, and the dialog refuses it. The polynomial form multiplies the products
out,

$$
K\,\frac{\prod_{i=1}^{Z} (s - z_i)}{\prod_{k=1}^{P} (s - p_k)}
= K\,\frac{a_0 + a_1 s + \dots + a_{Z-1} s^{Z-1} + s^Z}{b_0 + b_1 s + \dots + b_{P-1} s^{P-1} + s^P} ,
$$ {#eq:fit-poly}

with both polynomials monic, so that the gain stays in front. Its coefficients in hertz span about $f^{20}$ at the
largest orders. Each form can be shown on another frequency scale,

$$
K\,\frac{\prod (s - z_i)}{\prod (s - p_k)} =
K'\,\frac{\prod (s' - z_i/f_\mathrm{scale})}{\prod (s' - p_k/f_\mathrm{scale})} ,
\qquad s' = \frac{s}{f_\mathrm{scale}} , \qquad K' = K\, f_\mathrm{scale}^{\,Z - P} ,
$$ {#eq:fit-scale}

where the scale $1/(2\pi) = 0.159155$ shows radians per second: a pole at $-1$ Hz reads $-1/0.159155 = -6.28318$
[@agilent35670a{}, p. 15-21].

A root deleted from a table changes the response everywhere. Far from the band a root acts as a constant there, since
$jf - z \approx -z$ and $1/(jf - p) \approx -1/p$ for $\lvert f\rvert \ll \lvert z\rvert, \lvert p\rvert$, and the
dialog keeps the band's level by correcting the gain as the 35670A does [@agilent35670a{}, p. 16-25]:

$$
K \to -\frac{K}{p}\ \text{when a pole } p \text{ is deleted} , \qquad
K \to -K z\ \text{when a zero } z \text{ is deleted} ,
$$ {#eq:fit-delete}

with $1/\lvert p\rvert^2$ and $\lvert z\rvert^2$ for a pair. The correction applies only to a root more than 10 times
above the band's top. A deletion inside the band changes the response by

$$
\frac{H_\mathrm{new}(f)}{H(f)} = jf - p \approx
\begin{cases}
-p , & \lvert f\rvert \ll \lvert p\rvert , \\
jf , & \lvert f\rvert \gg \lvert p\rvert ,
\end{cases}
$$ {#eq:fit-delete-in}

for a pole, which above the pole adds a slope of 20 dB per decade and 90°: deleting a root is a change of the model,
not of its detail. A pole and a zero close together, a doublet, change the response by at most

$$
\Delta L_\mathrm{max} = 20\log_{10}\left(1 + \frac{\lvert p - z\rvert}{\lvert \operatorname{Re} p\rvert}\right)
\ \mathrm{dB} ,
$$ {#eq:fit-doublet}

since $(jf - z)/(jf - p) = 1 + (p - z)/(jf - p)$ and $\lvert jf - p\rvert \ge \lvert \operatorname{Re} p\rvert$; twice
that for a doublet of pairs. For $p = -59.5429$ Hz and $z = -59.4952$ Hz,
$20\log_{10}(1 + 0.0477/59.5429) = 0.0070$ dB: the pair can go together, while either alone changes the band.

**The synthesis.** Show on the plots draws the table shown over the measurement it was fitted to, dashed, at 600
points spaced evenly in $\log f$ over the measurement's span, normalised as that measurement is shown. Add to the list
makes an entry of the model at the measurement's own frequencies, which the plots draw solid inside the band fitted and,
with the dialog's Fits dashed outside their band ticked as by default, dashed outside it.

**A fit relative to a reference.** With a measurement marked Ref, the dialog fits $G = H/R$, the reference interpolated
as the plots do it, in dB and unwrapped phase linear in $\log f$. To first order the relative errors add,
$\Delta G/G = \Delta H/H - \Delta R/R$, and with independent noise their powers add, so that

$$
\frac{1}{\mathrm{SNR}_G} = \frac{1}{\mathrm{SNR}_H} + \frac{1}{\mathrm{SNR}_R} , \qquad
s_G = -10\log_{10}\left(10^{-s_H/10} + 10^{-s_R/10}\right)\ \mathrm{dB} ,
$$ {#eq:fit-snr-ratio}

with $s$ the SNRs in dB: 43 dB over 35 dB gives $-10\log_{10}(10^{-4.3} + 10^{-3.5}) = -10\log_{10}(3.663\times10^{-4})
= 34.36$ dB, and a reference 40 dB above the measurement costs $10\log_{10}(1 + 10^{-4}) = 4.3\times10^{-4}$ dB. The
overlay and Add to the list multiply the model by the reference again. The fit takes the data as the plots show them:
a measurement shown with the 1k Norm, divided by the magnitude of its 1 kHz point ([@sec:fr-gate-norm]), is fitted as
shown, its level lowered by that magnitude in decibels. The dialog keeps the shift, so that the overlay and Add to the
list put the model back on the measurement as measured, which the plots then normalise as they show it.

**The time response.** The page's Time response panel shows a model's step or impulse response, computed exactly in
continuous time. The gateway converts the roots and the gain to radians per second by [@eq:fit-rad], refuses a model
with more zeros than poles or with a pole in the right half-plane, and for distinct poles forms the residues
$r_k$ of [@eq:fit-residue] in radians per second. With $u = t - T$,

$$
h(t) = \sum_k r_k\, e^{p_k u} , \qquad
s(t) = d_0 + \sum_k \frac{r_k}{p_k}\left(e^{p_k u} - 1\right) , \qquad u \ge 0 ,
$$ {#eq:fit-time}

and 0 before, where $s(t) = \int_0^u h\, d\tau$ adds $d_0 = K_\omega$ when $Z = P$, the step of the feedthrough
$K_\omega\,\delta(u)$, which the plotted impulse response leaves out and notes; a pole at 0 contributes $r_k u$ to the
step. The final value is $K_\omega \prod(-z_i)/\prod(-p_k)$. Poles that coincide within $10^{-6}$ of their size go
instead through a state-space model of the model, marched from sample to sample by a matrix exponential
[@almohy2009]. The step response's rise time from 10 to 90 % and its overshoot in % of the final value follow Åström
and Murray's definitions [@astrom_murray, §6.3, p. 6-21, Fig. 6.9]. The page asks for the response at 4000 points
spread evenly over the window.

**The scripts.** Save .m and Save .py write the measurement and the table as MATLAB and Python scripts: the
frequencies `f_hz`, the response `H` and its `snr_db`; the roots in hertz and in radians per second, `z = 2*pi*z_hz`
and `p = 2*pi*p_hz`; the gain `k`, $K_\omega$ of [@eq:fit-rad]; the delay `T` in seconds; and the model
`H_model`, which the script compares with the measurement. MATLAB's `zpk` carries the delay as its `InputDelay` only
when $T \ge 0$, since a negative input delay is not allowed; Python's model carries $T$ beside it.
