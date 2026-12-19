"""URB event intervals in the saved usbmon windows of pcap_slip2.py (claim 1 of the review check).

The OUT times in a window are the submission events ('S') of the playback endpoint 0x01, the IN times the completion
events ('C') of the capture endpoint 0x81, one time per URB (all frames of a URB carry it). The times are usbmon's
microsecond stamps stored as float64 differences of epoch times, so each interval is a whole number of microseconds
to within 0.24 us; the script prints both the raw and the rounded value.

For each window it prints every OUT submission interval and every IN completion interval with the time of the
interval's end relative to t_slip (the completion of the IN URB that holds the first zero of the run), the median,
the longest with its neighbours, the counts above 1.1, 1.2 and 1.3 ms and where they lie, the delay of each OUT
submission after the latest IN completion, and the chance that the longest interval of a window would lie at least
as close to the slip as observed if its position among the window's intervals were random (per window, both windows
jointly, and Fisher's combination of the two).

    python usb_intervals.py <usb_2.pcap.window.npz> [<usb_4.pcap.window.npz> ...]

Arguments: one or more window files. Nothing is written."""
import math
import sys
from pathlib import Path

import numpy as np


def events(t):
    edges = np.flatnonzero(np.diff(t) != 0) + 1
    return t[np.concatenate([[0], edges])]


def describe(name, tt, t_slip, label):
    dt = np.diff(tt) * 1e6  # us
    dti = np.round(dt).astype(int)
    ends = (tt[1:] - t_slip) * 1e3  # ms, time of each interval's end relative to t_slip
    print(f"  {label}: {len(tt)} events, {len(dt)} intervals; events from {(tt[0] - t_slip) * 1e3:+.4f} to "
          f"{(tt[-1] - t_slip) * 1e3:+.4f} ms of t_slip (span {(tt[-1] - tt[0]) * 1e3:.4f} ms)")
    print("     intervals (us, rounded) with the end time relative to t_slip (ms):")
    print("     " + "; ".join(f"{d} @ {e:+.3f}" for d, e in zip(dti, ends)))
    k = int(np.argmax(dt))
    print(f"     median {np.median(dt) / 1e3:.4f} ms (rounded intervals: {np.median(dti) / 1e3:.4f} ms); mean "
          f"{dt.mean() / 1e3:.4f} ms; std {dt.std(ddof=1):.1f} us")
    prev = f"{dt[k - 1] / 1e3:.4f}" if k > 0 else "none (first)"
    nxt = f"{dt[k + 1] / 1e3:.4f}" if k + 1 < len(dt) else "none (last)"
    print(f"     longest {dt[k] / 1e3:.4f} ms (raw), {dti[k]} us rounded, interval #{k} ending at {ends[k]:+.4f} ms; "
          f"preceding {prev} ms, following {nxt} ms")
    srt = np.sort(dt)[::-1]
    print(f"     five longest (us): {np.round(srt[:5]).astype(int).tolist()}; five shortest (us): "
          f"{np.round(np.sort(dt)[:5]).astype(int).tolist()}")
    for thr in (1100, 1200, 1300):
        sel = np.flatnonzero(dt > thr)
        print(f"     intervals > {thr / 1e3:.1f} ms: {len(sel)}"
              + (" at ends " + ", ".join(f"{ends[i]:+.3f} ms ({dti[i]} us)" for i in sel) if len(sel) else ""))
    # sum of deviations from 1 ms over the intervals around the longest: does the timing catch up?
    if 0 < k < len(dt) - 1:
        print(f"     longest + following = {(dt[k] + dt[k + 1]) / 1e3:.4f} ms; preceding + longest + following = "
              f"{(dt[k - 1] + dt[k] + dt[k + 1]) / 1e3:.4f} ms")
    return dt, ends, k


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    pvals = []
    for path in sys.argv[1:]:
        z = np.load(path)
        t_slip = float(z["t_slip"])
        to = events(z["out_t"])
        ti = events(z["in_t"])
        print(f"=== {Path(path).name}: t_slip = {t_slip:.6f} s of the capture")
        dto, endo, ko = describe(path, to, t_slip, "OUT submissions (S, ep 0x01)")
        dti, endi, ki = describe(path, ti, t_slip, "IN completions (C, ep 0x81)")
        # each OUT submission after the latest IN completion
        lag = []
        for t in to:
            prev = ti[ti <= t]
            lag.append((t - prev[-1]) * 1e6 if len(prev) else float("nan"))
        lag = np.array(lag)
        print(f"  OUT submission after the latest IN completion (us): {np.round(lag, 1).tolist()}")
        print(f"     median {np.nanmedian(lag):.1f} us, max {np.nanmax(lag):.1f} us")
        # the long OUT interval against the IN completions
        t_end = to[ko + 1]
        print(f"  end of the longest OUT interval relative to t_slip: {(t_end - t_slip) * 1e3:+.4f} ms; relative to "
              f"the IN completion just before it: {(t_end - ti[ti <= t_end][-1]) * 1e3:+.4f} ms; the longest IN "
              f"interval ends at {endi[ki]:+.4f} ms of t_slip")
        # chance that the longest interval would be at least this close to the slip at a random position
        d_obs = abs(endo[ko])
        n_close = int(np.sum(np.abs(endo) <= d_obs + 1e-9))
        p_disc = n_close / len(dto)
        span = to[-1] - to[1]  # range over which interval ends can lie
        lo, hi = (to[1] - t_slip) * 1e3, (to[-1] - t_slip) * 1e3
        cover = (min(hi, d_obs) - max(lo, -d_obs)) / (hi - lo)
        print(f"  random-position chance (OUT): {n_close} of {len(dto)} interval ends lie within {d_obs:.4f} ms of the "
              f"slip -> p = {p_disc:.3f}; continuous over the ends' range [{lo:+.3f}, {hi:+.3f}] ms: p = {cover:.3f}")
        # one-sided: the end lies before t_slip and no farther than observed (chosen after seeing the data)
        n_before = int(np.sum((endo < 0) & (endo >= -d_obs - 1e-9)))
        cover1 = (min(0.0, hi) - max(lo, -d_obs)) / (hi - lo)
        print(f"     one-sided (end before the slip, no farther than observed): {n_before} of {len(dto)} -> p = "
              f"{n_before / len(dto):.3f}; continuous p = {cover1:.3f}")
        # the same for the IN completions
        di_obs = abs(endi[ki])
        n_close_i = int(np.sum(np.abs(endi) <= di_obs + 1e-9))
        print(f"  random-position chance (IN): {n_close_i} of {len(dti)} interval ends lie within {di_obs:.4f} ms of the "
              f"slip -> p = {n_close_i / len(dti):.3f}")
        pvals.append((p_disc, cover, n_before / len(dto), cover1))
    if len(pvals) >= 2:
        for j, name in ((0, "discrete"), (1, "continuous"), (2, "one-sided discrete"), (3, "one-sided continuous")):
            ps = [p[j] for p in pvals]
            prod = float(np.prod(ps))
            # Fisher: P(p1*p2 <= c) for two independent uniforms = c (1 - ln c)
            fisher = prod * (1 - math.log(prod)) if len(ps) == 2 else float("nan")
            print(f"=== combined ({name}): product of the per-window chances {prod:.4f} (both at least as close as "
                  f"each observed); chance that the product is this small or smaller: {fisher:.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
