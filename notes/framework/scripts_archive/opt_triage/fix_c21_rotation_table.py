"""C21 (performance_review.md, "Suggested optimizations"): the vector average (spectrum.cpp, process_segment) evaluated
cos and sin of the rotation to the trigger for every bin of every channel, although the rotation depends on the bin and
the segment's shift only. It is now evaluated once per segment into a table the channels share (Welch::rot, allocated
only for a vector average), with the same expressions, so every value stays bit for bit what it was; a segment of
C channels takes N/2 + 1 pairs instead of C (N/2 + 1). Argument: the repository root.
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


edit("engine/src/spectrum.h", [
    ("""    double* vacc;     // vector average: channels * 2 * (nfft / 2 + 1), the running average of X_k (re, im)
""",
     """    double* vacc;     // vector average: channels * 2 * (nfft / 2 + 1), the running average of X_k (re, im)
    double* rot;      // vector average only: 2 * (nfft / 2 + 1), the segment's rotation to its trigger (cos, sin),
                      // shared by the channels (performance_review.md, "Suggested optimizations", C21)
"""),
])

edit("engine/src/spectrum.cpp", [
    ("""    s->vacc = static_cast<double*>(std::calloc(2 * size_t{bins} * cfg->channels, sizeof(double)));
    if (!s->fft || !s->window || !s->segment || !s->buf || !s->work || !s->spec || !s->spec_a || !s->spec_b ||
        !s->acc || !s->xacc || !s->vacc || !window_fill_d(cfg->window, n, s->window)) {""",
     """    s->vacc = static_cast<double*>(std::calloc(2 * size_t{bins} * cfg->channels, sizeof(double)));
    if (cfg->vector) s->rot = static_cast<double*>(std::malloc(2 * size_t{bins} * sizeof(double)));
    if (!s->fft || !s->window || !s->segment || !s->buf || !s->work || !s->spec || !s->spec_a || !s->spec_b ||
        !s->acc || !s->xacc || !s->vacc || (cfg->vector && !s->rot) || !window_fill_d(cfg->window, n, s->window)) {"""),
    ("""    std::free(s->vacc);
    std::free(s->wcorr);""",
     """    std::free(s->vacc);
    std::free(s->rot);
    std::free(s->wcorr);"""),
    ("""    const bool replace = mode == AVG_NONE || s->segments == 0;
    for (uint32_t c = 0; c < s->cfg.channels; ++c) {""",
     """    const bool replace = mode == AVG_NONE || s->segments == 0;
    if (s->cfg.vector) {  // the rotation to the trigger, exp(-i 2 pi k shift / n): the same for every channel
        const double step = -2.0 * 3.14159265358979323846 * s->shift / n;
        for (uint32_t k = 0; k < bins; ++k) {
            s->rot[2 * k] = std::cos(step * k);
            s->rot[2 * k + 1] = std::sin(step * k);
        }
    }
    for (uint32_t c = 0; c < s->cfg.channels; ++c) {"""),
    ("""            double* v = s->vacc + 2 * size_t{c} * bins;
            const double step = -2.0 * 3.14159265358979323846 * s->shift / n;
            for (uint32_t k = 0; k < bins; ++k) {
                const double cr = std::cos(step * k), ci = std::sin(step * k);""",
     """            double* v = s->vacc + 2 * size_t{c} * bins;
            for (uint32_t k = 0; k < bins; ++k) {
                const double cr = s->rot[2 * k], ci = s->rot[2 * k + 1];"""),
])
