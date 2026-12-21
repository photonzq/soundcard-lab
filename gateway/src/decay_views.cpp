// Decay views of a measured impulse response: see decay_views.h, interfaces.md Section 13.10 and framework_plan.md
// Section 122.
#include "decay_views.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <map>
#include <string>
#include <vector>

#include "fft.h"

namespace {

const double kPi = 3.14159265358979323846;
const double kNaN = std::numeric_limits<double>::quiet_NaN();
const int kMaxSlices = 401, kMaxPpo = 192, kMaxSmoothing = 96, kMaxPeriods = 200;
const int64_t kMaxWindow = int64_t{1} << 20;  // samples of one slice's window, 21.8 s at 48 kHz
const double kTopShare = 0.45;                 // the highest frequency shown, as the room parameters' band (13.4)
const double kBurstLowest = 10.0;              // Hz, the burst decay's lowest frequency, as REW's (graph_waterfall)

uint32_t pow2_at_least(int64_t n) {
    uint32_t p = 1;
    while (static_cast<int64_t>(p) < n && p < (1u << 30)) p <<= 1;
    return p;
}

// Sample i of the kept impulse, 0 outside it.
inline double sample(const FraImpulse& imp, int64_t i) {
    if (i < 0 || i >= static_cast<int64_t>(imp.samples.size())) return 0.0;
    return static_cast<double>(imp.samples[static_cast<size_t>(i)]);
}

int64_t peak_index(const FraImpulse& imp) { return imp.peak_frame - imp.first_frame; }

// The points lo 2^(i/ppo), i = 0, 1, ..., up to hi.
std::vector<double> log_grid(double lo, double hi, int ppo) {
    std::vector<double> f;
    if (!(lo > 0.0) || !(hi >= lo)) return f;
    const int n = static_cast<int>(std::floor(ppo * std::log2(hi / lo) + 1e-9));
    for (int i = 0; i <= n; ++i) f.push_back(lo * std::pow(2.0, static_cast<double>(i) / ppo));
    return f;
}

double fourier_low(const DecayRequest& rq) { return std::max(rq.low_hz, 1.0); }
double fourier_high(const FraImpulse& imp, const DecayRequest& rq) {
    return std::min(rq.high_hz, kTopShare * imp.sample_rate);
}
double burst_low(const DecayRequest& rq) { return std::max(rq.low_hz, kBurstLowest); }
// the band's upper edge, f 2^(b/2), stays below 0.45 fs
double burst_high(const FraImpulse& imp, const DecayRequest& rq) {
    return std::min(rq.high_hz, kTopShare * imp.sample_rate * std::pow(2.0, -0.5 / rq.bandwidth));
}

// The power of the spectrum at f (Hz), linearly between the bins around it.
double power_at(const std::vector<double>& pw, double f, double df) {
    const double u = f / df;
    const size_t k = static_cast<size_t>(std::floor(u));
    if (k + 1 >= pw.size()) return pw.back();
    const double w = u - static_cast<double>(k);
    return (1.0 - w) * pw[k] + w * pw[k + 1];
}

// The sliding window and the cumulative spectral decay (Eqs. 480 and 481).
DecayResult fourier(const FraImpulse& imp, const DecayRequest& rq) {
    DecayResult r;
    const double fs = static_cast<double>(imp.sample_rate);
    const int64_t p = peak_index(imp);
    // the left side, the rise time, before the delay and the right side, REW's Window, after it (graph_waterfall.html)
    const int64_t nr = std::llround(rq.rise_ms * fs / 1000.0), nright = std::llround(rq.window_ms * fs / 1000.0);
    const int64_t nw = nr + nright, mtap = std::max<int64_t>(1, std::llround(0.25 * static_cast<double>(nright)));
    const uint32_t nfft = pow2_at_least(std::max<int64_t>(4 * nw, 16384));
    const double df = fs / nfft;
    const bool csd = rq.view == DecayView::Csd;
    r.freq_hz = log_grid(fourier_low(rq), fourier_high(imp, rq), rq.ppo);
    r.resolution_hz = fs / static_cast<double>(nw);
    r.peak_ms = static_cast<double>(imp.peak_frame) * 1000.0 / fs;
    FftRealD* plan = fft_reald_create(nfft);
    if (plan == nullptr) {
        r.error = "Out of memory for the transform.";
        return r;
    }
    std::vector<double> x(nfft), spec(2 * (static_cast<size_t>(nfft) / 2 + 1)), work(nfft), pw(nfft / 2 + 1);
    // the right side, j samples after its start: flat, then a Hann half over its last quarter (Tukey 0.25), 0 after;
    // before its start 1, for the left side's samples
    auto right = [&](int64_t j) {
        if (j < 0) return 1.0;
        if (j >= nright) return 0.0;
        const int64_t k = j - (nright - mtap);
        return k < 0 ? 1.0 : 0.5 + 0.5 * std::cos(kPi * (static_cast<double>(k) + 0.5) / static_cast<double>(mtap));
    };
    // the left side, j samples after its start: a Hann half rising over nr samples to the delay
    auto left = [&](int64_t j) {
        return 0.5 - 0.5 * std::cos(kPi * (static_cast<double>(j) + 0.5) / static_cast<double>(nr));
    };
    const double half = rq.smoothing > 0 ? std::pow(2.0, 0.5 / rq.smoothing) : 1.0;
    for (int k = 0; k < rq.slices; ++k) {
        const double tau = rq.range_ms * k / (rq.slices - 1);
        const int64_t ts = std::llround(tau * fs / 1000.0);
        const int64_t start = p + ts - nr;
        const int64_t end = csd ? p + nright : p + ts + nright;  // the CSD's right end stays where the first slice's is
        std::fill(x.begin(), x.end(), 0.0);
        for (int64_t i = start; i < end; ++i) {
            const int64_t j = i - start;
            double w = j < nr ? left(j) : 1.0;
            w *= csd ? right(i - p) : right(i - (p + ts));
            x[static_cast<size_t>(j)] = sample(imp, i) * w;
        }
        std::vector<double> row(r.freq_hz.size(), kNaN);
        if (fft_reald_forward(plan, x.data(), spec.data(), work.data()) == 0) {
            for (size_t b = 0; b < pw.size(); ++b)
                pw[b] = spec[2 * b] * spec[2 * b] + spec[2 * b + 1] * spec[2 * b + 1];
            for (size_t i = 0; i < r.freq_hz.size(); ++i) {
                const double f = r.freq_hz[i];
                double m = kNaN;
                if (rq.smoothing > 0) {
                    // the power averaged over the bins within 1/N octave around f (half an Nth each way)
                    const int64_t kl = static_cast<int64_t>(std::ceil(f / half / df));
                    const int64_t kh = std::min<int64_t>(static_cast<int64_t>(std::floor(f * half / df)),
                                                         static_cast<int64_t>(pw.size()) - 1);
                    if (kh >= kl) {
                        double s = 0.0;
                        for (int64_t b = kl; b <= kh; ++b) s += pw[static_cast<size_t>(b)];
                        m = s / static_cast<double>(kh - kl + 1);
                    }
                }
                if (!(m >= 0.0)) m = power_at(pw, f, df);  // no bin inside: between the two around f
                row[i] = m > 0.0 ? 10.0 * std::log10(m) : kNaN;
            }
        }
        r.delays.push_back(tau);
        r.levels.push_back(std::move(row));
    }
    fft_reald_destroy(plan);
    r.ok = true;
    return r;
}

// The burst decay (Eqs. 483 and 484): at each frequency the response through a Gaussian band of unit gain at f, the
// envelope of that band as its analytic signal's magnitude (the filtered response and its Hilbert transform, both by an
// inverse real transform of the half spectrum), normalised by the band's own peak so that a flat response reads its
// gain at the reference, and read at the reference plus n periods.
DecayResult burst(const FraImpulse& imp, const DecayRequest& rq) {
    DecayResult r;
    const double fs = static_cast<double>(imp.sample_rate);
    const int64_t p = peak_index(imp);
    const double c = decay_wavelet_periods(rq.bandwidth);
    r.freq_hz = log_grid(burst_low(rq), burst_high(imp, rq), rq.ppo);
    r.peak_ms = static_cast<double>(imp.peak_frame) * 1000.0 / fs;
    for (int k = 0; k < rq.slices; ++k) r.delays.push_back(rq.periods * k / (rq.slices - 1));
    r.levels.assign(static_cast<size_t>(rq.slices), std::vector<double>(r.freq_hz.size(), kNaN));
    std::map<uint32_t, FftRealD*> plans;
    std::vector<double> x, spec, yr, yh, work, xr, xh;
    for (size_t i = 0; i < r.freq_hz.size(); ++i) {
        const double f = r.freq_hz[i], sigma_t = c / f, sigma_f = 1.0 / (2.0 * kPi * sigma_t);
        const int64_t s = static_cast<int64_t>(std::ceil(6.0 * sigma_t * fs));
        const double qb = static_cast<double>(p) + rq.periods * fs / f;
        const int64_t a = p - s, e = static_cast<int64_t>(std::ceil(qb)) + s + 2;
        const uint32_t n = pow2_at_least(std::max<int64_t>(e - a, 256));
        FftRealD*& plan = plans[n];
        if (plan == nullptr) plan = fft_reald_create(n);
        if (plan == nullptr) {
            r.error = "Out of memory for the transform.";
            break;
        }
        const size_t nh = n / 2 + 1;
        x.assign(n, 0.0);
        spec.assign(2 * nh, 0.0);
        yr.assign(2 * nh, 0.0);
        yh.assign(2 * nh, 0.0);
        work.assign(n, 0.0);
        xr.assign(n, 0.0);
        xh.assign(n, 0.0);
        for (int64_t j = 0; j < e - a; ++j) x[static_cast<size_t>(j)] = sample(imp, a + j);
        if (fft_reald_forward(plan, x.data(), spec.data(), work.data()) != 0) continue;
        const double dfn = fs / n;
        double peak = 0.0;  // the band's own response to a unit impulse at its centre, (1/N) sum over all bins of G
        for (size_t b = 0; b < nh; ++b) {
            const double fb = b * dfn, g = std::exp(-(fb - f) * (fb - f) / (2.0 * sigma_f * sigma_f));
            yr[2 * b] = spec[2 * b] * g;
            yr[2 * b + 1] = spec[2 * b + 1] * g;
            yh[2 * b] = yr[2 * b + 1];        // times -j: (re, im) to (im, -re)
            yh[2 * b + 1] = -yr[2 * b];
            peak += (b == 0 || 2 * b == n) ? g : 2.0 * g;
        }
        peak /= n;
        if (fft_reald_inverse(plan, yr.data(), xr.data()) != 0 || fft_reald_inverse(plan, yh.data(), xh.data()) != 0)
            continue;
        for (int k = 0; k < rq.slices; ++k) {
            const double q = static_cast<double>(p - a) + r.delays[static_cast<size_t>(k)] * fs / f;
            const size_t j = static_cast<size_t>(std::floor(q));
            if (j + 1 >= n) continue;
            const double w = q - static_cast<double>(j);
            const double e0 = std::hypot(xr[j], xh[j]), e1 = std::hypot(xr[j + 1], xh[j + 1]);
            const double env = ((1.0 - w) * e0 + w * e1) / peak;
            r.levels[static_cast<size_t>(k)][i] = env > 0.0 ? 20.0 * std::log10(env) : kNaN;
        }
    }
    for (auto& kv : plans)
        if (kv.second != nullptr) fft_reald_destroy(kv.second);
    r.ok = r.error.empty();
    return r;
}

}  // namespace

bool decay_view_of(const std::string& name, DecayView* out) {
    if (name == "window") *out = DecayView::Window;
    else if (name == "csd") *out = DecayView::Csd;
    else if (name == "burst") *out = DecayView::Burst;
    else return false;
    return true;
}

const char* decay_view_name(DecayView v) {
    return v == DecayView::Csd ? "csd" : v == DecayView::Burst ? "burst" : "window";
}

double decay_wavelet_periods(int bandwidth) {
    const double b = 1.0 / bandwidth;
    return std::sqrt(std::log(2.0)) / (kPi * (std::pow(2.0, b / 2.0) - std::pow(2.0, -b / 2.0)));
}

std::string decay_refusal(const FraImpulse& imp, const DecayRequest& rq) {
    if (imp.samples.empty() || imp.sample_rate <= 0) return "There is no impulse response.";
    const int64_t p = peak_index(imp);
    if (p < 0 || p >= static_cast<int64_t>(imp.samples.size())) return "The impulse response has no peak inside it.";
    if (!(std::isfinite(rq.low_hz) && std::isfinite(rq.high_hz) && rq.low_hz > 0.0 && rq.low_hz < rq.high_hz))
        return "Give the band a low frequency above 0 and below its high one.";
    if (rq.slices < 2 || rq.slices > kMaxSlices) return "Take 2 to 401 slices.";
    if (rq.ppo < 1 || rq.ppo > kMaxPpo) return "Take 1 to 192 points per octave.";
    const double fs = static_cast<double>(imp.sample_rate);
    if (rq.view == DecayView::Burst) {
        if (rq.bandwidth != 3 && rq.bandwidth != 6) return "The burst decay's band is 1/3 or 1/6 octave.";
        if (!(std::isfinite(rq.periods) && rq.periods > 0.0 && rq.periods <= kMaxPeriods))
            return "Take a span of more than 0 and at most 200 periods.";
        if (!(burst_low(rq) < burst_high(imp, rq)))
            return "The band lies outside what the burst decay shows: from 10 Hz to just under 0.45 times the rate.";
        return "";
    }
    if (!(std::isfinite(rq.rise_ms) && std::isfinite(rq.window_ms) && std::isfinite(rq.range_ms)))
        return "Enter finite times.";
    if (!(rq.rise_ms > 0.0)) return "Give the rise time more than 0 ms.";
    if (!(rq.window_ms > 0.0)) return "Give the window more than 0 ms.";
    if (!(rq.range_ms >= 0.0)) return "Give a time range of 0 ms or more.";
    if (std::llround(rq.rise_ms * fs / 1000.0) < 1 || std::llround(rq.window_ms * fs / 1000.0) < 4)
        return "The rise time and the window need a few samples each at this rate.";
    if (std::llround((rq.rise_ms + rq.window_ms) * fs / 1000.0) > kMaxWindow)
        return "Make the rise time and the window shorter: at most 2^20 samples together.";
    if (rq.smoothing < 0 || rq.smoothing > kMaxSmoothing)
        return "Take a smoothing of 1/1 to 1/96 octave, or 0 for none.";
    if (rq.view == DecayView::Csd && !(rq.range_ms < rq.window_ms))
        return "In the cumulative spectral decay the window's right end stays: make the time range shorter than the "
               "window.";
    if (!(fourier_low(rq) < fourier_high(imp, rq)))
        return "The band lies outside what the views show: up to 0.45 times the rate.";
    return "";
}

DecayResult decay_compute(const FraImpulse& imp, const DecayRequest& rq) {
    const std::string why = decay_refusal(imp, rq);
    if (!why.empty()) {
        DecayResult r;
        r.error = why;
        return r;
    }
    DecayResult r = rq.view == DecayView::Burst ? burst(imp, rq) : fourier(imp, rq);
    // the last slice past the response's end says so
    const double fs = static_cast<double>(imp.sample_rate);
    const double end_ms = static_cast<double>(imp.end_frame - imp.peak_frame) * 1000.0 / fs;
    // how far after the peak the slices reach: the burst decay's span at its lowest frequency; the sliding window's
    // last right end; the CSD's fixed right end
    const double lowest = r.freq_hz.empty() ? 1.0 : r.freq_hz[0];
    const double reach_ms = rq.view == DecayView::Burst ? rq.periods * 1000.0 / lowest
                            : rq.view == DecayView::Csd ? rq.window_ms
                                                        : rq.range_ms + rq.window_ms;
    if (r.ok && reach_ms > end_ms)
        r.note = "The later slices reach past the recorded response's end, " + std::to_string(std::lround(end_ms)) +
                 " ms after its peak, and take zeros there.";
    return r;
}

yyjson_mut_val* decay_json(yyjson_mut_doc* d, const DecayResult& r, const DecayRequest& rq, uint64_t run,
                           yyjson_val* revision) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "type", "fra_decay");
    jset_int(d, o, "run", static_cast<int64_t>(run));
    if (revision != nullptr) jset_val(d, o, "revision", jcopy_imm(d, revision));
    else jset_null(d, o, "revision");
    jset_str(d, o, "view", decay_view_name(rq.view));
    if (!r.ok) {
        jset_str(d, o, "error", r.error.empty() ? "The decay view could not be computed." : r.error);
        return o;
    }
    yyjson_mut_val* s = yyjson_mut_obj(d);  // the settings used
    jset_num(d, s, "low_hz", rq.low_hz);
    jset_num(d, s, "high_hz", rq.high_hz);
    if (rq.view == DecayView::Burst) {
        jset_int(d, s, "bandwidth", rq.bandwidth);
        jset_num(d, s, "periods", rq.periods);
    } else {
        jset_num(d, s, "rise_ms", rq.rise_ms);
        jset_num(d, s, "window_ms", rq.window_ms);
        jset_num(d, s, "range_ms", rq.range_ms);
        jset_int(d, s, "smoothing", rq.smoothing);
    }
    jset_int(d, s, "slices", rq.slices);
    jset_int(d, s, "ppo", rq.ppo);
    jset_val(d, o, "settings", s);
    // v to the nearest multiple of step, as the double nearest that decimal (a whole number of steps divided by the
    // whole number 1/step), so that 0.2 is written 0.2 and not 0.19999999999999998
    auto round_to = [](double v, double step) {
        const double per = std::round(1.0 / step);
        return std::round(v * per) / per;
    };
    yyjson_mut_val* f = yyjson_mut_arr(d);
    for (double v : r.freq_hz) yyjson_mut_arr_append(f, yyjson_mut_real(d, round_to(v, 1e-4)));
    jset_val(d, o, "freq_hz", f);
    yyjson_mut_val* t = yyjson_mut_arr(d);
    for (double v : r.delays) yyjson_mut_arr_append(t, yyjson_mut_real(d, round_to(v, 1e-6)));
    jset_val(d, o, "delays", t);
    jset_str(d, o, "delay_unit", rq.view == DecayView::Burst ? "periods" : "ms");
    yyjson_mut_val* lv = yyjson_mut_arr(d);
    for (const std::vector<double>& row : r.levels) {
        yyjson_mut_val* a = yyjson_mut_arr(d);
        for (double v : row)
            yyjson_mut_arr_append(a, std::isfinite(v) ? yyjson_mut_real(d, round_to(v, 0.01)) : yyjson_mut_null(d));
        yyjson_mut_arr_append(lv, a);
    }
    jset_val(d, o, "levels", lv);
    if (rq.view != DecayView::Burst) jset_num(d, o, "resolution_hz", r.resolution_hz);
    jset_num(d, o, "peak_ms", r.peak_ms);
    jset_str(d, o, "note", r.note);
    return o;
}
