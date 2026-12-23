"""Plan Section 146: whether the curve fit, given a band around one resonance, finds that resonance. A made-up response
(not a measurement) with two resonances, 300 Hz with Q 8 and 2.4 kHz with Q 6, a high-pass corner at 20 Hz and a
low-pass corner at 20 kHz, sampled at 48 points per octave from 10 Hz to 20 kHz (so that each half-power band holds at
least 8 points, the dialog's warning limit) with complex noise 60 dB below each point (SNR 60 dB), is fitted by the
gateway's own fitter (pzfit_check --reply) over two bands: 200 to 450 Hz around the first resonance and 1.5 to 3.8 kHz
around the second, with the dialog's defaults (Max Order to 20 and 20, the test of Eq. 456 with k = 3, the weights from
the SNR with the floor 0.003, stable poles) and the delay fitted, then with the delay off; and the same response with a
delay of 1 ms, as a measurement not aligned in time carries one, with the delay fitted, off, and entered as 1 ms. For
each fit it prints the outcome, the orders, chi-square per degree of freedom, the pole pair nearest the resonance with
its natural frequency and Q, the other roots, the delay, and the largest deviation of the fit from the points inside the
band and outside it. The record goes to research_records/fit_band/band_fits.txt.

Run:  python fit_band_trial.py PZFIT_CHECK
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
FW = HERE.parents[1]
RECORD = FW / "research_records" / "fit_band" / "band_fits.txt"

# the dialog's defaults (frontend/web/fra_fit.js, DEFAULTS; framework_plan.md, Section 118.5)
DEFAULTS = dict(mode="max", poles=20, zeros=20, test="chi2", k=3, s0=2, weights="snr", floor=0.003,
                delay_mode="fitted", delay=0, stable=True, cancel=False, fixed_poles=[], fixed_zeros=[])
TRUE = [("A", 300.0, 8.0), ("B", 2400.0, 6.0)]
BANDS = {"A": (200.0, 450.0), "B": (1500.0, 3800.0)}
SNR_DB = 60.0


def made_up(seed=146, delay=0.0):
    """The made-up response at 48 points per octave from 10 Hz to 20 kHz, with complex noise SNR_DB below each point
    and a pure delay of `delay` seconds."""
    n = int(np.floor(48 * np.log2(20000 / 10))) + 1
    f = 10.0 * 2.0 ** (np.arange(n) / 48)
    s = 1j * f  # s in hertz, as the fitter's tables are
    h = s / (s + 20.0) / (1 + s / 20000.0)
    for _, f0, q in TRUE:
        h = h * f0 ** 2 / (s ** 2 + s * f0 / q + f0 ** 2)
    h = h * np.exp(-2j * np.pi * f * delay)
    rng = np.random.default_rng(seed)
    sigma = np.abs(h) * 10 ** (-SNR_DB / 20) / np.sqrt(2)
    h = h + sigma * (rng.standard_normal(n) + 1j * rng.standard_normal(n))
    return f, h, np.full(n, SNR_DB)


def fit(exe, f, h, snr, band, delay_mode, delay=0.0):
    settings = dict(DEFAULTS, f_lo=band[0], f_hi=band[1], delay_mode=delay_mode, delay=delay)
    q = {"type": "fra", "action": "fit", "id": 1, "f": list(f), "re": list(h.real), "im": list(h.imag),
         "snr_db": list(snr), "settings": settings}
    with tempfile.TemporaryDirectory() as d:
        a, b = Path(d) / "q.json", Path(d) / "a.json"
        a.write_text(json.dumps(q), encoding="utf-8")
        subprocess.run([exe, "--reply", str(a), str(b)], check=True, capture_output=True)
        return json.loads(b.read_text(encoding="utf-8"))


def natural(root):
    """A root a + bj in hertz: its natural frequency sqrt(a^2 + b^2) and Q = f0 / (2 |a|) (None for a real root)."""
    a, b = root
    f0 = float(np.hypot(a, b))
    return f0, (f0 / (2 * abs(a)) if b and a else None)


def describe(rep, f, h, band, f_true, q_true):
    if not rep.get("ok"):
        return [f"  refused: {rep.get('error')}"]
    hm = np.asarray(rep["synth"]["re"], dtype=float) + 1j * np.asarray(rep["synth"]["im"], dtype=float)
    dev_db = np.abs(20 * np.log10(np.abs(hm / h)))
    inside = (f >= band[0]) & (f <= band[1])
    pairs = [r for r in rep["poles"] if r[1]]
    best = min(pairs, key=lambda r: abs(natural(r)[0] - f_true)) if pairs else None
    count = lambda roots: sum(2 if y else 1 for _, y in roots)
    lines = [f"  outcome {rep.get('why')}, {count(rep['poles'])} poles and {count(rep['zeros'])} zeros, "
             f"chi2/nu {rep.get('chi2_nu'):.3f}, delay {1e3 * rep.get('delay', 0):.4f} ms, {rep.get('points')} points"]
    if best:
        f0, q = natural(best)
        lines.append(f"  the pair nearest the resonance: {best[0]:.3f} +- {best[1]:.3f}j Hz, f0 {f0:.2f} Hz "
                     f"({100 * (f0 / f_true - 1):+.3f} %), Q {q:.3f} ({100 * (q / q_true - 1):+.2f} %)")
    else:
        lines.append("  no complex pole pair")
    others = [r for r in rep["poles"] if r is not best] + [None] + rep["zeros"]
    text = []
    for r in others:
        if r is None:
            text.append("| zeros:")
            continue
        f0, q = natural(r)
        text.append(f"{r[0]:.4g}{'+-%.4gj' % r[1] if r[1] else ''} ({f0:.4g} Hz{', Q %.3g' % q if q else ''})")
    lines.append("  other poles: " + " ".join(text))
    lines.append(f"  largest deviation in the band {dev_db[inside].max():.4f} dB; outside it, below the band "
                 f"{dev_db[f < band[0]].max():.2f} dB, above {dev_db[f > band[1]].max():.2f} dB")
    return lines


def main():
    exe = sys.argv[1]
    f, h, snr = made_up()
    f, hd, _ = made_up(delay=1e-3)
    out = [f"Made-up response: {len(f)} points from {f[0]:g} to {f[-1]:.1f} Hz at 48 per octave, SNR {SNR_DB:g} dB; "
           f"resonances " + ", ".join(f"{n} {f0:g} Hz Q {q:g}" for n, f0, q in TRUE) + "; corners 20 Hz and 20 kHz"]
    for name, f_true, q_true in TRUE:
        band = BANDS[name]
        n_half = int(np.sum((f >= f_true - f_true / (2 * q_true)) & (f <= f_true + f_true / (2 * q_true))))
        n_band = int(np.sum((f >= band[0]) & (f <= band[1])))
        for mode in ("fitted", "none"):
            out.append(f"Resonance {name} ({f_true:g} Hz, Q {q_true:g}; {n_half} points in its half-power band), band "
                       f"{band[0]:g} to {band[1]:g} Hz ({n_band} points), delay {mode}:")
            out += describe(fit(exe, f, h, snr, band, mode), f, h, band, f_true, q_true)
    for name, f_true, q_true in TRUE:
        band = BANDS[name]
        for mode, entered in (("fitted", 0.0), ("none", 0.0), ("entered", 1.0)):
            out.append(f"Resonance {name} with a delay of 1 ms, band {band[0]:g} to {band[1]:g} Hz, delay {mode}"
                       + (f" ({entered:g} ms)" if mode == "entered" else "") + ":")
            # the gateway takes the delay in seconds; the dialog's field is in ms and sends it times 1e-3
            out += describe(fit(exe, f, hd, snr, band, mode, entered * 1e-3), f, hd, band, f_true, q_true)
    text = "\n".join(out) + "\n"
    print(text)
    RECORD.parent.mkdir(parents=True, exist_ok=True)
    RECORD.write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
