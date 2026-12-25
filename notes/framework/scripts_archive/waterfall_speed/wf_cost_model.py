"""The 3D waterfall window's drawing cost on the renderer's main thread, plan Section 150: Eq. 536 with Table 181's
coefficients (Table 354), Eq. 537 with the parts measured by wf_shift_bench.py (Tables 355 and 356).

Eq. 536, the code before case F: C = (r a_s + f a_f) A, in ms of each second, with r slices and f frames a second, A
the picture's device pixels, a_s = t_slice / A0 and a_f = t_frame / A0 per pixel. From Table 181 of framework_plan.md
(Section 80.7: four runs of frontend/checks/waterfall_render_check.py in a headless Edge without a graphics processor,
a picture of A0 = 908 by 747 device pixels):
  t_slice (a slice added by the shift): 2.11, 2.03, 2.28, 0.97 ms
  t_frame (a frame without a repaint):  1.38, 1.57, 1.57, 1.34 ms
Every part grows with the picture's pixels: from 777 600 to 2 665 000 pixels (3.43 times) the bench's slice drawn
behind took 3.44 times as long, the shift 4.25 times and a frame 3.88 times, while the slices' columns grew 2.51 times
(Table 356), so the whole slice is taken per pixel.

Eq. 537, one shift for the slices of one message (case F as built): C' = m (t_0 + kbar t_1) + e f t_f, with m messages
a second, kbar = r / m slices a message, t_0 a message's own cost (its shift and the window's work), t_1 each slice's
drawing behind, t_f a frame, and e = 1 while the frame is drawn on the main thread, 0 when it is not (case A). t_0 and
t_1 from the bench's addSlice (one slice) and addSlices (three): t_0 + t_1 = add1, t_0 + 3 t_1 = add3. Before F each
slice cost the old shift, its drawing behind and the window's work: shift_old + behind + (add1 - shift1 - behind).

Run with no arguments; prints the coefficients and the rows of Tables 354, 355 and 356. Imported by fig_wf_cost.py.
"""
A0 = 908 * 747            # picture pixels in Table 181's runs (Section 80.7)
T_SLICE = [2.11, 2.03, 2.28, 0.97]    # ms, Table 181 row 1
T_FRAME = [1.38, 1.57, 1.57, 1.34]    # ms, Table 181 row 2

# The rates. Table 181's rows came 42.7 ms apart, r = 1/0.0427 = 23.4 a second, a frame for each (Section 80.7). The
# spectrogram's defaults are 2048 points with 75 % overlap (interfaces.md, Section 8.7, the spectrogram's heading), a
# row every 2048 (1 - 0.75) = 512 frames, 10.7 ms at 48 kHz, 93.75 rows a second; at 96 and 192 kHz the segments come
# faster than 100 a second and 2 or 4 are averaged into a row (interfaces.md, Section 8), 93.75 again. The rows go out
# at the gateway's update rate, 30 messages a second by default, all rows made since the last message in one
# (interfaces.md, Section 8); the window draws a frame per message.
RATE_CHECK = 23.4         # 1/0.0427 rounded as Section 80.7 has it
R_DEF, M_DEF, F_DEF = 48000 / 512, 30.0, 30.0
CASES = [("Table 181's rows", RATE_CHECK, RATE_CHECK, RATE_CHECK),
         ("the defaults at 48 kHz", R_DEF, M_DEF, F_DEF)]   # (name, r slices/s, m messages/s, f frames/s)

# The pictures: the render check's window of 1400 by 900 CSS pixels as the bench drew it, 972 by 800 device pixels
# (the plot area 908 by 770 and the left and lower margins of 64 and 30, Section 142.4); a window maximised on a screen
# of 2560 by 1440 at 100 %, the bench's viewport of 2560 by 1350 CSS pixels, 2132 by 1250; the same on a screen of 3840
# by 2160 at 150 %, 1.5 times as many device pixels each way, 3198 by 1875.
SIZES = [("The render check's window, 1400 by 900", 972, 800), ("Maximised on 2560 by 1440 at 100 %", 2132, 1250),
         ("Maximised on 3840 by 2160 at 150 %", 3198, 1875)]

# wf_shift_bench.py, medians of three rounds (ms), the two pictures it drew (Table 356)
BENCH = {
    972 * 800: dict(shift_old=0.439, shift1=0.274, shift3=0.286, behind=0.438, over=0.191, frame=0.814,
                    add1=0.875, add3=1.903),
    2132 * 1250: dict(shift_old=1.864, shift1=1.498, shift3=1.462, behind=1.508, over=0.606, frame=3.162,
                      add1=3.418, add3=6.485),
}


def coefficients():
    """Per run of Table 181: (a_s, a_f) in ms per pixel."""
    return [(ts / A0, tf / A0) for ts, tf in zip(T_SLICE, T_FRAME)]


def cost(A, r, f, run):
    """Eq. 536, ms of each second, for one run's coefficients."""
    a_s, a_f = run
    return (r * a_s + f * a_f) * A


def span(A, r, f):
    vals = [cost(A, r, f, run) for run in coefficients()]
    return min(vals), max(vals)


def parts(b):
    """From one picture's bench medians: t_0, t_1, a slice before F, and the frame (ms)."""
    t1 = (b["add3"] - b["add1"]) / 2
    t0 = b["add1"] - t1
    before = b["shift_old"] + b["behind"] + (b["add1"] - b["shift1"] - b["behind"])
    return t0, t1, before, b["frame"]


def measured(A, r, m, f):
    """Eq. 536 before F and Eq. 537 after it, with and without the frames (e = 1, 0), ms of each second."""
    t0, t1, before, tf = parts(BENCH[A])
    after = m * (t0 + (r / m) * t1)
    return {"before": r * before + f * tf, "F": after + f * tf, "A": r * before, "AF": after,
            "slices_before": r * before, "slices_after": after, "frames": f * tf}


def rng(vals, digits=0):
    return f"{min(vals):.{digits}f} to {max(vals):.{digits}f}"


def main():
    print("run  a_s (ns/px)  a_f (ns/px)")
    for i, (a_s, a_f) in enumerate(coefficients(), 1):
        print(f"{i}    {a_s * 1e6:.3f}        {a_f * 1e6:.3f}")
    print("check at A0, r = f = 23.4: ", [round(RATE_CHECK * (s + f), 1) for s, f in zip(T_SLICE, T_FRAME)])
    print("\nTable 354: picture, A, rates, the slices' term r a_s A, the frames' term f a_f A, C (Eq. 536)")
    for label, W, H in SIZES:
        A = W * H
        for name, r, m, f in CASES:
            sl = [r * a_s * A for a_s, _ in coefficients()]
            fr = [f * a_f * A for _, a_f in coefficients()]
            print(f"| {label}, {W} by {H} | {A} | {name}: r = {r:.2f}, f = {f:.1f} | {rng(sl)} | {rng(fr)} | "
                  f"{rng([a + b for a, b in zip(sl, fr)])} |")
    print("\nTable 356: the bench's parts (ms) and the parts of Eq. 537")
    for A, b in BENCH.items():
        t0, t1, before, tf = parts(b)
        print(f"A = {A}: " + ", ".join(f"{k} {v:.3f}" for k, v in b.items()) +
              f"; t_0 {t0:.3f}, t_1 {t1:.3f}, a slice before F {before:.3f}; behind/over "
              f"{b['behind'] / b['over']:.2f}, shift1/shift_old {b['shift1'] / b['shift_old']:.2f}")
    a, c = BENCH[972 * 800], BENCH[2132 * 1250]
    print("growth from 777 600 to 2 665 000 px: " + ", ".join(f"{k} {c[k] / a[k]:.2f}" for k in a) +
          f"; pixels {2132 * 1250 / (972 * 800):.2f}, columns {1537 / 613:.2f}")
    print("\nTable 355 and 150.6: the defaults (r = 93.75, m = f = 30), measured parts, ms of each second")
    for A in BENCH:
        print(A, {k: round(v, 1) for k, v in measured(A, R_DEF, M_DEF, F_DEF).items()})
        # H: one slice every 4 rows, 23.4 slices a second, at most one a message, a frame for each after F
        t0, t1, before, tf = parts(BENCH[A])
        r4 = R_DEF / 4
        print(f"  H, k = 4, after F: {r4 * (t0 + t1) + r4 * tf:.1f}; before F: {r4 * before + M_DEF * tf:.1f}")


if __name__ == "__main__":
    main()
