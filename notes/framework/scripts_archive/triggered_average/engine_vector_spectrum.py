"""The spectrum's vector (synchronous) average in the engine's Welch average (framework_plan.md, Section 52).

With WelchConfig.vector set, each segment's complex spectrum, rotated by the fractional offset of its start from the
trigger (welch_set_shift), is averaged as a complex number with the weights of the average mode (linear or
exponential); the power rows then hold |mean X_k|^2, the power of the FFT of the time-averaged frame. The power
average acc is replaced by that, so welch_power and everything after it read the vector average unchanged. The cross
row keeps the average of each segment's products.

Each edit replaces text that must occur exactly once, unless its new text is there already: a second run changes
nothing. The files keep their line ends.

Usage: python engine_vector_spectrum.py <repository root>
"""
import sys
from pathlib import Path

EDITS = {
    "engine/src/spectrum.h": [
        ("    bool reject_overload;    // leave out of the average a segment holding a sample at or above 0.999 FS\n",
         "    bool reject_overload;    // leave out of the average a segment holding a sample at or above 0.999 FS\n"
         "    bool vector;             // average the complex spectra, each rotated to its trigger (welch_set_shift), not the\n"
         "                             // powers: the power of the FFT of the time-averaged frame (Section 52)\n"),
        ("    double* xacc;     // 2 * (nfft / 2 + 1): the running average of conj(X_a) X_b (re, im)\n",
         "    double* xacc;     // 2 * (nfft / 2 + 1): the running average of conj(X_a) X_b (re, im)\n"
         "    double* vacc;     // vector average: channels * 2 * (nfft / 2 + 1), the running average of X_k (re, im)\n"
         "    double shift;     // vector average: frames from the trigger to the next segment's start, 0 to 1\n"),
        ("void welch_hold(Welch* s, bool held);\n",
         "void welch_hold(Welch* s, bool held);\n"
         "// The vector average: the next segment starts `frames` (0 to 1) after its trigger; its spectrum is rotated by\n"
         "// exp(-i 2 pi k frames / nfft) before it is averaged, which aligns it to the trigger to a fraction of a frame.\n"
         "inline void welch_set_shift(Welch* s, double frames) { s->shift = frames; }\n"),
    ],
    "engine/src/spectrum.cpp": [
        ("    s->xacc = static_cast<double*>(std::calloc(2 * size_t{bins}, sizeof(double)));\n",
         "    s->xacc = static_cast<double*>(std::calloc(2 * size_t{bins}, sizeof(double)));\n"
         "    s->vacc = static_cast<double*>(std::calloc(2 * size_t{bins} * cfg->channels, sizeof(double)));\n"),
        ("        !s->acc || !s->xacc || !window_fill_d(cfg->window, n, s->window)) {",
         "        !s->acc || !s->xacc || !s->vacc || !window_fill_d(cfg->window, n, s->window)) {"),
        ("    std::free(s->xacc);\n    std::free(s->wcorr);\n",
         "    std::free(s->xacc);\n    std::free(s->vacc);\n    std::free(s->wcorr);\n"),
        ("    std::memset(s->xacc, 0, 2 * size_t{welch_bins(s)} * sizeof(double));\n    s->segments = 0;\n",
         "    std::memset(s->xacc, 0, 2 * size_t{welch_bins(s)} * sizeof(double));\n"
         "    std::memset(s->vacc, 0, 2 * size_t{welch_bins(s)} * s->cfg.channels * sizeof(double));\n"
         "    s->segments = 0;\n"),
        ("        fft_reald_forward(s->fft, s->buf, s->spec, s->work);\n"
         "        double* a = s->acc + size_t{c} * bins;\n"
         "        for (uint32_t k = 0; k < bins; ++k) {\n"
         "            double re = s->spec[2 * k], im = s->spec[2 * k + 1], p = re * re + im * im;\n"
         "            if (replace) a[k] = p;\n"
         "            else if (mode == AVG_PEAK_HOLD) a[k] = p > a[k] ? p : a[k];\n"
         "            else a[k] += (p - a[k]) * w;\n"
         "        }\n",
         "        fft_reald_forward(s->fft, s->buf, s->spec, s->work);\n"
         "        double* a = s->acc + size_t{c} * bins;\n"
         "        if (s->cfg.vector) {\n"
         "            // the complex spectrum rotated to the trigger, X_k exp(-i 2 pi k shift / n), averaged as a complex\n"
         "            // number; the power row is the power of that mean (Section 52)\n"
         "            double* v = s->vacc + 2 * size_t{c} * bins;\n"
         "            const double step = -2.0 * 3.14159265358979323846 * s->shift / n;\n"
         "            for (uint32_t k = 0; k < bins; ++k) {\n"
         "                const double cr = std::cos(step * k), ci = std::sin(step * k);\n"
         "                const double re = s->spec[2 * k] * cr - s->spec[2 * k + 1] * ci;\n"
         "                const double im = s->spec[2 * k] * ci + s->spec[2 * k + 1] * cr;\n"
         "                if (replace) { v[2 * k] = re; v[2 * k + 1] = im; }\n"
         "                else { v[2 * k] += (re - v[2 * k]) * w; v[2 * k + 1] += (im - v[2 * k + 1]) * w; }\n"
         "                a[k] = v[2 * k] * v[2 * k] + v[2 * k + 1] * v[2 * k + 1];\n"
         "            }\n"
         "        } else {\n"
         "            for (uint32_t k = 0; k < bins; ++k) {\n"
         "                double re = s->spec[2 * k], im = s->spec[2 * k + 1], p = re * re + im * im;\n"
         "                if (replace) a[k] = p;\n"
         "                else if (mode == AVG_PEAK_HOLD) a[k] = p > a[k] ? p : a[k];\n"
         "                else a[k] += (p - a[k]) * w;\n"
         "            }\n"
         "        }\n"),
    ],
}


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    root = Path(sys.argv[1])
    for rel, edits in EDITS.items():
        p = root / rel
        raw = p.read_text(encoding="utf-8")
        crlf = "\r\n" in raw
        s = raw.replace("\r\n", "\n")
        done = 0
        for old, new in edits:
            if new in s:
                continue
            if s.count(old) != 1:
                sys.exit(f"{rel}: {s.count(old)} places for {old[:60]!r}; stopped")
            s = s.replace(old, new)
            done += 1
        if done:
            p.write_text(s.replace("\n", "\r\n") if crlf else s, encoding="utf-8", newline="")
        print(f"{rel}: {done} edits")


if __name__ == "__main__":
    main()
