"""The feature matrix of Section 20 of framework_plan.md: 16 established programs against this program.

Program marks: Y yes, P partly / indirectly / in a paid tier, N no or not in the documentation read.
This program: B built and offered, E in the engine but not offered yet, T to build.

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
The status of this program follows the engine and front end as committed up to 83347a6, with the meters of
Section 23 (the true-RMS voltmeter and the sound level meter, in full-scale units until the calibration exists).
"""

PROGRAM_GROUPS = [
    ("Surveyed in full", ["Visual Analyser", "ARTA, STEPS, LIMP", "Daqarta", "REW"]),
    ("Commercial or freeware", ["SIGVIEW", "SpectraPLUS-SC", "Multi-Instrument", "Smaart", "RightMark"]),
    ("Hobby and analyser hardware", ["Spectrum Lab", "Soundcard Oscilloscope", "QA40x"]),
    ("Open source", ["Open Sound Meter", "Friture", "HiFiScan", "MATAA"]),
]
PROGRAMS = [p for _, ps in PROGRAM_GROUPS for p in ps]

# (feature, marks in the order of PROGRAMS, status here)
AREAS = [
    ("Live instruments", [
        ("Oscilloscope with trigger",            "Y N Y Y  P Y Y N N  Y Y P  N P N P", "B"),
        ("Measurements on the trace",            "Y N P P  Y Y Y N N  N Y P  P N N N", "B"),
        ("Averaged FFT spectrum",                "Y Y Y Y  Y Y Y Y P  Y P Y  Y P N Y", "B"),
        ("Fractional-octave bands",              "Y Y N Y  Y Y Y Y N  N N P  P Y N P", "B"),
        ("Zoom FFT or chosen frequencies",       "Y N P N  P P N N N  Y N P  N N N P", "T"),
        ("Spectrogram or waterfall",             "Y P Y Y  Y Y Y Y N  Y Y N  Y Y N Y", "B"),
        ("Frequency counter",                    "Y N Y Y  P P Y P N  Y P P  N P N N", "B"),
        ("True-RMS voltmeter",                   "Y Y Y P  Y P Y N N  N P Y  P P N P", "B"),
        ("Sound level meter",                    "Y Y Y Y  P P P Y N  N N P  P N N N", "B"),
    ]),
    ("Generator", [
        ("Waveforms and noise",                  "Y Y Y Y  Y Y Y P P  Y Y P  P P P Y", "B"),
        ("Sweeps",                               "Y Y Y Y  Y Y Y Y Y  P Y Y  Y Y Y Y", "B"),
        ("Multitone, periodic noise",            "Y Y P Y  N Y Y P Y  P P Y  N N N Y", "B"),
        ("Maximum-length sequence",              "N Y N N  N N Y N N  N N N  Y N N Y", "B"),
        ("Arbitrary waveform",                   "Y N Y N  P Y Y Y N  Y P Y  N N N Y", "E"),
        ("Modulation and bursts",                "P N Y P  N Y Y N N  Y P P  P P N P", "E"),
        ("Tone locked to an FFT bin",            "P N Y Y  N N Y P N  N N Y  N N N Y", "B"),
        ("Dither, J-test, jitter signal",        "Y Y P Y  N P Y N P  N N Y  N N N N", "T"),
    ]),
    ("Distortion and noise", [
        ("THD and harmonic levels",              "Y Y Y Y  Y Y Y P Y  N P Y  N N N Y", "B"),
        ("THD+N",                                "Y Y Y Y  Y Y Y N Y  N N Y  P N N Y", "B"),
        ("SNR, SINAD, ENOB, noise",              "N P N Y  P Y Y N P  Y N Y  N N N N", "B"),
        ("Dynamic range at -60 dBFS",            "N N N N  N N N N Y  N N N  N N N N", "B"),
        ("IMD: SMPTE and DIN",                   "Y Y Y Y  N P Y N P  N N Y  N N N P", "B"),
        ("IMD: CCIF, DFD, MD",                   "P Y Y Y  N N Y N P  P N Y  N N N P", "B"),
        ("Dynamic IM (DIM)",                     "N Y N Y  N N Y N N  N N N  N N N N", "T"),
        ("Multitone TD+N",                       "N Y N Y  N N Y N N  N N N  N N N Y", "T"),
        ("Distortion vs frequency, stepped",     "Y Y N Y  N Y Y N Y  N N Y  N N N N", "E"),
        ("Harmonics from a sweep",               "N Y N Y  N N N N N  N N P  N N N Y", "E"),
        ("Distortion vs level",                  "N Y N Y  N N Y N Y  N N Y  N N N N", "T"),
        ("Crosstalk",                            "N N N N  N N Y N Y  N N Y  N N N N", "T"),
    ]),
    ("Frequency and impulse response", [
        ("Log-sweep impulse response",           "Y Y N Y  N N P Y P  N N Y  P N P Y", "B"),
        ("Reference channel, coherence",         "P Y P Y  Y Y Y Y N  P P P  Y P N P", "B"),
        ("Stepped-sine response",                "N Y Y Y  N Y Y N N  N N P  N N N P", "B"),
        ("Noise or periodic-noise response",     "Y Y Y Y  Y Y Y Y N  P P P  Y P N Y", "B"),
        ("MLS response",                         "N Y N N  N N Y N N  N N N  P N N P", "B"),
        ("Windows, phase, group delay",          "P Y N Y  N N N P P  N N P  P N N P", "B"),
        ("Fractional-octave smoothing",          "N Y N Y  N N Y Y N  N N Y  Y N P Y", "B"),
        ("Decay views (waterfall, burst)",       "P Y N Y  N Y Y P N  N N P  N N N Y", "T"),
        ("Clock-drift correction",               "N N P Y  N N N N N  Y N N  N N N N", "T"),
        ("Loopback calibration of the card",     "Y P P Y  N P P P Y  P N N  P N N Y", "T"),
    ]),
    ("Impedance", [
        ("Impedance, reference resistor",        "Y Y Y Y  N Y Y N N  N N Y  P N N Y", "T"),
        ("Component values (L, C, Q, D)",        "Y P Y P  N N P N N  N N P  N N N N", "T"),
        ("Thiele-Small parameters",              "N Y N Y  N N N N N  N N Y  N N N Y", "T"),
    ]),
    ("Acoustics", [
        ("Microphone and SPL calibration",       "Y Y Y Y  P Y Y Y P  N N Y  Y N P Y", "T"),
        ("Room parameters (ISO 3382)",           "N Y N Y  N P Y Y N  N N P  N N N N", "T"),
        ("Speech intelligibility (STI)",         "N Y N P  N N Y Y N  N N N  N N N N", "T"),
        ("Equaliser design",                     "Y N N Y  N P N P N  N N N  P N Y N", "T"),
        ("Directivity and polar plots",          "N Y N N  N N N N N  N N N  N N N P", "T"),
    ]),
    ("Calibration, data, automation", [
        ("Calibration in volts",                 "Y Y Y Y  Y Y Y P N  Y P Y  P N N Y", "T"),
        ("Recording, offline analysis",          "Y P Y Y  Y Y Y P P  Y P Y  P N N Y", "B"),
        ("Export and import of results",         "Y Y Y Y  Y Y Y Y P  Y P Y  Y N P Y", "B"),
        ("Automation interface",                 "N N Y P  Y Y Y Y N  Y N Y  Y N P Y", "E"),
        ("Simulated input",                      "Y N N N  Y P Y P N  Y Y N  N N N P", "B"),
        ("Uncertainty estimates",                "Y N N N  N N N N N  N N P  N N N N", "T"),
        ("Pulse-height spectrum (MCA)",          "N N N N  N N N N N  N N N  N N N N", "T"),
    ]),
    ("Robustness, processing, test runs", [
        ("Reports lost input buffers",           "N N N P  N N Y N N  Y N Y  N Y N P", "B"),
        ("Digital filters on the signal",        "Y N N N  Y P N N N  Y Y P  P N N N", "T"),
        ("Delay finder between signals",         "P Y P Y  Y Y P Y N  N N Y  Y Y P P", "E"),
        ("Long-term logging with alarms",        "Y P Y P  Y Y Y Y N  Y P N  P P N N", "T"),
        ("Automated test runs and reports",      "N N P P  P P Y N Y  P N Y  N N N P", "T"),
    ]),
]


def rows():
    for area, items in AREAS:
        for name, marks, ours in items:
            m = marks.split()
            if len(m) != len(PROGRAMS):
                raise ValueError(f"{name}: {len(m)} marks for {len(PROGRAMS)} programs")
            yield area, name, m, ours


if __name__ == "__main__":
    rs = list(rows())
    print(len(rs), "features,", len(PROGRAMS), "programs")
    for st in "BET":
        print(st, sum(1 for r in rs if r[3] == st))
    offered = lambda m: sum(x in "YP" for x in m)
    print("offered by at least half of the 16 (Y or P):", sum(1 for r in rs if offered(r[2]) >= 8))
    print("offered by at least 3 of the first four:", sum(1 for r in rs if offered(r[2][:4]) >= 3))
    print("offered by none:", [r[1] for r in rs if offered(r[2]) == 0])
    print("offered by one only:", [(r[1], [PROGRAMS[i] for i, x in enumerate(r[2]) if x in "YP"]) for r in rs
                                   if offered(r[2]) == 1])
