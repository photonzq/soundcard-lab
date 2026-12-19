"""Places the slip of each saved usbmon window (pcap_slip2.py) against the URB sequence (claims 4 and 5 of the review
check).

The windows hold, per frame, the OUT URB submission time and the IN URB completion time, and both windows start at
the same frame of their stream (out_first_frame == in_first_frame), so OUT URB j of a window carries the same frame
numbers as IN URB j. With the digital loop delay D = IN index - OUT index of the same sample (known from the tone
only as 182 + 192 k), the first silent slot of the playback is OUT index r0 - D, the first sample of OUT URB
(r0 - D) / 192. The script prints, for k = 0 to 4, that URB, its submission time relative to t_slip and its lateness
against the 1 ms grid of the IN completions (the grid is placed so that the earliest completion has zero latency),
and whether it is the URB that was submitted late. It also prints the IN completion latency of every URB, which IN
URBs and packets hold the zero run, the time from each OUT submission to the completion of the IN URB that returns
that OUT URB's first sample for each k, and the analog loop's phase delay modulo 192 (channel 1 of both directions,
before and after the run), to compare with the tone-start offset that pcap_slip2.py wrote into <capture>.wire.json
from channel 1 (the analog loop on the capture side), when that file lies beside the window.

    python usb_slip_vs_urbs.py <usb_2.pcap.window.npz> [<usb_4.pcap.window.npz> ...]

Arguments: one or more window files; <name>.wire.json is looked for beside each (optional). Nothing is written."""
import json
import sys
from pathlib import Path

import numpy as np

PER = 192
PKT = 24


def events(t):
    edges = np.flatnonzero(np.diff(t) != 0) + 1
    st = np.concatenate([[0], edges])
    return st, t[st]


def zero_run(x, minlen=8):
    z = (x == 0).astype(np.int8)
    idx = np.flatnonzero(np.diff(np.concatenate([[0], z, [0]])))
    for a, b in zip(idx[::2], idx[1::2]):
        if b - a >= minlen:
            return int(a), int(b - a)
    return None, 0


def phase_delay(out, inn, lo, hi):
    """Delay D modulo 192 (fractional) with inn[n] ~ g out[n - D], from the 1 kHz components over whole periods of
    [lo, hi) of both (same absolute frame numbering); also the gain magnitude."""
    n0 = lo + (-lo) % PER
    n1 = n0 + ((hi - n0) // PER) * PER
    n = np.arange(n0, n1)
    e = np.exp(-2j * np.pi * n / PER)
    zo = np.sum(out[n0:n1].astype(np.float64) * e)
    zi = np.sum(inn[n0:n1].astype(np.float64) * e)
    r = zi / zo
    d = (-np.angle(r) * PER / (2 * np.pi)) % PER
    return d, abs(r), (n1 - n0) // PER


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    for path in sys.argv[1:]:
        z = np.load(path)
        t_slip = float(z["t_slip"])
        so, to = events(z["out_t"])
        si, ti = events(z["in_t"])
        assert int(z["out_first_frame"]) == int(z["in_first_frame"])
        inn3 = z["in_samples"][:, 1]
        r0, rn = zero_run(inn3)
        print(f"=== {Path(path).name}: zero run at IN index {r0}, {rn} frames; OUT URBs {len(to)}, IN URBs {len(ti)}")
        # IN completion grid: completions at g + m ms; choose g so that the smallest latency is zero
        m = np.round((ti - t_slip) * 1e3).astype(int)  # nominal ms index relative to t_slip
        frac = (ti - t_slip) * 1e3 - m
        g = frac.min()
        lat_in = (frac - g) * 1e3  # us
        print(f"  IN completion latency against a 1 ms grid (us; grid offset {g * 1e3:+.1f} us from t_slip):")
        print("     " + ", ".join(f"#{j}:{lat_in[j]:.0f}" for j in range(len(ti))))
        mo = np.round((to - t_slip) * 1e3 - g).astype(int)
        lat_out = ((to - t_slip) * 1e3 - g - mo) * 1e3
        print("  OUT submission time after the same grid point (us): "
              + ", ".join(f"#{j}:{lat_out[j]:.0f}" for j in range(len(to))))
        late = int(np.argmax(lat_out))
        print(f"  most delayed OUT submission: URB #{late} at {(to[late] - t_slip) * 1e3:+.4f} ms of t_slip, "
              f"{lat_out[late]:.0f} us after its grid point; most delayed IN completion: URB #{int(np.argmax(lat_in))}")
        # the zero run in IN URBs and packets
        for a in (r0, r0 + rn - 1):
            u, o = divmod(a, PER)
            print(f"  IN index {a}: IN URB #{u} (completed {(ti[u] - t_slip) * 1e3:+.4f} ms), packet {o // PKT} of 8, "
                  f"frame {o % PKT} of 24")
        # candidate loop delays
        print("  k, D = 182+192k, first silent OUT slot r0-D, its OUT URB #, submitted (ms of t_slip), lateness (us), "
              "is it the most delayed URB, OUT-submission-to-IN-completion round trip of URB #(10-k)")
        for k in range(0, 5):
            D = 182 + PER * k
            p = r0 - D
            if p < 0:
                print(f"     k={k}: D={D}: slot {p} lies before the window")
                continue
            uo, off = divmod(p, PER)
            rt = (ti[uo + k] - to[uo]) * 1e3 if uo + k < len(ti) else float("nan")
            causal = "impossible: the IN URB that returns it completed before the OUT URB was submitted" \
                if ti[uo + k] < to[uo] else ""
            print(f"     k={k}: D={D:4d}: slot {p:4d} = OUT URB #{uo} + {off}; submitted {(to[uo] - t_slip) * 1e3:+.4f};"
                  f" lateness {lat_out[uo]:+.0f} us; most delayed: {uo == late}; round trip {rt:.4f} ms {causal}")
        # analog loop phase delay (channel 1)
        out1 = z["out_samples"][:, 0]
        in1 = z["in_samples"][:, 0]
        out3 = z["out_samples"][:, 1]
        for lab, lo, hi in (("before the run", 0, r0), ("after the run", r0 + rn + PER, len(in1))):
            hi_o = min(hi, len(out1))
            da, ga, nc = phase_delay(out1[:hi_o], in1[:hi_o], lo, hi_o)
            dd, gd, _ = phase_delay(out3[:hi_o], inn3[:hi_o], lo, hi_o)
            print(f"  {lab}: analog loop (ch 1) delay mod 192 = {da:.3f} frames (gain {ga:.5f}, {nc} periods); "
                  f"digital loop (ch 3) delay mod 192 = {dd:.3f} (gain {gd:.6f})")
        wj = Path(str(path).replace(".window.npz", ".wire.json"))
        if wj.exists():
            w = json.loads(wj.read_text())
            o0, i0 = w["out"]["tone_from_frame"], w["in"]["tone_from_frame"]
            print(f"  {wj.name}: tone start (first |x| > 1e-3 on channel 1) OUT frame {o0}, IN frame {i0}: "
                  f"offset {i0 - o0} frames (mod 192 = {(i0 - o0) % PER}); digital minus analog loop delay "
                  f"= 182 + 192k - {i0 - o0} = " + ", ".join(f"k={k}: {182 + PER * k - (i0 - o0)}" for k in range(1, 5)))
            print(f"     totals in the capture: OUT {w['out']['frames']} frames, IN {w['in']['frames']} frames "
                  f"(IN - OUT = {w['in']['frames'] - w['out']['frames']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
