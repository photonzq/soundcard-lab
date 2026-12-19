"""C23 (performance_review.md, "Suggested optimizations"): sweep_power_spectrum (gateway/src/sweep_calc.cpp) built its
7-term Blackman-Harris window, seven cosines a sample, and the window's sums at every call. The Calibration page's
reading measures up to ten blocks of one length in a row (5 s at 192 kHz: 6.7 million cosines a block), each building
the same window again. The window of the last length asked for is now kept with its sums, shared by the threads that
measure (the reading, the sweeper) under a mutex held only to look it up or replace it; the sums are taken in the
same order as before, so every result is bit for bit what it was. The calibration code is left untouched. Argument:
the repository root.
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


edit("gateway/src/sweep_calc.cpp", [
    ("""#include <limits>

#include "engine_link.h\"""",
     """#include <limits>
#include <memory>
#include <mutex>

#include "engine_link.h\""""),
    ("""void sweep_power_spectrum(const double* x, size_t n, std::vector<double>* p, double* enbw) {
    std::vector<double> w;
    sweep_window(n, &w);
    double s = 0.0, s2 = 0.0, mean = 0.0;
    for (size_t i = 0; i < n; ++i) {
        s += w[i];
        s2 += w[i] * w[i];
        mean += x[i];
    }
    mean = n ? mean / static_cast<double>(n) : 0.0;""",
     """// The window of the last length asked for, with its sum and the sum of its squares (taken in the order the blocks'
// spectra took them), kept for the next block of that length: the Calibration page's reading measures up to ten blocks
// of one length in a row, 6.7 million cosines a window at 5 s and 192 kHz (performance_review.md, "Suggested
// optimizations", C23). Shared by the threads that measure; the mutex is held only to look it up or replace it.
struct SweepWindowSums {
    std::vector<double> w;
    double s = 0.0, s2 = 0.0;
};

static std::shared_ptr<const SweepWindowSums> sweep_window_for(size_t n) {
    static std::mutex mu;
    static std::shared_ptr<const SweepWindowSums> last;
    {
        std::lock_guard<std::mutex> lock(mu);
        if (last != nullptr && last->w.size() == n) return last;
    }
    auto made = std::make_shared<SweepWindowSums>();
    sweep_window(n, &made->w);
    for (size_t i = 0; i < n; ++i) {
        made->s += made->w[i];
        made->s2 += made->w[i] * made->w[i];
    }
    std::lock_guard<std::mutex> lock(mu);
    last = made;
    return made;
}

void sweep_power_spectrum(const double* x, size_t n, std::vector<double>* p, double* enbw) {
    const std::shared_ptr<const SweepWindowSums> ws = sweep_window_for(n);
    const std::vector<double>& w = ws->w;
    const double s = ws->s, s2 = ws->s2;
    double mean = 0.0;
    for (size_t i = 0; i < n; ++i) mean += x[i];
    mean = n ? mean / static_cast<double>(n) : 0.0;"""),
])
