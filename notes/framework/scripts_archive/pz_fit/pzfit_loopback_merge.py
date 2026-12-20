"""The E2x2 analog loop's three stepped runs (pzfit_loopback_live.py) put together and fitted without the engine or the
gateway (framework_plan.md, Section 111):

1. The second session's runs (0.5 to 20 Hz, and 60 to 95.9 kHz) took the alignment of that session's pilot run, and
   the loop's delay then changed by one USB packet (24 frames at 192 kHz; the E2x2's slips, plan Sections 69 to 72):
   their phase carries a delay of about -24 frames. The delay is estimated from where they overlap the first
   session's run (the phase difference against frequency, least squares through the origin; the denser run
   interpolated in log f at the other's points), the runs are re-referenced to the first session's alignment (shifted
   by the difference of the two sessions' offsets), and what is left of the difference in the overlaps is printed.
2. One measurement: the second session's points below 2 Hz, the first session's from 2 Hz to 59 kHz and the second
   session's from 60 kHz up, each point's SNR as measured.
3. The fits, each answered by `pzfit_check --reply` as the gateway answers it: Max Order with the floor of Eq. 459 at
   0 and at 1e-3 over several regions, and Fixed Order for the high-pass alone; each with its roots and its
   deviation from the measurement inside and above its region.

    python pzfit_loopback_merge.py PZFIT_CHECK [--dir DIR] [--only NAME ...]

DIR holds the runs (default ../../research_records/pz_fit/local/, as pzfit_loopback_live.py writes them: the first
session's loopback_o1i1_stepped.json, the second's loopback_o1i1_band1_stepped.json and _band2_stepped.json); the
merged measurement is written there as loopback_o1i1_merged.json, and each case's request and reply beside it."""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pzfit_loopback_live import ROOT, SNR_ROW, fit_data, root_text  # noqa: E402
from pzfit_loopback_refit import ORIGIN2, deviations  # noqa: E402

RATE = 192000.0
PACKET = 24.0  # frames in one USB high-speed packet (125 us) at 192 kHz
ORIGIN3 = ORIGIN2 + [[0.0, 0.0]]
ORIGIN4 = ORIGIN3 + [[0.0, 0.0]]
BASE = dict(mode="max", poles=20, zeros=20, test="chi2", k=3, s0=2, weights="snr", floor=0, delay_mode="fitted",
            delay=0, f_lo=None, f_hi=None, cancel=False, fixed_poles=[], fixed_zeros=[])
CASES = [
    ("m_max_50k", "Max Order to 50 kHz, floor 0", dict(f_hi=50000.0)),
    ("m_max_50k_fl3", "Max Order to 50 kHz, floor 1e-3", dict(f_hi=50000.0, floor=1e-3)),
    ("m_max_86k_fl3", "Max Order to 86 kHz, floor 1e-3", dict(f_hi=86000.0, floor=1e-3)),
    ("m_max_all_fl3", "Max Order over all points, floor 1e-3", dict(floor=1e-3)),
    ("m_max_50k_fl2", "Max Order to 50 kHz, floor 1e-2", dict(f_hi=50000.0, floor=1e-2)),
    ("m_fixed_3_0o_1k", "Fixed Order 3 poles, three zeros fixed at 0 Hz, to 1 kHz",
     dict(mode="fixed", poles=3, zeros=0, fixed_zeros=ORIGIN3, f_hi=1000.0)),
    ("m_fixed_3_3_1k_fl3", "Fixed Order 3 poles and 3 zeros to 1 kHz, floor 1e-3",
     dict(mode="fixed", poles=3, zeros=3, f_hi=1000.0, floor=1e-3)),
    ("m_fixed_2_0o_1k", "Fixed Order 2 poles, two zeros fixed at 0 Hz, to 1 kHz",
     dict(mode="fixed", poles=2, zeros=0, fixed_zeros=ORIGIN2, f_hi=1000.0)),
    # three zeros at +a and +-ja are s^4 / (s + a) cut after its third power: a fourth pole below the band
    ("m_fixed_4_0o4_1k_fl3", "Fixed Order 4 poles, four zeros fixed at 0 Hz, to 1 kHz, floor 1e-3",
     dict(mode="fixed", poles=4, zeros=0, fixed_zeros=ORIGIN4, f_hi=1000.0, floor=1e-3)),
    ("m_fixed_4_0o4_1k", "Fixed Order 4 poles, four zeros fixed at 0 Hz, to 1 kHz, floor 0",
     dict(mode="fixed", poles=4, zeros=0, fixed_zeros=ORIGIN4, f_hi=1000.0)),
    ("m_max_50k_fl3_o4", "Max Order to 50 kHz, floor 1e-3, four zeros fixed at 0 Hz",
     dict(f_hi=50000.0, floor=1e-3, fixed_zeros=ORIGIN4)),
    ("m_max_all_fl3_o4", "Max Order over all points, floor 1e-3, four zeros fixed at 0 Hz",
     dict(floor=1e-3, fixed_zeros=ORIGIN4)),
]


def complex_of(res):
    rows = res["rows"]
    f = np.array(rows[0], float)
    h = 10 ** (np.array(rows[1], float) / 20) * np.exp(1j * np.radians(np.array(rows[2], float)))
    snr = np.array(rows[SNR_ROW], float)
    return f, h, snr


def overlap(fa, ha, fb, hb, lo, hi, sign):
    """Run b (the denser) interpolated in log f (gain and unwrapped phase) at run a's points from lo to hi, and the
    difference (second session minus first: sign +1 when a is the second session, -1 when b is). Returns (f, gain
    difference dB, phase difference degrees)."""
    sel = (fa >= max(lo, fb[0])) & (fa <= min(hi, fb[-1]))
    lf = np.log(fb)
    gb = np.interp(np.log(fa[sel]), lf, 20 * np.log10(np.abs(hb)))
    pb = np.interp(np.log(fa[sel]), lf, np.unwrap(np.angle(hb)))
    dg = 20 * np.log10(np.abs(ha[sel])) - gb
    dp = np.degrees(np.angle(np.exp(1j * (np.angle(ha[sel]) - pb))))
    return fa[sel], sign * dg, sign * dp


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pzfit_check", help="the pzfit_check program of a gateway build")
    ap.add_argument("--dir", default=str(ROOT / "notes" / "framework" / "research_records" / "pz_fit" / "local"))
    ap.add_argument("--only", nargs="*", default=None, help="names of the cases to run (default: all)")
    args = ap.parse_args()
    d = Path(args.dir)
    runs = [json.loads((d / n).read_text(encoding="utf-8")) for n in (
        "loopback_o1i1_stepped.json", "loopback_o1i1_band1_stepped.json", "loopback_o1i1_band2_stepped.json")]
    for name, r in zip(("first session, 2 Hz to 95 kHz", "second session, 0.5 to 20 Hz",
                        "second session, 60 to 95.9 kHz"), runs):
        print(f"{name}: run {r['run']}, {len(r['rows'][0])} points, offset {r['offset_frames']:.6f} frames, "
              f"level {r['level_dbfs']} dBFS")
    print(f"offsets of the two sessions differ by {runs[1]['offset_frames'] - runs[0]['offset_frames']:.6f} frames")
    f1, h1, s1 = complex_of(runs[0])
    shift = runs[1]["offset_frames"] - runs[0]["offset_frames"]  # frames: the second session's alignment re-referenced
    parts = []
    for k, (lo, hi) in ((1, (2.0, 20.0)), (2, (60000.0, 84000.0))):
        f2, h2, s2 = complex_of(runs[k])
        # the delay the second run carries, from its phase against the first's (least squares through the origin); the
        # top band wraps between points, so it is compared with one packet taken out and the packet added back
        out = PACKET if k == 2 else 0.0
        h2o = h2 * np.exp(-2j * np.pi * f2 * out / RATE)
        fo, dg, dp = overlap(f2, h2o, f1, h1, lo, hi, +1) if k == 1 else overlap(f1, h1, f2, h2o, lo, hi, -1)
        dp = dp + np.degrees(2 * np.pi * fo * out / RATE)
        tau = np.sum(np.radians(dp) * 2 * np.pi * fo) / np.sum((2 * np.pi * fo) ** 2)
        print(f"run {k + 1} against the first, {len(fo)} points from {fo[0]:.1f} to {fo[-1]:.1f} Hz: gain differs by "
              f"{np.min(dg):+.4f} to {np.max(dg):+.4f} dB; the phase as a delay of {-tau * RATE:+.4f} frames")
        hc = h2 * np.exp(-2j * np.pi * f2 * shift / RATE)
        fo, dg, dp = overlap(f2, hc, f1, h1, lo, hi, +1) if k == 1 else overlap(f1, h1, f2, hc, lo, hi, -1)
        for x, a, b in zip(fo, dg, dp):
            print(f"    re-referenced ({shift:.6f} frames), at {x:10.3f} Hz: gain {a:+.4f} dB, phase {b:+.3f} deg")
        parts.append((f2, hc, s2))
    (fa, ha, sa), (fb, hb, sb) = parts
    keep1, keep0, keep2 = fa < 2.0 * (1 - 1e-6), (f1 >= 2.0 * (1 - 1e-6)) & (f1 < 59000.0), fb >= 60000.0
    f = np.concatenate([fa[keep1], f1[keep0], fb[keep2]])
    h = np.concatenate([ha[keep1], h1[keep0], hb[keep2]])
    snr = np.concatenate([sa[keep1], s1[keep0], sb[keep2]])
    merged = {"rows": [list(f), list(20 * np.log10(np.abs(h))), list(np.degrees(np.angle(h)))]
              + [[None] * len(f)] * (SNR_ROW - 3) + [list(snr)],
              "note": "points below 2 Hz and from 60 kHz up: the second session's, re-referenced to the first "
                      f"session's alignment ({shift:.6f} frames)"}
    (d / "loopback_o1i1_merged.json").write_text(json.dumps(merged), encoding="utf-8")
    data = fit_data(merged)
    print(f"merged: {len(f)} points from {f[0]:g} Hz to {f[-1]:g} Hz ({keep1.sum()} below 2 Hz, {keep0.sum()} from "
          f"the first session, {keep2.sum()} from 60 kHz)")
    mid = (f > 300) & (f < 3000)
    g0 = float(np.median(20 * np.log10(np.abs(h[mid]))))
    g = 20 * np.log10(np.abs(h)) - g0
    i = int(np.argmax(g > -3.0))  # the first point within 3 dB from below
    lo3 = np.exp(np.interp(-3.0, [g[i - 1], g[i]], [np.log(f[i - 1]), np.log(f[i])]))
    j = int(len(g) - 1 - np.argmax(g[::-1] > -3.0))  # the last point within 3 dB from above
    hi3 = np.exp(np.interp(-3.0, [g[j + 1], g[j]], [np.log(f[j + 1]), np.log(f[j])]))
    print(f"mid-band gain {g0:.4f} dB; -3 dB at {lo3:.3f} Hz and {hi3:.1f} Hz (log interpolation between points)")
    lowest = np.argsort(f)[:3]
    slope = np.diff(g[lowest]) / np.diff(np.log2(f[lowest]))
    print(f"slope below 1 Hz: {', '.join(f'{x:.2f}' for x in slope)} dB per octave; phase at {f[0]:g} Hz "
          f"{np.degrees(np.angle(h[0])) % 360:.2f} deg (0 to 360)")
    top = f >= 88000
    print("top edge: " + "; ".join(f"{x:.0f} Hz {y:+.2f} dB" for x, y in zip(f[top], g[top])))
    if top.sum() >= 2:
        ft, gt = f[top][-2:], g[top][-2:]
        print(f"  last step: {(gt[1] - gt[0]) / np.log2(ft[1] / ft[0]):.1f} dB per octave")
    for name, what, change in CASES:
        if args.only and name not in args.only:
            continue
        req = dict(type="fra", action="fit", id=1, f=data["f"], re=data["re"], im=data["im"], snr_db=data["snr_db"],
                   settings=dict(BASE, **change))
        rq, rp = d / f"merged_{name}_request.json", d / f"merged_{name}_reply.json"
        rq.write_text(json.dumps(req), encoding="utf-8")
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
        print(f"  gain K {rep.get('gain'):.9g}; delay {rep.get('delay'):.6g} s ({rep.get('delay') * RATE:+.4f} frames)")
        for k, (root, fixed) in enumerate(zip(rep.get("poles") or [], rep.get("pole_fixed") or [])):
            print(f"  pole {k + 1}: {root_text(root)}{' (fixed)' if fixed else ''}")
        for k, (root, fixed) in enumerate(zip(rep.get("zeros") or [], rep.get("zero_fixed") or [])):
            print(f"  zero {k + 1}: {root_text(root)}{' (fixed)' if fixed else ''}")
        print("  steps (poles, zeros, score): " + "; ".join(f"{s[0]}/{s[1]} {s[2]:.4g}" for s in rep.get("steps")))
        print(deviations(req, rep))


if __name__ == "__main__":
    main()
