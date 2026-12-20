"""The live loop's measurement (pzfit_loopback_live.py) fitted again without the engine or the gateway: the first fit
request it saved, with its settings changed for each case below, answered by `pzfit_check --reply` as the gateway
answers it (framework_plan.md, Section 111; interfaces.md, Section 13.8). Each case prints the outcome, the orders,
chi2/nu, the delay and the roots, and its request and reply are written beside the saved request.

    python pzfit_loopback_refit.py PZFIT_CHECK [--request FILE] [--only NAME ...]

The default request is ../../research_records/pz_fit/local/loopback_o1i1_fit1_request.json."""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pzfit_loopback_live import ROOT, root_text  # noqa: E402

ORIGIN2 = [[0.0, 0.0], [0.0, 0.0]]  # two zeros fixed at the origin: the two coupling capacitors' high-pass
CASES = [
    ("max_50k_delay", "Max Order 20/20 to 50 kHz, delay fitted", dict(f_hi=50000.0)),
    ("max_50k_nodelay", "Max Order 20/20 to 50 kHz, no delay", dict(f_hi=50000.0, delay_mode="none")),
    ("max_50k_delay_origin", "Max Order 20/20 to 50 kHz, delay fitted, two zeros fixed at 0 Hz",
     dict(f_hi=50000.0, fixed_zeros=ORIGIN2)),
    ("max_30k_delay", "Max Order 20/20 to 30 kHz, delay fitted", dict(f_hi=30000.0)),
    ("max_70k_delay", "Max Order 20/20 to 70 kHz, delay fitted", dict(f_hi=70000.0)),
    ("max_all_delay_origin", "Max Order 20/20 over all points, delay fitted, two zeros fixed at 0 Hz",
     dict(fixed_zeros=ORIGIN2)),
    # low orders, to read the dominant roots: the high-pass alone below 20 kHz, then one or two poles at the top
    ("fixed_2_2_20k", "Fixed Order 2 poles and 2 zeros to 20 kHz, delay fitted",
     dict(mode="fixed", poles=2, zeros=2, f_hi=20000.0)),
    ("fixed_2_0o_20k", "Fixed Order 2 poles, two zeros fixed at 0 Hz, to 20 kHz, delay fitted",
     dict(mode="fixed", poles=2, zeros=0, fixed_zeros=ORIGIN2, f_hi=20000.0)),
    ("fixed_3_1o_20k", "Fixed Order 3 poles and 1 zero, two zeros fixed at 0 Hz, to 20 kHz, delay fitted",
     dict(mode="fixed", poles=3, zeros=1, fixed_zeros=ORIGIN2, f_hi=20000.0)),
    ("fixed_3_0o_50k", "Fixed Order 3 poles, two zeros fixed at 0 Hz, to 50 kHz, delay fitted",
     dict(mode="fixed", poles=3, zeros=0, fixed_zeros=ORIGIN2, f_hi=50000.0)),
    ("fixed_4_0o_50k", "Fixed Order 4 poles, two zeros fixed at 0 Hz, to 50 kHz, delay fitted",
     dict(mode="fixed", poles=4, zeros=0, fixed_zeros=ORIGIN2, f_hi=50000.0)),
    ("fixed_3_0o_all", "Fixed Order 3 poles, two zeros fixed at 0 Hz, over all points, delay fitted",
     dict(mode="fixed", poles=3, zeros=0, fixed_zeros=ORIGIN2)),
]


def expand(lst):
    """[real, imaginary] pairs, a complex one standing for its pair, as the full list (pzfit_reference.expand_compact)."""
    out = []
    for re, im in lst:
        out += [complex(re, abs(im)), complex(re, -abs(im))] if im else [complex(re, 0.0)]
    return out


def deviations(req, rep):
    """The fit against the measurement: the model K prod(jf - z) / prod(jf - p) exp(-j 2 pi f T) (plan Eq. 449) at the
    measured points, as gain (dB) and phase (degrees) differences, inside the fit's region and above it."""
    f = np.array(req["f"], float)
    h = np.array(req["re"], float) + 1j * np.array(req["im"], float)
    s = 1j * f
    m = rep["gain"] * np.exp(-2j * np.pi * f * rep["delay"])
    for z in expand(rep["zeros"]):
        m = m * (s - z)
    for p in expand(rep["poles"]):
        m = m / (s - p)
    dg = 20 * np.log10(np.abs(m) / np.abs(h))
    dp = np.degrees(np.angle(m / h))
    inside = (f >= rep["f_lo"] * (1 - 1e-6)) & (f <= rep["f_hi"] * (1 + 1e-6))
    out = [f"  inside the region ({inside.sum()} points): gain off by at most {np.max(np.abs(dg[inside])):.4f} dB "
           f"(rms {np.sqrt(np.mean(dg[inside] ** 2)):.4f}), phase by at most {np.max(np.abs(dp[inside])):.3f} deg "
           f"(rms {np.sqrt(np.mean(dp[inside] ** 2)):.3f})"]
    for i in np.flatnonzero(~inside):
        out.append(f"  above the region at {f[i]:.1f} Hz: gain off by {dg[i]:+.3f} dB, phase by {dp[i]:+.2f} deg")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pzfit_check", help="the pzfit_check program of a gateway build")
    ap.add_argument("--request", default=str(ROOT / "notes" / "framework" / "research_records" / "pz_fit" / "local"
                                             / "loopback_o1i1_fit1_request.json"))
    ap.add_argument("--only", nargs="*", default=None, help="names of the cases to run (default: all)")
    args = ap.parse_args()
    src = Path(args.request)
    req = json.loads(src.read_text(encoding="utf-8"))
    print(f"request {src.name}: {len(req['f'])} points from {req['f'][0]:g} Hz to {req['f'][-1]:g} Hz; settings "
          f"{json.dumps(req['settings'])}")
    for name, what, change in CASES:
        if args.only and name not in args.only:
            continue
        r = dict(req, settings=dict(req["settings"], **change))
        rq, rp = src.with_name(f"refit_{name}_request.json"), src.with_name(f"refit_{name}_reply.json")
        rq.write_text(json.dumps(r), encoding="utf-8")
        t0 = time.perf_counter()
        p = subprocess.run([args.pzfit_check, "--reply", str(rq), str(rp)], capture_output=True, text=True)
        dt = time.perf_counter() - t0
        print(f"\n{what} ({name}): {dt:.2f} s, exit {p.returncode}")
        if p.returncode != 0:
            print(p.stdout + p.stderr)
            continue
        rep = json.loads(rp.read_text(encoding="utf-8"))
        if not rep.get("ok"):
            print(f"  error: {rep.get('error')}")
            continue
        print(f"  outcome {rep.get('why')}; {rep.get('free_poles')} poles and {rep.get('free_zeros')} zeros free; "
              f"chi2/nu {rep.get('chi2_nu'):.6g}; score {rep.get('score'):.6g}; {len(rep.get('steps') or [])} fits; "
              f"cancelled {rep.get('cancelled')}; points {rep.get('points')}; region {rep.get('f_lo')} to "
              f"{rep.get('f_hi')} Hz")
        print(f"  gain K {rep.get('gain'):.9g}; delay {rep.get('delay'):.6g} s; Es {rep.get('es_db'):.2f} dB; "
              f"Ns {rep.get('ns_db'):.2f} dB")
        for k, (root, fixed) in enumerate(zip(rep.get("poles") or [], rep.get("pole_fixed") or [])):
            print(f"  pole {k + 1}: {root_text(root)}{' (fixed)' if fixed else ''}")
        for k, (root, fixed) in enumerate(zip(rep.get("zeros") or [], rep.get("zero_fixed") or [])):
            print(f"  zero {k + 1}: {root_text(root)}{' (fixed)' if fixed else ''}")
        print("  steps (poles, zeros, score): " + "; ".join(f"{s[0]}/{s[1]} {s[2]:.4g}" for s in rep.get("steps")))
        print(deviations(r, rep))


if __name__ == "__main__":
    main()
