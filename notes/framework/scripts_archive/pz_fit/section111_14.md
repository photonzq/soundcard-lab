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
response, and the better of the two is kept. The weights come from each point's SNR (Eq. 459) with the floor
$\epsilon$ a setting, 0 by default; uniform and relative weights can be chosen instead. The delay is none, entered, or
fitted, starting from the phase's slope over the top octave (Eq. 460) and refined with the roots.

**The order.** At most 20 poles and 20 zeros. Max Order, the default, climbs from one pole and one zero within the
bounds; a fit is good by the test chosen in the settings, Eq. 456 with its margin $k$ (3 by default) or Eq. 457 with its
$S_0$ (2, as the patent); after a good fit one zero fewer is tried at a time, each fitted again, while the fit stays
good, the denominator kept; then a pole and a zero are cancelled together while the fit without them stays good. Fixed
Order fits the numbers given and offers the cancellation as a button. Poles and zeros the user enters as fixed are kept.

**Tables and the synthesized curve.** Each measurement keeps its own fit: its table and the settings that made it.
Two free tables, as the SR785's, take models typed in or a fit copied into them with "Copy to table 1" and "Copy to
table 2", to be edited by hand; any table is shown in pole-zero, pole-residue or polynomial form with its gain, delay
and frequency scale (Eqs. 461 to 463), and a root deleted far from the band corrects the gain (Eq. 464). A table's
response is drawn over the measurement on the magnitude, phase and group-delay plots and is also added to the
measurements' list as an entry of its own, marked as synthesized with the table that made it, so that it can be the
reference, divide a measurement, be exported and kept. The roots are drawn on the map of `polezero.js` in the s-plane.
There is no $z$ domain: no fit in $z$ and no conversion of a table to $z$.

**The controls.** The fit's controls sit in a non-modal dialog opened from the measurements' list, which opens with
`show()` and closes with Escape and Close, as the program's other settings dialogs do. It holds the setup of
Section 111.9, the table, the buttons, and a status line of fixed size; each control is explained behind an info icon.
The fit's settings are kept with the FRA page's other settings in the gateway and in presets (Section 86), and the
request and the reply are written into `interfaces.md` when they are built.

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
the refinement, the climb, the reduction and the cancellation, checked against `pz_fit_candidates.py` on responses A to E
(Section 111.11). Then the request and the reply, the dialog and the table. Then the two free tables, the three forms,
the synthesis and the measurement entry. Then the presets and the exports, and last the loopback through the generator's
filter and a real device.
