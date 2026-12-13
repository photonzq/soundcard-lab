"""Check runner: the FFT demo's averaged spectrum against scipy.signal.welch on the same frames.

The demo, run with --out DIR --raw, writes the frames it analysed (frames.f32, interleaved float32), the continuous
pieces they form (summary.json, raw_pieces) and its spectrum (spectrum.csv). Welch's method restarts its segments at
every piece, so the reference computes scipy.signal.welch for each piece with the same window, segment length,
overlap and detrending, and averages the pieces weighted by their number of segments. Each check prints value,
reference, error and tolerance.

Run:  python welch_reference_check.py DIR
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy import signal

sys.stdout.reconfigure(encoding="utf-8")
# The 7-term Blackman-Harris window (Albrecht 2001) as SciPy's general cosine window, periodic.
BH7 = [0.27105140069342, 0.43329793923448, 0.21812299954311, 0.06592544638803, 0.01081174209837,
       0.00077658482522, 0.00001388721735]
WINDOWS = {"hann": "hann", "flattop": "flattop", "blackman-harris": "blackmanharris", "rectangular": "boxcar",
           "blackman-harris-7": ("general_cosine", BH7)}
failures = 0


def check(name, value, ref, tol):
    global failures
    err = abs(value - ref)
    ok = err <= tol
    failures += 0 if ok else 1
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.6g}, reference {ref:.6g}, error {err:.3g}, "
          f"tolerance {tol:.3g}")


def main(folder):
    d = Path(folder)
    s = json.loads((d / "summary.json").read_text(encoding="utf-8"))
    ch, fs, nfft, hop = s["channels"], s["sample_rate"], s["nfft"], s["hop"]
    frames = np.fromfile(d / "frames.f32", dtype=np.float32).reshape(-1, ch).astype(np.float64)
    table = np.loadtxt(d / "spectrum.csv", delimiter=",", skiprows=1)
    engine_psd = table[:, 1:1 + ch]
    print(f"{folder}: {frames.shape[0]} frames in {len(s['raw_pieces'])} pieces, nfft {nfft}, hop {hop}, "
          f"window {s['window']}")

    cross = s.get("cross", [-1, -1])
    has_cross = cross[0] >= 0
    xacc = np.zeros(nfft // 2 + 1, dtype=complex)
    acc = np.zeros((nfft // 2 + 1, ch))
    segments = 0
    start = 0
    for piece in s["raw_pieces"]:
        n = piece["frames"]
        x = frames[start:start + n]
        start += n
        if n < nfft:
            continue
        k = (n - nfft) // hop + 1
        _, p = signal.welch(x, fs=fs, window=WINDOWS[s["window"]], nperseg=nfft, noverlap=nfft - hop,
                            detrend="constant", scaling="density", average="mean", axis=0)
        acc += p * k
        if has_cross:  # scipy.signal.csd: conj(X_a) X_b, one-sided, scaling 1 / (sum w)^2
            _, pxy = signal.csd(x[:, cross[0]], x[:, cross[1]], fs=fs, window=WINDOWS[s["window"]], nperseg=nfft,
                                noverlap=nfft - hop, detrend="constant", scaling="spectrum", average="mean")
            xacc += pxy * k
        segments += k
    check("frames in the pieces equal frames saved", start, frames.shape[0], 0)
    check("segments", segments, s["segments"], 0)
    ref = acc / max(segments, 1)
    for c in range(ch):
        peak = ref[:, c].max()
        worst = np.abs(engine_psd[:, c] - ref[:, c]).max() / peak
        check(f"channel {c}: largest difference relative to the spectrum's maximum", worst, 0, 1e-5)
        band = ref[:, c] > peak * 1e-9
        rel = np.median(np.abs(engine_psd[band, c] / ref[band, c] - 1))
        check(f"channel {c}: median relative difference over bins above 1e-9 of the maximum", rel, 0, 1e-4)
    if has_cross:
        eng = table[:, 1 + 2 * ch] + 1j * table[:, 2 + 2 * ch]
        xref = xacc / max(segments, 1)
        worst = np.abs(eng - xref).max() / np.abs(xref).max()
        check(f"cross-spectrum of channels {cross[0]} and {cross[1]}: largest difference from scipy.signal.csd "
              "relative to its maximum", worst, 0, 1e-5)
    print("all checks passed" if failures == 0 else "SOME CHECKS FAILED")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
