"""Thresholds for a noisy room, second step (the user's decision, 2026-12-08): the offset acceptance ratio 2.0 (the
measurements after an input reopen were right), the delay beyond the time stamps from -5 ms, the PLL frequency within
0.5 Hz, the end-to-end tone rises 12 dB and falls 10 dB. Argument: the frontend folder."""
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
    ('''# The peak over the next peak, at least. Lowered from 3 to 2.1 by the user's decision for a noisy room: through the room
# two measurements of one offset (1289.5 frames) had ratios 2.15 and 2.21, and two wrong ones 2.07 and 1.01; 2.1 still
# refuses those two, with little margin. A loopback cable gives ratios far above either.
DELTA_ACCEPT_RATIO = 2.1''',
     '''# The peak over the next peak, at least. Lowered from 3 to 2 by the user's decision for a noisy room: through the room
# correct measurements (each 5 to 9 ms beyond the time stamps, repeatable within 0.1 frame in one session) had ratios
# 2.07, 2.15, 2.21 and 3.62, and the one wrong measurement (668 ms before the time stamps) 1.01. A loopback cable gives
# ratios far above either.
DELTA_ACCEPT_RATIO = 2.0'''),
])

patch("checks/delta_end_to_end_check.py", [
    ('''        check_at_least("peak over the next peak (the gateway's acceptance ratio)", d["ratio"], 2.1)''',
     '''        check_at_least("peak over the next peak (the gateway's acceptance ratio)", d["ratio"], 2.0)'''),
    ('''        check("beyond the time stamps within 0 to 200 ms (1 = yes)", float(0.0 < outside < 200.0), 1.0, 0)''',
     '''        # from -5 ms: the coarse offset from the time stamps carries about a millisecond of uncertainty (one session
        # gave -1.1 ms, repeatably); a wrong peak lies hundreds of milliseconds away
        check("beyond the time stamps within -5 to 200 ms (1 = yes)", float(-5.0 < outside < 200.0), 1.0, 0)'''),
])

patch("checks/lockin_end_to_end_check.py", [
    ('''            check("PLL frequency (Hz)", q["freq_hz"], args.freq, 1e-4 * args.freq + 0.05)''',
     '''            # 0.5 Hz: through a noisy room the locked loop's frequency wanders by a few tenths of a hertz
            check("PLL frequency (Hz)", q["freq_hz"], args.freq, 0.5)'''),
])

patch("checks/end_to_end_check.py", [
    ('''        check_at_least(f"tone at {f1:.0f} Hz: rise of the level at its frequency (dB)", on1 - off1, 20.0)''',
     '''        # 12 dB rises and 10 dB falls: through a noisy room a -36 dBFS tone arrives about 16 dB over the floor
        check_at_least(f"tone at {f1:.0f} Hz: rise of the level at its frequency (dB)", on1 - off1, 12.0)'''),
    ('''        check_at_least(f"tone moved to {f2:.0f} Hz: rise at the new frequency (dB)", on2 - off2, 20.0)
        check_at_least(f"tone moved: fall at {f1:.0f} Hz (dB)", on1 - after1, 15.0)''',
     '''        check_at_least(f"tone moved to {f2:.0f} Hz: rise at the new frequency (dB)", on2 - off2, 12.0)
        check_at_least(f"tone moved: fall at {f1:.0f} Hz (dB)", on1 - after1, 10.0)'''),
    ('''        check_at_least(f"tone off: fall at {f2:.0f} Hz (dB)", on2 - end2, 15.0)''',
     '''        check_at_least(f"tone off: fall at {f2:.0f} Hz (dB)", on2 - end2, 10.0)'''),
])
