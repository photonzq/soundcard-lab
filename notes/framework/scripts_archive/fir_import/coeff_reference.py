"""Reference data for the imported coefficients (plan Section 64; interfaces.md, Section 32): designs made with SciPy
as another tool would make them, and what the gateway should make of them, written to
gateway/checks/data/coeff_import.json for gateway/checks/coeff_import_check.cpp.

  generator     blocks of kind "coefficients" (alone and with other coefficient blocks): the sections the gateway
                should load (rows divided by a0, the gain folded into the first; zeros and poles paired as
                scipy.signal.zpk2sos pairs them), the taps, whether the FIR is linear phase, its delay, the summary and
                the response at 23 frequencies (sosfreqz times freqz); and refusals with their exact text.
  input_filter  settings with an imported part: problems, summary, sections, the imported taps, the response, the
                settling frames (the slowest pole's decay by 80 dB plus the FIR's length) and the output of
                filter_signal (sosfilt, then the FIR, from rest) for 1000 frames of white noise (x, given once).

Run from the repository's root with the Anaconda interpreter; it overwrites the data file. Reference data are
maintained: run it again when the behaviour changes on purpose.
"""
import json
from pathlib import Path

import numpy as np
from scipy import signal

FS = 48000.0
F = [float(v) for v in np.round(np.geomspace(20.0, 21000.0, 23), 6)]
rng = np.random.default_rng(62)


def cpx(h):
    return [[float(v.real), float(v.imag)] for v in h]


def rows(s):
    return [[float(x) for x in r] for r in np.atleast_2d(s)]


def roots(r):
    return [[float(v.real), float(v.imag)] for v in r]


def sos_resp(sos):
    return signal.sosfreqz(sos, worN=F, fs=FS)[1]


def fir_resp(h):
    return signal.freqz(h, [1.0], worN=F, fs=FS)[1]


def settle_frames(sos, fir_len):
    p = 0.0
    for r in np.atleast_2d(sos):
        if r[5] != 0:
            p = max(p, float(np.max(np.abs(np.roots([1.0, r[4], r[5]])))))
        else:
            p = max(p, abs(r[4]))
    frames = (80.0 / 20.0) * np.log(10.0) / -np.log(p) if 0.0 < p < 1.0 else 0.0
    return int(np.ceil(frames + fir_len))


# ---- the designs another tool would hand over -------------------------------------------------------------------------

ELLIP_SOS = signal.ellip(12, 0.5, 70, 6000, fs=FS, output="sos")                      # 6 sections
CHEB_Z, CHEB_P, CHEB_K = signal.cheby1(5, 1, [500, 5000], btype="band", fs=FS, output="zpk")  # 10 zeros, 10 poles
EL5_Z, EL5_P, EL5_K = signal.ellip(5, 0.5, 60, 3000, fs=FS, output="zpk")              # odd order: 5 and 5
MINPHASE = signal.minimum_phase(signal.firwin(127, 4000, fs=FS), method="homomorphic")  # 64 taps, not linear phase
EVEN_FIR = signal.firwin(64, 3000, fs=FS)                                             # symmetric, even length
HILBERT = signal.remez(31, [1000, 23000], [1], type="hilbert", fs=FS)                  # antisymmetric
assert len(MINPHASE) == 64 and np.max(np.abs(MINPHASE - MINPHASE[::-1])) > 1e-3
assert np.max(np.abs(EVEN_FIR - EVEN_FIR[::-1])) <= 1e-12 * np.max(np.abs(EVEN_FIR))
assert np.max(np.abs(HILBERT + HILBERT[::-1])) <= 1e-9 * np.max(np.abs(HILBERT)), "remez's Hilbert FIR"


def block(form, **kw):
    b = {"kind": "coefficients", "form": form, "fs_hz": FS}
    b.update(kw)
    return b


gen = []

# sections with one row scaled by 2 (a0 = 2) and a gain of 0.5
given = ELLIP_SOS.copy()
given[2] *= 2.0
expect = ELLIP_SOS.copy()
expect[0, :3] *= 0.5
gen.append(dict(name="SOS: elliptic low-pass, 6 sections, one with a0 = 2, gain 0.5", fs=FS,
                blocks=[block("sos", gain=0.5, label="ellip.csv", sos=rows(given))],
                ok=True, sections=6, length=0, linear_phase=True, delay_ms=0.0,
                summary="coefficients, 6 second-order sections (ellip.csv)",
                sos=rows(expect), taps=[], response=cpx(0.5 * sos_resp(ELLIP_SOS))))

# zeros and poles in a shuffled order
zs, ps = CHEB_Z[rng.permutation(len(CHEB_Z))], CHEB_P[rng.permutation(len(CHEB_P))]
expect = signal.zpk2sos(CHEB_Z, CHEB_P, CHEB_K)
gen.append(dict(name="ZPK: Chebyshev type I band-pass, 10 zeros and 10 poles in a shuffled order", fs=FS,
                blocks=[block("zpk", gain=float(CHEB_K), zeros=roots(zs), poles=roots(ps))],
                ok=True, sections=len(expect), length=0, linear_phase=True, delay_ms=0.0,
                summary="coefficients, 10 zeros and 10 poles",
                sos=rows(expect), taps=[], response=cpx(sos_resp(expect))))

expect = signal.zpk2sos(EL5_Z, EL5_P, EL5_K)
gen.append(dict(name="ZPK: elliptic low-pass of odd order 5", fs=FS,
                blocks=[block("zpk", gain=float(EL5_K), zeros=roots(EL5_Z), poles=roots(EL5_P))],
                ok=True, sections=len(expect), length=0, linear_phase=True, delay_ms=0.0,
                summary="coefficients, 5 zeros and 5 poles",
                sos=rows(expect), taps=[], response=cpx(sos_resp(expect))))

gen.append(dict(name="FIR: minimum-phase low-pass, 64 taps (not linear phase)", fs=FS,
                blocks=[block("fir", fir=[float(v) for v in MINPHASE])],
                ok=True, sections=0, length=64, linear_phase=False, delay_ms=None,
                summary="coefficients, FIR, 64 taps, not linear phase",
                sos=[], taps=[float(v) for v in MINPHASE], response=cpx(fir_resp(MINPHASE))))

gen.append(dict(name="FIR: symmetric low-pass of even length 64", fs=FS,
                blocks=[block("fir", fir=[float(v) for v in EVEN_FIR])],
                ok=True, sections=0, length=64, linear_phase=True, delay_ms=1000.0 * 63 / (2 * FS),
                summary="coefficients, FIR, 64 taps",
                sos=[], taps=[float(v) for v in EVEN_FIR], response=cpx(fir_resp(EVEN_FIR))))

gen.append(dict(name="FIR: antisymmetric Hilbert transformer, 31 taps", fs=FS,
                blocks=[block("fir", fir=[float(v) for v in HILBERT])],
                ok=True, sections=0, length=31, linear_phase=True, delay_ms=1000.0 * 30 / (2 * FS),
                summary="coefficients, FIR, 31 taps",
                sos=[], taps=[float(v) for v in HILBERT], response=cpx(fir_resp(HILBERT))))

taps = np.convolve(2.0 * MINPHASE, EVEN_FIR)
gen.append(dict(name="three blocks: the elliptic sections, the minimum-phase FIR with gain 2, the even FIR", fs=FS,
                blocks=[block("sos", sos=rows(ELLIP_SOS)), block("fir", gain=2.0, fir=[float(v) for v in MINPHASE]),
                        block("fir", fir=[float(v) for v in EVEN_FIR])],
                ok=True, sections=6, length=len(taps), linear_phase=False, delay_ms=None,
                summary="coefficients, 6 second-order sections; coefficients, FIR, 64 taps, not linear phase; "
                        "coefficients, FIR, 64 taps",
                sos=rows(ELLIP_SOS), taps=[float(v) for v in taps],
                response=cpx(sos_resp(ELLIP_SOS) * fir_resp(taps))))

B1 = "block 1 (coefficients): "
refusals = [
    ("designed at another rate", [dict(block("fir", fir=[1.0]), fs_hz=44100.0)],
     B1 + "designed for 44100 Hz, but the stream runs at 48000 Hz; design it again at that rate"),
    ("a section with a0 = 0", [block("sos", sos=[[1, 0, 0, 0, 0.5, 0]])], B1 + "section 1 has a0 = 0"),
    ("a complex zero without its conjugate", [block("zpk", zeros=[[0.5, 0.5]], poles=[])],
     B1 + "the zero 0.5+0.5j has no conjugate; complex zeros come in pairs"),
    ("a pole outside the unit circle", [block("zpk", zeros=[], poles=[[1.01, 0]])],
     B1 + "the pole 1.01+0j lies on or outside the unit circle (|p| = 1.01), so the filter would not be stable"),
    ("a section with a pole outside the unit circle", [block("sos", sos=[[1, 0, 0, 1, -2.1, 1.1]])],
     B1 + "a pole lies on or outside the unit circle (|p| = 1.1), so the filter would not be stable"),
    ("4096 taps", [block("fir", fir=[0.0] * 4096)], B1 + "more than 4095 taps"),
    ("49 sections", [block("sos", sos=[[1, 0, 0, 1, 0, 0]] * 49)], B1 + "more than 48 sections"),
    ("an unknown form", [block("ba", b=[1], a=[1])], B1 + "the form must be sos, zpk or fir"),
    ("no design rate", [{"kind": "coefficients", "form": "fir", "fir": [1.0]}], B1 + "no design rate is given"),
    ("two FIR blocks of 3000 taps", [block("fir", fir=[0.001] * 3000), block("fir", fir=[0.001] * 3000)],
     "block 2 (coefficients): the FIR blocks together would need 5999 taps, more than 4095"),
]
for name, blocks, problem in refusals:
    gen.append(dict(name="refused: " + name, fs=FS, blocks=blocks, ok=False, problem=problem))

# ---- the input filter's imported part -----------------------------------------------------------------------------------

x = rng.standard_normal(1000)
inp = []


def imported(form, **kw):
    d = {"on": True, "form": form, "fs_hz": FS}
    d.update(kw)
    return d


EL4 = signal.ellip(8, 0.5, 60, 8000, fs=FS, output="sos")  # 4 sections
inp.append(dict(name="imported sections alone: elliptic low-pass, 4 sections", fs=FS,
                cfg={"imported": imported("sos", sos=rows(EL4))},
                problems=[], summary="imported 4 second-order sections",
                sos=rows(EL4), taps=[], response=cpx(sos_resp(EL4)), settle_frames=settle_frames(EL4, 0),
                y=[float(v) for v in signal.sosfilt(EL4, x)]))

HP2 = signal.butter(2, 100, btype="high", fs=FS, output="sos")
t = 0.8 * MINPHASE
inp.append(dict(name="Butterworth high-pass at 100 Hz with an imported minimum-phase FIR, gain 0.8", fs=FS,
                cfg={"highpass": {"on": True, "type": "butterworth", "order": 2, "corner_hz": 100.0},
                     "imported": imported("fir", gain=0.8, fir=[float(v) for v in MINPHASE])},
                problems=[], summary="high-pass 100 Hz (Butterworth, order 2); imported FIR, 64 taps, not linear phase",
                sos=rows(HP2), taps=[float(v) for v in t], response=cpx(sos_resp(HP2) * fir_resp(t)),
                settle_frames=settle_frames(HP2, len(t)),
                y=[float(v) for v in np.convolve(signal.sosfilt(HP2, x), t)[:len(x)]]))

expect = signal.zpk2sos(EL5_Z, EL5_P, EL5_K)
inp.append(dict(name="imported zeros and poles alone: elliptic low-pass of order 5", fs=FS,
                cfg={"imported": imported("zpk", gain=float(EL5_K), zeros=roots(EL5_Z), poles=roots(EL5_P))},
                problems=[], summary="imported 5 zeros and 5 poles",
                sos=rows(expect), taps=[], response=cpx(sos_resp(expect)), settle_frames=settle_frames(expect, 0),
                y=[float(v) for v in signal.sosfilt(expect, x)]))

# the Gaussian's width is the gateway's own (its root finding): the check convolves the taps itself
inp.append(dict(name="Gaussian low-pass at 5 kHz with the imported even FIR (convolved)", fs=FS,
                cfg={"lowpass": {"on": True, "type": "gaussian", "order": 4, "corner_hz": 5000.0},
                     "imported": imported("fir", fir=[float(v) for v in EVEN_FIR])},
                problems=[], summary="low-pass 5 kHz (Gaussian FIR); imported FIR, 64 taps",
                taps=[float(v) for v in EVEN_FIR], gaussian=True))

irefusals = [
    ("300 taps", {"imported": imported("fir", fir=[0.001] * 300)}, "the imported filter: 300 taps, more than 255"),
    ("designed at another rate", {"imported": dict(imported("fir", fir=[1.0]), fs_hz=44100.0)},
     "the imported filter: designed for 44100 Hz, but the stream runs at 48000 Hz; design it again at that rate"),
    ("17 sections", {"imported": imported("sos", sos=[[1, 0, 0, 1, 0, 0]] * 17)},
     "the imported filter: 17 sections, more than 16"),
    ("a tap that is not a number", {"imported": imported("fir", fir=[1.0, "x"])},
     "the imported filter: tap 2 is not a number"),
    ("12 imported sections with a high-pass of order 8 and a low-pass of order 2 make 17", {
        "highpass": {"on": True, "type": "butterworth", "order": 8, "corner_hz": 20.0},
        "lowpass": {"on": True, "type": "butterworth", "order": 2, "corner_hz": 20000.0},
        "imported": imported("sos", sos=[[1, 0, 0, 1, 0, 0]] * 12)}, "more sections than the engine holds"),
]
for name, cfg, problem in irefusals:
    inp.append(dict(name="refused: " + name, fs=FS, cfg=cfg, problem=problem))
inp.append(dict(name="refused: the Gaussian low-pass and 250 imported taps", fs=FS,
                cfg={"lowpass": {"on": True, "type": "gaussian", "order": 4, "corner_hz": 5000.0},
                     "imported": imported("fir", fir=[0.004] * 250)},
                problem_prefix="the Gaussian low-pass and the imported taps together need "))

out = {"fs": FS, "freqs": F, "x": [float(v) for v in x], "generator": gen, "input_filter": inp}
path = Path("gateway/checks/data/coeff_import.json")
path.write_text(json.dumps(out) + "\n", encoding="utf-8")
print("wrote", path, len(gen), "generator cases,", len(inp), "input filter cases")
