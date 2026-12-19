"""Inventory of the saved usbmon windows written by scripts_archive/e2x2_rate/pcap_slip2.py.

For each window file (<capture>.pcap.window.npz) it lists every array with its shape, dtype and range, then rebuilds
the transfer (URB) structure that the per-frame times carry. pcap_slip2.py gives every frame of a URB the URB's one
event time (OUT: the submission event 'S' of endpoint 0x01; IN: the completion event 'C' of endpoint 0x81), so a run
of equal times is one URB, unless two URBs share a microsecond time stamp. The script prints, per direction:
the number of URBs, the frames per URB, where the window's index 0 lies (the first URB's size tells whether a whole
URB was kept), whether the times are whole microseconds after removing the float64 rounding of the epoch times, and
the window's time span relative to t_slip.

    python usb_window_inventory.py <usb_2.pcap.window.npz> [<usb_4.pcap.window.npz> ...]

Arguments: one or more window files. Nothing is written."""
import sys
from pathlib import Path

import numpy as np


def urb_groups(t):
    """Start indices and sizes of the runs of equal time stamps (one run per URB event)."""
    edges = np.flatnonzero(np.diff(t) != 0) + 1
    starts = np.concatenate([[0], edges])
    ends = np.concatenate([edges, [len(t)]])
    return starts, ends - starts, t[starts]


def describe(path):
    z = np.load(path)
    print(f"=== {Path(path).name}")
    for k in z.files:
        a = z[k]
        if a.ndim == 0:
            print(f"  {k:16s} shape ()        dtype {a.dtype}  value {a.item()!r}")
        else:
            print(f"  {k:16s} shape {str(a.shape):12s} dtype {a.dtype}  min {a.min():.9g}  max {a.max():.9g}")
    t_slip = float(z["t_slip"])
    for d in ("out", "in"):
        t = z[f"{d}_t"]
        s = z[f"{d}_samples"]
        starts, sizes, tt = urb_groups(t)
        us = (tt - tt[0]) * 1e6
        dev = np.abs(us - np.round(us))
        print(f"  {d.upper()}: {len(t)} frames = {len(t) / 192000 * 1e3:.3f} ms of samples, {len(starts)} URB events; "
              f"first frame of the whole stream kept: {int(z[f'{d}_first_frame'])}")
        print(f"     frames per URB (size: count) {dict(zip(*np.unique(sizes, return_counts=True)))}")
        print(f"     sizes in order: {sizes.tolist()}")
        print(f"     URB start indices: {starts.tolist()}")
        print(f"     event times relative to t_slip (ms): first {(tt[0] - t_slip) * 1e3:+.4f}, last "
              f"{(tt[-1] - t_slip) * 1e3:+.4f}; span of events {(tt[-1] - tt[0]) * 1e3:.4f} ms")
        print(f"     largest deviation of event times from whole microseconds (relative to the first): "
              f"{dev.max():.3f} us")
        print(f"     samples: column 0 = channel 1, column 1 = channel 3; |x| max {np.abs(s).max(axis=0)}; exact zeros "
              f"per column {(s == 0).sum(axis=0).tolist()}")
        # monotonic?
        print(f"     times non-decreasing: {bool(np.all(np.diff(t) >= 0))}")
    return z


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    for p in sys.argv[1:]:
        describe(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
