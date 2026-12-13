r"""framework_plan.md Section 58 as first written (the spectrum in density units: Eqs. 233 to 235, Table 115, Figure 158;
renumbered Section 60, Eqs. 236 to 238, Table 116 by density_merge_renumber.py when main had taken them) before the
References, and interfaces.md where the density view and the noise density's new reference touch it: the trace
route's ?units=density (Section 8.2), the measurements table's unit slot (Section 9.4), the readout's noise density
(the measurements' definitions), the engine's unused density scaling (Section 10's spectrum values), the main page's
units (Section 22.6) and the bubbles' table (Octave bands, Units). Run once from the repository's root:

    python notes/framework/scripts_archive/spectrum_density/density_docs.py"""
from pathlib import Path

ROOT = Path.cwd()


def edit(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        if s.count(a) != 1:
            raise SystemExit(f"{rel}: {s.count(a)} matches for:\n{a[:200]}")
        s = s.replace(a, b)
    p.write_bytes(s.replace("\n", nl).encode("utf-8"))
    print("edited", rel)


SECTION = r"""## 58. The spectrum in density units

A noise measurement is read as a spectral density, in volts per root hertz, and a spectrum in power per bin does not
give one directly: its noise floor falls by 3 dB for every doubling of the FFT length and moves with the window's
noise bandwidth, while a tone stays where it is. The user asked for a choice of dBFS/√Hz on the main page,
particularly with the two-channel cross-spectrum, whose purpose is to average away the noise the two channels do not
share and read the noise of a device under test below one channel's own floor (Section 14.1): that floor is only
comparable across settings in density units. The engine's Welch estimator could already give a density
(`welch_density`, scaling 1 of command 33), but nothing asked for it; the page showed dBFS per bin, and the
measurements table's noise density used dB relative to 1 FS²/Hz. The user chose a full-scale sine's power in 1 Hz as
0 dB, with the measurements table following it; the spectrogram, the spectrum's Save CSV and the cursor and peak
readouts following the choice; the conversion in the page; and building it at once.

### 58.1 From the power per bin to the density

The engine's spectrum (scaling 0) gives each bin $m$ as $L_\mathrm{p} = 10\log_{10}(2P_m)$ dBFS, with $P_m$ the bin's
one-sided power in FS², the power spectrum of [A4], Section 9, Eq. (23), p. 15, so that a sine of peak amplitude $A$
centred on a bin reads $20\log_{10}A$. The power spectral density is that power divided by the window's equivalent
noise bandwidth $B_N = \mathrm{NENBW}\,\Delta f$, where NENBW is the window's noise bandwidth in bins and $\Delta f$ the
bin width ([A4], Eqs. (21) and (22), p. 14, and Eq. (24), p. 16). With a full-scale sine's power, 0.5 FS², in 1 Hz as
0 dB, the density view reads

$$
L_\mathrm{d} = 10\log_{10}\frac{P_m / B_N}{0.5\ \mathrm{FS^2/Hz}} = L_\mathrm{p} - 10\log_{10}\frac{B_N}{1\ \mathrm{Hz}} ,
\qquad B_N = \mathrm{NENBW}\,\Delta f , \tag{233}
$$

in dBFS/√Hz: ten times the logarithm of a power density is twenty times that of the amplitude density, which is its
square root ([A4], Eq. (25), p. 16), so the number is the same in dBFS/Hz and in dBFS/√Hz, and the calibrated units
read as V/√Hz does. For the default spectrum, the flat-top window (NENBW = 3.7703 bins) with 8192 points at 48 kHz
($\Delta f = 48\,000/8192 = 5.859375$ Hz), $B_N = 3.7703 \times 5.859375 = 22.09$ Hz and every value moves by
$-10\log_{10}22.09 = -13.44$ dB. Relative to 1 FS²/Hz the same density reads $10\log_{10}2 = 3.01$ dB lower. Broadband
noise then reads the same whatever the FFT length and window; a tone reads lower by $10\log_{10}B_N$ and rises by 3 dB
for each doubling of the FFT length.

The cross-spectrum's row, $10\log_{10}(2\lvert G_{ab}\rvert)$ or $10\log_{10}(2\,\mathrm{Re}\,G_{ab})$ (Section 10),
scales as a power and takes the same shift, giving the cross-spectral density in dBFS/√Hz. Its part that the two
channels do not share falls as $1/\sqrt{m}$ with the $m$ frames averaged (Section 14.1), now against a floor that
stays put when the FFT length changes. The correlation forms are against lag, not frequency, and stay as they are.
An octave band's level is its band power $L_\mathrm{band}$ in dBFS; in the density view it reads the band's mean
density:

$$
L_\mathrm{band,d} = L_\mathrm{band} - 10\log_{10}\frac{f_\mathrm{hi} - f_\mathrm{lo}}{1\ \mathrm{Hz}} , \tag{234}
$$

where $f_\mathrm{lo}$ and $f_\mathrm{hi}$ are the band's edges: the 1/3-octave band at 1 kHz runs from
$1000/10^{0.05} = 891.25$ Hz to $1000 \times 10^{0.05} = 1122.02$ Hz, 230.77 Hz wide, and reads 23.63 dB below its band
power. With a calibration the level offsets of Eqs. (76) and (79) apply as they do to a level, giving dBV/√Hz (dB
relative to 1 V/√Hz), dBu/√Hz and dB SPL/√Hz, and the voltage noise density is

$$
e_n = K\,\frac{10^{L_\mathrm{d}/20}}{\sqrt{2}}\ \mathrm{V/\sqrt{Hz}} , \tag{235}
$$

with $K$ the input's V/FS (Eq. 75), the $\sqrt 2$ being a full-scale sine's rms of $1/\sqrt2$ FS. For $K = 2$ V/FS and
$L_\mathrm{d} = -138$ dBFS/√Hz, $e_n = 2 \times 10^{-6.9} / \sqrt{2} = 1.78 \times 10^{-7}$ V/√Hz, 178 nV/√Hz. The
measurements' noise density takes the same reference: $10\log_{10}(2 P_N/\Delta f_\mathrm{band})$ dBFS/√Hz, with
$P_N$ the noise power over the band and $\Delta f_\mathrm{band}$ its width, 3.01 dB above the former dB re FS²/Hz; in
V/√Hz it is unchanged.

### 58.2 What follows the choice

The Units list beside the spectrum's scale (dBFS per bin or dBFS/√Hz) is the page's own, kept by the browser as the
scale's lists are, and its bubble gives the rule. Table 115 lists what follows it.

*Table 115. What the main page's Units list changes.*

| Item | In the density view (dBFS/√Hz) |
|---|---|
| The spectrum's channel rows | Shifted by $-10\log_{10} B_N$ (Eq. 233), $B_N$ from the window in force and the bin width |
| The cross-spectrum row (magnitude, real part) | The same shift; the correlation forms unchanged |
| The octave bands (RTA) | Each band's mean density (Eq. 234) |
| The spectrogram and its slices | Shifted by its own $-10\log_{10}(\mathrm{NENBW}\,\Delta f)$, from its own window and bin width |
| The scale's top and the lists' texts | The top moves by the shift rounded up to 10 dB; the lists name dBFS/√Hz |
| The cursors and the peak list | The shifted value, per √Hz |
| The spectrum's Save CSV | `?units=density`: the values shifted, −300 kept, the unit dBFS/sqrt(Hz), `units` and `enbw_hz` in the info |
| The measurements table's noise density | Not affected: always in dBFS/√Hz |
| The measurements, the band power box, the peak finding | Not affected: in power, as the engine computes them |

The page converts what it draws, with the noise bandwidth of the window in force from the state (`enbw_bins`) and the
bin width of the frame; the engine and the gateway keep the power scaling, so the measurements, the band power and the
peak finding are untouched. The gateway converts only the spectrum's Save CSV, when the link asks with
`?units=density`; a snapshot of the Files page keeps dBFS per bin, with `enbw_bins` and the bin width in its info, from
which Eq. (233) gives the density. The engine's own density scaling stays unused.

### 58.3 What was checked

`frontend/checks/page_logic_check.js` switches the Units list to dBFS/√Hz and back: the spectrum's shift is
$-10\log_{10}(3.7703 \times 5.859375) = -13.4423$ dB to $10^{-12}$, the scale's top $-10$, the axis and the list's
texts in dBFS/√Hz ($-170$ dBFS/√Hz at the bottom), the Save CSV link with `?units=density`, the spectrogram's offset
$-10\log_{10}(1.5 \times 23.4375) = -15.4600$ dB more, the peak list's $-20$ dBFS tone at $-33.44$ dBFS/√Hz, and every
one as before back at dBFS per bin; its measurements table reads the noise density in dBFS/√Hz, dBV/√Hz, dBu/√Hz and
dB SPL/√Hz and, by Eq. (235), 178.0 nV/√Hz. `gateway/checks/files_check.cpp` fetches the spectrum's Save CSV with and
without `?units=density` from the stand-in mappings: `enbw_hz` equals NENBW times the bin width, the unit line reads
dBFS/sqrt(Hz), every value is the power file's less $10\log_{10}$ `enbw_hz` (largest error 0), and the two −300 values
stay. `frontend/checks/processing_checks.py` gives white noise's density as $-120.774$ dBFS/√Hz against
$10\log_{10}(\sigma^2/(f_s/2)/0.5) = -120.792$ (tolerance 0.1 dB). The reference data of `main_check`, `sweep_check` and
`files_check` were brought to the new reference (every computed noise density 3.0103 dB higher, the rows' labels, and
the calibrated rows per √Hz). On the Linux mini PC `frontend/checks/page_render_check.py` turns the view on with the
cross-spectrum running (Figure 158): the axis, the cross row and the spectrogram read dBFS/√Hz, the shift is
$-13.44$ dB and the top $-10$, and the gateway's Save CSV comes in dBFS/sqrt(Hz). All 29 gateway check programs, the
22 Node page checks, `all_pages_render_check.py` and `usability_interactions_check.py` pass.

![Figure 158](figures/framework_spectrum_density.png)

*Figure 158. The main page in the density view with the cross-spectrum of the two inputs (real part, green), room
noise at the input of the Linux mini PC: the spectrum (8192 points, flat-top window, ENBW 22.09 Hz) from −10 to
−170 dBFS/√Hz, the spectrogram's colour scale (2048 points, Hann window, ENBW 35.16 Hz) from −10 to −150 dBFS/√Hz.*

"""

edit("notes/framework/framework_plan.md", [
    ("## References\n", SECTION + "## References\n"),
])

edit("notes/framework/interfaces.md", [
    ("""`lockin`, the lock-in's newest snapshot, `lockin_stream`, its history, or `meters`, the meters' newest interval) as CSV, as a download; the plots' Save CSV links |""",
     """`lockin`, the lock-in's newest snapshot, `lockin_stream`, its history, or `meters`, the meters' newest interval) as CSV, as a download; the plots' Save CSV links. `spectrum.csv?units=density` gives the spectrum in dBFS/sqrt(Hz), each value less $10\\log_{10}$ of the window's noise bandwidth in Hz, −300 kept, with `units` and `enbw_hz` in its info (the main page's density view, plan Section 60) |"""),
    ("""   channel alike, each row's channels share its unit, and the label carries it: "Level (dBFS)", "Noise density
   (dB re FS²/Hz)", "THD (%)" and "THD (dB)".""", """   channel alike, each row's channels share its unit, and the label carries it: "Level (dBFS)", "Noise density
   (dBFS/√Hz)", "THD (%)" and "THD (dB)"."""),
    ("""   units that take one (`mtUnitSlot`); in volts beside full scale that is "dB re FS²/Hz", 12 characters, so a
   channel's column is 10 + 1 + 12 + 1 = 24 characters and the tables scroll.""",
     """   units that take one (`mtUnitSlot`); in volts beside full scale that is "dBFS/√Hz", 8 characters, so a channel's
   column is 10 + 1 + 8 + 1 = 20 characters and the tables scroll."""),
    ("""  as an rms level $10 \\log_{10}(2 P_N)$ dBFS and as a mean density $10 \\log_{10}(P_N/\\Delta f_\\mathrm{band})$ dB relative
  to FS²/Hz;""", """  as an rms level $10 \\log_{10}(2 P_N)$ dBFS and as a mean density $10 \\log_{10}(2 P_N/\\Delta f_\\mathrm{band})$ in
  dBFS/√Hz, a full-scale sine's power in 1 Hz as 0 dB (plan, Section 60);"""),
    ("""scaling it is the one-sided density $10 \\log_{10} S$ in dB relative to FS²/Hz. A bin with no power reads $-300$.""",
     """scaling it is the one-sided density $10 \\log_{10} S$ in dB relative to FS²/Hz; no page asks for it, since the main
page's density view converts the power scaling itself (plan, Section 60). A bin with no power reads $-300$."""),
    ("""plan's Eqs. (75), (76) and (79): the scope's traces and measurements in V; the spectrum's levels in dBV, dBu or dB SPL
and its density in V/√Hz;""", """plan's Eqs. (75), (76) and (79): the scope's traces and measurements in V; the spectrum's levels in dBV, dBu or dB SPL,
and in its density view (plan, Section 60) in dBV/√Hz, dBu/√Hz or dB SPL/√Hz, and the measurements' noise density in
V/√Hz;"""),
    ("""   | Main | Octave bands | The IEC 61260-1 bands and the power summed per band |""",
     """   | Main | Octave bands | The IEC 61260-1 bands and the power summed per band |
   | Main | Units (spectrum) | dBFS per bin against dBFS/√Hz, the shift by the noise bandwidth, what follows the choice |"""),
])
