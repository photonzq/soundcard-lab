"""Adds Stanford Research Systems' SR785 to notes/framework/hp_dsa_comparison.md: the title and the introduction,
Section 1 (its sources and the program's commit), Section 5 (what the SR785 measures that HP's analysers did not), a
Section 7 with Table 3 and Figure 2, and the sources SR1 and SR2; and the figure script's row in
scripts_archive/README.md. Each anchor must occur exactly once.

    python edit_dsa_comparison_sr785.py <path to notes/framework>"""
import sys
from pathlib import Path

root = Path(sys.argv[1])

SECTION7 = r"""## 7. Stanford Research Systems' SR785

The SR785 is a two-channel dynamic signal analyser from dc to 102.4 kHz, the successor of the SR780, listed at
USD 15 950 (SR1 p. 1) and now discontinued (SR2). It covers the 35670A's ground measurement group by measurement group,
FFT, correlation, octave, swept sine, order tracking, time capture and time histogram (SR1 p. 1), and in places goes
further. Table 3 lists its capabilities as its datasheet gives them, marked against the program as in Table 1, and
Figure 2 counts the marks; Figure 1 and Section 3 stay with HP's analysers.

*Table 3. The SR785's capabilities and the program's state. Source: the SR785's datasheet (SR1) with its page, or its
product page (SR2). Plan sections are those of `framework_plan.md`.*

| Area | SR785 capability | Source | Here | Where it is here, or what is missing |
|---|---|---|---|---|
| Spectrum | FFT of 100, 200, 400 or 800 lines, real time to 102.4 kHz | SR1 pp. 5, 6 | Built | FFT of 256 to 524 288 points at the stream's rate, computed by the engine |
| Spectrum | Spans from 195.3 mHz to 102.4 kHz with any start frequency (zoom) | SR1 p. 6 | Partly | As Table 1: single frequencies by the lock-in and the harmonic demodulator, fine resolution only from long FFTs of the whole band |
| Spectrum | Each input its own single-channel analyser, with its own span, centre, resolution and averaging: a wide band and a zoom at once | SR1 pp. 1, 6 | Missing | One FFT length, window and average for every input |
| Spectrum | Vector, rms, unaveraged and peak-hold versions of every measurement acquired at once, shown without taking the data again | SR1 p. 1 | Missing | One averaging kind in force at a time |
| Spectrum | Averaging: rms, vector, peak hold, linear, exponential, percent overlap, overload reject, preview of each record | SR1 pp. 2, 5 | Partly | Linear, exponential and peak hold, overlap up to 87.5 %, the vector average of triggered frames (Section 52), clipped frames left out (Section 51.2); no preview and accept |
| Spectrum | Windows: Hanning, Blackman-Harris, flat top, Kaiser, force and exponential, user-defined, time-limited (±T/2, ±T/4, T/2), uniform | SR1 p. 5 | Partly | Rectangular, Hann, Blackman–Harris of 4 and 7 terms and four flat tops (Section 63); no Kaiser, force, exponential, user-defined or time-limited window |
| Spectrum | Linear, power and cross spectrum, power spectral density, coherence, frequency response | SR1 p. 5 | Built | Main page in dBFS per bin or as a density (Section 60), its cross-spectrum, the FRA page |
| Spectrum | Time record, cross- and autocorrelation, orbit (one input against the other) | SR1 p. 5 | Partly | Scope; cross-correlation against lag (Section 51.1); no autocorrelation and no orbit display |
| Spectrum | Histogram, probability density and cumulative distribution, with sample rate, samples and bins set | SR1 pp. 3, 5 | Built | Meters page (Section 42) |
| Spectrum | Real-time 1/1, 1/3 and 1/12 octave bands to ANSI S1.11-1986 Order 3 Type 1-D and IEC 225-1966, from 0.091 Hz to 40 kHz on one input (20 kHz on two), equal-confidence averaging | SR1 pp. 2, 7 | Partly | Bands of 1/1 to 1/24 octave with the centres and edges of IEC 61260-1, summed from the FFT's bins; not a conforming filter bank, no equal-confidence averaging |
| Spectrum | Sound level: Impulse, Peak, Fast, Slow and $L_\mathrm{eq}$ to ANSI S1.4-1983 and IEC 651-1979 Type 0; A, B and C weighting | SR1 pp. 2, 7 | Partly | Meters page: Fast, Slow, $L_\mathrm{eq}$ and the largest Fast level with A, C and Z weighting (IEC 61672-1), and a peak hold; no Impulse time weighting, no B weighting |
| Spectrum | Centile exceedance statistics of each octave band and of $L_\mathrm{eq}$ | SR1 pp. 2, 5 | Missing | The Meters trend keeps the levels over time (Section 55), but no percentile level is computed |
| Spectrum | Waterfall of FFT, octave and order measurements, stored every $n$ records (octave as fast as every 4 ms), with skew, threshold and slices | SR1 pp. 2, 4 | Partly | Spectrogram of the FFT with slices at the cursor (Section 51.4); no line waterfall, skew or octave waterfall |
| Spectrum | Order tracking: order maps, up to 400 tracked orders, order steps of 0.0075 to 1, run-up and run-down in polar and in magnitude and phase, rpm profile | SR1 pp. 2, 7 | Missing | As Table 1: a tachometer channel and resampling against it are needed |
| Spectrum | Markers: harmonic, band and sideband, THD, THD+N, sideband power, total power, peak find, linked dual-trace, absolute and relative | SR1 pp. 4, 5 | Partly | Harmonics with THD and THD+N in the measurements table, band power (Section 51.3), the list of peaks, cursors on every plot; no sideband-power marker |
| Spectrum | Marker statistics: maximum, minimum, mean and standard deviation over a section of the display | SR1 p. 4 | Missing | Statistics exist over time (lock-in, meters), not over a section of a trace |
| Spectrum | Frequency and damping marker for a single mode | SR1 pp. 4, 5 | Missing | The nearest is the fit of a loudspeaker's resonance on the Impedance page (Section 49) |
| Spectrum | Data tables of up to 100 points; limit tables of up to 100 segments with go/no-go | SR1 p. 4 | Partly | Limit lines with pass and fail on the FRA magnitude (Section 51.7); no data tables, no limits on the spectrum |
| Spectrum | User math on rms, vector and unaveraged data, stored files and constants: FFT and its inverse, $j\omega$, $d/dx$, log, exp, group delay, A, B and C weighting, at full rate | SR1 pp. 3–5 | Partly | As Table 1: a stored response, its difference and its ratio on the FRA page (Section 51.7), group delay; no general arithmetic |
| Spectrum | Transducer units: V/EU, EU/V or dB; m, in, m/s², g, kg, lb, N, dyn, Pa, bar; dB SPL, V, V², dBV, dBm, V²/Hz, V/√Hz | SR1 pp. 3, 5 | Partly | Volts, dBV, dBu and dB SPL through the calibration (Section 29), densities per √Hz (Section 60); no other engineering units, no dBm |
| Spectrum | Views: magnitude (linear, log, dB, squared), real and imaginary part, phase, unwrapped phase, Nichols, Nyquist, polar | SR1 p. 5 | Partly | Magnitude in dB, wrapped and unwrapped phase, Nyquist and Nichols loop plots on the FRA page (Section 51.6); real and imaginary parts only as the Impedance page's $R_s$ and $X_s$; no polar view |
| Spectrum | Displays: single, dual, both inputs overlaid, saved traces under live data, zoom and pan | SR1 pp. 4, 5 | Partly | Every input on one plot and several plots on a page; a stored trace under live data on the FRA page only |
| Generator | Sine and two-tone sine with harmonics below −80 dBc, white and pink noise, chirp, burst noise, burst chirp, swept sine | SR1 pp. 3, 5, 7 | Built | Four tones, noises, bursts, chirps and the MLS on the Generator and FRA pages; the distortion is the interface's |
| Generator | Arbitrary waveform of up to 2 Msamples from its memory or the capture buffer, at a variable output rate | SR1 pp. 3, 7 | Built | Tables from files and recordings, and files played from disk (Section 48) |
| Generator | Output from 0.1 mVp to 5 Vp in 0.1 mVp steps, dc offset to ±5 V, below 5 Ω, ±100 mA | SR1 p. 7 | Hardware | The interface's output; sound cards block dc |
| Response | Swept sine with 145 dB of dynamic range, the input range, the source level and the frequency resolution chosen automatically | SR1 pp. 3, 7 | Missing | As Table 1: the steps are fixed before the run, at one level |
| Response | Up to 2000 points, linear or logarithmic over up to eight decades | SR1 p. 3 | Partly | Any number of logarithmically spaced points (Section 57); no linear spacing; the decades are bounded by the interface's band |
| Response | Curve fit with 20 poles and 20 zeros (non-iterative rational fraction) of FFT and swept-sine data, the order chosen automatically or by hand; pole-zero, pole-residue and polynomial forms; synthesis with gain, delay and frequency scale | SR1 pp. 4, 7 | Missing | As Table 1: the filter editor synthesises from poles and zeros; the fit is planned (Section 34) |
| Response | Impact testing: preview and accept or reject each record, force and exponential windows | SR1 pp. 2, 5 | Missing | As Table 1: no hammer workflow |
| Data | Time capture of both inputs at 262 144 Sa/s, 2 Msamples (8 Msamples optional), played back into every measurement group but swept sine, with the results panned along the capture | SR1 pp. 3, 5, 7 | Partly | As Table 1: recordings stream to disk for hours; reading them back into the analyses is not built |
| Data | Triggering: continuous, internal, external analogue or TTL, source, automatic or manual arming, GPIB, rpm step, time step; up to 8000 samples before and 100 000 after the trigger | SR1 pp. 5, 6 | Partly | Scope: an edge on any input (which can carry an external trigger) or the generator's tone, auto, normal, free running and single, holdoff and the share before the trigger; no TTL input, rpm or time steps, or delay after the trigger |
| Data | Remote control of every function over IEEE-488.2 and RS-232 | SR1 p. 7 | Partly | As Table 1: the engine's command ring and the Python library; a program interface is planned (Section 50) |
| Data | Printing and plotting (PCL, PostScript, HP-GL), GIF, PCX and EPS files, an annotation editor, a USB drive | SR1 pp. 4, 7 | Partly | CSV, WAV and HDF5 files and snapshots on the Files page; no printable report and no annotation |
| Data | Conversion to ASCII, Universal File Format, HP SDF and MATLAB MAT; SDF and SR780 files read; a viewing program for Windows | SR1 pp. 4, 5 | Partly | CSV and HDF5, which MATLAB reads; no UFF, SDF or MAT file, and no import of other instruments' files |
| Hardware | Dc to 102.4 kHz, ac coupling at 0.16 Hz | SR1 pp. 1, 6 | Hardware | Sound cards block dc below a few hertz |
| Hardware | Inputs from −50 to +34 dBV full scale in 2 dB steps, 57 Vp at most, single-ended or differential, floating or grounded, 1 MΩ with 50 pF, 90 dB common-mode rejection at 1 kHz | SR1 p. 6 | Hardware | The interface's own inputs and gain, set from the Input settings |
| Hardware | ICP supply of 4.8 mA at 26 V; an analogue A-weighting filter ahead of the converter | SR1 p. 6 | Hardware | Phantom power only, on interfaces that have it; the A weighting is computed |
| Hardware | Tachometer input, 1 to 2048 pulses per revolution, rpm to ±50 ppm | SR1 p. 6 | Hardware | As Table 1: an audio channel could carry the pulses |
| Hardware | Specified performance: 90 dB dynamic range typical (80 dB guaranteed) in FFT and octave, harmonic and intermodulation distortion below −80 dB, a full-span noise floor of −100 dBfs, input noise below 10 nV/√Hz above 200 Hz, crosstalk below −145 dB | SR1 p. 6 | Hardware | Set by the interface; this program measures it per set-up (for example `framework_plan.md`, Sections 53 and 63) |
| Hardware | Specified accuracy: ±0.2 dB on one input, ±0.05 dB and ±0.5° between the inputs to 51.2 kHz, frequency to 25 ppm from 20 to 40 °C | SR1 p. 6 | Partly | As Table 1: measured per set-up by the calibration (Section 29), with no maker's specification |

Figure 2 counts the marks by area.

![Figure 2](figures/sr785_gaps.png)

*Figure 2. The SR785's capabilities of Table 3, by area: built here, partly built, missing, and decided by the hardware.
Drawing: `scripts_archive/fig_sr785_gaps.py`, which reads the marks from Table 3.*

**Where the SR785 goes beyond HP's analysers.** Against Table 1 it adds two inputs analysed with spans of their own, every
averaging kind acquired at once, up to 400 tracked orders against the 35670A's tracks of 5, 1/12-octave bands with
centile exceedance statistics and sound levels with $L_\mathrm{eq}$, THD+N and sideband power among its markers,
statistics over a section of a trace, a frequency and damping marker, Kaiser and time-limited windows, an orbit display,
a swept sine of 145 dB with automatic level, range and resolution, and files in the formats of modal-analysis programs
and MATLAB. It does less in places: a curve fit of 20 poles and 20 zeros against the 3562A's 40 and 40, and limit tables
of 100 segments against the 35670A's 800.

**What it adds to the gaps.** Table 3 marks as missing, beyond the items of Table 1: two inputs with spans of their own,
every averaging kind kept at once, exceedance statistics, a statistic over a section of a trace, a frequency and damping
marker, and the Kaiser, force, exponential, user-defined and time-limited windows (marked "Partly" in the windows' row).
Some of them build on what the program computes already, as the items of Table 2 did: an autocorrelation from a
channel's averaged power spectrum, by the inverse transform that the cross row already applies to two channels; an
orbit display of two scope traces against each other; statistics over a section of a plotted trace; a Kaiser window
beside the others; and a linear spacing of the stepped sine's points. The others are larger: independent spans per
input, every averaging kind kept at once, percentile levels from the Meters trend, and files in UFF or MAT form. Their
order is the user's choice.

"""

SOURCES = r"""- SR1: Stanford Research Systems, SR785 Dynamic Signal Analyzer, datasheet (7 pages, undated),
  https://www.thinksrs.com/downloads/pdfs/catalog/SR785c.pdf
- SR2: Stanford Research Systems, SR785 product page (marked discontinued), https://www.thinksrs.com/products/sr785.html,
  read 14 December 2026
"""

README_ROW = ("| `fig_sr785_gaps.py` | Figure 2 of `../hp_dsa_comparison.md`: the SR785's capabilities of its Table 3, "
              "counted by area and by the mark in the column \"Here\" (Built, Partly, Missing, Hardware), read from the "
              "note itself. | `../figures/sr785_gaps.png` and `.pdf` |")


def patch(path, pairs):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{path.name}: anchor found {n} times: {old[:80]!r}")
        s = s.replace(old, new)
    out = s.replace("\n", "\r\n") if crlf else s
    path.write_bytes(out.encode("utf-8"))
    print(f"{path}: {len(raw)} -> {len(out)} characters")


note = root / "hp_dsa_comparison.md"
patch(note, [
    ("# The program against HP's dynamic signal analysers: what is still missing",
     "# The program against HP's dynamic signal analysers and the SR785: what is still missing"),
    ("tracking, a capture to analyse later, and remote control. This program covers most of that ground with a sound card,",
     "tracking, a capture to analyse later, and remote control; Stanford Research Systems' SR785, of the same class, is\n"
     "compared in Section 7. This program covers most of that ground with a sound card,"),
    ("engine), and updated after the eight additions of `framework_plan.md`, Section 51, not only from the plan's feature table, since much was built in the days before. Each capability is marked",
     "engine), and updated after the eight additions of `framework_plan.md`, Section 51, not only from the plan's feature table, since much was built in the days before. The SR785's capabilities come from its datasheet and its product\n"
     "page (SR1, SR2), and the program's side for them was read from main at 37f81450. Each capability is marked"),
    ("The analysers measured THD from harmonic markers (OG PDF 105) but offered no THD+N,",
     "HP's analysers measured THD from harmonic markers (OG PDF 105) but offered no THD+N,"),
    ("the coherence by trace math (OG PDF 354). The program has all of these, a",
     "the coherence by trace math (OG PDF 354). The SR785 measures THD+N and sideband power from its markers and sound levels\n"
     "with $L_\\mathrm{eq}$ (SR1 pp. 4, 7), but its datasheet names no dynamic-range or intermodulation reading, no MLS or\n"
     "logarithmic-sweep impulse response, no distortion against frequency or level, and no room or Thiele-Small parameters\n"
     "(SR1 pp. 1–7). The program has all of these, a"),
    ("(SG10 PDF 320, PDF 27).\n",
     "(SG10 PDF 320, PDF 27), and the SR785's 262 144 Sa/s on both inputs with 90 dB of dynamic range specified for its FFT\n"
     "(SR1 pp. 6–7).\n"),
    ("\n## Sources\n", "\n" + SECTION7 + "## Sources\n"),
    ("- D14: HP Catalog 1990, https://hparchive.com/Catalogs/HP-Catalog-1990.pdf\n",
     "- D14: HP Catalog 1990, https://hparchive.com/Catalogs/HP-Catalog-1990.pdf\n" + SOURCES),
])

readme = root / "scripts_archive" / "README.md"
lines = readme.read_bytes().decode("utf-8").replace("\r\n", "\n").split("\n")
anchor = next(line for line in lines if line.startswith("| `fig_hp_dsa_gaps.py` |"))
patch(readme, [(anchor + "\n", anchor + "\n" + README_ROW + "\n")])
