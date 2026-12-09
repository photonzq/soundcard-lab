"""framework_plan.md: Section 29, calibration in physical units (planned): full scale in the engine, the response
compensation in the engine, Windows' volume settings watched, factors and offsets applied by the gateway, every
calibration as CSV; Eqs. 75 to 82, Figures 56 to 61, Tables 54 to 56, the reference [G1], and pointers in Section 20
and Table 29. Keeps the line endings. Run from the repository root."""
import pathlib

P = pathlib.Path("notes/framework/framework_plan.md")


def once(t, old, new):
    n = t.count(old)
    assert n == 1, f"expected one occurrence, found {n}: {old[:90]!r}"
    return t.replace(old, new)


def row(t, start, new):
    assert t.count(start) == 1, f"row {start[:60]!r} found {t.count(start)} times"
    a = t.index(start)
    b = t.index("\n", a)
    return t[:a] + new + t[b:]


SEC29 = r"""## 29. Calibration in physical units

Every reading so far is in full-scale units: a sample of 1 is the converter's full scale, and a sine of peak amplitude
1 reads 0 dBFS. A level in volts, a sound pressure, or a device's response free of the interface's and the
microphone's own responses needs a calibration, the leading item that Section 20 left. This section plans it as the
user decided. The engine keeps full-scale units, compensates the response curves (the interface's and a
microphone's), and reports Windows' volume settings and their changes; the gateway turns full-scale readings into
volts, dBu, dBV and dB SPL with one factor or one offset per channel. A calibration holds for one state of the
interface, one setting of its gains, knobs and modes, which the user keeps; the program does not read the interface's
own controls, and nothing here depends on a particular interface. Every calibration is made by a procedure on a
Calibration page or imported from CSV, and exported as CSV. The designs are drawn in Figures 56 to 61
(`scripts_archive/fig_calibration.py`), the numbers come from `scripts_archive/calibration_numbers.py` (output in
`research_records/calibration_numbers_output.txt`), and the decisions left are in Table 56.

### 29.1 Full scale stays in the engine; the gateway converts and the engine compensates

The chosen design (Figure 56) keeps every ring, result and recording in full-scale units, as now, so that clipping,
the input filter of Section 27, the recordings and every check keep their meaning. The gateway multiplies what it
shows and exports by the channel's factor, or adds its offset, and every export carries both units and the
calibration's name and date. The response curves go into the engine instead, because they shape the signal at every
frequency and every reader in the engine, the meters, the spectra, the FRA and the lock-in, must see the same
correction; a correction in the gateway would reach only what the gateway shows (Figure 61).

The engine also watches Windows' volume settings, which scale the samples without the interface's knowledge. It reads
each open endpoint's volume (in dB) and mute through Windows' endpoint-volume interface, registers for its change
notifications, and reports both in the stream's state and as an event. The calibration file records the settings it
was made at, and the gateway marks readings in physical units with a warning when they differ. Whether Windows
applies the endpoint volume to an exclusive-mode stream, or to a raw shared-mode capture, is not assumed: a check
measures the scale at two volume settings in each mode when this is built.

The limited design (Figure 57) types a factor into each page; it needs no engine work but has no procedure, no record
of what the factor depends on, and no common value between pages. The rejected design (Figure 58) scales the samples to
volts before the rings: full scale, against which clipping is judged, would be lost, and a new calibration would change
what had been recorded.

![Figure 56](figures/framework_cal_sets.png)

*Figure 56. The chosen design: full-scale units and the response compensation in the engine, which also watches
Windows' volume settings; volts, dBu, dBV and dB SPL from the gateway, with the factors and offsets of one calibration
file. Drawing: `scripts_archive/fig_calibration.py`.*

![Figure 57](figures/framework_cal_typed.png)

*Figure 57. The limited design: a factor typed into each page. Drawing: `scripts_archive/fig_calibration.py`.*

![Figure 58](figures/framework_cal_engine.png)

*Figure 58. The rejected design: the engine scales the samples to volts before its rings. Drawing:
`scripts_archive/fig_calibration.py`.*

### 29.2 One factor per channel turns full scale into volts

A channel's factor $K$, in volts per full-scale unit, relates a sample $s$ to the voltage $v$ at the connector, and so
the rms value $x_\mathrm{rms}$ of a reading in full-scale units to its rms voltage:

$$
v = K s, \qquad V_\mathrm{rms} = K x_\mathrm{rms}. \tag{75}
$$

A full-scale sine has the rms value $1/\sqrt{2}$ FS, so it reads $K/\sqrt{2}$ V rms, and a level $L_\mathrm{dBFS}$,
taken relative to a full-scale sine, converts to

$$
L_\mathrm{dBV} = L_\mathrm{dBFS} + 20 \log_{10} \frac{K}{\sqrt{2}\ \mathrm{V}}, \qquad
L_\mathrm{dBu} = L_\mathrm{dBV} - 20 \log_{10} \sqrt{0.6} = L_\mathrm{dBV} + 2.2185\ \mathrm{dB}, \tag{76}
$$

since 0 dBu is $\sqrt{0.6} = 0.7746$ V. With $K = 1$ V/FS a full-scale sine is 0.7071 V rms, $-3.010$ dBV and
$-0.792$ dBu.

The factor must be measured rather than taken from a datasheet. Beguš, Policardi and Drnovšek compared two USB sound
cards with an Agilent 3458A multimeter and found the makers' nominal levels off by $-0.36$ dB on one card and by
$+2.2$ dB on the other, 4 % and 29 % in volts [G1, Table 1, p. 271]. With a true-rms voltmeter (DMM) and a sine at the
calibration frequency $f_\mathrm{cal}$, an output's factor follows from the peak amplitude $a$ in full-scale units
that the program plays and the voltage the DMM reads at the connector, and an input's from the DMM's reading across
the input connector and the program's reading $x_\mathrm{rms}$ of the same tone at the same time:

$$
K_\mathrm{out} = \frac{\sqrt{2}\, V_\mathrm{DMM}}{a}, \qquad K_\mathrm{in} = \frac{V_\mathrm{DMM}}{x_\mathrm{rms}}. \tag{77}
$$

The input's source may be a calibrated output looped back to the input, as REW calibrates an interface through a
loopback [M6, calsoundcard.html], or any sine source. Reading the DMM and the input together removes the source's own
drift from the ratio, as in the comparison of [G1, p. 270]. The program reads $x_\mathrm{rms}$ with the lock-in at
$f_\mathrm{cal}$, whose narrow band keeps hum and noise out of the reading, and reports $R$, which is already an rms
value. The DMM reads the voltage at the point where it is connected, so it is connected where the input, or the device
the output will drive, sees the signal; an output's factor measured with the DMM alone holds for a load as light as the
DMM's.

The factor's standard uncertainty combines the DMM's, the program's reading and the interface's drift since the
calibration:

$$
\frac{u(K)}{K} = \sqrt{u_\mathrm{DMM}^2 + u_x^2 + u_\mathrm{drift}^2}. \tag{78}
$$

$u_\mathrm{DMM}$ is the DMM's specified accuracy at $f_\mathrm{cal}$ on the range used, a percentage of the reading
plus a percentage of the range, taken as the limit of a rectangular distribution and divided by $\sqrt{3}$; it waits
for the DMM's model (Table 56). $u_x$, the lock-in's reading of a tone of some hundreds of millivolts, lies far below
it. $u_\mathrm{drift}$ comes from how far the interface moves: the E-MU 0404 of [G1] stayed within $3 \times 10^{-4}$
(0.0026 dB) over 24 h at 22.2 to 22.6 °C and changed by $+3 \times 10^{-4}$ per °C, 0.013 dB over 5 °C, while the
UGM96 moved by up to $2 \times 10^{-3}$ (0.017 dB) in 12 h [G1, Figs. 5, 6 and 8, p. 271]; turning the E-MU's gain
knob to maximum and back moved it by up to $1.7 \times 10^{-4}$ [G1, Fig. 7, p. 271]. For one state of an interface in
a room at a steady temperature, the DMM sets the uncertainty and the factor needs repeating only after the room's
temperature has changed by several degrees, or the state has changed.

The factor is measured at $f_\mathrm{cal}$. At other frequencies the interface's response applies, either as the
datasheet's flatness taken as a tolerance, $\pm 0.05$ dB being $\pm 0.58$ % in volts or a standard uncertainty of
$0.05/\sqrt{3} = 0.029$ dB, or as a curve that the engine compensates (Section 29.4).

### 29.3 Sound pressure: one offset per microphone channel

A microphone channel's levels convert to dB SPL by one offset, the sound pressure level $L_\mathrm{FS}$ of a
full-scale sine on that channel:

$$
L_\mathrm{SPL} = L_\mathrm{dBFS} + L_\mathrm{FS}, \qquad
L_\mathrm{FS} = L_\mathrm{cal} - L_\mathrm{dBFS,cal} = 20 \log_{10} \frac{K / \sqrt{2}}{S\, p_0}. \tag{79}
$$

The middle form is Eq. (40): the acoustic calibrator's stated level $L_\mathrm{cal}$ (94 dB for 1 Pa,
$20 \log_{10}(1/(20\ \mu\mathrm{Pa})) = 93.98$ dB) less the level the channel reads in it. The right form is the same
offset from the microphone's sensitivity $S$ in V/Pa and the input's factor $K$, with $p_0 = 20$ µPa: with
$S = 10$ mV/Pa and $K = 1$ V/FS, both conditions chosen to show the arithmetic, a full-scale sine is
$20 \log_{10}(0.7071/(0.01 \times 20 \times 10^{-6})) = 130.97$ dB SPL, and 1 Pa reads $-36.99$ dBFS. A microphone
file may carry its sensitivity as REW reads it: a line "Sensitivity $-12.34$ dBFS" giving the reading at 94 dB SPL,
so that $L_\mathrm{FS} = 93.98 + 12.34$ dB, or a USB microphone's "Sens Factor", its reading at 94 dB with its own
input volume at maximum; either holds only at the gain at which it was found [M6, calfiles.html], which a calibration
for one state respects. The calibrator's reading is taken with the compensation of Section 29.4 on and the curve
normalised to 0 dB at the calibrator's frequency (Eq. 80), so that $L_\mathrm{FS}$ holds wherever the compensation
reaches.

### 29.4 The engine compensates the response curves ahead of the filtered ring

Each input channel has one curve $C(f)$, the product of the interface's response and, on a microphone channel, the
microphone's. The interface's comes from a loopback measurement with the FRA, an output looped to the input as REW
does it [M6, calsoundcard.html], from a CSV, or from the datasheet's flatness, taken as no correction. A loopback
measures the output and the input together, so the curve is either given to the input, with the output taken as flat to
its datasheet, or kept as a correction of the pair, applied only to single-channel FRA results (Table 56). A
microphone's comes from its correction file, which lists the microphone's own response to be removed, frequency in
Hz, gain in dB and optionally phase in degrees, usually 0 dB at 1 kHz [M6, calfiles.html]. The compensation divides
the signal by the curve normalised at the calibration frequency,

$$
C_n(f) = \frac{C(f)}{|C(f_\mathrm{cal})|}, \tag{80}
$$

so that the factors of Section 29.2 and the offsets of Section 29.3, measured at $f_\mathrm{cal}$, stay valid.

The proposed placement (Figure 59) puts the compensation ahead of the filtered ring of Section 27, before the input
filter, so that the scope, the spectrum, the spectrogram and the meters read compensated frames. The FRA and the
lock-in read the raw ring and divide their results by $C_n$ at their own frequencies, as the lock-in on the filtered
ring divides $X + iY$ by the filter's response (Table 51). The recorder keeps the raw frames, so a curve found later
can still be applied to a recording. The limited placement (Figure 60) corrects only the spectra and the FRA after
their transforms and leaves the scope, the meters and the recordings uncorrected. The rejected placement (Figure 61)
corrects in the gateway, which the user ruled out.

The stage can be built in two ways (Table 56). A minimum-phase FIR filter, computed by the gateway from $|C_n|$ through
the cepstrum of the log magnitude and run by the engine as a uniformly partitioned overlap-save convolution, follows
any curve within its frequency resolution $f_s/N$ for $N$ taps. Per block of $B$ frames it takes two real FFTs of
$2B$ points, about $2.5 \times 2B \log_2(2B)$ operations each, and $N/B$ products of $B + 1$ complex bins at 8
operations each, so per frame and channel about

$$
n_\mathrm{op} = 10 \log_2(2B) + \frac{8N}{B}. \tag{81}
$$

At 48 kHz with $N = 8192$ and $B = 512$ that is $10 \times 10 + 8 \times 16 = 228$ operations, 22 million per second
for two channels, with a resolution of 5.86 Hz; at 192 kHz with $N = 32768$ and $B = 1024$, 366 operations and 141
million per second at the same resolution. The filtered ring then lags the raw ring by one block, 10.7 ms and 5.3 ms in
these cases. The other way fits second-order sections to the curve and loads them into the input filter's existing
64-bit sections: no new engine code and no block's lag, but a fit whose residual must be shown and that may not
converge for an arbitrary curve. Minimum phase corrects the phase of a minimum-phase response along with its
magnitude; a curve whose file gives a phase can instead be used as measured (Table 56). Beyond the curve's own range,
and where it would boost by more than a limit, the compensation needs a rule, since boosting where the interface or
the microphone has rolled off raises noise (Table 56).

![Figure 59](figures/framework_comp_stage.png)

*Figure 59. The proposed placement of the compensation: ahead of the filtered ring, the raw readers corrected at
their own frequencies, the recorder raw. Drawing: `scripts_archive/fig_calibration.py`.*

![Figure 60](figures/framework_comp_results.png)

*Figure 60. The limited placement: spectra and responses corrected after their transforms only. Drawing:
`scripts_archive/fig_calibration.py`.*

![Figure 61](figures/framework_comp_gateway.png)

*Figure 61. The rejected placement: the gateway corrects what it shows. Drawing: `scripts_archive/fig_calibration.py`.*

### 29.5 Every calibration reads and writes CSV

Table 54 lists the files. The calibration file in the data folder, one per state, holds all of them together with the
Windows volume settings it was made at, the date, the reference instruments with their stated accuracy, and a note;
each part also imports and exports alone as CSV. Curves are read as REW reads them, so that a microphone's own file
loads unchanged.

*Table 54. The calibration's files.*

| Part | Columns | Rules |
|---|---|---|
| Factors | `kind` (`input` or `output`), `channel`, `k_v_per_fs`, `f_cal_hz`, `reference`, `date`, `note` | One row per channel; $K$ as in Eq. (75); the rms voltage of a full-scale sine, $K/\sqrt{2}$, is accepted in place of $K$ under the heading `fs_sine_vrms`, REW's quantity [M6, calfiles.html] |
| Sound pressure | `channel`, `fs_spl_db`, `l_cal_db`, `f_cal_hz`, `reference`, `date`, `note` | $L_\mathrm{FS}$ of Eq. (79) |
| Curves | `frequency_hz`, `gain_db`, optional `phase_deg` | Separated by commas, semicolons, tabs or spaces; only lines that begin with a number are read; frequencies rising, at least two points; a line "Sensitivity $x$ dBFS" or "Sens Factor $=x$ dB" read as the microphone's sensitivity [M6, calfiles.html] |

### 29.6 Where the units appear

Table 55 lists what each page shows once a calibration exists. On the frequency-response page, a single-channel
response $H_\mathrm{FS}$, input over generator in full-scale units, becomes the device's gain in V/V with the two
factors, and a two-channel one with the factors of the response and reference inputs:

$$
H_\mathrm{V} = \frac{K_\mathrm{in}}{K_\mathrm{out}}\, H_\mathrm{FS}, \qquad
H_\mathrm{V} = \frac{K_\mathrm{resp}}{K_\mathrm{ref}}\, H_\mathrm{FS}, \tag{82}
$$

since the input reads $K_\mathrm{in} y$ volts for $y$ FS and the output plays $K_\mathrm{out} x$ volts for $x$ FS.
Two inputs on one interface usually differ by a fraction of a dB, so the second form matters even for a ratio.

*Table 55. Readings in physical units, by page.*

| Page | Readings | Units | Needs |
|---|---|---|---|
| Scope and spectrum | Trace, measurements on the trace, spectrum, spectrogram, noise density | V, dBV, dBu, V/√Hz; dB SPL on a microphone channel | $K_\mathrm{in}$; $L_\mathrm{FS}$ |
| Meters | rms, peak, peak to peak, sound levels | V, dBV, dBu; dB SPL (Eq. 79) | $K_\mathrm{in}$; $L_\mathrm{FS}$ |
| Lock-in | $X$, $Y$, $R$ | V rms | $K_\mathrm{in}$ |
| Generator | Levels set and shown | V rms, dBV, dBu at the connector | $K_\mathrm{out}$ |
| Frequency response | Gain; the level sweep's axes | V/V (Eq. 82); dBu of the output and the input | $K_\mathrm{in}$, $K_\mathrm{out}$ |
| Impedance | Impedance | Unchanged: its own calibration | None |
| Exports and the Files page | Every trace | Full-scale units and physical units, with the calibration's name and date | As above |

### 29.7 Checks and decisions

The checks, written when this is built, follow the earlier sections' form: the conversions of Eqs. (75) to (79)
against hand values; the CSV readers on REW's example file and on files with each separator and comment style; the
compensation's realised response against $1/C_n$ within a tolerance over its band at 44.1 to 192 kHz, and 0 dB at
$f_\mathrm{cal}$; a loopback after compensation flat within that tolerance; the scale at two Windows volume settings
in each mode (Section 29.1); and the chain of Eq. (77), an output calibrated with the DMM and read back through the
input, consistent within $u(K)$. The interface note gets the engine's additions (the volume fields and event, the
compensation's slot and commands) and the gateway's messages once Table 56 is settled.

*Table 56. The decisions of the calibration, with their cases.*

| Decision | Cases | Consequence |
|---|---|---|
| How the engine realises the compensation | A minimum-phase FIR by partitioned convolution (suggested) | Follows any curve within $f_s/N$; new engine code; the filtered ring lags by one block (Eq. 81) |
| | Fitted second-order sections in the input filter's stage | No new engine code and no lag; a fit residual to show; may not converge for some curves |
| Where it acts | Ahead of the filtered ring, raw readers corrected at their frequencies (Figure 59, suggested) | Scope, meters, spectra, FRA and lock-in agree; the recorder stays raw |
| | Spectra and FRA results only (Figure 60) | Simpler; the scope, meters and recordings uncorrected |
| Phase | Minimum phase from the magnitude | Corrects minimum-phase responses in phase too |
| | The file's phase when it has one | As measured; a delay in the file must be removed first |
| Outside the curve's range and above a boost limit | Hold the band-edge value; or taper to 0 dB; with a boost limit (a number of dB) | Each bounds the noise raised where the response has rolled off |
| A loopback curve | Given to the input, the output taken as flat to its datasheet | Corrects every reading of that input |
| | Kept for the output and input pair | Applied to single-channel FRA results only, as REW does |
| The calibration frequency and level | 1 kHz (suggested), or another; the level for the DMM's best range | Sets $u_\mathrm{DMM}$ and where the curves are normalised (Eq. 80) |
| Where the procedures live | A Calibration page, a ninth link in every header (suggested) | One place for the DMM, calibrator, loopback and CSV steps |
| | Panels on the existing pages | No new page; the steps spread over several pages |
| Units shown by default | Physical units wherever a calibration exists | Readings change units when a calibration is loaded |
| | Full-scale units until a page asks for physical ones | Nothing changes until asked |
| A Windows volume setting differs from the calibration's | Warn and keep showing physical units (suggested) | The reading may be off by the difference |
| | Fall back to full-scale units until the volume is set back | Never a wrong volt, but readings switch units |
| Instruments for the uncertainty | The DMM's, the calibrator's and the microphone's models | Fix $u_\mathrm{DMM}$ of Eq. (78), the calibrator's tolerance and $S$ |

"""

REF_G1 = ("- [G1] S. Beguš, F. Policardi, J. Drnovšek, \"Časovna stabilnost občutljivosti zvočne kartice v akustičnih "
          "merilnih\n  sistemih\" (Time stability of sound card sensitivity in acoustic measurement systems), Zbornik "
          "ERK 2014,\n  Portorož, Vol. A, pp. 269–272: Table 1 and Figs. 5 to 9.\n")


def edit(t):
    t = once(t, "\n## References", "\n" + SEC29.rstrip("\n") + "\n\n## References")
    t = once(t, "in full-scale units (Section 23), and the calibration turns their readings into volts and pascals by "
                "one factor\nor offset per channel (Eq. 40), with nothing to change in the engine.",
             "in full-scale units (Section 23), and the calibration turns their readings into volts and pascals by "
             "one factor\nor offset per channel (Eq. 40), with nothing to change in the engine. Section 29 plans the "
             "calibration.")
    t = once(t, "REW [M6, inputcal.html, calfiles.html] | To build | Rule 6 of Section 18 |",
             "REW [M6, inputcal.html, calfiles.html] | To build | Section 29 (planned) |")
    t = once(t, "REW [M6, calfiles.html] | To build | Calibration in volts |",
             "REW [M6, calfiles.html] | To build | Section 29 (planned) |")
    a = t.index("| Loopback calibration of the interface |")
    b = t.index("\n", a)
    line = t[a:b]
    assert line.endswith("| To build | The loopback probe |"), line[-60:]
    t = t[:a] + line[:-len("The loopback probe |")] + "Section 29 (planned) |" + t[b:]
    assert t.endswith("\n")
    t = t + REF_G1
    return t


raw = P.read_bytes()
crlf = b"\r\n" in raw
t = raw.decode("utf-8").replace("\r\n", "\n")
out = edit(t)
out = out.replace("\n", "\r\n") if crlf else out
assert P.read_bytes() == raw
P.write_bytes(out.encode("utf-8"))
print("framework_plan.md edited")
