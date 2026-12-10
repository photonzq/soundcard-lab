"""Check runner for the filter on each generator source (frontend/scm_client/genfilter.py and the gateway's genfilter
messages; framework_plan.md, Section 31; interfaces.md, Section 25): one check at a time, printing the value, the
reference, the error and the tolerance. Instant; no engine, no sound: the gateway talks to a stand-in that records
the commands and answers as the engine does.

  python frontend/checks/genfilter_check.py

  1. The cookbook sections (peaking, notch, low and high shelf) against the bilinear transform of their analog
     prototypes prewarped to f0 (SciPy's bilinear and freqz), their gain at f0, and the notch's zero.
  2. High-pass and low-pass blocks: the input filter's designs (sosfreqz), the step-invariant Bessel as the parallel
     group, the Gaussian FIR's taps.
  3. The graphic equaliser: the base-10 centres 1000 x 10^(0.3 x) and 1000 x 10^(0.1 x), Q = sqrt(r)/(r - 1), each
     band's gain at its centre, neighbours crossing at half their gain in dB, a band at 0 dB without a section, a band
     at or above 0.45 fs left out and named.
  4. The FIR from a response: firwin2 with window "hann" and nfreqs = M/2 + 1, symmetry, the delay (L - 1)/(2 fs),
     the magnitude at the points, a convolution of FIR blocks.
  5. A whole design's response (sections, parallel group, FIR) against sosfreqz and the taps, and the plots' grid,
     magnitude, phase and group delay.
  6. Limits and refusals, each naming its block.
  7. The gateway's messages through a stand-in for the engine: codes 93, 94, 95 with their arguments, 96, the state
     field generator.filters, previews to one page with a waiting one replaced, refusals keeping the previous filter,
     the load again after a new output stream or rate, without an engine, and the status bits of code 43.
  8. The Generator page's rows (Section 25.5) through the stand-in: one row at first; add takes a free tone slot, then
     a source slot, and is refused when every slot has a row; slots that play or have a filter are shown; remove stops
     the slot and sends code 96; convert moves the settings and the filter both ways and is refused when no slot is
     free; the state's rows, added and engine_slots.
  9. The poles and zeros for the editor's map (framework_plan.md, Section 32.6): the serial sections' roots against
     SciPy's sos2zpk, each with its block; the step-invariant Bessel's poles alone, which map by s = fs ln z (Eq. 99)
     exactly onto the analog Bessel's; the FIR's zeros counted; a Butterworth high-pass's pole pairs at its corner with
     the Q of its analog prototype, and a notch's Q; and the roots in the gateway's view.
"""
import asyncio
import json
import math
import sys
import warnings
from pathlib import Path

import numpy as np
from scipy import signal

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gateway  # noqa: E402
from scm_client import genfilter as GF  # noqa: E402
from scm_client import input_filter as IF  # noqa: E402
from scm_client import layout as L  # noqa: E402

RESULTS = []


def check(name, value, reference, tol):
    err = abs(value - reference)
    ok = bool(err <= tol)
    RESULTS.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}: value {value:.10g}, reference {reference:.10g}, error {err:.3g}, "
          f"tolerance {tol:.3g}")


def check_true(name, ok, detail=""):
    RESULTS.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f": {detail}" if detail else ""))


def freqz_row(row, f, fs):
    return signal.freqz(row[:3], row[3:], worN=f, fs=fs)[1]


def analog_prototype(kind, q, gain_db):
    """The cookbook's analog prototypes with s normalised to the centre or shelf frequency."""
    A = 10.0 ** (gain_db / 40.0)
    if kind == "peaking":
        return [1.0, A / q, 1.0], [1.0, 1.0 / (A * q), 1.0]
    if kind == "notch":
        return [1.0, 0.0, 1.0], [1.0, 1.0 / q, 1.0]
    r = math.sqrt(A) / q
    if kind == "lowshelf":
        return [A, A * r, A * A], [A, r, 1.0]
    return [A * A, A * r, A], [1.0, r, A]


def bilinear_reference(kind, f0, q, gain_db, fs):
    """The prototype at s / wa, wa = 2 fs tan(pi f0 / fs), through SciPy's bilinear transform."""
    b, a = analog_prototype(kind, q, gain_db)
    wa = 2.0 * fs * math.tan(math.pi * f0 / fs)
    scale = np.array([1.0 / wa ** 2, 1.0 / wa, 1.0])
    return signal.bilinear(np.array(b) * scale, np.array(a) * scale, fs)


def part1():
    print("1. Cookbook sections against the bilinear transform of their analog prototypes")
    worst = 0.0
    for fs in (44100.0, 48000.0, 192000.0):
        f = np.logspace(1, math.log10(0.45 * fs), 300)
        for kind in ("peaking", "notch", "lowshelf", "highshelf"):
            for f0 in (31.5, 1000.0, 0.3 * fs):
                for q in (0.5, 0.7071, 4.0):
                    for g in (-12.0, 6.0):
                        bz, az = bilinear_reference(kind, f0, q, g, fs)
                        href = signal.freqz(bz, az, worN=f, fs=fs)[1]
                        h = freqz_row(GF.cookbook(kind, f0, q, g, fs), f, fs)
                        worst = max(worst, float(np.max(np.abs(h - href) / np.maximum(np.abs(href), 1e-3))))
    # relative to |H_ref| (to 1e-3 near the notch's zero): both are evaluated in 64-bit, and a section at 31.5 Hz and
    # 192 kHz has its poles so near z = 1 that 1 + a1 z^-1 + a2 z^-2 keeps about eight digits there
    check("largest |H - H_ref| / |H_ref| over 4 kinds x 3 rates x 3 frequencies x 3 Q x 2 gains", worst, 0.0, 1e-7)
    fs = 48000.0
    for kind, g in (("peaking", 9.0), ("peaking", -15.0)):
        h = freqz_row(GF.cookbook(kind, 2500.0, 3.0, g, fs), [2500.0], fs)[0]
        check(f"{kind} at {g:+g} dB: gain at f0 (dB)", 20 * math.log10(abs(h)), g, 1e-9)
    h = freqz_row(GF.cookbook("notch", 1000.0, 10.0, 0.0, fs), [1000.0], fs)[0]
    check("notch: |H(f0)|", abs(h), 0.0, 1e-9)
    for kind, f_far, ref in (("lowshelf", 0.0, 6.0), ("lowshelf", 0.5 * fs - 1e-9, 0.0),
                             ("highshelf", 0.0, 0.0), ("highshelf", 0.5 * fs - 1e-9, 6.0)):
        h = freqz_row(GF.cookbook(kind, 1000.0, 0.7071, 6.0, fs), [f_far], fs)[0]
        check(f"{kind} +6 dB: gain at {'0 Hz' if f_far == 0 else 'fs/2'} (dB)", 20 * math.log10(abs(h)), ref, 1e-6)


def part2():
    print("2. High-pass and low-pass blocks: the input filter's designs")
    fs = 96000.0
    f = np.logspace(0, math.log10(0.45 * fs), 400)
    for kind, typ, order, fc in (("highpass", "butterworth", 4, 20.0), ("highpass", "bessel", 3, 50.0),
                                 ("lowpass", "butterworth", 8, 20000.0), ("lowpass", "bessel", 6, 10000.0)):
        d = GF.design([{"kind": kind, "type": typ, "order": order, "corner_hz": fc}], fs)
        ref = IF.design_side(kind, {"type": typ, "order": order, "corner_hz": fc}, fs)[0]
        href = signal.sosfreqz(ref, worN=f, fs=fs)[1]
        err = float(np.max(np.abs(GF.response(d, f) - href) / np.abs(href)))
        # relative: from 1 Hz a high-pass's poles near z = 1 leave both evaluations about eight digits
        check(f"{kind} {typ} order {order} at {fc:g} Hz: largest |H - sosfreqz| / |sosfreqz|", err, 0.0, 1e-7)
        check(f"  its gain at the corner (dB)", 20 * math.log10(abs(GF.response(d, [fc])[0])), -3.0103, 0.01)
    d = GF.design([{"kind": "lowpass", "type": "bessel_step", "order": 8, "corner_hz": 5000.0}], fs)
    par = IF.design_side("lowpass", {"type": "bessel_step", "order": 8, "corner_hz": 5000.0}, fs)[3]
    check("step-invariant Bessel, order 8: the parallel group's sections (count)", d["parallel"], len(par), 0)
    check("  and no serial section (count)", d["sections"] - d["parallel"], 0, 0)
    check("  its response against the input filter's parallel sum", float(np.max(np.abs(
        GF.response(d, f) - IF._par_response(par, f, fs)))), 0.0, 1e-12)
    d = GF.design([{"kind": "lowpass", "type": "gaussian", "corner_hz": 2000.0}], 48000.0)
    taps = IF.gaussian_taps(IF.gaussian_sigma(2000.0, 48000.0))
    check("Gaussian FIR: the input filter's taps", float(np.max(np.abs(d["taps"] - taps))), 0.0, 0.0)
    check("  its delay (ms) = (L - 1) / (2 fs)", d["delay_ms"], 1000.0 * (len(taps) - 1) / 96000.0, 1e-12)


def part3():
    print("3. The graphic equaliser")
    for b, xs, r in ((1, range(-5, 5), 10 ** 0.3), (3, range(-17, 14), 10 ** 0.1)):
        centres, ratio = GF.graphic_centres(b)
        err = max(abs(c - 1000.0 * r ** x) / (1000.0 * r ** x) for c, x in zip(centres, xs))
        check(f"{b} band(s) per octave: centres 1000 x {r:.4f}^x, x = {xs[0]}..{xs[-1]} (largest relative error)",
              err, 0.0, 4e-15)
        check(f"  count", len(centres), len(xs), 0)
        check(f"  Q = sqrt(r)/(r - 1)", GF.graphic_q(b), math.sqrt(r) / (r - 1), 1e-15)
    check("Q of octave bands (plan: 1.419)", GF.graphic_q(1), 1.419, 5e-4)
    check("Q of third-octave bands (plan: 4.333)", GF.graphic_q(3), 4.333, 5e-4)
    fs = 48000.0
    gains = [0.0] * 31
    gains[10], gains[11] = 8.0, 8.0  # 200 Hz and 251 Hz
    gains[20] = -6.0  # 2 kHz
    d = GF.design([{"kind": "graphic", "bands_per_octave": 3, "gains_db": gains}], fs)
    check("third-octave bands, 3 set: sections (bands at 0 dB add none)", d["sections"], 3, 0)
    centres, r = GF.graphic_centres(3)
    for k in (10, 20):
        row = GF.cookbook("peaking", centres[k], GF.graphic_q(3), gains[k], fs)
        check(f"  band at {centres[k]:.1f} Hz: its section's gain at the centre (dB)",
              20 * math.log10(abs(freqz_row(row, [centres[k]], fs)[0])), gains[k], 1e-9)
    # neighbours cross where each is at half its gain in dB (plan, Eq. 93): exact in the analog prototype, and within
    # the bilinear transform's warping far below fs/2 (at 200 Hz and 48 kHz, 1e-4 dB)
    for k in (10, 11):
        row = GF.cookbook("peaking", centres[k], GF.graphic_q(3), 8.0, fs)
        fm = math.sqrt(centres[10] * centres[11])
        check(f"  band at {centres[k]:.1f} Hz alone, at the midpoint {fm:.1f} Hz (dB): half its gain",
              20 * math.log10(abs(freqz_row(row, [fm], fs)[0])), 4.0, 1e-3)
    d = GF.design([{"kind": "graphic", "bands_per_octave": 3, "gains_db": [1.0] * 31}], 44100.0)
    check("at 44.1 kHz the 20 kHz band (centre 19953 Hz, 0.45 fs = 19845 Hz) is left out: sections", d["sections"], 30,
          0)
    check_true("  and named among the problems, the design not refused", d["ok"] and d["problems"] and
               "19.95 kHz" in d["problems"][0], "; ".join(d["problems"]))
    d = GF.design([{"kind": "graphic", "bands_per_octave": 1, "gains_db": [0.0] * 9 + [18.5]}], fs)
    check_true("a gain of 18.5 dB is refused, naming the block and the band", not d["ok"] and
               "block 1 (graphic equaliser)" in d["problems"][0] and "15.85 kHz" in d["problems"][0], d["problems"][0])


def part4():
    print("4. The FIR from a response")
    fs = 48000.0
    for n, pts in ((255, [[100.0, 0.0], [10000.0, -12.0]]), (1023, [[50.0, 6.0], [400.0, 0.0], [3000.0, -3.0],
                                                                    [12000.0, -20.0]]),
                   (4095, [[20.0, -3.0], [20000.0, 3.0]]), (15, [[1000.0, -6.0]])):
        d = GF.design([{"kind": "response", "points": pts, "taps": n}], fs)
        h = d["taps"]
        M = 1 << math.ceil(math.log2(4 * n))
        x = np.linspace(0.0, fs / 2, M // 2 + 1)
        with np.errstate(divide="ignore"):
            lv = np.interp(np.log(x), np.log([p[0] for p in pts]), [p[1] for p in pts])
        ref = signal.firwin2(n, x, 10.0 ** (lv / 20.0), nfreqs=M // 2 + 1, window="hann", fs=fs)
        check(f"L = {n}, {len(pts)} point(s): largest |h - firwin2| (M = {M})", float(np.max(np.abs(h - ref))), 0.0,
              1e-15)
        check(f"  symmetry: largest |h_j - h_(L-1-j)| over the largest tap", float(np.max(np.abs(h - h[::-1])) /
                                                                               np.max(np.abs(h))), 0.0, 1e-12)
        check(f"  delay (ms) = (L - 1) / (2 fs)", d["delay_ms"], 1000.0 * (n - 1) / (2 * fs), 1e-12)
        gd = GF.plots(d)["gd_ms"]
        check(f"  the plots' group delay at 10 Hz (ms)", gd[0], 1000.0 * (n - 1) / (2 * fs), 1e-4)
    # the magnitude where the window's blur, about 2 fs / L wide, is far from a corner of the wanted curve
    for n, f_test in ((1023, (1000.0, 2000.0, 5000.0)), (4095, (200.0, 500.0, 1000.0, 5000.0))):
        d = GF.design([{"kind": "response", "points": [[100.0, 0.0], [10000.0, -12.0]], "taps": n}], fs)
        for ft in f_test:
            want = float(np.interp(math.log(ft), np.log([100.0, 10000.0]), [0.0, -12.0]))
            check(f"L = {n}: level at {ft:g} Hz against the wanted {want:.3f} dB",
                  20 * math.log10(abs(GF.response(d, [ft])[0])), want, 0.01)
    check("held beyond the last point: a single point of -6 dB gives -6 dB at 20 kHz (L = 255)",
          20 * math.log10(abs(GF.response(GF.design([{"kind": "response", "points": [[1000.0, -6.0]], "taps": 255}],
                                                    fs), [20000.0])[0])), -6.0, 0.01)
    a = {"kind": "response", "points": [[100.0, 0.0], [10000.0, -12.0]], "taps": 255}
    b = {"kind": "lowpass", "type": "gaussian", "corner_hz": 4000.0}
    d = GF.design([a, b], fs)
    conv = np.convolve(GF.design([a], fs)["taps"], GF.design([b], fs)["taps"])
    check("two FIR blocks: the convolution of their taps", float(np.max(np.abs(d["taps"] - conv))), 0.0, 1e-17)
    check("  length L1 + L2 - 1", d["length"], 255 + len(GF.design([b], fs)["taps"]) - 1, 0)


def part5():
    print("5. A whole design and its plots")
    fs = 48000.0
    blocks = [{"kind": "highpass", "type": "butterworth", "order": 2, "corner_hz": 30.0},
              {"kind": "peaking", "freq_hz": 1000.0, "q": 2.0, "gain_db": 6.0},
              {"kind": "notch", "freq_hz": 3000.0, "q": 20.0, "bypass": True},
              {"kind": "lowpass", "type": "bessel_step", "order": 4, "corner_hz": 12000.0},
              {"kind": "response", "points": [[100.0, 0.0], [10000.0, -6.0]], "taps": 511}]
    d = GF.design(blocks, fs)
    check_true("designed", d["ok"], d["summary"])
    check("sections: 1 (high-pass) + 1 (peaking) + 2 (Bessel's parallel group); the bypassed notch adds none",
          d["sections"], 4, 0)
    check("  parallel", d["parallel"], 2, 0)
    check_true("  the summary leaves the bypassed block out", "notch" not in d["summary"], d["summary"])
    rows = GF.rows(d)
    check("rows for code 93: the serial sections first (b0 of the high-pass)", rows[0][0], d["sos"][0][0], 0.0)
    check("  the parallel group last (a1 of the last)", rows[-1][3], d["par"][-1][4], 0.0)
    f = np.logspace(1, math.log10(0.45 * fs), 500)
    ser = signal.sosfreqz(d["sos"], worN=f, fs=fs)[1]
    par = sum(signal.freqz(r[:3], r[3:], worN=f, fs=fs)[1] for r in d["par"])
    fir = signal.freqz(d["taps"], [1.0], worN=f, fs=fs)[1]
    href = ser * par * fir
    check("response() against sosfreqz x the parallel sum x freqz of the taps (largest relative difference)",
          float(np.max(np.abs(GF.response(d, f) - href) / np.abs(href))), 0.0, 1e-9)
    p = GF.plots(d)
    check("plots: points", len(p["f"]), GF.PLOT_POINTS, 0)
    check("  first frequency (Hz)", p["f"][0], 10.0, 1e-9)
    check("  last frequency, 0.45 fs (Hz)", p["f"][-1], 0.45 * fs, 1e-6)
    fp = np.array(p["f"])
    h = GF.response(d, fp)
    # the plots carry six significant digits: 0.001 dB at -100 dB and below
    check("  magnitude against response() (largest dB difference)",
          float(np.max(np.abs(np.array(p["mag_db"]) - 20 * np.log10(np.abs(h))))), 0.0, 1e-3)
    tau = (d["length"] - 1) / 2.0 / fs
    hx = h * np.exp(2j * np.pi * fp * tau)  # the FIR's delay taken out, as the plot shows it
    dphi = np.angle(np.exp(1j * (np.radians(np.array(p["phase_deg"])) - np.angle(hx))))
    # six significant digits again: 0.001 degree from 100 degrees, 0.01 degree from 1000 degrees
    check("  phase less the FIR's delay, against response() (largest wrapped difference, degrees)",
          float(np.degrees(np.max(np.abs(dphi)))), 0.0, 1e-2)
    fd = np.logspace(1, math.log10(0.45 * fs), 20000)
    ph = np.unwrap(np.angle(GF.response(d, fd) * np.exp(2j * np.pi * fd * tau)))
    gd_num = np.interp(fp, fd, -np.gradient(ph, 2 * np.pi * fd)) + tau
    rel = np.abs(np.array(p["gd_ms"]) / 1000.0 - gd_num) / np.maximum(gd_num, 1e-6)
    check("  group delay against the numerical derivative of the phase (largest relative difference)",
          float(np.max(rel[(fp > 20.0) & (fp < 20000.0)])), 0.0, 1e-3)


def part6():
    print("6. Limits and refusals")
    fs = 48000.0
    lp8 = {"kind": "lowpass", "type": "butterworth", "order": 8, "corner_hz": 15000.0}
    cases = [
        ("49 sections (31 bands, 2 x 4 low-pass sections, 10 peaking)",
         [{"kind": "graphic", "bands_per_octave": 3, "gains_db": [1.0] * 31}, lp8, lp8] +
         [{"kind": "peaking", "freq_hz": 1000.0 + 100 * k, "q": 1.0, "gain_db": 1.0} for k in range(10)], 48000.0,
         "block 13 (peaking)"),
        ("two step-invariant Bessel low-passes", [{"kind": "lowpass", "type": "bessel_step", "order": 4,
                                                   "corner_hz": 5000.0}] * 2, fs, "block 2 (low-pass)"),
        ("FIR blocks beyond 4095 taps", [{"kind": "response", "points": [[100.0, 0.0]], "taps": 4095},
                                         {"kind": "lowpass", "type": "gaussian", "corner_hz": 5000.0}], fs,
         "block 2 (low-pass)"),
        ("an even number of taps", [{"kind": "response", "points": [[100.0, 0.0]], "taps": 256}], fs,
         "block 1 (FIR from a response)"),
        ("13 taps", [{"kind": "response", "points": [[100.0, 0.0]], "taps": 13}], fs, "block 1 (FIR from a response)"),
        ("points not rising", [{"kind": "response", "points": [[1000.0, 0.0], [500.0, -3.0]], "taps": 255}], fs,
         "block 1 (FIR from a response)"),
        ("a level of 70 dB", [{"kind": "response", "points": [[1000.0, 70.0]], "taps": 255}], fs,
         "block 1 (FIR from a response)"),
        ("an unknown kind", [{"kind": "peaking", "freq_hz": 1000.0, "q": 1.0, "gain_db": 1.0}, {"kind": "comb"}], fs,
         "block 2"),
        ("a field that is no number", [{"kind": "notch", "freq_hz": None, "q": 5.0}], fs,
         "block 1 (notch): the frequency is not a number"),
        ("Q of 0.05", [{"kind": "peaking", "freq_hz": 1000.0, "q": 0.05, "gain_db": 3.0}], fs, "block 1 (peaking)"),
        ("a gain of 31 dB", [{"kind": "lowshelf", "freq_hz": 100.0, "q": 0.7, "gain_db": 31.0}], fs,
         "block 1 (low shelf)"),
        ("a frequency above 0.45 fs", [{"kind": "highshelf", "freq_hz": 22000.0, "q": 0.7, "gain_db": 3.0}], fs,
         "block 1 (high shelf)"),
        ("a Gaussian high-pass", [{"kind": "highpass", "type": "gaussian", "corner_hz": 100.0}], fs,
         "block 1 (high-pass)"),
        ("a low-pass corner above 0.45 fs", [lp8 | {"corner_hz": 22000.0}], fs, "block 1 (low-pass)"),
        ("order 9", [lp8 | {"order": 9}], fs, "block 1 (low-pass)"),
        ("a graphic of 1 band per octave with 31 gains", [{"kind": "graphic", "bands_per_octave": 1,
                                                          "gains_db": [0.0] * 31}], fs, "block 1 (graphic equaliser)"),
    ]
    for name, blocks, rate, who in cases:
        d = GF.design(blocks, rate)
        check_true(f"refused: {name}, naming {who}", not d["ok"] and d["problems"] and d["problems"][0].startswith(who),
                   d["problems"][0] if d["problems"] else "not refused")
    check("the same with the tenth peaking block bypassed: 48 sections fit", GF.design(
        [{"kind": "graphic", "bands_per_octave": 3, "gains_db": [1.0] * 31}, lp8, lp8] +
        [{"kind": "peaking", "freq_hz": 1000.0, "q": 1.0, "gain_db": 1.0, "bypass": k == 9} for k in range(10)],
        48000.0)["sections"], 48, 0)
    d = GF.design([{"kind": "response", "points": [[100.0, 0.0]], "taps": 1023}], fs)
    check_true("1023 taps: streaming_ok", d["ok"] and d["streaming_ok"])
    d = GF.design([{"kind": "response", "points": [[100.0, 0.0]], "taps": 1025}], fs)
    check_true("1025 taps: designed, not streaming_ok", d["ok"] and not d["streaming_ok"])
    d = GF.design([{"kind": "response", "points": [[100.0, 0.0]], "taps": 4095}], fs)
    check("4095 taps fit (taps)", d["length"], 4095, 0)


# ---- the gateway through a stand-in for the engine -------------------------------------------------------------------

class StandIn:
    """Replaces the gateway's command call: records (code, target, args, iargs) and answers as the engine does; codes
    in `refuse` are answered with result_code 3 (or the code given) and a reason; code 43 reports `bits`."""

    def __init__(self, gw):
        self.sent, self.refuse, self.bits = [], {}, 0
        self.rate, self.generation = 48000, 1
        gw._cmd = self.cmd
        gw.engine = object()  # the handlers ask only whether there is one
        gw.state = object()  # not None: the output's slot comes from output() below
        gw._output_slot = self.output
        self.pages = []

        async def broadcast(data, view=None, sockets=None):
            self.pages.append((sockets, json.loads(data)))
        gw._broadcast = broadcast

    def output(self):
        if self.rate is None:
            return None, None
        return 1, {"stream_mapping": b"scm-out-1\0", "generation": self.generation, "sample_rate": self.rate}

    async def cmd(self, code, target=0, args=(), iargs=(), text=""):
        self.sent.append((code, target, tuple(args), tuple(iargs)))
        if code in self.refuse:
            return {"status": L.CS_DONE, "result_code": self.refuse[code], "results": [0.0] * 4,
                    "reply": "a streaming source plays"}
        return {"status": L.CS_DONE, "result_code": 0, "results": [4096.0, 0.0, float(self.bits), 0.0], "reply": "ok"}

    def codes(self):
        return [c for c, _, _, _ in self.sent]


def filters(gw):
    """The state's field generator.filters as a page receives it (the gateway's whole state message needs the
    engine's state record, which the stand-in does not have; gw2 below checks that message)."""
    return json.loads(json.dumps(gw._gf_state()))["filters"]


async def settle(gw):
    while gw.tasks:
        await asyncio.gather(*list(gw.tasks))


async def gateway_checks():
    print("7. The gateway's messages, through a stand-in for the engine")
    gw = gateway.Gateway(30.0)
    eng = StandIn(gw)
    blocks = [{"kind": "peaking", "freq_hz": 1000.0, "q": 2.0, "gain_db": 6.0, "bypass": False},
              {"kind": "lowpass", "type": "bessel_step", "order": 4, "corner_hz": 15000.0, "bypass": False},
              {"kind": "response", "points": [[100.0, 0.0], [10000.0, -6.0]], "taps": 31, "bypass": False}]
    await gw.handle({"type": "genfilter", "slot": "source3", "action": "apply", "blocks": blocks})
    d = GF.design(blocks, 48000.0)
    loads = [s for s in eng.sent if s[0] == L.CMD_GEN_FILTER_LOAD]
    taps = [s for s in eng.sent if s[0] == L.CMD_GEN_FILTER_TAPS]
    applies = [s for s in eng.sent if s[0] == L.CMD_GEN_FILTER_APPLY]
    check("apply on source3: the codes are 93, 94, 95 in that order (1 = yes)",
          float(eng.codes() == [93] * len(loads) + [94] * len(taps) + [95]), 1.0, 0)
    check("  sections loaded (code 93), one per section", len(loads), d["sections"], 0)
    check("  target: filter slot 4 + 3 = 7 for every command (1 = yes)", float(all(s[1] == 7 for s in eng.sent)), 1.0,
          0)
    check("  code 93 iargs: the sections' indices 0, 1, 2 (1 = yes)",
          float([s[3][0] for s in loads] == list(range(d["sections"]))), 1.0, 0)
    load_no = applies[0][3][1]
    check("  one load number for every command (1 = yes)", float(all(s[3][1] == load_no for s in eng.sent)), 1.0, 0)
    check("  code 93 args: b0 b1 b2 a1 a2 of the first section (largest difference)",
          float(np.max(np.abs(np.array(loads[0][2]) - np.array(GF.rows(d)[0])))), 0.0, 0.0)
    check("  the parallel group's last section is loaded last (a2)", loads[-1][2][4], d["par"][-1][5], 0.0)
    check("  code 94: taps in groups of eight, 31 taps (commands)", len(taps), 4, 0)
    check("  code 94 iargs: the first tap's index 0, 8, 16, 24 (1 = yes)",
          float([s[3][0] for s in taps] == [0, 8, 16, 24]), 1.0, 0)
    sent_taps = np.concatenate([np.array(s[2]) for s in taps])
    check("  the taps sent are the design's (largest difference)", float(np.max(np.abs(sent_taps[:31] - d["taps"]))),
          0.0, 0.0)
    check("  the last group is filled with zeros past tap 31", float(np.max(np.abs(sent_taps[31:]))), 0.0, 0.0)
    check("  code 95 args[0]: the output's rate (Hz)", applies[0][2][0], 48000.0, 0.0)
    check("  code 95 iargs: S, load, P, L (1 = (3, load, 2, 31))",
          float(applies[0][3] == (d["sections"], load_no, 2, 31)), 1.0, 0)
    st = filters(gw)
    s3 = st.get("source3", {})
    check_true("state generator.filters.source3 carries blocks, summary, sections, taps, delay_ms, streaming_ok, "
               "message", all(k in s3 for k in ("blocks", "summary", "sections", "taps", "delay_ms", "streaming_ok",
                                                 "message")), ", ".join(sorted(s3)))
    check("  sections: the peaking and the order-4 Bessel's two parallel terms", s3.get("sections", -1), 3, 0)
    check("  taps", s3.get("taps", -1), 31, 0)
    check("  delay_ms = 30 / 96 ms", s3.get("delay_ms", -1), 30.0 / 96.0, 1e-12)
    check_true("  loaded, streaming_ok, the reply says applied", s3.get("loaded") and s3.get("streaming_ok") and
               s3.get("message", "").startswith("applied"), s3.get("message", ""))
    check_true("  the blocks as stored, three of them", len(s3.get("blocks", [])) == 3)

    eng.sent.clear()
    await gw.handle({"type": "genfilter", "slot": "tone0", "action": "apply",
                     "blocks": [{"kind": "notch", "freq_hz": 1000.0, "q": 10.0}]})
    check("tone0: target filter slot 0 (1 = every command)", float(all(s[1] == 0 for s in eng.sent)), 1.0, 0)
    check("  no taps: no code 94 (count)", eng.codes().count(94), 0, 0)
    check("  code 95 iargs[3]: L = 0", [s for s in eng.sent if s[0] == 95][0][3][3], 0, 0)
    eng.sent.clear()
    await gw.handle({"type": "genfilter", "slot": "fra", "action": "apply",
                     "blocks": [{"kind": "response", "points": [[100.0, 0.0]], "taps": 2047}]})
    check("fra: target filter slot 12 (1 = every command)", float(all(s[1] == 12 for s in eng.sent)), 1.0, 0)
    check("  2047 taps in 256 commands of eight", eng.codes().count(94), 256, 0)
    check_true("  streaming_ok false above 1023 taps", filters(gw)["fra"]["streaming_ok"] is False)

    print("   refusals keep the previous filter")
    eng.sent.clear()
    await gw.handle({"type": "genfilter", "slot": "source3", "action": "apply",
                     "blocks": [{"kind": "peaking", "freq_hz": 1000.0, "q": 500.0, "gain_db": 3.0}]})
    check("a design refused by the gateway sends nothing (commands)", len(eng.sent), 0, 0)
    st = filters(gw)["source3"]
    check_true("  the previous filter stays (sections 3) and the reply names the block",
               st["sections"] == 3 and "block 1 (peaking)" in st["message"] and st["message"].startswith("refused"),
               st["message"])
    eng.refuse = {L.CMD_GEN_FILTER_APPLY: 3}
    await gw.handle({"type": "genfilter", "slot": "source3", "action": "apply",
                     "blocks": [{"kind": "response", "points": [[100.0, 0.0]], "taps": 1025}]})
    st = filters(gw)["source3"]
    check_true("code 95 refused by the engine: the previous filter stays, the engine's reason said",
               st["sections"] == 3 and st["taps"] == 31 and "a streaming source plays" in st["message"], st["message"])
    eng.refuse = {}

    print("   off")
    eng.sent.clear()
    await gw.handle({"type": "genfilter", "slot": "tone0", "action": "off"})
    check_true("off on tone0: one code 96 to slot 0", eng.sent == [(96, 0, (), ())], str(eng.sent))
    check_true("  tone0 has left generator.filters, its reply is 'off'", "tone0" not in filters(gw) and
               gw._gf_state()["filter_messages"]["tone0"] == "off")
    eng.sent.clear()
    await gw.handle({"type": "genfilter", "slot": "tone2", "action": "apply",
                     "blocks": [{"kind": "notch", "freq_hz": 50.0, "q": 5.0, "bypass": True}]})
    check_true("every block bypassed: code 96, the blocks kept", eng.codes() == [96] and
               filters(gw)["tone2"]["summary"] == "all blocks bypassed", filters(gw)["tone2"]["summary"])

    print("   previews")
    page = object()
    eng.pages.clear()
    await gw.handle({"type": "genfilter", "slot": "source1", "action": "preview", "blocks": blocks, "_socket": page})
    await gw.handle({"type": "genfilter", "slot": "source1", "action": "preview", "blocks": blocks[:1],
                     "_socket": page})
    await gw.handle({"type": "genfilter", "slot": "source1", "action": "preview", "blocks": blocks[:2],
                     "_socket": page})
    await settle(gw)
    views = [m for s, m in eng.pages if m.get("type") == "genfilter_view"]
    check("three previews while the first is computed: two views (the waiting one replaced)", len(views), 2, 0)
    check_true("  each to the asking page alone", all(s == [page] for s, m in eng.pages))
    v = views[-1]
    check_true("  the last view is the newest request's (2 blocks)", v["sections"] == 1 + 2 and v["taps"] == 0,
               v["summary"])
    check_true("  fields slot, fs, summary, sections, taps, delay_ms, problems, f, mag_db, phase_deg, gd_ms",
               all(k in v for k in ("slot", "fs", "summary", "sections", "taps", "delay_ms", "problems", "f", "mag_db",
                                    "phase_deg", "gd_ms")))
    check("  plot points", len(v["f"]), GF.PLOT_POINTS, 0)
    check_true("  the roots for the map: poles, zeros, the FIR's zeros counted, the blocks' roots",
               "roots" in v and all(k in v["roots"] for k in ("poles", "zeros", "fir_zeros", "parallel_zeros", "blocks"))
               and len(v["roots"]["poles"]) == sum(1 for s_ in v["roots"]["blocks"] for e in s_["poles"]
                                                   for _ in range(e["n"] * (1 if e["real"] else 2))))
    check("  grid from 10 Hz (Hz)", v["f"][0], 10.0, 1e-9)
    check("  to 0.45 fs (Hz)", v["f"][-1], 21600.0, 1e-6)
    check("  a preview sends no command to the engine", len([s for s in eng.sent if s[0] in (93, 94, 95)]), 0, 0)
    eng.pages.clear()
    await gw.handle({"type": "genfilter", "slot": "source1", "action": "preview", "_socket": page,
                     "blocks": [{"kind": "response", "points": [[100.0, 0.0]], "taps": 8}]})
    await settle(gw)
    v = eng.pages[-1][1]
    check_true("  a refused preview: ok false, the reason, no plots", not v["ok"] and v["problems"] and not v["f"],
               v["problems"][0] if v["problems"] else "")

    print("   loaded again after a new output stream or rate")
    gw._check_genfilters()
    await settle(gw)
    eng.sent.clear()
    gw._check_genfilters()
    await settle(gw)
    check("the same output: nothing loaded again (commands)", len(eng.sent), 0, 0)
    eng.generation = 2
    gw._check_genfilters()
    await settle(gw)
    slots_applied = sorted({s[1] for s in eng.sent if s[0] == 95})
    check_true("a new output stream (generation 2): source3 and fra applied again (slots 7, 12)",
               slots_applied == [7, 12], str(slots_applied))
    check("  the bypassed tone2 sends nothing (code 96 count)", eng.codes().count(96), 0, 0)
    eng.sent.clear()
    eng.rate = 96000
    gw._check_genfilters()
    await settle(gw)
    ap = [s for s in eng.sent if s[0] == 95 and s[1] == 7]
    check("a new rate: code 95 args[0] (Hz)", ap[0][2][0] if ap else 0.0, 96000.0, 0.0)
    d96 = GF.design(filters(gw)["source3"]["blocks"], 96000.0)
    t96 = np.concatenate([np.array(s[2]) for s in eng.sent if s[0] == 94 and s[1] == 7])[:d96["length"]]
    check("  the taps are designed for 96 kHz (largest difference)", float(np.max(np.abs(t96 - d96["taps"]))), 0.0,
          0.0)
    check_true("  the reply says loaded for 96000 Hz", filters(gw)["source3"]["message"].startswith(
        "loaded for 96000 Hz"), filters(gw)["source3"]["message"])
    check("  delay_ms at 96 kHz = 30 / 192 ms", filters(gw)["source3"]["delay_ms"], 30.0 / 192.0, 1e-12)

    print("   a transient refusal is tried again; a lasting one waits for the next output")
    eng.refuse = {L.CMD_GEN_FILTER_APPLY: 4}  # the output queue is full
    eng.generation = 3
    gw._check_genfilters()
    await settle(gw)
    check_true("queue full: not loaded", not filters(gw)["source3"]["loaded"])
    eng.refuse = {}
    eng.sent.clear()
    gw._check_genfilters()
    await settle(gw)
    check_true("  tried again at the next check and loaded", filters(gw)["source3"]["loaded"] and
               7 in {s[1] for s in eng.sent if s[0] == 95})
    eng.refuse = {L.CMD_GEN_FILTER_APPLY: 3}
    eng.generation = 4
    gw._check_genfilters()
    await settle(gw)
    eng.sent.clear()
    gw._check_genfilters()
    await settle(gw)
    check("refused (3): not tried again for the same output (commands)", len(eng.sent), 0, 0)
    eng.refuse = {}

    print("   without an engine")
    gw2 = gateway.Gateway(30.0)
    await gw2.handle({"type": "genfilter", "slot": "source0", "action": "apply",
                      "blocks": [{"kind": "peaking", "freq_hz": 1000.0, "q": 1.0, "gain_db": 3.0}]})
    st = json.loads(gw2._state_message())["generator"]["filters"]["source0"]
    check_true("  kept, not loaded, and said so", not st["loaded"] and st["message"].startswith("kept"), st["message"])
    eng2 = StandIn(gw2)
    gw2._check_genfilters()
    await settle(gw2)
    check_true("  an engine with an output: loaded (code 95 to slot 4)", [s[1] for s in eng2.sent if s[0] == 95] ==
               [4] and filters(gw2)["source0"]["loaded"])
    gw2._disconnect("engine gone")
    del gw2._output_slot  # the gateway's own again: without the engine's state record, no output
    check_true("  the engine gone: the filter kept, not loaded",
               not json.loads(gw2._state_message())["generator"]["filters"]["source0"]["loaded"])

    print("   code 43's status bits")
    eng.bits = (1 << 7) | (1 << 12)
    gw._output_slot = eng.output
    await gw._poll_sources()
    st = filters(gw)
    check_true("bits 7 and 12: in_engine true for source3 and fra, false for tone2",
               st["source3"]["in_engine"] is True and st["fra"]["in_engine"] is True and
               st["tone2"]["in_engine"] is False)
    try:
        await gw.handle({"type": "genfilter", "slot": "source9", "action": "apply", "blocks": []})
        check_true("an unknown slot is not understood (raises for the page's request line)", False)
    except ValueError as e:
        check_true("an unknown slot is not understood (raises for the page's request line)", True, str(e))


async def rows_checks():
    print("8. The Generator page's rows, through the stand-in")
    gw = gateway.Gateway(30.0)
    eng = StandIn(gw)
    page = object()
    rows = lambda: gw._gen_state()["rows"]
    replies = lambda: [m for s, m in eng.pages if m.get("type") == "generator_rows_reply"]

    async def rowmsg(**m):
        await gw.handle({"type": "generator_rows", "_socket": page, **m})
        return replies()[-1]
    IN = gw._input_slots()
    check_true("the inputs' slots: source6 for input 1, source7 for input 2", IN == ["source6", "source7"], str(IN))
    check_true("one row at first besides the inputs' rows: the tone generator and the FRA excitation",
               rows() == IN + ["tone0", "fra"], str(rows()))
    r = await rowmsg(action="add")
    check_true("add: the first free tone slot, tone1, shown after the tone generator",
               r["ok"] and r["slot"] == "tone1" and rows() == IN + ["tone0", "tone1", "fra"], str(rows()))
    check_true("  the reply to the asking page alone", all(s == [page] for s, m in eng.pages))
    await rowmsg(action="add")
    await rowmsg(action="add")
    r = await rowmsg(action="add")
    check_true("the tones used: add takes source0", r["slot"] == "source0" and rows()[-2] == "source0", str(rows()))
    check("  no command to the engine for adding rows", len(eng.sent), 0, 0)
    gw.sources[5]["on"] = True
    await gw._gf_apply("source4", [{"kind": "notch", "freq_hz": 50.0, "q": 5.0}])
    check_true("a slot that plays (source5) or has a filter (source4) is shown without being added",
               rows() == IN + ["tone0", "tone1", "tone2", "tone3", "source0", "source4", "source5", "fra"] and
               gw._gen_state()["added"] == ["tone1", "tone2", "tone3", "source0"], str(rows()))
    gw.sources[5]["on"] = False
    await gw._gf_off("source4")
    check_true("state: rows, added and engine_slots", all(k in gw._gen_state() for k in ("rows", "added", "engine_slots")))

    print("   remove")
    await gw._gf_apply("tone2", [{"kind": "peaking", "freq_hz": 1000.0, "q": 1.0, "gain_db": 3.0}])
    gw.tones[1]["on"] = True
    eng.sent.clear()
    r = await rowmsg(action="remove", slot="tone2")
    check_true("remove tone2, which plays and has a filter: tone off (code 21 to tone 2), then code 96 to slot 2",
               [(c, tg) for c, tg, _, _ in eng.sent] == [(L.CMD_TONE_OFF, 2), (L.CMD_GEN_FILTER_OFF, 2)],
               str([(c, tg) for c, tg, _, _ in eng.sent]))
    check_true("  the row hidden, the reply ok", r["ok"] and "tone2" not in rows() and "tone2" not in gw.gf, str(rows()))
    check_true("  its settings kept for its next use (3000 Hz)", gw.tones[1]["freq_hz"] == 3000.0)
    for slot in ("tone0", "fra"):
        r = await rowmsg(action="remove", slot=slot)
        check_true(f"remove {slot}: refused, the row stays", not r["ok"] and slot in rows(), r["message"])

    print("   convert")
    s0 = gw.sources[0]
    s0.update(kind="wave", sub=2, freq=440.0, level_db=-12.0, phase_deg=30.0, channels=2, on=True)
    await gw._gf_apply("source0", [{"kind": "lowpass", "type": "butterworth", "order": 2, "corner_hz": 5000.0},
                                   {"kind": "response", "points": [[100.0, 0.0]], "taps": 15}])
    blocks = gw.gf["source0"]["blocks"]
    eng.sent.clear()
    r = await rowmsg(action="convert", slot="source0", kind="sine")
    codes = [(c, tg) for c, tg, _, _ in eng.sent]
    check_true("source0 (a playing wave) to Sine: the free tone slot tone2", r["ok"] and r["from"] == "source0" and
               r["slot"] == "tone2", str(r))
    check_true("  the source stopped first (code 41 to source 0)", codes[0] == (L.CMD_SOURCE_OFF, 0), str(codes[:2]))
    check_true("  the filter applied to tone2 (codes 93 to 95 to slot 2), then off in source0 (code 96 to slot 4)",
               (L.CMD_GEN_FILTER_APPLY, 2) in codes and codes.index((L.CMD_GEN_FILTER_APPLY, 2)) <
               codes.index((L.CMD_GEN_FILTER_OFF, 4)), str(codes))
    check_true("  then tone 2 started (code 20 to tone 2), last", codes[-1] == (L.CMD_TONE_SET, 2), str(codes[-1]))
    tset = [a for c, tg, a, _ in eng.sent if c == L.CMD_TONE_SET][-1]
    check("  its frequency carried over (Hz)", tset[0], 440.0, 0)
    check("  its level carried over: peak 10^(-12/20)", tset[1], 10 ** (-12 / 20), 1e-15)
    check("  its phase carried over (rad)", tset[2], 30.0 * 3.141592653589793 / 180.0, 1e-15)
    check("  its outputs carried over (mask)", [i for c, tg, _, i in eng.sent if c == L.CMD_TONE_SET][-1][0], 2, 0)
    check_true("  the filter's blocks moved, source0's gone", gw.gf["tone2"]["blocks"] == blocks and "source0" not in gw.gf)
    check_true("  the row in source0's place (added tone1, tone3, source0 before), source0 hidden now",
               rows() == IN + ["tone0", "tone1", "tone3", "tone2", "fra"], str(rows()))
    eng.sent.clear()
    r = await rowmsg(action="convert", slot="tone2", kind="white")
    codes = [(c, tg) for c, tg, _, _ in eng.sent]
    check_true("tone2 back to white noise: the free source slot source0", r["ok"] and r["slot"] == "source0", str(r))
    check_true("  tone off first (code 21 to tone 2), the filter moved (code 95 to slot 4, code 96 to slot 2)",
               codes[0] == (L.CMD_TONE_OFF, 2) and (L.CMD_GEN_FILTER_APPLY, 4) in codes and
               (L.CMD_GEN_FILTER_OFF, 2) in codes, str(codes))
    sset = [(a, i) for c, tg, a, i in eng.sent if c == L.CMD_SOURCE_SET]
    check_true("  the source started (code 40 to source 0), last", codes[-1] == (L.CMD_SOURCE_SET, 0), str(codes[-1]))
    check("  as white noise, Gaussian (code 3 + 256 x 1)", sset[-1][1][0], L.SOURCE_KINDS["white"] + 256, 0)
    check("  its level carried over: rms of a sine of peak 10^(-12/20)", sset[-1][0][1], 10 ** (-12 / 20) / 2 ** 0.5,
          1e-15)
    check("  its outputs carried over (mask)", sset[-1][1][1], 2, 0)
    check("  its frequency carried over (Hz)", gw.sources[0]["freq"], 440.0, 0)
    check_true("  the filter's blocks moved back", gw.gf.get("source0", {}).get("blocks") == blocks and "tone2" not in gw.gf)
    eng.sent.clear()
    r = await rowmsg(action="convert", slot="source0", kind="sweep")
    check_true("a source to another source kind: no move (the source message changes its kind)",
               r["ok"] and r["slot"] == "source0" and not eng.sent, str(r))
    await rowmsg(action="add")  # tone2 again: every tone slot has a row
    eng.sent.clear()
    r = await rowmsg(action="convert", slot="source0", kind="sine")
    check_true("no free tone slot: Sine refused with the reason, nothing sent, the row stays a source",
               not r["ok"] and "no free tone slot" in r["message"] and not eng.sent and "source0" in rows() and
               gw.sources[0]["message"].startswith("refused"), r["message"])
    r = await rowmsg(action="convert", slot="tone0", kind="white")
    check_true("the tone generator has no choice of kind", not r["ok"], r["message"])
    for _ in range(7):
        await rowmsg(action="add")
    check("every tone and source slot has a row: 2 inputs, tone 1, tones 2 to 4, sources 1 to 6, FRA (rows)",
          len(rows()), 13, 0)
    check_true("  the source slots added are source0 to source5 only",
               sorted(s for s in gw.gen_added if s.startswith("source")) == [f"source{k}" for k in range(6)],
               str(gw.gen_added))
    r = await rowmsg(action="add")
    check_true("then add is refused with the reason", not r["ok"] and r["slot"] is None, r["message"])
    try:
        await gw.handle({"type": "generator_rows", "action": "swap"})
        check_true("an unknown action is not understood (raises for the page's request line)", False)
    except ValueError as e:
        check_true("an unknown action is not understood (raises for the page's request line)", True, str(e))

    print("   the inputs' rows")
    g2 = gateway.Gateway(30.0)
    e2 = StandIn(g2)

    async def rowmsg2(**m):
        await g2.handle({"type": "generator_rows", "_socket": page, **m})
        return [m for s, m in e2.pages if m.get("type") == "generator_rows_reply"][-1]
    s6, s7 = g2.sources[6], g2.sources[7]
    check_true("input 1's slot starts as the pass-through of input 1, filtered, 0 dB, on output 1",
               (s6["kind"], s6["input"], s6["sub"], s6["gain_db"], s6["channels"]) == ("pass", 0, 0, 0.0, 1), str(s6))
    check_true("input 2's slot starts as the pass-through of input 2 on output 2",
               (s7["kind"], s7["input"], s7["channels"]) == ("pass", 1, 2), str(s7))
    check_true("the state names the inputs' slots", g2._gen_state()["inputs"] == ["source6", "source7"])
    for slot in ("source6", "source7"):
        r = await rowmsg2(action="remove", slot=slot)
        check_true(f"remove {slot}: refused, the row stays", not r["ok"] and slot in g2._gen_state()["rows"], r["message"])
        r = await rowmsg2(action="convert", slot=slot, kind="sine")
        check_true(f"convert {slot} to Sine: refused, nothing moved", not r["ok"] and r["slot"] == slot, r["message"])
    added = []
    for _ in range(12):
        r = await rowmsg2(action="add")
        if r["ok"]:
            added.append(r["slot"])
    check_true("Add takes tones 2 to 4 and sources 1 to 6, never an input's slot",
               added == ["tone1", "tone2", "tone3"] + [f"source{k}" for k in range(6)], str(added))
    e2.sent.clear()
    await g2.handle({"type": "source", "slot": 6, "kind": "white", "input": 1, "gain_db": -6.0, "on": True})
    check_true("a source message to input 1's slot keeps its kind and input, takes its gain",
               (s6["kind"], s6["input"], s6["gain_db"]) == ("pass", 0, -6.0), str(s6))
    sset = [i for c, tg, a, i in e2.sent if c == L.CMD_SOURCE_SET and tg == 6]
    check("  sent as kind 11 (pass-through, the filtered ring)", sset[-1][0] if sset else -1, L.SOURCE_KINDS["pass"], 0)
    check("  of input channel 0", sset[-1][2] if sset else -1, 0, 0)


def part9():
    print("9. the poles and zeros for the editor's map")
    fs = 48000.0
    blocks = [{"kind": "highpass", "type": "butterworth", "order": 4, "corner_hz": 20.0},
              {"kind": "notch", "freq_hz": 50.0, "q": 30.0},
              {"kind": "peaking", "freq_hz": 1000.0, "q": 2.0, "gain_db": 6.0},
              {"kind": "lowpass", "type": "bessel_step", "order": 4, "corner_hz": 5000.0},
              {"kind": "response", "points": [[20.0, 0.0], [20000.0, -6.0]], "taps": 255}]
    d = GF.design(blocks, fs)
    r = GF.roots(d)
    z_ref, p_ref, _ = signal.sos2zpk(d["sos"])
    pz = np.array([complex(a, b) for a, b, _ in r["poles"] if _ != 3])
    zz = np.array([complex(a, b) for a, b, _ in r["zeros"]])
    key = lambda c: (round(c.real, 9), round(c.imag, 9))
    worst = max(min(abs(x - y) for y in p_ref) for x in pz)
    check("serial sections' poles against sos2zpk (largest distance in z)", worst, 0.0, 1e-9)
    check("  as many as sos2zpk gives", len(pz), len(p_ref), 0)
    # sos2zpk gives every section two zeros; a first-order section (none here) would add one at z = 0
    worst = max(min(abs(x - y) for y in z_ref) for x in zz)
    check("serial sections' zeros against sos2zpk (largest distance in z)", worst, 0.0, 1e-9)
    check("  as many", len(zz), len(z_ref), 0)
    owners = sorted({b for _, _, b in r["poles"]})
    check_true("each root carries its block (0 to 3; the FIR, block 4, has none listed)", owners == [0, 1, 2, 3],
               str(owners))
    par = [complex(a, b) for a, b, blk in r["poles"] if blk == 3]
    check("the step-invariant Bessel: its 4 poles, from the parallel group's denominators", len(par), 4, 0)
    check_true("  its zeros left out, and said so", r["parallel_zeros"] and not any(b == 3 for _, _, b in r["zeros"]))
    # Its poles are exp(p T) of the analog Bessel's poles p (input_filter.step_invariant_bessel), so s = fs ln z gives
    # p back: the analog poles, of the corner the design chose, have Q 0.5219 and 0.8055 (order 4, norm "mag").
    _, pa, _ = signal.bessel(4, 1.0, btype="lowpass", analog=True, norm="mag", output="zpk")
    qa = sorted({round(abs(x) / (-2 * x.real), 9) for x in pa})
    entry = next(b for b in r["blocks"] if b["block"] == 3)
    qs = sorted(e["q"] for e in entry["poles"])
    check("  Q of its first pole pair against the analog Bessel's", qs[0], qa[0], 1e-9)
    check("  Q of its second pole pair against the analog Bessel's", qs[1], qa[1], 1e-9)
    check("the FIR's zeros counted, not listed (L - 1)", r["fir_zeros"], 254, 0)
    hp = next(b for b in r["blocks"] if b["block"] == 0)
    q_bw = sorted(1.0 / (2.0 * math.sin((2 * k + 1) * math.pi / 8)) for k in range(2))
    check("high-pass: the pole pairs' natural frequency, the corner (largest error, Hz)",
          max(abs(e["f"] - 20.0) for e in hp["poles"]), 0.0, 2e-3)
    check("high-pass: Q of the first pair against the analog Butterworth's 1 / (2 sin(pi/8))",
          sorted(e["q"] for e in hp["poles"])[1], q_bw[1], 2e-3)
    check("high-pass: Q of the second pair against 1 / (2 sin(3 pi/8))", sorted(e["q"] for e in hp["poles"])[0],
          q_bw[0], 2e-3)
    check_true("high-pass: four zeros at 0 Hz, real, counted as one entry",
               len(hp["zeros"]) == 1 and hp["zeros"][0]["n"] == 4 and hp["zeros"][0]["f"] < 1e-6 and
               hp["zeros"][0]["real"], str(hp["zeros"]))
    nt = next(b for b in r["blocks"] if b["block"] == 1)
    check("notch: its poles' Q against the block's (the bilinear transform keeps it to within 1e-3)",
          nt["poles"][0]["q"], 30.0, 1e-3)
    check("notch: its zero on the frequency axis at 50 Hz (Hz)", nt["zeros"][0]["f"], 50.0, 1e-9)
    check_true("notch: the zero has no Q (on the axis)", nt["zeros"][0]["q"] is None)
    pk = next(b for b in r["blocks"] if b["block"] == 2)
    A = 10 ** (6.0 / 40)
    # the bilinear transform warps a section at 1 kHz by about (pi f0 / fs)^2 = 0.4 %, so its Q is within 0.6 % of Q A
    check("peaking +6 dB: its poles' Q, Q A with A = 10^(G/40) (plan, Eq. 98's Q_p)", pk["poles"][0]["q"], 2.0 * A,
          6e-3 * 2.0 * A)
    try:
        json.dumps(r, allow_nan=False)
        finite = True
    except ValueError:
        finite = False
    check_true("the roots go into JSON without NaN or infinity", finite)


def main():
    warnings.simplefilter("ignore")
    part1()
    part2()
    part3()
    part4()
    part5()
    part6()
    part9()
    asyncio.run(gateway_checks())
    asyncio.run(rows_checks())
    print(f"{sum(RESULTS)} of {len(RESULTS)} checks pass")
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
