"""Frame bookkeeping of the saved usbmon windows of pcap_slip2.py against the whole-capture summaries.

If every packet held 24 frames, every URB of 8 packets would start at a whole multiple of 192 frames of its stream;
each packet of 23 frames before a URB moves its start back by one frame. So -(first frame of the window) mod 192 is
the number of 23-frame packets before the window, modulo 192. The script compares it with the number expected at the
window's time from the capture's total of 23-frame packets (<capture>.slip.json, 552-byte packets) spread evenly over
the capture (length from the OUT frame total in <capture>.wire.json at the nominal rate), and prints the tone's phase
in absolute OUT frames (its first frame from wire.json and its rising zero in the window), which shows why the tone's
phase at a URB start differs by one frame between the windows.

    python usb_frame_bookkeeping.py <usb_2.pcap.window.npz> [<usb_4.pcap.window.npz> ...] [--rate 192000]

Arguments: window files; <name>.slip.json and <name>.wire.json are read from beside each. Nothing is written."""
import json
import sys
from pathlib import Path

import numpy as np

PER = 192


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    rate = 192000.0
    if "--rate" in sys.argv:
        rate = float(sys.argv[sys.argv.index("--rate") + 1])
        args = [a for a in args if a != sys.argv[sys.argv.index("--rate") + 1]]
    if not args:
        print(__doc__)
        return 1
    for path in args:
        z = np.load(path)
        base = str(path).replace(".window.npz", "")
        slip = json.loads(Path(base + ".slip.json").read_text())
        wire = json.loads(Path(base + ".wire.json").read_text())
        f0 = int(z["out_first_frame"])
        n23_mod = (-f0) % PER
        out_frames = wire["out"]["frames"]
        dur = out_frames / rate
        n23_total = slip["out"]["sizes_bytes"].get("552", 0)
        t_win = float(z["out_t"][0])
        expect = n23_total * t_win / dur
        print(f"=== {Path(path).name}: first frame {f0} (OUT and IN equal: {f0 == int(z['in_first_frame'])}); "
              f"-first frame mod 192 = {n23_mod} 23-frame packets before the window (mod 192)")
        print(f"     capture: {n23_total} OUT packets of 23 frames in {out_frames} frames = {dur:.3f} s; at an even rate "
              f"{expect:.1f} expected before {t_win:.3f} s")
        out3 = z["out_samples"][:, 1]
        rz = [int(i) for i in np.flatnonzero(out3 == 0) if i + 1 < len(out3) and out3[i + 1] > 0]
        tf = wire["out"]["tone_from_frame"]
        print(f"     tone: first OUT frame above 1e-3 = {tf} (mod 192 = {tf % PER}); rising zeros in the window at "
              f"index mod 192 = {sorted(set(i % PER for i in rz))} -> absolute OUT frame mod 192 = "
              f"{sorted(set((f0 + i) % PER for i in rz))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
