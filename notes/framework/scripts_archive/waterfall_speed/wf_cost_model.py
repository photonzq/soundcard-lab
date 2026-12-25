"""The 3D waterfall window's drawing cost on the renderer's main thread, plan Section 150, Eqs. 536 and 537 and Tables
354 and 355.

Coefficients per run from Table 181 of framework_plan.md (Section 80.7: four runs of
frontend/checks/waterfall_render_check.py in a headless Edge without a graphics processor, a picture of 908 by 747
device pixels, N = 60 slices of M = 613 columns):
  t_slice (a slice added by the shift): 2.11, 2.03, 2.28, 0.97 ms
  t_frame (a frame without a repaint):  1.38, 1.57, 1.57, 1.34 ms
  t_rep   (every slice drawn again):    21.92, 21.76, 27.72, 17.36 ms
A slice's own line and fill is a sixtieth of the same run's repaint (Section 80.7), t_line = t_rep / 60; the shift
(the spare canvas cleared and the picture copied into it) is the rest, t_shift = t_slice - t_line. Per picture pixel and
per column:
  b_s = t_shift / A0   (the shift, per picture pixel)
  t_s = t_line / M0    (a slice's line and fill, per column)
  b_f = t_frame / A0   (a frame: the canvas filled, the picture copied onto it, floor and labels; per picture pixel)
Eq. 536, the code as it is: C = r (b_s A + t_s M) + f b_f A, in ms of each second, r slices and f frames a second.
Eq. 537, the shifts of one message's slices made as one (m messages a second) and the frame kept on the main thread
(e = 1) or not (e = 0): C' = m b_s A + r t_s M + e f b_f A.
The slices' columns keep the check's proportions, M = M0 sqrt(A / A0), for the examples as for the figure.
Run with no arguments; prints the coefficients and the rows of Tables 354 and 355. Imported by fig_wf_cost.py.
"""
import math

A0 = 908 * 747            # picture pixels in the render check (Section 80.7)
M0 = 613                  # columns of the front slice there (Section 80.7)
N0 = 60                   # slices in a repaint (Table 181)
T_SLICE = [2.11, 2.03, 2.28, 0.97]    # ms, Table 181 row 1
T_FRAME = [1.38, 1.57, 1.57, 1.34]    # ms, Table 181 row 2
T_REP = [21.92, 21.76, 27.72, 17.36]  # ms, Table 181 row 3

# The rates. Table 181's rows came 42.7 ms apart, r = 1/0.0427 = 23.4 a second, a frame for each (Section 80.7). The
# spectrogram's defaults are 2048 points with 75 % overlap (interfaces.md, Section 8.7, the spectrogram's heading), a
# row every nfft (1 - overlap) / rate = 2048 * 0.25 / 48000 s = 10.7 ms at 48 kHz, 93.75 rows a second; at 96 and
# 192 kHz the segments come faster than 100 a second and 2 or 4 are averaged into a row (interfaces.md, Section 8),
# 93.75 again.
# The rows go out at the gateway's update rate, 30 messages a second by default, all rows made since the last message
# in one (interfaces.md, Section 8); the window draws a frame per message.
RATE_CHECK = 23.4       # 1/0.0427 rounded as Section 80.7 has it
ROW_DEFAULT = 2048 * 0.25 / 48000
CASES = [("Table 181's rows", RATE_CHECK, RATE_CHECK, RATE_CHECK),
         ("the defaults at 48 kHz", 1 / ROW_DEFAULT, 30.0, 30.0)]   # (name, r slices/s, m messages/s, f frames/s)

# The examples (Section 150.1): the render check's picture; a window maximised on a 2560 by 1440 screen at 100 %, its
# viewport taken as 2560 by 1350 CSS pixels and the side panel and margins as wide and as high as in the check's window
# of 1400 by 900 (492 and 153 CSS pixels), so 2068 by 1197 device pixels; the same on a 3840 by 2160 screen at 150 %,
# 1.5 times as many device pixels each way.
SIZES = [("The render check's", 908, 747), ("Maximised, 2560 by 1440 at 100 %", 2068, 1197),
         ("Maximised, 3840 by 2160 at 150 %", round(2068 * 1.5), round(1197 * 1.5))]


def coefficients():
    """Per run: (b_s in ms per pixel, t_s in ms per column, b_f in ms per pixel)."""
    out = []
    for ts, tf, tr in zip(T_SLICE, T_FRAME, T_REP):
        line = tr / N0
        out.append(((ts - line) / A0, line / M0, tf / A0))
    return out


def columns(A):
    return M0 * math.sqrt(A / A0)


def terms(A, r, m, f, run):
    """The shifts', the slices' paths' and the frames' terms, ms of each second, for one run."""
    b_s, t_s, b_f = run
    return m * b_s * A, r * t_s * columns(A), f * b_f * A


def cost(A, r, f, run, frame=True, m=None):
    """Eq. 536 (m None: a shift per slice) or Eq. 537 (m messages a second), ms of each second."""
    sh, pa, fr = terms(A, r, r if m is None else m, f, run)
    return sh + pa + (fr if frame else 0.0)


def span(A, r, f, frame=True, m=None):
    vals = [cost(A, r, f, run, frame, m) for run in coefficients()]
    return min(vals), max(vals)


def rng(vals, digits=0):
    return f"{min(vals):.{digits}f} to {max(vals):.{digits}f}"


def main():
    print("run  b_s (ns/px)  t_s (us/col)  b_f (ns/px)")
    for i, (b_s, t_s, b_f) in enumerate(coefficients(), 1):
        print(f"{i}    {b_s * 1e6:.3f}        {t_s * 1e3:.3f}         {b_f * 1e6:.3f}")
    print("check at A0, r = f = 23.4: ", [round(RATE_CHECK * (s + f), 1) for s, f in zip(T_SLICE, T_FRAME)])
    print("\nTable 354: picture, W x H, A, M, rates, the slices' term r (b_s A + t_s M), the frames' term, C")
    for label, W, H in SIZES:
        A = W * H
        for name, r, m, f in CASES:
            t = [terms(A, r, r, f, run) for run in coefficients()]
            print(f"| {label} | {W} x {H} | {A} | {columns(A):.0f} | {name}: r = {r:.2f}, f = {f:.1f} | "
                  f"{rng([a + b for a, b, _ in t])} | {rng([c for _, _, c in t])} | {rng([sum(x) for x in t])} |")
    print("\nTable 355: the cases at each example and the defaults (r = 93.75, m = f = 30), main thread ms/s")
    name, r, m, f = CASES[1]
    runs = coefficients()
    for label, W, H in SIZES:
        A = W * H
        rows = [("today, Eq. 536", [cost(A, r, f, x) for x in runs]),
                ("F, one shift per message, Eq. 537 with e = 1", [cost(A, r, f, x, True, m) for x in runs]),
                ("A, frame off the main thread, Eq. 537 with m = r, e = 0", [cost(A, r, f, x, False) for x in runs]),
                ("A and F, Eq. 537 with e = 0", [cost(A, r, f, x, False, m) for x in runs])]
        print(label + ": " + "; ".join(f"{k}: {rng(v)}" for k, v in rows))
    print("\nThe columns from the window's own geometry, N = 60, 45 degrees, eta = 0.55 (Section 80.7):")
    for label, W, H in SIZES:
        hs = round(0.55 * H)
        dy = max(1, (H - hs) // 59)
        dx = min(dy, W // 2 // 59)
        print(f"{label}: h_s {hs}, dy {dy}, dx {dx}, M_w {W - 59 * dx} against {columns(W * H):.0f}")


if __name__ == "__main__":
    main()
