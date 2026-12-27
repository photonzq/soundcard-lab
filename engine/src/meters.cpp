// Meters of a capture stream (meters.h).
#include "meters.h"

#include <cmath>
#include <complex>
#include <cstring>

namespace {

constexpr double kPi = 3.14159265358979323846;
// IEC 61672-1:2013, Annex E ("Analytical expressions for frequency-weightings C, A, and Z"): exact pole frequencies
// are defined from f_r = 1000 Hz, f_L = 10^1.5 Hz, f_H = 10^3.9 Hz, f_A = 10^2.45 Hz, D = sqrt(1/2) via
//   b = (1 / (1 - D)) * [f_r^2 + (f_L^2 * f_H^2) / f_r^2 - D * (f_L^2 + f_H^2)],  c = f_L^2 * f_H^2,
//   f_1 = sqrt((-b - sqrt(b^2 - 4c)) / 2) ~= 20.598997 Hz,  f_4 = sqrt((-b + sqrt(b^2 - 4c)) / 2) ~= 12194.217 Hz,
//   f_2 = ((3 - sqrt(5)) / 2) * f_A ~= 107.65265 Hz,        f_3 = ((3 + sqrt(5)) / 2) * f_A ~= 737.86223 Hz.
// The constants below are these expressions' values rounded to eight significant figures (within 1.3e-8 of them,
// 1.5e-7 dB in the weighting from 10 Hz to 20 kHz); they stay literal so that meters_checks compares the same numbers
// (framework_plan.md, Section 167). Annex E's own printed digits were not seen: only the standard's contents list,
// which names Annex E and clause 5.8, was read.
constexpr double kF1 = 20.598997, kF2 = 107.65265, kF3 = 737.86223, kF4 = 12194.217;
// IEC 61672-1:2013, §5.8: nominal exponential time-weighting constants, Fast = 0.125 s (125 ms) and Slow = 1.0 s.
constexpr double kTauFast = 0.125, kTauSlow = 1.0;

// Map the analog pole s = -a through s = c (1 - z^-1)/(1 + z^-1), giving z = (c - a)/(c + a).
// At digital frequency fw the substitution gives s = i c tan(pi fw/fs), so choosing c = 2 pi fw/tan(pi fw/fs)
// matches that analog frequency. The default c = 2 fs is the unwarped transform.
double z_pole(double fs, double f, double fw) {
    const double a = 2.0 * kPi * f;
    double c = 2.0 * fs;
    if (fw > 0.0) {
        const double w = 2.0 * kPi * fw;
        c = w / std::tan(w / (2.0 * fs));
    }
    return (c - a) / (c + a);
}

// A biquad with zeros z1, z2 and poles p1, p2 (all real), unit gain factor.
MeterBiquad biquad(double z1, double z2, double p1, double p2) {
    MeterBiquad b;
    b.b0 = 1.0;
    b.b1 = -(z1 + z2);
    b.b2 = z1 * z2;
    b.a1 = -(p1 + p2);
    b.a2 = p1 * p2;
    b.s1 = b.s2 = 0.0;
    return b;
}

std::complex<double> response(const MeterBiquad* q, int n, double fs, double f) {
    const std::complex<double> z1 = std::polar(1.0, -2.0 * kPi * f / fs);
    const std::complex<double> z2 = z1 * z1;
    std::complex<double> h = 1.0;
    for (int i = 0; i < n; ++i)
        h *= (q[i].b0 + q[i].b1 * z1 + q[i].b2 * z2) / (1.0 + q[i].a1 * z1 + q[i].a2 * z2);
    return h;
}

// The A (n = 3) or C (n = 2) weighting as biquads, normalised to 1 at 1 kHz.
int design(double fs, MeterWeighting w, MeterBiquad* q) {
    // The analog A and C responses have four and two zeros at s=0 respectively, and both have two zeros
    // at infinity. The bilinear transform puts them at z=1 (DC) and z=-1 (Nyquist).
    const double p1 = z_pole(fs, kF1, 0.0);
    // The double pole at 12.2 kHz is prewarped to its own frequency only while that lies well below half the sample
    // rate: at f4 >= fs/2 the prewarped constant c = 2 pi f4 / tan(pi f4 / fs) is zero or negative and puts the pole
    // outside the unit circle (16 to 24 kHz rates); there the plain transform keeps it inside.
    const double p4 = z_pole(fs, kF4, kF4 < 0.45 * fs ? kF4 : 0.0);
    int n = 0;
    if (w == MW_A) {
        q[0] = biquad(1.0, 1.0, p1, p1);
        q[1] = biquad(1.0, 1.0, z_pole(fs, kF2, 0.0), z_pole(fs, kF3, 0.0));
        q[2] = biquad(-1.0, -1.0, p4, p4);
        n = 3;
    } else if (w == MW_C) {
        q[0] = biquad(1.0, 1.0, p1, p1);
        q[1] = biquad(-1.0, -1.0, p4, p4);
        n = 2;
    }
    if (n > 0) {
        const double g = 1.0 / std::abs(response(q, n, fs, 1000.0));
        q[0].b0 *= g;
        q[0].b1 *= g;
        q[0].b2 *= g;
    }
    return n;
}

inline double run(MeterBiquad* q, double x) {
    const double y = q->b0 * x + q->s1;
    q->s1 = q->b1 * x - q->a1 * y + q->s2;
    q->s2 = q->b2 * x - q->a2 * y;
    return y;
}

void start_interval(MeterBank* m) {
    m->interval_n = 0;
    m->interval_break = false;
    for (uint32_t c = 0; c < m->channels; ++c) {
        MeterChannel* k = &m->ch[c];
        k->sum = k->sumsq = k->peak = 0.0;
        k->mx = -1e300;
        k->mn = 1e300;
        k->clipped = false;
        k->tmax = -1e300;
        k->tmin = 1e300;
    }
}

// ---- the true peak (meters.h, MeterPeakMethod; framework_plan.md, Section 155.11) ----------------------------------------

// I0, the modified Bessel function of order zero, by its series (Kaiser's window).
double bessel_i0(double x) {
    double sum = 1.0, term = 1.0;
    const double q = x * x / 4.0;
    for (int k = 1; k < 60; ++k) {
        term *= q / (static_cast<double>(k) * k);
        sum += term;
        if (term < 1e-17 * sum) break;
    }
    return sum;
}

// The taps at a half point of a sinc with Kaiser's window over |u| < H (plan Eq. 211's form): w[j] the weight of the
// pair of samples j + 1/2 away on either side, normalised so that 0 Hz passes unchanged (2 sum w = 1).
void half_band_taps(int H, double beta, double* w) {
    double sum = 0.0;
    for (int j = 0; j < H; ++j) {
        const double u = j + 0.5, r = u / H;
        w[j] = std::sin(kPi * u) / (kPi * u) * bessel_i0(beta * std::sqrt(1.0 - r * r)) / bessel_i0(beta);
        sum += 2.0 * w[j];
    }
    for (int j = 0; j < H; ++j) w[j] /= sum;
}

// The steps and the parabola start again: after a break, at a new method.
void tp_restart(MeterChannel* k) {
    k->tp_n = k->tp_zn = 0;
    k->tp_have = 0;
}

void tp_extreme(MeterChannel* k, double y) {
    if (y > k->tmax) k->tmax = y;
    if (y < k->tmin) k->tmin = y;
    const double ay = std::fabs(y);
    if (ay > k->peak_hold) k->peak_hold = ay;
    if (y > k->max_hold) k->max_hold = y;
    if (y < k->min_hold) k->min_hold = y;
}

// One point of the waveform, in time order (a sample, or one of the four points a frame): its own value, and the top of
// the parabola through the point before it and its two neighbours where that point is a local extreme (plan Eq. 549).
void tp_point(MeterChannel* k, double y) {
    tp_extreme(k, y);
    if (k->tp_have >= 2) {
        const double ym = k->tp_a2, y0 = k->tp_a1, den = ym - 2.0 * y0 + y;
        const double d = y - ym;
        if (y0 >= ym && y0 >= y && den < 0.0)
            tp_extreme(k, y0 - d * d / (8.0 * den));
        else if (y0 <= ym && y0 <= y && den > 0.0)
            tp_extreme(k, y0 - d * d / (8.0 * den));
    }
    k->tp_a2 = k->tp_a1;
    k->tp_a1 = y;
    if (k->tp_have < 2) ++k->tp_have;
}

// A point of the 2x stream: once eight are there, the half point between the fifth newest and the fourth (its taps
// four points either side), and the four-points-a-frame stream gains that fifth newest point and the half point.
void tp_push_z(const MeterBank* m, MeterChannel* k, double z) {
    k->tp_z[k->tp_zn % 16] = z;
    ++k->tp_zn;
    if (k->tp_zn < 2 * kMeterHb2) return;
    const uint64_t q = k->tp_zn - 1 - kMeterHb2;  // the half point between z[q] and z[q + 1]
    double w = 0.0;
    for (int j = 0; j < kMeterHb2; ++j) w += m->hb2[j] * (k->tp_z[(q - j) % 16] + k->tp_z[(q + 1 + j) % 16]);
    tp_point(k, k->tp_z[q % 16]);
    tp_point(k, w);
}

// One sample into MP_OVERSAMPLE's steps: once 2 kMeterHb1 are there, the half point between the sample 16 frames back
// and the next, and the 2x stream gains that sample and the half point.
void tp_oversample(const MeterBank* m, MeterChannel* k, float v) {
    constexpr uint64_t n1 = 2 * kMeterHb1;
    k->tp_x[k->tp_n % n1] = v;
    ++k->tp_n;
    if (k->tp_n < n1) return;
    const uint64_t p = k->tp_n - 1 - kMeterHb1;  // the half point between x[p] and x[p + 1]
    double y = 0.0;
    for (int j = 0; j < kMeterHb1; ++j)
        y += m->hb1[j] * (static_cast<double>(k->tp_x[(p - j) % n1]) + static_cast<double>(k->tp_x[(p + 1 + j) % n1]));
    tp_push_z(m, k, k->tp_x[p % n1]);
    tp_push_z(m, k, y);
}

// The harmonic readings of the interval that starts at input index n: read only if the tone plays, its latest change
// and ramp lie before n, no break has come with this interval's first frames, and the interval holds two periods.
void harmonics_begin(MeterBank* m, uint64_t n) {
    m->h_active = false;
    m->h_used = 0;
    if (!m->h_playing || m->interval_break || static_cast<int64_t>(n - m->h_quiet) < 0) return;
    uint32_t K = 0;
    uint64_t frames = 0, periods = 0;
    if (harmonics_plan(m->h_ref.step, m->interval_frames, kHarmonicsMax, m->h_window, &K, &frames, &periods)) return;
    m->h_harmonics = K;
    m->h_frames = frames;
    m->h_periods = periods;
    harmonics_fit_start(&m->h_fit, K);
    std::memset(m->h_sums, 0, sizeof(m->h_sums[0]) * m->channels);
    m->h_active = true;
}

// One frame (all channels) into the current interval's fit, at its position h_used in the window.
void harmonics_frame(MeterBank* m, const sample_t* frame, uint64_t n) {
    const double w = harmonics_weight(m->h_window, m->h_used, m->h_frames);
    double b[kHarmonicsBasis];
    harmonics_basis(&m->h_ref, m->h_harmonics, n, b);
    harmonics_fit_frame(&m->h_fit, b, w);
    const uint32_t nb = m->h_fit.basis;
    for (uint32_t c = 0; c < m->channels; ++c) harmonics_project(nb, b, w * static_cast<double>(frame[c]), m->h_sums[c]);
    ++m->h_used;
    ++m->h_fed;
}

float db_of(double ratio) {
    return ratio > 0.0 ? static_cast<float>(20.0 * std::log10(ratio)) : kMeterNoLevel;
}

// Columns 26 to 35 of every channel's row (the rest of the row is written by finish_interval).
void harmonics_columns(MeterBank* m) {
    const bool reading = m->h_on && m->h_active && m->h_used == m->h_frames && harmonics_fit_factor(&m->h_fit);
    const double f = static_cast<double>(m->h_ref.step) / 18446744073709551616.0 * m->fs;
    for (uint32_t c = 0; c < m->channels; ++c) {
        float* r = &m->row[c * kMeterColumns];
        r[MC_H_FLAGS] = static_cast<float>((reading ? 1 : 0) + (m->h_on ? 2 : 0));
        if (!reading) continue;
        HarmonicsResult hr;
        harmonics_fit_result(&m->h_fit, m->h_sums[c], &hr);
        const double a1 = hr.amplitude[0];
        r[MC_H_FREQ] = static_cast<float>(f);
        r[MC_H_LEVEL] = db_of(a1);  // a sine of peak a reads 20 log10 a, as the other levels
        r[MC_H_PHASE] = static_cast<float>(hr.phase[0] * 180.0 / kPi);
        r[MC_H_THD] = db_of(hr.thd);
        for (uint32_t k = 2; k <= 5; ++k)
            r[MC_H2 + k - 2] = k <= hr.harmonics && a1 > 0.0 ? db_of(hr.amplitude[k - 1] / a1) : kMeterNoLevel;
        r[MC_H_PERIODS] = static_cast<float>(m->h_periods);
    }
}

void finish_interval(MeterBank* m) {
    const double n = static_cast<double>(m->interval_n);
    const double secs = static_cast<double>(m->leq_frames) / m->fs;
    for (uint32_t c = 0; c < m->channels; ++c) {
        MeterChannel* k = &m->ch[c];
        float* r = &m->row[c * kMeterColumns];
        std::memset(r, 0, kMeterColumns * sizeof(float));
        const double mean = k->sum / n;
        const double ms = k->sumsq / n;
        const double rms = std::sqrt(ms);
        // the true extremes with a true-peak method: the larger of the points' and the samples' own (meters.h)
        const bool tp = m->peak_method != MP_SAMPLES;
        const double mx = tp ? std::fmax(k->mx, k->tmax) : k->mx;
        const double mn = tp ? std::fmin(k->mn, k->tmin) : k->mn;
        const double peak = tp ? std::fmax(std::fabs(mx), std::fabs(mn)) : k->peak;
        const bool over = tp && peak > 1.0 && !k->clipped;
        r[MC_FLAGS] = static_cast<float>(1 + (m->interval_break ? 2 : 0) + (k->clipped ? 4 : 0) + (over ? 8 : 0));
        r[MC_RMS] = static_cast<float>(rms);
        r[MC_MEAN] = static_cast<float>(mean);
        r[MC_AC_RMS] = static_cast<float>(std::sqrt(std::fmax(ms - mean * mean, 0.0)));
        r[MC_PEAK] = static_cast<float>(peak);
        r[MC_MAX] = static_cast<float>(mx);
        r[MC_MIN] = static_cast<float>(mn);
        r[MC_PKPK] = static_cast<float>(mx - mn);
        r[MC_CREST] = rms > 0.0 ? static_cast<float>(peak / rms) : 0.0f;
        r[MC_PEAK_METHOD] = static_cast<float>(m->peak_method);
        for (int w = 0; w < 3; ++w) {
            r[MC_LZF + 2 * w] = meters_level(k->ms_fast[w]);
            r[MC_LZS + 2 * w] = meters_level(k->ms_slow[w]);
            r[MC_LZEQ + w] = m->leq_frames ? meters_level(k->leq_sum[w] / static_cast<double>(m->leq_frames))
                                           : kMeterNoLevel;
            r[MC_LZFMAX + w] = meters_level(k->max_fast[w]);
        }
        r[MC_PEAK_HOLD] = static_cast<float>(k->peak_hold);
        r[MC_MAX_HOLD] = static_cast<float>(k->max_hold);
        r[MC_MIN_HOLD] = static_cast<float>(k->min_hold);
        r[MC_LEQ_SECONDS] = static_cast<float>(secs);
        r[MC_INTERVAL_S] = static_cast<float>(n / m->fs);
    }
    harmonics_columns(m);
    m->h_active = false;
    ++m->completed;
}

}  // namespace

float meters_level(double ms) {
    // A full-scale sine has peak 1 and mean-square 1/2, the 0 dBFS reference for these levels.
    return ms > 0.0 ? static_cast<float>(10.0 * std::log10(2.0 * ms)) : kMeterNoLevel;
}

double meters_weighting_gain(double fs, MeterWeighting w, double f) {
    MeterBiquad q[3];
    const int n = design(fs, w, q);
    return n ? std::abs(response(q, n, fs, f)) : 1.0;
}

bool meters_init(MeterBank* m, double fs, uint32_t channels, double interval_s) {
    std::memset(m, 0, sizeof(*m));
    if (fs <= 0.0 || channels == 0 || channels > kMeterMaxChannels) return false;
    m->fs = fs;
    m->channels = channels;
    // One exact step of tau dP/dt = x^2 - P with x^2 held for one frame. Leq separately accumulates the
    // arithmetic mean of x^2 over all recorded frames since reset.
    m->k_fast = 1.0 - std::exp(-1.0 / (fs * kTauFast));
    m->k_slow = 1.0 - std::exp(-1.0 / (fs * kTauSlow));
    for (uint32_t c = 0; c < channels; ++c) {
        design(fs, MW_A, m->ch[c].a);
        design(fs, MW_C, m->ch[c].c);
    }
    half_band_taps(kMeterHb1, 5.0, m->hb1);
    half_band_taps(kMeterHb2, 7.0, m->hb2);
    m->peak_method = MP_SAMPLES;
    meters_set_interval(m, interval_s);
    meters_reset(m);
    return true;
}

void meters_set_peaks(MeterBank* m, uint32_t method) {
    m->peak_method = method == MP_PARABOLA || method == MP_OVERSAMPLE ? method : static_cast<uint32_t>(MP_SAMPLES);
    for (uint32_t c = 0; c < m->channels; ++c) {
        MeterChannel* k = &m->ch[c];
        k->peak_hold = 0.0;
        k->max_hold = -1e300;
        k->min_hold = 1e300;
        k->tmax = -1e300;
        k->tmin = 1e300;
        tp_restart(k);
    }
}

void meters_set_interval(MeterBank* m, double interval_s) {
    if (!(interval_s >= 0.001)) interval_s = 0.1;
    m->interval_s = interval_s;
    m->interval_frames = static_cast<uint64_t>(std::llround(interval_s * m->fs));
    if (m->interval_frames < 1) m->interval_frames = 1;
    start_interval(m);
}

void meters_reset(MeterBank* m) {
    m->leq_frames = 0;
    for (uint32_t c = 0; c < m->channels; ++c) {
        MeterChannel* k = &m->ch[c];
        for (int w = 0; w < 3; ++w) {
            k->leq_sum[w] = 0.0;
            k->max_fast[w] = 0.0;
        }
        k->peak_hold = 0.0;
        k->max_hold = -1e300;
        k->min_hold = 1e300;
    }
}

uint32_t meters_feed(MeterBank* m, const sample_t* x, uint64_t first_index, uint64_t frames, bool after_break) {
    uint32_t done = 0;
    if (after_break) {
        m->interval_break = true;
        m->h_active = false;  // a break gives the interval no harmonic reading
        for (uint32_t c = 0; c < m->channels; ++c) tp_restart(&m->ch[c]);  // no step reaches across the break
    }
    const uint32_t ch = m->channels;
    const uint32_t method = m->peak_method;
    for (uint64_t i = 0; i < frames; ++i) {
        if (m->h_on) {  // the harmonic readings: nothing at all while they are off
            const uint64_t n = first_index + i;
            if (m->h_pending && static_cast<int64_t>(n - m->h_switch) >= 0) {
                // The tone's change reaches the input here: the new reference holds from this frame on, and the
                // interval that holds the change gives no reading.
                m->h_ref = m->h_next;
                m->h_playing = m->h_next_playing;
                m->h_pending = false;
                m->h_active = false;
            }
            if (m->interval_n == 0) harmonics_begin(m, n);
            if (m->h_active && m->h_used < m->h_frames) harmonics_frame(m, x + i * ch, n);
        }
        for (uint32_t c = 0; c < ch; ++c) {
            MeterChannel* k = &m->ch[c];
            const double v = static_cast<double>(x[i * ch + c]);
            const double av = std::fabs(v);
            k->sum += v;
            k->sumsq += v * v;
            if (av > k->peak) k->peak = av;
            if (v > k->mx) k->mx = v;
            if (v < k->mn) k->mn = v;
            if (av >= 1.0) k->clipped = true;
            double ya = v;
            for (int j = 0; j < 3; ++j) ya = run(&k->a[j], ya);
            double yc = v;
            for (int j = 0; j < 2; ++j) yc = run(&k->c[j], yc);
            const double sq[3] = {v * v, ya * ya, yc * yc};
            for (int w = 0; w < 3; ++w) {
                k->ms_fast[w] += m->k_fast * (sq[w] - k->ms_fast[w]);
                k->ms_slow[w] += m->k_slow * (sq[w] - k->ms_slow[w]);
                k->leq_sum[w] += sq[w];
                if (k->ms_fast[w] > k->max_fast[w]) k->max_fast[w] = k->ms_fast[w];
            }
            if (av > k->peak_hold) k->peak_hold = av;
            if (v > k->max_hold) k->max_hold = v;
            if (v < k->min_hold) k->min_hold = v;
            if (method == MP_OVERSAMPLE)
                tp_oversample(m, k, x[i * ch + c]);
            else if (method == MP_PARABOLA)
                tp_point(k, v);
        }
        ++m->leq_frames;
        if (++m->interval_n >= m->interval_frames) {
            finish_interval(m);
            m->published_end = first_index + i + 1;
            ++done;
            start_interval(m);
        }
    }
    m->next_index = first_index + frames;
    return done;
}

void meters_harmonics_set(MeterBank* m, bool on, HarmonicsWindow window) {
    if (window != HARM_HANN) window = HARM_PERIODS;
    if (on && !m->h_on) {  // no reference until one is given
        m->h_playing = false;
        m->h_pending = false;
        m->h_quiet = 0;
        m->h_active = false;
    }
    if (!on) {
        m->h_playing = false;
        m->h_pending = false;
        m->h_active = false;
    }
    if (on && window != m->h_window) m->h_active = false;  // the interval under way was read with the other window
    m->h_on = on;
    m->h_window = window;
}

void meters_harmonics_reference(MeterBank* m, bool playing, const DemodRef* ref, uint64_t change_index,
                                uint64_t quiet_frames) {
    if (!m->h_on) return;
    const DemodRef r = ref ? *ref : DemodRef{0, 0, 0, 0.0};
    const uint64_t quiet = change_index + quiet_frames;
    if (static_cast<int64_t>(quiet - m->h_quiet) > 0) m->h_quiet = quiet;
    if (static_cast<int64_t>(change_index - m->next_index) <= 0) {
        // The change has reached the frames fed already (or this is the first reference): it holds from now on, and
        // the interval under way, read with the reference before, gives no reading.
        m->h_ref = r;
        m->h_playing = playing;
        m->h_pending = false;
        m->h_active = false;
        return;
    }
    // A change still ahead of the input: the frames before it keep their reference. A second change before the first
    // has arrived keeps the first's index; the frames between the two lie within the quiet span and give no reading.
    if (!m->h_pending) m->h_switch = change_index;
    m->h_pending = true;
    m->h_next = r;
    m->h_next_playing = playing;
}

const char* meters_harmonics_problem(int64_t on, int64_t tone, int64_t window, bool have_meters, bool meters_on,
                                     int32_t* code) {
    *code = 0;
    if (!have_meters) {
        *code = 1;
        return "no meters";
    }
    if (on == 0) return nullptr;
    if (tone < 0 || tone > 3) {  // the generator's tones 0 to 3 (gen_commands.h, kMaxTones)
        *code = 3;
        return "tone out of range (0 to 3)";
    }
    if (window != HARM_PERIODS && window != HARM_HANN) {
        *code = 3;
        return "window: 0 periods, 1 Hann";
    }
    if (!meters_on) {
        *code = 1;
        return "meters are off (code 80)";
    }
    return nullptr;
}
