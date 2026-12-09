"""framework_plan.md: HP's dynamic signal analysers in the feature comparison. Section 20 (Figure 17's caption, the
status paragraph rebuilt from parity_data.py, the ranking, eight new rows of Table 29, the records paragraph, [M1]),
a new Section 25, and the references [H1]-[H11] and [S1]-[S3]. Hash-guarded; keeps CRLF. Run from the repository
root."""
import hashlib
import pathlib

P = pathlib.Path(r"notes\framework\framework_plan.md")
EXPECT = "44a8d46bc7ef3deb"

raw = P.read_bytes()
h = hashlib.sha256(raw).hexdigest()[:16]
assert h == EXPECT, f"framework_plan.md changed since it was read: {h}"
t = raw.decode("utf-8").replace("\r\n", "\n")


def rep(old, new):
    global t
    assert t.count(old) == 1, (t.count(old), old[:90])
    t = t.replace(old, new)


def after_line(start, add):
    """Insert `add` after the single line that starts with `start`."""
    global t
    i = t.index("\n" + start) + 1
    assert t.count("\n" + start) == 1, start[:60]
    j = t.index("\n", i) + 1
    t = t[:j] + add + t[j:]


# ---- Figure 17's caption ------------------------------------------------------------------------------------------
i = t.index("*Figure 17. The 59 features of 16 established programs")
j = t.index("drawing: `scripts_archive/fig_parity_distortion.py`.*", i) + len("drawing: `scripts_archive/fig_parity_distortion.py`.*")
t = t[:i] + (
    "*Figure 17. The 67 features of 16 established programs and of HP's dynamic signal analysers, by area, with the state\n"
    "of each in this program as committed up to 0c5d719: built and offered to the user, present in the engine as code\n"
    "but not yet offered, or still to build. The columns are grouped as in the text: the four programs surveyed in full,\n"
    "five commercial or freeware programs, two hobby programs and one analyser application, four open-source programs,\n"
    "and one column for HP's six analysers from the 3561A to the 35670A, each row taking the best of them (Section 25).\n"
    "Eight rows came from the analysers: the histogram of the samples, demodulation, order tracking, the stepped sine\n"
    "with automatic resolution, curve fitting, the gain and phase margin, math on traces and limit lines. The marks\n"
    "follow the documentation cited in Table 29 [M1–M20] and, for the analysers, their manuals, data sheets and\n"
    "catalogues [H1–H11]. Data: `scripts_archive/parity_data.py`; drawing: `scripts_archive/fig_parity_distortion.py`.*"
) + t[j:]

# ---- the status paragraph -----------------------------------------------------------------------------------------
i = t.index("**Where the program stands.** Figure 17 shows the result.")
j = t.index("Four of the 16 report lost input", i)
t = t[:i] + (
    "**Where the program stands.** Figure 17 shows the result. Of the 67 features, 34 are built and offered to the user.\n"
    "The main page gives the oscilloscope with its measurements on the trace and the frequency from its crossings, the\n"
    "averaged spectrum with fractional-octave bands, and the spectrogram. The generator page offers waveforms and noise,\n"
    "sweeps, multitones and periodic noise, maximum-length sequences and a tone locked to an FFT bin. The gateway's\n"
    "measurements give THD and harmonic levels, THD+N, SNR, SINAD and ENOB, the dynamic range with a $-60$ dBFS tone,\n"
    "intermodulation by the modulation and difference-frequency methods, multitone distortion and noise, and the\n"
    "crosstalk between channels (interface note, Section 18). The frequency-response page measures stepped-sine\n"
    "responses with distortion against frequency, and impulse responses from sweeps, periodic noise and maximum-length\n"
    "sequences, against a second channel with its coherence; it gates the impulse response, shows the phase, smooths the\n"
    "magnitude in fractional octaves, and exports CSV and WAV files. The recorder records the input and the output from\n"
    "the page, from up to the ring's length in the past, and exports WAV or RF64 files (interface note, Section 15.5).\n"
    "The Meters page gives the true-RMS voltmeter and the sound level meter (Section 23), and the lock-in's amplitude\n"
    "and phase against time demodulate a carrier in amplitude and in phase (Section 22). The capture's gap records report\n"
    "lost input buffers, and the test source simulates an input. Another 5 exist in the engine as code but are not yet\n"
    "offered, because no command or page reaches them: tables and bursts in the generator, harmonics from a sweep, the\n"
    "delay from a cross-correlation, and the commands that scripts could use. The remaining 28 are still to build. Half\n"
    "of the 16 programs or more offer 38 of the features, at least in part; at least three of the four programs surveyed\n"
    "in full offer 37. Those are the core of parity. Two features appear in none of the 16, the pulse-height spectrum and\n"
    "the gain and phase margin of a loop, and one in a single program, the dynamic range measured with a $-60$ dBFS tone\n"
    "in RightMark. HP's analysers, in the last column, offer 31 of the 67 features fully and 17 in part; Section 25\n"
    "compares them with the program. "
) + t[j:]

# ---- the ranking --------------------------------------------------------------------------------------------------
rep("Ranked by the number of the 16 programs that offer them,\n"
    "a partial offer counted as half, the missing features lead with calibration in volts and the microphone and SPL\n"
    "calibration, each 11.5 of 16 and offered by all four programs surveyed in full.",
    "Ranked by the number of the 16 programs that offer them,\n"
    "a partial offer counted as half, the missing features lead with math on traces and user functions (13.5 of 16), a\n"
    "small piece of work in the gateway or the page, and then with calibration in volts and the microphone and SPL\n"
    "calibration, each 11.5 of 16 and offered by all four programs surveyed in full.")

# ---- Table 29: eight rows -----------------------------------------------------------------------------------------
after_line("| Sound level meter with A, C and Z weighting |",
           "| Histogram of the samples | Daqarta [M5, dw_0vhh]; partly VA, histograms of readings [M1, uncertainty] | To build | The trace's frames in the gateway |\n"
           "| AM, FM and PM demodulation | Partly Daqarta, an envelope and a phase plotter [M5, dw_0xpp, dw_0o0p] | Built, AM and PM | The lock-in's amplitude and phase against time (Section 22); FM only as the PLL's frequency |\n"
           "| Order tracking with a tachometer | Partly Daqarta, an RPM counter and a CPM axis [M5, dw_kkrr, dw_0xcc] | To build | A tachometer channel and resampling against it |\n")
after_line("| Stepped-sine response |",
           "| Stepped sine with automatic resolution or level | Partly STEPS, a level search at each frequency [M3, §3.4, pp. 48–50]; partly REW, finer level steps near a distortion limit [M6, spectrum.html] | To build | `src/fra_run.cpp` |\n")
after_line("| Loopback calibration of the interface |",
           "| Curve fit and pole-zero synthesis | Daqarta, a response from poles and zeros [M5, dw_0o0q]; REW, modal analysis and a pole-zero plot [M6, eqwindow.html]; partly VA, a proposal of parametric filters [M1, equalization] | To build | The frequency-response page |\n"
           "| Gain and phase margin of a loop | None of the four | To build | The frequency-response page |\n")
after_line("| Digital filters on the signal |",
           "| Math on traces and user functions | VA, channel combinations [M1, uncertainty]; ARTA, arithmetic on overlays [M2, §6.1.5, p. 102]; Daqarta [M5, dw_0o0d, dw_0omm]; REW, trace arithmetic [M6, arithmetic.html] | To build | The gateway or the page |\n")
after_line("| Long-term logging with alarms |",
           "| Limit lines and pass/fail | Daqarta, spectrum limits [M5, dw_0sll]; partly VA, alarms on readings [M1, neural-analyser]; partly REW, through its API [M6, api.html] | To build | The page and the automation interface |\n")

# ---- the records paragraph and [M1] --------------------------------------------------------------------------------
rep("`open_source_analysers_findings.md`, and are listed by program in `scripts_archive/parity_data.py`.",
    "`open_source_analysers_findings.md`, and are listed by program in `scripts_archive/parity_data.py`. The analysers'\n"
    "column rests on their manuals, data sheets and catalogues [H1–H11], cited by page in\n"
    "`research_records/hp_dsa_findings.md`, and the eight rows they added were marked for the 16 programs in\n"
    "`research_records/dsa_rows_findings.md`.")
rep("custom-spectrum, generator, distortion, frequency-response, zrlc, calibration, level-meter, recorder, equalization\n"
    "  and uncertainty, each at",
    "custom-spectrum, generator, distortion, frequency-response, zrlc, calibration, level-meter, recorder, equalization,\n"
    "  uncertainty and neural-analyser, each at")

# ---- Section 25 ---------------------------------------------------------------------------------------------------
SECTION = r"""## 25. HP's dynamic signal analysers compared

From the early 1980s until 2018 the bench instrument for spectra, frequency responses and noise up to about 100 kHz
was the dynamic signal analyser, and HP's line (later Agilent's and Keysight's) set what one did: an FFT analyser with
a built-in source, two or four inputs from dc, frequency responses from swept sines and from noise, and programs that
ran on the instrument. Many are still in laboratories, and a measurement program on a sound card is weighed against
one as often as against the programs of Section 20. This section compares the program with the six models, the
3561A, 3562A, 3563A, 35660A, 35665A and 35670A: their features, in the last column of Figure 17, and their hardware
against a current audio interface. The documents behind every mark and number are listed with their pages in
`research_records/hp_dsa_findings.md`; the eight rows that the analysers added to the matrix were marked for the 16
programs in `research_records/dsa_rows_findings.md`. The numbers below come from `scripts_archive/fig_dsa.py`.

**Six models in two generations.** Table 45 lists them. The first generation sampled at 256 kHz with a 13-bit
converter built from two passes of an 8-bit one [H8, pp. 13–15; H9, p. 9]; the second at 262 144 samples per second
with a 16-bit converter, again of two 8-bit passes [H2, pp. 1-9, 8-18]. Both specify their distortion, spurious and
alias products at least 80 dB below full scale. The 35670A was the last: Keysight discontinued it on 1 December 2018
[H11] and points audio measurements to its U8903B audio analyser [H1, p. 1].

*Table 45. HP's dynamic signal analysers. The prices are list prices from HP's catalogues.*

| Model | Introduced | Inputs and frequency range | Converter | Distortion, spurs and aliases below full scale | List price |
|---|---|---|---|---|---|
| 3561A | October 1983 [H5, p. 3] | 1 channel, to 100 kHz [H7, p. 1-7] | 13 bits in two passes, 256 kHz [H8, pp. 13–15] | ≥ 80 dB [H7, p. 1-7] | \$14 000 in 1993 [H10] |
| 3562A | 1984 [H5, p. 3] | 2 channels, to 100 kHz [H4, p. 1-7] | the 3561A's design [H9, p. 9] | ≥ 80 dB [H3, p. 17] | \$21 600 in 1993 [H10] |
| 3563A | 1989, "new" in 1990 [H6; H10] | 2 analog channels and two 16-bit digital inputs, to 100 kHz [H6, pp. 2-1, 2-3] | 13 bits internally [H6, p. 2-3] | ≥ 80 dB [H6, p. 2-2] | \$26 900 in 1993 [H10] |
| 35660A | 1988, "new" in 1989 [H10] | 2 channels; 102.4 kHz on one, 51.2 kHz on two [H10] | not stated | ≥ 70 dB [H10] | \$12 500 in 1989 [H10] |
| 35665A | 1991 [H10] | as the 35660A [H10] | not stated | ≥ 72 dB [H10] | \$13 250 in 1993 [H10] |
| 35670A | 1993, discontinued 1 December 2018 [H10; H11] | 2 or 4 channels; 102.4 kHz on one, 51.2 kHz on two, 25.6 kHz on four [H1, p. 4] | 16 bits in two 8-bit passes, 262 144 per second [H2, pp. 1-9, 8-18] | ≥ 80 dB, 90 dB typical [H2, p. 1-5] | \$16 900, and \$5 000 more for four channels, in 1993 [H10] |

**The analysers lead in network analysis, the program in audio tests.** Of the 67 features of Figure 17, the
analysers offer 31 fully and 17 in part. Of the 34 that the program offers, they offer 25 at least in part. The other
9 are audio tests that came after them or lay outside their purpose: THD+N, the dynamic range with a $-60$ dBFS tone,
the difference-frequency and multitone distortion figures, distortion against frequency, maximum-length sequences and
their responses, impulse responses from logarithmic sweeps, and fractional-octave smoothing. For those tests HP sold
a different instrument, the 8903B audio analyser [H10]. In turn, the analysers fully offer 14 features that the
program does not offer yet: the zoom FFT, the histogram of the samples, order tracking with a tachometer, arbitrary
waveforms, the stepped sine with automatic resolution and level, curve fitting with pole-zero synthesis, the gain and
phase margin of a loop, calibration in volts and in sound pressure, the automation interface, math on traces, the delay
from a cross-correlation, limit lines with pass/fail, and programmed test runs. Three of them, the arbitrary
waveforms, the automation interface and the cross-correlation, exist in the engine already. Of the 14, only the gain
and phase margin is offered by none of the 16 programs, and math on traces by the most of them (Section 20).

**Noise relative to full scale needs converting before it can be compared.** The analysers state their noise as a
density on the most sensitive range or as a floor in each FFT bin; the interface states a dynamic range over 20 Hz to
20 kHz. The 35670A's typical floor is $L_\mathrm{bin} = -83$ dB below full scale in each bin, at the 51.2 kHz span
with the flat-top window and 64 averages, on ranges above about $-35$ dBV [H2, p. 1-5]. In a band $B$ the noise below
full scale is

$$
N_B = L_\mathrm{bin} - 10 \log_{10}\frac{\Delta f_\mathrm{bin}}{1\ \mathrm{Hz}} + 10 \log_{10}\frac{B}{1\ \mathrm{Hz}}, \tag{47}
$$

with $\Delta f_\mathrm{bin}$ the noise bandwidth of a bin. The flat-top window's is 0.4775 % of the span at 800 lines
and twice that at 400 [H2, p. 1-6], and the specifications assume 400 lines unless they say otherwise [H2, p. 1-2],
so $\Delta f_\mathrm{bin} = 2 \times 0.004775 \times 51\,200\ \mathrm{Hz} = 489.0$ Hz and, for $B = 20$ kHz,
$N_B = -83 - 26.89 + 43.01 = -66.9$ dB. On the $-51$ dBV range the floor is $-70$ dB in each bin, and
$N_B = -70 - 26.89 + 43.01 = -53.9$ dB. The 3562A states its noise only on the $-51$ dBV range, as at most
$-134$ dBV/√Hz from 20 Hz to 1 kHz and $-144$ dBV/√Hz from 1 kHz to 100 kHz [H3, p. 17]; from 20 Hz to 20 kHz that
is $10 \log_{10}(980 \times 10^{-13.4} + 19\,000 \times 10^{-14.4}) = -99.4$ dBV, 48.4 dB below that range's full
scale of $-51$ dBV.

For the interface, the Focusrite Scarlett 2i2 of the fourth generation, the line input at its lowest gain takes
+22 dBu, that is $V_\mathrm{FS} = 22 - 2.22 = 19.78$ dBV (0 dBu is 0.775 V) [S1, p. 43], and its noise was measured
in a loopback from its own output at 192 kHz as 110.4 dB below full scale, unweighted, from 20 Hz to 20 kHz [S2].
As a density over the band,

$$
e_\mathrm{n} = V_\mathrm{FS} - 110.4 - 10 \log_{10}\frac{B}{1\ \mathrm{Hz}} = 19.78 - 110.4 - 43.01
= -133.6\ \mathrm{dBV}/\sqrt{\mathrm{Hz}}, \tag{48}
$$

or 208 nV/√Hz. Its microphone input states an equivalent input noise of $-127$ dBu A-weighted [S1, p. 43]. Taken as
white noise over the A-weighting's noise bandwidth $B_\mathrm{A} = 12\,467$ Hz (Section 21),

$$
e_\mathrm{n} = -127 - 2.22 - 10 \log_{10} 12\,467 = -170.2\ \mathrm{dBV}/\sqrt{\mathrm{Hz}}, \tag{49}
$$

or 3.1 nV/√Hz. Eq. (49) holds only as far as the noise is white: a preamplifier's noise rises at low frequencies,
where the A-weighting hides it, and the guide does not state the source impedance of its measurement.

**The interface is quieter relative to full scale; the analysers reach dc and come calibrated.** Table 46 compares the
3562A of 1984 and the 35670A of 1993 with the Scarlett 2i2, from its maker's specifications [S1] and two independent
measurements [S2, S3], and Figure 47 shows the distortion and noise.

*Table 46. Two of HP's analysers against a current two-channel USB audio interface.*

| Quantity | HP 3562A (1984) | HP 35670A (1993) | Scarlett 2i2, 4th generation | What it means here |
|---|---|---|---|---|
| Frequency range | to 100 kHz on two channels [H4, p. 1-7] | 102.4 kHz on one channel, 51.2 kHz on two, 25.6 kHz on four [H1, p. 4] | 20 Hz–20 kHz within ±0.05 dB [S1, p. 43]; at 192 kHz, 0.45 dB down at 50 kHz and more than 5 dB down near 78 kHz, read from a measured response [S3] | Ultrasound to about 50 kHz, and only at 192 kHz |
| Coupling, lowest frequency | dc, or ac less than 3 dB down at 1 Hz [H3, p. 17] | dc, or ac less than 3 dB down at 1 Hz [H2, p. 1-8] | ac only; an equivalent corner of about 3 Hz, from the measured response [S3] | Vibration, control loops and drifts below a few hertz need a dc-coupled front end |
| Input ranges | +27 to −51 dBV in 1 dB steps, with autorange [H3, p. 17] | +27 to −51 dBV in 2 dB steps [H2, p. 1-8] | line input +22 dBu (+19.8 dBV) at the lowest gain; 69 dB of gain in 1 dB steps [S1, p. 43] | A similar span of ranges, set in the interface's own software rather than by the program |
| Input impedance, largest input | 1 MΩ, < 100 pF; ±42 V peak on the ranges above −12 dBV, ±18 V peak below [H3, p. 17] | 1 MΩ, 90 pF; 42 V peak [H2, p. 1-8] | line 60 kΩ, instrument 1 MΩ; 13.8 V peak on the line input [S1, p. 43] | High-impedance sources need the instrument input or a buffer |
| Distortion and spurs below full scale | ≥ 80 dB [H3, p. 17] | ≥ 80 dB, 90 dB typical [H2, p. 1-5] | THD+N −100 dB at −1 dBFS [S1, p. 43]; THD 0.00053 % (−105.5 dB) in loopback at 48 kHz [S2] | 20 to 25 dB lower |
| Noise from 20 Hz to 20 kHz below full scale | 48.4 dB on the −51 dBV range, from its density limits; not stated on the higher ranges | 66.9 dB typical on the ranges above −35 dBV, 53.9 dB on the −51 dBV range (Eq. 47) | 110.4 dB unweighted, in loopback at 192 kHz [S2] | About 43 dB lower |
| Input noise density at the most sensitive setting | 63 nV/√Hz (−144 dBV/√Hz) from 1 to 100 kHz, at most [H3, p. 17] | 100 nV/√Hz (−140 dBV/√Hz) above 1.28 kHz, at most [H2, p. 1-6] | microphone input 3.1 nV/√Hz (Eq. 49); line input at the lowest gain 208 nV/√Hz (Eq. 48) | The microphone preamplifier is 26 to 30 dB quieter, behind a 3 kΩ input |
| Absolute accuracy | ±0.15 dB ±0.015 % of the range [H3, p. 17] | ±2.92 % (0.25 dB) of the reading ±0.025 % of full scale; ±0.15 dB at 1 kHz [H1, p. 4] | not stated | Readings in volts need the calibration of Table 29 (Eq. 40) |
| Channel match | ±0.1 dB, ±0.5° [H3, p. 17] | ±0.04 dB, ±0.5° [H2, p. 1-7] | not stated | Two-channel ratios need the loopback calibration of Table 29 |
| Crosstalk | −140 dB [H3, p. 17] | not found | −95.2 dB in loopback at 48 kHz [S2] | |
| Source distortion | −60 dB to 10 kHz, −40 dB to 100 kHz [H3, back cover] | −60 dBc below 30 kHz, −40 dBc above [H2, p. 1-11] | line output THD+N −109 dB [S1, p. 43] | The output is about 45 dB cleaner |
| Transducer supply, tachometer | none on the 3562A; an ICP supply on the 3561A [H7, p. 1-7] | ICP supply, 4.25 mA at 26 to 32 V; tachometer to 491 519 RPM [H2, p. 1-8; H1, p. 7] | none | Accelerometers with ICP electronics and a tachometer need an external supply and a channel |
| Frequency reference | ±0.004 % [H4, p. 1-7], or an external 1 to 10 MHz reference [H3, p. 17] | ±30 ppm [H1, p. 4] | not stated | Frequencies are on the interface's own clock |

![Figure 47](figures/framework_dsa_comparison.png)

*Figure 47. (a) Distortion and spurs, and noise from 20 Hz to 20 kHz, below full scale: the analysers' spurious-free
range (specification), the 35670A's noise from its typical floor (Eq. 47), and the Scarlett 2i2's THD+N at
$-1$ dBFS (maker) and noise measured in loopback, unweighted. (b) Input noise density at the most sensitive setting:
the analysers' specified maximum on the $-51$ dBV range, the interface's line input at its lowest gain (Eq. 48) and
microphone input from its equivalent input noise (Eq. 49). Drawing and numbers: `scripts_archive/fig_dsa.py`.*

**What an interface cannot give, and what software can.** The interface's distortion is 20 to 25 dB and its noise
about 43 dB lower relative to full scale than the analysers', and its microphone input is 26 to 30 dB quieter in
density than their most sensitive range. The analysers keep five advantages in hardware: dc coupling, 1 MΩ inputs that
take 42 V peak, a range to 100 kHz on two channels, a transducer supply with a tachometer input, and a factory
calibration of ±0.15 to ±0.25 dB absolute and ±0.04 to ±0.1 dB between channels. The calibration of Table 29
(Eq. 40) and the loopback calibration can bring the interface's absolute level and channel match as close as its
stability allows, which has not been measured here; the other four need an analog front end ahead of the interface,
or an interface that has one. The features in which the analysers lead are all software and can be built here: math
on traces and limit lines are small pieces of work, and curve fitting, order tracking and the stepped sine's
automatic resolution larger ones.

"""
assert t.count("\n## References\n") == 1
t = t.replace("\n## References\n", "\n" + SECTION + "## References\n")

REFS = (
    "- [H1] Keysight Technologies, 35670A Dynamic Signal Analyzer, data sheet 5966-3064E, 21 May 2015.\n"
    "  http://web.archive.org/web/20150824114127id_/http://literature.cdn.keysight.com:80/litweb/pdf/5966-3064E.pdf\n"
    "- [H2] Agilent Technologies, Agilent 35670A Service Guide, 35670-90066, March 2010, chapter 1, Specifications, and\n"
    "  chapter 8, circuit descriptions. https://xdevs.com/doc/HP/35670A.pdf\n"
    "- [H3] Hewlett-Packard, HP 3562A Dynamic Signal Analyzer: A Complete Solution for Network, Spectrum and Waveform\n"
    "  Analysis, brochure with specifications, 5954-7958. https://hparchive.com/Brochures/HP-3562A-Brochure.pdf\n"
    "- [H4] Hewlett-Packard, Service Manual Model 3562A Dynamic Signal Analyzer, 03562-90010, September 1985,\n"
    "  specifications, pp. 1-7 to 1-8. https://archive.org/download/hp_3562A/3562A.pdf\n"
    "- [H5] Hewlett-Packard, 3562A Dynamic Signal Analyzer Field Training Manual, Lake Stevens Instrument Division,\n"
    "  December 1984. https://hparchive.com/Brochures/HP-3562A-Field-Training\n"
    "- [H6] Hewlett-Packard, HP 3563A Control Systems Analyzer Installation Guide, 03563-90007, October 1989, chapter 2,\n"
    "  Specifications. https://archive.org/download/manualzilla-id-7029552/7029552.pdf\n"
    "- [H7] Hewlett-Packard, Service Manual Model HP 3561A, Volume I, 03561-90010, March 1990, specifications,\n"
    "  pp. 1-7 to 1-9. https://archive.org/download/hp_3561A/3561A.pdf\n"
    "- [H8] Hewlett-Packard Journal, vol. 35, no. 12, December 1984, the articles on the HP 3561A, pp. 4–20.\n"
    "  https://docs.ampnuts.ru/eevblog.docs/HP_Agilent_Keysight/journals/1984-12.pdf\n"
    "- [H9] Hewlett-Packard Journal, vol. 38, no. 1, January 1987, the articles on the HP 3562A, pp. 4–37.\n"
    "  https://docs.ampnuts.ru/eevblog.docs/HP_Agilent_Keysight/journals/1987-01.pdf\n"
    "- [H10] Hewlett-Packard, catalogues of 1989, 1991 and 1993, the pages of the 35660A, 35665A, 35670A, 3561A, 3562A\n"
    "  and 3563A, and Agilent Technologies, catalogue of 2000 (the 8903B). https://hparchive.com/Catalogs/\n"
    "- [H11] Keysight Technologies, 35670A FFT Dynamic Signal Analyzer, DC-102.4 kHz, product page (discontinued\n"
    "  1 December 2018), read 8 December 2026.\n"
    "  https://www.keysight.com/us/en/product/35670A/fft-dynamic-signal-analyzer-dc1024-khz.html\n"
    "- [S1] Focusrite, Scarlett 2i2 4th Gen User Guide, version 4.0, 13 June 2024, Specifications, p. 43.\n"
    "  https://fael-downloads-prod.focusrite.com/customer/prod/downloads/scarlett_2i2_4th_gen_user_guide_v4-pdf-en.pdf\n"
    "- [S2] AV Watch (K. Fujimoto), the Scarlett 2i2 4th Gen measured with RightMark Audio Analyzer 6.4.5 Pro in an\n"
    "  external loopback from line output to line input, 24 March 2025: the summary at 48 kHz and the noise level at\n"
    "  192 kHz. https://av.watch.impress.co.jp/docs/series/dal/1672230.html\n"
    "- [S3] Audio Science Review, Focusrite Scarlett 2i2 4th Gen interface review, 26 November 2024: the converter's\n"
    "  frequency response at 192 kHz.\n"
    "  https://www.audiosciencereview.com/forum/index.php?threads/focusrite-scarlett-2i2-4th-gen-interface-review.58790/\n"
)
after_line("- [M20] ", REFS)

out = t.replace("\n", "\r\n").encode("utf-8")
P.write_bytes(out)
print("written; sha", hashlib.sha256(out).hexdigest()[:16])
