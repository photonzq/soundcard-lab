"""Reads the 32 taps of engine/src/gen_mod_coeffs.h and prints what the comments there quote: the DC gain, the largest
relative error of FIR plus running sum against the integral 15 frames late up to 0.10, 0.20, 0.30 and 0.40 fs, the
delay from the phase at 1e-4 fs, the response at fs/2 (zero for a symmetric FIR of even length), and whether
modulation/integrator_coefficients.py's fit, run in this process without writing anything, gives the same taps.
Arguments: the repository root.
"""
import importlib.util
import re
import sys
from pathlib import Path

import numpy as np

root = Path(sys.argv[1])
text = (root / "engine" / "src" / "gen_mod_coeffs.h").read_text(encoding="utf-8")
body = text[text.index("kModFir[kModFirTaps] = {"):text.index("};")]
h = np.array([float(v) for v in re.findall(r"[-+]?\d\.\d+(?:e[-+]?\d+)?", body)])
L = len(h)
print(f"taps {L}, symmetric: {np.array_equal(h, h[::-1])}, DC gain sum(h) = {h.sum():.17g}")
delay = L / 2 - 1
for top in (0.10, 0.20, 0.30, 0.40):
    w = np.linspace(1e-6, 2 * np.pi * top, 4001)
    H = np.exp(-1j * np.outer(w, np.arange(L))) @ h
    S = np.exp(1j * w / 2) / (2j * np.sin(w / 2))
    err = np.max(np.abs(H * S / ((1 / (1j * w)) * np.exp(-1j * w * delay)) - 1))
    print(f"  largest relative error up to {top:.2f} fs against the integral {delay:g} frames late: {err:.3e}")
w0 = 2 * np.pi * 1e-4
H0 = np.exp(-1j * w0 * np.arange(L)) @ h
ph = np.angle(H0 * np.exp(1j * w0 / 2) / (2j * np.sin(w0 / 2)) / (1 / (1j * w0)))
print(f"  delay from the phase at 1e-4 fs: {-ph / w0:.6f} frames")
Hn = np.exp(-1j * np.pi * np.arange(L)) @ h
print(f"  the FIR's response at fs/2: {abs(Hn):.3e}")
spec = importlib.util.spec_from_file_location(
    "ic", root / "notes" / "framework" / "scripts_archive" / "modulation" / "integrator_coefficients.py")
ic = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ic)
h2 = ic.taps(ic.fit())
print(f"  the script's fit gives the same taps: {np.array_equal(h, h2)} (largest difference {np.max(np.abs(h - h2)):.3e}),"
      f" NumPy {np.__version__}")
