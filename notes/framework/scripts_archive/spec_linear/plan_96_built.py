"""Plan Section 96.12: the linear Level axis as built, with Figure 258, inserted at the end of Section 96 (before
Section 97). Keeps the file's line ends; refuses to run twice. Argument: the repository root.
"""
import sys
from pathlib import Path

path = Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "notes" / "framework" / "framework_plan.md"

TEXT = r"""
### 96.12 As built

The build follows Section 96.11, with three points settled in it.

**The engine (cross form 5).** Forms 3 and 4 were already the correlations of Section 51, so the signed real part is
cross form 5 (`CROSS_REAL_SIGNED`, `engine/src/spectrum.h`), not 3 as Section 96.11 put it. The cross row then holds
$2\,\mathrm{Re}\,G_{ab}$ in FS² in the power scaling ($\mathrm{Re}\,G_{ab}$ in FS²/Hz in the density scaling) as plain
32-bit floats, the value whose $10\log_{10}$ form 2 writes; command 37 takes form 5. `core_checks` reads it on the test
source's pair, a tone $\pi/4$ apart at 0.25 FS: $0.25^2 \cos(\pi/4) = 0.044194$ FS², and its negative with the second
channel inverted.

**The gateway.** The spectrum message's `cross` takes `real_signed`; the gateway's own spectrum, for an engine without
a results mapping, takes it as `real`. The spectrum frame to the page carries flag bit 2 when its cross row is form 5,
since a page cannot tell linear values from levels otherwise. `spectrum_view` keeps `level_axis` and `sg_level_axis`
(`"db"` or `"linear"`), so that presets and the REST routes carry them. Save CSV of the spectrum on the linear axis is
asked for with `?axis=linear`, as the density view is with `?units=density`, rather than taken from `spectrum_view` as
Section 96.11 said: a program over the REST routes then chooses the file it gets, whatever the page shows. The file
holds rms amplitudes in FS rms (FS rms/sqrt(Hz) in the density view), $10^{L/20}/\sqrt{2}$ of each level and 0 for
−300, the signed cross row as $\mathrm{sgn}(x)\sqrt{\lvert x \rvert/2}$, and on the dB axis the signed row as
$10\log_{10}$ of its positive part, −300 elsewhere (`spectrum_csv_value`). The file stays in full scale, as the dB file
stays in dBFS, so the calibration's volts do not reach it.

**The main page.** The Spectrum and Spectrogram panels each have a Level axis, dB or Linear, under Units and under the
colour scale's lists. On the linear axis the levels are drawn by Eqs. (360), (362) and (364); Top of the scale becomes
Auto and the 28 steps of Section 96.5, C3, labelled in the unit shown, and the headings' Top and Bottom give way to a
linear Top with Auto. Auto takes the 1-2-5 step at or above the largest amplitude drawn and keeps it while the values
stay under it and fill at least a third of it, as the scope's automatic range keeps a range; on the spectrum it reads the
shown channels' bins in the frequency range (their octave bands while those are on) and the cross row, on the
spectrogram every row kept, painting every row again when a new row rises above it. The signed cross row is kept as it
came for the linear axis and given to everything else as form 2 would give it, so the dB axis, the readouts and the
peaks are unchanged by it; while it is drawn, the axis runs from $-$Top to $+$Top. Full scale below 0.01 is written with
a power of ten in steps of three ("×10⁻⁹ FS rms" in Figure 258's readout), since units.js gives FS no SI prefix. The
cursor readouts, the largest tones and the measurements follow Section 96.11; in the table, values in full scale below
0.001 take scientific notation, and the band power's box, which already gives each channel's level and rms, and the
waveform table do not change. The 3D window takes $1/\sqrt{2}$ FS for dBFS and the "rms" units, and opens with the
spectrogram's Level axis, sent in its context as `laxis`.

![Figure 258](figures/framework_spec_linear_built.png)

*Figure 258. The spectrum and the spectrogram on their linear Level axes, Top on Auto: a made-up spectrum of two
channels (a tone at −6 dBFS with sidebands at −32 dBFS and a floor near −140 dBFS) and the signed real part of their
cross-spectrum, negative at the tone, so that the axis runs from −0.5 to 0.5 FS rms; the pointer at 692.8 Hz, its
readout in FS rms with the floor's values in ×10⁻⁹ FS rms; and 120 spectrogram rows of a tone moving from 2 to 3 kHz,
the colour bar from 0 to 0.5 FS rms. Rendered by `scripts_archive/spec_linear/render_linear_axis.py` in a headless Edge
against the stand-in pages, without an engine or a gateway.*

**What is not done.** The measurements' own Save CSV (the trace `measurements`) keeps its values in dB and per cent as
before: it writes each of the readout's fields under its own key and unit, and nothing in it follows a page's axis.

**The checks.** The engine's `core_checks` (four new checks) and `spectrum_extras_checks` pass; every gateway check
program passes (35), `files_check` with 16 new checks of the linear file and of `spectrum_csv_value`, and
`preset_check` with the two new fields. The 27 page checks pass: `page_logic_check` gains 29 checks of the linear axis
(the units and references, the steps, Auto, the prefixes, the per-cent and ratio cells, the signed cross row drawn below
zero with Auto's top 0.1 FS rms over a tone at −20 dBFS, the link, the view sent, the largest tone at 0.07071 FS rms,
the table's level, harmonic, SNR and noise density, the spectrogram's scale and the 3D window's context), and
`waterfall_page_check` takes the rms references in place of the peak ones (0 dBFS at Top now 0.7071 FS rms; 0.5 FS rms
3.01 dB under it). Figure 258's render was looked at, and so was the dB axis after it; its first version showed the
heading's linear Top as "–" under Auto, refreshed before the first draw, and the headings are now refreshed at each
linear draw.
"""

raw = path.read_bytes().decode("utf-8")
eol = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")
if "\n### 96.12 " in s:
    sys.exit("96.12 exists already")
anchor = "\n## 97. "
if s.count(anchor) != 1:
    sys.exit("Section 97 not found once")
i = s.index(anchor)
s = s[:i].rstrip("\n") + "\n" + TEXT + s[i:]
path.write_bytes(s.replace("\n", eol).encode("utf-8"))
print("inserted 96.12")
