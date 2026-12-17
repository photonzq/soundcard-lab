"""The Impedance, Calibration and Filters pages' information tips written again (interfaces.md, Section 9.3): every
symbol defined in the tip and named by the control that sets it, with its unit, the facts checked against
impedance.js, impedance_equations.js, calibration.js, filters.js and coeffparse.js, the gateway's impedance.cpp,
impedance_calc.cpp, ts_params.cpp, calibration.cpp, calibration_calc.cpp, fra.cpp, input_filter.cpp and
coeff_import.cpp, and the engine's fra.cpp and fra_run.cpp. Where a tip said something the code does not do, the text
follows the code: the reference resistor's value also gives the raw trace, the ratio flag and the load's check; a
calibration set restores every fixture and sweep setting; "near a standard" also flags the shunt mode's open; the
Thiele-Small fit adds its LR-2 branch only where it helps, and the 3-point extraction estimates R_e; only a curve
file's Sensitivity line sets the full-scale level; the equaliser's phase is drawn without the curve's; the coefficient
files' types. #imp-phantom-help stays as it was. Prose with LaTeX, converted by info_tips_apply.py. TIPS maps (page, id)
to the text; JS lists the tips that scripts write at run time, as (file under frontend/web, old string, new string).
The Impedance page's definitions and warnings (#imp-defs-help, #imp-warn-help) come from
frontend/tools/make_impedance_equations.js, which this module edits too ("../tools/make_impedance_equations.js"); the
generated frontend/web/impedance_equations.js changes only when that generator is run again with KaTeX."""

TIPS = {}

# ---- impedance.html ------------------------------------------------------------------------------------------------

TIPS["impedance.html", "imp-fixture-help"] = r"""A reference resistor $R$ (Reference resistor R) in series with the device, driven with the stepped sine from the
outputs ticked under Stimulus outputs, at the peak level Stimulus peak (dBFS). The input chosen as U1 input reads the
driven end; the one chosen as U2 input reads the node between $R$ and the device. With Mode Series (low Z) the device
goes to ground, for impedances below $R$; with Shunt (high Z) $R$ goes to ground, for impedances above $R$. Each probe
connects at the device's clip, and every ground meets at one point. At each test frequency $f$ (Hz) the measured ratio
is $H_m=U_2/U_1$, the stepped sine's $H_1=\sum_m X_m^{*}Y_m/\sum_m|X_m|^2$, with $X_m$ and $Y_m$ the complex amplitudes
of the tone fitted to U1 and U2 in each of four equal parts of the step's measuring window; with the Calibration page's
Compensation on and an equaliser on U1 or U2, it is multiplied by $E_2/E_1$, the responses of the equalisers of U2 and
U1. Before the calibration
$$Z=Z_R\frac{H_m}{1-H_m}\ \mathrm{(series)},\qquad Z=Z_R\frac{1-H_m}{H_m}\ \mathrm{(shunt)},$$
with $Z_R$ the reference as entered: $R$ (alone), $R/(1+j\omega RC)$ (∥ C, $C$ in pF) or $R+j\omega L$ (+ L, $L$ in
nH), $R$ in Ω and $\omega=2\pi f$. This is the dashed, uncorrected trace on |Z| and Phase. Input U2's type does not
correct $Z$: its stated resistance $R_\mathrm{in2}$ (Mic 3 kΩ, Line 60 kΩ, Instrument 1 MΩ), or with Custom the
resistance entered in Ω beside the list, stands in, as the input's loading $1/R_\mathrm{in2}$, for the Open (series)
or the Load (shunt) while that step is not used, skipped or not yet measured. Custom's value is real, without the
input's capacitance, and serves for reference: measuring the Open (series) or the Load (shunt) finds U2's input
itself, its capacitance included, and is the more precise. Custom starts at the resistance of the type chosen before
it, and a change of the value alone does not mark the calibration's steps as measured with other settings."""

TIPS["impedance.html", "imp-r-help"] = r"""$R$ is the resistance typed here, in Ω; the list beside it adds a capacitance $C$ in pF across it (∥ C) or an
inductance $L$ in nH in series (+ L), or neither (alone): $Z_R=R$, $R/(1+j\omega RC)$ or $R+j\omega L$, with
$\omega=2\pi f$ at each test frequency $f$. $Z_R$ always gives the dashed, uncorrected trace, and $R$ the ratio flag
($|Z|/R$ below 0.01 or above 100). In the correction $Z_R$ stands in for the effective reference $R'$ only while the
Load step is not used (skipped or not yet measured): $R'=Z_R$ in the series mode, $R'=Z_R\parallel R_\mathrm{in2}$ in
the shunt mode, $R_\mathrm{in2}$ the resistance Input U2's type states. With the Load used, $R'$ is solved from the
Load standard Z_std instead; $Z_R$ then only picks the nearer of two roots in the series mode when the Open is not
used, and $R$ checks the Load: an $|R'|$ more than 5 % from $R$ (series), or 30 % from $R\parallel R_\mathrm{in2}$
(shunt), is reported on the Load's row."""

TIPS["impedance.html", "imp-spot-help"] = r"""Start spot plays tone 1 at Frequency (Hz) on the outputs ticked under Stimulus outputs, at Stimulus peak (dBFS), and
sets two lock-in demodulators on it, each a four-pole low-pass of time constant $\tau$, the Time constant (s) set here:
8 on U1 input and 7 on U2 input, 7 giving its ratio to 8, $H_m=U_2/U_1$, continuously. The ratio is corrected like a
sweep point, with the calibration steps interpolated at the tone's frequency as Interpolation in log f sets, and
flagged as a sweep point is, without the coherence. The table gives each quantity from the latest ratio (now) and from
the ratio's mean over the lock-in's statistics window (mean), which is the Lock-in page's strip-chart Time span (s),
30 s unless changed there; the heading names it. Beside |Z| is the spread in Ω,
$$\left|\frac{dZ}{dH_m}\right|\sqrt{\sigma_X^2+\sigma_Y^2},$$
$\sigma_X$ and $\sigma_Y$ the standard deviations of the ratio's real and imaginary parts over that window: the scatter
of single readings carried to $Z$ to first order, not the uncertainty of the mean. Strip chart draws the chosen
quantity's now values over the Span. The lock-in page shows demodulators 7 and 8 while this runs."""

TIPS["impedance.html", "imp-rep-help"] = r"""With the corrected impedance $Z=R_s+jX_s$, its admittance $Y=1/Z=G_p+jB_p$ and $\omega=2\pi f$, $f$ the test frequency
in Hz:
$$C_s=-\frac{1}{\omega X_s},\qquad L_s=\frac{X_s}{\omega},\qquad R_p=\frac{1}{G_p},\qquad C_p=\frac{B_p}{\omega},\qquad L_p=-\frac{1}{\omega B_p},$$
$$Q=\frac{|X_s|}{R_s}=\frac{|B_p|}{G_p},\qquad D=\frac{1}{Q},$$
with $R_s$, $X_s$ and $R_p$ in Ω, $G_p$ and $B_p$ in S, capacitances in F, inductances in H, and $Q$ and $D$ without
unit. Representation chooses the pair drawn in the two plots under Phase, from Rs and Xs to Gp and Bp; At the cursor
lists them all. Series values (s) model the device as a resistor in series with a capacitor or an inductor, parallel
values (p) as the two in parallel; both describe the same $Z$ at each frequency. A capacitor reads a positive $C$ and a
negative $L$, an inductor the reverse; the phase $\mathrm{arg}\,Z$, in degrees under Phase, is positive for an
inductive device. $Q$ and $D$ take the sign of $R_s$."""

TIPS["impedance.html", "imp-coherence-help"] = r"""A click on a plot pins the cursor, so that these values stay when the pointer leaves and can be copied; another click
releases it. The table gives the corrected impedance $Z=R_s+jX_s$ at the cursor's test frequency $f$ in every
representation, the coherence $\gamma^2$ and the point's flags. The magnitude-squared coherence $\gamma^2$ at each test
frequency comes from the stepped sine. The step's measuring window, which starts Settle (ms) after the step and lasts
Minimum dwell (ms) or 16 periods of the step's own frequency, whichever is longer, is cut into $M=4$ equal segments. In segment $m$
the engine fits each input, with Hann weights, to $A\sin(\varphi(n)+\theta)$, with $n$ the sample and $\varphi(n)$ the
exact phase of the test tone, and takes the complex amplitude $Ae^{i\theta}$ (FS): $X_m$ for U1 input, the driven
end, as the reference, and $Y_m$ for U2 input, the node between R and the device. From the sums over the segments
$$G_{xx}=\sum_{m=1}^{M}|X_m|^2,\qquad G_{yy}=\sum_{m=1}^{M}|Y_m|^2,\qquad G_{xy}=\sum_{m=1}^{M}X_m^{*}Y_m$$
$$\gamma^2(f)=\frac{|G_{xy}|^2}{G_{xx}G_{yy}}=\frac{H_1}{H_2},\qquad H_1=\frac{G_{xy}}{G_{xx}},\qquad H_2=\frac{G_{yy}}{G_{xy}^{*}}$$
it lies between 0 and 1 (the Cauchy–Schwarz inequality); $H_1$ is the measured ratio $H_m$. It is 1 when
$Y_m=HX_m$ in every segment, a fixed linear response $H$; noise on either input, distortion or a drift within the step
lowers it. With only four segments the estimate is biased upwards: two unrelated signals give $\gamma^2\approx 1/M=0.25$
on average, so only values well above 0.25 show a relation. The flags, with limits fixed in the program, $R$ the
resistance of Reference resistor R in Ω and $Z_\mathrm{raw}$ the uncorrected impedance of the dashed trace: ratio,
$|Z|/R$ below 0.01 or above 100; no signal, $Z$ without a value, the stepped sine having none at that step; coherence,
$\gamma^2$ below 0.9; suppression, $|X_s|/|R_s|$ or $|R_s|/|X_s|$ above 10, where the smaller of the pair is poorly
determined (marked on the representation's plots only); strong compensation, $|Z-Z_\mathrm{raw}|/|Z|>0.5$; near a
standard, $|Z|<10|Z_L|$, $Z_L$ the impedance the Short found in series with the device, or in the shunt mode also
$|Z|\,|Y_p|>0.1$, $Y_p$ the stray admittance the Open found across the clips; input loading (series mode),
$|Z|\,|Y_\mathrm{sh}|>0.1$, $Y_\mathrm{sh}$ the admittance from U2's node to ground that the Open found, or
$1/R_\mathrm{in2}$ of Input U2's type while the Open is not used; band edge, $f$ below 20 Hz or above $0.4f_s$, $f_s$
the sample rate of the device's sweep; outside the calibration, $f$ outside the frequency range of a step in use, whose
end value is then held; negative resistance, $R_s<0$. Points with a flag are drawn as open circles."""

TIPS["impedance.html", "imp-cal-help"] = r"""Each step is a sweep with the same settings as the device's (the Sweep panel's and the Fixture panel's), started by
Measure on its row, with the fixture as the row says: Thru, U2's probe on U1's node; Open, the clips open with the
leads in place; Short, the clips joined by a short wire; Load, the Load standard $Z_\mathrm{std}$ at the clips. The
Thru finds $H_\mathrm{thru}$, the ratio of U2 to U1 on one node: the channels' gain and phase ratio. The Open, the
Short and the Load solve for the fixture's parameters in the equation below: the admittance beside the device
($Y_\mathrm{sh}$ from U2's node to ground in the series mode, $Y_p$ across the clips in the shunt mode), the impedance
$Z_L$ in series with the device, and the effective reference $R'$ in place of $R$, the Reference resistor. Each step
in use shows its parameter at 1 kHz on its row. A step's readings are interpolated onto the device's frequencies in
log f, linearly or by PCHIP as Interpolation in log f sets, and held at the step's end values outside its range. A
step whose box is cleared is skipped: its term is then greyed in the equation, a stand-in takes its place
($H_\mathrm{thru}=1$; $Y_\mathrm{sh}=1/R_\mathrm{in2}$ or $Y_p=0$; $Z_L=0$; $R'=R$ as entered with its C or L, or
$R\parallel R_\mathrm{in2}$ in the shunt mode, $R_\mathrm{in2}$ the resistance Input U2's type states), and the
warning line below says what the result does not account for. Until a step is measured, its stand-in takes its place
in the same way. A step whose parameter lies far from its expected size is kept, with the reason on its row, the
limits being fixed in the program: the Thru's gain beyond ±2 dB; in the series mode the Open's
$1/\mathrm{Re}\,Y_\mathrm{sh}$ beyond a factor 3 from $R_\mathrm{in2}$; the Short's $|Z_L|$ above 1 Ω; the Load's
$|R'|$ more than 5 % from $R$ (series) or 30 % from $R\parallel R_\mathrm{in2}$ (shunt); each the median over the
step's frequencies. An Open or a Short is refused when, against the other one measured in the same mode, the Short's
median $|H_m|$ is not the smaller (series) or the Open's is not (shunt): U1 and U2 are swapped or the mode is
wrong."""

TIPS["impedance.html", "imp-std-help"] = r"""The load standard's measured resistance $R_\mathrm{std}$ in Ω, with the list beside it adding a capacitance $C$ in pF
across it (∥ C) or an inductance $L$ in nH in series (+ L), or neither (alone): $Z_\mathrm{std}=R_\mathrm{std}$,
$R_\mathrm{std}/(1+j\omega R_\mathrm{std}C)$ or $R_\mathrm{std}+j\omega L$, with $\omega=2\pi f$ at each test frequency
$f$. With the Load step used, the effective reference $R'$ is solved from it, so every corrected result is scaled to
it; while the Load is not used, it is not used either."""

TIPS["impedance.html", "imp-sets-help"] = r"""A set holds the steps' readings, each with the settings it was measured with, and the page's fixture and sweep
settings when saved: Mode, U1 input, U2 input, Input U2's type, Stimulus outputs, Stimulus peak (dBFS), Start (Hz),
Stop (Hz), Log-spaced points, Settle (ms), Minimum dwell (ms), Reference resistor R and Load standard Z_std as entered,
the steps' boxes and Interpolation in log f, with its Name and Comment. It is kept in the data folder's impedance_sets
folder. Load restores them all and marks on each step's row a setting it was measured with that differs from the
present one; with Keep the present thru ticked it loads the Open, the Short and the Load only and keeps the Thru
measured now, since the thru belongs to the interface."""

TIPS["impedance.html", "imp-ts-help"] = r"""Extracts loudspeaker Thiele–Small parameters from the corrected impedance $Z$ of device sweeps: Use sweep on a row
takes the latest sweep as that row's, Free-air or the second sweep of Method, and Clear drops it. The free-air sweep
gives $R_e$ (Re), the voice coil's DC resistance; $f_s$ (fs), the resonance, where $|Z|$ peaks at $Z_\mathrm{max}$
(Zmax); $Q_\mathrm{ms}$, $Q_\mathrm{es}$ and $Q_\mathrm{ts}=Q_\mathrm{ms}Q_\mathrm{es}/(Q_\mathrm{ms}+Q_\mathrm{es})$,
the mechanical, electrical and total Q; $L_e$ (Le), the voice coil's inductance; and EBP $=f_s/Q_\mathrm{es}$. With
Extraction Complex model fit, $R_e$, $f_s$, $Q_\mathrm{ms}$, $R_\mathrm{es}$ and $L_e$ are fitted by least squares to
every point with a value, each residual divided by $|Z|$,
$$Z(j\omega)=R_e+j\omega L_e+\frac{R_\mathrm{es}}{1+jQ_\mathrm{ms}\left(\frac{f}{f_s}-\frac{f_s}{f}\right)},$$
$f$ the frequency, $\omega=2\pi f$ and $R_\mathrm{es}=R_eQ_\mathrm{ms}/Q_\mathrm{es}$, the motional resistance; where
the sweep reaches $5f_s$ the LR-2 branch $j\omega L_2R_2/(R_2+j\omega L_2)$ (L2, R2) is added and kept if it lowers the
misfit. Fit RMS is $100\sqrt{\langle|Z_\mathrm{model}-Z|^2/|Z|^2\rangle}$ %. 3-point algebraic, and a model fit that
fails, finds $f_1<f_s<f_2$ where $|Z|=\sqrt{R_eZ_\mathrm{max}}$ and takes $Q_\mathrm{ms}=f_s\sqrt{r_0}/(f_2-f_1)$ and
$Q_\mathrm{es}=Q_\mathrm{ms}/(r_0-1)$ with $r_0=Z_\mathrm{max}/R_e$, and $L_e$ as Le (1 kHz), $\mathrm{Im}\,Z/\omega$
at 1 kHz. DC resistance Re (Ω) holds $R_e$ fixed; left blank, $R_e$ is fitted (model) or taken as the smallest
$\mathrm{Re}\,Z$ below $10f_s$ or 1 kHz (3-point), so a DC multimeter's value is recommended. For $M_\mathrm{ms}$,
$C_\mathrm{ms}$ and $R_\mathrm{ms}$, the moving mass, the suspension's compliance and its mechanical resistance,
$V_\mathrm{as}$, the air volume of that compliance, $Bl$, the force factor, $\eta_0$, the reference efficiency, and the
sensitivity, choose Method Added mass (stick a known mass $M_\mathrm{add}$, Added mass Madd (g), to the cone to lower
$f_s$ by 20–50 %) or Closed box (mount in a sealed test box of net volume $V_b$, Test box volume Vb (L)) and capture a
second sweep, whose resonance is $f_s'$ (fs') or $f_c$ (fc) and whose $Q_\mathrm{es}$ is $Q_\mathrm{es}'$ or
$Q_\mathrm{ec}$. Added mass: $M_\mathrm{ms}=M_\mathrm{add}/\left((f_s/f_s')^2-1\right)$,
$C_\mathrm{ms}=1/\left((2\pi f_s)^2M_\mathrm{ms}\right)$, $V_\mathrm{as}=\rho_0c_0^2S_d^2C_\mathrm{ms}$, and ΔCms
$=100\left(f_s'Q_\mathrm{es}'/(f_sQ_\mathrm{es})-1\right)$ %. Closed box:
$V_\mathrm{as}=V_b\left(f_cQ_\mathrm{ec}/(f_sQ_\mathrm{es})-1\right)$, $C_\mathrm{ms}=V_\mathrm{as}/(\rho_0c_0^2S_d^2)$,
$M_\mathrm{ms}=1/\left((2\pi f_s)^2C_\mathrm{ms}\right)$. Both: $R_\mathrm{ms}=2\pi f_sM_\mathrm{ms}/Q_\mathrm{ms}$,
$Bl=\sqrt{2\pi f_sM_\mathrm{ms}R_e/Q_\mathrm{es}}$, $\eta_0=4\pi^2f_s^3V_\mathrm{as}/(c_0^3Q_\mathrm{es})$; SPL 1 W is
$10\log_{10}\left(\rho_0c_0\eta_0/(2\pi p_0^2)\right)$ dB SPL at 1 m in half space, $p_0=20$ µPa, and SPL 2.83 V adds
$10\log_{10}(8\,\Omega/R_e)$. $S_d$ (Sd) is Piston area Sd (cm²), or $\pi D_d^2/4$ from Cone diameter Dd (mm). Air:
$\rho_0=1.204$ kg/m³ and $c_0=343.2$ m/s (20 °C). Overlay fitted curve draws the model dashed on |Z| and Phase."""

# ---- calibration.html -----------------------------------------------------------------------------------------------

TIPS["calibration.html", "cal-out-about"] = r"""Play the tone at the Calibration frequency (Hz) with Start tone, at the level typed under Tone (dBFS peak), read its
rms voltage $V$ with the DMM at the output's connector, type it under DMM (V rms) and press Set K. The factor, under
Factor in V/FS, is
$$K=\frac{\sqrt{2}\,V}{a},\qquad a=10^{L_a/20},$$
$a$ being the tone's peak in FS and $L_a$ its peak level in dBFS as the engine applied it on that output: the level
typed, or less where the output's level limit holds it (plan, Eq. 77). Choose a level in the DMM's best range. Start
tone moves tone 1 to that output, asking first while it plays on another; Stop tone stops it wherever it plays and
leaves its outputs as they are. Beside the button, playing or off: whether tone 1 plays on that output now. Full-scale
sine is $20\log_{10}(K/\sqrt{2})$ dBV, the rms level at the connector of a sine of full scale."""

TIPS["calibration.html", "cal-in-about"] = r"""Feed the input a tone at the Calibration frequency (Hz) (from an output already calibrated, for one) and press Read:
from the newest 1 s of the input it takes the tone's level $L$ in dBFS, the largest line of the spectrum within a sixth
of an octave of that frequency (a full-scale sine reads 0 dBFS), and its rms in FS, $x_\mathrm{rms}=10^{L/20}/\sqrt{2}$.
Measure the same tone with the DMM across the input, type its rms voltage $V$ under DMM (V rms) and press Set K:
$$K=\frac{V}{x_\mathrm{rms}}$$
in V/FS, under Factor. Reading shows $L$, and its tooltip $x_\mathrm{rms}$; a reading in which a sample reached 0.999
of full scale says clipped. Full-scale sine is $20\log_{10}(K/\sqrt{2})$ dBV, the rms level at the input of a sine that
reads full scale."""

TIPS["calibration.html", "cal-spl-about"] = r"""With the microphone in the calibrator, press Read on the input's row in the Inputs panel, then Set beside Calibrator
(dB SPL), the calibrator's level $L_\mathrm{cal}$:
$$L_\mathrm{FS}=L_\mathrm{cal}-L,$$
$L$ the reading's level in dBFS. Or type the microphone's sensitivity $S$ under Sensitivity (mV/Pa) and press Set
beside it, which needs the input's factor $K$ (V/FS) from the Inputs panel:
$$L_\mathrm{FS}=20\log_{10}\frac{K/\sqrt{2}}{S\,p_0},$$
$S$ in V/Pa and $p_0=20$ µPa. Full-scale sine shows $L_\mathrm{FS}$ in dB SPL, the level that a full-scale sine stands
for (plan, Eq. 79). A curve file's Sensitivity line sets it too."""

TIPS["calibration.html", "cal-curve-about"] = r"""A curve $C(f)$, gain in dB against frequency $f$, is the response of the input's path that its equaliser removes,
normalised to 0 dB at $f_c$, the Calibration frequency (Hz). From FRA takes the latest complete single-channel FRA
result, stepped sine or gated, measured through a loopback cable from an output to the input. Load file… reads a CSV or
text file (.csv, .txt, .cal, .frd) of lines of frequency in Hz, gain in dB and optionally phase in degrees, rising in
frequency, such as a microphone's correction file in REW's format; a line Sensitivity $s$ dB in it, $s$ the reading in
dBFS of 1 Pa (93.98 dB SPL), sets the input's Full-scale sine to $93.98-s$ dB SPL, and a Sens Factor line is kept but
not used. Either is first shown as a preview, on the plot and on the line under the table, with the equaliser it would
give; Apply on that line makes it the input's curve, Discard drops it, and nothing changes before Apply. The
equaliser's target is
$$T(f)=\min\left(-\left[C(f)-C(f_c)\right]w(f),\ B\right),$$
$C$ interpolated linearly in log f and held at its end values beyond its range. Under Outside its range, Taper to 0 dB
lets $w$ fall from 1 to 0 as a raised cosine over a third of an octave beyond each end of the curve, and Hold the edge
value keeps $w=1$; $B$ is the Boost limit (dB), 0 to 30, none when empty. A change of the previewed row's rule or limit
previews it again; the row's Apply sets them for the curve in force and designs its equaliser again. The small plot
beside each curve shows its shape, scaled to ±3, ±6, ±12 or ±24 dB as its tooltip says. × removes the curve, and Save
CSV downloads it as the gateway holds it."""

TIPS["calibration.html", "cal-plot-about"] = r"""Per input with a curve, in its colour (named in the key beside the title), against frequency in Hz: solid, the curve,
its gain in dB less its gain at the Calibration frequency (Hz), so 0 dB there, within its range; dotted, the result,
the curve plus the equaliser's response in dB, which is what the compensation leaves; dashed, the target, the inverted
curve with its Outside its range rule and Boost limit (dB); dash-dotted, the equaliser's response. Show picks Curve and
result, Target and equaliser, or All. Gain in dB is above and phase in degrees below: the curve's and the result's
where the curve has phase, the equaliser's wherever it is drawn; the target has none. While a preview is open it is
drawn in full and the curves in force faintly. The equaliser's largest error, its response less the target, is counted
at its 160 fitting frequencies, log-spaced from 10 Hz to 0.45 times the sample rate, within the curve's range, so the
result can stray a little further between them, near a corner of a curve given at few points."""

TIPS["calibration.html", "cal-file-about"] = r"""A calibration holds for one state of the interface: one setting of its gains, knobs and modes. Save writes it, with
its Name, Instruments and Note, to the data folder's calibration folder; Load puts the one chosen in the list in force,
Delete removes it, and New starts an empty one. Its factors (V/FS) and full-scale levels (dBV, dB SPL) hold at the
Calibration frequency (Hz), 20 to 20000 Hz, at which the tones are played and read and the curves are normalised to
0 dB. Each part exports and imports as CSV: Save CSV gives the outputs' and the inputs' factors and the sound-pressure
levels, Import CSV reads Factors (V/FS) or Sound pressure (dB SPL), and each curve has Save CSV on its row. Made with
names the input, the output and the sample rate of the calibration's latest measurement. New, Load and removing a curve
(×) ask first while the calibration in force has changes that no file holds, shown as not saved: press Save."""

TIPS["calibration.html", "cal-vol-about"] = r"""The system's volume and mute of each stream, in dB: on Windows the endpoint's volume, on Linux the sound card's mixer
or PipeWire's control; not readable where the system gives no level in dB, slider at 0 below −120 dB. A calibration
records them when made (Calibrated at); when one differs from it by more than 0.01 dB, or its mute differs, readings in
volts and dB SPL are off by the difference, and the pages warn."""

TIPS["calibration.html", "cal-comp-about"] = r"""With On ticked, the engine runs each input's equaliser in the input filter's stage, with the Filters page's high-pass
and low-pass, so the scope, spectra and meters see the compensated input; the gateway corrects the lock-in's and the
FRA's results, which read the raw input, by the same response (and so the Impedance page's). An equaliser is a cascade
of biquads, a low shelf and a high shelf and then peaking sections, whose frequencies, gains and Q are fitted by least
squares to the target of the input's curve, in dB, at 160 frequencies log-spaced from 10 Hz to 0.45 times the sample
rate (weight 1 within the curve's range, 0.3 beyond it), and scaled to 0 dB at the Calibration frequency (Hz). A
peaking section is added where the error is largest until the largest error within the curve's range is at most
Tolerance (dB), 0.005 to 3 dB, or the sections reach 16 with those the input filter takes on that input. Apply sets On
and the Tolerance and designs every equaliser again."""

# ---- filters.html ---------------------------------------------------------------------------------------------------

TIPS["filters.html", "f-imp-about"] = r"""The impulse response of the applied filter (solid) and of the one being edited (dashed): $h[n]\,f_s$ in 1/s against
time $t=n/f_s$, $h[n]$ being the output at sample $n$ for an input of a single sample of value 1 at $n=0$ and $f_s$ the
input's sample rate, so that the area under it is the gain at 0 Hz. The same instants are in samples along the top.
The filter is the High-pass, the Low-pass and the Imported coefficients of the Channel chosen, input 1 while The same
filter on every channel is ticked, without the Calibration page's equaliser."""

TIPS["filters.html", "f-step-about"] = r"""The step response of the applied filter (solid) and of the one being edited (dashed): the output for an input that
steps from 0 to 1 at sample 0, $s[n]=\sum_{k=0}^{n}h[k]$, the running sum of the impulse response $h[n]$, against time
$t=(n+1)/f_s$ on a logarithmic axis, from one sample period, $f_s$ being the input's sample rate; 1 is the step's
height. The same instants are in samples along the top. The filter is the High-pass, the Low-pass and the Imported
coefficients of the Channel chosen, input 1 while The same filter on every channel is ticked, without the Calibration
page's equaliser."""

TIPS["filters.html", "f-about"] = r"""A filter you set in software, applied by the engine to the input before the scope, the spectrum, the spectrogram and
the meters: the High-pass, the Low-pass and the Imported coefficients that are ticked, on every input channel while The
same filter on every channel is ticked, or on the Channel chosen. Apply loads the settings shown; Switch off takes the
filter off at once. The Calibration page's equaliser runs in the same stage while its Compensation is on, within the
same 16 sections, and is not drawn here. It is not the converter's own decimation filter, which is fixed in the chip
and shapes the response near half the sample rate. The lock-in always reads the unfiltered input; the FRA and the
recorder do unless asked otherwise."""

# The Type bubbles: filters.js writes each type's text at run time (DESCRIPTIONS below, plain text); the page's own
# text is the Butterworth's, the type shown first, kept the same as the script's.
HP_BUTTER = ("The flattest passband for its Order, with a monotonic response, 3 dB down at the Corner, -3 dB (Hz). After "
             "a step, such as an offset that appears, the output falls through zero and undershoots by 35 % of the step "
             "at order 4 (21 % at order 2), and stays within 1 % of zero after about 1.9 periods of the corner "
             "frequency at order 4 (0.8 at order 2), 93 ms for a 20 Hz corner. The usual band limit of an audio "
             "analyser.")
LP_BUTTER = ("The flattest passband for its Order, with a monotonic response, 3 dB down at the Corner, -3 dB (Hz); a step "
             "overshoots by 16 % at order 8 with the corner well below half the sample rate, more near it (20 % for a "
             "20 kHz corner at 96 kHz). The usual band limit of an audio analyser.")
TIPS["filters.html", "f-highpass-desc"] = HP_BUTTER
TIPS["filters.html", "f-lowpass-desc"] = LP_BUTTER

# ---- the tips scripts write at run time ------------------------------------------------------------------------------

JS = [
    # The Filters page's Type bubbles, per side and type (filters.js, DESCRIPTIONS).
    ("filters.js",
     r'''const DESCRIPTIONS = {highpass: {
    butterworth: "The flattest passband for its order, with a monotonic response. After a step, such as an offset that " +
        "appears, the output falls through zero and undershoots by 35 % of the step at order 4 (21 % at order 2), and " +
        "stays within 1 % of zero after about 1.9 periods of the corner (93 ms at 20 Hz). The usual band limit of an " +
        "audio analyser.",
    bessel: "The analog Bessel imitated by the bilinear transform: its response falls more gradually around the corner " +
        "than the Butterworth's, so the passband just above the corner is lower. After a step the output still falls " +
        "through zero and undershoots by 29 % at order 4 (16 % at order 2), and stays within 1 % of zero after about " +
        "2.1 periods of the corner (106 ms at 20 Hz).",
}, lowpass: {
    butterworth: "The flattest passband for its order, with a monotonic response; a step overshoots (16 % at order 8, " +
        "more near half the sample rate). The usual band limit of an audio analyser.",
    bessel: "The analog Bessel imitated by the bilinear transform: a nearly constant delay well below the sample rate, " +
        "but with its corner near a quarter of the sample rate a step overshoots far more than the analog Bessel's " +
        "(12 % at 20 kHz and 96 kHz, against 0.3 %). Its stopband is deep.",
    bessel_step: "Low-pass only: the analog Bessel made step-invariant, so that its step response equals the analog " +
        "Bessel's at every sample (0.34 % overshoot at order 8) at any corner. Its stopband is as gentle as the analog " +
        "filter's, about 14 dB down at twice the corner for order 8.",
    gaussian: "Low-pass only: a linear-phase FIR of Gaussian shape, with no overshoot and a constant delay. Its " +
        "stopband is gentle; at most 255 taps, so its corner must be at least about the sample rate over 240.",
}};''',
     r'''const DESCRIPTIONS = {highpass: {
    butterworth: "The flattest passband for its Order, with a monotonic response, 3 dB down at the Corner, -3 dB (Hz). " +
        "After a step, such as an offset that appears, the output falls through zero and undershoots by 35 % of the " +
        "step at order 4 (21 % at order 2), and stays within 1 % of zero after about 1.9 periods of the corner " +
        "frequency at order 4 (0.8 at order 2), 93 ms for a 20 Hz corner. The usual band limit of an audio analyser.",
    bessel: "The analog Bessel imitated by the bilinear transform, 3 dB down at the Corner, -3 dB (Hz): its response " +
        "falls more gradually around the corner than the Butterworth's, so the passband just above the corner is " +
        "lower. After a step the output still falls through zero and undershoots by 29 % at order 4 (16 % at order " +
        "2), and stays within 1 % of zero after about 2.1 periods of the corner frequency at order 4 (1.2 at order " +
        "2), 106 ms for a 20 Hz corner.",
}, lowpass: {
    butterworth: "The flattest passband for its Order, with a monotonic response, 3 dB down at the Corner, -3 dB (Hz); " +
        "a step overshoots by 16 % at order 8 with the corner well below half the sample rate, more near it (20 % " +
        "for a 20 kHz corner at 96 kHz). The usual band limit of an audio analyser.",
    bessel: "The analog Bessel imitated by the bilinear transform, 3 dB down at the Corner, -3 dB (Hz): a nearly " +
        "constant delay well below the sample rate, but with its corner near a quarter of the sample rate a step " +
        "overshoots far more than the analog Bessel's (12 % at order 8 for a 20 kHz corner at a 96 kHz sample rate, " +
        "against 0.3 %). Its stopband is deep.",
    bessel_step: "Low-pass only: the analog Bessel made step-invariant, so that its step response equals the analog " +
        "Bessel's at every sample (0.34 % overshoot at order 8) at any corner, the sampled filter being 3 dB down at " +
        "the Corner, -3 dB (Hz). Its stopband is as gentle as the analog filter's, about 14 dB down at twice the " +
        "corner for order 8.",
    gaussian: "Low-pass only: a linear-phase FIR of Gaussian shape, taps exp(−k²/(2σ²)) for |k| up to 4σ, with " +
        "σ = √(ln 2)·fs/(2π·fc) samples for 3 dB down at the Corner, -3 dB (Hz), fc, fs being the sample rate; it " +
        "has no Order. No overshoot, and a constant delay of about 4σ samples, 0.53/fc seconds. Its stopband is " +
        "gentle; at most 255 taps, so its corner must be at least about the sample rate over 240.",
}};'''),
    # The Preset list's bubble (filters.js, presetBubble): which panels a preset fills, and each side's corner as -3 dB.
    ("filters.js",
     r'''    const side = (name, c) => (c && c.on ? `${name} ${f.types[c.type] || c.type}, order ${c.order}, at ${hz(c.corner_hz)}` :
        `${name} off`);
    const parts = ["A preset fills in the settings; Apply loads them."];''',
     r'''    const side = (name, c) => (c && c.on ?
        `${name} ${f.types[c.type] || c.type}, order ${c.order}, corner (-3 dB) at ${hz(c.corner_hz)}` : `${name} off`);
    const parts = ["A preset fills in the High-pass and Low-pass panels, leaving the Imported coefficients and the " +
                   "channels as they are; Apply loads them."];'''),
    # The imported coefficients' bubble beside Form (coeffparse.js, ABOUT), shared with the Generator page's
    # coefficients block; the Filters page appends its limits sentence (filters.js), which stays.
    ("coeffparse.js",
     r'''    const ABOUT = "Coefficients designed with another tool (pyfda, SciPy, MATLAB, Octave) at the sample rate under " +
        "Designed at; at any other rate they are refused, since the same numbers would move every frequency. " +
        "Second-order sections: a section per line, b0 b1 b2 a0 a1 a2, as SciPy's sos and MATLAB's SOS matrix give " +
        "them; each row is divided by its a0. Zeros, poles and gain: the roots in the z-plane, complex ones as " +
        "0.5+0.2j or 0.5 - 0.2i and in conjugate pairs, paired into sections as SciPy's zpk2sos pairs them. FIR taps: " +
        "the numerator alone, of any length, symmetric or not. Gain multiplies the whole filter: SciPy's k, or " +
        "MATLAB's scale values (several numbers are multiplied; in a file they may follow a line Scale Values:). " +
        "Numbers are separated by spaces, commas, tabs or new lines; a semicolon starts a row as in MATLAB; " +
        "brackets, NumPy's array( ), headings and comments after %, # or // are skipped. Load file reads a .csv or " +
        ".txt file into the box. Text that cannot be read is named on the line below the boxes, and the " +
        "coefficients read last stay in use.";''',
     r'''    const ABOUT = "Coefficients designed with another tool (pyfda, SciPy, MATLAB, Octave) at the sample rate typed " +
        "under Designed at (Hz); at any other stream rate they are refused, since the same numbers would move every " +
        "frequency. Form chooses how they are given. Second-order sections: a section per line, b0 b1 b2 a0 a1 a2, " +
        "the section being (b0 + b1 z⁻¹ + b2 z⁻²)/(a0 + a1 z⁻¹ + a2 z⁻²), as SciPy's sos and MATLAB's SOS matrix " +
        "give them; each row is divided by its a0. Zeros, poles and gain: the roots of the numerator (Zeros) and of " +
        "the denominator (Poles) in the z-plane, complex ones as 0.5+0.2j or 0.5 - 0.2i and in conjugate pairs, " +
        "paired into sections as SciPy's zpk2sos pairs them. FIR taps: the numerator alone, h[0] h[1] …, of any " +
        "length, symmetric or not. Gain multiplies the whole filter: SciPy's k, or MATLAB's scale values (several " +
        "numbers are multiplied; in a file they may follow a line Scale Values:). A pole on or outside the unit " +
        "circle is refused. Numbers are separated by spaces, commas, tabs or new lines; a semicolon starts a row as " +
        "in MATLAB; brackets, NumPy's array( ), headings and comments after %, # or // are skipped. Load file… " +
        "reads a .csv, .txt, .tsv, .dat or .fcf file into its box. Text that cannot be read is named on the line " +
        "below the boxes, and the coefficients read last stay in use.";'''),
    # The Impedance page's definitions bubble (#imp-defs-help, impedance.js, showDefinitions): a lead line, and each
    # symbol's stand-in when its step is not used (the stand-ins were only in the table).
    ("impedance.js",
     r'''    const full = IMPEDANCE_MATH.defs[mode].map(d => `<div>${d.sym} ${d.what}</div>`).join("");''',
     r'''    // the symbols' full definitions, each with the stand-in of its step's term (interfaces.md, Section 9.3)
    const full = "<div>The symbols of the equation above, at each test frequency; the table gives their values at " +
        "the cursor's frequency.</div>" + IMPEDANCE_MATH.defs[mode].map(d => `<div>${d.sym} ${d.what}` +
        (d.standin ? `; ${d.standin}, when the ${STEP_NAMES[d.step]} is not used` : "") + ".</div>").join("");'''),
    # The generator of impedance_equations.js: the symbols' definitions (#imp-defs-help and the "where" table, whose
    # short names are the text before the first ": ") and the warnings of the steps not used (#imp-warn-help). The page
    # shows them once the generator is run again with KaTeX (node make_impedance_equations.js <katex.min.js>).
    ("../tools/make_impedance_equations.js",
     r'''const WARN = {
    series: {
        thru: String.raw`Thru not used: the channels' gain ratio is taken as 1. With the load used it is absorbed into ` +
              String.raw`the standards, whose parameters are then not physical; without the load the mismatch ` +
              String.raw`(0.1 dB typical) is a scale error amplified by $(R + Z)/R$.`,
        open: String.raw`Open not used: $Y_\mathrm{sh}$ is taken as the input type's stated resistance alone. Input ` +
              String.raw`2's capacitance and the stray across the clips stay in the result, an error of about ` +
              String.raw`$Z\,Y_\mathrm{sh}$, which grows with $|Z|$.`,
        short: String.raw`Short not used: $Z_L$ is taken as 0. The return lead's resistance and inductance add to ` +
               String.raw`every result in full; at a few ohms that is the largest error left.`,
        load: String.raw`Load not used: $R'$ is $R$ as entered. The resistor's tolerance and the lead to the high ` +
              String.raw`clip scale every result.`,
    },
    shunt: {
        thru: String.raw`Thru not used: the channels' gain ratio is taken as 1. With the load used it is absorbed into ` +
              String.raw`the standards, whose parameters are then not physical; without the load the mismatch is a ` +
              String.raw`scale error amplified by $(R + Z)/Z$.`,
        open: String.raw`Open not used: $Y_p$ is taken as 0. The stray across the clips stays in parallel with the ` +
              String.raw`device, an error of about $Z\,Y_p$, which grows with $|Z|$ and frequency.`,
        short: String.raw`Short not used: $Z_L$ is taken as 0. Usually negligible against a large $Z$.`,
        load: String.raw`Load not used: $R'$ is $R$ as entered in parallel with the input type's stated resistance. ` +
              String.raw`The cable capacitance of U2's input $C$ stays, a phase error of about $\omega R C$.`,
    },
};''',
     r'''const WARN = {
    series: {
        thru: String.raw`Thru not used: $H_\mathrm{thru}$, the channels' gain and phase ratio, is taken as 1. With the ` +
              String.raw`Load used it is absorbed into the parameters the Open, the Short and the Load find, which ` +
              String.raw`are then not physical; without the Load the mismatch (0.1 dB typical) is a scale error on ` +
              String.raw`$Z$, the device's impedance, amplified by $(R + Z)/R$, $R$ the Reference resistor.`,
        open: String.raw`Open not used: $Y_\mathrm{sh}$, the admittance from U2's node to ground beside the device, is ` +
              String.raw`taken as $1/R_\mathrm{in2}$ alone, $R_\mathrm{in2}$ the resistance Input U2's type states. ` +
              String.raw`U2's input capacitance and the stray across the clips stay in the result, a relative error ` +
              String.raw`of about $Z\,Y_\mathrm{sh}$, which grows with $|Z|$.`,
        short: String.raw`Short not used: $Z_L$, the impedance in series with the device, is taken as 0. The return ` +
               String.raw`lead's resistance and inductance add to every result in full; at a few ohms that is the ` +
               String.raw`largest error left.`,
        load: String.raw`Load not used: the effective reference $R'$ is $R$ as entered, the Reference resistor with ` +
              String.raw`its C or L. The resistor's tolerance and the lead to the device's clip at U2's node scale ` +
              String.raw`every result.`,
    },
    shunt: {
        thru: String.raw`Thru not used: $H_\mathrm{thru}$, the channels' gain and phase ratio, is taken as 1. With the ` +
              String.raw`Load used it is absorbed into the parameters the Open, the Short and the Load find, which ` +
              String.raw`are then not physical; without the Load the mismatch is a scale error on $Z$, the device's ` +
              String.raw`impedance, amplified by $(R + Z)/Z$, $R$ the Reference resistor.`,
        open: String.raw`Open not used: $Y_p$, the stray admittance across the clips, is taken as 0. The stray stays ` +
              String.raw`in parallel with the device, a relative error of about $Z\,Y_p$, which grows with $|Z|$ and ` +
              String.raw`frequency.`,
        short: String.raw`Short not used: $Z_L$, the impedance between the device's clip at U2's node and U2's ` +
               String.raw`probe, is taken as 0. Usually negligible against a large $Z$.`,
        load: String.raw`Load not used: the effective reference $R'$ is $R$ as entered, the Reference resistor, in ` +
              String.raw`parallel with $R_\mathrm{in2}$, the resistance Input U2's type states. The capacitance $C$ ` +
              String.raw`of U2's input and its cable stays, a phase error of about $\omega R C$, $\omega = 2\pi f$ ` +
              String.raw`at the test frequency $f$.`,
    },
};'''),
    ("../tools/make_impedance_equations.js",
     r'''const DEFS = {
    series: [
        ["Z", "the device's impedance, corrected", null, "", "z"],
        ["H_m", "the measured ratio of U2 to U1 at this frequency", null, "", "h_m"],
        [String.raw`H_\mathrm{thru}`, "the same ratio with both probes on one node: the channels' gain and phase ratio",
         "thru", String.raw`taken as $1$`, "h_thru"],
        ["R'", String.raw`the effective reference: the impedance the fixture really presents where $R$ sits, that is ` +
         String.raw`$R$ with its own reactance and the lead to the high clip; solved by the load step from ` +
         String.raw`$Z_\mathrm{std}$, never entered`, "load", String.raw`taken as $R$ as entered`, "r_eff"],
        [String.raw`Y_\mathrm{sh}`, "the admittance from the high clip to ground beside the device: U2's input with its " +
         "cable, and the stray across the clips", "open",
         String.raw`taken as $1/R_\mathrm{in2}$, the stated resistance of U2's input type`, "y"],
        ["Z_L", "the impedance in series with the device: the return lead and the shared ground", "short",
         String.raw`taken as $0$`, "z_l"],
    ],
    shunt: [
        ["Z", "the device's impedance, corrected", null, "", "z"],
        ["H_m", "the measured ratio of U2 to U1 at this frequency", null, "", "h_m"],
        [String.raw`H_\mathrm{thru}`, "the same ratio with both probes on one node: the channels' gain and phase ratio",
         "thru", String.raw`taken as $1$`, "h_thru"],
        ["R'", String.raw`the effective reference: the impedance the fixture really presents where $R$ sits, that is ` +
         String.raw`$R$ in parallel with U2's input and its cable; solved by the load step from $Z_\mathrm{std}$, never ` +
         String.raw`entered`, "load",
         String.raw`taken as $R \parallel R_\mathrm{in2}$, with the stated resistance of U2's input type`, "r_eff"],
        ["Z_L", "the impedance between the low clip and U2's sense point", "short", String.raw`taken as $0$`, "z_l"],
        ["Y_p", "the stray admittance across the clips", "open", String.raw`taken as $0$`, "y"],
    ],
};''',
     r'''const DEFS = {
    series: [
        ["Z", "the device's impedance, corrected: shown as $|Z|$ in Ω and its phase in degrees", null, "", "z"],
        ["H_m", "the measured ratio of U2 to U1 at this frequency: the stepped sine's ratio of the tone's complex " +
         "amplitudes on U2 input and U1 input, shown as magnitude and phase", null, "", "h_m"],
        [String.raw`H_\mathrm{thru}`, "the same ratio with both probes on one node: the channels' gain and phase ratio, " +
         "measured by the Thru, shown in dB and degrees", "thru", String.raw`taken as $1$`, "h_thru"],
        ["R'", String.raw`the effective reference: the impedance the fixture really presents where $R$, the Reference ` +
         String.raw`resistor, sits, that is $R$ with its own reactance and the lead to the device's clip at U2's node; ` +
         String.raw`solved by the Load from $Z_\mathrm{std}$, the Load standard as entered, never entered itself; ` +
         String.raw`shown as magnitude in Ω and phase`, "load", String.raw`taken as $R$ as entered, with its C or L`,
         "r_eff"],
        [String.raw`Y_\mathrm{sh}`, "the admittance from U2's node to ground beside the device: U2's input with its " +
         "cable, and the stray across the clips; measured by the Open, shown as a resistance in parallel with a " +
         "capacitance", "open",
         String.raw`taken as $1/R_\mathrm{in2}$, $R_\mathrm{in2}$ the resistance of Input U2's type`, "y"],
        ["Z_L", "the impedance in series with the device: the return lead and the shared ground; measured by the " +
         "Short, shown as a resistance in series with an inductance", "short", String.raw`taken as $0$`, "z_l"],
    ],
    shunt: [
        ["Z", "the device's impedance, corrected: shown as $|Z|$ in Ω and its phase in degrees", null, "", "z"],
        ["H_m", "the measured ratio of U2 to U1 at this frequency: the stepped sine's ratio of the tone's complex " +
         "amplitudes on U2 input and U1 input, shown as magnitude and phase", null, "", "h_m"],
        [String.raw`H_\mathrm{thru}`, "the same ratio with both probes on one node: the channels' gain and phase ratio, " +
         "measured by the Thru, shown in dB and degrees", "thru", String.raw`taken as $1$`, "h_thru"],
        ["R'", String.raw`the effective reference: the impedance the fixture really presents where $R$, the Reference ` +
         String.raw`resistor, sits, that is $R$ in parallel with U2's input and its cable; solved by the Load from ` +
         String.raw`$Z_\mathrm{std}$, the Load standard as entered, never entered itself; shown as magnitude in Ω ` +
         String.raw`and phase`, "load",
         String.raw`taken as $R \parallel R_\mathrm{in2}$, $R$ as entered and $R_\mathrm{in2}$ the resistance of ` +
         String.raw`Input U2's type`, "r_eff"],
        ["Z_L", "the impedance between the device's clip at U2's node and the point U2's probe senses: measured by " +
         "the Short, shown as a resistance in series with an inductance", "short", String.raw`taken as $0$`, "z_l"],
        ["Y_p", "the stray admittance across the clips: measured by the Open, shown as a resistance in parallel " +
         "with a capacitance", "open", String.raw`taken as $0$`, "y"],
    ],
};'''),
]
