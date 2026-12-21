"""Plan Section 126.7: why the wave source's edges are band-limited steps. Prints, and with --json <path> writes for
fig_why_blep.py:
1. the spectrum of a 50 % square at 997 Hz and 48 kHz, as the engine makes it (pulse_noncommensurate.py's replica,
   here with any duty) and naive (the level alone, its edges on the sample grid): the largest component away from the
   harmonics, Kaiser window beta 38 over 2^18 frames;
2. what oversampling by M would leave (Eq. 495): a square's odd harmonic k has 1/k of the fundamental's amplitude, and
   after ideal decimation from M fs the harmonics within fs/2 of a multiple of M fs remain, the strongest the lowest
   one above (M - 1/2) fs; enumerated exactly over the harmonics, and the M that reaches -140 dB;
3. the work a sample takes: the edge corrections evaluated, 2 x (events within the kernel's 2 x 48 frames), against
   the harmonics additive synthesis sums up to the kernel's passband edge, 0.45 fs, for a square (odd ones) and a
   narrow pulse (all);
4. the kernel's design numbers from the Kaiser rules the engine's comment gives (engine/src/generator.cpp).
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy.signal.windows import kaiser

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pulse_noncommensurate as pn  # noqa: E402  (blep_r, TWO64, FS, KZ)

FS, A = pn.FS, 0.5


def engine_square(f, duty, n):
    """The engine's wave_value for the square of duty `duty`, phase 0 at frame 0, as pulse_noncommensurate does it."""
    step = np.uint64(int(round(f / FS * pn.TWO64)))
    D = np.uint64(int(duty * pn.TWO64))
    period = 1.0 / (float(step) / pn.TWO64)
    with np.errstate(over="ignore"):
        P = n.astype(np.uint64) * step
    v = np.where(P < D, 2 * A * (1 - duty), -2 * A * duty)
    naive = v.copy()
    for theta, sign in ((np.uint64(0), 1.0), (D, -1.0)):
        with np.errstate(over="ignore"):
            a = (P - theta).astype(np.float64) / pn.TWO64 * period
        tot = np.zeros_like(a)
        m = 0
        while True:
            t1, t2 = a + m * period, a - (m + 1) * period
            if np.all(t1 >= pn.KZ) and np.all(t2 <= -pn.KZ):
                break
            tot += pn.blep_r(t1) + pn.blep_r(t2)
            m += 1
        v = v + sign * 2 * A * tot
    return v, naive, step / pn.TWO64 * FS


def spectrum_db(x, f_true, N):
    S = np.abs(np.fft.rfft(x * kaiser(N, 38.0)))
    freqs = np.arange(N // 2 + 1) * FS / N
    ref = S[np.argmin(np.abs(freqs - f_true))]
    return freqs, 20 * np.log10(np.maximum(S / ref, 1e-30))


def worst_away(freqs, db, f_true, N):
    harm = freqs <= 40 * FS / N
    for k in range(1, int(0.5 * FS / f_true) + 1):
        harm |= np.abs(freqs - k * f_true) <= 40 * FS / N
    i = int(np.argmax(np.where(harm, -1e9, db)))
    return float(db[i]), float(freqs[i])


def pooled(freqs, db, block=16):
    m = len(db) // block * block
    return freqs[:m:block].tolist(), db[:m].reshape(-1, block).max(axis=1).tolist()


def oversampled_alias(f0, M, kmax=2_000_000):
    """The strongest component an M-times oversampled naive square leaves in [0, fs/2] after ideal decimation, as a
    share of the fundamental, over the odd harmonics up to kmax, and the harmonic that gives it."""
    k = np.arange(1, kmax, 2, dtype=np.float64)
    fk = k * f0
    Ms = M * FS
    folded = np.abs(fk - np.round(fk / Ms) * Ms)
    keep = (fk > Ms / 2) & (folded < FS / 2)
    if not np.any(keep):
        return 0.0, 0
    i = int(np.argmax(np.where(keep, 1.0 / k, 0.0)))
    return float(1.0 / k[i]), int(k[i])


def main():
    out = {}
    N = 2 ** 18
    x, naive, f_true = engine_square(997.0, 0.5, np.arange(N))
    for name, sig in (("band-limited", x), ("naive", naive)):
        freqs, db = spectrum_db(sig, f_true, N)
        w, wf = worst_away(freqs, db, f_true, N)
        fq, dq = pooled(freqs, db)
        out[name] = {"worst_db": w, "worst_hz": wf, "freqs": fq, "db": dq}
        print(f"1. 50 % square at 997 Hz, {name:12s}: largest component away from the harmonics {w:7.1f} dB re the "
              f"fundamental, at {wf:8.1f} Hz")
    print("2. oversampling by M with ideal decimation, a 50 % square at 997 Hz (Eq. 495: about f0 / ((M - 1/2) fs))")
    rows = []
    for M in (1, 8, 64, 1024):
        rel, k = oversampled_alias(997.0, M)
        est = 997.0 / ((M - 0.5) * FS)
        rows.append({"M": M, "db": 20 * math.log10(rel), "k": k, "est_db": 20 * math.log10(est)})
        print(f"   M = {M:5d}: strongest remaining alias {20 * math.log10(rel):7.1f} dB (harmonic {k}), Eq. 495 "
              f"{20 * math.log10(est):7.1f} dB")
    m140 = 997.0 / FS * 10 ** (140 / 20) + 0.5
    print(f"   M for -140 dB by Eq. 495: {m140:.3g}")
    out["oversampling"] = rows
    out["m140"] = m140
    print("3. work a sample takes: edge corrections (2 x events within 96 frames) against additive harmonics to 0.45 fs")
    work = []
    for f in (20.0, 100.0, 1000.0, 2300.0, 10000.0):
        T = FS / f
        blep = 2 * 2 * pn.KZ / T if T < 2 * pn.KZ else 2.0       # about 96 / T events of each of the two kinds
        harm_all = math.floor(0.45 * FS / f)
        harm_odd = (harm_all + 1) // 2
        work.append({"f": f, "blep": blep, "square": harm_odd, "pulse": harm_all})
        print(f"   {f:7.0f} Hz: edge corrections about {blep:5.1f}; additive square {harm_odd:5d}, narrow pulse "
              f"{harm_all:5d} sines")
    out["work"] = work
    A_db = 140.0
    beta = 0.1102 * (A_db - 8.7)
    trans = (A_db - 7.95) / (14.36 * 2 * pn.KZ)
    out["kaiser"] = {"beta": beta, "transition": trans}
    print(f"4. Kaiser rules for A = {A_db:g} dB: beta = 0.1102 (A - 8.7) = {beta:.2f}; transition "
          f"(A - 7.95) / (14.36 x 96) = {trans:.4f} fs, so the passband to {0.45 - trans / 2:.3f} fs and the stopband "
          f"from {0.45 + trans / 2:.3f} fs")
    if len(sys.argv) > 2 and sys.argv[1] == "--json":
        Path(sys.argv[2]).write_text(json.dumps(out), encoding="utf-8")
        print("numbers written to", sys.argv[2])


if __name__ == "__main__":
    main()
