"""C22 (performance_review.md, "Suggested optimizations"): welch_correlation (spectrum.cpp) took the largest
cross-spectrum magnitude with a hypot per bin also for the plain correlation, which never uses it, and with the phase
transform took every bin's hypot twice (once for the largest, once to divide by it). The magnitudes are now taken only
for the phase transform, once, kept in the scratch buffer the inverse overwrites afterwards; the values and their order
are unchanged, so the result is bit for bit what it was. Argument: the repository root.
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


edit("engine/src/spectrum.cpp", [
    ("""    double big = 0.0;
    for (uint32_t k = 0; k < bins; ++k)
        big = std::fmax(big, std::hypot(s->xacc[2 * k], s->xacc[2 * k + 1]));
    for (uint32_t k = 0; k < bins; ++k) {
        double re = s->xacc[2 * k], im = s->xacc[2 * k + 1];
        if (phat) {  // unit magnitude; a bin far below the largest carries no phase worth keeping
            const double m = std::hypot(re, im);
            if (m > 1e-12 * big) { re /= m; im /= m; } else { re = 0.0; im = 0.0; }
        }
        s->spec[2 * k] = re;
        s->spec[2 * k + 1] = im;
    }""",
     """    if (phat) {  // unit magnitude; a bin far below the largest carries no phase worth keeping
        // each bin's magnitude once, kept in buf until the inverse overwrites it; the plain correlation needs none
        // (performance_review.md, "Suggested optimizations", C22)
        double big = 0.0;
        for (uint32_t k = 0; k < bins; ++k) {
            s->buf[k] = std::hypot(s->xacc[2 * k], s->xacc[2 * k + 1]);
            big = std::fmax(big, s->buf[k]);
        }
        for (uint32_t k = 0; k < bins; ++k) {
            double re = s->xacc[2 * k], im = s->xacc[2 * k + 1];
            const double m = s->buf[k];
            if (m > 1e-12 * big) { re /= m; im /= m; } else { re = 0.0; im = 0.0; }
            s->spec[2 * k] = re;
            s->spec[2 * k + 1] = im;
        }
    } else {
        std::memcpy(s->spec, s->xacc, 2 * size_t{bins} * sizeof(double));
    }"""),
])
