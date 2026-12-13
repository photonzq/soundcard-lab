"""The THD+N and noise floor the main page's spectrum can show for an ideal tone, per window: a 1 kHz sine at -10 dBFS,
rounded to 24 bits, to 32 bits, or to 32 bits and then to float32 (the forms in which a bit-exact digital loopback
can return the tone), measured as the main page does (one 8192-point segment, the segment mean removed,
scm_client.measure.spectrum with each window's lobe half width, band 20 Hz to 20 kHz). This tells whether the E2x2's
digital loopback channels' reading on the main page is set by the window's sidelobes or by the samples' precision
rather than by the signal path. The tone's phase is varied, since the leakage depends on where the tone falls between
bins. A value the measurement does not give (no power found) prints as "-".

    python window_floor.py <repository root>"""
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(ROOT / "frontend"))
from scm_client import measure  # noqa: E402
from scm_client import processing  # noqa: E402

NFFT = 8192
FREQ = 1000.0
LEVEL_DBFS = -10.0
FORMS = ("24-bit", "32-bit", "float32")


def one(kind, fs, phase, form):
    """THD+N (dB), THD (dB) and the noise (dBFS) of one segment of the tone in the given form."""
    n = np.arange(NFFT, dtype=np.float64)
    a = 10 ** (LEVEL_DBFS / 20.0)
    bits = 24 if form == "24-bit" else 32
    x = np.round(a * np.sin(2 * math.pi * FREQ * n / fs + phase) * 2 ** (bits - 1)) / 2 ** (bits - 1)
    if form == "float32":
        x = x.astype(np.float32).astype(np.float64)
    w = processing.window(kind, NFFT)
    y = np.fft.rfft((x - x.mean()) * w)
    p = 2.0 * np.abs(y) ** 2 / np.sum(w) ** 2
    p[0] *= 0.5
    p[-1] *= 0.5
    enbw = NFFT * np.sum(w ** 2) / np.sum(w) ** 2
    m = measure.spectrum(p, fs, NFFT, enbw, processing.LOBE_HALF_WIDTH[kind], 20.0, 20000.0, 9)
    return m["thdn_db"], m["thd_db"], m["noise_dbfs"]


def span(values):
    """The smallest and largest of the values the measurement gave, as text."""
    v = [x for x in values if x is not None]
    return f"{min(v):7.1f} .. {max(v):7.1f}" if v else f"{'-':>7s}    {'-':>7s}"


def main():
    phases = np.linspace(0.0, 2 * math.pi, 8, endpoint=False)
    for fs in (48000.0, 192000.0):
        for kind in ("flattop", "blackmanharris7"):
            for form in FORMS:
                rows = [one(kind, fs, ph, form) for ph in phases]
                print(f"{fs / 1000:5.0f} kHz  {kind:16s} {form:8s} THD+N {span(r[0] for r in rows)} dB   "
                      f"THD {span(r[1] for r in rows)} dB   noise {span(r[2] for r in rows)} dBFS")


if __name__ == "__main__":
    main()
