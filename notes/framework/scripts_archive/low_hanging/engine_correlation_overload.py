"""Engine part of the low-hanging analyser features (framework_plan.md, Section 51): the cross row's two correlation
forms (the inverse transform of the averaged cross-spectrum, plain or with the phase transform, corrected by the
window's own correlation) and the rejection of clipped segments from the spectrum's average, with its count in the
result header. Each replacement must match once; prints each file changed.
Run from the repository root:  python engine_correlation_overload.py
"""
from pathlib import Path


def edit(path, pairs):
    p = Path(path)
    t = p.read_text(encoding="utf-8")
    for old, new in pairs:
        n = t.count(old)
        if n != 1:
            raise SystemExit(f"{path}: expected one of {old[:70]!r}, found {n}")
        t = t.replace(old, new)
    p.write_text(t, encoding="utf-8", newline="")
    print("changed", path)


edit("engine/src/spectrum.h", [
    ("enum CrossForm : uint32_t { CROSS_OFF = 0, CROSS_MAGNITUDE = 1, CROSS_REAL = 2 };",
     "// CROSS_CORRELATION and CROSS_CORRELATION_PHAT: the cross row holds the correlation of the pair against lag\n"
     "// (welch_correlation), not a spectrum (framework_plan.md, Section 51).\n"
     "enum CrossForm : uint32_t {\n"
     "    CROSS_OFF = 0, CROSS_MAGNITUDE = 1, CROSS_REAL = 2, CROSS_CORRELATION = 3, CROSS_CORRELATION_PHAT = 4\n"
     "};"),
    ("    uint32_t average_count;  // N: the linear average stops at N segments (0: never); the exponential's time constant\n};",
     "    uint32_t average_count;  // N: the linear average stops at N segments (0: never); the exponential's time constant\n"
     "    bool reject_overload;    // leave out of the average a segment holding a sample at or above 0.999 FS\n};"),
    ("    uint64_t segments;    // segments in the average (linear: at most average_count)",
     "    uint64_t segments;    // segments in the average (linear: at most average_count)\n"
     "    uint64_t rejected;    // segments left out since the average started, for a clipped sample (reject_overload)\n"
     "    double* wcorr;        // nfft: the window's circular autocorrelation over its value at lag 0, made when the\n"
     "                          // first correlation is asked for (welch_correlation)"),
    ("void welch_cross(const Welch* s, bool density, double* out);",
     "void welch_cross(const Welch* s, bool density, double* out);\n"
     "// The pair's correlation against lag, from the averaged cross-spectrum: welch_bins values, value i at lag\n"
     "// i - nfft / 4 frames (positive: channel b later than channel a). Plain: the inverse transform of G_ab over the square\n"
     "// root of the two channels' mean powers, a correlation coefficient. phat: the inverse transform of G_ab / |G_ab| (the\n"
     "// phase transform), 1 at the lag of a pure delay. Both are divided by the window's own correlation at each lag, which\n"
     "// the windowed segments carry into the product. Uses the Welch's transform buffers, so call it between feeds. Zero\n"
     "// before the first segment or without a cross pair."),
])

edit("engine/src/spectrum.cpp", [
    ("    std::free(s->xacc);\n    std::memset(s, 0, sizeof(*s));",
     "    std::free(s->xacc);\n    std::free(s->wcorr);\n    std::memset(s, 0, sizeof(*s));"),
    ("    std::memset(s->xacc, 0, 2 * size_t{welch_bins(s)} * sizeof(double));\n    s->segments = 0;\n    s->fill = 0;",
     "    std::memset(s->xacc, 0, 2 * size_t{welch_bins(s)} * sizeof(double));\n    s->segments = 0;\n    s->rejected = 0;\n"
     "    s->fill = 0;"),
    ("""        if (++s->fill == n) {
            if (!s->held && !welch_complete(s)) {
                process_segment(s);
                ++done;
            }""",
     """        if (++s->fill == n) {
            if (!s->held && !welch_complete(s)) {
                // a segment that clipped is counted and left out, when the user asks for it (Section 51)
                bool clipped = false;
                if (s->cfg.reject_overload)
                    for (size_t i = 0; i < size_t{n} * ch && !clipped; ++i) clipped = !(std::fabs(s->segment[i]) < 0.999f);
                if (clipped) {
                    ++s->rejected;
                } else {
                    process_segment(s);
                    ++done;
                }
            }"""),
    ("""void welch_cross(const Welch* s, bool density, double* out) {""",
     """void welch_correlation(Welch* s, bool phat, double* out) {
    const uint32_t n = s->cfg.nfft, bins = n / 2 + 1, quarter = n / 4;
    if (s->segments == 0 || s->cross_form == CROSS_OFF) {
        for (uint32_t i = 0; i < bins; ++i) out[i] = 0.0;
        return;
    }
    // The window's circular autocorrelation, once: |W_k|^2 transformed back, over its value at lag 0. The windowed
    // segments' correlation is the signals' correlation times this, which lowers the peak at large lags and pulls it
    // towards lag 0; dividing by it removes both.
    if (s->wcorr == nullptr) {
        s->wcorr = static_cast<double*>(std::malloc(n * sizeof(double)));
        if (s->wcorr == nullptr) {
            for (uint32_t i = 0; i < bins; ++i) out[i] = 0.0;
            return;
        }
        fft_reald_forward(s->fft, s->window, s->spec, s->work);
        for (uint32_t k = 0; k < bins; ++k) {
            s->spec[2 * k] = s->spec[2 * k] * s->spec[2 * k] + s->spec[2 * k + 1] * s->spec[2 * k + 1];
            s->spec[2 * k + 1] = 0.0;
        }
        fft_reald_inverse(s->fft, s->spec, s->wcorr);
        const double w0 = s->wcorr[0] > 0.0 ? s->wcorr[0] : 1.0;
        for (uint32_t i = 0; i < n; ++i) s->wcorr[i] /= w0;
    }
    double big = 0.0;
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
    }
    fft_reald_inverse(s->fft, s->spec, s->buf);  // x_n = (1/N) sum_k X_k e^{+2 pi i k n / N}
    double norm = 1.0;
    if (!phat) {  // the mean power of each channel: (1/N) sum over the whole spectrum of |X_k|^2, as the inverse at lag 0
        const double* aa = s->acc + size_t{s->cross_a} * bins;
        const double* bb = s->acc + size_t{s->cross_b} * bins;
        double pa = aa[0] + aa[bins - 1], pb = bb[0] + bb[bins - 1];
        for (uint32_t k = 1; k + 1 < bins; ++k) { pa += 2.0 * aa[k]; pb += 2.0 * bb[k]; }
        norm = std::sqrt((pa / n) * (pb / n));
        if (!(norm > 0.0)) norm = 1.0;
    }
    for (uint32_t i = 0; i < bins; ++i) {
        const uint32_t j = (i + n - quarter) % n;  // lag i - n/4, modulo n
        const double c = s->wcorr[j] > 1e-3 ? s->wcorr[j] : 1e-3;
        out[i] = s->buf[j] / norm / c;
    }
}

void welch_cross(const Welch* s, bool density, double* out) {"""),
])

edit("engine/src/live.cpp", [
    ("""    if (w->cross_form != CROSS_OFF) {
        // The cross row: |G_ab| or max(Re G_ab, 0+), in the same scaling as the channels' rows.
        const bool density = L->scaling == SCALE_DENSITY_DB;""",
     """    if (w->cross_form == CROSS_CORRELATION || w->cross_form == CROSS_CORRELATION_PHAT) {
        // The cross row as the pair's correlation against lag, linear, lags -nfft/4 .. nfft/4 (Section 51)
        welch_correlation(w, w->cross_form == CROSS_CORRELATION_PHAT, L->cross);
        for (uint32_t i = 0; i < bins; ++i) v[ch * bins + i] = static_cast<float>(L->cross[i]);
        rows = ch + 1;
        flags |= RESF_CROSS;
    } else if (w->cross_form != CROSS_OFF) {
        // The cross row: |G_ab| or max(Re G_ab, 0+), in the same scaling as the channels' rows.
        const bool density = L->scaling == SCALE_DENSITY_DB;"""),
    ("""    b->equivalent_segments = welch_equivalent_segments(w);""",
     """    b->equivalent_segments = welch_equivalent_segments(w);
    b->rejected_segments = w->rejected;"""),
])

edit("engine/src/results_layout.h", [
    ("""    uint32_t cross_form;        // spectrum: 0 no cross row, 1 |G_ab|, 2 max(Re G_ab, 0+) (CrossForm, spectrum.h)""",
     """    uint32_t cross_form;        // spectrum: 0 no cross row, 1 |G_ab|, 2 max(Re G_ab, 0+), 3 and 4 the correlation
                                // against lag, plain and phase-transformed (CrossForm, spectrum.h)"""),
    ("""    double equivalent_segments; // spectrum: the equivalent count of averaged segments (2N - 1 for a settled exponential)
    uint8_t pad[256 - 152];""",
     """    double equivalent_segments; // spectrum: the equivalent count of averaged segments (2N - 1 for a settled exponential)
    uint64_t rejected_segments; // spectrum: segments left out for a clipped sample since the average started
    uint8_t pad[256 - 160];"""),
    ("static_assert(offsetof(ResultBuffer, pad) == 152);",
     "static_assert(offsetof(ResultBuffer, rejected_segments) == 152, \"result buffer layout\");\n"
     "static_assert(offsetof(ResultBuffer, pad) == 160);"),
])

edit("engine/apps/engine_main.cpp", [
    ("""                const bool triggered = (r->iargs[2] & (1u << 16)) != 0;""",
     """                const bool triggered = (r->iargs[2] & (1u << 16)) != 0;
                const bool reject = (r->iargs[2] & (1u << 17)) != 0;  // leave clipped segments out (Section 51)"""),
    ("""                c.average_count = static_cast<uint32_t>(r->iargs[3]);""",
     """                c.average_count = static_cast<uint32_t>(r->iargs[3]);
                c.reject_overload = reject;"""),
    ("""                if (r->iargs[0] < CROSS_OFF || r->iargs[0] > CROSS_REAL) {""",
     """                if (r->iargs[0] < CROSS_OFF || r->iargs[0] > CROSS_CORRELATION_PHAT) {"""),
])
