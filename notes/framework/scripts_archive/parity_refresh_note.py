"""framework_plan.md, Section 20, brought up to the program as committed with the calibration, the persistence's
frame-rate work and the engine's directory withdrawal: Figure 17's caption, the counts in "Where the program stands"
(45 built, 3 in the engine, 19 to build), the next items in place of the paragraph on calibration, and the rows of
Table 29 whose state changed (analysis at chosen frequencies, bursts, the delay finder, multitone TD+N, crosstalk).

    python parity_refresh_note.py REPOSITORY_ROOT"""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "notes/framework/framework_plan.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")


def rep(old, new):
    global s
    if new in s:
        return
    assert s.count(old) == 1, old[:80]
    s = s.replace(old, new)


rep("""*Figure 17. The 67 features of 16 established programs and of HP's dynamic signal analysers, by area, with the state
of each in this program as committed up to the loop margins and the level sweep of Section 28: built and offered to the user, present in the engine as code
but not yet offered, or still to build.""",
    """*Figure 17. The 67 features of 16 established programs and of HP's dynamic signal analysers, by area, with the state
of each in this program as committed up to the calibration of Section 29, the persistence's frame-rate work and the
engine's directory withdrawal (performance_review.md): built and offered to the user (a feature built in part counts
as built, with what is left named in Table 29), present in the engine as code but not yet offered, or still to build.""")

old_stand = s[s.index("**Where the program stands.** Figure 17 shows the result. Of the 67 features, 39 are built and offered to the user."):s.index("**The next major item is calibration in physical units.**")]
new_stand = """**Where the program stands.** Figure 17 shows the result. Of the 67 features, 45 are built and offered to the user.
The main page gives the oscilloscope with its measurements on the trace, the frequency from its crossings and its
persistence, the averaged spectrum with fractional-octave bands, and the spectrogram. The generator page offers
waveforms and noise, sweeps, multitones and periodic noise, maximum-length sequences, bursts and a tone locked to an
FFT bin. The gateway's measurements give THD and harmonic levels, THD+N, SNR, SINAD and ENOB, the dynamic range with a
$-60$ dBFS tone, intermodulation by the modulation and difference-frequency methods, multitone distortion and noise,
and the crosstalk between channels (interface note, Section 18). The frequency-response page measures stepped-sine
responses with distortion against frequency, and impulse responses from sweeps, periodic noise and maximum-length
sequences, against a second channel with its coherence; it gates the impulse response, shows the phase, smooths the
magnitude in fractional octaves, and exports CSV and WAV files; it also reads a loop's gain and phase margins and the
group delay off a response, and sweeps the test tone's level for distortion against level (Section 28). The Impedance
page measures an impedance against a reference resistor, with the series and parallel component values, and the
Filters page sets a high-pass and a low-pass ahead of the measurements (Section 27). The Calibration page turns full
scale into volts per input and output, into pascals with a calibrator or a microphone's sensitivity and correction
file, and compensates the interface's loopback curve (Section 29). The recorder records the input and the output from
the page, from up to the ring's length in the past, and exports WAV or RF64 files (interface note, Section 15.5). The
Meters page gives the true-RMS voltmeter, the sound level meter and the harmonic readings (Sections 23 and 26), and the
lock-in's demodulators analyse the input at chosen frequencies and give the amplitude and phase against time, which
demodulates a carrier in amplitude and in phase (Section 22); the Lock-in page also measures the delay from the output
to the input with a noise burst. The capture's gap records report lost input buffers, and the test source simulates an
input. Another 3 exist in the engine as code but are not yet offered, because no command or page reaches them: tables
in the generator, harmonics from a sweep, and the commands that scripts could use. The remaining 19 are still to build.
Half of the 16 programs or more offer 38 of the features, at least in part; at least three of the four programs surveyed
in full offer 37. Those are the core of parity. Two features appear in none of the 16, the pulse-height spectrum and
the gain and phase margin of a loop, which is built here (Section 28), and one in a single program, the dynamic range
measured with a $-60$ dBFS tone in RightMark. HP's analysers, in the last column, offer 31 of the 67 features fully and
17 in part; Section 25 compares them with the program. Four of the 16 report lost input buffers (Multi-Instrument,
Spectrum Lab, the QA40x application and Friture) and two in part (REW and MATAA); none of them is documented to mark
the loss at its sample index, as this program's capture does.

"""
s = s.replace(old_stand, new_stand)

old_next = s[s.index("**The next major item is calibration in physical units.**"):s.index("Table 29 cites the place in the documentation for the four programs surveyed in full.")]
new_next = """**The next items.** Ranked by the number of the 16 programs that offer them, a partial offer counted as half, the
features still to build lead with math on traces and user functions (13.5 of 16, all four programs surveyed in full),
then long-term logging with alarms (9.5), limit lines with pass or fail (7.0), the dither, J-test and jitter signals
(6.5, three and a half of the four surveyed in full), the decay views of a response (6.5) and automated test runs with
reports (6.0). Of the features in the engine, the automation interface (10.0), the arbitrary waveform (9.0) and the
harmonics from a sweep (3.5) need commands and pages. Math on traces and limit lines need no change to the engine or
the gateway: a stored reference trace, the difference or ratio of the live trace and the reference, and arithmetic
between channels can all be done in the page, on the traces it already receives. The J-test and dither signals are a
new kind of source in the generator. The remaining parts of rows counted as built are a zoom FFT, AM and FM in the
generator, the delay between two inputs, the minimum phase of a response, the analysis of a recording through the
measurements, and the import of FRD and ZMA files.

"""
s = s.replace(old_next, new_next)

rep("""| Zoom FFT or analysis at chosen frequencies | VA, a zoom FFT and a Goertzel filter bank [M1, spectrum, custom-spectrum]; partly Daqarta, by decimation [M5, dw_0x0s] | To build | `src/fft.cpp`, `src/demod.cpp` |""",
    """| Zoom FFT or analysis at chosen frequencies | VA, a zoom FFT and a Goertzel filter bank [M1, spectrum, custom-spectrum]; partly Daqarta, by decimation [M5, dw_0x0s] | Built, at chosen frequencies | The lock-in's demodulators (Section 22) and the meters' harmonic readings (Section 26); a zoom FFT to add |""")
rep("""| Modulation and bursts | Partly VA, amplitude modulation [M1, generator]; Daqarta [M5, dw_0gii]; partly REW, tone bursts [M6, siggen.html] | In the engine | The burst gate; AM and FM are to build |""",
    """| Modulation and bursts | Partly VA, amplitude modulation [M1, generator]; Daqarta [M5, dw_0gii]; partly REW, tone bursts [M6, siggen.html] | Built, bursts | The generator page's bursts (interface note, `source` with `burst`); AM and FM to build |""")
rep("""| Multitone TD+N | ARTA [M2, pp. 50–53]; REW [M6, spectrum.html] | To build | Section 21 |""",
    """| Multitone TD+N | ARTA [M2, pp. 50–53]; REW [M6, spectrum.html] | Built | `meas_multitone_tdn` in `gateway/src/measure.cpp` (interface note, Section 18) |""")
rep("""| Crosstalk between channels | None of the four | To build | Section 21 |""",
    """| Crosstalk between channels | None of the four | Built | `meas_crosstalk` in `gateway/src/measure.cpp` (interface note, Section 18) |""")
rep("""| Delay finder between two signals | Partly VA, a normalised cross-correlation [M1, spectrum]; ARTA [M2, §4.5, p. 75]; partly Daqarta, a calibrated duplex delay [M5, dw_0udd]; REW [M6, makingmeasurements.html, graph_allspl.html] | In the engine | `src/xcorr.cpp`, the loopback probe |""",
    """| Delay finder between two signals | Partly VA, a normalised cross-correlation [M1, spectrum]; ARTA [M2, §4.5, p. 75]; partly Daqarta, a calibrated duplex delay [M5, dw_0udd]; REW [M6, makingmeasurements.html, graph_allspl.html] | Built, output to input | The Lock-in page's offset measurement with a noise burst (interface note, `delta`), `src/xcorr.cpp`; the delay between two inputs to add |""")

p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("edited", p)
