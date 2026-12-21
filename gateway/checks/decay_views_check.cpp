// Checks of the decay views (decay_views.h; interfaces.md, Section 13.10; framework plan, Section 122) on made-up
// impulse responses of known decay at 48 kHz:
//   - the burst decay's wavelet width in periods, Eq. 484: 1.1444 periods for 1/3 octave, 2.2927 for 1/6;
//   - a unit impulse: the first slice of the sliding window and of the CSD at 0 dB at every point (the peak sits where
//     the left side ends and the right side is flat), the burst decay at 0 dB at the reference (its own normalisation);
//   - one resonance at 1 kHz with Q = 20, h = e^(-sigma t) sin(2 pi f t), sigma = pi f / Q: the sliding window's level
//     at 1 kHz falls by 60/T60 = 20 log10(e) sigma dB/s, Eq. 486 (1.3645 dB/ms), and the burst decay's by 27.29/Q dB
//     per period, Eq. 485 (1.3645 dB per period), each fitted by least squares over the slices after the window's or
//     the wavelet's own spread; the CSD's levels at 1 kHz fall too, its slices growing shorter;
//   - three modes at 50, 54 and 58 Hz (T60 0.9, 0.15 and 0.8 s), Figure 374's without its tail: 200 ms after the peak
//     the 54 Hz mode lies more than 10 dB under the other two in the sliding window of the Room case;
//   - the refusals of Section 13.10, the reach past the response's end, and the message's fields, its delays written
//     as short decimals (0.2, not 0.19999999999999998), since Save CSV names its columns by them.
// Each check prints ok or FAIL, its name, value, reference, error and tolerance.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <limits>
#include <string>
#include <vector>

#include "decay_views.h"
#include "fra_calc.h"
#include "json.h"

static int g_failed = 0, g_count = 0;
static const double kFs = 48000.0, kPi = 3.14159265358979323846;

static void check(const std::string& name, double value, double reference, double tol) {
    const double err = std::fabs(value - reference);
    const bool ok = err <= tol;
    ++g_count;
    if (!ok) ++g_failed;
    std::printf("  %s %s: value %.10g, reference %.10g, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL",
                name.c_str(), value, reference, err, tol);
}

static void check_text(const std::string& name, const std::string& value, const std::string& reference) {
    const bool ok = value == reference;
    ++g_count;
    if (!ok) ++g_failed;
    std::printf("  %s %s: value \"%s\", reference \"%s\"\n", ok ? "ok  " : "FAIL", name.c_str(), value.c_str(),
                reference.c_str());
}

// An impulse result of samples h, its peak where |h| is largest, its origin at the first sample.
static FraImpulse impulse_of(const std::vector<double>& h, double fs = kFs) {
    FraImpulse imp = {};
    imp.run = 7;
    imp.sample_rate = static_cast<int32_t>(fs);
    imp.low_hz = 20.0;
    imp.high_hz = fs / 2.0;
    imp.first_frame = 0;
    imp.samples.resize(h.size());
    for (size_t i = 0; i < h.size(); ++i) imp.samples[i] = static_cast<float>(h[i]);
    size_t pk = 0;
    for (size_t i = 1; i < h.size(); ++i)
        if (std::fabs(h[i]) > std::fabs(h[pk])) pk = i;
    imp.peak_frame = static_cast<int64_t>(pk);
    imp.end_frame = static_cast<int64_t>(h.size());
    return imp;
}

// The level at the point nearest f in each slice.
static std::vector<double> track(const DecayResult& r, double f) {
    size_t best = 0;
    for (size_t i = 1; i < r.freq_hz.size(); ++i)
        if (std::fabs(std::log(r.freq_hz[i] / f)) < std::fabs(std::log(r.freq_hz[best] / f))) best = i;
    std::vector<double> out;
    for (const auto& row : r.levels) out.push_back(row[best]);
    return out;
}

// The least-squares slope of y against x over the indices from i0 to the end.
static double slope(const std::vector<double>& x, const std::vector<double>& y, size_t i0) {
    double sx = 0, sy = 0, sxx = 0, sxy = 0, n = 0;
    for (size_t i = i0; i < x.size(); ++i) {
        sx += x[i]; sy += y[i]; sxx += x[i] * x[i]; sxy += x[i] * y[i]; n += 1;
    }
    return (n * sxy - sx * sy) / (n * sxx - sx * sx);
}

int main() {
    std::setvbuf(stdout, nullptr, _IONBF, 0);

    std::printf("the burst decay's wavelet width in periods, Eq. 484\n");
    check("1/3 octave: sigma_t f (periods)", decay_wavelet_periods(3), 1.14444, 1e-4);
    check("1/6 octave: sigma_t f (periods)", decay_wavelet_periods(6), 2.29270, 1e-4);

    std::printf("a unit impulse: the first slice at 0 dB, the burst decay at 0 dB at the reference\n");
    {
        std::vector<double> h(48000, 0.0);
        h[4800] = 1.0;  // 100 ms of zeros before it, room for the left side
        const FraImpulse imp = impulse_of(h);
        DecayRequest rq;  // the Room case: rise 100 ms, window 500 ms, 300 ms in 51 slices
        rq.low_hz = 100.0;
        rq.high_hz = 10000.0;
        const DecayResult w = decay_compute(imp, rq);
        double worst = 0.0;
        for (double v : w.levels[0]) worst = std::max(worst, std::fabs(v));
        check("sliding window, first slice: the largest |level| over 100 Hz to 10 kHz (dB)", worst, 0.0, 1e-9);
        rq.view = DecayView::Csd;
        const DecayResult c = decay_compute(imp, rq);
        worst = 0.0;
        for (double v : c.levels[0]) worst = std::max(worst, std::fabs(v));
        check("CSD, first slice: the largest |level| (dB)", worst, 0.0, 1e-9);
        rq.view = DecayView::Burst;
        rq.slices = 201;
        const DecayResult b = decay_compute(imp, rq);
        worst = 0.0;
        for (double v : b.levels[0]) worst = std::max(worst, std::fabs(v));
        check("burst decay at the reference: the largest |level| (dB)", worst, 0.0, 0.01);
    }

    std::printf("one resonance at 1 kHz, Q = 20 (T60 = 44.0 ms): the decay's slopes, Eqs. 485 and 486\n");
    {
        const double f0 = 1000.0, Q = 20.0, sigma = kPi * f0 / Q;
        std::vector<double> h(static_cast<size_t>(0.5 * kFs), 0.0);
        for (size_t i = 2400; i < h.size(); ++i) {  // 50 ms of zeros, then the resonance
            const double t = (i - 2400) / kFs;
            h[i] = std::exp(-sigma * t) * std::sin(2.0 * kPi * f0 * t);
        }
        const FraImpulse imp = impulse_of(h);
        const double per_ms = 20.0 * std::log10(std::exp(1.0)) * sigma / 1000.0;  // Eq. 486, dB/ms
        DecayRequest rq;
        rq.low_hz = 500.0;
        rq.high_hz = 2000.0;
        rq.rise_ms = 2.0;
        rq.window_ms = 20.0;
        rq.range_ms = 20.0;
        rq.slices = 21;
        const DecayResult w = decay_compute(imp, rq);
        // after the left side's 2 ms the slices hold the decay alone, shifted 1 ms per slice
        const double sw = slope(w.delays, track(w, f0), 3);
        check("sliding window at 1 kHz: slope (dB/ms) against 20 log10(e) sigma", sw, -per_ms, 0.03 * per_ms);
        rq.view = DecayView::Csd;
        rq.window_ms = 40.0;
        const DecayResult c = decay_compute(imp, rq);
        const std::vector<double> lc = track(c, f0);
        check("CSD at 1 kHz: the last slice under the first (dB), its decay at least 20 dB",
              std::min(lc[0] - lc.back(), 20.0), 20.0, 0.0);
        rq.view = DecayView::Burst;
        rq.periods = 20.0;
        rq.slices = 41;
        const DecayResult b = decay_compute(imp, rq);
        const double sb = slope(b.delays, track(b, f0), 8);  // after 4 periods, the wavelet's own spread
        check("burst decay at 1 kHz: slope (dB per period) against -27.29/Q, Eq. 485", sb,
              -20.0 * kPi / std::log(10.0) / Q, 0.03 * 27.29 / Q);
    }

    std::printf("three modes at 50, 54 and 58 Hz (T60 0.9, 0.15, 0.8 s): the short one gone at 200 ms\n");
    {
        std::vector<double> h(static_cast<size_t>(2.0 * kFs), 0.0);
        h[0] = 1.0;
        const double ln1000 = 3.0 * std::log(10.0);
        const double modes[3][3] = {{50.0, 0.9, 0.02}, {54.0, 0.15, 0.03}, {58.0, 0.8, 0.02}};
        for (size_t i = 0; i < h.size(); ++i) {
            const double t = i / kFs;
            for (const auto& m : modes) h[i] += m[2] * std::exp(-ln1000 / m[1] * t) * std::sin(2.0 * kPi * m[0] * t);
        }
        const FraImpulse imp = impulse_of(h);
        DecayRequest rq;  // the Room case
        rq.low_hz = 40.0;
        rq.high_hz = 70.0;
        rq.range_ms = 400.0;
        rq.slices = 5;
        const DecayResult w = decay_compute(imp, rq);
        const double l50 = track(w, 50.0)[2], l54 = track(w, 54.0)[2], l58 = track(w, 58.0)[2];
        std::printf("    (200 ms: 50 Hz %.1f dB, 54 Hz %.1f dB, 58 Hz %.1f dB)\n", l50, l54, l58);
        check("54 Hz under the lower of 50 and 58 Hz at 200 ms, by 10 dB or more (dB, held at -10 when lower)",
              std::max(l54 - std::min(l50, l58), -10.0), -10.0, 0.0);
    }

    std::printf("refusals, the reach past the end, and the message\n");
    {
        std::vector<double> h(4800, 0.0);
        h[480] = 1.0;
        const FraImpulse imp = impulse_of(h);
        DecayRequest rq;
        rq.slices = 1;
        check_text("one slice", decay_refusal(imp, rq), "Take 2 to 401 slices.");
        rq = DecayRequest();
        rq.view = DecayView::Burst;
        rq.bandwidth = 4;
        check_text("a band of 1/4 octave", decay_refusal(imp, rq), "The burst decay's band is 1/3 or 1/6 octave.");
        rq = DecayRequest();
        rq.view = DecayView::Csd;
        rq.range_ms = 500.0;
        check_text("CSD with the range at the window's right end", decay_refusal(imp, rq),
                   "In the cumulative spectral decay the window's right end stays: make the time range shorter than "
                   "the window.");
        rq = DecayRequest();
        rq.low_hz = 500.0;
        rq.high_hz = 400.0;
        check_text("the band upside down", decay_refusal(imp, rq),
                   "Give the band a low frequency above 0 and below its high one.");
        rq = DecayRequest();  // the Room case on a response of 90 ms after its peak
        const DecayResult w = decay_compute(imp, rq);
        check_text("the reach past the end", w.note,
                   "The later slices reach past the recorded response's end, 90 ms after its peak, and take zeros "
                   "there.");
        yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
        yyjson_mut_val* o = decay_json(d, w, rq, imp.run, nullptr);
        yyjson_mut_doc_set_root(d, o);
        const std::string text = json_text(d, o);
        yyjson_mut_doc_free(d);
        yyjson_doc* rd = yyjson_read(text.data(), text.size(), 0);
        yyjson_val* root = yyjson_doc_get_root(rd);
        check_text("type", yyjson_get_str(yyjson_obj_get(root, "type")), "fra_decay");
        check_text("view", yyjson_get_str(yyjson_obj_get(root, "view")), "window");
        check_text("delay unit", yyjson_get_str(yyjson_obj_get(root, "delay_unit")), "ms");
        check("slices in levels", static_cast<double>(yyjson_arr_size(yyjson_obj_get(root, "levels"))), 51, 0);
        check("points in a slice against freq_hz",
              static_cast<double>(yyjson_arr_size(yyjson_arr_get(yyjson_obj_get(root, "levels"), 0))),
              static_cast<double>(yyjson_arr_size(yyjson_obj_get(root, "freq_hz"))), 0);
        check("points: 96 per octave from 20 Hz to 20 kHz",
              static_cast<double>(yyjson_arr_size(yyjson_obj_get(root, "freq_hz"))),
              std::floor(96.0 * std::log2(20000.0 / 20.0) + 1e-9) + 1.0, 0);
        check("resolution (Hz), 1 / (100 ms rise + 500 ms window)",
              yyjson_get_num(yyjson_obj_get(root, "resolution_hz")), 1000.0 / 600.0, 1e-12);
        check("revision absent: null", yyjson_is_null(yyjson_obj_get(root, "revision")) ? 1.0 : 0.0, 1.0, 0);
        yyjson_doc_free(rd);

        // the delays written as short decimals (0.2, not 0.19999999999999998), as Save CSV names its columns by them:
        // 201 slices over 40 periods, 0.2 periods apart, the longest "39.8" or "40.0"
        rq = DecayRequest();
        rq.view = DecayView::Burst;
        rq.low_hz = 1000.0;
        rq.high_hz = 2000.0;
        rq.ppo = 12;
        rq.slices = 201;
        const DecayResult b = decay_compute(imp, rq);
        yyjson_mut_doc* db = yyjson_mut_doc_new(nullptr);
        yyjson_mut_val* ob = decay_json(db, b, rq, imp.run, nullptr);
        yyjson_mut_doc_set_root(db, ob);
        const std::string tb = json_text(db, ob);
        yyjson_mut_doc_free(db);
        const size_t at = tb.find("\"delays\""), open = tb.find('[', at), close = tb.find(']', open);
        size_t longest = 0, count = 0;
        if (at != std::string::npos && open != std::string::npos && close != std::string::npos) {
            const std::string list = tb.substr(open + 1, close - open - 1);
            size_t from = 0;
            while (from <= list.size()) {
                size_t comma = list.find(',', from);
                if (comma == std::string::npos) comma = list.size();
                longest = std::max(longest, comma - from);
                ++count;
                from = comma + 1;
            }
        }
        check("delays in the burst decay's text", static_cast<double>(count), 201, 0);
        check("  the longest delay's characters in the text", static_cast<double>(longest), 4, 0);
    }

    std::printf("%d of %d checks failed\n", g_failed, g_count);
    return g_failed ? 1 : 0;
}
