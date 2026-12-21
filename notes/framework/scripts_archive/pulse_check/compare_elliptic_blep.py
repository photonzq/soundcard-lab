"""Plan Section 126.9: the engine's band-limited steps against Signalsmith Audio's elliptic BLEP
(https://github.com/Signalsmith-Audio/elliptic-blep, MIT licence). The elliptic BLEP's filter is taken from its design
script (design/design.py: filter_order = 11, filter_ripple_db = 0.1, filter_stop_db = 97.5, lowpass_freq = 20000,
scipy.signal.ellip(..., analog=True)); its header (elliptic-blep.h) multiplies the poles by 2 pi / srate, reading them
as hertz, so the filter in rad/s is the same elliptic design with its edge at 2 pi 20000, which is what is built here.
The highpass of its direct mode (3rd-order Butterworth at 20 Hz) is not part of the residue mode and is left out. The
engine's kernel is pulse_noncommensurate.py's (generator.cpp: windowed sinc, cutoff 0.45 fs, Kaiser beta 14.5, 48
frames a side), its response G(nu) at nu = f / fs.

Prints: the elliptic filter's passband ripple to 20 kHz, its attenuation at 22.05, 24, 24.1 and 28 kHz and where it
first reaches 97.5 dB; its group delay across the passband, in samples at 44.1 kHz; the engine's kernel's response at
17.7, 19.3, 20 and 22.05 kHz at 44.1 and 48 kHz; for a 50 % square at 997 Hz, the largest folded line inside 0 to
20 kHz and inside 20 kHz to fs/2, for both, at 44.1 and 48 kHz (each harmonic's amplitude 1/k of the fundamental times
the filter's magnitude at its frequency, folded to |k f0 - m fs|); and the error of the elliptic BLEP's fractional-
delay table (partialStepCount = 127, linear interpolation of exp(p t)) for its fastest pole. With --json <path> it
writes the responses for fig_compare_elliptic_blep.py.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import scipy.signal as ss

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pulse_noncommensurate as pn  # noqa: E402  (kernel_response)

ORDER, RIPPLE, STOP, EDGE = 11, 0.1, 97.5, 20000.0    # design/design.py
z, p, k = ss.ellip(ORDER, RIPPLE, STOP, 2 * np.pi * EDGE, analog=True, output="zpk")


def ellip_h(f):
    _, h = ss.freqs_zpk(z, p, k, worN=2 * np.pi * np.asarray(f, float))
    return h


def ours_g(f, fs):
    return np.abs(pn.kernel_response(np.asarray(f, float) / fs))


def folded_lines(mag, fs, f0=997.0, kmax=4001):
    """Largest folded line (re the fundamental) inside 0-20 kHz and inside 20 kHz to fs/2, for a 50 % square."""
    ks = np.arange(1, kmax, 2)
    fk = ks * f0
    over = fk > fs / 2
    ks, fk = ks[over], fk[over]
    level = (1.0 / ks) * mag(fk) / mag(np.array([f0]))[0]
    folded = np.abs(fk - np.round(fk / fs) * fs)
    audio = folded < 20000.0
    top = ~audio
    best = lambda m: (20 * math.log10(level[m].max()), float(folded[m][np.argmax(level[m])])) if np.any(m) else (None, None)
    return best(audio), best(top)


def main():
    out = {}
    f = np.linspace(1, 60000, 60000)
    he = np.abs(ellip_h(f))
    db = 20 * np.log10(he)
    pb = db[f <= EDGE]
    stop_edge = float(f[np.argmax((db <= -STOP) & (f > EDGE))])
    print(f"elliptic BLEP filter: passband 0 to 20 kHz between {pb.min():+.3f} and {pb.max():+.3f} dB; "
          f"first at -{STOP} dB at {stop_edge:.0f} Hz")
    for fx in (22050.0, 24000.0, 24100.0, 28000.0):
        print(f"  attenuation at {fx:7.0f} Hz: {20 * math.log10(abs(ellip_h([fx])[0])):7.1f} dB")
    w = 2 * np.pi * f
    ph = np.unwrap(np.angle(ellip_h(f)))
    gd = -np.gradient(ph, w)                    # seconds
    gd_s = gd * 44100.0
    sel = f <= EDGE
    print(f"  group delay at 44.1 kHz: {gd_s[f <= 1000].mean():.2f} samples at low frequencies, "
          f"{gd_s[(f > 9900) & (f < 10100)].mean():.2f} at 10 kHz, largest {gd_s[sel].max():.1f} in the passband "
          f"(at {f[sel][np.argmax(gd_s[sel])]:.0f} Hz)")
    out["ellip"] = {"f": f[::50].tolist(), "db": db[::50].tolist(), "gd_samples_44k1": gd_s[::50].tolist(),
                    "stop_edge": stop_edge}
    for fs in (44100.0, 48000.0):
        g = ours_g([17700.0, 19300.0, 20000.0, fs / 2], fs)
        print(f"engine kernel at {fs / 1000:g} kHz: " + ", ".join(
            f"{fx / 1000:.2f} kHz {20 * math.log10(max(gx, 1e-30)):+.4f} dB" for fx, gx in
            zip((17700.0, 19300.0, 20000.0, fs / 2), g)))
    for fs in (44100.0, 48000.0):
        (oa, oaf), (ot, otf) = folded_lines(lambda x: ours_g(x, fs), fs)
        (ea, eaf), (et, etf) = folded_lines(lambda x: np.abs(ellip_h(x)), fs)
        print(f"50 % square at 997 Hz, fs = {fs / 1000:g} kHz, largest folded line re the fundamental:")
        print(f"  engine   : in 0-20 kHz {oa:7.1f} dB at {oaf:7.0f} Hz; 20 kHz to fs/2 "
              + (f"{ot:7.1f} dB at {otf:7.0f} Hz" if ot is not None else "none"))
        print(f"  elliptic : in 0-20 kHz {ea:7.1f} dB at {eaf:7.0f} Hz; 20 kHz to fs/2 "
              + (f"{et:7.1f} dB at {etf:7.0f} Hz" if et is not None else "none"))
        out[f"fold_{int(fs)}"] = {"engine": [oa, oaf, ot, otf], "elliptic": [ea, eaf, et, etf]}
    fo = np.linspace(1, 24000, 2400)
    out["engine_g_48k"] = {"f": fo.tolist(), "db": (20 * np.log10(np.maximum(ours_g(fo, 48000.0), 1e-30))).tolist()}
    fo44 = np.linspace(1, 22050, 2205)
    out["engine_g_44k1"] = {"f": fo44.tolist(),
                            "db": (20 * np.log10(np.maximum(ours_g(fo44, 44100.0), 1e-30))).tolist()}
    pmax = p[np.argmax(np.abs(p.imag))] / 44100.0      # the fastest pole, per sample (rad/s / fs)
    h = 1.0 / 127
    lerp = h * h / 8 * abs(pmax) ** 2
    print(f"fractional-delay table: fastest pole {abs(pmax):.3f} rad a sample at 44.1 kHz; linear interpolation over "
          f"1/127 errs by up to h^2/8 |p|^2 = {lerp:.2e} of the exponential, {20 * math.log10(lerp):.1f} dB")
    out["lerp"] = {"pole_rad_per_sample": float(abs(pmax)), "err": lerp}
    if len(sys.argv) > 2 and sys.argv[1] == "--json":
        Path(sys.argv[2]).write_text(json.dumps(out), encoding="utf-8")
        print("numbers written to", sys.argv[2])


if __name__ == "__main__":
    main()
