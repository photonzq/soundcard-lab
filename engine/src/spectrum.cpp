#include "spectrum.h"

#include <cmath>
#include <cstdlib>
#include <cstring>

static const double kPi = 3.14159265358979323846;

const char* window_name(WindowKind w) {
    switch (w) {
    case WIN_RECT: return "rectangular";
    case WIN_HANN: return "hann";
    case WIN_BLACKMAN_HARRIS: return "blackman-harris";
    case WIN_FLATTOP: return "flattop";
    default: return "unknown";
    }
}

// Sum of cosines a0 - a1 cos(x) + a2 cos(2x) - ..., x = 2 pi n / N (periodic, as scipy.signal.get_window with
// fftbins=True).
static void cosine_sum(const double* a, int terms, uint32_t n, float* w) {
    for (uint32_t i = 0; i < n; ++i) {
        double x = 2.0 * kPi * i / n, v = 0.0;
        for (int k = 0; k < terms; ++k) v += ((k % 2) ? -a[k] : a[k]) * std::cos(k * x);
        w[i] = static_cast<float>(v);
    }
}

bool window_fill(WindowKind kind, uint32_t n, float* w) {
    // Coefficients as in scipy.signal.windows (hann; blackmanharris; flattop).
    static const double hann[2] = {0.5, 0.5};
    static const double bh[4] = {0.35875, 0.48829, 0.14128, 0.01168};
    static const double ft[5] = {0.21557895, 0.41663158, 0.277263158, 0.083578947, 0.006947368};
    switch (kind) {
    case WIN_RECT:
        for (uint32_t i = 0; i < n; ++i) w[i] = 1.0f;
        return true;
    case WIN_HANN: cosine_sum(hann, 2, n, w); return true;
    case WIN_BLACKMAN_HARRIS: cosine_sum(bh, 4, n, w); return true;
    case WIN_FLATTOP: cosine_sum(ft, 5, n, w); return true;
    default: return false;
    }
}

bool welch_init(Welch* s, const WelchConfig* cfg) {
    std::memset(s, 0, sizeof(*s));
    if (cfg->nfft < 2 || cfg->hop == 0 || cfg->hop > cfg->nfft || cfg->channels == 0 || cfg->sample_rate <= 0)
        return false;
    s->cfg = *cfg;
    const uint32_t n = cfg->nfft, bins = n / 2 + 1;
    s->fft = fft_real_create(n);
    s->window = static_cast<float*>(std::malloc(n * sizeof(float)));
    s->segment = static_cast<float*>(std::malloc(size_t{n} * cfg->channels * sizeof(float)));
    s->buf = static_cast<float*>(std::malloc(n * sizeof(float)));
    s->work = static_cast<float*>(std::malloc(n * sizeof(float)));
    s->spec = static_cast<float*>(std::malloc((n + 2) * sizeof(float)));
    s->acc = static_cast<double*>(std::calloc(size_t{bins} * cfg->channels, sizeof(double)));
    if (!s->fft || !s->window || !s->segment || !s->buf || !s->work || !s->spec || !s->acc ||
        !window_fill(cfg->window, n, s->window)) {
        welch_free(s);
        return false;
    }
    for (uint32_t i = 0; i < n; ++i) {
        s->sum_w += s->window[i];
        s->sum_w2 += double{s->window[i]} * s->window[i];
    }
    return true;
}

void welch_free(Welch* s) {
    fft_real_destroy(s->fft);
    std::free(s->window);
    std::free(s->segment);
    std::free(s->buf);
    std::free(s->work);
    std::free(s->spec);
    std::free(s->acc);
    std::memset(s, 0, sizeof(*s));
}

void welch_clear(Welch* s) {
    std::memset(s->acc, 0, size_t{welch_bins(s)} * s->cfg.channels * sizeof(double));
    s->segments = 0;
    s->fill = 0;
    s->have_index = false;
}

void welch_break(Welch* s) { s->fill = 0; }

// Window, transform and accumulate the full segment of every channel, then keep its last nfft - hop samples.
static void process_segment(Welch* s) {
    const uint32_t n = s->cfg.nfft, bins = n / 2 + 1;
    for (uint32_t c = 0; c < s->cfg.channels; ++c) {
        const float* x = s->segment + size_t{c} * n;
        double mean = 0.0;
        if (s->cfg.detrend_mean) {
            for (uint32_t i = 0; i < n; ++i) mean += x[i];
            mean /= n;
        }
        for (uint32_t i = 0; i < n; ++i) s->buf[i] = static_cast<float>((x[i] - mean) * s->window[i]);
        fft_real_forward(s->fft, s->buf, s->spec, s->work);
        double* a = s->acc + size_t{c} * bins;
        const AverageMode mode = s->cfg.average;
        // Weight of the new segment: 1/(m + 1) for the mean of m + 1 segments, at least 1/N for the exponential.
        double w = 1.0 / static_cast<double>(s->segments + 1);
        if (mode == AVG_EXPONENTIAL && s->cfg.average_count > 0 && s->segments + 1 > s->cfg.average_count)
            w = 1.0 / s->cfg.average_count;
        for (uint32_t k = 0; k < bins; ++k) {
            double re = s->spec[2 * k], im = s->spec[2 * k + 1], p = re * re + im * im;
            if (mode == AVG_NONE || s->segments == 0) a[k] = p;
            else if (mode == AVG_PEAK_HOLD) a[k] = p > a[k] ? p : a[k];
            else a[k] += (p - a[k]) * w;
        }
    }
    if (s->segments == 0 || s->cfg.average == AVG_NONE) s->acc_first_index = s->seg_first_index;
    s->acc_end_index = s->seg_first_index + n;
    if (s->cfg.average == AVG_NONE) s->segments = 1;
    else ++s->segments;
    const uint32_t keep = n - s->cfg.hop;
    for (uint32_t c = 0; c < s->cfg.channels; ++c) {
        float* x = s->segment + size_t{c} * n;
        std::memmove(x, x + s->cfg.hop, keep * sizeof(float));
    }
    s->fill = keep;
    s->seg_first_index += s->cfg.hop;
}

uint32_t welch_feed(Welch* s, const sample_t* frames, uint64_t n_frames, uint64_t first_index) {
    if (s->have_index && first_index != s->next_index) welch_break(s);
    s->have_index = true;
    s->next_index = first_index + n_frames;
    const uint32_t n = s->cfg.nfft, ch = s->cfg.channels;
    uint32_t done = 0;
    for (uint64_t f = 0; f < n_frames; ++f) {
        if (s->fill == 0) s->seg_first_index = first_index + f;
        const sample_t* fr = frames + f * ch;
        for (uint32_t c = 0; c < ch; ++c) s->segment[size_t{c} * n + s->fill] = fr[c];
        if (++s->fill == n) {
            if (welch_complete(s)) {  // the linear average is full: keep segmenting, add nothing
                const uint32_t keep = n - s->cfg.hop;
                for (uint32_t c = 0; c < ch; ++c) {
                    float* x = s->segment + size_t{c} * n;
                    std::memmove(x, x + s->cfg.hop, keep * sizeof(float));
                }
                s->fill = keep;
                s->seg_first_index += s->cfg.hop;
                continue;
            }
            process_segment(s);
            ++done;
        }
    }
    return done;
}

static void spectrum_out(const Welch* s, uint32_t channel, double scale, double* out) {
    const uint32_t n = s->cfg.nfft, bins = n / 2 + 1;
    if (s->segments == 0) {
        std::memset(out, 0, bins * sizeof(double));
        return;
    }
    const double* a = s->acc + size_t{channel} * bins;
    const double k0 = scale;
    for (uint32_t k = 0; k < bins; ++k) {
        bool edge = (k == 0) || (n % 2 == 0 && k == n / 2);  // DC and Nyquist are not doubled
        out[k] = a[k] * k0 * (edge ? 1.0 : 2.0);
    }
}

void welch_density(const Welch* s, uint32_t channel, double* out) {
    spectrum_out(s, channel, 1.0 / (s->cfg.sample_rate * s->sum_w2), out);
}

void welch_power(const Welch* s, uint32_t channel, double* out) {
    spectrum_out(s, channel, 1.0 / (s->sum_w * s->sum_w), out);
}

bool welch_complete(const Welch* s) {
    return s->cfg.average == AVG_LINEAR && s->cfg.average_count > 0 && s->segments >= s->cfg.average_count;
}

double welch_enbw_bins(const Welch* s) { return s->cfg.nfft * s->sum_w2 / (s->sum_w * s->sum_w); }
