"""The feature matrix of Section 20 of framework_plan.md: 16 established programs and HP's dynamic signal analysers
against this program.

Program marks: Y yes, P partly / indirectly / in a paid tier, N no or not in the documentation read.
This program: B built and offered, E in the engine but not offered yet, T to build.

The last column is not a program: it stands for HP's dynamic signal analysers 3561A, 3562A, 3563A, 35660A, 35665A
and 35670A (Section 25), each row taking the best mark of any model.

Sources of the marks, all in ../../research_records/ (each cites the program's own pages, manuals or source at page,
section or file):
  VA, ARTA, Daqarta, REW ............ va_findings.md, arta_findings.md, daqarta_findings.md, rew_findings.md
  SIGVIEW ............................ sigview_findings.md
  SpectraPLUS-SC, Multi-Instrument,
  Smaart, RightMark ................. commercial_analysers_findings.md
  Spectrum Lab, Soundcard Oscilloscope,
  QA40x .............................. speclab_scope_qa40x_findings.md
  Open Sound Meter, Friture, HiFiScan,
  MATAA .............................. open_source_analysers_findings.md
  HP's analysers ..................... ../research_records/hp_dsa_findings.md (in notes/framework/)
  The eight rows the analysers added,
  for the 16 programs ................ ../research_records/dsa_rows_findings.md (in notes/framework/)
The status of this program follows the engine and front end as committed up to the engine's directory withdrawal
and the persistence's frame-rate work (performance_review.md): the calibration of Section 29 (volts, the microphone
and SPL, the loopback curve), demodulation through the lock-in's amplitude and phase, analysis at chosen frequencies
through the lock-in's demodulators and the harmonic meters, the generator's bursts, the output-to-input offset measured
on the Lock-in page, impedance and component values on the Impedance page, the input filter, the histogram of the
samples on the Meters page (Section 42), the harmonics from a synchronised sweep on the FRA page (Section 46),
ISO 3382 room-acoustic parameters on the FRA page (Section 47), short arbitrary waveforms, file playback from disk and
the J-test on the Generator page (Section 48), loudspeaker Thiele-Small parameters on the Impedance page (Section
49), and the eight additions of Section 51 (two-input correlation, clipped-frame rejection, band power, spectrogram
slices, pulse measurements, Nyquist and Nichols plots, a stored FRA response with difference and ratio, and FRA limit
lines), the lock-in's history and the Meters trend logged on disk (Sections 54 to 56), and filters from their poles
and zeros, entered or imported, with their response and their map of roots (Sections 32.6 and 64), the parametric and
graphic equalisers of the generator's filter (Section 31) with the calibration's equaliser designed to a target
(Section 29), the 3D waterfall of the spectrogram's rows (Section 80.7), the REST front end (Section 50.10), the PLLs'
frequency against time on the Lock-in page (Section 92.5), the Meters page's speed in RPM (Section 93.10), the
speech transmission index on the FRA page (Section 106), the zoom spectrum (Section 99), the generator's
amplitude, phase and frequency modulation (Sections 100, 105 and 119), the stepped sine's automatic resolution
and level (Sections 108 and 143.7), the curve fit of poles and zeros on the FRA page with its scripts for MATLAB
and Python (Sections 111 and 116), the decay views of an impulse response (interface note, Section 13.10), the
normalized copy of a recording for listening (Section 164.4), the import of FRD, CSV and ZMA files (Section 169),
the picture of a plot panel (Section 170) and a background subtracted from the main page's spectrum and
spectrogram (Section 172). A feature built in part counts as built, with what is left named in Table 29 of the
plan, as for dither on the output, general trace arithmetic and user functions, spectrum limit lines, the logs'
alarms, an equaliser designed for a device under test, order tracking and automated test runs.
"""

PROGRAM_GROUPS = [
    ("Surveyed in full", ["Visual Analyser", "ARTA, STEPS, LIMP", "Daqarta", "REW"]),
    ("Commercial or freeware", ["SIGVIEW", "SpectraPLUS-SC", "Multi-Instrument", "Smaart", "RightMark"]),
    ("Hobby and analyser hardware", ["Spectrum Lab", "Soundcard Oscilloscope", "QA40x"]),
    ("Open source", ["Open Sound Meter", "Friture", "HiFiScan", "MATAA"]),
    ("Bench analysers, discontinued", ["HP DSAs, 3561A to 35670A"]),
]
PROGRAMS = [p for _, ps in PROGRAM_GROUPS for p in ps]
N_SOFTWARE = 16  # the first 16 columns are programs; the last one is HP's analysers

# (feature, marks in the order of PROGRAMS, status here)
AREAS = [
    ("Live instruments", [
        ("Oscilloscope with trigger",            "Y N Y Y  P Y Y N N  Y Y P  N P N P  Y", "B"),
        ("Measurements on the trace",            "Y N P P  Y Y Y N N  N Y P  P N N N  P", "B"),
        ("Averaged FFT spectrum",                "Y Y Y Y  Y Y Y Y P  Y P Y  Y P N Y  Y", "B"),
        ("Fractional-octave bands",              "Y Y N Y  Y Y Y Y N  N N P  P Y N P  Y", "B"),
        ("Zoom FFT or chosen frequencies",       "Y N P N  P P N N N  Y N P  N N N P  Y", "B"),
        ("Spectrogram or waterfall",             "Y P Y Y  Y Y Y Y N  Y Y N  Y Y N Y  Y", "B"),
        ("Frequency counter",                    "Y N Y Y  P P Y P N  Y P P  N P N N  P", "B"),
        ("True-RMS voltmeter",                   "Y Y Y P  Y P Y N N  N P Y  P P N P  P", "B"),
        ("Sound level meter",                    "Y Y Y Y  P P P Y N  N N P  P N N N  Y", "B"),
        ("Histogram of the samples",             "P N Y N  Y N N N N  N N N  N N N P  Y", "B"),
        ("AM, FM, PM demodulation",              "N N P N  P P P N N  Y N P  N N N P  Y", "B"),
        ("Order tracking, tachometer",           "N N P N  P N P N N  N N N  N N N N  Y", "B"),
    ]),
    ("Generator", [
        ("Waveforms and noise",                  "Y Y Y Y  Y Y Y P P  Y Y P  P P P Y  Y", "B"),
        ("Sweeps",                               "Y Y Y Y  Y Y Y Y Y  P Y Y  Y Y Y Y  Y", "B"),
        ("Multitone, periodic noise",            "Y Y P Y  N Y Y P Y  P P Y  N N N Y  Y", "B"),
        ("Maximum-length sequence",              "N Y N N  N N Y N N  N N N  Y N N Y  N", "B"),
        ("Arbitrary waveform",                   "Y N Y N  P Y Y Y N  Y P Y  N N N Y  Y", "B"),
        ("Modulation and bursts",                "P N Y P  N Y Y N N  Y P P  P P N P  P", "B"),
        ("Tone locked to an FFT bin",            "P N Y Y  N N Y P N  N N Y  N N N Y  P", "B"),
        ("Dither, J-test, jitter signal",        "Y Y P Y  N P Y N P  N N Y  N N N N  N", "B"),
    ]),
    ("Distortion and noise", [
        ("THD and harmonic levels",              "Y Y Y Y  Y Y Y P Y  N P Y  N N N Y  Y", "B"),
        ("THD+N",                                "Y Y Y Y  Y Y Y N Y  N N Y  P N N Y  N", "B"),
        ("SNR, SINAD, ENOB, noise",              "N P N Y  P Y Y N P  Y N Y  N N N N  P", "B"),
        ("Dynamic range at -60 dBFS",            "N N N N  N N N N Y  N N N  N N N N  N", "B"),
        ("IMD: SMPTE and DIN",                   "Y Y Y Y  N P Y N P  N N Y  N N N P  P", "B"),
        ("IMD: CCIF, DFD, MD",                   "P Y Y Y  N N Y N P  P N Y  N N N P  N", "B"),
        ("Dynamic IM (DIM)",                     "N Y N Y  N N Y N N  N N N  N N N N  N", "B"),
        ("Multitone TD+N",                       "N Y N Y  N N Y N N  N N N  N N N Y  N", "B"),
        ("Distortion vs frequency, stepped",     "Y Y N Y  N Y Y N Y  N N Y  N N N N  N", "B"),
        ("Harmonics from a sweep",               "N Y N Y  N N N N N  N N P  N N N Y  P", "B"),
        ("Distortion vs level",                  "N Y N Y  N N Y N Y  N N Y  N N N N  N", "B"),
        ("Crosstalk",                            "N N N N  N N Y N Y  N N Y  N N N N  P", "B"),
    ]),
    ("Frequency and impulse response", [
        ("Log-sweep impulse response",           "Y Y N Y  N N P Y P  N N Y  P N P Y  N", "B"),
        ("Reference channel, coherence",         "P Y P Y  Y Y Y Y N  P P P  Y P N P  Y", "B"),
        ("Stepped-sine response",                "N Y Y Y  N Y Y N N  N N P  N N N P  Y", "B"),
        ("Stepped sine, automatic resolution",   "N P N P  N N P N N  N N P  N N N P  Y", "B"),
        ("Noise or periodic-noise response",     "Y Y Y Y  Y Y Y Y N  P P P  Y P N Y  Y", "B"),
        ("MLS response",                         "N Y N N  N N Y N N  N N N  P N N P  N", "B"),
        ("Windows, phase, group delay",          "P Y N Y  N N N P P  N N P  P N N P  Y", "B"),
        ("Fractional-octave smoothing",          "N Y N Y  N N Y Y N  N N Y  Y N P Y  N", "B"),
        ("Decay views (waterfall, burst)",       "P Y N Y  N Y Y P N  N N P  N N N Y  P", "B"),
        ("Clock-drift correction",               "N N P Y  N N N N N  Y N N  N N N N  N", "T"),
        ("Loopback calibration of the card",     "Y P P Y  N P P P Y  P N N  P N N Y  P", "B"),
        ("Curve fit, pole-zero synthesis",       "P N Y Y  N N N N N  N N N  P N N N  Y", "B"),
        ("Gain and phase margin",                "N N N N  N N N N N  N N N  N N N N  Y", "B"),
    ]),
    ("Impedance", [
        ("Impedance, reference resistor",        "Y Y Y Y  N Y Y N N  N N Y  P N N Y  P", "B"),
        ("Component values (L, C, Q, D)",        "Y P Y P  N N P N N  N N P  N N N N  P", "B"),
        ("Thiele-Small parameters",              "N Y N Y  N N N N N  N N Y  N N N Y  N", "B"),
    ]),
    ("Acoustics", [
        ("Microphone and SPL calibration",       "Y Y Y Y  P Y Y Y P  N N Y  Y N P Y  Y", "B"),
        ("Room parameters (ISO 3382)",           "N Y N Y  N P Y Y N  N N P  N N N N  N", "B"),
        ("Speech intelligibility (STI)",         "N Y N P  N N Y Y N  N N N  N N N N  N", "B"),
        ("Equaliser design",                     "Y N N Y  N P N P N  N N N  P N Y N  N", "B"),
        ("Directivity and polar plots",          "N Y N N  N N N N N  N N N  N N N P  N", "T"),
    ]),
    ("Calibration, data, automation", [
        ("Calibration in volts",                 "Y Y Y Y  Y Y Y P N  Y P Y  P N N Y  Y", "B"),
        ("Recording, offline analysis",          "Y P Y Y  Y Y Y P P  Y P Y  P N N Y  Y", "B"),
        ("Export and import of results",         "Y Y Y Y  Y Y Y Y P  Y P Y  Y N P Y  Y", "B"),
        ("Automation interface",                 "N N Y P  Y Y Y Y N  Y N Y  Y N P Y  Y", "B"),
        ("Simulated input",                      "Y N N N  Y P Y P N  Y Y N  N N N P  P", "B"),
        ("Uncertainty estimates",                "Y N N N  N N N N N  N N P  N N N N  P", "T"),
        ("Pulse-height spectrum (MCA)",          "N N N N  N N N N N  N N N  N N N N  N", "T"),
    ]),
    ("Robustness, processing, test runs", [
        ("Reports lost input buffers",           "N N N P  N N Y N N  Y N Y  N Y N P  Y", "B"),
        ("Digital filters on the signal",        "Y N N N  Y P N N N  Y Y P  P N N N  P", "B"),
        ("Math on traces, user functions",       "Y Y Y Y  Y Y Y P P  Y Y Y  Y P N Y  Y", "B"),
        ("Delay finder between signals",         "P Y P Y  Y Y P Y N  N N Y  Y Y P P  Y", "B"),
        ("Long-term logging with alarms",        "Y P Y P  Y Y Y Y N  Y P N  P P N N  P", "B"),
        ("Limit lines, pass/fail",               "P N Y P  P Y P P N  P N Y  P N N P  Y", "B"),
        ("Automated test runs and reports",      "N N P P  P P Y N Y  P N Y  N N N P  Y", "B"),
    ]),
]


def rows():
    for area, items in AREAS:
        for name, marks, ours in items:
            m = marks.split()
            if len(m) != len(PROGRAMS):
                raise ValueError(f"{name}: {len(m)} marks for {len(PROGRAMS)} columns")
            yield area, name, m, ours


if __name__ == "__main__":
    rs = list(rows())
    print(len(rs), "features,", N_SOFTWARE, "programs and HP's analysers")
    for st in "BET":
        print(st, sum(1 for r in rs if r[3] == st))
    offered = lambda m: sum(x in "YP" for x in m)
    score = lambda m: sum({"Y": 1.0, "P": 0.5}.get(x, 0.0) for x in m)
    sw = lambda r: r[2][:N_SOFTWARE]
    print("offered by at least half of the 16 programs (Y or P):", sum(1 for r in rs if offered(sw(r)) >= 8))
    print("offered by at least 3 of the first four:", sum(1 for r in rs if offered(r[2][:4]) >= 3))
    print("offered by none of the 16:", [r[1] for r in rs if offered(sw(r)) == 0])
    print("offered by one program only:", [(r[1], [PROGRAMS[i] for i, x in enumerate(sw(r)) if x in "YP"])
                                           for r in rs if offered(sw(r)) == 1])
    hp = [r[2][N_SOFTWARE] for r in rs]
    print("HP's analysers: Y", hp.count("Y"), "P", hp.count("P"), "N", hp.count("N"))
    print("HP Y or P where this program has B:", sum(1 for r in rs if r[3] == "B" and r[2][N_SOFTWARE] in "YP"),
          "of", sum(1 for r in rs if r[3] == "B"))
    print("this program B where HP is N:", [r[1] for r in rs if r[3] == "B" and r[2][N_SOFTWARE] == "N"])
    print("HP Y where this program is T or E:", [r[1] for r in rs if r[3] in "TE" and r[2][N_SOFTWARE] == "Y"])
    print("missing here (T), ranked by the 16 programs, P counted as half:")
    for r in sorted((r for r in rs if r[3] == "T"), key=lambda r: -score(sw(r)))[:10]:
        print(f"   {score(sw(r)):5.1f}  {r[1]}  (first four {score(r[2][:4]):.1f}; HP {r[2][N_SOFTWARE]})")
