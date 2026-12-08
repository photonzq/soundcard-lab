"""Thresholds lowered for a noisy room (the user's decision, 2026-12-08): the gateway's offset acceptance ratio and the
offset check's minimum to 2.1, the lock-in check's PLL lock limit to 0.5 rad rms. Argument: the frontend folder."""
import sys

root = sys.argv[1]


def patch(rel, reps):
    path = f"{root}/{rel}"
    s = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in reps:
        old = old.replace("\n", nl)
        new = new.replace("\n", nl)
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: anchor found {s.count(old)} times: {old[:70]!r}")
        s = s.replace(old, new)
    open(path, "w", encoding="utf-8", newline="").write(s)
    print("patched", rel)


patch("gateway.py", [
    ('''DELTA_ACCEPT_RATIO = 3.0  # the peak over the next peak, at least''',
     '''# The peak over the next peak, at least. Lowered from 3 to 2.1 by the user's decision for a noisy room: through the room
# two measurements of one offset (1289.5 frames) had ratios 2.15 and 2.21, and two wrong ones 2.07 and 1.01; 2.1 still
# refuses those two, with little margin. A loopback cable gives ratios far above either.
DELTA_ACCEPT_RATIO = 2.1'''),
])

patch("checks/delta_end_to_end_check.py", [
    ('''        check_at_least("peak over the next peak", d["ratio"], 3.0)''',
     '''        check_at_least("peak over the next peak (the gateway's acceptance ratio)", d["ratio"], 2.1)'''),
])

patch("checks/lockin_end_to_end_check.py", [
    ('''                "channel": 0, "f_start": args.freq * 1.01, "bandwidth": 10.0, "lock_limit": 0.05,''',
     '''                # lock limit 0.5 rad rms: through a noisy room the phase error of a -57 dBFS tone stays between
                # 0.12 and 0.42 rad rms while the frequency is right (the user lowered it from 0.05)
                "channel": 0, "f_start": args.freq * 1.01, "bandwidth": 10.0, "lock_limit": 0.5,'''),
])
