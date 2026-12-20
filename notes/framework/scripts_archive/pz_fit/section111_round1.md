<!-- block: 3563A paragraph, placed in Section 111.1 before "Table 274 lists these features" -->
**The 3563A.** HP's control-systems analyser fits in $s$ or in $z$, each with up to 40 poles and 40 zeros, a complex
pair counting two [H16, p. 16-48]. Its manual describes the fit as a weighted least-squares fit of a ratio of
polynomials, not iterative and the same for the same data and coherence [H16, pp. 16-2 to 16-3], and its Auto Order as
the 35670A's: the climb from one pole and one zero, the closest fit kept at the bounds, the reduction and the
cancellation, the coherence setting both tolerances [H16, pp. 16-3, 16-4 and 16-7 to 16-8]. A fit is good when its
error-to-signal level lies below a noise-to-signal level made from the coherence and the number of averages; the
coherence is not used for a swept sine, which gets a pseudo coherence, for synthesized data, which get a coherence of
1.0, or for fewer than four averages [H16, pp. 16-35 to 16-36 and 16-49]. Its automatic weighting comes from estimates of
the poles and zeros and from the variance and favours low frequencies, peaks and valleys, and a user weight from 0 to 1
is edited region by region [H16, pp. 16-37 and 16-56 to 16-57]. Fixed poles and zeros are synthesized and divided out of
the data before the fit [H16, p. 16-43]. In $s$ the numerator's order never exceeds the denominator's [H16, p. 16-3]. The
$z$ fitter takes a sample frequency of its own, its region must stay below half of it, and it may return poles outside
the unit circle, which the table highlights [H16, pp. 16-26, 16-30 and 16-50]. A delay is entered by the user in both
domains, a fraction of a sample as a time delay and whole samples as fixed poles at the origin [H16, pp. 16-38 and
16-52]. Its synthesis tables hold 22 lines each, convert between the domains by the bilinear transform with an optional
prewarping frequency, by impulse or step invariance and by their inverses, and can model a zero-order hold between a $z$
and an $s$ table [H16, pp. 17-2, 17-9 to 17-11 and 17-48 to 17-53]. The manual warns against fitting a response that is
partly sampled and partly analog, such as a D/A converter followed by an analog filter, with either fitter [H16,
p. 16-34]. An FRA measurement with one input is such a mixture, the digital stimulus against the captured response, which
is one reason the region stops below the converters' roll-off (Section 34.4); with a reference input the converters'
filters are common to both inputs and cancel in the ratio.

<!-- block: D13 row, appended to Table 282 -->
| D13. The z domain | (a) $s$ only, as the 35670A and the SR785; (b) $s$, and a table converted to $z$ by the bilinear transform with prewarping or by impulse invariance, for the filter editor; (c) also a fit in $z$, as the 3563A | (a) the features of the two instruments the user named; (b) lets a fitted model become a generator or input filter (Sections 31 and 32); (c) fits a digital device in its own terms, with a region below half its sample frequency and poles that may lie outside the unit circle [H16, pp. 16-26 and 16-30] | (a), with (b) as a later step |
