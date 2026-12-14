"""Check runner for the engine's input filter (engine/src/input_filter.h): runs filter_feed_tool on packets with a dc
offset, a tone and noise, filter changes and a gap, and compares the filtered ring with SciPy, one check at a time,
printing the value, the reference, the error and the tolerance.

  python input_filter_check.py <path to filter_feed_tool.exe>

What is compared:
  1. Before any filter: the filtered ring is the raw input, bit for bit.
  2. A fourth-order Butterworth high-pass at 20 Hz and an eighth-order low-pass at 20 kHz (96 kHz, two channels), from
     the change to the gap and from the gap to the end: SciPy's sosfilt started from sosfilt_zi times the piece's
     first frame (the engine's steady-state start), within the rounding of the 32-bit output.
  3. The steady-state start: a constant input of 0.5 through a second-order high-pass at 0.1 Hz (192 kHz) gives an
     output within 1e-9 of zero.
  4. The Gaussian FIR (sigma 0.636 frames) against a direct convolution with the first frame held before the start.
  5. The block records: a break (BLK_FILTER_BREAK) on the first record after each change and on the first record at
     or after the settled index; the gap copied with BLK_GAP and zeros; no resyncs.
  6. Off: after FILTER_OFF the ring is the raw input again, bit for bit.
  8. Raw taps (plan Section 64): six taps that are not symmetric and sum to 0, a high-pass FIR, against a direct
     convolution with the first frame held before the start.
  9. Pieces (plan Section 72): two channels, a second-order high-pass at 50 Hz and 255 taps, through packets of 1 to
     4096 frames, against SciPy's sosfilt from the steady state and a direct convolution, per channel.
  7. The gateway's design (frontend/scm_client/input_filter.py) of a fourth-order Butterworth high-pass at 20 Hz
     chained with an eighth-order step-invariant Bessel low-pass at 20 kHz, whose sections the engine sums (its
     parallel group), against SciPy from the steady state: the chain by sosfilt, each parallel section by lfilter.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from scipy import signal

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "frontend"))
from scm_client import input_filter as IF  # noqa: E402  the gateway's design

BLK_GAP, BLK_SESSION_START, BLK_FILTER_BREAK = 1 << 3, 1 << 5, 1 << 9
TOOL = Path(sys.argv[1]) if len(sys.argv) > 1 else None
RESULTS = []


def check(name, value, reference, tol):
    err = abs(value - reference)
    ok = err <= tol
    RESULTS.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}: value {value:.6g}, reference {reference:.6g}, error {err:.3g}, "
          f"tolerance {tol:.3g}")


def run(script_lines, frames_in):
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / "s.txt").write_text("\n".join(script_lines) + "\n")
        frames_in.astype(np.float32).tofile(d / "in.f32")
        out = subprocess.run([str(TOOL), str(d / "s.txt"), str(d / "in.f32"), str(d / "out.f32"), str(d / "rec.txt")],
                             capture_output=True, text=True)
        if out.returncode != 0:
            raise SystemExit(f"filter_feed_tool failed: {out.stdout} {out.stderr}")
        y = np.fromfile(d / "out.f32", dtype=np.float32)
        recs, info = [], {}
        for line in (d / "rec.txt").read_text().splitlines():
            parts = line.split()
            if parts[0].isdigit():
                recs.append(tuple(int(p) for p in parts))
            else:
                info[parts[0]] = int(parts[1])
                if parts[0] == "start":
                    info["settled"] = int(parts[3])
        return y, recs, info


def sos_lines(sos):
    return [" ".join(repr(float(s[i])) for i in (0, 1, 2, 4, 5)) for s in sos]


def ref_piece(sos, x):
    """SciPy, started from the steady state of the piece's first frame (per channel)."""
    y = np.empty_like(x, dtype=float)
    for c in range(x.shape[1]):
        zi = signal.sosfilt_zi(sos) * x[0, c]
        y[:, c], _ = signal.sosfilt(sos, x[:, c].astype(float), zi=zi)
    return y


def main():
    if TOOL is None or not TOOL.exists():
        raise SystemExit("give the path to filter_feed_tool.exe")
    rng = np.random.default_rng(7)
    # ---- case A: 96 kHz, two channels: pass-through, the audio band, a gap, then off ----
    fs, C, K, P = 96000.0, 2, 480, 480
    hp = signal.butter(4, 20.0, "highpass", fs=fs, output="sos")
    lp = signal.butter(8, 20000.0, "lowpass", fs=fs, output="sos")
    sos = np.vstack([hp, lp])
    n_packets = 400
    t = np.arange(n_packets * P) / fs
    x = np.stack([0.3 + 0.2 * np.sin(2 * np.pi * 1000 * t) + 0.05 * rng.standard_normal(t.size),
                  -0.1 + 0.3 * np.sin(2 * np.pi * 7000 * t + 1) + 0.05 * rng.standard_normal(t.size)], axis=1)
    x = x.astype(np.float32)
    settle = 30000  # frames: the second break lands inside the run
    lines = [f"stream {C} {fs} {K} {1 << 16} 4096"]
    change_packet, gap_packet, gap_frames, off_packet = 20, 200, 1000, 330
    pos = 1000
    idx_of_packet = []
    for k in range(n_packets):
        if k == change_packet:
            lines.append(f"apply 3 {settle} {len(sos)} 0 0")
            lines += sos_lines(sos)
        if k == off_packet:
            lines.append("apply 3 0 0 0 0")
        if k == gap_packet:
            pos += gap_frames  # the device skipped frames: ingest fills them with zeros
        lines.append(f"packet {P} {pos} 0")
        pos += P
    y, recs, info = run(lines, x)
    y = y.reshape(-1, C)
    # indices in the ring: packets before the gap at k*P, after it shifted by the gap
    def ring_index(k):
        return k * P + (gap_frames if k >= gap_packet else 0)
    i_change, i_gap, i_after, i_off = ring_index(change_packet), gap_packet * P, ring_index(gap_packet), ring_index(off_packet)
    check("frames in the filtered ring", y.shape[0], n_packets * P + gap_frames, 0)
    check("pass-through before the change: largest difference", float(np.max(np.abs(y[:i_change] - x[:i_change]))), 0.0, 0.0)
    xa = x[change_packet * P:gap_packet * P]
    ra = ref_piece(sos, xa)
    ea = float(np.max(np.abs(y[i_change:i_gap] - ra)))
    check("audio band, change to gap: largest error against SciPy", ea, 0.0, 2e-7)
    check("gap: largest value of its zeros", float(np.max(np.abs(y[i_gap:i_after]))), 0.0, 0.0)
    xb = x[gap_packet * P:off_packet * P]
    rb = ref_piece(sos, xb)
    eb = float(np.max(np.abs(y[i_after:i_off] - rb)))
    check("audio band, gap to off: largest error against SciPy (restarted at the gap)", eb, 0.0, 2e-7)
    check("off: largest difference from the input", float(np.max(np.abs(y[i_off:] - x[off_packet * P:]))), 0.0, 0.0)
    brk = [r for r in recs if r[2] & BLK_FILTER_BREAK]
    check("records with BLK_FILTER_BREAK", len(brk), 3, 0)  # the change, the settled point, the off
    check("first filter break at the change", brk[0][0], i_change, 0)
    settled_at = next(r[0] for r in recs if r[1] > 0 and r[0] >= i_change + settle)
    check("second filter break at the first packet after the settling frames", brk[1][0], settled_at, 0)
    check("third filter break at the off", brk[2][0], i_off, 0)
    gaps = [r for r in recs if r[2] & BLK_GAP]
    check("gap record copied: first index", gaps[0][0] if gaps else -1, i_gap, 0)
    check("gap record copied: frames", gaps[0][1] if gaps else -1, gap_frames, 0)
    check("resyncs of the filtered ring", info["resyncs"], 0, 0)
    # ---- case B: steady-state start, 0.1 Hz second-order high-pass at 192 kHz, constant 0.5 ----
    fs, C, K, P = 192000.0, 1, 960, 960
    hp01 = signal.butter(2, 0.1, "highpass", fs=fs, output="sos")
    xb = np.full((50 * P, 1), 0.5, dtype=np.float32)
    lines = [f"stream {C} {fs} {K} {1 << 16} 4096", f"apply 1 0 {len(hp01)} 0 0"] + sos_lines(hp01)
    lines += [f"packet {P} {k * P} 0" for k in range(50)]
    y, recs, info = run(lines, xb)
    check("0.1 Hz high-pass, constant input 0.5: largest output", float(np.max(np.abs(y))), 0.0, 1e-9)
    p = np.max(np.abs(np.roots([1.0, hp01[0, 4], hp01[0, 5]])))
    check("settle frames against ln(1e4) / -ln|p|", info["settle_frames"], float(np.ceil(np.log(1e4) / -np.log(p))), 1.0)
    # ---- case C: the Gaussian FIR ----
    fs, C, K, P = 96000.0, 1, 480, 480
    sigma = 0.636
    xc = (0.2 + 0.5 * np.sign(np.sin(2 * np.pi * 300 * np.arange(20 * P) / fs))).astype(np.float32)[:, None]
    lines = [f"stream {C} {fs} {K} {1 << 16} 4096", f"apply 1 0 0 0 {sigma!r}"]
    lines += [f"packet {P} {k * P} 0" for k in range(20)]
    y, recs, info = run(lines, xc)
    L = int(np.ceil(4 * sigma))
    taps = np.exp(-0.5 * (np.arange(-L, L + 1) / sigma) ** 2)
    taps /= taps.sum()
    xpad = np.concatenate([np.full(2 * L, xc[0, 0], dtype=float), xc[:, 0].astype(float)])
    ref = np.convolve(xpad, taps, mode="valid")
    check("Gaussian FIR taps", info["settle_frames"], 2 * L + 1, 0)  # no sections: settling is the FIR's length
    check("Gaussian FIR: largest error against the convolution", float(np.max(np.abs(y - ref))), 0.0, 2e-7)
    # ---- case D: the gateway's design with a parallel group ----
    fs, C, K, P = 96000.0, 1, 480, 480
    d = IF.design({"highpass": {"on": True, "type": "butterworth", "order": 4, "corner_hz": 20.0},
                   "lowpass": {"on": True, "type": "bessel_step", "order": 8, "corner_hz": 20000.0}}, fs)
    rows = IF.sos_rows(d)
    npar = len(d["par"])
    t = np.arange(30 * P) / fs
    xd = (0.25 + 0.3 * np.sign(np.sin(2 * np.pi * 440 * t)) + 0.02 * rng.standard_normal(t.size)).astype(np.float32)
    lines = [f"stream {C} {fs} {K} {1 << 16} 4096", f"apply 1 0 {len(rows)} {npar} 0"]
    lines += [" ".join(repr(v) for v in r) for r in rows]
    lines += [f"packet {P} {k * P} 0" for k in range(30)]
    y, recs, info = run(lines, xd[:, None])
    x0 = float(xd[0])
    y1, _ = signal.sosfilt(d["sos"], xd.astype(float), zi=signal.sosfilt_zi(d["sos"]) * x0)
    ref = np.zeros_like(y1)
    for row in d["par"]:
        b, a = row[:3], row[3:]
        yk, _ = signal.lfilter(b, a, y1, zi=signal.lfilter_zi(b, a) * y1[0])
        ref += yk
    check("high-pass chained with a parallel step-invariant Bessel: sections, of which parallel", len(rows) * 10 + npar,
          60 + 4, 0)
    check("high-pass and parallel step-invariant Bessel: largest error against SciPy", float(np.max(np.abs(y - ref))),
          0.0, 2e-7)
    # ---- case E: raw taps, not symmetric, summing to 0 (plan Section 64) ----
    fs, C, K, P = 96000.0, 1, 480, 480
    raw = np.array([0.5, -0.3, -0.25, 0.1, -0.08, 0.03])
    lines = [f"stream {C} {fs} {K} {1 << 16} 4096", f"taps {len(raw)} " + " ".join(repr(float(v)) for v in raw),
             "apply 1 0 0 0 0"]
    lines += [f"packet {P} {k * P} 0" for k in range(20)]
    y, recs, info = run(lines, xc)
    xpad = np.concatenate([np.full(len(raw) - 1, xc[0, 0], dtype=float), xc[:, 0].astype(float)])
    ref = np.convolve(xpad, raw, mode="valid")
    check("raw taps (sum 0, not symmetric): settle frames, the taps' count", info["settle_frames"], len(raw), 0)
    check("raw taps (sum 0, not symmetric): largest error against the convolution", float(np.max(np.abs(y - ref))),
          0.0, 2e-7)
    # ---- case F: two channels, sections and 255 taps through packets of uneven sizes (plan Section 72) ----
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
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
