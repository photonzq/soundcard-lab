"""One-off edit of engine/src/spectrum.h and spectrum.cpp for the user's case C of framework_plan.md, Section 101.3,
after edit_spectrum_review.py: while a correlation form is chosen, the pair's products and frame energies come from
transforms of their own with the Hann window whatever the spectrum's window (the spectrum's rows keep theirs; with
Hann already chosen, the spectrum's transforms serve); the plain correlation is divided by Hann's own correlation, and
the phase transform is not divided.

Argument: the folder that holds spectrum.h and spectrum.cpp.
"""
import os
import sys

DIR = sys.argv[1]


def edit(name, pairs):
    p = os.path.join(DIR, name)
    t = open(p, encoding="utf-8", newline="").read()
    crlf = "\r\n" in t
    t = t.replace("\r\n", "\n")
    for old, new in pairs:
        if t.count(old) != 1:
            sys.exit(f"{name}: expected one of {old[:70]!r}, found {t.count(old)}")
        t = t.replace(old, new)
    if crlf:
        t = t.replace("\n", "\r\n")
    open(p, "w", encoding="utf-8", newline="").write(t)
    print("edited", name)


edit("spectrum.h", [
    ("""// CROSS_CORRELATION and CROSS_CORRELATION_PHAT: the cross row holds the correlation of the pair against lag
// (welch_correlation), not a spectrum (framework_plan.md, Section 51). CROSS_REAL_SIGNED: the real part with its sign,
""", """// CROSS_CORRELATION and CROSS_CORRELATION_PHAT: the cross row holds the correlation of the pair against lag
// (welch_correlation), not a spectrum (framework_plan.md, Section 51), from transforms of the pair with the Hann window
// whatever the spectrum's window (Section 101.3). CROSS_REAL_SIGNED: the real part with its sign,
"""),
    ("""    double* xacc;     // 2 * (nfft / 2 + 1): the running average of conj(X_a) X_b (re, im)
""", """    double* xacc;     // 2 * (nfft / 2 + 1): the running average of conj(X_a) X_b (re, im)
    double* corr_window;  // nfft: Hann, for the correlation forms' own transforms of the pair while the spectrum's
                          // window is another (welch_set_cross); null otherwise
"""),
    ("""// i - nfft / 4 frames (positive: channel b later than channel a). Plain: the inverse transform of G_ab over the square
// root of the two channels' mean segment energies, averaged with G_ab's own weights in every mode (Peak hold and the
// vector average included), a correlation coefficient: one signal on both channels reads 1 at its lag. phat: the
// inverse transform of G_ab / |G_ab| (the
// phase transform), 1 at the lag of a pure delay. Both are divided by the window's own correlation at each lag, which
// the windowed segments carry into the product. Uses the Welch's transform buffers, so call it between feeds. Zero
// before the first segment or without a cross pair.
""", """// i - nfft / 4 frames (positive: channel b later than channel a). G_ab here comes from the pair's transforms with the
// Hann window, whatever the spectrum's window (framework_plan.md, Section 101.3). Plain: the inverse transform of G_ab
// over the square root of the two channels' mean segment energies, averaged with G_ab's own weights in every mode (Peak
// hold and the vector average included), and divided by Hann's own correlation at each lag, which the windowed segments
// carry into the product: a correlation coefficient, one signal on both channels reading 1 at its lag. phat: the
// inverse transform of G_ab / |G_ab| (the phase transform), not divided, which a pure delay makes 1 at its lag once the
// frames are many (Section 101.3). Uses the Welch's transform buffers, so call it between feeds. Zero before the first
// segment or without a cross pair.
"""),
])

edit("spectrum.cpp", [
    ("""    std::free(s->ovl_rho);
""", """    std::free(s->ovl_rho);
    std::free(s->corr_window);
"""),
    ("""    s->cross_form = form;
    s->cross_a = a;
    s->cross_b = b;
    s->cross_invert = form != CROSS_OFF && invert;
    welch_clear(s);
    return true;
}
""", """    // The correlation forms transform the pair again with Hann, unless the spectrum's window is Hann already
    // (framework_plan.md, Section 101.3): a narrow window, such as the default HFT144D, holds little of a delay near the
    // edge of the lags in a frame.
    const bool corr = form == CROSS_CORRELATION || form == CROSS_CORRELATION_PHAT;
    if (corr && s->cfg.window != WIN_HANN && s->corr_window == nullptr) {
        s->corr_window = static_cast<double*>(std::malloc(s->cfg.nfft * sizeof(double)));
        if (s->corr_window == nullptr || !window_fill_d(WIN_HANN, s->cfg.nfft, s->corr_window)) {
            std::free(s->corr_window);
            s->corr_window = nullptr;
            return false;
        }
    }
    s->cross_form = form;
    s->cross_a = a;
    s->cross_b = b;
    s->cross_invert = form != CROSS_OFF && invert;
    welch_clear(s);
    return true;
}
"""),
    ("""        if (s->cross_form != CROSS_OFF) {
            if (c == s->cross_a) {
                std::memcpy(s->spec_a, s->spec, (n + 2) * sizeof(double));
                energy_a = energy;
            }
            if (c == s->cross_b) {
                std::memcpy(s->spec_b, s->spec, (n + 2) * sizeof(double));
                energy_b = energy;
            }
        }
""", """        if (s->cross_form != CROSS_OFF && (c == s->cross_a || c == s->cross_b)) {
            double* dst = c == s->cross_a ? s->spec_a : s->spec_b;
            const bool corr = s->cross_form == CROSS_CORRELATION || s->cross_form == CROSS_CORRELATION_PHAT;
            if (corr && s->corr_window != nullptr) {
                // the correlation forms' own frame, with Hann (welch_set_cross); the spectrum's transform is done
                // with, so its buffer takes the frame
                energy = 0.0;
                for (uint32_t i = 0; i < n; ++i) {
                    s->buf[i] = (x[i] - mean) * s->corr_window[i];
                    energy += s->buf[i] * s->buf[i];
                }
                fft_reald_forward(s->fft, s->buf, dst, s->work);
            } else {
                std::memcpy(dst, s->spec, (n + 2) * sizeof(double));
            }
            (c == s->cross_a ? energy_a : energy_b) = energy;
        }
"""),
    ("""    // The window's circular autocorrelation, once: |W_k|^2 transformed back, over its value at lag 0. The windowed
    // segments' correlation is the signals' correlation times this, which lowers the peak at large lags and pulls it
    // towards lag 0; dividing by it removes both.
""", """    // The circular autocorrelation of the correlation forms' window, Hann, once: |W_k|^2 transformed back, over its
    // value at lag 0. The windowed segments' correlation is the signals' correlation times this, which lowers the plain
    // form's peak at large lags and pulls it towards lag 0; dividing by it removes both. The phase transform is not
    // divided: a pure delay makes it 1 at its lag once the frames are many, and the division would only raise the noise
    // at large lags (framework_plan.md, Section 101.3).
"""),
    ("""        fft_reald_forward(s->fft, s->window, s->spec, s->work);
        for (uint32_t k = 0; k < bins; ++k) {""", """        fft_reald_forward(s->fft, s->corr_window != nullptr ? s->corr_window : s->window, s->spec, s->work);
        for (uint32_t k = 0; k < bins; ++k) {"""),
    ("""        const double c = s->wcorr[j] > 1e-3 ? s->wcorr[j] : 1e-3;
        out[i] = s->buf[j] / norm / c;
""", """        const double c = phat ? 1.0 : (s->wcorr[j] > 1e-3 ? s->wcorr[j] : 1e-3);
        out[i] = s->buf[j] / norm / c;
"""),
])
