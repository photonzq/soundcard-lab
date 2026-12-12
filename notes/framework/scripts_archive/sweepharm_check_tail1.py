"""gateway/checks/sweep_harmonics_check.cpp: the simulated run's decay tail set to the FRA page's default, 1 s (it was
0.5 s), the response kept to 1.1 s after the origin, so that the noise window, which ends where the tail does, lies
as far from the linear response as in a default run. Each replacement must occur exactly once. Argument: the
repository root."""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "gateway" / "checks" / "sweep_harmonics_check.cpp"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
REP = [
    ("tail = static_cast<int64_t>(std::llround(0.5 * kFs));", "tail = static_cast<int64_t>(std::llround(1.0 * kFs));"),
    ("    const auto after = static_cast<int64_t>(std::llround(0.6 * kFs));",
     "    const auto after = static_cast<int64_t>(std::llround(1.1 * kFs));"),
    ("    imp.tail_s = 0.5;", "    imp.tail_s = 1.0;"),
    ("// The response of y to x by the engine's regularised division, kept from `before_s` ahead of the origin (or L ln 6 by\n"
     "// default) to 0.6 s after it,",
     "// The response of y to x by the engine's regularised division, with a decay tail of 1 s as the FRA page's default,\n"
     "// kept from `before_s` ahead of the origin (or L ln 6 by default) to 1.1 s after it,"),
    ("""        check("  it ends where the tail does, tail_s = 0.5 s after the origin, and starts n = w + p before (ms)",
              h.noise_from_ms, 1000.0 * static_cast<double>(std::llround(0.5 * kFs) - std::llround(w * kFs) -""",
     """        check("  it ends where the tail does, tail_s = 1 s after the origin, and starts n = w + p before (ms)",
              h.noise_from_ms, 1000.0 * static_cast<double>(std::llround(1.0 * kFs) - std::llround(w * kFs) -"""),
]
for a, b in REP:
    if s.count(a) != 1:
        raise SystemExit(f"not found once: {a[:70]!r}")
    s = s.replace(a, b)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("edited", p)
