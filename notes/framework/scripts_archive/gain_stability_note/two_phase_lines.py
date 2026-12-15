"""Do the ~9 mHz and ~13 mHz lines of input 1's phase coexist? Zero-padded periodogram of each 1200 s block (cubic
removed, Hann window): the peaks between 5 and 20 mHz above 4 times the block's median in that band."""
import sys
import numpy as np

d = np.loadtxt(sys.argv[1], delimiter=",", comments="#", skiprows=4)
t, x1, y1, x2, y2 = d.T
tr = t - t[0]
th1 = np.arctan2(y1, x1)
for s0 in range(0, int(tr[-1]) - 1199, 600):
    sel = (tr >= s0) & (tr < s0 + 1200)
    tt, v = tr[sel], th1[sel]
    u = (tt - tt.mean()) / 600
    v = v - np.polyval(np.polyfit(u, v, 3), u)
    w = np.hanning(len(v))
    nfft = 1 << 17
    spec = np.abs(np.fft.rfft(v * w, nfft)) ** 2
    f = np.fft.rfftfreq(nfft, 0.1)
    band = (f >= 0.005) & (f <= 0.02)
    fb, sb = f[band], spec[band]
    med = np.median(sb)
    pk = [i for i in range(1, len(sb) - 1) if sb[i] > sb[i - 1] and sb[i] >= sb[i + 1] and sb[i] > 4 * med]
    pk = sorted(pk, key=lambda i: -sb[i])[:4]
    print(f"{s0:5d}-{s0 + 1200:5d} s: " + ", ".join(f"{fb[i] * 1e3:.2f} mHz x{sb[i] / med:.0f}" for i in pk))
