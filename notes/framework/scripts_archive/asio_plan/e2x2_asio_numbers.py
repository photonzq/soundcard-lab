"""The numbers of plan Section 110.16 from the E2x2's ASIO driver as the probe read it
(research_records/asio_plan/asio_probe_e2x2_sweep.txt): the driver's latencies beyond one buffer, their rule, and the
loop's delay of Eq. (448) with the crossover of Eq. (42) for the fast path in the callback (m = 0) and in a thread fed
by the callback (m = 1), with tau = 0 and T_f = 1.0 ms as in Table 272. Prints only.

Inputs: the latencies in frames at 192 kHz and 48 kHz for buffers of N frames, copied from the record above (the
probe's lines "buffers of N frames: input latency L_in frames ..., output latency L_out frames"); f_c = 1 / (8 T_loop)
for a phase margin of 45 degrees (Section 24.1).

    python e2x2_asio_numbers.py"""

# (N, L_in, L_out) from research_records/asio_plan/asio_probe_e2x2_sweep.txt
AT_192K = [(32, 320, 672), (64, 352, 672), (128, 416, 672), (256, 544, 672), (512, 800, 1056), (1024, 1312, 1632),
           (2048, 2336, 2784), (4096, 4384, 5088), (8192, 8480, 9696)]
AT_48K = [(32, 104, 168), (64, 136, 168), (128, 200, 264), (256, 328, 408), (512, 584, 696), (1024, 1096, 1272),
          (2048, 2120, 2424)]
T_F = 1.0e-3

for fs, rows in ((192000.0, AT_192K), (48000.0, AT_48K)):
    print(f"fs = {fs:.0f} Hz")
    print("  N      L_in-N (frames, ms)   L_out-N (frames, ms)  N+480+N/8  D (frames, ms)     "
          "T_loop m=0, f_c      T_loop m=1, f_c      f_c(1)/f_c(0)")
    for n, li, lo in rows:
        d = li + lo
        t0 = d / fs + T_F
        t1 = (d + n) / fs + T_F
        f0, f1 = 1 / (8 * t0), 1 / (8 * t1)
        rule = n + 480 * fs / 192000.0 + n / 8
        print(f"  {n:<6d} {li - n:5d} {1e3 * (li - n) / fs:7.3f}       {lo - n:5d} {1e3 * (lo - n) / fs:7.3f}       "
              f"{rule:8.0f}   {d:6d} {1e3 * d / fs:8.3f}    {1e3 * t0:8.3f} ms {f0:6.2f} Hz   "
              f"{1e3 * t1:8.3f} ms {f1:6.2f} Hz   {f1 / f0:.3f} ({100 * (f1 / f0 - 1):+.1f} %)")
print()
print("substitution, N = 32 at 192 kHz: T_loop = (320 + 672) / 192000 s + 1.0 ms = %.3f + 1.0 = %.3f ms; "
      "f_c = 1 / (8 x %.6f s) = %.2f Hz" % (992 / 192000 * 1e3, 992 / 192000 * 1e3 + 1, 992 / 192000 + 1e-3,
                                            1 / (8 * (992 / 192000 + 1e-3))))
print("substitution, N = 2048 at 192 kHz: T_loop = (2336 + 2784) / 192000 s + 1.0 ms = %.3f + 1.0 = %.3f ms; "
      "f_c = %.2f Hz" % (5120 / 192000 * 1e3, 5120 / 192000 * 1e3 + 1, 1 / (8 * (5120 / 192000 + 1e-3))))
