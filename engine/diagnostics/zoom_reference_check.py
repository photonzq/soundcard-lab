"""Check runner: the zoom spectrum's decimation chain (engine/src/zoom.h) against scipy.signal.upfirdn, stage by stage
(framework_plan.md, Section 99.4's checks).

zoom_checks --dump DIR writes the chain's input (2^18 complex values from capture index 0, fed in uneven pieces, so
that every piece's end is crossed) and every stage's outputs at m = 10 (zoom_chain.json, zoom_chain.f64). This script
reads the stages' taps from engine/src/zoom_coeffs.h as the engine compiled them, builds each stage's full impulse
response (h[2t] = h[L - 1 - 2t] = c[t], h[2K - 1] = 1/2, the rest zero), and computes, for each stage, upfirdn(h, x,
up=1, down=2) of the very samples the engine's stage took in (the input for the first, the engine's previous stage's
outputs after it), whose outputs fall at the inputs of even index as the engine's do from capture index 0. Each stage's
outputs must agree with the reference to their rounding: the largest difference over the largest value at most
1e-13. Then the whole chain from the input alone, upfirdn after upfirdn, against the engine's last stage, at most
1e-12. Each check prints value, reference, error and tolerance.

Run:  python zoom_reference_check.py DIR [ZOOM_COEFFS_H]
"""
import json
import re
import sys
from pathlib import Path

import numpy as np
from scipy import signal

sys.stdout.reconfigure(encoding="utf-8")
failures = 0


def check(name, value, ref, tol):
    global failures
    err = abs(value - ref)
    ok = err <= tol
    failures += 0 if ok else 1
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.6g}, reference {ref:.6g}, error {err:.3g}, "
          f"tolerance {tol:.3g}")


def read_taps(header):
    """The designs of zoom_coeffs.h: {d: full impulse response}."""
    text = Path(header).read_text(encoding="utf-8")
    pairs = [int(v) for v in re.search(r"kZoomPairs\[kZoomDesigns\] = \{([^}]*)\}", text).group(1).split(",")]
    designs = {}
    for d, k in enumerate(pairs):
        body = re.search(rf"kZoomTaps{d}\[{k}\] = \{{([^}}]*)\}}", text).group(1)
        c = np.array([float(v) for v in body.replace("\n", " ").split(",") if v.strip()])
        assert len(c) == k, (d, len(c), k)
        h = np.zeros(4 * k - 1)
        h[0:2 * k:2] = c
        h[4 * k - 2::-2][:k] = c
        h[2 * k - 1] = 0.5
        designs[d] = h
    return designs


def main(folder, header):
    d = Path(folder)
    meta = json.loads((d / "zoom_chain.json").read_text(encoding="utf-8"))
    raw = np.fromfile(d / "zoom_chain.f64", dtype="<f8")
    m, frames = meta["m"], meta["frames"]
    designs = read_taps(header)
    pos = 2 * frames
    x = raw[0:pos:2] + 1j * raw[1:pos:2]
    stages = []
    for j in range(m):
        n = meta["outputs"][j]
        stages.append(raw[pos:pos + 2 * n:2] + 1j * raw[pos + 1:pos + 2 * n:2])
        pos += 2 * n
    check("values in the dump", pos, raw.size, 0)
    print(f"{folder}: m = {m}, {frames} inputs, stages' designs {meta['designs']}, tau {meta['tau']} frames")
    inp = x
    for j in range(m):
        h = designs[meta["designs"][j]]
        ref = signal.upfirdn(h, inp, up=1, down=2)
        eng = stages[j]
        check(f"stage {j} (design d = {meta['designs'][j]}, {len(h)} taps): first output at index 0 of its rate",
              meta["first"][j], 0, 0)
        n = len(eng)
        diff = np.max(np.abs(eng - ref[:n])) / np.max(np.abs(ref[:n]))
        check(f"stage {j}: {n} outputs against upfirdn, largest difference over largest value", diff, 0.0, 1e-13)
        inp = eng  # the next stage takes the engine's own outputs: stage by stage
    casc = x
    for j in range(m):
        casc = signal.upfirdn(designs[meta["designs"][j]], casc, up=1, down=2)
    n = len(stages[-1])
    diff = np.max(np.abs(stages[-1] - casc[:n])) / np.max(np.abs(casc[:n]))
    check(f"the whole chain from the input, {n} outputs: largest difference over largest value", diff, 0.0, 1e-12)
    print(f"{'FAILED' if failures else 'passed'}: {failures} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    hdr = sys.argv[2] if len(sys.argv) > 2 else str(here.parent / "src" / "zoom_coeffs.h")
    sys.exit(main(sys.argv[1], hdr))
