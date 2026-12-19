"""Appends plan Section 96 to framework_plan.md: a linear level axis for the main page's spectrum and spectrogram.
What the plots offer now (Table 218), what a linear axis shows of a spectrum (Eqs. 360 to 363, Figure 244), the
choices with their mechanisms and consequences (Eqs. 364 and 365), where the conversion is done (Figures 245 and 246)
and the decisions left to the user (Table 219). The numbers come from fig_spec_linear.py and the arithmetic in the
text. Refuses to run if "## 96." exists; keeps the file's line ends. Argument: the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
path = root / "notes" / "framework" / "framework_plan.md"

TEXT = r"""
## 96. A linear level axis for the main page's spectrum and spectrogram

The user asked whether the spectrum and the spectrogram support a linear level axis. They do not: both draw levels in
dB only, while the 3D waterfall window already offers a linear Level axis (Section 80.7). A linear axis reads some
things directly that a dB axis hides: a sideband as a fraction of its carrier, the relative amplitudes of a few strong
tones, and a noise density in nV/√Hz as op-amp and converter datasheets give it. It also hides almost everything more
than about 50 dB below its top. This section sets out what the plots offer now (Section 96.1), what a linear axis
shows of a spectrum (Section 96.2), the choices with their mechanisms and consequences (Sections 96.3 to 96.8), where
the conversion is done (Section 96.9) and the decisions left to the user (Section 96.10). Nothing is built. The figures
and numbers come from `scripts_archive/spec_linear/fig_spec_linear.py` and the arithmetic shown here.

### 96.1 Both plots draw their levels in dB only

*Table 218. The level axes the main page and the 3D window offer today.*

| Plot | Level axis | Range | Source |
|---|---|---|---|
| Spectrum | dB: Units "dBFS per bin" or "dBFS/√Hz"; with a calibration dBV, dBu or dB SPL, per √Hz in the density view | Top of the scale 0, −20 or −40 dB and Bottom −60 to −200 dB in 20 dB steps, both moved by the channel's full-scale level rounded up to 10 dB and, in the density view, by the density shift rounded likewise; a drag zooms Y to any range in dB | `index.html` (`ytop`, `ybottom`, `spec-units`); `app.js` (`specScale`, `drawSpectrum`); Section 60 |
| Spectrogram | dB, as the spectrum's Units, as colour | Top of the colour scale 0 to −60 dB and Bottom −80 to −200 dB, moved as the spectrum's; the slices under it span Bottom to Top | `index.html` (`sg-top`, `sg-bottom`); `app.js` (`sgScale`, `sgPaintRow`) |
| 3D waterfall window | dB or linear (Look panel, Level axis); linear shows the amplitude $A = A_\mathrm{ref}\,10^{L/20}$, $A_\mathrm{ref}$ = 1 FS for dBFS, 1 V for dBV, $\sqrt{0.6}$ V for dBu, 20 µPa for dB SPL | Linear: zero to Top's amplitude, Eq. (300), or from Y's from, Eq. (301) | `waterfall.js` (`scale`, `linearOf`, `heights`); Section 80.7 |
| All three | Frequency axis logarithmic or linear | From and To, or the zoom | `index.html` (`xaxis`, `f-lo`, `f-hi`) |

### 96.2 A linear axis shows the top 50 dB or so

Let $L$ be a bin's level in the units shown (dBFS, dBV, dBu or dB SPL, per bin or per √Hz). On a linear amplitude axis
the bin is drawn at its amplitude

$$A = A_\mathrm{ref}\,10^{L/20} \tag{360}$$

with $A_\mathrm{ref}$ the amplitude of 0 dB in the unit's linear counterpart (Section 96.4 settles which), and on a
linear power axis at

$$P = A^2 = A_\mathrm{ref}^2\,10^{L/10}. \tag{361}$$

With $A_\mathrm{t}$ the amplitude at the top of the plot and $A_\mathrm{b}$ the one at its baseline, the bin stands at
the fraction

$$y = \frac{A - A_\mathrm{b}}{A_\mathrm{t} - A_\mathrm{b}} \tag{362}$$

of the plot's height, and likewise with $P$ on a power axis. With the baseline at zero, $A_\mathrm{b} = 0$, and a plot
area $H$ pixels tall, a level stands one pixel high when $y H = 1$, that is when
$A/A_\mathrm{t} = 10^{(L - L_\mathrm{t})/20} = 1/H$, with $L_\mathrm{t}$ the level of the top. Solved for $L$:

$$
\begin{aligned}
L_1 &= L_\mathrm{t} - 20\log_{10} H \quad \text{(amplitude)}, \\
L_1 &= L_\mathrm{t} - 10\log_{10} H \quad \text{(power)}.
\end{aligned}
\tag{363}
$$

Everything below $L_1$ lies on the baseline. For a plot area of $H = 300$ pixels, for instance,
$20\log_{10} 300 = 49.54$ dB and $10\log_{10} 300 = 24.77$ dB: a linear amplitude axis shows the top 49.5 dB of the
range, a linear power axis the top 24.8 dB, against the 160 dB of the default dB scale (0 to −160 dBFS).

Figure 244 shows one made-up spectrum all three ways: a tone at −6 dBFS with two sidebands 100 Hz away at −32 dBFS,
a second harmonic at −70 dBFS, a third at −90 dBFS and a white floor near −147 dBFS per bin, analysed as the page does
(Hann window, 8192 points at 48 kHz). By Eq. (362) with Top at 0 dBFS and $H = 300$, the sidebands, 26 dB under the
tone, stand $10^{-32/20} \times 300 = 0.02512 \times 300 = 7.5$ pixels high on the amplitude axis and
$10^{-64/20} \times 300 = 0.19$ pixels on the power axis; the second harmonic stands $10^{-70/20} \times 300 = 0.095$
pixels high even on the amplitude axis. A linear axis is therefore a tool for the top few tens of dB: a tone's
sidebands and modulation, the relative amplitudes of strong tones, or a noise density once the top is set near the
floor. It is not a replacement for the dB axis in distortion work.

![Figure 244](figures/framework_spec_linear_compare.png)

*Figure 244. One made-up spectrum (a tone at −6 dBFS, sidebands at −32 dBFS 100 Hz away, harmonics at −70 and
−90 dBFS, a white floor near −147 dBFS per bin; Hann window, 8192 points at 48 kHz) on the dB axis the main page has,
as amplitude over Top's (Eq. 360 over $A_\mathrm{t}$) and as power over Top's (Eq. 361 over $P_\mathrm{t}$), Top at
0 dBFS. The tone reads 0.47 rather than 0.5 because it lies between two bins (the Hann window's scalloping). From
`scripts_archive/spec_linear/fig_spec_linear.py`.*

### 96.3 Choice A: the quantity on the axis

**A1, amplitude (Eq. 360).** The axis is in FS, V or Pa per bin, or FS/√Hz, V/√Hz or Pa/√Hz in the density view. A
level 6.02 dB under Top stands at half the height. V/√Hz is the unit in which noise densities are usually quoted, so
the density view in amplitude reads as a datasheet's noise plot. The 3D window's linear axis already shows amplitude,
so the two would agree. It shows the top 49.5 dB at $H = 300$ (Eq. 363).

**A2, power (Eq. 361).** The axis is in FS², V² or Pa² per bin, or per hertz in the density view (V²/Hz, a power
spectral density). Areas under the trace add as powers do, so the band power of a stretch of bins is the sum of their
heights. It shows only the top 24.8 dB at $H = 300$, half of A1's depth in dB, and a level 3.01 dB under Top stands at
half the height.

**A3, a logarithmic axis labelled in linear units.** The picture is the dB axis's, but the labels are amplitudes in
decades (1, 10, 100 nV/√Hz and so on), as noise plots are drawn on log-log axes. Each decade is 20 dB. Nothing is
hidden; the axis only reads in the unit a datasheet uses. It does not show a sideband as a fraction of its carrier.

A1 and A3 do not exclude each other: the axis could offer dB, linear and logarithmic in linear units.

### 96.4 Choice B: peak or rms in full scale

The page's dBFS reads a full-scale sine at 0 dBFS. For a bin of power $P_k$ (its mean square in FS²) the level is
$L_k = 10\log_{10} 2P_k$ (the information of Octave bands on the page, `rta-help` in `index.html`), so a sine of peak $a$ FS on
a bin has $P_k = a^2/2$ and reads $20\log_{10} a$. The levels in dBV, dBu and dB SPL are rms values: 0 dBV is 1 V rms,
and through a calibration of $K$ volts per FS a sine of peak $a$ FS has $V_\mathrm{rms} = K a/\sqrt{2}$ (Eq. 75).

**B1, as the 3D window: FS peak, V and Pa rms.** $A_\mathrm{ref} = 1$ FS, so a sine reads its peak in FS, while in
dBV it reads its rms in volts. A full-scale sine then reads 1 FS on one Units setting and $K/\sqrt{2}$ V on the other.
In the density view $A$ in FS/√Hz is a peak-referred density, a unit no datasheet uses.

**B2, rms everywhere.** The amplitude is the bin's rms value,

$$A_\mathrm{rms} = \sqrt{P_k} = \sqrt{\frac{10^{L_k/10}}{2}} = \frac{10^{L_k/20}}{\sqrt{2}}\ \mathrm{FS}, \tag{364}$$

so $A_\mathrm{ref} = 1/\sqrt{2} = 0.7071$ FS, and a full-scale sine reads 0.7071 FS rms. This agrees with the V and Pa
units, with the Meters page's rms in FS and with the lock-in's $X$ and $Y$ in FS rms, and the density view becomes a
true amplitude spectral density in FS/√Hz: a floor of −140 dBFS/√Hz, for instance, reads
$10^{-7}/\sqrt{2} = 7.07 \times 10^{-8}$ FS/√Hz. The 3D window's FS labels would then change by the same factor to
match (its V and Pa labels stay), or the two would differ by $\sqrt{2}$ in FS only.

### 96.5 Choice C: the range of a linear axis

The range matters more on a linear axis than on a dB axis, because a level far below the top is not merely small but
gone (Eq. 363).

**C1, Top's list as now, its amplitude at the top and zero at the baseline (the 3D window's way).** Bottom has no use
and is switched off; a drag zooms Y to any range of amplitudes. The lowest Top is 40 dB under the channel's full-scale
level; in the density view at 48 kHz, 8192 points and Hann the density shift is
$-10\log_{10}(1.50 \times 48000/8192) = -9.44$ dB, rounded up to 0, so the lowest Top is −40 dBFS/√Hz. A floor at −140 dBFS/√Hz lies 100 dB under it, at
$10^{-100/20} = 10^{-5}$ of the height, and can be seen only by zooming by that factor, a zoom that a change of units
drops again.

**C2, Top's list extended down to Bottom's range while the axis is linear.** The 20 dB steps are factors of 10 in
amplitude, so the top can lie up to 10 times above the largest value, which then fills only a tenth of the height.

**C3, a list of its own in 1-2-5 steps of the linear unit** (1, 2, 5 × $10^n$), from the full-scale amplitude down to
far below any floor, with an SI prefix (mV, µV, nV/√Hz). The largest value then fills at least 40 % of the height
(the worst case lies just above a step, as 2.01 under a top of 5). The list is long: from 1 FS down to 1 nFS it has 28
entries.

**C4, Auto.** The top follows the largest value shown, rounded up to a 1-2-5 step and kept while the values still fit,
as the scope's automatic range does (`scopeAutoRange`). It suits a noise density, where the floor is the largest
value, but it jumps when a tone appears.

C3 and C4 combine as the scope's Range list does: steps plus an Auto entry.

### 96.6 Choice D: the spectrogram

The spectrogram shows the level as a colour: today the colour index is
$j = \mathrm{round}\left(255\,(L - L_\mathrm{b})/(L_\mathrm{t} - L_\mathrm{b})\right)$, clipped to 0 to 255, with
$L_\mathrm{b}$ and $L_\mathrm{t}$ Bottom and Top of the colour scale (`sgPaintRow`). With a linear scale and zero at the bottom, the index is

$$j = \mathrm{round}\!\left(255\,\frac{A}{A_\mathrm{t}}\right), \tag{365}$$

which is 0, the bottom colour, for $A/A_\mathrm{t} < 1/510$, that is for levels more than $20\log_{10} 510 = 54.15$ dB
under Top on an amplitude scale and $10\log_{10} 510 = 27.08$ dB on a power scale. With the default colour scale of
−140 to 0 dB, each of the 256 colours spans $140/255 = 0.55$ dB instead. Most of a spectrogram of music or noise would
be the bottom colour on a linear scale; a tone, a sweep or a modulated carrier would stand out.

**D1,** the spectrogram has a linear colour scale with a switch of its own, beside its Top and Bottom. **D2,** one
switch sets both plots. **D3,** the spectrogram stays in dB. In D1 and D2 the slices under the spectrogram follow its
axis, and its range takes the same kind of control as Choice C.

### 96.7 Choice E: the cross-spectrum row

The engine sends the cross row as $10\log_{10}(2\lvert G_{ab}\rvert)$ or
$10\log_{10}(2\max(\mathrm{Re}\,G_{ab}, 0^+))$ (Section 10 of `interfaces.md`, `cross_form` 1 or 2), so its negative real parts are lost before the page
sees them and now leave gaps in the trace. **E1,** the cross row is drawn as it comes, the magnitude as any trace and
the real part with its negative parts on the baseline. **E2,** a third form, the signed real part, is added to the
engine, the stream and the gateway, and the linear axis then runs from $-A_\mathrm{t}$ to $+A_\mathrm{t}$ for the
cross row, so that a pair's polarity reads directly (Section 85). E2 is a build of its own in the engine.

### 96.8 Choice F: what follows the axis

By construction (Section 96.9) the traces, the octave bands (drawn from zero, each band's amplitude the square root of
its power by Eq. 364), the band power's shading, the J-test marks and the cursor readouts follow the axis; the cursor
readouts would show the linear value with the SI prefix that `CalUnits.prefix` already gives for V and Pa and their
densities. The rest is a choice. **F1,** the peaks list, the largest-tones line, the measurements and Save CSV stay
in dB: they are readings with their own units, and the CSV keeps every level exactly, from which Eq. (360) gives the
amplitude. **F2,** they all follow the axis. Apart from these, the 3D window keeps its own Level axis (**G1**), or the
main page's setting sets it when the window opens (**G2**).

### 96.9 The page converts the levels it already has

The frames carry levels in dBFS per bin, and the page adds each channel's offset and, in the density view, the density
shift as it draws (`Yof` in `drawSpectrum`, `off` in `sgScale`). The conversion to an amplitude can sit in the same
place (Figure 245): the spectrum's level-to-pixel function becomes Eq. (362) with Eq. (360), and the spectrogram's
colour index Eq. (365). The spectrum's trace draws, for each pixel column with several bins, the column's lowest and
highest level (`spectrumPath`). Eq. (360) increases with $L$, so the lowest and highest amplitudes belong to the same
bins as the lowest and highest levels, and converting the two drawn values gives the same picture as converting every
bin. The cost is one power of ten for each point drawn, at most two per pixel column, and one per pixel of a
spectrogram row as it is painted. The frames, the engine, the gateway, the measurements and Save CSV do not change.
The setting travels in the state's `spectrum_view` (Section 36.1 of `interfaces.md`) as a field `level_axis` beside
`units`, so that presets (Section 86) and programs over the REST routes (Section 50) carry and set it as they do the
Units.

![Figure 245](figures/framework_spec_linear_page.png)

*Figure 245. The design where the page converts the levels as it draws: the engine and the gateway send the frames
as now, in dBFS; the page adds the channel's offset as now, then converts each level to an amplitude when the Level
axis is linear, for the traces, the colours and the cursor readouts; Save CSV and the measurements stay in dB. From
`scripts_archive/spec_linear/fig_spec_linear.py`.*

The other design has the gateway send amplitudes in place of levels (Figure 246). The frames then come in two kinds,
which the page, the 3D window and every program reading the frames over the REST routes must tell apart by a flag,
and a page with the dB axis and another with the linear axis open at once would need different frames from the same
result. It gains nothing over the page's conversion, whose cost is small.

![Figure 246](figures/framework_spec_linear_gateway.png)

*Figure 246. The design where the gateway converts: a second kind of frame, flagged, that the main page, the 3D
window and programs over the REST routes must each tell apart, and Save CSV in levels or amplitudes depending on the
page that asked. From `scripts_archive/spec_linear/fig_spec_linear.py`.*

### 96.10 Decisions

*Table 219. The choices, each with its cases and their consequences.*

| Decision | Cases | Consequence |
|---|---|---|
| A. The quantity (Section 96.3) | A1 amplitude; A2 power; A3 a logarithmic axis labelled in linear units; A1 and A3 together | A1 shows the top 49.5 dB at 300 pixels and reads V/√Hz; A2 the top 24.8 dB, areas add as power; A3 hides nothing and reads as a log-log noise plot |
| B. FS peak or rms (Section 96.4) | B1 FS peak, V and Pa rms, as the 3D window; B2 rms everywhere, the 3D window changed to match | B1 gives a full-scale sine 1 FS but $K/\sqrt{2}$ V, and a peak-referred FS/√Hz; B2 gives 0.7071 FS rms, as the Meters and the lock-in, and a true FS/√Hz |
| C. The range (Section 96.5) | C1 Top's list, zero at the baseline; C2 Top's list extended; C3 1-2-5 steps of its own; C4 Auto; C3 with C4 | C1 cannot reach a noise floor without a zoom; C2 leaves the largest value at a tenth of the height at worst; C3 at 40 % at worst; C4 follows the largest value and jumps with a tone |
| D. The spectrogram (Section 96.6) | D1 a switch of its own; D2 one switch for both plots; D3 dB only | A linear colour scale shows only the top 54.2 dB (amplitude) or 27.1 dB (power) |
| E. The cross row (Section 96.7) | E1 as it comes; E2 a signed real part from the engine | E1 puts the negative real parts on the baseline; E2 is an engine, stream and gateway change |
| F. Readings and Save CSV (Section 96.8) | F1 stay in dB; F2 follow the axis | F1 changes nothing outside the plots; F2 changes the measurements' units and the CSV |
| G. The 3D window (Section 96.8) | G1 its own Level axis; G2 set from the main page when it opens | G1 as now; G2 one setting for all the level plots |
| H. Where the conversion is done (Section 96.9) | The page (Figure 245); the gateway (Figure 246) | The page changes alone; or a second kind of frame for every reader |
"""

raw = path.read_bytes().decode("utf-8")
if "\n## 96." in raw:
    sys.exit("framework_plan.md already holds Section 96")
eol = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n").rstrip("\n") + "\n" + TEXT
path.write_bytes(s.replace("\n", eol).encode("utf-8"))
print("appended Section 96")
