"""interfaces.md: the linear Level axis as built (plan Section 96): the spectrum message's cross form real_signed
(Section 8), the frame's flag bit 2 for a linear signed cross row, Save CSV's ?axis=linear, the results mapping's
cross_form 5 and its row (Section 10), command 37's forms, the accepted cross names, the main page's Level axes
(Section 22.6), the 3D window's context, labels and Level axis (Section 35), and spectrum_view's two new fields
(Section 36.1). Argument: the repository root.
"""
import sys
from pathlib import Path

p = Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "notes" / "framework" / "interfaces.md"
raw = p.read_bytes().decode("utf-8")
eol = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")

LEVEL_AXIS = """

**The linear Level axis (plan Section 96).** The Spectrum panel's Level axis (`spec-laxis`: `db`, the default, or
`lin`) and the Spectrogram panel's (`sg-laxis`, the same) are kept in the browser and in the gateway's `spectrum_view`
(Section 36.1) as `level_axis` and `sg_level_axis` (`"db"` or `"linear"`). On a linear axis a level $L$ in the units
shown is drawn as its rms amplitude $A = A_\\mathrm{ref}\\,10^{L/20}$ (plan Eq. 364), $A_\\mathrm{ref}$ being
$1/\\sqrt{2}$ FS for dBFS (a full-scale sine reads 0.7071 FS rms), 1 V for dBV, $\\sqrt{0.6}$ V for dBu and 20 µPa for
dB SPL; the unit is the level's base unit followed by "rms" per bin (FS rms, V rms, Pa rms) or its "/√Hz" in the density
view (`linearOf` in `app.js`). Volts and pascals take their SI prefix (`CalUnits.prefix`); full scale below 0.01 takes a
power of ten in steps of three in the unit ("×10⁻⁶ FS rms", `linPrefix`). Top of the scale is then a list of its own
(`ytop-lin`, `sg-top-lin`, not `data-persist` but kept under the same key by `app.js`, since its options depend on the
units): Auto and 28 steps of 1, 2 and 5 times a power of ten, from the first at or above the full-scale amplitude (the
dB list's 0 converted) down to $10^{-9}$ of it, labelled in the unit shown. Auto takes the step at or above the largest
amplitude drawn (the spectrum: the shown channels' bins in the frequency range, or their octave bands, and the cross
row; the spectrogram: every row kept) and keeps it while the values stay under it and fill at least a third of it
(`linAutoTop`). Bottom is not used, its list and heading controls hidden; the baseline is zero, or $-$Top while the
signed cross row is drawn (cross form `real_signed`), which then runs below zero as
$\\mathrm{sgn}(x)\\,A_\\mathrm{ref}\\sqrt{\\lvert x \\rvert}\\,10^{o/20}$, $x$ the row's linear value and $o$ the cross row's
offset and density shift. The heading's Top and Bottom give way to a linear Top (`spec-ylin-dn`, `-val`, `-up`, `-auto`;
`sg-ylin-*`, Section 9.2) over the same list. The spectrogram's colour index is $255\\,A/A_\\mathrm{top}$ (plan Eq. 365),
its colour bar and slices in the same amplitudes. On the spectrum's linear axis the cursor readouts and the largest tones
show amplitudes; in the Measurements table the levels (Level, Noise in band, Noise density, Noise A-weighted) show as
rms amplitudes, the channels of one unit in one prefix and full scale below 0.001 in scientific notation; the harmonics,
the J-test lines and the crosstalk, ratios below 0 dB, in per cent, $100 \\cdot 10^{R/20}$ (plan Eq. 366, scientific
notation below $10^{-4}$ %); SINAD, SNR, SNR A-weighted and the two dynamic ranges as the plain ratio $10^{R/20}$ in
scientific notation (Eq. 367); the rows with a per-cent twin (THD, THD+N, IMD, DIM, Multitone TD+N) keep both rows, and
the waveform table does not change. Save CSV adds `axis=linear` to its query (Section 8). The 3D window opens with the
spectrogram's Level axis (Section 35)."""

pairs = [
    ("`cross` (`off`, `real` or `magnitude`: the cross-spectrum of the pair, Section 14.1)",
     "`cross` (`off`, `real`, `magnitude` or `real_signed`: the cross-spectrum of the pair, Section 14.1; `real_signed`, "
     "the real part with its sign, the engine's alone, comes in linear values, plan Section 96)"),
    ("the cross row with flag bit 1 of the page's header for flag bit 5 of the result), and a",
     "the cross row with flag bit 1 of the page's header for flag bit 5 of the result, and flag bit 2 when that row is the\n"
     "signed real part, cross form 5, in linear values rather than dB; plan Section 96), and a"),
    ("with `units` and `enbw_hz` in its info (the main page's density view, plan Section 60) |",
     "with `units` and `enbw_hz` in its info (the main page's density view, plan Section 60); `axis=linear`, alone or "
     "with `units=density` (`?units=density&axis=linear`), gives rms amplitudes in FS rms or FS rms/sqrt(Hz), "
     "$10^{L/20}/\\sqrt{2}$ of each level $L$ and 0 for −300, the signed cross row as "
     "$\\mathrm{sgn}(x)\\sqrt{\\lvert x \\rvert/2}$, with `level_axis` in its info (the main page's linear Level axis, "
     "plan Section 96; `spectrum_csv_value`) |"),
    ("| 128 | `cross_form` | 32-bit unsigned | Spectrum: 0 no cross row, 1 the magnitude $\\lvert G_{ab} \\rvert$, 2 the real part $\\max(\\mathrm{Re}\\,G_{ab}, 0^+)$ |",
     "| 128 | `cross_form` | 32-bit unsigned | Spectrum: 0 no cross row, 1 the magnitude $\\lvert G_{ab} \\rvert$, 2 the real part $\\max(\\mathrm{Re}\\,G_{ab}, 0^+)$, 3 and 4 the correlation against lag (Section 30.1), 5 the real part with its sign, linear (plan Section 96) |"),
    ("""channels compares with the channels' rows, and $-300$ where the value is not positive.""",
     """channels compares with the channels' rows, and $-300$ where the value is not positive. Cross form 5 writes the
real part with its sign as the linear value whose $10 \\log_{10}$ form 2 would write, $2\\,\\mathrm{Re}\\,G_{ab}$ in FS² in
the power scaling ($\\mathrm{Re}\\,G_{ab}$ in FS²/Hz in the density scaling), so that the main page's linear Level axis can
draw it below zero (plan Section 96)."""),
    ("`iargs[0]` form (0 off, 1 magnitude, 2 real part)",
     "`iargs[0]` form (0 off, 1 magnitude, 2 real part, 3 and 4 the correlations, 5 the real part with its sign, linear)"),
    ("""`state.spectrum.cross` accepts `"off"`, `"magnitude"`, `"real"`, `"correlation"` and
`"correlation_phat"` (the gateway's fallback spectrum without an engine results mapping treats the correlation forms as
`"off"`).""",
     """`state.spectrum.cross` accepts `"off"`, `"magnitude"`, `"real"`, `"correlation"`,
`"correlation_phat"` and `"real_signed"` (the gateway's fallback spectrum without an engine results mapping treats the
correlation forms as `"off"` and the signed real part as `"real"`)."""),
    ("""2 or 5 times a power of ten, in FS for dBFS (a sine's peak), V for dBV and dBu and Pa for dB SPL (rms), per √Hz in the
density view, with the unit's prefix (mV, µPa; FS takes none);""",
     """2 or 5 times a power of ten, as rms amplitudes in FS rms for dBFS (a full-scale sine reads 0.7071 FS rms, as on the
main page, plan Section 96), V rms for dBV and dBu and Pa rms for dB SPL, per √Hz in the density view, with the unit's
prefix (mV, µPa; FS takes none);"""),
    ("""Level axis (`wf-laxis`:
`db`, the default, or `lin`);""",
     """Level axis (`wf-laxis`:
`db`, the default, or `lin`; set to the main page's spectrogram Level axis, the context's `laxis`, when the window
opens, and the window's own after that);"""),
    ("`fftWindow` (the spectrogram's window as its list names it); `held` (the main page's display held) |",
     "`fftWindow` (the spectrogram's window as its list names it); `held` (the main page's display held); `laxis` (the "
     "spectrogram's Level axis, `db` or `lin`, which the window takes when it opens) |"),
    ("| `spectrum_view` | The main page's `units` (\"power\" or \"density\"), `octave_bands: {on, bands}` and `band_power: {on, lo_hz, hi_hz}`; the page computes all three as before |",
     "| `spectrum_view` | The main page's `units` (\"power\" or \"density\"), `octave_bands: {on, bands}`, `band_power: {on, lo_hz, hi_hz}`, `level_axis` and `sg_level_axis` (\"db\" or \"linear\", the spectrum's and the spectrogram's Level axes, plan Section 96); the page computes all of them as before |"),
]
for a, b in pairs:
    if s.count(a) != 1:
        sys.exit("not found once: " + a[:80])
    s = s.replace(a, b)

anchor = "\n### 22.7 Checks"
if s.count(anchor) != 1:
    sys.exit("22.7 not found once")
i = s.index(anchor)
s = s[:i].rstrip("\n") + LEVEL_AXIS + "\n" + s[i:]
p.write_bytes(s.replace("\n", eol).encode("utf-8"))
print("edited")
