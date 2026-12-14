"""input_filter_check.py: case F (plan Section 71), two channels with a high-pass and 255 taps through packets of
uneven sizes, so that the capture thread's pieces of up to kFilterBlock frames per channel and the history's move to
its buffer's start are crossed. Run once from the repository's root."""
from pathlib import Path

p = Path("engine/diagnostics/input_filter_check.py")
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
pairs = [
    ("""  7. The gateway's design (frontend/scm_client/input_filter.py) of a fourth-order Butterworth high-pass at 20 Hz""",
     """  9. Pieces (plan Section 71): two channels, a second-order high-pass at 50 Hz and 255 taps, through packets of 1 to
     4096 frames, against SciPy's sosfilt from the steady state and a direct convolution, per channel.
  7. The gateway's design (frontend/scm_client/input_filter.py) of a fourth-order Butterworth high-pass at 20 Hz"""),
    ("""    print(f"{sum(RESULTS)} of {len(RESULTS)} checks pass")
    return 0 if all(RESULTS) else 1""",
     """    # ---- case F: two channels, sections and 255 taps through packets of uneven sizes (plan Section 71) ----
    fs, C = 48000.0, 2
    sizes = [1, 7, 33, 255, 256, 257, 300, 1000, 4096, 2, 31, 32, 513] * 4
    N = sum(sizes)
    hp50 = signal.butter(2, 50.0, "highpass", fs=fs, output="sos")
    taps = 0.02 * rng.standard_normal(255)
    xf = (0.3 * rng.standard_normal((N, C)) + np.array([0.1, -0.2])).astype(np.float32)
    lines = [f"stream {C} {fs} 4096 {1 << 17} 8192", f"taps {len(taps)} " + " ".join(repr(float(v)) for v in taps),
             f"apply 3 0 {len(hp50)} 0 0"] + sos_lines(hp50)
    pos = 0
    for m in sizes:
        lines.append(f"packet {m} {pos} 0")
        pos += m
    y, recs, info = run(lines, xf)
    y = y.reshape(-1, C)
    worst = 0.0
    for c in range(C):
        x0 = float(xf[0, c])
        y1, _ = signal.sosfilt(hp50, xf[:, c].astype(float), zi=signal.sosfilt_zi(hp50) * x0)
        dc = float(np.prod([np.sum(r[:3]) / np.sum(r[3:]) for r in hp50])) * x0  # the sections' steady output
        ref = np.convolve(np.concatenate([np.full(len(taps) - 1, dc), y1]), taps, mode="valid")
        worst = max(worst, float(np.max(np.abs(y[:, c] - ref))))
    check(f"two channels, high-pass and 255 taps, {len(sizes)} packets of 1 to 4096 frames: largest error against "
          "SciPy and the convolution", worst, 0.0, 2e-7)
    print(f"{sum(RESULTS)} of {len(RESULTS)} checks pass")
    return 0 if all(RESULTS) else 1"""),
]
for a, b in pairs:
    assert s.count(a) == 1, a[:60]
    s = s.replace(a, b)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("ok")
