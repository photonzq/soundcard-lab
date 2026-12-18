# An impedance analyser built on the frequency response: a plan

The program can already measure a two-channel frequency response and run a lock-in with ratios. An impedance analyser
needs little more than that: a known resistor in series with the device, the ratio of two input voltages, and a
correction that removes the fixture and the interface from the result. This note plans that app as an extension of the
frequency-response measurement (`interfaces.md`, Section 13) and of the lock-in (Section 16), on a page of its own.
Section 3 reviews how Zurich Instruments' MFIA, Red Pitaya, Keysight's measurement handbook and the sound-card programs
that already measure impedance go about it. Section 4 compares the fixtures, and Section 5 works out the two that the
first version offers, a series mode for low impedances and a shunt mode for high ones: the circuit with its imperfect
inputs and leads, and which calibration step solves for which parameter. The sections after it give the error budget,
the results, the software and an order of work. Steps I1 to I5 of the order of work are built (Section 9.1); the decisions still open are in Section 10.

## 1. The measurement in two equations

The app measures the complex impedance $Z(f)$ of a two-terminal device, from a few hertz to below half the sample
rate, by driving it from an output through a reference resistor $R$ in series and reading two voltages to ground as
complex amplitudes at the test frequency: $U_1$ at the output and $U_2$ across whichever of the two parts is connected to
ground (Figure 1). The ratio

$$
H = \frac{U_2}{U_1}
$$

is what the program already measures: the frequency response of input 2 against input 1 as the reference ($H_1$ of the
two-channel stepped sine), or the ratio of two lock-in demodulators on the same tone. In the series mode the reference
resistor comes first and the device goes to ground (Figure 1 a); the current is $(U_1 - U_2)/R$ and

$$
Z = R\,\frac{H}{1 - H} . \tag{1}
$$

In the shunt mode the device comes first and the resistor goes to ground as a shunt (Figure 1 b); the current is
$U_2/R$ and

$$
Z = R\,\frac{1 - H}{H} . \tag{2}
$$

$Z$ is in ohms when $R$ is; $U_1$ and $U_2$ may be in volts or in full-scale units, since only their ratio enters. LIMP
and REW use the series mode, LIMP writing $Z = R/(U_1/U_2 - 1)$ [A7, §2.1, p. 4] and REW
$Z = R_\mathrm{sense}\,V_\mathrm{right}/(V_\mathrm{left} - V_\mathrm{right})$ [R13]; Red Pitaya uses the shunt mode
[RP1; RP2, lines 483–513]. Section 6 shows why the series mode suits impedances below $R$ and the shunt mode those
above it.

**A worked case.** A loudspeaker of nominal 8 Ω behind $R = 100$ Ω (series mode), measured at 1 kHz with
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
  (`engine/src/lockin.cpp`). In the series mode, a demodulator on input 2 with ratio to a demodulator on input 1 minus
  input 2 outputs $U_2/(U_1 - U_2) = Z/R$ directly; in the shunt mode, a demodulator on input 1 minus input 2 with ratio
  to one on input 2 does the same. The engine also gives their mean and standard deviation over the statistics window.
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
p. 74] and the open/short/load correction [K1, App. C, Eq. (14), p. 148], which is Eq. (6) below. It suggests the
series model below 1 kΩ and the parallel model above 100 kΩ [K1, Fig. 1-15, p. 15], and notes that for $D < 0.03$ the
series and parallel capacitances differ by less than 0.1 % [K1, p. 18].

**The sound-card programs and two low-cost instruments.** LIMP and REW are the closest relatives; Section 5.1 collects
what they teach about the fixture and its calibration. The QA40x software measures across a small sense resistor and
warns of the "zero-current floor" set by its current amplifier's common-mode rejection [Q2]. Digilent's WaveForms lets
the user choose the order of the device and the resistor, enter the probes' resistance and capacitance, and warns when
the ratio of $|Z|$ to $R$ passes 25 [W1]. The AD5933 calibrates with one known resistor as a gain factor and a system
phase [AD1, pp. 17–20].

**What this plan takes from them.** Two layers of calibration (a channel match, then a fixture compensation of open,
short and load); the correction of Eq. (6); a frequency grid for the compensation with interpolation; validation of the
load and a warning for a strong correction; both orders of device and resistor; a ratio window that suggests another
resistor; representations chosen by the user with the Keysight guide as a suggestion; flags per point; accuracy stated
for $|Z|$. What does not transfer: dc bias and dc resistance (the interface's inputs and outputs are ac-coupled),
switched current ranges and four-terminal sensing (a sound card has two inputs with a common ground), and Red Pitaya's
acquisition details.

## 4. The fixtures

The fixture decides which voltages the inputs read and therefore how errors enter. Figure 1 draws the four that suit a
sound card. The series pair of Section 4.1 is what the first version offers, as the series mode and the shunt mode;
the others are options or rejected.

![Figure 1](figures/impedance_fixtures.png)

*Figure 1. The fixtures: (a) the reference resistor $R$ first and the device $Z$ to ground (the series mode); (b) the
device first and $R$ to ground (the shunt mode); in both, input 1 reads $U_1$ at the output and input 2 reads $U_2$
across the part at ground; (c) the device on the high side and $R$ to ground, each read by a balanced input; (d) the
device into the virtual ground of a current-to-voltage converter with feedback resistor $R_f$. The source is an output
of the interface. Drawing: `scripts_archive/fig_impedance.py`.*

### 4.1 A series pair in either order: the series and the shunt mode (chosen)

This fixture works with any interface that has two inputs, balanced or not, and needs only a resistor, leads and a way
to swap the two parts. The series mode is what LIMP and REW use [A7, Fig. 2.1; R13], the shunt mode what Red Pitaya uses
[RP1], and WaveForms offers both [W1]. Figure 2 gives its flow.

![Figure 2](figures/impedance_series_ref.png)

*Figure 2. The series pair: the output drives $R$ and the device in series, in either order; input 1 reads $U_1$ at the
output and input 2 reads $U_2$ across the part at ground; the engine gives the ratio and the gateway the corrected
impedance by Eq. (1) or (2).*

The two modes differ in what input 2 loads and in where an error left after the calibration is amplified (Sections 5.5
and 6). In the series mode input 2 sits across the device, so its impedance loads the device and matters for large
$|Z|$, and the subtraction in Eq. (1) amplifies a drift of the gain ratio when $|Z| \gg R$. In the shunt mode input 2
sits across $R$, so its impedance only changes $R$ and never touches the device, and Eq. (2) amplifies a drift when
$|Z| \ll R$. So the series mode suits $|Z| < R$ and the shunt mode $|Z| > R$; the page suggests the mode from the last
sweep and records it with the result.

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

## 5. The series and the shunt mode in detail, and their calibration

The two modes share the parts and the steps of the calibration but not what each step tells. This section draws both
with every imperfection the calibration must remove, takes from LIMP and REW what they learned about such fixtures,
and works out, for each step, what is connected, what it measures and which parameter it solves for.

### 5.1 What LIMP and REW teach about the fixture

Both programs measure loudspeakers with a sound card and a series resistor, and their manuals record practice that
this plan adopts:

- **The drive.** LIMP drives the fixture from the headphone output with $R = 47$ Ω, or from a power amplifier with
  27 Ω [A8, Figs. 3.1–3.2, p. 9], and gives the resistor by output: 10 to 27 Ω with a power amplifier, 40 to 100 Ω with a
  headphone output, and more than 600 Ω with a line output, because of its limited current [A8, p. 7]. REW gives 100 Ω
  for a headphone output, about 1 kΩ for a line output, and 33 Ω or less with a power amplifier [R13].
- **Protecting the inputs.** With a power amplifier both programs put a divider before each input: LIMP's probe of
  8.2 kΩ and 910 Ω with two 4.1 V Zener diodes attenuates by 20.7 dB into a 10 kΩ input [A8, Fig. 3.3, p. 9], and REW
  asks for about 20 dB of attenuation with back-to-back Zeners clamping below 5 V [R13]. A probe changes the input's
  gain and impedance, so it belongs inside the calibration: the channel match and the standards are measured with the
  probes in place.
- **The level.** LIMP cites the AES's 0.1 to 0.2 V for loudspeakers and finds lower drives better, since a large one
  drives the speaker into its nonlinear range [A8, p. 7]; REW gives 100 to 200 mV at the terminals [R13].
- **Matched channels.** REW asks for the input gains to match within 1 dB and abandons an open calibration above 2 dB of
  difference [R13]; LIMP calibrates when the channels differ by more than 0.2 dB and rejects a calibration above 3 dB,
  "because some soundcards change input impedance if gain changes" [A8, pp. 26–27].
- **The inputs' impedance.** LIMP's analysis shows that the measurement gives $Z \parallel Z_\mathrm{in}$, not $Z$, and
  asks the user to enter $R \parallel R_\mathrm{in}$ instead of $R$ for an accuracy better than 1 % [A8, pp. 27–29,
  Fig. 4.22]; REW asks for the input resistance as RINPUT until its reference calibration replaces it [R13].
- **The leads.** LIMP subtracts a cable resistance and inductance entered by hand [A8, §4.7.2, p. 29]; REW's short
  calibration measures the leads' series impedance, which "particularly improves high frequency accuracy" [R13].
- **The resistor.** REW asks for a non-inductive resistor with a low temperature coefficient, rated to survive a short at
  the drive level, whose value is known to 0.1 % or better [R13].
- **Repeating the calibration** when the leads, the sample rate or the sequence length change [A8, p. 27; R13].
- **Swapped inputs.** REW notes that inputs connected the wrong way round show the impedance about $R$ too high, with the
  phase shifted by about 180° [R13]; Section 5.6 shows how the calibration catches it.
- **The method.** LIMP prefers the stepped sine, which it puts 36 dB above a 1/48-octave multitone in signal-to-noise
  ratio for the same peak level [A8, p. 5], and names the loudspeaker acting as a microphone as the main noise [A8,
  p. 7]; REW recommends sweeps of 10 s or more for the same reason [R13].

### 5.2 The inputs are not ideal

The inputs of an audio interface are not the megaohm inputs of an instrument, and they differ by type. The Scarlett 2i2's
user guide gives 3 kΩ for the microphone input, 60 kΩ for the line input and 1 MΩ for the instrument input
[S1, p. 43]. Their impedance is also not a plain resistance: the cable to the fixture adds its capacitance, the
ac-coupling capacitor in each input adds a reactance at low frequencies, and LIMP warns that some interfaces change the
input impedance with the gain [A8, p. 27]. Three consequences follow.

- **Input 1's impedance does not matter.** Input 1 reads $U_1$ where it is connected, so the current it draws only
  loads the output, whose voltage is measured anyway.
- **Input 2's impedance is part of the circuit.** In the series mode it is in parallel with the device, so the
  measurement first gives $Z \parallel Z_\mathrm{in2}$; in the shunt mode it is in parallel with $R$, so the effective
  reference is $R \parallel Z_\mathrm{in2}$. The model of Section 5.4 keeps $Y_\mathrm{in2} = 1/Z_\mathrm{in2}$ as a
  complex admittance at each frequency, and the calibration measures it; nothing assumes it large or real.
- **Its size decides how well the result survives a change after the calibration.** Section 6 derives the error that
  a fractional change $\epsilon$ of $Z_\mathrm{in2}$ leaves: $|Z|/|Z_\mathrm{in2}|$ times $\epsilon$ in the series mode,
  $R/|R + Z_\mathrm{in2}|$ times $\epsilon$ in the shunt mode (Eqs. 24 and 25). With the microphone input's 3 kΩ, a
  device of 3 kΩ in the series mode carries the whole change; with the instrument input's 1 MΩ, a device of 1 MΩ does.

So the page asks for input 2 on the instrument input where the interface has one, and on the line input otherwise, and
says so when input 2 is a microphone input. A microphone input has two more problems: phantom power must be off, since
48 V on the fixture would reach the device and the resistor [S1, p. 44, the 48V switch], and it takes at most 16 dBu at
its lowest gain against the line input's 22 dBu [S1, p. 43]. The thru step of Section 5.4 is made with the input types and
gains of the measurement, and the calibration is stored with them.

### 5.3 The fixture as built

Figure 6 draws both modes with the elements the calibration solves for, in grey. The rules for building the fixture
follow from them.

![Figure 6](figures/impedance_modes.png)

*Figure 6. (a) The series mode, for low impedances, and (b) the shunt mode, for high impedances, with the parasitic
elements in grey: the output's resistance $R_\mathrm{out}$, input 2's impedance $Z_\mathrm{in2}$ with its cable, the
stray capacitance $C_p$ across the device's clips (dashed), and the lead impedance $Z_L$ in series with the device. In
(a) $Z_L$ is the return lead from the low clip to the ground point; in (b) it is whatever lies between the low clip and
input 2's sense point. Input 1's impedance is left out: it loads only the output. Drawing:
`scripts_archive/fig_impedance.py`.*

- **Sense at the clips.** Each input's probe connects at the device's clip, not at the resistor or the output, so that
  the leads carrying the current between those points add nothing that the probes see. In the series mode input 2 sits
  on the high clip, and only the return lead from the low clip to the ground point stays in series with the device
  ($Z_L$); in the shunt mode input 1 sits on the high clip and input 2 at the top of $R$, and only the connection between
  the low clip and $R$ stays in series. With two inputs that share one ground this is the closest a sound card comes to
  four-terminal sensing.
- **One ground point.** The return of the device (series mode) or of $R$ (shunt mode), the output's ground and both
  probes' grounds meet at one point, so that the current does not flow through a probe's ground lead.
- **The output's resistance does not matter,** since $U_1$ is measured after it; only its current limit does
  (Section 6).
- **A protection probe** goes before each input when a power amplifier drives the fixture (Section 5.1), and stays in
  place for the calibration.

### 5.4 The model, and what each calibration step solves for

Every imperfection in Figure 6 is linear, and so are the inputs' gains, the channels' mismatch and the crosstalk
between them. A linear fixture with a linear interface makes the measured ratio a bilinear (Möbius) function of the
device's impedance, so the true impedance follows from three standards at each frequency; LIMP's analysis of its
circuit [A7, §4.7, Fig. 4.22] is one case of this. The plan takes this route, and splits it so that each step yields one
physical parameter that the page can show and check.

**The general correction.** Let $m$ be any quantity measured from the ratio that is a bilinear function of $Z$ and
finite for an open circuit: the raw ratio $H_m$, the impedance $Z_m$ of Eq. (1) or (2), or the coordinates $w$ and $v$
below. Any such function can be written $m(Z) = m_o + B/(Z + C)$, with $m_o$ its value for an open. With the readings
$m_o$ (open), $m_s$ (short), $m_l$ (a load of known impedance $Z_\mathrm{std}$) and $m_x$ (the device), the constants
$B$ and $C$ cancel:

$$
Z = Z_\mathrm{std}\,\frac{(m_s - m_x)(m_l - m_o)}{(m_x - m_o)(m_s - m_l)} . \tag{5}
$$

With $m$ the measured impedance this is Keysight's open/short/load formula [K1, App. C, Eq. (14), p. 148]. It holds
whatever the channels' gain ratio, the inputs' impedance, the leads, the strays and the crosstalk, as long as they stay
as they were during the calibration. For a device near the open's reading or near the short's, Eq. (5) divides small
differences, so the flags of Section 7 mark it.

**Three resistances, kept apart.** The calibration involves three impedances that are easy to confuse:

- **$R$, the reference resistor:** the resistor built into the fixture, in series with the device. The user enters its
  value, nominal or measured, as a resistance alone, with a parallel capacitance or with a series inductance (Section
  8.2). It is used as such only when the load step is skipped.
- **$Z_\mathrm{std}$, the load standard:** a separate part of known impedance, clipped on in place of the device during
  the load step only. The user enters its value the same way, as $R_\mathrm{std}$ alone, with a parallel $C_p$ or with a
  series $L_s$ (Eq. 30); its accuracy sets the scale of every result.
- **$R'$, the effective reference:** neither of these, and never entered. It is the impedance the fixture really
  presents where $R$ sits: $R$ with its own reactance and the lead to the high clip in the series mode, $R$ in parallel
  with input 2 and its cable in the shunt mode. The load step solves for it from the reading of $Z_\mathrm{std}$
  (Eqs. 8 and 11). With $R$ known well and short leads it is close to $R$ in the series mode; in the shunt mode it is
  smaller than $R$ by input 2's loading, 17 % at $R = 10$ kΩ on the line input (Eq. 15).

In Eqs. (5), (8) and (11), $R_\mathrm{std}$ and $Z_\mathrm{std}$ stand for the standard's complex impedance; the algebra does
not need it to be real.

**Step 1, the thru: both probes on one node.** With input 2's probe clipped to input 1's (the output terminal), both
read the same voltage, and the measured ratio is the channels' gain ratio $g$, in gain and phase, with the crosstalk
$k$ from input 1 into input 2 included:

$$
H_\mathrm{thru} = g\,(1 + k), \qquad H = \frac{H_m}{H_\mathrm{thru}} . \tag{6}
$$

$g$ belongs to the interface, its input types and gains, the probes and the sample rate, not to the fixture, so it is
stored apart, as the MFIA keeps its internal calibration apart from the user's compensation [Z2, Table 5]. All later
steps use $H$, the ratio with the channels matched. This step removes the 0.1 dB typical mismatch of the converter's
channels [IF3, p. 6] and the phase that their ac-coupling corners add at low frequencies.

**The series mode measures an admittance.** In Figure 6 (a), input 2 sees the device in series with $Z_L$, in parallel
with $Y_\mathrm{sh} = Y_\mathrm{in2} + Y_p$ (input 2 with its cable, and the stray across the clips), behind the effective
reference $R'$ ($R$ with its own reactance and the lead from it to the high clip). Then $H = Z_B/(R' + Z_B)$ with
$1/Z_B = Y_\mathrm{sh} + 1/(Z + Z_L)$, and the coordinate $w = 1/H - 1 = R'/Z_B$ is an admittance in units of $1/R'$:

$$
w = R'\left(Y_\mathrm{sh} + \frac{1}{Z + Z_L}\right) . \tag{7}
$$

The standards then give one parameter each:

$$
\text{open: } Y_\mathrm{sh} = \frac{w_o}{R'} , \qquad \text{short: } Z_L = \frac{R'}{w_s - w_o} , \qquad
\text{load: } R' = R_\mathrm{std}\,\frac{(w_l - w_o)(w_s - w_o)}{w_s - w_l} , \tag{8}
$$

and the device's impedance is

$$
Z = R'\left(\frac{1}{w_x - w_o} - \frac{1}{w_s - w_o}\right) . \tag{9}
$$

Substituting $R'$ from Eq. (8) into Eq. (9) gives Eq. (5) with $m = w$.

**The shunt mode measures an impedance.** In Figure 6 (b), the device in parallel with the stray $Y_p$, in series with
$Z_L$, drives the effective reference $R' = R \parallel Z_\mathrm{in2}$ (with $R$'s own reactance). Then
$H = R'/(R' + Z_d)$ with $Z_d = Z_L + 1/(Y_p + 1/Z)$, and the coordinate $v = 1/H - 1 = Z_d/R'$ is an impedance in units
of $R'$:

$$
v = \frac{1}{R'}\left(Z_L + \frac{1}{Y_p + 1/Z}\right) . \tag{10}
$$

The standards give, in the order that solves them:

$$
\text{short: } Z_L = R'\,v_s , \qquad \text{open: } Y_p = \frac{1}{R'\,(v_o - v_s)} , \qquad
\text{load: } R' = R_\mathrm{std}\left(\frac{1}{v_l - v_s} - \frac{1}{v_o - v_s}\right) , \tag{11}
$$

and the device's impedance is

$$
Z = \frac{R'}{\dfrac{1}{v_x - v_s} - \dfrac{1}{v_o - v_s}} . \tag{12}
$$

The two modes are duals: in the series mode the parallel elements add to $w$ and the open measures them directly, in the
shunt mode the series elements add to $v$ and the short does.

*Table 2. The calibration steps: what is connected, and what each solves for in each mode.*

| Step | Connection at the clips | Series mode solves for | Shunt mode solves for | Corrects |
|---|---|---|---|---|
| Thru | Input 2's probe on input 1's node; the fixture as it is | $g$, Eq. (6) | $g$, Eq. (6) | The channels' gain and phase mismatch, including the probes, the input types and gains, and the ac-coupling corners |
| Open | Nothing, the leads in place as for a device | $Y_\mathrm{sh}$: input 2 with its cable, and the stray across the clips, Eq. (8) | $Y_p$: the stray across the clips, and the crosstalk as an apparent stray, Eq. (11) | Series: the inputs' loading of the device, LIMP's $Z \parallel Z_\mathrm{in}$. Shunt: the strays that limit high impedances |
| Short | The clips joined by a short wire | $Z_L$: the return lead and the shared ground, Eq. (8) | $Z_L$: anything between the low clip and input 2's sense point, Eq. (11) | Series: the leads that limit low impedances. Shunt: usually negligible |
| Load | A known resistor $R_\mathrm{std}$ at the clips | $R'$: the reference with its reactance and the lead to the high clip, Eq. (8) | $R'$: the reference in parallel with input 2 and its cable, Eq. (11) | The scale of every result, and in the shunt mode input 2's loading of $R$ |

Figure 7 shows the sequence, and Figures 8 and 9 two simpler designs that Section 5.5 compares with it.

![Figure 7](figures/impedance_cal_sequence.png)

*Figure 7. The calibration as planned: the thru, then open, short and load; each step yields one parameter of Table 2,
and together they give the device's impedance exactly by Eq. (9) or (12).*

**The check.** `scripts_archive/impedance_calibration_check.py` simulates both modes with every element of Figure 6 at
random values (a gain and phase mismatch, crosstalk, input 2 as a resistance with a capacitance, a stray across the
clips, a lead resistance with inductance, a reference with a parasitic capacitance), over 200 random fixtures and
devices from 0.1 Ω to 1 MΩ and 20 Hz to 20 kHz each, the load standard a resistance alone, with a parallel capacitance
or with a series inductance. The thru with Eqs. (8) and (9) in the series mode, and Eqs. (11) and (12) in the shunt mode,
give the device back to a relative error below $10^{-11}$; Eq. (5) on the raw ratio, without the thru, does the same. At 1 kHz without crosstalk, each step returns its parameter of Table 2 to
$10^{-9}$, and LIMP's open-only formula [A8, p. 29] returns the device exactly when its assumptions hold.

### 5.5 Which steps each mode needs

The full sequence is exact, but each step costs a connection, and each mode depends on some steps far more than on
others. The first-order error of leaving a step out shows which.

**Series mode.** Leaving out the open sets $Y_\mathrm{sh} = 0$ in Eq. (7), an error of

$$
\frac{\delta Z}{Z} \approx -\,Z\,Y_\mathrm{sh} ; \tag{13}
$$

with the line input's 60 kΩ alone [S1, p. 43] that is $1.3 \times 10^{-4}$ for an 8 Ω loudspeaker and 1 % at 600 Ω, and a
cable capacitance $C$ adds $\omega C |Z|$, which stays below $10^{-3}$ at 20 kHz and 100 Ω only while $C < 80$ pF.
Leaving out the short leaves the whole lead impedance: $\delta Z = Z_L$, which for a loudspeaker of a few ohms is the step
that matters most. Leaving out the load leaves $R'$ at its nominal value: the resistor's tolerance and the lead to the
high clip enter in full.

**Shunt mode.** Leaving out the open sets $Y_p = 0$ in Eq. (10), an error of

$$
\frac{\delta Z}{Z} \approx -\,Z\,Y_p ; \tag{14}
$$

a stray capacitance $C_p$ gives $\omega C_p |Z|$, which stays below $10^{-3}$ at 1 kHz and 1 MΩ only while
$C_p < 0.16$ pF, so the open is the step that matters most at high impedance. Leaving out the load leaves
$R' = R/(1 + R\,Y_\mathrm{in2})$ at the nominal $R$:

$$
\frac{\delta Z}{Z} \approx -\,R\,Y_\mathrm{in2} ; \tag{15}
$$

with the line input that is 17 % at $R = 10$ kΩ, and its cable's capacitance $C$ adds a phase of $\omega R C$, which stays
below 1 mrad at 20 kHz and 10 kΩ only while $C < 0.8$ pF. So the load is needed whenever $R$ is not small against input
2's impedance, which LIMP handles by asking for $R \parallel R_\mathrm{in}$ [A8, p. 27]. Leaving out the short leaves only
the connection between the low clip and $R$, negligible against a large $Z$.

**The thru.** With all three standards the thru is not needed for the result: Eq. (5) on the raw ratio absorbs $g$
(Section 5.4, the check). It is needed when the load is left out, since then nothing else measures $g$ and its 0.1 dB is
a scale error; and it is what makes the other steps' parameters physical, so that the page can show input 2's
impedance, the leads and the strays in ohms and farads and check them against their expected sizes. Without the thru,
the open of the series mode reports the channels' mismatch as an apparent shunt: a 1.2 % gain ratio behind 100 Ω looks
like 8.3 kΩ.

**Two simpler designs.** LIMP's single open calibration, with $R \parallel R_\mathrm{in}$ entered and cable values
subtracted by hand [A8, pp. 27–29], is the series mode's open step with the thru folded into it: exact for the gain ratio
and a real input impedance, but blind to the leads and to the input's capacitance (Figure 8). REW's three steps, open,
short and reference resistor [R13], are the full sequence without the thru and correct as fully, though their open
mixes the gain ratio into the shunt admittance. Measuring with no calibration, as Red Pitaya's current code does
[RP2, lines 209–210], leaves every error of Figure 6 (Figure 9).

![Figure 8](figures/impedance_cal_limp.png)

*Figure 8. LIMP's calibration: one open step gives the gain ratio and input 2's loading in one factor; the leads are
entered by hand.*

![Figure 9](figures/impedance_cal_none.png)

*Figure 9. No calibration: the converter's 0.1 dB channel mismatch alone gives 13 % at $|Z| = 10\,R$ in the series mode
(Eq. 22), and the other errors add to it.*

### 5.6 Swapped inputs, and the wrong mode

Inputs swapped measure $1/H$ instead of $H$: in the series mode Eq. (1) then gives $R/(H - 1)$, that is
$-(R + Z)$, a magnitude near $|R + Z|$ and a phase near 180°, as REW describes [R13]. The standards catch it before any
device is measured: in the series mode the short gives $|H_s| \approx 0$ and the open $|H_o| \approx 1$, in the shunt
mode the reverse, $|H_s| \approx 1$ and $|H_o| \approx 0$. The page compares $|H_s|$ with $|H_o|$ after those steps and
refuses the calibration, naming a swap or the other mode, when they are the wrong way round.

### 5.7 Storage and validation

**What a calibration belongs to.** The thru belongs to the interface, its input types and gains, the probes and the
sample rate; open, short and load belong to the mode, the reference resistor, the leads and the fixture. Both are stored
with those settings and their time, on the sweep's frequency grid or a denser one, and interpolated in $\log f$, real
and imaginary parts separately, linearly or by PCHIP as the MFIA offers [Z2, Table 5]. The page warns when a setting
differs from the calibration's, as REW asks for a new calibration when the leads or the sample rate change [R13]; the
interface's gain knobs cannot be read by the program, so the warning names them.

**Checks on the standards.** Each step's parameter of Table 2 has an expected size: $g$ within the 2 dB that REW accepts
[R13]; $Y_\mathrm{sh}$ near input 2's stated impedance in the series mode; $Z_L$ below an ohm; $R'$ within the
resistor's tolerance in the series mode and near $R \parallel Z_\mathrm{in2}$ in the shunt mode. A step whose parameter
falls far outside is refused with the reason, as the MFIA's Validation refuses a compensation that misses the stated load
[Z2, Table 5]. A spot measurement uses standards measured at its frequency, or the sweep's interpolated.

## 6. The error budget, and the choice of $R$ and of the mode

The budget decides the mode and the reference resistor: which impedances one $R$ can measure, and when noise, a drift
after the calibration or the inputs' loading sets the limit. Figure 10 draws the first two for a real $Z = x R$.

**Noise.** Let $\sigma$ be the rms noise of each input over the measurement's equivalent noise bandwidth $B$, the same on
both inputs and independent, and $\rho = \sigma/|U_1|$. In the series mode, differentiating Eq. (1),
$\delta Z = R\,(U_1 n_2 - U_2 n_1)/(U_1 - U_2)^2$ for noise $n_1$, $n_2$ on the two inputs, and with
$U_2 = U_1 Z/(R+Z)$ and $U_1 - U_2 = U_1 R/(R+Z)$:

$$
\frac{\sigma_Z}{|Z|} = \rho\,\sqrt{1 + \Big(\frac{x}{1+x}\Big)^2}\;\frac{(1+x)^2}{x} . \tag{16}
$$

In the shunt mode, Eq. (2) gives the same expression $\sigma\sqrt{|U_1|^2 + |U_2|^2}/(|U_2|\,|U_1 - U_2|)$, now with
$U_2 = U_1 R/(R+Z)$:

$$
\frac{\sigma_Z}{|Z|} = \rho\,\sqrt{1 + \Big(\frac{1}{1+x}\Big)^2}\;\frac{(1+x)^2}{x} . \tag{17}
$$

For the balanced fixture, $\delta Z/Z = n_1/V_Z - n_2/V_R$ from Eq. (3), and with $V_Z = E Z/(R+Z)$, $V_R = E R/(R+Z)$
for a source voltage $E$ and $\rho = \sigma/|E|$:

$$
\frac{\sigma_Z}{|Z|} = \rho\,(1+x)\,\frac{\sqrt{1 + x^2}}{x} . \tag{18}
$$

All three are smallest near $x = 1$ and grow as $1/x$ below and as $x$ above, the U-shape that Keysight's error model
describes for every voltage-current method [K1, pp. 139–140].

**The noise of the stepped sine.** The stepped sine averages four Hann windows of a quarter of the dwell $T_d$ each. One
Hann window of length $T_w$ has an equivalent noise bandwidth of $1.5/T_w$, and averaging four independent windows
divides the noise power by four, so

$$
B = \frac{1}{4}\cdot\frac{1.5}{T_d/4} = \frac{1.5}{T_d} = \frac{1.5}{0.24\ \mathrm{s}} = 6.25\ \mathrm{Hz} \tag{19}
$$

for the default dwell of 240 ms (`frontend/web/fra.html`). The Scarlett 2i2's line input takes +22 dBu at its lowest
gain [S1, p. 43], $V_\mathrm{FS} = 22 - 2.22 = 19.78$ dBV, and a loopback measured its noise 110.4 dB below full scale,
unweighted, from 20 Hz to 20 kHz [S2]. Over that band of 19 980 Hz the density is

$$
e_n = 19.78 - 110.4 - 10\log_{10}19\,980 = -133.6\ \mathrm{dBV/\sqrt{Hz}} = 208\ \mathrm{nV/\sqrt{Hz}} , \tag{20}
$$

so with a drive of $|U_1| = 1$ V rms

$$
\rho = \frac{208\ \mathrm{nV/\sqrt{Hz}} \times \sqrt{6.25\ \mathrm{Hz}}}{1\ \mathrm{V}} = 5.2 \times 10^{-7} . \tag{21}
$$

Eqs. (16) and (17) then give $2.3 \times 10^{-6}$ at $x = 1$, $5.3 \times 10^{-5}$ and $7.5 \times 10^{-5}$ at
$x = 0.01$, and $7.5 \times 10^{-5}$ and $5.3 \times 10^{-5}$ at $x = 100$; Eq. (18) gives $1.5 \times 10^{-6}$,
$5.3 \times 10^{-5}$ and $5.3 \times 10^{-5}$. Noise is far below the other terms over four decades of $|Z|/R$. A
microphone input at high gain, or a drive far below 1 V, raises $\rho$ in proportion.

**A drift of the gain ratio after the calibration.** If the gain ratio of the two inputs changes by a fraction $\delta$
after the calibration, $H$ is off by the factor $1 + \delta$. In the series mode, Eq. (1) gives
$\delta Z/Z = \delta/(1 - H)$, and with $1 - H = R/(R+Z)$:

$$
\frac{\delta Z}{Z} = \frac{R + Z}{R}\;\delta ; \tag{22}
$$

in the shunt mode, Eq. (2) gives $\delta Z = -R\,\delta/H$, and with $H = R/(R+Z)$:

$$
\frac{\delta Z}{Z} = -\,\frac{R + Z}{Z}\;\delta ; \tag{23}
$$

and for the balanced fixture $\delta Z/Z = \delta$. The series mode amplifies the drift as $|Z|/R$ above $x = 1$, the
shunt mode as $R/|Z|$ below it, so choosing the series mode for $|Z| < R$ and the shunt mode for $|Z| > R$ keeps the
amplification below 2 at every $x$. The Scarlett's two channels share one converter, the CS5381, whose full scale follows
its analog supply and drifts by ±100 ppm/°C typical [IF3, p. 6]; that drift is common to both channels and cancels in the
ratio, and what remains is the drift of the two analog gain stages, which nobody has measured on this interface.
Figure 10 draws $\delta = 10^{-4}$ as a case.

**Before any calibration.** The converter's two channels differ by 0.1 dB typical [IF3, p. 6], a ratio error of
$10^{0.1/20} - 1 = 1.2$ %. By Eqs. (22) and (23) that is 13 % at $|Z| = 10\,R$ in the series mode and 13 % at
$|Z| = R/10$ in the shunt mode, and in phase it is what LIMP warns turns a capacitor into an inductor [A8, p. 45]. The
thru, or the load, is not optional.

**A change of input 2's impedance after the calibration.** In the series mode the calibration removes input 2's loading
of the device, but if $Z_\mathrm{in2}$ changes by a fraction $\epsilon$ afterwards (with the gain, as LIMP warns, or with
temperature), then from $Z_p = Z\,Z_\mathrm{in2}/(Z + Z_\mathrm{in2})$

$$
\frac{\delta Z}{Z} = -\,\frac{Z}{Z_\mathrm{in2}}\;\epsilon ; \tag{24}
$$

with the line input's 60 kΩ [S1, p. 43] a device of 60 kΩ carries the whole change, with the microphone input's 3 kΩ a
device of 3 kΩ, and the instrument input's 1 MΩ moves that limit to 1 MΩ. In the shunt mode input 2 loads only $R$, which
becomes $R' = R\,Z_\mathrm{in2}/(R + Z_\mathrm{in2})$, and

$$
\frac{\delta Z}{Z} = \frac{R}{R + Z_\mathrm{in2}}\;\epsilon , \tag{25}
$$

independent of $|Z|$ and small while $R \ll |Z_\mathrm{in2}|$. This is the second reason for the shunt mode at high
impedance. How much $Z_\mathrm{in2}$ changes with temperature or gain is not known; it is a condition to measure.

**Crosstalk.** Crosstalk from input 1 into input 2 of amplitude ratio $k$ adds $k$ to $H$; by Eqs. (1) and (2),
$|\delta Z/Z| = k/|H(1 - H)|$ in either mode, that is

$$
\Big|\frac{\delta Z}{Z}\Big| = k\,\frac{(1 + x)^2}{x} , \tag{26}
$$

which grows as $k/x$ at low and as $k\,x$ at high impedance. The same loopback measured $-95.2$ dB of crosstalk at 48 kHz
[S2], $k = 10^{-95.2/20} = 1.7 \times 10^{-5}$, so 0.17 % at $x = 0.01$ or $x = 100$. The calibration removes a
stable crosstalk entirely (Eq. 6, and in Eq. (5) it is one of the constants that cancel).

![Figure 10](figures/impedance_error.png)

*Figure 10. Relative error of $|Z|$ against $|Z|/R$: the noise of Eqs. (16) and (17) with the inputs of Eq. (21), and a
drift of the gain ratio of $10^{-4}$ after the calibration by Eqs. (22) and (23) and for balanced inputs, a case, since
the drift is not measured. "Reference first" is the series mode and "device first" the shunt mode. Drawing:
`scripts_archive/fig_impedance.py`.*

**Choosing $R$.** Noise and drift are both smallest near $|Z| \approx R$, so the reference resistor should sit near the
middle of the impedances to be measured, in decades: 10 Ω, 100 Ω, 1 kΩ and 10 kΩ, all well below the line input's
60 kΩ, cover loudspeakers, coils, capacitors and sensors, and in the shunt mode a 10 kΩ resistor reaches devices of
megaohms. With input 2 on the instrument input (1 MΩ), the shunt mode can use 100 kΩ at the cost of Eq. (15)'s
correction of 10 %, which the load measures. The page suggests a decade and a mode from the last sweep's $|Z|$ and flags
points far from $R$, as Red Pitaya steps its shunt to keep $|V_2/V_1|$ between 0.15 and 0.85 [RP2, lines 283–295], LIMP
states a range of $R/100$ to $100\,R$ [A8, p. 29] and WaveForms warns beyond a ratio of 25 [W1].

**The drive.** The output must drive $R + Z$: the Scarlett's line outputs have 100 Ω of output impedance and its
headphone output 50 Ω, delivering at most 2.5 dBu (1.03 V rms) into 33 Ω [S1, p. 43], and both carry the same signal
[S1, p. 44]. The output impedance does not matter, since $U_1$ is measured after it, but the current does: 1 V across
10 Ω plus a loudspeaker is 0.1 A, beyond the headphone output, so the lowest decade needs an amplifier with the
protection probes of Section 5.1, while LIMP's 40 to 100 Ω on a headphone output suits loudspeakers [A8, p. 7].

## 7. What the app shows

**Quantities.** From $Z = R_s + jX_s$ and $Y = 1/Z = G_p + jB_p$ at $\omega = 2\pi f$, with Keysight's definitions
[K1, Table 1-2, p. 16]:

$$
C_s = -\frac{1}{\omega X_s}, \quad L_s = \frac{X_s}{\omega}, \quad C_p = \frac{B_p}{\omega}, \quad
L_p = -\frac{1}{\omega B_p}, \quad R_p = \frac{1}{G_p}, \quad Q = \frac{|X_s|}{R_s} = \frac{1}{D} . \tag{27}
$$

$Q$ and $D$ are shown as positive magnitudes, as Keysight defines them [K1, Fig. 1-4, p. 7], not signed as Red Pitaya's
code computes them [RP2, lines 363–383]. The series and parallel values are related by $C_s = C_p(1 + D^2)$ and
$L_s = L_p/(1 + D^2)$ [K1, Table 1-3, p. 17], so the choice of model matters only for lossy parts.

**The model.** The user chooses the representation, as on the MFIA [Z2, Table 3]: $|Z|$ and phase; $R_s$ and $X_s$; $C$
or $L$ with $D$ or $Q$, series or parallel; $G_p$ and $B_p$. The page suggests series below 1 kΩ and parallel above
100 kΩ [K1, Fig. 1-15, p. 15], and says when $D < 0.03$ that the two hardly differ [K1, p. 18].

**Plots and readouts.** A sweep shows $|Z|$ and phase against frequency on logarithmic axes, the chosen
representation's two values as a second view, and the complex plane (Nyquist) as a third; the cursor reads every
quantity of Eq. (27) at a frequency. The spot mode shows the quantities as live numbers with their spread over the
statistics window, as the lock-in page does, and a strip chart of one of them. As Zurich Instruments states, the
accuracy applies to $|Z|$; a component value inherits it only where it is the dominant part [Z3, Table 2, note].

**Flags.** Each point carries flags, shown as marks on the plots and in the readout and exported as a bit field, after
the MFIA's confidence indicators [Z2, Tables 2 and 3]:

- **Ratio:** $|Z|/R$ outside a window around 1, or the other mode would be better (Section 6).
- **Level:** an input near its noise or clipped (the MFIA's under- and overflow).
- **Coherence:** $\gamma^2$ below a limit (a nonlinear device, or interference such as a loudspeaker picking up sound,
  which LIMP and REW name as the main noise [A8, p. 7; R13]).
- **Suppression:** the secondary value unreliable because $D$ or $Q$ is large, as the MFIA's error amplification
  ratio.
- **Strong compensation:** the corrected $Z$ far from the raw $Z_m$.
- **Near a standard:** $|Z|$ near the open's or the short's reading, where Eq. (5) divides by a small difference.
- **Input 2's loading:** in the series mode, $|Z|$ not small against input 2's measured impedance (Eq. 24).
- **Band edge:** a frequency within a few times the inputs' high-pass corner, or near the anti-alias roll-off.
- **Calibration:** a frequency outside the calibrated range, or settings that differ from the calibration's.
- **Negative $Q$ or $D$:** a result the chosen model cannot represent.

Where each limit sits is a software setting for the owner to choose (Section 10).

## 8. The software: a page of its own on the FRA's engine side

Figure 11 shows how the pieces connect. The engine needs no new measurement for a first version; the gateway gains a
module, and the impedance analyser gets a page of its own, `/impedance`, which reuses the FRA page's code.

![Figure 11](figures/impedance_software.png)

*Figure 11. The app: the stepped sine or the lock-in (or later a broadband response) gives the ratio of the two inputs;
the gateway turns it into the raw impedance by the mode's formula, corrects it with the stored thru and standards,
derives the representations and sends them to the page and the files.*

**Why a page of its own.** The FRA page shows a transfer function with its gate and impulse; the impedance analyser
needs a fixture panel, a calibration sequence with five connections, a live LCR readout and other plots. Folding them
into the FRA page would double its controls. A page of its own shares the engine's measurement and the FRA page's code
instead.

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

**Shared with the FRA page.** The run control, the step list, the progress and cancel, the logarithmic plots with their
cursor and the CSV export of `fra.js` move into a module that both pages load; the impedance page adds its own panels.
The engine runs one frequency-response measurement at a time, so each page shows when the other's run holds the engine.

**The page.** From top to bottom in the sidebar:

- **Fixture:** the mode (series or shunt), $R$ (nominal, or a measured value), which input is $U_1$ and which $U_2$, input
  2's type, the output or outputs, the drive level. The page draws the chosen mode's connection, as Figure 6 does, so
  that the user wires what the program assumes, as the MFIA draws its circuit [Z2, Fig. 2].
- **Calibration:** the thru and the three standards as a sequence, each with a box that uses it, a button, its status,
  its age, the parameter it found (Table 2) and the reason when it was refused (Section 5.7); below them the correction's
  equation with the skipped steps' terms greyed out, and a warning for each (Section 8.1).
- **Sweep** and **spot:** the frequency range and points, the dwell, the representation, Start and Stop; the spot
  frequency and the lock-in's time constant.

The plots and the readout of Section 7 fill the main area. Descriptions sit behind information icons, as on the other
pages (`interfaces.md`, Section 9.3).

**Gateway.** A module `scm_client/impedance.py` of plain functions that the checks can call without the engine: Eqs. (1)
to (4), the thru (Eq. 6), the corrections of both modes (Eqs. 7 to 12), the general one (Eq. 5) and the display forms (Eqs. 28
and 29) with the stand-ins of Table 3, the interpolation of
the standards, the representations (Eq. 27), the flags, the swap check, and the ZMA and CSV writers. The gateway keeps
the thru and the standards in the data folder with their settings and age, and sends an `impedance` message per result
and an `impedance` row in the state.

**Engine, later.** Nothing for the first version. Possible additions: a stepped sine whose dwell grows until the
coherence or the spread reaches a target, as the MFIA's sweeper settles and averages by rules [Z6]; a stepped sine with
an integer number of periods and a rectangular window on the generated frequency, which removes the window's leakage;
an impedance result kind, if the page should receive $Z$ without the gateway's conversion.

### 8.1 Skipping calibration steps: the equation with greyed terms

Any step may be skipped, as the owner decided. The page then states what the result does not account for, in two ways:
the correction's equation, with every parameter as its own term under the step that measures it and the skipped steps'
terms greyed out, and a warning for each skipped step that names the term, what stands in for it and the error it
leaves (Table 3). This makes the cost of a skipped step visible where the result is read, instead of in a manual.

**The equations shown.** Eqs. (9) and (12) are compact but hide the parameters. Solving Eqs. (7) and (10) for $Z$ with
$H = H_m/H_\mathrm{thru}$ from Eq. (6) gives forms in which each parameter appears once. For the series mode,

$$
Z = \left[\,\frac{1}{R'}\left(\frac{H_\mathrm{thru}}{H_m} - 1\right) - Y_\mathrm{sh}\right]^{-1} - Z_L , \tag{28}
$$

and for the shunt mode,

$$
Z = \left[\Big(R'\Big(\frac{H_\mathrm{thru}}{H_m} - 1\Big) - Z_L\Big)^{-1} - Y_p\right]^{-1} . \tag{29}
$$

With the parameters from Eqs. (8) and (11) they give the same impedance as Eqs. (9) and (12); a numerical check with
random parameters and devices agreed to $3 \times 10^{-14}$. $H_\mathrm{thru}$ belongs to the thru, $R'$ to the load, $Y_\mathrm{sh}$
or $Y_p$ to the open and $Z_L$ to the short.

*Table 3. What stands in for a skipped step's term, and what the warning says.*

| Step skipped | Series mode: stand-in | Shunt mode: stand-in | The warning |
|---|---|---|---|
| Thru | $H_\mathrm{thru} = 1$ | $H_\mathrm{thru} = 1$ | With the load used the gain ratio is absorbed into the standards (Section 5.5), and the parameters they report are marked "not physical"; without the load, the mismatch (0.1 dB typical [IF3, p. 6]) is a scale error, amplified by $(R+Z)/R$ in the series mode (Eq. 22) and by $(R+Z)/Z$ in the shunt mode (Eq. 23) |
| Open | $Y_\mathrm{sh} = 1/R_\mathrm{in2}$, the stated resistance of input 2's type (LIMP's practice) | $Y_p = 0$ | Series: input 2's capacitance and the stray stay, about $\lvert Z\rvert\,\omega C$ (Eq. 13). Shunt: the stray stays, about $\lvert Z\rvert\,\omega C_p$ (Eq. 14) |
| Short | $Z_L = 0$ | $Z_L = 0$ | Series: the return lead adds in full, the largest error left at a few ohms. Shunt: usually negligible |
| Load | $R' = R$, as entered with its $C$ or $L$ | $R' = R \parallel R_\mathrm{in2}$, with $R$ as entered and the stated resistance (LIMP's practice) | Series: $R$'s tolerance and lead scale every result. Shunt: input 2's cable capacitance $C$ stays, a phase of about $\omega R C$ (Eq. 15) |

The flags of Section 7 follow the same choice: with the open skipped in the series mode, the input-loading flag uses the
stated $R_\mathrm{in2}$; a skipped short leaves no estimate of $Z_L$, so the page says that results of a few ohms carry
the leads in full.

**The symbols are defined on the page.** Under the equation the panel lists every symbol of the mode shown, what it
is and the step that measures it, so that the equation reads without this note:

- $Z$: the device's impedance, corrected.
- $H_m$: the measured ratio of input 2 to input 1 at this frequency.
- $H_\mathrm{thru}$: the same ratio with both probes on one node, the channels' gain and phase ratio; from the thru.
- $R'$: the effective reference; in the series mode $R$ with its reactance and the lead to the high clip, in the shunt
  mode $R$ in parallel with input 2 and its cable; from the load.
- $Y_\mathrm{sh}$ (series mode): the admittance from the high clip to ground beside the device, input 2 with its cable
  and the stray across the clips; from the open.
- $Y_p$ (shunt mode): the stray admittance across the clips; from the open.
- $Z_L$: the impedance in series with the device; in the series mode the return lead and the shared ground, in the shunt
  mode whatever lies between the low clip and input 2's sense point; from the short.

A skipped step's line is greyed like its term, and says what stands in for it ("not measured: taken as 0"). In the
running app each line also gives the parameter's value at the cursor's frequency (for example $Y_\mathrm{sh}$ as a
resistance in parallel with a capacitance, $Z_L$ as a resistance with an inductance), so that the user can see whether
the standards found what the fixture should have, as Section 5.7 checks.

**How the equation is drawn.** KaTeX renders each form as MathML (its `mathml` output), which Edge draws without any
KaTeX script, style sheet or font on the page; a skipped term is wrapped in `\textcolor`, which becomes a `mathcolor`
attribute. Each mode has $2^4 = 16$ combinations of skipped steps, so a build script renders all 32 once and the page
receives them as fixed strings: nothing is typeset while the page runs. Figure 12 and Figure 13 show the mock that
`scripts_archive/impedance_panel_mock.js` writes this way, in a headless Edge.

![Figure 12](figures/impedance_panel_series.png)

*Figure 12. The calibration panel in the series mode with the short skipped: the entries for $R$ and $Z_\mathrm{std}$
(Section 8.2), the steps, the calibration set to save or load, $Z_L$ and its label greyed in the equation, its definition
greyed with its stand-in, and the warning below. A mock with example entries, placeholder statuses and without the
parameters' values, rendered from KaTeX's MathML in a headless Edge (`scripts_archive/impedance_panel_shots.py`).*

![Figure 13](figures/impedance_panel_shunt.png)

*Figure 13. The calibration panel in the shunt mode with the thru skipped: $H_\mathrm{thru}$ and its definition greyed,
and the warning that the load absorbs the gain ratio. The same mock, with a standard of $R_\mathrm{std}$ in parallel with
$C_p$.*

### 8.2 The values the user enters, and saving

**The entries.** Two values come from the user, each as a resistance in ohms with a choice of nothing more, a
capacitance in parallel (in picofarads) or an inductance in series (in nanohenries), as the MFIA describes its load as
$R$ and $C$ [Z2, Table 5]:

- the reference resistor $R$, used as such only when the load step is skipped (Table 3);
- the load standard $Z_\mathrm{std}$, whose impedance at each frequency $\omega = 2\pi f$ is

$$
Z_\mathrm{std} = R_\mathrm{std} \quad\text{or}\quad Z_\mathrm{std} = \frac{R_\mathrm{std}}{1 + j\omega R_\mathrm{std} C_p}
\quad\text{or}\quad Z_\mathrm{std} = R_\mathrm{std} + j\omega L_s . \tag{30}
$$

A resistor's parallel capacitance matters for a large standard, its series inductance for a small one; for a
standard of 10 kΩ, for example, 0.6 pF in parallel is a phase of $\omega R_\mathrm{std} C_p = 0.75$ mrad at 20 kHz, and for one of
100 Ω, 12 nH in series is $\omega L_s/R_\mathrm{std} = 15$ mrad at 20 kHz. The value the user enters is what the corrected
results are scaled to, so the page asks for the standard's measured value, with its source in a comment.

**Saving calibrations.** A calibration set, the thru and the three standards with the entries, is saved under a name with
a comment, as the MFIA saves its compensation with a comment and its settings [Z2, Table 5]. A set holds:

- the interface, the inputs and their types, the output, the sample rate;
- the mode, $R$ and $Z_\mathrm{std}$ as entered;
- each step's readings on its frequency grid, with the time it was measured, or a mark that it was skipped.

The page lists the saved sets; loading one restores the entries and the readings, and marks every setting that differs
from the present one (Section 5.7) instead of refusing it. A set can be exported as a file and imported on another
computer, a JSON record with the readings, so that a fixture calibrated once can be used again. The thru, which belongs
to the interface, can be kept from one set when another fixture is loaded.

**Saving results.** A sweep or a spot reading is saved as the other results are: a snapshot on the Files page, CSV with
every representation and the flags, and ZMA for loudspeaker programs (step I5). Each saved result names the calibration
set and the skipped steps it was corrected with, so that the equation it was computed with can be shown again.

## 9. Order of work

*Table 4. The steps, each with the condition that ends it.*

| Step | Content | Builds on | Done when |
|---|---|---|---|
| I1. Formulas | `impedance.py`: Eqs. (1) to (12) and (27), the interpolation, the flags and the swap check; offline checks, starting from `impedance_calibration_check.py` | nothing | Synthetic ratios from known networks with every element of Figure 6 give the networks back to $10^{-9}$ in both modes, and the swap check catches swapped inputs |
| I2. Page and sweep | The `/impedance` page with the shared FRA module; the gateway converts the two-channel stepped sine; $\lvert Z\rvert$, phase, the representations and the flags | I1; command 70 | A 1 % resistor and a 1 % film capacitor read within their tolerance from 20 Hz to 20 kHz, in both modes |
| I3. Calibration | The thru and the three standards stored with their settings; the corrections applied; the checks of Section 5.7 and the warnings; skipped steps with the stand-ins of Table 3, the pre-rendered equations and their warnings | I2 | The same parts read within 0.1 % of a calibrated meter's value after the correction; the warnings appear when the sample rate, the mode, the input type or $R$ changes; each of the 32 combinations of skipped steps shows its equation and warnings |
| I4. Spot | The lock-in mode with live readouts and statistics | I1, I3; the lock-in's ratio | The spot reading agrees with the sweep at the same frequency within the sweep's spread |
| I5. Files | Calibration sets saved, loaded, exported and imported (Section 8.2); ZMA and CSV export with the flags; snapshots naming the set they were corrected with | I2, I3 | An exported curve opens in REW and in LIMP with the same values; a set saved, exported, imported on another computer and loaded gives the same corrected results |
| I6. Loudspeakers | Thiele–Small parameters from the impedance, as LIMP and REW offer | I2, I3 | The parameters of a driver agree with REW's from the same curve |
| I7. Broadband and options | The broadband mode; the balanced fixture; the current-to-voltage board; three-load compensation | I3 | Each agrees with the stepped sweep on the same parts |

The drift of the two inputs' gain ratio (Eqs. 22 and 23) and of input 2's impedance (Eqs. 24 and 25) is measured in step
I3 by repeating the thru and the load over hours, on the line and the instrument input; it sets how often the
calibration must be repeated, and replaces the case of Figure 10 by a measured value.

### 9.1 Steps I1 to I5 as built

The formulas, the page, the calibration, the spot mode and the files are built. The compiled gateway does every
computation: `gateway/src/impedance_calc.cpp` (the formulas) and `gateway/src/impedance.cpp` (the service: settings,
steps, sets, routes), ported from the Python gateway's `frontend/scm_client/impedance.py`, which the checks keep as
their library, and `impedanceweb.py`, retired with that gateway. The page is `frontend/web/impedance.html`,
`impedance.js` and `impedance.css`, with the equations written by `frontend/tools/make_impedance_equations.js`;
`interfaces.md`, Section 13.1, gives the messages, the routes and the file of a calibration set. The build differs from
the sections above in six points.

- **A skipped step's stand-in, with the other steps measured.** Table 3 gives the stand-in; the steps that are used
  then solve for their own parameters with it in place. Every combination has a closed form except one: in the series
  mode with the open skipped and the short and the load used, $R'$ solves a quadratic,
  $Z_\mathrm{std}\,w_s w_l\,a^2 - \left[Z_\mathrm{std}\,Y (w_s + w_l) + (w_s - w_l)\right] a + Z_\mathrm{std}\,Y^2 = 0$ with
  $a = 1/R'$ and $Y = 1/R_\mathrm{in2}$, and the root nearer $1/R$ as entered is taken.
- **The checks of Section 5.7 warn instead of refusing.** A step whose parameter lies outside its expected size is kept
  and used, and its line on the page says why it is doubtful. Only the swap check of Section 5.6 refuses a step.
- **The near-standard flag** is set when $|Z|$ is within a factor of the short's $|Z_L|$, or, in the shunt mode, of the
  open's $1/|Y_p|$. A first form, the distance to the open's or the short's reading relative to the distance between
  them, flagged a 20 Ω loudspeaker as near the open, because a short lead of 0.12 Ω makes that distance large. In the
  series mode the input-loading flag covers the open side.
- **The spot mode corrects the ratio, not $Z/R$.** Demodulator 7 on $U_2$ with its ratio to demodulator 8 on $U_1$ gives
  $H_m$, which goes through the same correction as a sweep point, so that the calibration applies to the spot reading.
  Section 2 proposed the demodulator on $U_1 - U_2$, which gives $Z/R$ directly but cannot take the thru.
- **The FRA page's code is not shared yet.** The impedance page has a script of its own and shares the plots
  (`plot.js`) and the header with the other pages; moving the FRA page's run control into a module both pages load is
  left for later.
- **The measured steps are kept in the gateway's memory, not in the data folder.** Section 8 had the gateway keep the
  thru and the standards in the data folder. The build holds them in the gateway's memory (`g_steps` in
  `impedance.cpp`), one calibration that every page and browser connected to the gateway shares, and writes them to a
  file only when a set is saved (`impedance_sets/NAME.json` in the data folder, Section 8.2). The gateway's start
  (`impedance_init`) clears them, so a restart loses the steps measured since the last save. The page keeps no
  calibration: its browser storage holds only whether the Thiele–Small panel is open (`scm:imp-ts-open`). The sets'
  folder follows the data folder, so the sets saved in one folder are not listed after the Record panel names another.

**What is checked.** `frontend/checks/impedance_check.py` checks the formulas of `impedance.py`: it recovers simulated
devices from 0.1 Ω to 1 MΩ to below $10^{-9}$ in both modes, with every element of Figure 6, for all 32 combinations of
skipped steps on fixtures whose skipped elements equal their stand-ins; it checks a skipped short's error against its
prediction, the interpolation, Eq. (27), the swap check, the flags and the files. `gateway/checks/impedance_check.cpp`
checks the compiled gateway against the reference data the Python code first wrote, maintained since with the gateway
(`gateway/checks/data/impedance_formulas.json` and `impedance_service.json`): every formula on the same inputs; the
service without the engine (the commands, the steps from simulated stepped sines, the refusal of a swapped step, the
sets saved, loaded and imported, the files and the spot mode); that a run in progress is not replaced; and each panel's
reply with its level and the page it answers. `gateway/checks/replies_check.cpp` checks those replies' tags with the
other parts'. `frontend/checks/impedance_page_check.js` runs the page's script in Node against stand-ins for the browser
and the gateway: what the page shows and allows, each panel's reply line, the steps' status, the spot panel and its
values after Stop or a lost connection. **Not checked yet:** nothing has been measured with the engine and a real
fixture, so the conditions of Table 4 that name real parts, a meter, REW or LIMP are open, and so is the drift
measurement above; no check renders the page in a browser.

### 9.2 U2's type Custom: a real resistance entered for another interface's input

The three types of Input U2's type are the stated input resistances of the interface the plan was written for
(Section 5.2). Another interface's input has another resistance, and the stand-in for a skipped open (series mode) or
load (shunt mode) would then use a wrong value. The user asked for a type Custom that takes a real resistance, for
reference only, since the calibration measures the input better.

**What the page offers.** The list Input U2's type offers Custom after Mic, Line and Instrument. With Custom chosen, a
field beside the list takes U2's input resistance $R_\mathrm{in2}$ in ohms, followed by its unit (Figure 14). The list
then narrows to its word, so that the list, the field and the unit fill the row the list filled alone. The field's
line height and vertical padding are cut so that it is no taller than the list, and nothing below the row moves. The
field takes a number above 0; anything else, or an empty field, sends nothing and gets the gateway's value back.
Custom starts at the resistance of the type chosen before it, 60 kΩ after Line, as the user chose, and a value entered
stays for later choices of Custom. The phantom-power line stays hidden, as for Line and Instrument.

![Figure 14](figures/impedance_custom_type.png)

*Figure 14. The Fixture form with Input U2's type Mic (left) and Custom (right), rendered by headless Edge from the
page's markup and style sheets: with Custom the list narrows to its word and the resistance in Ω follows it in the same
row, and the rows below keep their places. Script: `scripts_archive/impedance_custom_type/render_type_row.py`.*

**What the value does.** It is real: the stand-in is $Y_\mathrm{in2} = 1/R_\mathrm{in2}$, as for the other types,
without the input's capacitance or the reactance of its ac-coupling capacitor (Section 5.2). It enters only where the
open (series mode) or the load (shunt mode) is not used (Table 3), and in the open's check of Section 5.7, which then
speaks of the resistance "entered for Custom". With every step skipped, the series mode gives

$$
Z = \left(\frac{1}{Z_\mathrm{raw}} - \frac{1}{R_\mathrm{in2}}\right)^{-1}, \qquad Z_\mathrm{raw} = Z_R\,\frac{H_m}{1 - H_m},
\tag{31}
$$

and the shunt mode $Z = (Z_R \parallel R_\mathrm{in2})(1 - H_m)/H_m$. For $Z_R = 100$ Ω and $H_m = 0.5$,
$Z_\mathrm{raw} = 100 \times 0.5/(1 - 0.5) = 100$ Ω. Line's 60 kΩ then gives
$Z = 1/(0.01 - 1.667 \times 10^{-5}) = 100.17$ Ω, and Custom at 12 kΩ gives
$Z = 1/(0.01 - 8.333 \times 10^{-5}) = 100.84$ Ω. A fractional error $\epsilon$ of the value entered changes $Z$ by
about $|Z|/R_\mathrm{in2}$ times $\epsilon$ (Eq. 24): for 12 kΩ wrong by 10 %, $100.84/12000 \times 0.1 = 0.084$ %. A
measured open (series) or load (shunt) finds $Y_\mathrm{in2}$ itself, as a complex admittance at each frequency with
the input's capacitance, and is the more precise. The Fixture tip says so.

**What the gateway keeps.** The setting `input_ohm` is written into the state and into a set's `cfg` once a value has
been entered. While the type is Custom, it is also written into each measurement's settings, the CSV header
("U2's type: custom 12 kΩ") and the trace's information. Presets save and load it. As the user chose, only the type
counts as a setting of the calibration (Section 5.7). A step measured with Custom at one value and used with another
is therefore not marked as measured with other settings, while one measured with Line and used with Custom is.

**What was checked.**

- **The gateway.** Part 5 of `gateway/checks/impedance_check.cpp` adds 13 checks.
  - The stand-in is the value entered for Custom, Line's 60 kΩ when none was entered, and unchanged for Line.
  - With every step skipped, Custom at 1 MΩ gives exactly Instrument's $Z$ in both modes (100.010001 Ω and
    99.990001 Ω for the case above).
  - Custom at 12 kΩ in the series mode gives Eq. (31) within $1.4 \times 10^{-16}$.
  - Through the page's messages: Custom first chosen after Instrument starts at 1 MΩ, 12 kΩ is taken, −5 Ω and 0 Ω are
    refused, and Custom chosen again after Mic keeps 12 kΩ.
- **The page.** `frontend/checks/impedance_page_check.js` adds 10 checks: the field appears with Custom and goes with
  Line, the messages sent, the state's value, a refused and an empty value, and the phantom-power line.
- **The build.** `build.ps1 -RunChecks` from an empty build folder compiled with 0 warnings. All check programs and
  page checks passed, among them `impedance_check` (2117 checks) and `preset_check` (90).

### 9.3 The Sweep panel's messages take room only while they show

Under the Sweep panel's progress bar, the progress line ("Measuring the open: 16 of 31 steps.") was followed by two
reserved message lines. The panel's reply kept two lines even when empty, and the device's other settings kept one line
by its visibility (ui_audit.md, IMP-3 and IMP-15). The user asked that this zone not be kept, since the messages may
move the layout here. Both lines are now hidden while empty. When they show, they take as many lines as their whole
text needs, without cutting it, and the Save buttons and the Snapshot line below move down with them. The progress line
keeps its one line, so that the bar, the progress and the Save buttons stand where they did whenever nothing is said.
The other panels' reply lines (the calibration panel's, the sets', the spot's) and each step's three lines keep their
room as before.

**What was checked.**

- **The page.** `frontend/checks/impedance_page_check.js` checks the Sweep panel's reply when it is shown: it is not
  cut, it grows with its text (class `imp-msg-grow`), and a reply that is not shown leaves the line hidden. The device's
  other settings line is checked shown and hidden. The two checks that held the old reserved lines were changed with
  the behaviour, and all page checks pass.
- **By eye.** `scripts_archive/impedance_custom_type/render_sweep_messages.py` renders the panel in headless Edge, idle,
  measuring with no message, and measuring with a refusal of three lines and a warning of two. The messages wrap whole
  and push the Save buttons down, and without them the buttons stand directly under the progress line.

### 9.4 The uncorrected trace on request, Clear, and spot readings only once settled

The user asked for three small changes, and chose each one's design.

**The uncorrected trace.** The dashed, uncorrected $Z$ on |Z| and Phase is drawn only while the tick Uncorrected is
ticked. The tick sits in the results bar beside Representation and serves both plots. It is off by default and is
kept across reloads, as the page's other remembered controls are. The cursor line names the dashed trace only while it
is drawn. With the tick off and the Thiele–Small fit drawn, the line reads "dashed: T/S fit".

**Clear.** A button Clear removes the device's sweep from the page and from the gateway, with the gateway's existing
`clear` of the role `device`. It first asks "Clear the device's sweep? It is gone unless it was saved or
snapshotted.", and Cancel sends nothing. It can be used while a sweep is shown and none runs. Save result CSV, Save
ZMA, Snapshot and Clear do not fit one line of the 320 px side bar together. So the Sweep panel shows them in two rows,
Save result CSV and Save ZMA first, then Snapshot and Clear side by side.

**Spot readings before the lock-in settles.** The spot measures with two of the lock-in's demodulators, each with four
first-order sections of the time constant $\tau$ set in the Spot panel. Four sections reach 99 % of a step at
$t_{99} = 10.045\,\tau$ (the gamma distribution's quantile; `kSettle99` in `engine/src/lockin.cpp`), the point at which the
engine already reports a demodulator as settled. Fewer time constants would not do. After $5\tau$, four sections still
leave a fraction

$$
\begin{aligned}
e^{-t/\tau}\sum_{k=0}^{3}\frac{(t/\tau)^k}{k!}\bigg|_{t = 5\tau} &= e^{-5}\left(1 + 5 + 12.5 + 20.83\right) \\
&= 0.006738 \times 39.33 = 0.265
\end{aligned} \tag{32}
$$

of a step, 26.5 %. As the user chose, readings before that point are discarded everywhere they would enter.

- **The engine's statistics.** The mean and the standard deviation over the statistics window now take only settled
  outputs, and for a ratio only those whose divisor is settled too, the rule Auto phase already follows. This holds for
  every demodulator, so the Lock-in page's statistics table also shows "-" while a demodulator settles, since the
  mean of no outputs reads 0.
- **The Spot panel.** A reading that is not settled enters neither the strip chart nor the page's CSV, and the table
  shows "-" for its values while the heading says "settling".
- **The spot CSV from the lock-in history.** The gateway notes, for each spot run, the capture indices from the end of
  the run before it up to the run's first settled reading, or up to its last reading when it stopped before settling.
  The CSV leaves those frames out, and its header says so.

The settled point counts from the demodulators' start (Start spot), and from a retune of the reference, as the engine
counts it.

**What was checked.**

- **The engine.** A new part of `engine/diagnostics/dsp_checks.cpp` feeds a tone into a demodulator just set, with four
  poles and $\tau = 50$ ms, so settled after 0.502 s, at 100 outputs per second.
  - At 0.4 s the demodulator is not settled and the statistics hold no output.
  - At 0.8 s they hold 28 outputs, and their mean $X$ lies within 0.22 % of $A/\sqrt{2}$.
  - The check of statistics kept across other demodulators fed 1 s of a tone to a filter of one pole and 1 s, which
    settles only after 4.6 s, so it now feeds 6 s. That reference was changed with the behaviour.
- **The gateway.** Part 6 of `gateway/checks/impedance_check.cpp` gives the service lock-in snapshots of a first spot
  run that settles at index 3000 and a second run that stops unsettled. The first run's frames before 3000 are left
  out and its settled frames kept; the second run's span from the first run's newest index on is left out.
- **The page.** `impedance_page_check.js` checks the tick (off by default, the cursor line without and with it), Clear
  (usable with a sweep shown, sending after OK and nothing after Cancel), and a settling spot reading (not added to the
  strip chart, its table showing "-").
- **The build.** `build.ps1 -RunChecks` compiled with 0 warnings, and every check program and page check passed,
  among them `dsp_checks`, `impedance_check` (2123 checks) and the Lock-in page's checks.
- **By eye.** The results bar and the two rows of buttons were rendered in headless Edge
  (`scripts_archive/impedance_custom_type/render_bar_clear.py`).

### 9.5 The Spot reading folds, and × clears it

The user asked for buttons that close and open the spot measurement's display, and for a button × that clears its
trace. They chose a fold in place, and a clear that also starts the mean again.

**Fold and open.** A button before the Spot reading's title folds the display down to its heading and opens it again,
showing ▾ while open and ▸ while folded. The heading keeps the frequency, the state, Span, Start saving, Save spot CSV
and ×, so a folded reading still says whether it is settled. The choice is kept across reloads in the browser's
storage, as the Thiele–Small panel's open state is.

**×.** The button at the heading's right end clears the readings shown, which empties the strip chart and the page's
own spot CSV of them. It also starts the lock-in's mean and spread of the spot's two demodulators again, so the table's
mean restarts with the chart. The lock-in's recording on disk stays, and so do the other demodulators' statistics:
command 65 now takes a mask of the demodulators whose statistics start again (`iargs[1]`, bit $j$ for demodulator $j$; 0
for every one, as before), and the gateway sends it with the bits of demodulators 7 and 8 (indices 6 and 7) while the
spot runs. Without the spot there are no statistics of the spot to start again, and only the page's readings go. Since
the filters keep running, the outputs that follow are settled and enter the new mean at once.

**What was checked.**

- **The engine.** A new part of `engine/diagnostics/dsp_checks.cpp` runs two demodulators settled for 2 s, each
  holding its 1 s window of 100 outputs. Starting the statistics of the second again empties its window and keeps the
  first's 100.
- **The gateway.** `gateway/checks/impedance_check.cpp`, part 6, checks that `spot_clear` with the spot on sends one
  command, code 65 with `iargs` 1 and the mask $2^6 + 2^7 = 192$, and that it sends none without the spot.
- **The page.** `impedance_page_check.js` checks that the display is open at the start, folds with the right arrow, and
  opens again. It also checks that × empties the strip chart and sends `spot_clear`.
- **The build.** `build.ps1 -RunChecks` compiled with 0 warnings, and every check program and page check passed.
- **By eye.** `scripts_archive/impedance_custom_type/render_spot_fold.py` renders the heading open and folded in headless
  Edge.

### 9.6 The device's sweep drawn as it measures

The FRA page draws a stepped sweep point by point while it measures; the Impedance page drew its device's sweep only
once the run completed. The data were already there. The engine publishes the stepped table after each step, marked
partial while the run measures, and the gateway sends each partial table to the FRA page. For a run the Impedance page
started, though, it passed only the complete result to the impedance service. The user asked for the FRA's behaviour
on the Impedance page and agreed to the choices proposed.

**The gateway.** A partial stepped result of a run the Impedance page started now goes to the impedance service too
(`impedance_on_fra_partial`, called from `gateway/src/fra.cpp`). Only the device's sweep is taken, and only from the run
this page started with the inputs it asked for. Its points so far are corrected with the calibration in force, exactly
as a complete sweep is, since one function now builds the `impedance_result` message for both. They are sent with
`"partial": true` and stored nowhere. The stored sweep is replaced only when the run completes, so Save result CSV, Save
ZMA, Clear, the Thiele–Small captures, the Files page's trace and a page that opens later all keep the last complete
sweep. A partial table comes after each step, and at most every $2.5 \times 10^{-4}$ s per column for a large one (the
FRA part's limit). Correcting it costs a few hundred points at most, well under a millisecond.

**The page.** A partial result replaces the plots at the sweep's first point and fills them in. Until that first point
the previous sweep stays, as on the FRA page. While the result is partial, the frequency axis spans the band set for the
sweep, Start to Stop, so that the axes do not rescale with every point. The result bar says "measuring: $k$ of $n$
points" while the run measures. After Cancel or a failure it says "incomplete: $k$ points; Save, ZMA and T/S keep the
last complete sweep", and the partial points stay drawn. Save result CSV, Save ZMA, Clear and the T/S captures wait for
a complete sweep. The calibration's steps (thru, open, short and load) keep their progress line only, since the page
has no plot of a step's own reading.

**What was checked.**

- **The gateway.** Part 7 of `gateway/checks/impedance_check.cpp` first stores a complete device sweep, then starts
  another run.
  - A partial result of another run sends nothing.
  - The running sweep's partial result of two points goes out marked partial with its run and its two frequencies, and
    leaves the first sweep stored unchanged.
  - The run's complete result of three points then replaces it, without the mark.
- **The page.** `impedance_page_check.js` checks a partial sweep while it measures: the bar reads "Run 9 · measuring: 2
  of 31 points", Save result CSV, Save ZMA and Clear are greyed, and the plots span 20 Hz to 20 kHz, the band set. It
  also checks that a cancelled run's bar says incomplete, and that the complete sweep that follows names its run and
  time and makes Save usable.
- **The build.** `build.ps1 -RunChecks` compiled with 0 warnings, and every check program and page check passed,
  among them `fra_check`, `fra_page_check` and `impedance_check` (2136 checks).
- **Not checked.** The call from `fra.cpp` is not run by a check, since `fra_check` does not drive the impedance service.
  Nor has a sweep been watched on the real page.

### 9.7 Each point dwells by its own frequency, as on the FRA page

The FRA's stepped sine now works out each point's dwell from that point's own frequency (framework_plan.md, Section
90). The user asked that this apply to the impedance measurement too, and that it be verified. It does, with no change
to this page or its gateway service, because the engine applies the rule to every stepped-sine run, whichever page
starts it. This section gives the path, what the rule changes for the page's default sweep, and the checks.

**The sweeps take the rule through the shared command.** Every sweep this page runs, the device's and those of the
thru, the open, the short and the load, is started by `measure` in `gateway/src/impedance.cpp` with command 70, the
FRA's stepped sine. It passes the Sweep panel's Start, Stop, Log-spaced points, Settle and Minimum dwell, $U_2$ as the
response, $U_1$ as the reference input, and normalization off. The engine works out the steps from those arguments
alone (`prepare_steps`, `engine/src/fra_run.cpp`), so point $k$ of an impedance sweep dwells

$$
T_k = \max\!\left(T_\mathrm{min},\ \frac{16}{f_k}\right), \tag{33}
$$

with $T_\mathrm{min}$ the Minimum dwell and $f_k$ the point's frequency (framework_plan.md, Eq. 335). With a reference
input the engine reads each step's window on both inputs over that step's own dwell, for $H_1$, $H_2$, the coherence's
four segments and the SNR. The spot reading is not a sweep: it reads one frequency with the lock-in's demodulators and
its own time constant, so the rule does not concern it. The settings recorded with a calibration step and a set, and
the comparison that marks a step measured with settings other than the present ones (`differs`), leave the dwell out,
so nothing there assumed one dwell per run. The page's result bar gives the dwell after the run, as the FRA page's
result line does (Section 9.8).

**The default sweep takes less than half the time.** The page's default sweep runs from 20 Hz to 20 kHz in 31 points,
with Settle 70 ms and Minimum dwell 240 ms. Before, every point dwelt 16 periods of the lowest frequency,
$16/20\ \mathrm{Hz} = 0.8$ s. Now Eq. (33) gives 0.8 s at 20 Hz, 0.635 s at 25.2 Hz, 0.505 s at 31.7 Hz, 0.401 s at
39.9 Hz, 0.318 s at 50.2 Hz and 0.253 s at 63.2 Hz, and 240 ms at the 25 points from 79.6 Hz up, those at or above
$16/0.24\ \mathrm{s} = 66.7$ Hz; the dwells add up to 8.913 s. A run lasts its prelude, the 0.35 s pilot and 0.10 s of
silence, plus per point the Settle, the 5 ms ramp, the 20 ms gap and the dwell (framework_plan.md, Eqs. 336 and 337),
so

$$
T_\mathrm{run,\,before} = 0.45\ \mathrm{s} + 31 \times (0.095\ \mathrm{s} + 0.8\ \mathrm{s}) = 28.20\ \mathrm{s},
$$

$$
T_\mathrm{run} = 0.45\ \mathrm{s} + 31 \times 0.095\ \mathrm{s} + 8.913\ \mathrm{s} = 12.31\ \mathrm{s}.
$$

A full calibration with the device's sweep is five such runs, the thru, the open, the short, the load and the device:
$5 \times 28.20 = 141.0$ s before and $5 \times 12.31 = 61.6$ s now.

**The noise budget of Section 6 now holds as written.** Eq. (19) gives a point's noise bandwidth from its dwell, the
stepped sine's four Hann windows of a quarter of it each. With each point's own dwell,

$$
B_k = \frac{1.5}{T_k}, \tag{34}
$$

and Eq. (21)'s noise ratio becomes, with $e_n = 208\ \mathrm{nV/\sqrt{Hz}}$ (Eq. 20) and $|U_1| = 1$ V rms,

$$
\rho_k = \frac{e_n \sqrt{B_k}}{|U_1|}. \tag{35}
$$

Section 6 worked out Eq. (21) for the default dwell of 240 ms: $B = 6.25$ Hz and $\rho = 5.2 \times 10^{-7}$. Under the
rule before, the default sweep dwelt 0.8 s at every point, so its noise lay below that budget at every point:
$B = 1.5/0.8\ \mathrm{s} = 1.875$ Hz and
$\rho = 208\ \mathrm{nV/\sqrt{Hz}} \times \sqrt{1.875\ \mathrm{Hz}}\,/\,1\ \mathrm{V} = 2.85 \times 10^{-7}$. Now the 25
points at 240 ms have exactly Eq. (21)'s 6.25 Hz and $5.2 \times 10^{-7}$, and the six below 66.7 Hz lie between, from
$2.85 \times 10^{-7}$ at 20 Hz to $5.06 \times 10^{-7}$ at 63.2 Hz (Figure 15). A point's SNR changes by
$10 \log_{10}(T_k / 0.8\ \mathrm{s})$ dB, which is $10 \log_{10}(0.24/0.8) = -5.23$ dB at the 25 points at 240 ms.
Section 6's conclusion stands, since it was drawn at $\rho = 5.2 \times 10^{-7}$: noise stays far below the other terms
over four decades of $|Z|/R$. Setting the Minimum dwell to 800 ms gives every point the lower noise of before, in the
time of before.

![Figure 15](figures/impedance_dwell.png)

*Figure 15. The noise ratio $\rho_k$ of Eq. (35) at each point of the page's default sweep (20 Hz to 20 kHz, 31 points,
Minimum dwell 240 ms; $e_n = 208\ \mathrm{nV/\sqrt{Hz}}$, $|U_1| = 1$ V): before, every point dwelt 0.8 s, 16 periods
of 20 Hz; now each dwells by Eq. (33). From `scripts_archive/fig_impedance_dwell.py`.*

**What was checked.**

- **The engine.** "FRA dwell per point" in `engine/diagnostics/dsp_checks.cpp` plays, after the run with one input of
  framework_plan.md Section 90.6, the same run with a reference input, as this page runs its sweeps. It goes through
  the loop of a device of gain 0.5 and a delay of 137 frames, from 20 Hz to 2 kHz in 5 points with Minimum dwell
  240 ms, so that 20 Hz dwells 0.8 s, 63.2 Hz 0.253 s and the three others 240 ms.
  - $H_1$ is 0.5 within $7.1 \times 10^{-8}$ dB and 0° at every point, and the coherence is 1.
  - Both inputs carry the same signal, so $H_1$ and the coherence would come out right on any window. The THD, which
    reads the response against the step's generated tone, was read at all 5 points and is at most $-154.5$ dBc, so each
    window held its own tone at full level.
  - The result gives 0.24 s and 0.8 s as the shortest and longest dwell, and the output ends where the dwells put it.
  - All 762 checks pass.
- **The gateway.** `gateway/checks/impedance_check.cpp` compares each command the impedance service sends with its
  reference. Every sweep sends command 70 with the Minimum dwell, 0.24 s, as its fifth argument, $U_2$ (input 2) as the
  response and $U_1$ (input 1) as the reference. The per-point rule leaves that unchanged, and all 2136 checks pass.
- **The tip.** The "At the cursor" tip now says that the window lasts the Minimum dwell or 16 periods of the step's
  own frequency, no longer of Start (Hz). `impedance_page_check.js` passes.
- **Not tried live:** a sweep of the fixture on the device.

### 9.8 The result bar gives the dwell

With the dwell worked out for each point (Section 9.7), the points of one sweep may dwell differently, and the FRA
page's result line says how long ("240 ms/point", or "240–1600 ms/point" where the dwells differ). The user asked for
the same on this page's result bar.

**What the bar says.** After the run, the bar gives the dwell as the FRA page does: one value where every point dwelt
the same to the millisecond, and the shortest and the longest joined by an en dash where they differ. For the default
sweep of Section 9.7 it reads "Run 12 at 14:05:31 · 240–800 ms/point · series mode · R 100.0 Ω · corrected with thru,
open, short", and while that sweep measures "Run 12 · 240–800 ms/point · measuring: 5 of 31 points · …". The range is
the whole run's from its first point on, since the engine works out every step's dwell before the run starts. The bar
is one line cut with an ellipsis, with its full text in its title, so the longer text moves nothing. A sweep whose dwell
is not known gives none; every sweep measured now has it.

**How it gets there.** The gateway's FRA part passes the result's shortest and longest point's dwell, as it sends them
in `fra_result`, to the impedance service with each partial and complete result of a run this page started
(`impedance_on_fra_partial`, `impedance_on_fra_result` in `gateway/src/impedance.cpp`). The device's sweep keeps them
with its points, and `impedance_result` carries them as `dwell_ms` and `dwell_max_ms` (interfaces.md, Section 8). The
page writes them with `dwellText` in `frontend/web/impedance.js`, by the FRA page's rule. The CSV's header and the
saved sets do not carry the dwell.

**What was checked.**

- **The gateway.** Part 7 of `gateway/checks/impedance_check.cpp`: the first sweep, stored without a dwell, has neither
  `dwell_ms` nor `dwell_max_ms`; the device run's partial result gives 240 and 800 ms; the complete result, stored,
  gives 240 and 800 ms. All 2141 checks pass.
- **The page.** `impedance_page_check.js`: a sweep without `dwell_ms` shows no dwell; with 240 and 800 ms the bar reads
  "Run 10 · 240–800 ms/point · measuring: 2 of 31 points" while it measures, and "Run 10 at hh:mm:ss · 240–800 ms/point
  · series mode · …" once complete; with 240 and 240.2 ms it reads "240 ms/point". The checks that follow find the bar
  as before. All 27 page checks pass.
- **The build.** `build.ps1 -Checks -RunChecks`: every engine diagnostic, gateway check program and page check passes,
  with no compiler warning.
- **Not tried live:** a sweep on the real page.

## 10. Decisions

Decided by the owner: the first version offers the series and the shunt mode of the series pair (Section 4.1); the
impedance analyser gets a page of its own that reuses the FRA page's code (Section 8); and any calibration step may be
skipped, with the correction's equation shown and the skipped terms greyed out, rendered statically from KaTeX, and a
warning for each (Section 8.1); the ratio window is LIMP's, $|Z|/R$ from 0.01 to 100, and the coherence limit is 0.9; the first version is steps I1 to I5 of Table 4. Still open:

1. **The options.** Whether the balanced fixture of Section 4.2 and the current-to-voltage board of Section 4.3 come
   later or not at all.
2. **Reference resistors.** Which decades to support and suggest, and whether the page asks for a measured value of
   $R$ or takes a nominal one (the load standard corrects a nominal $R$, but only if the load itself is known).
3. **The other flag limits.** The build runs with starting settings (`LIMITS` in `impedance.py`), each a trade
   between flagging usable points and passing doubtful ones:
   - **Suppression:** $Q$ or $D$ above 10 flags the representation's values; a lower limit flags more lossy parts.
   - **Strong compensation:** $|Z - Z_m|/|Z|$ above 0.5; a lower limit flags every point the leads or the strays
     change noticeably.
   - **Near a standard:** $|Z|$ within a factor 10 of the short's $|Z_L|$ (or of the open's $1/|Y_p|$ in the shunt
     mode); a larger factor flags more of the low (or high) end.
   - **Input loading (series mode):** $|Z|\,|Y_\mathrm{sh}|$ above 0.1.
   - **Band edge:** below 20 Hz, and above 0.4 of the sample rate; the inputs' measured high-pass corner would replace
     the first.
4. **The checks of each step (Section 5.7).** Whether a step outside its expected size is refused, as the plan said, or
   kept with a warning, as built; and the expected sizes, now starting settings (`CHECKS` in `impedance.py`): the thru
   within 2 dB, the open's input resistance within a factor 3 of the stated one (series mode), $|Z_L|$ below 1 Ω, $R'$
   within 5 % of $R$ (series mode) or within 30 % of $R \parallel R_\mathrm{in2}$ (shunt mode).
5. **Thiele–Small parameters** (step I6), and the options of item 1 (step I7).
6. **Where the working calibration is kept, and the set's file as the exchange format.** As built (Section 9.1), the
   measured steps live in the gateway's memory until they are saved as a set. The suggestion is that the gateway also
   writes them, in the set's format, to a file of its own in the data folder after each step measured, cleared or
   loaded, and reads that file back at its start, so that a restart keeps the steps with their ages; the Calibration
   page's calibration already comes back that way, from `calibration/current.txt` in the data folder
   (`gateway/src/calibration.cpp`; `framework_plan.md`, Section 86.3, Table 194). A copy in the
   browser's storage is not suggested, for three reasons. The correction is computed in the gateway, which every page
   and browser shares, so a copy in one browser would have to be sent back to the gateway, as Import does now. A
   browser keeps its storage per origin, so `localhost`, `127.0.0.1`, another port or another computer on the network
   (`framework_plan.md`, Section 79) would each hold a different calibration. And clearing a browser's site data would
   remove a calibration without a word. The set's JSON (`format` `soundcard-impedance-calibration`, `version` 1;
   `interfaces.md`, Section 13.1) is already the export and import format. `calibration_file_format.md` now specifies
   it as built, together with the Calibration page's file: the units and types of each field (frequencies in Hz, the
   measured ratio $H$ as real and imaginary parts, times in seconds since 1970), how Load, Import and Save read and
   write it (Load refuses a newer version, while Import checks only the format and keeps the file), and how a later
   version may extend it. Whether the sets should stay in one place when the data folder changes is open as well.

## References

- [A7] ARTA, LIMP user manual (local copy `../sources/arta/LIMP-user-manual.pdf`): §2.1, p. 4, Fig. 2.1 (circuit and
  $Z = R/(U_1/U_2 - 1)$); §2.2, p. 4 (stepped sine preferred); §4.7, pp. 27–28, Fig. 4.22 (the circuit with the inputs'
  impedance and the gain ratio, and the open calibration).
- [A8] ARTA, LIMP user manual, version 1.9.8, December 2024 (local copy
  `../sources/impedance/arta/LIMP-user-manual_v1.9.8.pdf`): p. 5 (stepped sine against multitone); p. 7 (drive level,
  noise, the resistor by output); p. 9, Figs. 3.1–3.3 (the setups and the protected voltage probe); pp. 26–27
  (calibrating above 0.2 dB, rejecting above 3 dB, entering $R \parallel R_\mathrm{in}$); p. 29 (the error without
  $R_\mathrm{in}$, the range $R/100$ to $100\,R$, cable compensation); p. 45 (0.1 dB of mismatch can make a capacitor read
  as an inductor). https://www.artalabs.hr/download/LIMP-user-manual.pdf
- [R13] REW help, "Impedance Measurement" (local copy `../sources/rew/betahelp/impedancemeasurement.html`).
  https://www.roomeqwizard.com/betahelp/help/html/impedancemeasurement.html
- [Q2] QuantAsylum, QA40x wiki, "Speaker Impedance Testing" (local copy
  `../sources/parity/qa40x/wiki_clone/wiki/Speaker-Impedance-Testing.md`).
  https://github.com/QuantAsylum/QA40x/wiki/Speaker-Impedance-Testing
- [Z1] Zurich Instruments, MFIA User Manual, "Signal Processing Basics": "Impedance and its Measurement" (Figs. 1–2),
  "Test Fixtures and Compensation" (Fig. 3), "Which Compensation Method?" (Table 1) (local copy
  `../sources/impedance/zi/mfia_signal_processing_basics.html`).
  https://docs.zhinst.com/mfia_user_manual/signal_processing_basics.html
- [Z2] Zurich Instruments, MFIA User Manual, "Impedance Analyzer Tab": Fig. 2 (the tab with its circuit diagram),
  Tables 2–5 (confidence indicators, settings, compensation) (local copy
  `../sources/impedance/zi/mfia_impedance_analyzer_tab.html`).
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
  `../sources/interfaces/scarlett_2i2_4th_gen_user_guide_v4-pdf-en.pdf`): Specifications, p. 43 (input impedances by
  type, output impedances and levels); p. 44 (the 48V phantom-power switch; the line and headphone outputs share one
  feed).
- [S2] AV Watch (K. Fujimoto), the Scarlett 2i2 4th Gen measured with RightMark Audio Analyzer 6.4.5 Pro in an
  external loopback from line output to line input, 24 March 2025: crosstalk at 48 kHz and the noise level at 192 kHz.
  https://av.watch.impress.co.jp/docs/series/dal/1672230.html
- [IF3] Cirrus Logic, CS5381 data sheet DS563F3 (Oct 2021), p. 6, Analog Characteristics (interchannel gain mismatch
  0.1 dB, gain drift ±100 ppm/°C, full scale 1.13 $V_A$, CMRR 100 dB, all typical) (local copy
  `../sources/interfaces/CS5381_F3.pdf`). https://statics.cirrus.com/pubs/proDatasheet/CS5381_F3.pdf
