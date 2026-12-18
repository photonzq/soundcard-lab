"""Where the FRA's pilot arrives on a loop (framework_plan.md, Section 89.8): with an engine running, Align delay (code
79) plays a 1 s pilot at the level given on output 1; the probe copies the rendered output and both inputs from before
the command to 6 s after it, finds the pilot in the output, and correlates it with each input over every lag of the
record, printing the peak's lag (s from the input written at the command), its quality (|r| / sqrt(sum x^2 sum y^2),
y over the lined-up frames) against 6 / sqrt(N), the largest correlation elsewhere, and the input's rms in 0.5 s steps.
It reads the rings only; the engine's own alignment runs as usual (its reply and end are printed too).

Run on the computer under test, from the repository's frontend folder, with an engine running:
    python linux_path_probe.py [level dBFS, default -16]
"""
import sys
import time

import numpy as np

sys.path.insert(0, ".")
from scm_client.engine import Engine  # noqa: E402
from scm_client.reader import copy_range  # noqa: E402

LEVEL = float(sys.argv[1]) if len(sys.argv) > 1 else -16.0
CMD_FRA_STATUS, CMD_FRA_ALIGN = 72, 79

eng = Engine("path-probe")
eng.connect()
st = eng.state()
slots = [(k, int(s["direction"]), int(s["sample_rate"])) for k, s in enumerate(st["streams"]) if int(s["in_use"])]
print("streams (slot, direction, rate):", slots)
inp = next(k for k, d, _ in slots if d == 0)
out = next(k for k, d, _ in slots if d == 1)
fs = next(r for k, _, r in slots if k == inp)
si, so = eng.stream(inp), eng.stream(out)
wi0, wo0 = si.write_count(), so.write_count()
packed = (1 << 32) | 0  # output 1 (mask 1, lowest channel 0)
r = eng.command(CMD_FRA_ALIGN, 0, (LEVEL, 1.0), (1, packed, 0, 0))
print("Align delay:", r["reply"], "run", r["results"][0])
t0 = time.monotonic()
while time.monotonic() - t0 < 6.5:
    time.sleep(0.25)
s = eng.command(CMD_FRA_STATUS, 0, (), (0,))
print("FRA status:", int(s["results"][1]), s["reply"])
n_in = min(si.write_count() - wi0, int(6.0 * fs))
n_out = min(so.write_count() - wo0, int(6.0 * fs))
x_all = copy_range(so, wo0, wo0 + n_out)
y_all = copy_range(si, wi0, wi0 + n_in)
if x_all is None or y_all is None:
    raise SystemExit("could not copy the rings (overwritten or not written)")
x0 = x_all[:, 0].astype(np.float64)
nz = np.nonzero(np.abs(x0) > 1e-7)[0]
if nz.size == 0:
    raise SystemExit("no pilot in the rendered output")
p0 = int(nz[0])
N = int(round(1.0 * fs))
pilot = x0[p0:p0 + N]
print(f"pilot in the output from frame {p0} after the command's output count ({p0 / fs:.3f} s), rms {np.sqrt(np.mean(pilot ** 2)):.4f}")
need = 6.0 / np.sqrt(N)
for ch in range(y_all.shape[1]):
    y = y_all[:, ch].astype(np.float64)
    m = len(y) - N
    if m <= 0:
        print(f"input {ch + 1}: record too short")
        continue
    nfft = 1 << int(np.ceil(np.log2(len(y) + N)))
    X = np.fft.rfft(pilot, nfft)
    Y = np.fft.rfft(y, nfft)
    rr = np.fft.irfft(np.conj(X) * Y, nfft)[:m + 1]
    c = np.concatenate([[0.0], np.cumsum(y ** 2)])
    ey = c[N:N + m + 1] - c[:m + 1]
    q = np.abs(rr) / np.sqrt(np.sum(pilot ** 2) * np.maximum(ey, 1e-30))
    k = int(np.argmax(q))
    guard = int(0.005 * fs)
    rest = np.concatenate([q[:max(0, k - guard)], q[k + guard:]])
    print(f"input {ch + 1}: peak at lag {k / fs:.4f} s from the input written at the command, quality {q[k]:.4f} "
          f"(6/sqrt(N) = {need:.4f}), largest elsewhere {rest.max() if rest.size else float('nan'):.4f}; "
          f"offset {wi0 + k - (wo0 + p0)} frames")
    rms = [np.sqrt(np.mean(y[i:i + fs // 2] ** 2)) for i in range(0, len(y) - fs // 2 + 1, fs // 2)]
    print("   rms per 0.5 s (dBFS):", " ".join(f"{20 * np.log10(max(v, 1e-12)):.1f}" for v in rms))
eng.close()
