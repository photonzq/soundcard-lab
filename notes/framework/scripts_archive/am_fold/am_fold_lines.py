"""Plan Section 129: the lines of am_fold_probe.cpp's output. Each file holds one second at 48 kHz of a 997 Hz
band-limited square amplitude-modulated 100 % by a sine of f_m (whole periods of every line, so the FFT's 1 Hz bins hold
them exactly). The lines a band-limited product would have, k 997 and |k 997 +- f_m| below fs/2 for odd k, are its own;
every other bin above the floor is a line folded back. Prints, for each f_m, the largest folded line re the fundamental
and its frequency, and the largest below 20 kHz, beside the prediction (1/k) G(k f0 / fs) (m / 2) of
pulse_check/other_waveforms.py's rule, G the engine's edge kernel's response. Argument: the folder of the .f32 files;
a second argument `harmonic` reads the probe's files of the fixed path, am_<f_m>_harmonic.f32, and prints, instead of
the prediction, the highest harmonic of 997 Hz kept above -140 dB, which the fix keeps below 0.45 fs - f_m.
"""
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pulse_check"))
import pulse_noncommensurate as pn  # noqa: E402  (kernel_response)

FS, F0 = 48000, 997


def own_lines(fm):
    own = set()
    for k in range(1, 200, 2):
        f = k * F0
        if f < FS / 2:
            own.add(f)
        if fm > 0:
            for g in (f + fm, abs(f - fm)):
                if g < FS / 2:
                    own.add(g)
    return own


def predicted(fm):
    ks = np.arange(1, 200, 2)
    G = np.abs(pn.kernel_response(ks * F0 / FS))
    over = ks * F0 + fm > FS / 2
    lev = (1.0 / ks) * G * 0.5
    if not np.any(over & (lev > 0)):
        return None, None
    i = int(np.argmax(np.where(over, lev, 0.0)))
    return 20 * math.log10(lev[i]), FS - (ks[i] * F0 + fm)


def main():
    folder = Path(sys.argv[1])
    fixed = len(sys.argv) > 2 and sys.argv[2] == "harmonic"
    for fm in (0, 1000, 3001, 5003, 10007):
        name = f"am_{fm}_harmonic.f32" if fixed and fm > 0 else f"am_{fm}.f32"
        x = np.fromfile(folder / name, dtype=np.float32).astype(np.float64)
        amp = 2 * np.abs(np.fft.rfft(x)) / len(x)
        fund = amp[F0]
        own = own_lines(fm)
        mask = np.ones(len(amp), bool)
        for f in own:
            mask[f] = False
        mask[0] = False
        i = int(np.argmax(np.where(mask, amp, 0.0)))
        pd, pf = predicted(fm) if fm > 0 and not fixed else (None, None)
        pred = f"; predicted {pd:.1f} dB at {pf:.0f} Hz" if pd is not None else ""
        if fixed:
            kept = [k for k in range(1, 200, 2) if k * F0 < FS / 2 and amp[k * F0] > 1e-7 * fund]
            pred = f"; highest harmonic kept {max(kept)} ({max(kept) * F0} Hz; 0.45 fs - f_m = {0.45 * FS - fm:.0f} Hz)"
        band = mask.copy()
        band[20000:] = False
        j = int(np.argmax(np.where(band, amp, 0.0)))
        print(f"f_m = {fm:5d} Hz: fundamental {fund:.4f} FS; largest line that is not the product's own "
              f"{20 * math.log10(amp[i] / fund):7.1f} dB re the fundamental at {i} Hz{pred}; below 20 kHz "
              f"{20 * math.log10(amp[j] / fund):7.1f} dB at {j} Hz")


if __name__ == "__main__":
    main()
