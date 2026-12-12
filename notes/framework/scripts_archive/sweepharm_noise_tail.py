r"""gateway/src/sweep_harmonics.cpp and gateway/checks/sweep_harmonics_check.cpp, after the live screenshot showed the
noise floor falling away at the top of the 2nd harmonic's range: the noise window ends where the decay tail ends,
tail_s after the origin, instead of at the impulse result's end (the search's slack plus the tail). Noise at the
frequency nu reaches the response at the time tau from tau + L ln(nu/f1) after the origin, and the capture covers the
sweep's length L ln(f2/f1) and the tail after the origin for certain, so that a window ending at tail_s holds noise at
every frequency of the band; past it the capture may end first. Each replacement must occur exactly once. Argument:
the repository root."""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])


def edit(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: not found once: {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)


edit("gateway/src/sweep_harmonics.cpp", [
    ("""    // The noise window (Eq. 151): the last n frames of the impulse result, the end of the decay tail, where neither
    // the response nor a harmonic lies; none when it would reach back into the linear response's window.
    std::vector<double> noise;
    h.noise_from_ms = kNaN;
    const int64_t noise_start = imp.end_frame - n;""",
     """    // The noise window (Eq. 151): the last n frames of the decay tail, ending tail_s after the origin, where neither
    // the response nor a harmonic lies. Noise at nu reaches the response at tau from tau + L ln(nu/f1) after the
    // origin, and the capture covers the sweep and the tail after it for certain: up to tail_s every frequency of the
    // band has its noise, past it (the search's slack) the capture may have ended. None when the window would reach
    // back into the linear response's window.
    std::vector<double> noise;
    h.noise_from_ms = kNaN;
    const int64_t noise_end = std::min<int64_t>(imp.end_frame, std::llround(imp.tail_s * fs));
    const int64_t noise_start = noise_end - n;"""),
])
edit("gateway/checks/sweep_harmonics_check.cpp", [
    ("""        check("  it starts n = w + p before the impulse's end (ms)", h.noise_from_ms,
              1000.0 * static_cast<double>(imp.end_frame - std::llround(w * kFs) - std::llround(p * kFs)) / kFs, 1e-9);""",
     """        check("  it ends where the tail does, tail_s = 0.5 s after the origin, and starts n = w + p before (ms)",
              h.noise_from_ms, 1000.0 * static_cast<double>(std::llround(0.5 * kFs) - std::llround(w * kFs) -
                                                            std::llround(p * kFs)) / kFs, 1e-9);"""),
])
