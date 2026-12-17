## 88. Normalization at 1 kHz switched per measurement in the FRA history

The user asked whether a measurement in the FRA page's history could be normalized at 1 kHz after it was measured, and
shown again without the normalization. Where the run has no 1 kHz point, the value there is to be interpolated; where
the run does not reach on both sides of 1 kHz, the change is to be refused with its reason. The user chose a button
beside the history's others, acting on the measurement picked last as they do, and the refusal on the history's note
line. It is built: the gateway sends the value a normalized result was divided by (Section 88.2), the page shows each
measurement as its switch says (Section 88.3), and the value at 1 kHz between two points is close for smooth responses
and not for a resonance near 1 kHz, which the page says it interpolated (Section 88.4).

### 88.1 The normalization was done once, when measuring

Only a stepped run on one input is normalized. With Normalize at 1 kHz ticked, the engine adds a 1 kHz step to the
run and refuses it when 1 kHz is not below half the rate (`engine/src/fra_run.cpp`); a run with a reference input is
never normalized, nor is an impulse run. The gateway divides H1 by the 1 kHz value of the result's info, then divides
by the input filter's response and applies the calibration's correction, and with either it normalizes again by their
value at 1 kHz (`gateway/src/fra.cpp`, `fra_unfilter` and `fra_renormalize` in `fra_calc.cpp`). The page received only
`normalized: true`, and its history stored that message, so a normalized measurement could not be shown otherwise, and
a measurement taken without Normalize could not be normalized afterwards.

### 88.2 The gateway sends the value H1 was divided by

A normalized result now carries `norm_db` and `norm_deg`, the value at 1 kHz that its H1 was divided by after the
filter's and the calibration's corrections: H1's gain plus `norm_db` and its phase plus `norm_deg` are the corrected
H1 as measured. The gateway finds them by applying the same corrections to the table before its normalization and
taking the difference from the normalized rows at the first point both have. Each correction multiplies every point
by a factor of the point's own frequency, and the normalization divides by one constant, so the difference is the same
at every point. `gateway/checks/fra_check.cpp` checks the plain case (the 1 kHz value of the result's info,
2 dB and −20°) and a stand-in calibration whose equaliser adds 0.5 dB and 3° per hertz above 100 Hz: at the first and
the last point, H1 plus `norm_db` and `norm_deg` is the corrected H1 as measured, to $10^{-6}$ dB and degrees.

### 88.3 The switch on the page

The history's buttons gain 1k Norm (`#fra-hist-norm`), between Ref and Save. It switches the measurement picked last
between normalized at 1 kHz and as measured; it is pressed (`aria-pressed`) while that measurement is shown normalized,
and the list's 1k Norm mark follows the switch. The switch is kept per measurement in this browser, in the history's
state under `scm-ui:/fra:history` (`norm`, by the entry's id), only where it differs from how the measurement was
measured (`web/fra_history.js`, `normShown` and `setNorm`). The measurement as shown (`shownResult` in `web/fra.js`)
is one of three:

- **As measured**, when the switch agrees with how the run was measured.
- **Normalized afterwards**: H1, and H2 of a run with a reference input, is divided by its own value at 1 kHz, the
  run's 1 kHz point where it has one, otherwise the value between the nearest points either side (Eq. 327); the gain
  then reads 0 dB and the phase 0° at 1 kHz. A run whose points do not lie on both sides of 1 kHz is refused, and the
  note line says "#4 covers 2 kHz to 20 kHz, not 1 kHz: not normalized" in the caution colour.
- **Shown as measured though normalized when measured**: `norm_db` and `norm_deg` are added back to H1. A run kept from
  before the gateway sent them is refused: "#4 was measured normalized, its 1 kHz value not kept".

A refusal stays on the note line while its measurement is the one picked last, until the next action in the list, and
leaves the measurement as it was. Everything that reads a measurement reads it as shown: the plots and their readouts,
the units (a normalized gain stays relative), the result line, which adds "(interpolated)" after "normalized at 1 kHz"
when the value was interpolated, Relative to Ref, the loop plots and margins, the limit lines' verdict, and Save and
Save norm. Save's CSV names the columns as shown (`relative_gain_db` when normalized) and adds a comment line when the
switch differs from how the run was measured, "# normalized at 1 kHz, interpolated between 909 Hz and 1.1 kHz by the
1k Norm switch" or "# as measured: the run's normalization at 1 kHz undone by the 1k Norm switch". The list's title and
the button's name how the measurement is normalized: at its 1 kHz point, between which two points, or when measured.
The SNR, the coherence, the harmonics and the group delay do not change; the Impedance and Calibration pages take the
gateway's results, not the page's view.

### 88.4 The value at 1 kHz between two points

Between the nearest points $f_1 < f_0 < f_2$ that have both a gain and a phase, with $f_0 = 1\,\mathrm{kHz}$, the page
takes the gain $L$ in dB and the phase $\varphi$ in degrees as straight lines against $\log f$ (`responseAt` in
`web/fra_math.js`):

$$
\begin{aligned} L(f_0) &= L(f_1) + t\left[L(f_2) - L(f_1)\right],\\ \varphi(f_0) &= \varphi(f_1) + t\,\Delta\varphi,\qquad t = \frac{\ln(f_0/f_1)}{\ln(f_2/f_1)},\end{aligned}\tag{327}
$$

$\Delta\varphi$ being $\varphi(f_2) - \varphi(f_1)$ brought into $[-180^\circ, 180^\circ)$, so that a phase that wraps
between the two points steps the shorter way round. The FRA form's default grid, 100 Hz to 10 kHz in 20 points,
$f_k = 10^{2 + 2k/19}$ Hz, puts $f_1 = 885.87$ Hz ($k = 9$) and $f_2 = 1128.84$ Hz ($k = 10$) either side of 1 kHz,
1.2743 times apart. Their product is $10^{2 + 18/19} \cdot 10^{2 + 20/19} = 10^6\ \mathrm{Hz^2}$, so 1 kHz is their
geometric mean and $t = 1/2$.

For a first-order low-pass with its corner at $f_c = 1$ kHz, $L(f) = -10\log_{10}\left[1 + (f/f_c)^2\right]$ and
$\varphi(f) = -\arctan(f/f_c)$:

$$
L(f_1) = -10\log_{10}(1 + 0.784760) = -2.51580\ \mathrm{dB},\qquad L(f_2) = -10\log_{10}(1 + 1.274275) = -3.56843\ \mathrm{dB},
$$

$$
L(f_0) = \tfrac{1}{2}(-2.51580 - 3.56843) = -3.04211\ \mathrm{dB},
$$

against the true $-10\log_{10} 2 = -3.01030$ dB, an error of $-0.032$ dB. The phase comes out exact: with
$f_1 f_2 = f_c^2$, $\arctan(f_1/f_c) + \arctan(f_2/f_c) = 90^\circ$, so the mean of $-41.54^\circ$ and $-48.46^\circ$ is
$-45^\circ$, the true value. Table 210 gives four examples, and Figure 230 draws two of them.

*Table 210. The value at 1 kHz interpolated by Eq. (327) on the default grid, against the true one, for four responses
($s = jf/f_r$ for a resonance at $f_r$). From `scripts_archive/fra_norm/fra_norm_examples.py`; the same values are the
references of `frontend/checks/fra_math_check.js`, section 9.*

| Response | Interpolated | True | Error |
|---|---|---|---|
| First-order low-pass, corner at 1 kHz | −3.042 dB, −45.00° | −3.010 dB, −45.00° | −0.032 dB, 0.00° |
| $1/(s^2 + s + 1)$, $f_r = 1$ kHz | −0.249 dB, −90.00° | 0.000 dB, −90.00° | −0.249 dB, 0.00° |
| $1/(s^2 + s/5 + 1)$, $f_r = 1$ kHz | 10.042 dB, −90.00° | 13.979 dB, −90.00° | −3.937 dB, 0.00° |
| $1/(s^2 + s/5 + 1)$, $f_r = 3$ kHz | 1.034 dB, −4.36° | 0.999 dB, −4.29° | +0.035 dB, −0.07° |

The error follows the curvature of $L$ against $\log f$ between the two points: small where the response bends
gently, as a first-order corner or a resonance well away, and large where a peak lies between them, as a resonance of
$Q = 5$ at 1 kHz, whose peak of 13.98 dB stands above both neighbours, so that the line between them misses it by
3.94 dB. The phases of the symmetric cases are exact for the reason given above. Where the response near 1 kHz is sharp,
a run with Normalize ticked, which measures the 1 kHz point, avoids the interpolation; the list's title and the result
line say when the value was interpolated, and between which points.

![Figure 230](figures/framework_fra_norm_interp.png)

*Figure 230. The value at 1 kHz between the default grid's points either side, 885.9 Hz and 1128.8 Hz, for a
first-order low-pass with its corner at 1 kHz (blue) and a resonance of Q = 5 at 1 kHz (red): the response, the two
points, the straight line between them against log f (dashed), the true value at 1 kHz (filled) and the interpolated
one (open). From `scripts_archive/fra_norm/fig_fra_norm.py`.*

### 88.5 Checks

- `gateway/checks/fra_check.cpp`: `norm_db` and `norm_deg` of a normalized result without corrections, and with a
  stand-in calibration, H1 plus them equal to the corrected H1 as measured; 130 checks pass, and so do the gateway's
  other 31 check programs.
- `frontend/checks/fra_math_check.js`, section 9: Table 210's four cases against the NumPy references to $10^{-5}$, a
  measured 1 kHz point taken as it is, a phase across 180°, a run from 2 kHz to 20 kHz without a value at 1 kHz, a
  normalization of H1 and H2 and its undoing to $10^{-9}$.
- `frontend/checks/fra_page_check.js`, "the 1k Norm switch": a run without a 1 kHz point switched on, its gain and phase
  less the interpolated 3 dB and −25°, the button pressed, the mark and its title, the result line, the state kept, the
  CSV's comment line and header; switched off again; a run from 2 kHz to 20 kHz refused on the note line in the caution
  colour, and the note ended by the next action; a normalized run switched off with `norm_db` and `norm_deg` added
  back, and its CSV; a normalized run without them refused. All 27 Node page checks pass.
- Not tried live: a run against a gateway and an engine, and the page in a browser.
