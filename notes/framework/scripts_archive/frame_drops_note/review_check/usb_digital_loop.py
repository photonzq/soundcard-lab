"""Digital-loop alignment in the saved usbmon windows of pcap_slip2.py (claim 3 of the review check).

Played digital channel: out_samples[:, 1] (OUT channel 3, what the host submitted for output 3).
Returned digital channel: in_samples[:, 1] (IN channel 3, the device's digital loop of output 3).

For each window the script
  1. finds the runs of 8 or more exact zeros in the returned channel (start index, length) and the exact zeros of the
     played channel (the tone's zero phase), and the URB that holds the first zero of the run;
  2. tries every shift s (IN index = OUT index + s) over the part before the zero run and over the part after it, and
     reports, for each shift that matches, the largest |returned - played| over the overlap, with the number of
     samples compared; it reports the shifts modulo 192 and whether shifts that differ by whole tone periods give
     identical residuals (then only the shift modulo 192 is known from the tone);
  3. tests sample conservation: whether the first sample after the run equals the played sample that follows the
     last one before the run;
  4. checks whether the played tone is exactly periodic over 192 frames (the condition under which the delay is known
     only modulo 192), and the residual's sign pattern (truncation or rounding to 24 bits).

    python usb_digital_loop.py <usb_2.pcap.window.npz> [<usb_4.pcap.window.npz> ...]

Arguments: one or more window files. Nothing is written."""
import sys
from pathlib import Path

import numpy as np

PER = 192  # tone period in frames: 1 kHz at 192 kHz


def runs_of_zeros(x, minlen=8):
    z = (x == 0).astype(np.int8)
    idx = np.flatnonzero(np.diff(np.concatenate([[0], z, [0]])))
    return [(int(a), int(b - a)) for a, b in zip(idx[::2], idx[1::2]) if b - a >= minlen]


def residuals(out, inn, lo, hi, smax):
    """For shifts s in [0, smax): max |inn[i] - out[i-s]| over i in [lo, hi) with 0 <= i-s < len(out)."""
    res = {}
    for s in range(smax):
        i0 = max(lo, s)
        i1 = min(hi, len(out) + s)
        if i1 - i0 < PER:  # demand at least one whole period of overlap
            continue
        d = inn[i0:i1].astype(np.float64) - out[i0 - s:i1 - s].astype(np.float64)
        res[s] = (float(np.abs(d).max()), i1 - i0, d)
    return res


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    for path in sys.argv[1:]:
        z = np.load(path)
        out = z["out_samples"][:, 1]
        inn = z["in_samples"][:, 1]
        in_t = z["in_t"]
        t_slip = float(z["t_slip"])
        print(f"=== {Path(path).name}: OUT {len(out)} frames, IN {len(inn)} frames")
        runs = runs_of_zeros(inn)
        print(f"  runs of >= 8 exact zeros in the returned channel 3: {runs}")
        r0, rn = runs[0]
        print(f"  first zero at IN window index {r0} = {r0 // PER} whole URBs of 192 + {r0 % PER}; "
              f"= packet {(r0 % PER) // 24} (0-based) of that URB + {(r0 % PER) % 24} frames; run length {rn}")
        # which URB (by time) holds the first zero
        print(f"  completion time of the URB holding the first zero, relative to t_slip: "
              f"{(in_t[r0] - t_slip) * 1e3:+.4f} ms; IN URBs completed before it inside the window: "
              f"{len(np.unique(in_t[in_t < in_t[r0]]))}")
        ozeros = np.flatnonzero(out == 0)
        print(f"  exact zeros of the played channel 3 (window indices mod 192): {sorted(set((ozeros % PER).tolist()))}"
              f"; rising zero crossings at window index mod 192 = "
              f"{sorted(set([int(i % PER) for i in ozeros if i + 1 < len(out) and out[i + 1] > 0]))}")
        izeros = np.flatnonzero(inn == 0)
        iz_out = [int(i) for i in izeros if not (r0 <= i < r0 + rn)]
        print(f"  exact zeros of the returned channel 3 outside the run (window index mod 192): "
              f"{sorted(set([i % PER for i in iz_out]))}")
        # exact periodicity of the played tone
        dper = out[PER:].astype(np.float64) - out[:-PER].astype(np.float64)
        print(f"  played tone exactly periodic over 192 frames inside the window: max |out[i+192]-out[i]| = "
              f"{np.abs(dper).max():.3g}")
        dper_in_pre = inn[PER:r0].astype(np.float64) - inn[:r0 - PER].astype(np.float64)
        print(f"  returned tone before the run periodic: max |in[i+192]-in[i]| = {np.abs(dper_in_pre).max():.3g}")
        smax = min(len(inn), len(out) + PER * 2)
        for label, lo, hi in (("before the run", 0, r0), ("after the run", r0 + rn, len(inn))):
            res = residuals(out, inn, lo, hi, smax)
            best = min(v[0] for v in res.values())
            good = sorted(s for s, v in res.items() if v[0] < 1e-6)
            print(f"  {label}: IN indices [{lo}, {hi}); shifts with max residual < 1e-6: {good}; "
                  f"shifts mod 192: {sorted(set(s % PER for s in good))}; best residual {best:.4g}")
            for s in good:
                m, n, d = res[s]
                print(f"      shift {s:5d}: max |in - out| = {m:.4g} FS over {n} samples; residual sign: "
                      f"{int((d > 0).sum())} positive, {int((d < 0).sum())} negative, {int((d == 0).sum())} exact; "
                      f"in units of 2^-24 FS: max {m * 2 ** 24:.3f}")
            # second best shift class (to show the match is unique modulo 192)
            others = sorted((v[0], s) for s, v in res.items() if s % PER not in set(x % PER for x in good))
            if others:
                print(f"      best residual of any other shift modulo 192: {others[0][0]:.4g} at shift {others[0][1]}")
        # sample conservation across the run, with the shift before (s_b) and after (s_a), smallest admissible
        res_b = residuals(out, inn, 0, r0, smax)
        res_a = residuals(out, inn, r0 + rn, len(inn), smax)
        sb = min(s for s, v in res_b.items() if v[0] < 1e-6)
        sa = min(s for s, v in res_a.items() if v[0] < 1e-6)
        last_played = r0 - 1 - sb  # OUT index of the last sample returned before the run (with shift sb)
        first_after = r0 + rn - sa  # OUT index of the first sample returned after the run (with shift sa)
        print(f"  smallest matching shift before {sb} (mod 192 = {sb % PER}), after {sa} (mod 192 = {sa % PER}); "
              f"after - before = {sa - sb} (mod 192 = {(sa - sb) % PER})")
        print(f"  with these shifts: last sample before the run = OUT index {last_played}, first sample after the run "
              f"= OUT index {first_after}; consecutive (no sample lost or repeated) if the shifts differ by the run "
              f"length {rn} plus a multiple of 192: {(sa - sb - rn) % PER == 0}")
        print(f"  OUT index of the first silent slot (r0 - shift before) for each matching shift: "
              f"{[r0 - s for s in sorted(s for s, v in res_b.items() if v[0] < 1e-6)]}")
        print(f"  (r0 - 182) mod 192 = {(r0 - 182) % PER}; (r0 + {rn} - 38) mod 192 = {(r0 + rn - 38) % PER}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
