"""The echo response r5 split into its direct spike, its echo and its diffuse decay (plan Section 106.11), each filtered
backward by the room parameters' 3rd-order band-pass with 0.3 s of zeros before the start: each part's band energy, the
share of it before the start, and the share in the first 50 ms. Argument: the cases folder."""
import sys
import numpy as np
from scipy import signal
fs = 48000
h = np.fromfile(sys.argv[1] + "/r5.f32", "<f4").astype(float)
peak = int(np.argmax(np.abs(h))); start = peak
x = h[start:]
spike = np.zeros_like(x); spike[0] = x[0]
echo = np.zeros_like(x); echo[7200] = x[7200]
diff = x - spike - echo
print("broadband energies: direct %.3f echo %.3f diffuse %.3f (early %.3f)" % (spike.sum()**2, echo[7200]**2, (diff**2).sum(), (diff[:2400]**2).sum()))
pad = int(0.3 * fs)
for fm in (125.89, 501.19, 1995.26):
    f1, f2 = fm * 10 ** -0.15, fm * 10 ** 0.15
    sos = signal.butter(3, [f1, f2], "bandpass", fs=fs, output="sos")
    def band(c):
        y = signal.sosfilt(sos, np.concatenate([np.zeros(pad), c])[::-1])[::-1] ** 2
        return y
    out = []
    for name, c in (("direct", spike), ("echo", echo), ("diffuse", diff)):
        y = band(c)
        tot = y.sum(); before = y[:pad].sum(); early = y[:pad + 2400].sum()
        out.append(f"{name} {tot:.4f} (before start {before/tot:.2f}, early {early/tot:.2f})")
    print(f"{fm:7.1f} Hz:", "; ".join(out))
