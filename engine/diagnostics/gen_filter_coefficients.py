"""The filters of the generator-filter checks in dsp_checks.cpp (interfaces.md, Section 25.6), designed with SciPy and
printed as C++ arrays with every digit a double needs (repr round-trips exactly), to be pasted into the check.

  - a fourth-order Butterworth high-pass at 20 Hz (two sections), the slow case of plan Section 31.3;
  - an Audio EQ Cookbook peaking section at 1 kHz, Q 2, +6 dB;
  - a 255-tap linear-phase FIR from firwin2: flat to 2 kHz, -6 dB at 8 kHz, -20 dB at fs / 2;
  - a parallel group of two sections (a resonance at 3 kHz, Q 5, and a bilinear first-order low-pass at 8 kHz), for
    the parallel form's response and streaming path;
  - for DC, whose response the high-pass would make 0: a Cookbook low shelf at 200 Hz, +6 dB (shelf slope 1), and an
    inverting section, so that H(0) is about -2 and its phase is pi.

All at fs = 48 kHz. Run with the Anaconda Python; it writes nothing but its standard output.
"""
import numpy as np
from scipy import signal

FS = 48000.0


def peaking(f0, q, gain_db, fs):
    a = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * np.pi * f0 / fs
    alpha = np.sin(w0) / (2.0 * q)
    b = np.array([1.0 + alpha * a, -2.0 * np.cos(w0), 1.0 - alpha * a])
    den = np.array([1.0 + alpha / a, -2.0 * np.cos(w0), 1.0 - alpha / a])
    return b / den[0], den / den[0]


def resonance(f0, q, fs):  # band-pass section of the cookbook (constant 0 dB peak gain)
    w0 = 2.0 * np.pi * f0 / fs
    alpha = np.sin(w0) / (2.0 * q)
    b = np.array([alpha, 0.0, -alpha])
    den = np.array([1.0 + alpha, -2.0 * np.cos(w0), 1.0 - alpha])
    return b / den[0], den / den[0]


def low_shelf(f0, gain_db, fs):  # shelf slope S = 1
    a = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * np.pi * f0 / fs
    c = np.cos(w0)
    alpha = np.sin(w0) / 2.0 * np.sqrt(2.0)
    r = 2.0 * np.sqrt(a) * alpha
    b = np.array([a * ((a + 1) - (a - 1) * c + r), 2 * a * ((a - 1) - (a + 1) * c), a * ((a + 1) - (a - 1) * c - r)])
    den = np.array([(a + 1) + (a - 1) * c + r, -2 * ((a - 1) + (a + 1) * c), (a + 1) + (a - 1) * c - r])
    return b / den[0], den / den[0]


def first_order_lowpass(fc, fs):
    b, a = signal.butter(1, fc, "lowpass", fs=fs)
    return np.array([b[0], b[1], 0.0]), np.array([1.0, a[1], 0.0])


def row(b, a):
    return "{" + ", ".join(repr(float(v)) for v in (b[0], b[1], b[2], a[1], a[2])) + "}"


def main():
    hp = signal.butter(4, 20.0, "highpass", fs=FS, output="sos")
    sections = [row(s[:3], s[3:]) for s in hp]
    sections.append(row(*peaking(1000.0, 2.0, 6.0, FS)))
    print("// b0, b1, b2, a1, a2: Butterworth high-pass 20 Hz (order 4), peaking 1 kHz Q 2 +6 dB")
    print("static const double kGfSos[3][5] = {")
    for s in sections:
        print("    " + s + ",")
    print("};")
    par = [row(*resonance(3000.0, 5.0, FS)), row(*first_order_lowpass(8000.0, FS))]
    print("// a parallel group: resonance 3 kHz Q 5, first-order low-pass 8 kHz")
    print("static const double kGfPar[2][5] = {")
    for s in par:
        print("    " + s + ",")
    print("};")
    dc = [row(*low_shelf(200.0, 6.0, FS)), row(np.array([-1.0, 0.0, 0.0]), np.array([1.0, 0.0, 0.0]))]
    print("// for DC: low shelf 200 Hz +6 dB, an inverting section")
    print("static const double kGfDc[2][5] = {")
    for s in dc:
        print("    " + s + ",")
    print("};")
    taps = signal.firwin2(255, [0.0, 2000.0, 8000.0, FS / 2], [1.0, 1.0, 0.5, 0.1], fs=FS)
    print("// firwin2, 255 taps: 1 to 2 kHz, 0.5 at 8 kHz, 0.1 at fs / 2")
    print("static const double kGfFir[255] = {")
    for i in range(0, 255, 4):
        print("    " + ", ".join(repr(float(v)) for v in taps[i:i + 4]) + ",")
    print("};")
    z, p, k = signal.sos2zpk(hp)
    print(f"// largest pole modulus of the high-pass: {max(abs(p)):.9f}")


if __name__ == "__main__":
    main()
