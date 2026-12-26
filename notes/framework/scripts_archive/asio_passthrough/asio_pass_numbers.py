"""The numbers of framework_plan.md, Section 160: the pass-through's latency from input jack to output jack when the
engine runs on the E2x2's ASIO driver, T_pass = (L + D)/f_s with L = T_m f_s in the callback (Eq. 556), and the
driver's round trip D from its two rules in time (Eq. 557; Section 110.16).

Sources of the constants:
  IN_EXTRA_MS = 1.5     the input latency is one buffer plus 1.5 ms (Section 110.16; asio_probe_e2x2_sweep.txt)
  OUT_FLAT_MS = 3.5     the output latency for buffers up to 1.333 ms (same)
  OUT_KNEE_MS = 4/3     the longest buffer with the flat output latency, 256 frames at 192 kHz, 64 at 48 kHz (same)
  OUT_EXTRA_MS = 2.5    beyond the knee: one buffer plus 2.5 ms plus an eighth of the buffer (same)
  MARGINS_MS            the Generator page's margins 0.5, 1, 2 (default) and 5 ms (frontend/web/generator.html,
                        select d-pmargin), and 0, which Section 160.3 proposes for an ASIO stream
  ANALOG_256_192        the E2x2's analog loop at 256 frames and 192 kHz, 1163.29 frames (Section 110.17)
  REPORTED              the driver's latencies as the probe and the stream check read them (Sections 110.16, 110.17)
  LAPTOP_WASAPI_MS      the pass-through on the laptop's built-in device, exclusive event-driven, 10 ms buffer:
                        134.6 and 137.6 ms (Section 30.7, Table 61)
Prints the table rows and checks the rules against the reported latencies (value, reference, error, tolerance).

Run:  python asio_pass_numbers.py
"""
IN_EXTRA_MS, OUT_FLAT_MS, OUT_KNEE_MS, OUT_EXTRA_MS = 1.5, 3.5, 4.0 / 3.0, 2.5
MARGINS_MS = (2.0, 0.5, 0.0)
ANALOG_256_192 = 1163.29
REPORTED = {(192_000, 32): (320, 672), (192_000, 256): (544, 672), (192_000, 2048): (2336, 2784)}
LAPTOP_WASAPI_MS = (134.6, 137.6)


def latencies(fs, n):
    """The driver's input and output latencies in frames for a buffer of n frames at the rate fs (Eq. 557)."""
    b_ms = 1000.0 * n / fs
    l_in = n + IN_EXTRA_MS * fs / 1000.0
    l_out = OUT_FLAT_MS * fs / 1000.0 if b_ms <= OUT_KNEE_MS + 1e-9 else n + OUT_EXTRA_MS * fs / 1000.0 + n / 8.0
    return l_in, l_out


def row(name, value, reference, tolerance):
    err = value - reference
    print(f"{'ok  ' if abs(err) <= tolerance else 'FAIL'} {name}: value {value:.6g}, reference {reference:.6g}, "
          f"error {err:.3g}, tolerance {tolerance:g}")


def main():
    for (fs, n), (r_in, r_out) in REPORTED.items():
        l_in, l_out = latencies(fs, n)
        row(f"L_in at {n} frames, {fs} Hz (frames)", l_in, r_in, 0)
        row(f"L_out at {n} frames, {fs} Hz (frames)", l_out, r_out, 0)
    print()
    print("rate  N  buffer_ms  L_in  L_out  D_frames  D_ms  T_pass_ms(T_m=2, 0.5, 0)")
    for fs, sizes in ((48_000, (32, 64, 128, 256)), (192_000, (32, 64, 128, 256, 2048))):
        for n in sizes:
            l_in, l_out = latencies(fs, n)
            d = l_in + l_out
            d_ms = 1000.0 * d / fs
            t = ", ".join(f"{d_ms + m:.2f}" for m in MARGINS_MS)
            print(f"{fs}  {n}  {1000.0 * n / fs:.3f}  {l_in:.0f}  {l_out:.0f}  {d:.0f}  {d_ms:.3f}  {t}")
    a_ms = 1000.0 * ANALOG_256_192 / 192_000
    print()
    print(f"measured analog loop at 256 frames, 192 kHz: {a_ms:.3f} ms; with T_m = 2, 0.5, 0 ms: "
          + ", ".join(f"{a_ms + m:.2f}" for m in MARGINS_MS))
    row("the driver's D minus the measured analog loop at 256/192k (frames)", 1216 - ANALOG_256_192, 52.71, 0.005)
    best = 1000.0 * sum(latencies(192_000, 32)) / 192_000
    row("the shortest reported D, 32 frames at 192 kHz (ms)", best, 5.167, 0.0005)
    row("the laptop's WASAPI pass-through over the E2x2's ASIO one at 256/192k with T_m = 2 ms (ratio)",
        LAPTOP_WASAPI_MS[0] / (a_ms + 2.0), 16.7, 0.05)
    # the margin's share of the latency at 64 frames and 48 kHz, today's default against none
    d64 = 1000.0 * sum(latencies(48_000, 64)) / 48_000
    row("D at 64 frames, 48 kHz (ms)", d64, 6.333, 0.0005)
    row("T_pass at 64 frames, 48 kHz, T_m = 2 ms (ms)", d64 + 2.0, 8.333, 0.0005)


if __name__ == "__main__":
    main()
