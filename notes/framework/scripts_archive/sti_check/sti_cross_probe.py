"""One case's modulation transfer in one octave (plan Section 106.11): MATLAB's and the program's values beside three
references computed directly on the same file: the octave cut from the spectrum, and SciPy's 8th-order Butterworth
band-pass run forward and run backward over the whole record. Arguments: the cases folder, the case (e.g. r5_L0), the
octave index 0 to 6, and the program's results file (program_results.csv or program_padded.csv)."""
import sys, numpy as np
from scipy import signal
d = sys.argv[1]
F = np.array([10 ** ((n - 2) / 10) for n in range(14)])
def rd(p):
    rows = {}
    for line in open(p):
        q = line.split(","); v = np.array([float(x) for x in q[1:107]])
        rows[q[0]] = v[8:106].reshape(7, 14)
    return rows
mat = rd(f"{d}/matlab_results.csv"); prog = rd(f"{d}/{sys.argv[4]}")
def mtf(e, fs):
    t = np.arange(e.size) / fs
    return np.array([abs(np.sum(e * np.exp(-2j * np.pi * f * t))) / np.sum(e) for f in F])
for case, k in [(sys.argv[2], int(sys.argv[3]))]:
    r = case.split("_")[0]
    fs = 44100 if r == "r8" else 48000
    h = np.fromfile(f"{d}/{r}.f32", "<f4").astype(float)
    fm = 1000 * 10 ** (0.3 * (k - 3)); f1, f2 = fm * 10 ** -0.15, fm * 10 ** 0.15
    # brick-wall band from the spectrum
    H = np.fft.rfft(h); f = np.fft.rfftfreq(h.size, 1 / fs)
    hb = np.fft.irfft(np.where((f >= f1) & (f < f2), H, 0), h.size)
    sos8 = signal.butter(8, [f1, f2], "bandpass", fs=fs, output="sos")
    fwd8 = signal.sosfilt(sos8, h); rev8 = signal.sosfilt(sos8, h[::-1])[::-1]
    print("F (Hz)  ", " ".join(f"{x:6.2f}" for x in F))
    print("MATLAB  ", " ".join(f"{x:6.3f}" for x in mat[case][k]))
    print("program ", " ".join(f"{x:6.3f}" for x in prog[case][k]))
    print("brick   ", " ".join(f"{x:6.3f}" for x in mtf(hb ** 2, fs)))
    print("bw8 fwd ", " ".join(f"{x:6.3f}" for x in mtf(fwd8 ** 2, fs)))
    print("bw8 rev ", " ".join(f"{x:6.3f}" for x in mtf(rev8 ** 2, fs)))
    print("broadband", " ".join(f"{x:6.3f}" for x in mtf(h ** 2, fs)))
