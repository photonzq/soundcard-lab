"""Bit-level and per-cycle detail of the loops in the saved usbmon windows of pcap_slip2.py (claims 3 and 5).

1. Granularity of the returned digital loop (IN channel 3): whether its samples are whole multiples of 2^-23 FS
   (24-bit samples) and whether returned = played truncated to that grid (floor), using the shift found by
   usb_digital_loop.py (182 before the run, 38 after, modulo 192; the played tone is 192-periodic).
2. Per-cycle demodulation of both loops (channel 1 analog, channel 3 digital) on the IN side, cycle by cycle over
   192-frame blocks aligned to the window, printing amplitude and phase relative to the median of the blocks before
   the run: any block other than the run's that departs would mark a gap or glitch in the IN stream.
3. The played channels: whether OUT channel 1 equals OUT channel 3 sample for sample.

    python usb_loop_detail.py <usb_2.pcap.window.npz> [<usb_4.pcap.window.npz> ...]

Arguments: one or more window files. Nothing is written."""
import sys
from pathlib import Path

import numpy as np

PER = 192


def zero_run(x, minlen=8):
    z = (x == 0).astype(np.int8)
    idx = np.flatnonzero(np.diff(np.concatenate([[0], z, [0]])))
    for a, b in zip(idx[::2], idx[1::2]):
        if b - a >= minlen:
            return int(a), int(b - a)
    return None, 0


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    for path in sys.argv[1:]:
        z = np.load(path)
        out1 = z["out_samples"][:, 0].astype(np.float64)
        out3 = z["out_samples"][:, 1].astype(np.float64)
        in1 = z["in_samples"][:, 0].astype(np.float64)
        in3 = z["in_samples"][:, 1].astype(np.float64)
        r0, rn = zero_run(z["in_samples"][:, 1])
        print(f"=== {Path(path).name}: run at {r0}, {rn} frames")
        print(f"  OUT channel 1 equals OUT channel 3 sample for sample: {bool(np.array_equal(out1, out3))}")
        q23 = in3 * 2 ** 23
        q24 = in3 * 2 ** 24
        print(f"  returned ch 3 on the 2^-23 grid (24-bit): {bool(np.all(q23 == np.round(q23)))}; on the 2^-24 grid: "
              f"{bool(np.all(q24 == np.round(q24)))}")
        o23 = out3 * 2 ** 23
        print(f"  played ch 3 on the 2^-23 grid: {bool(np.all(o23 == np.round(o23)))}; played ch 3 sub-LSB part "
              f"(units of 2^-23): distinct values {np.unique(np.round((o23 - np.floor(o23)) * 64) / 64).size}")
        # returned vs floor(played) on the 24-bit grid, with the period-wrapped played tone
        per_out = out3[:PER]  # one period; the played tone is exactly 192-periodic in the window
        for lab, lo, hi, s in (("before", 0, r0, 182), ("after", r0 + rn, len(in3), 38)):
            i = np.arange(lo, hi)
            pl = per_out[(i - s) % PER]
            fl = np.floor(pl * 2 ** 23) / 2 ** 23
            rd = np.round(pl * 2 ** 23) / 2 ** 23
            print(f"  {lab} the run (shift {s} mod 192): returned == floor(played to 24 bits) for "
                  f"{int(np.sum(in3[i] == fl))}/{len(i)}; == round(played to 24 bits) for {int(np.sum(in3[i] == rd))}"
                  f"/{len(i)}; max |returned - played| = {np.abs(in3[i] - pl).max():.4g} FS = "
                  f"{np.abs(in3[i] - pl).max() * 2 ** 23:.4f} LSB of 24 bits")
            fl25 = np.floor(pl * 2 ** 24) / 2 ** 24
            rd25 = np.round(pl * 2 ** 24) / 2 ** 24
            tz25 = np.trunc(pl * 2 ** 24) / 2 ** 24
            bad = np.flatnonzero(in3[i] != fl25)
            print(f"     on the 2^-24 grid (25 bits): returned == floor for {len(i) - len(bad)}/{len(i)}, == round for "
                  f"{int(np.sum(in3[i] == rd25))}/{len(i)}, == truncation toward zero for "
                  f"{int(np.sum(in3[i] == tz25))}/{len(i)}; played values where floor fails (units of 2^-24, "
                  f"fraction part): {sorted(set(np.round((pl[bad] * 2 ** 24) % 1, 4).tolist()))[:8]}")
        # per-cycle demodulation of the IN loops, blocks aligned to the window
        nb = len(in3) // PER
        k = np.arange(PER)
        e = np.exp(-2j * np.pi * k / PER)
        rows = []
        for b in range(nb):
            seg1 = in1[b * PER:(b + 1) * PER]
            seg3 = in3[b * PER:(b + 1) * PER]
            rows.append((2 * np.sum(seg1 * e) / PER, 2 * np.sum(seg3 * e) / PER))
        rows = np.array(rows)
        pre = [b for b in range(nb) if (b + 1) * PER <= r0]
        post = [b for b in range(nb) if b * PER >= r0 + rn]
        for ch, name in ((0, "analog ch 1"), (1, "digital ch 3")):
            ref = np.median(np.angle(rows[pre, ch] * np.conj(rows[pre[0], ch]))) + np.angle(rows[pre[0], ch])
            amp_ref = np.median(np.abs(rows[pre, ch]))
            ph = np.angle(rows[:, ch] * np.exp(-1j * ref))  # rad, relative to the pre-run median
            frames = -ph * PER / (2 * np.pi)
            print(f"  {name}: per-block amplitude / median and delay change (frames) vs the blocks before the run:")
            print("     " + "; ".join(f"#{b}:{abs(rows[b, ch]) / amp_ref:.4f}/{frames[b]:+.2f}" for b in range(nb)))
            sp = np.std(frames[pre]) if len(pre) > 1 else float('nan')
            spo = np.std(frames[post]) if len(post) > 1 else float('nan')
            print(f"     spread of the delay over the blocks before: {sp:.3g} frames; after: {spo:.3g} frames; "
                  f"mean after - before: {np.mean(frames[post]) - np.mean(frames[pre]):+.3f} frames")
    return 0


if __name__ == "__main__":
    sys.exit(main())
