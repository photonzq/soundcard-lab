"""The gate's error at the ends of the analysis band for a unity loopback (fra_impulse_review.md, finding 1), with the
excitation band and the gate varied separately. Same model as the review's reproduction: the engine's regularised
division (regularised_divide in engine/src/fra.cpp: eps = 1e-8 max|X|^2 inside the excitation band, max|X|^2 outside),
the generator's synchronised log sweep with its fades, ideal periodic white noise on the excited bins, the gateway's
gate (half-Hann tapers) and its 1800 log-spaced points of a 32768-point FFT at 48 kHz (fra_impulse_gate).
Prints, for each case, the gain and phase at the first and last analysis point and the largest gain and phase errors
over the analysis band. Run with no argument; a few seconds."""
import numpy as np

fs = 48000
M = 32768


def rise(u):
    return 0.5 - 0.5 * np.cos(np.pi * np.clip(u, 0, 1))


def B_sweep(f1, f2):
    """|X|^2 / (|X|^2 + eps) of the synchronised sweep from f1 to f2 (2 s asked), on a 2^20-point grid."""
    L = max(1, round(f1 * 2 / np.log(f2 / f1))) / f1
    n = round(fs * L * np.log(f2 / f1))
    i = np.arange(n)
    x = 10 ** (-24 / 20) * np.sin(2 * np.pi * f1 * L * np.expm1(i / fs / L))
    x *= rise(i / 240) * rise(np.minimum(i, n - i) / 960)
    power = abs(np.fft.rfft(x.astype('float32').astype(float), 2 ** 20)) ** 2
    f = np.arange(len(power)) * fs / 2 ** 20
    eps = power.max() * np.where((f >= f1) & (f <= f2), 1e-8, 1.)
    return power / (power + eps)


def B_white(f1, f2):
    lo, hi = int(np.ceil(f1 * M / fs)), int(np.floor(f2 * M / fs))
    b = np.zeros(M // 2 + 1)
    b[lo:hi + 1] = 1 / (1 + 1e-8)
    return b


def case(label, ex, an, pre_ms, post_ms, taper_ms):
    lo, hi = int(np.ceil(an[0] * M / fs)), int(np.floor(an[1] * M / fs))
    bins = np.unique(np.rint(np.geomspace(lo, hi, 1800)).astype(int))
    lag = np.arange(int(-pre_ms * 48), int(post_ms * 48))
    w = rise((np.minimum(lag - lag[0], lag[-1] - lag) + 0.5) / (48 * taper_ms)) if taper_ms > 0 else np.ones(len(lag))
    for name, B in (('log sweep', B_sweep(*ex)), ('periodic white', B_white(*ex))):
        gated = np.zeros(M)
        gated[lag] = np.fft.irfft(B)[lag].astype('float32') * w
        H = np.fft.rfft(gated)[bins]
        db, deg = 20 * np.log10(abs(H)), np.angle(H, deg=True)
        print(f"{label:58s} {name:15s} ends {db[0]:+7.3f} dB {deg[0]:+7.2f} deg | {db[-1]:+7.3f} dB {deg[-1]:+7.2f} deg"
              f" | worst {db.min():+7.3f}/{db.max():+6.3f} dB {abs(deg).max():6.2f} deg")


if __name__ == "__main__":
    A = (100, 10000)
    case("as now: excite 100 Hz-10 kHz, gate -5..50 ms, taper 1 ms", A, A, 5, 50, 1)
    case("longer gate only: -50..50 ms, taper 10 ms", A, A, 50, 50, 10)
    case("wider excitation only: 50 Hz-14 kHz, gate as now", (50, 14000), A, 5, 50, 1)
    case("wider excitation only: 70 Hz-12 kHz (half octave low), gate as now", (70, 12000), A, 5, 50, 1)
    case("both: 50 Hz-14 kHz, -50..50 ms, taper 10 ms", (50, 14000), A, 50, 50, 10)
    case("review's comparison: 20 Hz-12 kHz, -50..50 ms, taper 10 ms", (20, 12000), A, 50, 50, 10)
    case("longer pre-peak gate only: -20..50 ms, taper 1 ms", A, A, 20, 50, 1)
    case("wider excitation 50 Hz-14 kHz and gate -20..50 ms, taper 1 ms", (50, 14000), A, 20, 50, 1)
