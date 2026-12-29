"""Whole-frame delays given in seconds: how many come back below the whole frame once multiplied by the rate.

The FRA's external mode running free takes its delay in seconds (command 70, args[6]) and splits delay_s * fs into
whole frames and a fraction (engine/src/fra_run.cpp, fra_start_free). A delay that stands for k whole frames, sent
as k / fs seconds, may come back as k - 1e-12 in double precision, whose floor is k - 1: the engine therefore takes a
delay within a millionth of a frame below a whole frame as that frame. This script counts the cases among k = 1 to
1999 frames at four rates, and the largest distance below k, to show that a millionth of a frame covers them.
"""
rates = (44100, 48000, 96000, 192000)
off = []
below = []
for r in rates:
    for k in range(1, 2000):
        v = k / r * r
        if v != k:
            off.append((k, r, v))
        if v < k:
            below.append((k, r, v, k - v))
print("delays that do not come back exactly:", len(off))
print("delays that come back below the whole frame:", len(below))
print("first cases below:", [(k, r, repr(v)) for k, r, v, _ in below[:4]])
print("largest distance below the whole frame (frames):", max(d for *_, d in below))
