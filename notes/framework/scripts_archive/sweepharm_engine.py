r"""engine/src/fra_run.cpp: the synchronised sweep's impulse result kept from b = max(0.1 s, L ln(K + 1)) ahead of the
reference origin, K = min(5, floor(f2/f1)), shortened to fit the impulse result and the circular response
(framework_plan.md, Section 43, Eq. 150; interfaces.md, Section 13.3). SweepPlan gains ir_before, which prepare_sweep
sets and run_sweep's copy uses; the capture's `before` is unchanged. Each replacement must occur exactly once.
Argument: the repository root.

    python sweepharm_engine.py REPOSITORY_ROOT"""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "engine" / "src" / "fra_run.cpp"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
REP = [
    ("""    double log_rate;
    uint64_t length, tail, before, record;""",
     """    double log_rate = 0.0;  // L of the exponential sweeps (gen_sweep_frames); read for the synchronised sweep only
    uint64_t length, tail, before, record;"""),
    ("""struct SweepPlan {
    uint64_t frames, tail, before, record;
    uint32_t fft_length;
""",
     """struct SweepPlan {
    uint64_t frames, tail, before, record;
    uint32_t fft_length;
    // The frames of the impulse result ahead of the reference origin: `before`, or for the synchronised sweep enough
    // to hold its harmonics' responses (sweep_harmonics_before; interfaces.md, Section 13.3).
    uint64_t ir_before = 0;
"""),
    ("""static const char* prepare_sweep(const FraSettings& cfg, Generator& staging, const StreamViews& input,""",
     """// The frames of a synchronised sweep's impulse result ahead of the reference origin (framework_plan.md, Section 43,
// Eq. 150): b = max(0.1 s, L ln(K + 1)) with K = min(5, floor(f2/f1)) the highest harmonic read, so that the K-th
// harmonic's response, L ln K ahead of the linear one, and its window are kept; at least `before`, and at most what
// fits in the impulse result (kImpulseMaxFrames) and ahead of the causal part of the circular response.
static uint64_t sweep_harmonics_before(double L, double f1, double f2, uint32_t fs, uint64_t before, uint64_t after,
                                       uint32_t fft_length) {
    const double ratio = f2 / f1;
    const int K = ratio >= 6.0 ? 5 : static_cast<int>(std::floor(ratio));
    if (K < 2 || !(L > 0.0)) return before;
    const auto want = static_cast<uint64_t>(std::ceil(L * std::log(static_cast<double>(K + 1)) * fs));
    uint64_t most = kImpulseMaxFrames > after ? kImpulseMaxFrames - after : 0;
    if (fft_length > after) most = std::min<uint64_t>(most, fft_length - after);
    return std::max(before, std::min(want, most));
}

static const char* prepare_sweep(const FraSettings& cfg, Generator& staging, const StreamViews& input,"""),
    ("""    plan = {length, tail, before, record, fft_length};
    plan.period = period;""",
     """    plan = {length, tail, before, record, fft_length};
    plan.ir_before = kind == SWEEP_SYNCHRONIZED && !periodic
                         ? sweep_harmonics_before(log_rate, cfg.low_hz, cfg.high_hz, fs, before, search + tail, fft_length)
                         : before;
    plan.period = period;"""),
    ("""    const auto before = static_cast<int64_t>(plan.before);
    const auto after = static_cast<int64_t>(search + plan.tail);
    run.impulse.resize(static_cast<size_t>(before + after));""",
     """    const auto before = static_cast<int64_t>(plan.ir_before);  // the harmonics' responses kept (Section 13.3)
    const auto after = static_cast<int64_t>(search + plan.tail);
    run.impulse.resize(static_cast<size_t>(before + after));"""),
]
for a, b in REP:
    if s.count(a) != 1:
        raise SystemExit(f"not found once: {a[:70]!r}")
    s = s.replace(a, b)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("edited", p)
