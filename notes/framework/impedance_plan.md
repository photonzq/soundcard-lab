# An impedance analyser built on the frequency response: a plan

The program can already measure a two-channel frequency response and run a lock-in with ratios. An impedance analyser
needs little more than that: a known resistor in series with the device, the ratio of two input voltages, and a
correction that removes the fixture and the interface from the result. This note plans that app as an extension of the
frequency-response measurement (`interfaces.md`, Section 13) and of the lock-in (Section 16). Section 3 reviews how
Zurich Instruments' MFIA, Red Pitaya, Keysight's measurement handbook and the sound-card programs that already measure
impedance go about it. The sections after it give the fixtures, one flow diagram for each, the error budget that decides
between them, the calibration, the results, the software and an order of work. Nothing here is built yet; the decisions
that are the owner's are collected in Section 10.

## 1. The measurement in two equations

The app measures the complex impedance $Z(f)$ of a two-terminal device, from a few hertz to below half the sample
rate, by driving it from an output through a reference resistor $R$ in series and reading two voltages to ground as
complex amplitudes at the test frequency: $U_1$ at the output and $U_2$ across whichever of the two parts is connected to
ground (Figure 1). The ratio

$$
H = \frac{U_2}{U_1}
$$

is what the program already measures: the frequency response of input 2 against input 1 as the reference ($H_1$ of the
two-channel stepped sine), or the ratio of two lock-in demodulators on the same tone. With the reference resistor first
and the device to ground (Figure 1 a), the current is $(U_1 - U_2)/R$ and

$$
Z = R\,\frac{H}{1 - H} ; \tag{1}
$$

with the device first and the resistor to ground as a shunt (Figure 1 b), the current is $U_2/R$ and

$$
Z = R\,\frac{1 - H}{H} . \tag{2}
$$

$Z$ is in ohms when $R$ is; $U_1$ and $U_2$ may be in volts or in full-scale units, since only their ratio enters. LIMP
and REW use the first order, LIMP writing $Z = R/(U_1/U_2 - 1)$ [A7, §2.1, p. 4] and REW
$Z = R_\mathrm{sense}\,V_\mathrm{right}/(V_\mathrm{left} - V_\mathrm{right})$ [R13]; Red Pitaya uses the second
[RP1; RP2, lines 483–513]. Section 6 shows why the app should offer both and pick the order by $|Z|$ against $R$.

**A worked case.** A loudspeaker of nominal 8 Ω behind $R = 100$ Ω (reference first), measured at 1 kHz with
$H = 0.0741\,e^{j\,2.0°}$: $Z = 100 \times 0.0741\,e^{j\,2.0°}/(1 - 0.0741\,e^{j\,2.0°}) = 8.00 + 0.30j$ Ω, so
$|Z| = 8.00$ Ω at a phase of 2.2°.

So the engine needs no new measurement for a first version. The new parts are the fixture, Eqs. (1) and (2), the
calibration of Section 5 and the page.

## 2. What the program already has

The extension rests on four pieces that exist and are checked.

- **The two-channel stepped sine** (`interfaces.md`, Section 13; command 70 with a reference channel). It plays one
  frequency at a time on an output, demodulates four non-overlapping Hann-weighted windows of each dwell on both
  inputs, and reports $H_1 = G_{xy}/G_{xx}$, $H_2 = G_{yy}/G_{yx}$ and the coherence $\gamma^2$ per frequency. With
  input 1 as the reference ($x$) and input 2 as the response ($y$), $H_1$ is the $H$ of Section 1, averaged as a
  complex quantity. Normalization must be off.
- **The swept and noise responses with a reference channel** (command 73). A logarithmic sweep, periodic noise or a
  maximum-length sequence with input 1 recorded as the reference gives $H(f)$ over the whole band in one run.
- **The lock-in** (Section 16). A demodulator takes one channel or the difference of two, a generator tone as its
  reference, and "Ratio to" another demodulator, which divides their complex outputs in the engine
  (`engine/src/lockin.cpp`). With the reference first, a demodulator on input 2 with ratio to a demodulator on input 1
  minus input 2 outputs $U_2/(U_1 - U_2) = Z/R$ directly; with the device first, a demodulator on input 1 minus input 2
  with ratio to one on input 2 does the same. The engine also gives their mean and standard deviation over the
  statistics window.
- **Outputs beside each other** (Section 8.5). The excitation plays on chosen outputs while the others stay free.

Two pieces are missing: calibration in volts (the plan's step A1), needed only to state the drive level and the
device's current in physical units, and the exchange formats (ZMA and CSV), which the plan already lists.

## 3. How the established instruments do it

Four kinds of tool were read: a laboratory impedance analyser (Zurich Instruments' MFIA), a low-cost instrument whose
code is open (Red Pitaya), the reference text on measurement methods (Keysight's handbook), and the programs that
already measure impedance with a sound card or a USB instrument. Table 1 sets them side by side; the paragraphs after
it give what each contributes to this plan.

*Table 1. How six tools measure impedance.*

| Tool | Circuit | Ratio formed | Calibration | Ranges | Results and flags |
|---|---|---|---|---|---|
| Zurich Instruments MFIA | Four or two terminals; the device's low side into a transimpedance current input, the voltage read differentially [Z1, "Introduction", Figs. 1–2] | $V/I$ from two lock-in demodulators [Z1; Z2, Table 4] | Factory channel matching, then the user's S, O, L, SO, SL, OL, SOL or LLL on a frequency grid with linear or PCHIP interpolation [Z2, Table 5; Z3, Table 2] | Eight current ranges, auto or by frequency zone [Z2, Table 3; Z3, Table 10] | Eleven representations chosen by hand; confidence indicators per point [Z2, Tables 2–3] |
| Red Pitaya LCR meter and impedance analyser | Device first, shunt to ground; IN1 at the source, IN2 across the shunt [RP1] | $R\,(V_1 - V_2)/V_2$ from flat-top-windowed FFTs [RP2, lines 483–513] | Open/short present in name but not active in the current code [RP2, lines 209–210, 354–357] | Shunts of 10 Ω to 1 MΩ, auto-switched to keep $\lvert V_2/V_1\rvert$ between 0.15 and 0.85 [RP2, lines 283–295] | $\lvert Z\rvert$, phase, $R$, $X$, $C$, $L$, $D$, $Q$, series or parallel [RP1] |
| Keysight handbook | I-V method, auto-balancing bridge and others [K1, pp. 24–27] | $Z = R\,V_1/V_2$ or $R_r V_x/V_r$ [K1, Figs. 2-3, 2-6] | Open/short and open/short/load formulas [K1, p. 74; App. B–C, pp. 147–148] | Best accuracy near the range's full scale, with hysteresis [K1, §2.4.3, p. 35] | Series below 1 kΩ, parallel above 100 kΩ [K1, Fig. 1-15, p. 15] |
| ARTA LIMP | Reference first, two inputs to ground [A7, Fig. 2.1] | $R/(U_1/U_2 - 1)$, stepped sine or cross-spectra [A7, pp. 4, 7] | One open calibration for the gain ratio and the inputs' impedance [A7, §4.7, pp. 27–29] | One resistor; $R/100$ to $100\,R$ [A8, p. 29] | Impedance, Thiele–Small parameters [A7] |
| REW | Reference first [R13] | $R\,V_\mathrm{right}/(V_\mathrm{left} - V_\mathrm{right})$ | Open, short, reference resistor, in turn [R13] | One resistor, 100 Ω on a headphone output | Impedance, component values at the cursor, Thiele–Small fits [R13] |
| Digilent WaveForms | Either order, chosen by the user [W1] | Two-channel ratio | Open/short; the probes' R and C entered [W1] | One resistor; warning when $\lvert Z\rvert/R$ or $R/\lvert Z\rvert$ exceeds 25 [W1] | $\lvert Z\rvert$, $R_s$, $X_s$, $\lvert Y\rvert$, $G_p$, $B_p$, $L$, $C$, $D$, $Q$, Nyquist [W1] |

**Zurich Instruments.** The MFIA measures voltage and current "directly without the need of a feedback loop, e.g.
balanced bridge configuration", which is why it reaches down to 1 Hz [Z4, first paragraph]. Its calibration has two
layers: an internal calibration made at the factory that "matches all voltage and current ranges over the frequency
range", and a user compensation applied on top of it [Z2, Table 5]. The open step yields the fixture's stray capacitance
and leakage, the short its series inductance and resistance, and the load "effects that go beyond the L/R/C/G circuit",
such as cable delays and gain [Z1, "Test Fixtures and Compensation", Fig. 3]; a short must be much smaller and an open
much larger than the device, and a load should be "of similar magnitude as DUT impedance" [Z1, "Which Compensation
Method?", Table 1]. The compensation is measured on a frequency grid of up to hundreds of points and interpolated
linearly or by PCHIP, checked against the stated load (Validation), and stored with its settings [Z2, Table 5]. The
manual does not print the correction's equations. Each measured point carries confidence flags [Z2, Tables 2 and 3]:
"Suppression", when a small error in the dominant parameter makes a large one in the secondary parameter; "Strong
Compensation", when the correction is large; "Open Detected"; current or voltage under- and overflow; a frequency above
the current range's bandwidth; a negative $Q$ or $D$; and a too-low $|Z|$ for two terminals. Its basic accuracy of
0.05 % [Z3, Table 2] applies to $|Z|$ and not to the real or imaginary part or to the representation's parameters [Z5,
Note]. The representation (series or parallel R-C, R-L, $D$ or $Q$ with $C$ or $L$, admittance, dielectric) is chosen by
the user, not automatically [Z2, Table 3].

**Red Pitaya.** Its impedance analyser and LCR meter put the device first and a shunt to ground: IN1 at the source,
IN2 across the shunt [RP1, the connection figure], and the code forms $Z = R\,\hat V_{12}/\hat V_2$ from the spectra of
$v_1 - v_2$ and $v_2$ at the test frequency [RP2, lines 494–513]. The current code's calibration is a stub: the
calibration branch is empty [RP2, lines 209–210], and the open/short correction that runs when calibration files exist
(`z_final = z_open - ((z_short - z_measured) / (z_measured - z_open))`, line 356) is not Keysight's formula, whereas
an older version had the correct open/short/load [RP3, lines 978–980]. Its automatic shunt selection steps the shunt up
when the smaller of the two inputs' peak-to-peak voltages falls below 0.15 of the larger and down above 0.85 [RP2,
lines 283–295]; for a resistive device that keeps $|Z|$ between about $0.18\,R$ and $5.7\,R$. It states a basic accuracy
of 1 % on the STEMlab 125-14 [RP4].

**Keysight.** The handbook gives the I-V method as $Z_x = (V_1/V_2)\,R$ [K1, Fig. 2-3, p. 24] and the error model that
makes every such method U-shaped in $|Z|$: a short-offset term $Z_s/Z_x$ that dominates at low impedance and an
open-offset term $Y_o Z_x$ that dominates at high impedance, on top of a proportional term [K1, App. A.2, pp. 139–140].
It prints the open/short correction $Z_\mathrm{dut} = (Z_{xm} - Z_s)/[1 - (Z_{xm} - Z_s)Y_o]$ [K1, Fig. 4-4(d),
p. 74] and the open/short/load correction [K1, App. C, Eq. (14), p. 148], which is Eq. (7) below. It suggests the
series model below 1 kΩ and the parallel model above 100 kΩ [K1, Fig. 1-15, p. 15], and notes that for $D < 0.03$ the
series and parallel capacitances differ by less than 0.1 % [K1, p. 18].

**The sound-card programs and two low-cost instruments.** LIMP models the inputs' impedance and the channels' gain
ratio and removes them with one open calibration [A7, §4.7, Fig. 4.22]; it refuses a calibration whose channels differ
by more than 3 dB and warns that 0.1 dB of mismatch can turn a capacitor into an inductor [A8, pp. 27, 45]. REW
calibrates in three steps, open (the gain ratio), short (the leads) and a reference resistor (the channels' frequency
response), refuses an open calibration above 2 dB of mismatch, and repeats them when the leads or the sample rate change
[R13]. The QA40x software measures across a small sense resistor and warns of the "zero-current floor" set by the
current amplifier's common-mode rejection [Q2]. Digilent's WaveForms lets the user choose the order of the device and
the resistor, enter the probes' resistance and capacitance, and warns when the ratio of $|Z|$ to $R$ passes 25 [W1].
The AD5933 calibrates with one known resistor as a gain factor and a system phase [AD1, pp. 17–20].

**What this plan takes from them.** Two layers of calibration (a channel match, then a fixture compensation of open,
short and load); the correction of Eq. (7); a frequency grid for the compensation with interpolation; validation of the
load and a warning for a strong correction; both orders of device and resistor; a ratio window that suggests another
resistor; representations chosen by the user with the Keysight guide as a suggestion; flags per point; accuracy stated
for $|Z|$. What does not transfer: dc bias and dc resistance (the interface's inputs and outputs are ac-coupled),
switched current ranges and four-terminal sensing (a sound card has two inputs with a common ground), and Red Pitaya's
acquisition details.

## 4. The fixtures

The fixture decides which voltages the inputs read and therefore how errors enter. Figure 1 draws the four that suit a
sound card, and Figures 2 to 5 give each design as a flow diagram with its verdict.

![Figure 1](figures/impedance_fixtures.png)

*Figure 1. The fixtures: (a) the reference resistor $R$ first and the device $Z$ to ground; (b) the device first and
$R$ to ground; in both, input 1 reads $U_1$ at the output and input 2 reads $U_2$ across the part at ground; (c) the
device on the high side and $R$ to ground, each read by a balanced input; (d) the device into the virtual ground of a
current-to-voltage converter with feedback resistor $R_f$. The source is an output of the interface. Drawing:
`scripts_archive/fig_impedance.py`.*

### 4.1 A series pair in either order (chosen)

This fixture works with any interface that has two inputs, balanced or not, and needs only a resistor, leads and a way
to swap the two parts. Reference first is what LIMP and REW use [A7, Fig. 2.1; R13], device first what Red Pitaya uses
[RP1], and WaveForms offers both [W1]. Figure 2 gives its flow.

![Figure 2](figures/impedance_series_ref.png)

*Figure 2. The series pair: the output drives $R$ and the device in series, in either order; input 1 reads $U_1$ at the
output and input 2 reads $U_2$ across the part at ground; the engine gives the ratio and the gateway the corrected
impedance by Eq. (1) or (2).*

The two orders differ in what the inputs load and in where an error after the calibration is amplified (Section 6).
With the reference first, input 2 sits across the device, so its impedance loads the device and matters for large
$|Z|$; and the subtraction in Eq. (1) amplifies a drift of the gain ratio when $|Z| \gg R$. With the device first, input
2 sits across $R$, so its impedance only changes $R$ by a known, small amount and never touches the device; and Eq. (2)
amplifies a drift when $|Z| \ll R$. So the reference first suits $|Z| < R$ and the device first $|Z| > R$; the page
suggests the order from the last sweep and records it with the result.

### 4.2 Balanced inputs across the device and across the reference (an option)

Where both inputs are balanced, input 1 can read the voltage $V_Z$ across the device and input 2 the voltage $V_R$ across
a reference resistor to ground (Figure 1 c). Then

$$
Z = R\,\frac{V_Z}{V_R} , \tag{3}
$$

with no subtraction. The price is the common mode: the input across the device sits at $V_R$ above ground, and a finite
common-mode rejection $\mathrm{CMRR}$ adds about $V_R/\mathrm{CMRR}$ to $V_Z$, a relative error of $(R/|Z|)/\mathrm{CMRR}$
that grows at low impedance, the floor the QA40x documentation describes for its current sense [Q2]. For the Scarlett
2i2 the user guide states neither whether the line inputs are balanced nor a common-mode rejection [S1, pp. 43–44]; its
converter alone rejects 100 dB typical [IF3, p. 6], but the analog stages before it set the interface's figure. So this
fixture and its floor are conditions to measure. Figure 3 gives its flow.

![Figure 3](figures/impedance_differential.png)

*Figure 3. The balanced fixture: no subtraction, but the inputs' common-mode rejection sets a floor.*

### 4.3 A current-to-voltage converter (an option on a small board)

The MFIA and Keysight's bridges keep the device's low side at a virtual ground and measure its current with a
transimpedance amplifier whose range is switched [Z1, Fig. 1; K1, Fig. 2-6]. On a sound card that is a small board: an
op amp with a feedback resistor $R_f$, input 1 at the drive and input 2 at the op amp's output, $U_2 = -I R_f$, so

$$
Z = -R_f\,\frac{U_1}{U_2} . \tag{4}
$$

The device's low side then carries no voltage, no input loads it, and a switched $R_f$ gives ranges as an instrument
has. The board is the cost; the photodiode notes' transimpedance designs apply to it directly. Figure 4 gives its flow.

![Figure 4](figures/impedance_tia.png)

*Figure 4. The current-to-voltage fixture on a small board.*

### 4.4 One input and the generated signal (rejected)

The single-channel frequency response uses the generated sine as its reference. For an impedance that leaves the
output's gain, its frequency response and its source impedance in the result, since the drive is never measured;
calibrating them out needs the same standards as Section 5 and still leaves their drift. This design is not offered
(Figure 5).

![Figure 5](figures/impedance_single.png)

*Figure 5. One input with the generated waveform as the reference: the drive is not measured.*

## 5. The calibration: a channel match, then open, short and load

Every fixed, linear imperfection between the device and the numbers turns the true impedance $Z$ into a measured one
$Z_m$ by a bilinear map, and three known standards determine that map at each frequency. So one procedure covers the
channels' gain and phase mismatch, the inputs' own impedance, the leads, the crosstalk between the inputs and the
reference resistor's tolerance. Following Zurich Instruments' two layers, the app separates a channel match, which
belongs to the interface, from a fixture compensation, which belongs to the leads and the resistor.

**Why the map is bilinear.** For the reference-first order, the inputs' impedance $Z_\mathrm{in}$ loads both nodes and
input 2 reads $a U_2$ with a complex gain ratio $a$ against input 1. LIMP's analysis of this circuit [A7, §4.7,
pp. 27–28, Fig. 4.22] gives

$$
Z = \frac{R\,Z_\mathrm{in}}{R + Z_\mathrm{in}}\;\frac{1}{\dfrac{U_1}{U_2}\,\dfrac{a\,Z_\mathrm{in}}{R + Z_\mathrm{in}} - 1} , \tag{5}
$$

and its open calibration measures the factor $a Z_\mathrm{in}/(R + Z_\mathrm{in}) = U_{2,\mathrm{cal}}/U_{1,\mathrm{cal}}$
with the device removed. In general the fixture with the interface is a linear two-port between the device and the two
inputs, so $H$ is a bilinear function of $Z$, and $Z_m$ of Eq. (1) or (2) is a bilinear function of $H$; their
composition is again bilinear:

$$
Z_m = \frac{\alpha Z + \beta}{\gamma Z + 1} . \tag{6}
$$

**The three standards.** A short ($Z = 0$) gives $Z_s = \beta$, an open ($Z \to \infty$) gives $Z_o = \alpha/\gamma$,
and a load of known impedance $Z_\mathrm{std}$ gives $Z_{lm}$. Solving Eq. (6) for $Z$ and eliminating $\alpha$, $\beta$
and $\gamma$ with these three readings:

$$
\gamma = \frac{Z_{lm} - Z_s}{Z_\mathrm{std}\,(Z_o - Z_{lm})} , \qquad
Z = \frac{Z_m - Z_s}{\gamma\,(Z_o - Z_m)} = Z_\mathrm{std}\,\frac{(Z_o - Z_{lm})(Z_m - Z_s)}{(Z_{lm} - Z_s)(Z_o - Z_m)} , \tag{7}
$$

the same as Keysight's Eq. (14) [K1, p. 148] with the signs of both factors reversed. Every quantity is complex and
taken at the same frequency. With the open and the short alone, the fixture is a series impedance $Z_s$ followed by a
shunt admittance $Y_o = 1/(Z_o - Z_s)$, and

$$
Z = \frac{Z_m - Z_s}{1 - (Z_m - Z_s)\,Y_o} , \tag{8}
$$

Keysight's Fig. 4-4(d) [K1, p. 74]; it corrects the leads and the inputs' loading but not the gain ratio of the two
channels, which Zurich Instruments states for its SO mode [Z2, Table 5]. A numerical check with a random bilinear map
recovered the true impedance from Eq. (7) to machine precision, and a series-plus-shunt fixture from Eq. (8).

**The channel match.** With both inputs connected to the same node (the output, through the fixture's input-1 lead),
the stepped sine measures $H_\mathrm{match}(f)$, the gain and phase of input 2 against input 1. Every later ratio is
divided by it,

$$
H = \frac{H_\mathrm{meas}}{H_\mathrm{match}} , \tag{9}
$$

before Eq. (1) or (2). This step belongs to the interface, its inputs, their gain settings and the sample rate, not to a
fixture, so it is kept apart, as the MFIA's internal calibration is, and as REW's reference step and Red Pitaya's Bode
thru calibration correct the channels' frequency responses [R13; RP5]. It is the step that removes the inputs'
ac-coupling corners from the phase at low frequencies; Section 6 shows that it is not optional.

**The fixture compensation.** On top of the channel match the app offers, after Zurich Instruments' list [Z2, Table 5]:
open and short (Eq. 8) when no load is at hand; open, short and load (Eq. 7) as the default; and later three loads
(LLL), the same bilinear map fitted to three known impedances, for when the open or the short is too noisy. The short
and the open are the fixture's own leads shorted and left open at the device's terminals; the load is a resistor of known
value, ideally near $R$ and near the impedances to be measured, whose value sets the scale of every result (a 0.1 %
resistor gives 0.1 % at best), and which the app describes as $R$ in parallel with $C$, as the MFIA does [Z2, Table 5].
The standards are measured on the sweep's frequency grid or a denser one and interpolated in $\log f$, linearly or by
PCHIP, real and imaginary parts separately; a measurement outside the calibrated range is flagged.

**Checks and storage.** After the load is measured, the app compares its corrected value with the stated one and
refuses a compensation that misses by more than a limit (Zurich Instruments' Validation, LIMP's and REW's refusal above
3 and 2 dB [A8, p. 27; R13]). A channel match and a compensation are stored with the interface, inputs, output, sample
rate, fixture order, reference resistor, standards, frequency grid and time; the app warns when any differs from the
present settings, as REW asks for a new calibration when the leads or the sample rate change [R13]. The interface's gain
knobs cannot be read by the program, so the warning names them as a thing to keep.

## 6. The error budget, and the choice of $R$ and of the order

The budget decides the fixture, the order and the reference resistor: which impedances one $R$ can measure, and when
noise, a drift after the calibration or the inputs' loading sets the limit. Figure 6 draws the first two for a real
$Z = x R$.

**Noise.** Let $\sigma$ be the rms noise of each input over the measurement's equivalent noise bandwidth $B$, the same on
both inputs and independent, and $\rho = \sigma/|U_1|$. For the reference first, differentiating Eq. (1),
$\delta Z = R\,(U_1 n_2 - U_2 n_1)/(U_1 - U_2)^2$ for noise $n_1$, $n_2$ on the two inputs, and with
$U_2 = U_1 Z/(R+Z)$ and $U_1 - U_2 = U_1 R/(R+Z)$:

$$
\frac{\sigma_Z}{|Z|} = \rho\,\sqrt{1 + \Big(\frac{x}{1+x}\Big)^2}\;\frac{(1+x)^2}{x} . \tag{10}
$$

For the device first, Eq. (2) gives the same expression $\sigma\sqrt{|U_1|^2 + |U_2|^2}/(|U_2|\,|U_1 - U_2|)$, now with
$U_2 = U_1 R/(R+Z)$:

$$
\frac{\sigma_Z}{|Z|} = \rho\,\sqrt{1 + \Big(\frac{1}{1+x}\Big)^2}\;\frac{(1+x)^2}{x} . \tag{11}
$$

For the balanced fixture, $\delta Z/Z = n_1/V_Z - n_2/V_R$ from Eq. (3), and with $V_Z = E Z/(R+Z)$, $V_R = E R/(R+Z)$
for a source voltage $E$ and $\rho = \sigma/|E|$:

$$
\frac{\sigma_Z}{|Z|} = \rho\,(1+x)\,\frac{\sqrt{1 + x^2}}{x} . \tag{12}
$$

All three are smallest near $x = 1$ and grow as $1/x$ below and as $x$ above, the U-shape that Keysight's error model
describes for every voltage-current method [K1, pp. 139–140].

**The noise of the stepped sine.** The stepped sine averages four Hann windows of a quarter of the dwell $T_d$ each. One
Hann window of length $T_w$ has an equivalent noise bandwidth of $1.5/T_w$, and averaging four independent windows
divides the noise power by four, so

$$
B = \frac{1}{4}\cdot\frac{1.5}{T_d/4} = \frac{1.5}{T_d} = \frac{1.5}{0.24\ \mathrm{s}} = 6.25\ \mathrm{Hz} \tag{13}
$$

for the default dwell of 240 ms (`frontend/web/fra.html`). The Scarlett 2i2's line input takes +22 dBu at its lowest
gain [S1, p. 43], $V_\mathrm{FS} = 22 - 2.22 = 19.78$ dBV, and a loopback measured its noise 110.4 dB below full scale,
unweighted, from 20 Hz to 20 kHz [S2]. Over that band of 19 980 Hz the density is

$$
e_n = 19.78 - 110.4 - 10\log_{10}19\,980 = -133.6\ \mathrm{dBV/\sqrt{Hz}} = 208\ \mathrm{nV/\sqrt{Hz}} , \tag{14}
$$

so with a drive of $|U_1| = 1$ V rms

$$
\rho = \frac{208\ \mathrm{nV/\sqrt{Hz}} \times \sqrt{6.25\ \mathrm{Hz}}}{1\ \mathrm{V}} = 5.2 \times 10^{-7} . \tag{15}
$$

Eqs. (10) and (11) then give $2.3 \times 10^{-6}$ at $x = 1$, $5.3 \times 10^{-5}$ and $7.5 \times 10^{-5}$ at
$x = 0.01$, and $7.5 \times 10^{-5}$ and $5.3 \times 10^{-5}$ at $x = 100$; Eq. (12) gives $1.5 \times 10^{-6}$,
$5.3 \times 10^{-5}$ and $5.3 \times 10^{-5}$. Noise is far below the other terms over four decades of $|Z|/R$.

**A drift of the gain ratio after the calibration.** If the gain ratio of the two inputs changes by a fraction $\delta$
after the channel match, $H$ is off by the factor $1 + \delta$. For the reference first, Eq. (1) gives
$\delta Z/Z = \delta/(1 - H)$, and with $1 - H = R/(R+Z)$:

$$
\frac{\delta Z}{Z} = \frac{R + Z}{R}\;\delta ; \tag{16}
$$

for the device first, Eq. (2) gives $\delta Z = -R\,\delta/H$, and with $H = R/(R+Z)$:

$$
\frac{\delta Z}{Z} = -\,\frac{R + Z}{Z}\;\delta ; \tag{17}
$$

and for the balanced fixture $\delta Z/Z = \delta$. The reference first amplifies the drift as $|Z|/R$ above $x = 1$,
the device first as $R/|Z|$ below it, so choosing the reference first for $|Z| < R$ and the device first for $|Z| > R$
keeps the amplification below 2 at every $x$. The Scarlett's two channels share one converter, the CS5381, whose full
scale follows its analog supply and drifts by ±100 ppm/°C typical [IF3, p. 6]; that drift is common to both channels and
cancels in the ratio, and what remains is the drift of the two analog gain stages, which nobody has measured on this
interface. Figure 6 draws $\delta = 10^{-4}$ as a case.

**Before any calibration.** The converter's two channels differ by 0.1 dB typical [IF3, p. 6], a ratio error of
$10^{0.1/20} - 1 = 1.2$ %. By Eqs. (16) and (17) that is 13 % at $|Z| = 10\,R$ with the reference first and 13 % at
$|Z| = R/10$ with the device first, and in phase it is what LIMP warns turns a capacitor into an inductor [A8, p. 45].
The channel match is not optional.

**The inputs' own impedance.** For the reference first, the channel match and the open remove the loading of the device
by input 2, but if $Z_\mathrm{in}$ changes by a fraction $\epsilon$ afterwards, then from $Z_p = Z\,Z_\mathrm{in}/(Z +
Z_\mathrm{in})$

$$
\frac{\delta Z}{Z} = -\,\frac{Z}{Z_\mathrm{in}}\;\epsilon ; \tag{18}
$$

with the line input's 60 kΩ [S1, p. 43] a device of 60 kΩ carries the whole change of $Z_\mathrm{in}$, and the
instrument input's 1 MΩ moves that limit up by a factor of 17. For the device first, input 2 loads only $R$, which
becomes $R_\mathrm{eff} = R\,Z_\mathrm{in}/(R + Z_\mathrm{in})$, and

$$
\frac{\delta Z}{Z} = \frac{R}{R + Z_\mathrm{in}}\;\epsilon , \tag{19}
$$

independent of $|Z|$ and small while $R \ll Z_\mathrm{in}$. This is the second reason for the device-first order at high
impedance. How much $Z_\mathrm{in}$ changes with temperature or gain is not known; it is a condition to measure.

**Crosstalk.** Crosstalk from input 1 into input 2 of amplitude ratio $k$ adds $k$ to $H$; by Eqs. (1) and (2),
$|\delta Z/Z| = k/|H(1 - H)|$ in either order, that is

$$
\Big|\frac{\delta Z}{Z}\Big| = k\,\frac{(1 + x)^2}{x} , \tag{20}
$$

which grows as $k/x$ at low and as $k\,x$ at high impedance. The loopback measured $-95.2$ dB of crosstalk at 48 kHz
[S2], $k = 10^{-95.2/20} = 1.7 \times 10^{-5}$, so 0.17 % at $x = 0.01$ or $x = 100$. The compensation removes a
stable crosstalk entirely ($\beta$ in Eq. 6).

![Figure 6](figures/impedance_error.png)

*Figure 6. Relative error of $|Z|$ against $|Z|/R$: the noise of Eqs. (10) and (11) with the inputs of Eq. (15), and a
drift of the gain ratio of $10^{-4}$ after the calibration by Eqs. (16) and (17) and for the balanced inputs, a case,
since the drift is not measured. Drawing: `scripts_archive/fig_impedance.py`.*

**Choosing $R$.** Noise and drift are both smallest near $|Z| \approx R$, so the reference resistor should sit near the
middle of the impedances to be measured, in decades: 10 Ω, 100 Ω, 1 kΩ and 10 kΩ, all well below the inputs' 60 kΩ,
cover loudspeakers, coils, capacitors and sensors, and with the device first a 10 kΩ resistor reaches devices of
megaohms. The page suggests a decade and an order from the last sweep's $|Z|$ and flags points far from $R$, as Red
Pitaya steps its shunt to keep $|V_2/V_1|$ between 0.15 and 0.85 [RP2, lines 283–295], LIMP states a range of $R/100$ to
$100\,R$ [A8, p. 29] and WaveForms warns beyond a ratio of 25 [W1].

**The drive.** The output must drive $R + Z$: the Scarlett's line outputs have 100 Ω of output impedance and its
headphone output 50 Ω, delivering at most 2.5 dBu (1.03 V rms) into 33 Ω [S1, p. 43], and both carry the same signal
[S1, p. 44]. The output impedance does not matter, since $U_1$ is measured after it, but the current does: 1 V across
10 Ω plus a loudspeaker is 0.1 A, beyond the headphone output, so the lowest decade needs an amplifier, while REW's
100 Ω on a headphone output suits loudspeakers [R13]. The device must also stay linear at the drive level, which for a
loudspeaker REW puts at 100 to 200 mV [R13].

## 7. What the app shows

**Quantities.** From $Z = R_s + jX_s$ and $Y = 1/Z = G_p + jB_p$ at $\omega = 2\pi f$, with Keysight's definitions
[K1, Table 1-2, p. 16]:

$$
C_s = -\frac{1}{\omega X_s}, \quad L_s = \frac{X_s}{\omega}, \quad C_p = \frac{B_p}{\omega}, \quad
L_p = -\frac{1}{\omega B_p}, \quad R_p = \frac{1}{G_p}, \quad Q = \frac{|X_s|}{R_s} = \frac{1}{D} . \tag{21}
$$

$Q$ and $D$ are shown as positive magnitudes, as Keysight defines them [K1, Fig. 1-4, p. 7], not signed as Red Pitaya's
code computes them [RP2, lines 363–383]. The series and parallel values are related by $C_s = C_p(1 + D^2)$ and
$L_s = L_p/(1 + D^2)$ [K1, Table 1-3, p. 17], so the choice of model matters only for lossy parts.

**The model.** The user chooses the representation, as on the MFIA [Z2, Table 3]: $|Z|$ and phase; $R_s$ and $X_s$; $C$
or $L$ with $D$ or $Q$, series or parallel; $G_p$ and $B_p$. The page suggests series below 1 kΩ and parallel above
100 kΩ [K1, Fig. 1-15, p. 15], and says when $D < 0.03$ that the two hardly differ [K1, p. 18].

**Plots and readouts.** A sweep shows $|Z|$ and phase against frequency on logarithmic axes, the chosen
representation's two values as a second view, and the complex plane (Nyquist) as a third; the cursor reads every
quantity of Eq. (21) at a frequency. The spot mode shows the quantities as live numbers with their spread over the
statistics window, as the lock-in page does, and a strip chart of one of them. As Zurich Instruments states, the
accuracy applies to $|Z|$; a component value inherits it only where it is the dominant part [Z3, Table 2, note].

**Flags.** Each point carries flags, shown as marks on the plots and in the readout and exported as a bit field, after
the MFIA's confidence indicators [Z2, Tables 2 and 3]:

- **Ratio:** $|Z|/R$ outside a window around 1, or the other order would be better (Section 6).
- **Level:** an input near its noise or clipped (the MFIA's under- and overflow).
- **Coherence:** $\gamma^2$ below a limit (a nonlinear device, or interference such as a loudspeaker picking up sound,
  which REW names as the main source of noise [R13]).
- **Suppression:** the secondary value unreliable because $D$ or $Q$ is large, as the MFIA's error amplification
  ratio.
- **Strong compensation:** the corrected $Z$ far from the raw $Z_m$.
- **Near a standard:** $|Z|$ near the open's or the short's reading, where Eq. (7) divides by a small difference.
- **Band edge:** a frequency within a few times the inputs' high-pass corner, or near the anti-alias roll-off.
- **Calibration:** a frequency outside the calibrated range, or settings that differ from the calibration's.
- **Negative $Q$ or $D$:** a result the chosen model cannot represent.

Where each limit sits is a software setting for the owner to choose (Section 10).

## 8. The software

Figure 7 shows how the pieces connect. The engine needs no new measurement for a first version; the gateway gains a
module and the pages a view.

![Figure 7](figures/impedance_software.png)

*Figure 7. The app: the stepped sine or the lock-in (or later a broadband response) gives the ratio of the two inputs;
the gateway turns it into the raw impedance by the fixture's formula, corrects it with the stored channel match and
standards, derives the representations and sends them to the page and the files.*

**Three ways to measure.**

1. **A sweep** with the two-channel stepped sine: the most accurate, one frequency at a time with its own dwell, as
   LIMP prefers [A7, §2.2, p. 4] and the MFIA's sweeper does with its impedance preset [Z6]. Command 70 with input 1 as
   the reference and normalization off; the gateway reads $H_1$ and $\gamma^2$ per step from the `fra` slot and
   converts each point. The stepped sine already averages the complex cross-spectrum, not derived values (Red Pitaya's
   analyser averages $|Z|$, $C_p$ and the others separately [RP6, lines 508–526], which biases them in noise).
2. **A spot frequency** with the lock-in: a tone on the fixture's output and two demodulators with a ratio (Section 2),
   so the engine outputs $Z/R$ continuously. This is the LCR-meter mode, for watching a component as it is adjusted,
   heated or bent.
3. **A broadband response** with a sweep or periodic noise and input 1 as the reference (command 73): fast, as REW
   measures loudspeakers, but with less signal per frequency and the device's nonlinearity spread over the band. Later.

**Gateway.** A module `scm_client/impedance.py` of plain functions that the checks can call without the engine: Eqs. (1)
to (4), the channel match (Eq. 9), the corrections (Eqs. 7 and 8), the interpolation of the standards, the
representations (Eq. 21), the flags, and the ZMA and CSV writers. The gateway keeps the fixture settings, the channel
matches and the compensations in the data folder with their settings and age, and sends an `impedance` message per
result and an `impedance` row in the state.

**Page.** Either a mode of the FRA page or a page of its own that reuses the FRA page's plots (Section 10): a fixture
panel (order, $R$, inputs, output, drive level), a calibration panel with the channel match and a button per standard,
each with its age and status, a sweep panel and a spot panel, the plots and the readout of Section 7. Descriptions sit
behind information icons, as on the other pages (`interfaces.md`, Section 9.3).

**Engine, later.** Nothing for the first version. Possible additions: a stepped sine whose dwell grows until the
coherence or the spread reaches a target, as the MFIA's sweeper settles and averages by rules [Z6]; a stepped sine with
an integer number of periods and a rectangular window on the generated frequency, which removes the window's leakage;
an impedance result kind, if the page should receive $Z$ without the gateway's conversion.

## 9. Order of work

*Table 2. The steps, each with the condition that ends it.*

| Step | Content | Builds on | Done when |
|---|---|---|---|
| I1. Formulas | `impedance.py`: Eqs. (1) to (4), (7) to (9) and (21), the interpolation and the flags; offline checks | nothing | Synthetic ratios from known networks, with a gain and phase mismatch, the inputs' impedance, lead impedance and crosstalk added, give the networks back to $10^{-9}$ after the correction, in both orders |
| I2. Sweep | The gateway converts the two-channel stepped sine; the page shows $\lvert Z\rvert$, phase, the representations and the flags | I1; command 70 | A 1 % resistor and a 1 % film capacitor read within their tolerance from 20 Hz to 20 kHz, in both orders |
| I3. Calibration | The channel match, open, short and load stored with their settings; the corrections applied; the validation and the warnings | I2 | The same parts read within 0.1 % of a calibrated meter's value after the correction, and the warnings appear when the sample rate, the order or $R$ changes |
| I4. Spot | The lock-in mode with live readouts and statistics | I1, I3; the lock-in's ratio | The spot reading agrees with the sweep at the same frequency within the sweep's spread |
| I5. Files | ZMA and CSV export with the flags, snapshots | I2 | An exported curve opens in REW and in LIMP with the same values |
| I6. Loudspeakers | Thiele–Small parameters from the impedance, as LIMP and REW offer | I2, I3 | The parameters of a driver agree with REW's from the same curve |
| I7. Broadband and options | The broadband mode; the balanced fixture; the current-to-voltage board; three-load compensation | I3 | Each agrees with the stepped sweep on the same parts |

The drift of the two inputs' gain ratio (Eqs. 16 and 17) and of their impedance (Eqs. 18 and 19) is measured in step I3
by repeating the channel match and the load over hours; it sets how often the calibration must be repeated, and
replaces the case of Figure 6 by a measured value.

## 10. Decisions for the owner

1. **Fixtures.** Whether the first version offers the series pair in both orders only, or also the balanced fixture of
   Section 4.2, and whether the current-to-voltage board of Section 4.3 is wanted at all.
2. **Reference resistors.** Which decades to support and suggest, and whether the page asks for a measured value of
   $R$ or takes a nominal one (the load standard corrects a nominal $R$, but only if the load itself is known).
3. **Page.** A mode of the FRA page, or a page of its own reusing the FRA page's plots.
4. **Flag limits.** Each flag of Section 7 needs a limit, a software setting with these consequences:
   - **Ratio window:** a narrow window of $|Z|/R$ (0.18 to 5.7, as Red Pitaya's) flags points whose error Figure 6 shows
     still small; a wide one (0.01 to 100, as LIMP's) lets points dominated by drift pass unflagged.
   - **Coherence:** a strict limit (0.99) flags points near the noise of a loudspeaker in a noisy room; a loose one
     (0.9) passes them.
   - **Suppression, correction size and distance to the standards:** the same trade, between flagging usable points and
     passing doubtful ones.
5. **Thiele–Small parameters** in the first version or later.

## References

- [A7] ARTA, LIMP user manual (local copy `../sources/arta/LIMP-user-manual.pdf`): §2.1, p. 4, Fig. 2.1 (circuit and
  $Z = R/(U_1/U_2 - 1)$); §2.2, p. 4 (stepped sine preferred); §4.7, pp. 27–28, Fig. 4.22 (the circuit with the inputs'
  impedance and the gain ratio, and the open calibration).
- [A8] ARTA, LIMP user manual, version 1.9.8, December 2024 (local copy
  `../sources/impedance/arta/LIMP-user-manual_v1.9.8.pdf`): p. 27 (calibration refused above 3 dB of channel
  difference); p. 29 (range $R/100$ to $100\,R$); p. 45 (0.1 dB of mismatch can make a capacitor read as an inductor).
  https://www.artalabs.hr/download/LIMP-user-manual.pdf
- [R13] REW help, "Impedance Measurement" (local copy `../sources/rew/betahelp/impedancemeasurement.html`).
  https://www.roomeqwizard.com/betahelp/help/html/impedancemeasurement.html
- [Q2] QuantAsylum, QA40x wiki, "Speaker Impedance Testing" (local copy
  `../sources/parity/qa40x/wiki_clone/wiki/Speaker-Impedance-Testing.md`).
  https://github.com/QuantAsylum/QA40x/wiki/Speaker-Impedance-Testing
- [Z1] Zurich Instruments, MFIA User Manual, "Signal Processing Basics": "Impedance and its Measurement" (Figs. 1–2),
  "Test Fixtures and Compensation" (Fig. 3), "Which Compensation Method?" (Table 1) (local copy
  `../sources/impedance/zi/mfia_signal_processing_basics.html`).
  https://docs.zhinst.com/mfia_user_manual/signal_processing_basics.html
- [Z2] Zurich Instruments, MFIA User Manual, "Impedance Analyzer Tab": Tables 2–5 (confidence indicators, settings,
  compensation) (local copy `../sources/impedance/zi/mfia_impedance_analyzer_tab.html`).
  https://docs.zhinst.com/mfia_user_manual/functional_description/impedance_analyzer.html
- [Z3] Zurich Instruments, MFIA User Manual, "Specifications": Table 2 (impedance analyser), Table 10 (current input
  ranges) (local copy `../sources/impedance/zi/mfia_specifications.html`).
  https://docs.zhinst.com/mfia_user_manual/specifications.html
- [Z4] Zurich Instruments, MFIA User Manual, "Functional Overview", first paragraph (local copy
  `../sources/impedance/zi/mfia_functional_overview.html`).
  https://docs.zhinst.com/mfia_user_manual/functional_overview.html
- [Z5] Zurich Instruments, MFIA User Manual, tutorial "Simple Impedance Measurement", Note (the accuracy applies to the
  total impedance; 30 min warm-up and 300 mV test signal).
  https://docs.zhinst.com/mfia_user_manual/tutorials/tutorial_simple_impedance.html
- [Z6] Zurich Instruments, blog, "Understanding the sweep duration in the LabOne Sweeper Module" (the impedance
  preset's settling and averaging).
  https://www.zhinst.com/en/blogs/understanding-the-sweep-duration-in-the-labone-sweeper-module
- [RP1] Red Pitaya documentation, "Impedance analyzer" (the shunt connection figure; local copy
  `../sources/impedance/redpitaya/IA_shunt_connection.png`).
  https://redpitaya.readthedocs.io/en/latest/appsFeatures/applications/impedance/impedance.html
- [RP2] Red Pitaya, `rp-api/api-app/lcr_meter/src/lcr_meter.cpp` at commit 0e46d64 (local copy
  `../sources/impedance/redpitaya/rp-api_api-app_lcr_meter_src_lcr_meter_0e46d64.cpp`): lines 209–210 (empty
  calibration branch), 283–295 (shunt selection), 354–357 (open/short correction), 363–383 (derived quantities),
  483–513 (the impedance from the two channels).
  https://github.com/RedPitaya/RedPitaya/blob/0e46d64396a57752bf97315789d6cc6c9fbddad8/rp-api/api-app/lcr_meter/src/lcr_meter.cpp
- [RP3] Red Pitaya, `Test/lcr/lcr.c` at tag v0.98, lines 978–980 (open/short/load correction) (local copy
  `../sources/impedance/redpitaya/old_lcr_v098.c`).
- [RP4] Red Pitaya documentation, "LCR meter" (basic accuracy by board).
  https://redpitaya.readthedocs.io/en/latest/appsFeatures/applications/lcr_meter/lcr_meter.html
- [RP5] Red Pitaya documentation, "Bode analyzer" (calibration with input and output connected) and
  `rp-api/api-app/src/bodeApp.cpp`, lines 479–546 (local copy `../sources/impedance/redpitaya/rp-api_api-app_src_bodeApp.cpp`).
  https://redpitaya.readthedocs.io/en/latest/appsFeatures/applications/bode/bode.html
- [RP6] Red Pitaya, `apps-tools/impedance_analyzer/src/main.cpp`, lines 508–526 (averaging of derived values) (local
  copy `../sources/impedance/redpitaya/apps-tools_impedance_analyzer_src_main.cpp`).
- [K1] Keysight Technologies, Impedance Measurement Handbook, 5950-3000, 10 July 2020 (local copy
  `../sources/impedance/keysight/5950-3000_impedance_measurement_handbook.pdf`): p. 7 (Fig. 1-4), p. 15 (Fig. 1-15),
  pp. 16–18 (Tables 1-2 and 1-3), pp. 24–27 (Figs. 2-3 and 2-6), p. 35 (§2.4.3), p. 74 (Fig. 4-4), pp. 139–140
  (App. A.2), pp. 147–148 (App. B and C, Eqs. 9 and 14). Read from the Internet Archive capture
  http://web.archive.org/web/20250726152404id_/https://www.keysight.com/us/en/assets/7018-06840/application-notes/5950-3000.pdf
- [W1] Digilent, WaveForms reference manual 3.24.4, "Impedance" (circuit order, probe resistance and capacitance, the
  ratio warning, compensation), read from the Internet Archive capture of 24 December 2025.
- [AD1] Analog Devices, AD5933 data sheet, Rev. F, pp. 17–20 (gain factor and system phase) (local copy
  `../sources/impedance/analog/AD5933_revF.pdf`).
- [S1] Focusrite, Scarlett 2i2 4th Gen User Guide, version 4.0, 13 June 2024 (local copy
  `../sources/interfaces/scarlett_2i2_4th_gen_user_guide_v4-pdf-en.pdf`): Specifications, p. 43 (input impedances,
  output impedances and levels); p. 44 (the line and headphone outputs share one feed).
- [S2] AV Watch (K. Fujimoto), the Scarlett 2i2 4th Gen measured with RightMark Audio Analyzer 6.4.5 Pro in an
  external loopback from line output to line input, 24 March 2025: crosstalk at 48 kHz and the noise level at 192 kHz.
  https://av.watch.impress.co.jp/docs/series/dal/1672230.html
- [IF3] Cirrus Logic, CS5381 data sheet DS563F3 (Oct 2021), p. 6, Analog Characteristics (interchannel gain mismatch
  0.1 dB, gain drift ±100 ppm/°C, full scale 1.13 $V_A$, CMRR 100 dB, all typical) (local copy
  `../sources/interfaces/CS5381_F3.pdf`). https://statics.cirrus.com/pubs/proDatasheet/CS5381_F3.pdf
