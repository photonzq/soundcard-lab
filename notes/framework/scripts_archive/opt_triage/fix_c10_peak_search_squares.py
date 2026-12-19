"""C10 (performance_review.md, "Suggested optimizations"): meas_peak_frequency (gateway/src/measure.cpp) took the
magnitude of every bin with hypot into an array (4 194 305 bins, 32 MiB, for 10 s at 192 kHz) to find the largest; the
search now compares squared magnitudes and takes hypot of only the three bins of the parabola, which keeps its
logarithms as they were. The bin found is the same unless two bins' magnitudes agree to within a few parts in 10^16,
where either is the line's. Run after fix_c9_constant_trace.py (it edits the same function). Argument: the repository
root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        if s.count(a) != 1:
            sys.exit(f"{rel}: not found once: {a[:80]!r}")
        s = s.replace(a, b)
    p.write_bytes(s.replace("\n", eol).encode("utf-8"))
    print("edited", rel)


edit("gateway/src/measure.cpp", [
    ("""    const int64_t B = static_cast<int64_t>(nfft / 2 + 1);
    std::vector<double> spec(B);
    for (int64_t k = 0; k < B; ++k) spec[k] = std::hypot(X[2 * k], X[2 * k + 1]);
    const int64_t k_min = static_cast<int64_t>(std::ceil(2.0 * static_cast<double>(nfft) / static_cast<double>(n)));
    if (k_min + 2 >= B) return kNaN;
    const int64_t k = k_min + argmax(spec.data() + k_min, B - 1 - k_min);
    if (spec[k] <= 0) return kNaN;
    const double a = std::log(std::max(spec[k - 1], 1e-300)), b = std::log(std::max(spec[k], 1e-300)),
                 c = std::log(std::max(spec[k + 1], 1e-300));""",
     """    const int64_t B = static_cast<int64_t>(nfft / 2 + 1);
    const int64_t k_min = static_cast<int64_t>(std::ceil(2.0 * static_cast<double>(nfft) / static_cast<double>(n)));
    if (k_min + 2 >= B) return kNaN;
    // The largest bin by its squared magnitude, the first of equals as argmax takes it; only the parabola's three bins
    // take a hypot, so no array of magnitudes is kept (performance_review.md, "Suggested optimizations", C10). The bin
    // is the one the magnitudes give unless two agree to within a few parts in 10^16.
    const auto sq = [&](int64_t i) { return X[2 * i] * X[2 * i] + X[2 * i + 1] * X[2 * i + 1]; };
    const auto mag = [&](int64_t i) { return std::hypot(X[2 * i], X[2 * i + 1]); };
    int64_t k = k_min;
    double best = sq(k_min);
    for (int64_t i = k_min + 1; i < B - 1; ++i) {
        const double s = sq(i);
        if (s > best) {
            best = s;
            k = i;
        }
    }
    const double mk = mag(k);
    if (mk <= 0) return kNaN;
    const double a = std::log(std::max(mag(k - 1), 1e-300)), b = std::log(std::max(mk, 1e-300)),
                 c = std::log(std::max(mag(k + 1), 1e-300));"""),
])
