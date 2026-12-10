"""Section 36.7: why the calibration live check's sample difference against the compiled gateway is acceptable, and how
the check judges it instead (Eqs. 116 and 117, Figure 91, from fig_gateway_eq.py); open item 1's last sentences.

Argument: the repository root.
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
s = p.read_text(encoding="utf-8")

OLD_STEP4 = """The calibration
check's step 4 compares the engine's filtered ring with SciPy's filter using an equaliser that the check designs
itself in Python. Against the compiled gateway the two designs now have the same number of sections (2 and 2), but
their coefficients differ within the rounding spread described below, so the ring differs by $3.4\\times10^{-5}$
against the check's tolerance of $10^{-6}$. The check would need the coefficients the gateway loaded, which neither
gateway publishes (open item 1).
"""

NEW_STEP4 = r"""The calibration
check's step 4 is treated in the next paragraphs.

**Why the calibration check's sample difference is acceptable.** Step 4 of `calibration_end_to_end_check.py` gives
input 1 a curve (a shelf of 6 dB above 3 kHz, 40 points from 20 Hz to 20 kHz), turns the compensation on, filters the
raw ring with an equaliser it designs itself with Python's `design_equaliser`, and compares the result with the
engine's filtered ring sample by sample, within $10^{-6}$. Against the Python gateway, which designs the same
equaliser, the largest difference is $2.3\times10^{-10}$. Against the compiled gateway it is $4.6\times10^{-5}$ at an
input peak of 0.0214 FS ($3.4\times10^{-5}$ at 0.013 FS in an earlier run). That difference is the difference between
two equalisers that both meet the contract, and it lies where the contract asks nothing, as the following four points
show (the numbers come from `scripts_archive/fig_gateway_eq.py`, at 48 kHz, the rate of the live runs).

1. Both designs meet the same tolerance. Each has two sections (a low shelf and a high shelf), and their largest error
   against the target over the curve's range is 0.0228 dB for Python's and 0.0224 dB for the compiled one, against
   the tolerance $T = 0.1$ dB (interfaces.md, Section 22.2).
2. They differ below the curve's range (Figure 91). Between 20 Hz and 20 kHz, the magnitude of the compiled
   equaliser over Python's lies between $-0.0031$ and $+0.0024$ dB. Below 20 Hz the curve has no points, the target
   tapers to 0 dB by rule, and the design's error is not counted (Section 29); there the two solvers' paths, which
   part at the rounding level (open item 1), leave the low shelf in different places, and the ratio reaches
   $+0.25$ dB at 9 Hz. The compiled low shelf's pole radius is 0.999867, against 0.998812 for Python's.
3. The difference of the impulse responses bounds the difference of the rings. For any input $x$, the two filtered
   signals differ by the convolution of $x$ with the difference of the impulse responses, so

   $$
   |y_\mathrm{c}[n] - y_\mathrm{p}[n]| = \Bigl|\sum_k \bigl(h_\mathrm{c}[k] - h_\mathrm{p}[k]\bigr)\,x[n-k]\Bigr|
   \le \lVert h_\mathrm{c} - h_\mathrm{p} \rVert_1 \max_n |x[n]|, \tag{116}
   $$

   where $h_\mathrm{c}$ and $h_\mathrm{p}$ are the compiled and the Python equaliser's impulse responses and
   $\lVert\cdot\rVert_1$ is the sum of absolute values. Summed over $2^{17}$ samples (the tail of the last 1000
   contributes $8\times10^{-11}$), $\lVert h_\mathrm{c} - h_\mathrm{p} \rVert_1 = 0.0524$. With the run's input peak
   of 0.0214 FS the bound is $0.0524 \times 0.0214 = 1.1\times10^{-3}$, 24 times the observed $4.6\times10^{-5}$.
   The observed value sits well under the bound because the room's input is mostly low-frequency, where the designs
   differ, but not concentrated at 9 Hz: a simulated noise of the same kind (power falling as $1/f$, peak 0.013 FS)
   gives a largest difference of $9.8\times10^{-5}$, and white noise of that peak only $5.5\times10^{-6}$.
4. The compiled filter's starting state decays more slowly than the check assumes. The check skips the frames in
   which a different starting state still shows, choosing $k$ from Python's largest pole radius $r_\mathrm{p}$ so that
   $r_\mathrm{p}^k \le 10^{-9}$, and caps $k$ at half the block: $k = 16\,320$ frames in the run. For the compiled
   design's radius $r_\mathrm{c} = 0.999867$, $r_\mathrm{c}^{16\,320} = 0.115$, so up to 11.5 % of the starting-state
   difference (0.00127 FS before the skip in that run) may remain in the compared frames. It too lies near 1 Hz.

**How the check judges the compiled gateway.** Against the compiled gateway the sample comparison is therefore printed
as information, and a check that holds for any two equalisers meeting the contract judges the engine instead: in
each third-octave band $b$ that lies wholly inside the curve's range, the engine's band gain, measured from the two
rings, against the band gain of the equaliser designed in the check. Each design is within $T$ of one target at
every point of its grid inside the range, so at those points the two magnitudes differ by at most $2T$, and a band's
power gain, a mean of $|H|^2$ weighted by the input's power spectrum $S_x$, keeps that bound:

$$
\left| 10 \log_{10} \frac{\sum_{f \in b} |H_\mathrm{c}(f)|^2\, S_x(f)}{\sum_{f \in b} |H_\mathrm{p}(f)|^2\, S_x(f)} \right|
\le 2T, \tag{117}
$$

where $H_\mathrm{c}$ is the engine's equaliser, whose band gain the check measures as $\sum_{f \in b} S_y(f) /
\sum_{f \in b} S_x(f)$ from the filtered ring's and the raw ring's power spectra (Welch, 16 384 points), and
$H_\mathrm{p}$ the equaliser designed in the check. The bound holds because the left side's ratio is a weighted mean
of $|H_\mathrm{c}|^2 / |H_\mathrm{p}|^2$ with the non-negative weights $|H_\mathrm{p}|^2 S_x$, and a weighted mean lies
between the least and the largest of what it averages. With $T = 0.1$ dB the bound is 0.2 dB, and the check adds
0.01 dB for the measurement, 0.21 dB in all. The measurement itself errs by 0.0005 dB on a simulated run and by
0.0075 dB (in the lowest band, at 25 Hz) on the live run against the Python gateway, where the two equalisers are the
same and the whole difference is measurement. Against the compiled gateway the 29 bands from 25 Hz to 16 kHz differ
by at most 0.0033 dB, and the check passes. The same check runs against the Python gateway, where it passes beside
the sample comparison.

![Figure 91](figures/framework_port_eq.png)

*Figure 91. The compiled gateway's equaliser over the Python gateway's, in dB, for the calibration check's curve at
48 kHz; shaded, the curve's range, inside which Eq. (117) bounds the ratio by twice the tolerance (dashed). Below
20 Hz the target is a rule, not data, and the two designs differ. Drawing: `scripts_archive/fig_gateway_eq.py`.*
"""

OLD_ITEM1 = """ The calibration live check's step 4 needs the loaded coefficients to pass against
   the compiled gateway: either both gateways publish them (for example as a CSV part of the Calibration page), or
   the check compares within a tolerance; the choice is the user's."""
NEW_ITEM1 = """ The user accepted the difference this leaves in the calibration live check's
   step 4; the check judges the compiled gateway by Eq. (117) instead (Figure 91)."""

for old, new in ((OLD_STEP4, NEW_STEP4), (OLD_ITEM1, NEW_ITEM1)):
    n = s.count(old)
    if n != 1:
        sys.exit(f"expected one match, found {n}: {old[:70]!r}")
    s = s.replace(old, new)
p.write_text(s, encoding="utf-8", newline="")
print("framework_plan.md: 2 edits")
