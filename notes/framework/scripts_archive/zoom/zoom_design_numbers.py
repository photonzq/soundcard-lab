"""Numbers for plan Section 99, the zoom spectrum's designs. Prints, with each formula's inputs:

1. Design A, an FFT of a lock-in demodulator's output: the share of the output rate that n first-order sections keep
   flat within eps dB and protect by R dB, 2 b / (g + b) with b = sqrt(10^(eps / 10 n) - 1) and
   g = sqrt(10^(R / 10 n) - 1) in units of the sections' corner (Section 26, Eq. 54), and the output rate a span needs.
2. Design B, a decimation chain in the engine: each halving stage's half-band FIR, by its distance d from the chain's
   end (d = 0 the last), designed with a Kaiser window (scipy.signal.kaiserord and firwin) to keep the final span, 25/32
   of the final rate as HP's 1600 lines of 2048, flat and to reject by R dB what would fold into it, and lengthened by
   4 taps at a time until a fine frequency grid shows the rejection reached (Kaiser's estimate falls short by up to
   4 dB); each design's largest passband deviation and smallest stopband attenuation are printed. Then the chain's
   multiply-adds per input sample for m stages (a real input mixed to complex, each output of a stage taking its
   nonzero taps on complex values).
2b. The same stages designed equiripple (minimax), the shortest linear-phase filters for a given rejection, by
   Vaidyanathan and Nguyen's method: a one-band filter G of even length 2K (scipy.signal.remez, its response forced to
   zero at half its rate) approximates 1 up to twice the pass edge, and H(z) = (z^-(2K-1) + G(z^2)) / 2 is the
   half-band of length 4K - 1, its taps at odd distances from the centre zero; K grows until a fine grid shows the
   rejection. Per output, a stage then needs K + 1 multiplies on real values (the K symmetric pairs added first, and
   the centre tap 1/2), 2 (K + 1) on complex values, and computes only the outputs it keeps (polyphase). Printed: each
   stage's length, its multiplies, passband deviation and rejection; for m stages the chain's multiplies per input
   sample and channel, its passband deviation (the stages' deviations added), its delay sum (L_j - 1) / 2 2^j input
   frames and its settling, the whole impulse response, sum (L_j - 1) 2^j frames, for stage j from the start (input
   rate fs / 2^j) of length L_j.
3. The spans, resolutions and record times of design B at 48 kHz for N = 2048 points (1600 lines), with the
   equiripple chain's multiplies per input sample, delay and settling at 100 dB for every m.
4. Design C, a long transform of the whole band: the length a resolution needs, its memory, the size of a frame of
   every bin, and its operations per second, 2.5 N log2 N per record of N / fs seconds (the usual count for a real
   transform); design D, a Goertzel filter per line: its multiply-adds per second.

Run:  python zoom_design_numbers.py      (a second or two)
"""
import numpy as np
from scipy import signal

FS = 48000.0
SPAN = 25.0 / 32.0  # the protected span as a share of the final rate: 1600 lines of 2048 points, as HP's 35670A


def design_a():
    print("1. Design A: the share of the output rate that n first-order sections keep flat and protected")
    print("   n  eps(dB)  R(dB)   b=B/fc    g=g_R/fc   share 2b/(g+b)   output rate for a 1 Hz / 10 Hz / 100 Hz span")
    for n in (1, 2, 3, 4):
        for eps in (0.1, 0.01):
            for r in (80.0, 100.0):
                b = np.sqrt(10 ** (eps / (10 * n)) - 1)
                g = np.sqrt(10 ** (r / (10 * n)) - 1)
                share = 2 * b / (g + b)
                rates = " / ".join(f"{s / share:9.1f}" for s in (1.0, 10.0, 100.0))
                print(f"   {n}  {eps:5.2f}  {r:6.0f}  {b:8.5f}  {g:10.3f}   {100 * share:8.4f} %      {rates} Hz")


def halfband(d, r_db):
    """The Kaiser half-band FIR of the stage d from the chain's end, in units of the final rate f_out = 1: its input
    rate is 2^(d+1); it keeps |f| <= SPAN/2 flat and rejects |f| >= 2^d - SPAN/2 by r_db (what would fold into the
    span after halving), lengthened until it does."""
    f_in = 2.0 ** (d + 1)
    f_pass = SPAN / 2
    f_stop = f_in / 2 - f_pass
    numtaps, beta = signal.kaiserord(r_db, (f_stop - f_pass) / (f_in / 2))
    numtaps += (numtaps + 1) % 2  # odd, so that it is symmetric about a tap
    while (numtaps - 1) % 4 != 2:  # (N - 1) / 2 odd: the half-band's outermost taps are nonzero
        numtaps += 2
    while True:
        h = signal.firwin(numtaps, f_in / 4, window=("kaiser", beta), fs=f_in)
        h[np.abs(h) < 1e-12 * np.abs(h).max()] = 0.0
        w, H = signal.freqz(h, worN=1 << 17, fs=f_in)
        mag = np.abs(H)
        passband, stopband = mag[w <= f_pass], mag[w >= f_stop]
        dev = 20 * np.log10(max(passband.max(), 1 / passband.min()))
        att = -20 * np.log10(stopband.max())
        if att >= r_db:
            return numtaps, int(np.count_nonzero(h)), dev, att, f_pass / f_in, f_stop / f_in
        numtaps += 4


def design_b(r_db=100.0):
    print(f"\n2. Design B: the half-band stages by their distance d from the end, rejection {r_db:.0f} dB")
    print("   d  pass edge / input rate  stop edge / input rate  taps  nonzero  passband dev (dB)  stopband (dB)")
    stages = []
    for d in range(8):
        taps, nz, dev, att, fp, fst = halfband(d, r_db)
        stages.append(nz)
        print(f"   {d}  {fp:22.6f}  {fst:22.6f}  {taps:4d}  {nz:7d}  {dev:17.2e}  {att:13.1f}")
    print("   (from d = 7 on, the same design as d = 7)")
    print("   m stages from 48 kHz: multiply-adds per input sample and channel, the mixer's 2 included")
    for m in (2, 4, 6, 8, 10, 12, 16, 20):
        total = 2.0  # the real input times the complex oscillator
        for j in range(m):  # stage j + 1 from the start, d = m - 1 - j from the end, input rate fs / 2^j
            nz = stages[min(m - 1 - j, 7)]
            total += 2 * nz * 0.5 / 2 ** j  # 2 real MACs per nonzero tap and output; outputs at fs / 2^(j + 1)
        print(f"   m = {m:2d}: {total:6.2f}  ({total * FS / 1e6:.2f} million per second at {FS:.0f} Hz)")
    return stages


def halfband_equiripple(d, r_db):
    """The equiripple half-band of the stage d from the chain's end (rates in units of the final rate, the input's
    2^(d+1)): (length, multiplies per real output, passband deviation dB, rejection dB)."""
    fp = (SPAN / 2) / 2.0 ** (d + 1)  # the pass edge as a share of the stage's input rate
    k = 2
    while True:
        # type II: zero at half its rate; a grid dense enough for a narrow band (the default 16 points per tap
        # leaves fewer than one extremal frequency per point in the band of a stage far from the end)
        g = signal.remez(2 * k, [0.0, 2.0 * fp], [1.0], fs=1.0, grid_density=max(16, int(4.0 / fp)))
        h = np.zeros(4 * k - 1)
        h[0::2] = g / 2.0
        h[2 * k - 1] = 0.5
        w, H = signal.freqz(h, worN=1 << 17, fs=1.0)
        mag = np.abs(H)
        passband, stopband = mag[w <= fp], mag[w >= 0.5 - fp]
        dev = 20 * np.log10(max(passband.max(), 1 / passband.min()))
        att = -20 * np.log10(stopband.max())
        if att >= r_db:
            return 4 * k - 1, k + 1, dev, att
        k += 1


def design_b_equiripple(r_db=100.0):
    print(f"\n2b. Design B, equiripple half-bands, rejection {r_db:.0f} dB")
    print("   d  length  multiplies per real output  passband dev (dB)  stopband (dB)")
    stages = []
    for d in range(8):
        length, mults, dev, att = halfband_equiripple(d, r_db)
        stages.append((length, mults, dev))
        print(f"   {d}  {length:6d}  {mults:26d}  {dev:17.2e}  {att:13.1f}")
    print("   (from d = 7 on, the same design as d = 7)")
    print("   m   multiplies per input sample   passband dev (dB)   delay (frames, s at 48 kHz)   settling (frames, s)")
    for m in (2, 4, 6, 8, 10, 12, 16, 20):
        mult = 2.0  # the real input times the complex reference
        dev = delay = settle = 0.0
        for j in range(m):  # stage j from the start: input rate fs / 2^j, distance m - 1 - j from the end
            length, mults, dv = stages[min(m - 1 - j, 7)]
            mult += 2 * mults / 2 ** (j + 1)  # complex values, outputs at fs / 2^(j + 1)
            dev += dv
            delay += (length - 1) / 2 * 2 ** j
            settle += (length - 1) * 2 ** j
        print(f"   {m:2d}  {mult:26.2f}   {dev:17.2e}   {delay:12.1f} {delay / FS:10.4f}    {settle:12.0f} "
              f"{settle / FS:9.4f}")


def spans_table(n_points=2048, r_db=100.0):
    stages = [halfband_equiripple(d, r_db) for d in range(8)]  # (length, multiplies per real output, dev, att)
    print(f"\n3. Design B at {FS:.0f} Hz, N = {n_points} complex points, {int(SPAN * n_points)} lines; the equiripple "
          f"chain at {r_db:.0f} dB")
    print("   m   output rate (Hz)   span (Hz)       line spacing (Hz)   record time     multiplies   delay (s)"
          "   settling (s)")
    for m in range(1, 21):
        f_out = FS / 2 ** m
        span = SPAN * f_out
        df = f_out / n_points
        t = n_points / f_out
        tt = f"{t:9.3f} s" if t < 120 else (f"{t / 60:9.2f} min" if t < 7200 else f"{t / 3600:9.2f} h")
        mult, delay = 2.0, 0.0
        for j in range(m):
            length, mults, _, _ = stages[min(m - 1 - j, 7)]
            mult += 2 * mults / 2 ** (j + 1)
            delay += (length - 1) / 2 * 2 ** j
        print(f"   {m:2d}  {f_out:15.6f}  {span:12.6f}  {df:18.3e}   {tt}   {mult:10.2f}  {delay / FS:10.4f}"
              f"  {2 * delay / FS:12.4f}")


def designs_c_d():
    print("\n4. Design C: one transform of the whole band, and design D: a Goertzel filter per line")
    for df in (0.1, 0.0229, 0.01, 0.000715):
        n = 2 ** int(np.ceil(np.log2(FS / df)))
        mem = n * 8 + (n // 2 + 1) * 16  # a real input and its complex half-spectrum, doubles
        frame = (n // 2 + 1) * 4  # every bin as a 32-bit float
        ops = 2.5 * n * np.log2(n) / (n / FS)  # operations per second, one record after another
        print(f"   C: resolution {df:9.6f} Hz needs N = {n:>10d} ({n * 1 / FS:9.1f} s of data): "
              f"{mem / 2 ** 20:8.1f} MiB per channel, a frame of every bin {frame / 2 ** 20:7.2f} MiB, "
              f"{ops / 1e6:6.2f} million operations per second")
    for lines in (400, 1600, 6400):
        print(f"   D: {lines:5d} lines at {FS:.0f} Hz: {lines * FS / 1e6:8.1f} million multiply-adds per second "
              f"and channel (one per line and sample, as a Goertzel filter)")


if __name__ == "__main__":
    design_a()
    design_b(100.0)
    design_b(80.0)
    design_b_equiripple(100.0)
    design_b_equiripple(80.0)
    spans_table()
    designs_c_d()
