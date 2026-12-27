// Checks of the harmonics from a synchronised sweep (sweep_harmonics.h; interfaces.md, Section 13.3; framework plan,
// Section 46). The engine's synchronised sweep (gen_sweep_phase, its 20 ms fades) goes through the polynomial
// x + 0.02 x^2 + 0.04 x^3 + 0.01 x^4 + 0.02 x^5, each harmonic synthesised at the sweep's amplitude and faded out while
// it passes 0.40 to 0.45 of the sample rate, as a converter passes it; the response is deconvolved by the engine's
// regularised division (engine/src/fra.cpp, regularised_divide, reproduced here), kept from L ln 6 ahead of the origin
// as the engine keeps it (Eq. 171), and read. Checked: the windows and the frequencies of Eqs. (167) to (169), the
// levels against the exact ones of the polynomial, the THD of Eq. (170), a harmonic cut when the response kept is
// short, the excitations and the band that give none, the input filter's correction with a real high-pass on the
// response, the message's fields, and the poll's order (fra_impulse, then fra_harmonics) and replay. Each check prints
// ok or FAIL, its name, value, reference, error and tolerance.
#include <algorithm>
#include <chrono>
#include <cmath>
#include <complex>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <limits>
#include <memory>
#include <random>
#include <string>
#include <thread>
#include <vector>

#include "engine_link.h"
#include "fft.h"
#include "fra.h"
#include "fra_calc.h"
#include "gw.h"
#include "input_filter.h"
#include "modules.h"
#include "results_layout.h"
#include "server.h"
#include "sweep_harmonics.h"

static int g_failed = 0, g_count = 0;
static const double kPi = 3.14159265358979323846;
static const double kNaN = std::numeric_limits<double>::quiet_NaN();

static void check(const std::string& name, double value, double reference, double tol) {
    const double err = std::fabs(value - reference);
    const bool ok = err <= tol || (std::isnan(value) && std::isnan(reference));
    ++g_count;
    if (!ok) ++g_failed;
    std::printf("  %s %s: value %.10g, reference %.10g, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL", name.c_str(),
                value, reference, err, tol);
}

static void check_text(const std::string& name, const std::string& value, const std::string& reference) {
    const bool ok = value == reference;
    ++g_count;
    if (!ok) ++g_failed;
    std::printf("  %s %s: value \"%s\", reference \"%s\"\n", ok ? "ok  " : "FAIL", name.c_str(), value.c_str(),
                reference.c_str());
}

// ---- the simulated measurement ------------------------------------------------------------------------------------------

static const double kFs = 48000.0, kF1 = 20.0, kF2 = 20000.0, kA = 0.5, kFade = 0.02;
static const double kPoly[6] = {0.0, 1.0, 0.02, 0.04, 0.01, 0.02};  // P(x) = sum kPoly[n] x^n

// D_k(a), k = 0 .. 7, with P(a sin theta) = Re D_0 + sum_k 2 Re(D_k exp(i k theta)), by a DFT over 64 points.
static void coefficients(double a, std::complex<double>* d) {
    const int N = 64;
    for (int k = 0; k < 8; ++k) d[k] = 0.0;
    for (int j = 0; j < N; ++j) {
        const double th = 2 * kPi * j / N, x = a * std::sin(th);
        double y = 0.0, xp = 1.0;
        for (int p = 0; p <= 5; ++p) {
            y += kPoly[p] * xp;
            xp *= x;
        }
        for (int k = 0; k < 8; ++k) d[k] += y * std::polar(1.0 / N, -k * th);
    }
}

// |c_k| / |c_1| of P(A sin theta): the exact harmonic distortion of the polynomial at the sweep's amplitude.
static double exact_hd(int k) {
    std::complex<double> d[8];
    coefficients(kA, d);
    return std::abs(d[k]) / std::abs(d[1]);
}

struct Sim {
    double L;
    std::vector<double> x, y;  // the sweep as played, and the device's response
};

static Sim simulate(double seconds) {
    Sim s;
    const double lr = std::log(kF2 / kF1);
    s.L = std::max(1.0, std::round(kF1 * seconds / lr)) / kF1;
    const auto n = static_cast<size_t>(std::llround(s.L * lr * kFs));
    const auto fade = static_cast<size_t>(std::llround(kFade * kFs));
    s.x.resize(n);
    s.y.resize(n);
    std::complex<double> full[8], d[8];
    coefficients(kA, full);
    for (size_t i = 0; i < n; ++i) {
        const double t = static_cast<double>(i) / kFs;
        const double phi = 2 * kPi * kF1 * s.L * std::expm1(t / s.L);
        double e = 1.0;
        if (i < fade) e = 0.5 - 0.5 * std::cos(kPi * static_cast<double>(i) / fade);
        if (n - i < fade) e = 0.5 - 0.5 * std::cos(kPi * static_cast<double>(n - i) / fade);
        s.x[i] = kA * e * std::sin(phi);
        const std::complex<double>* c = full;
        if (e < 1.0) {
            coefficients(kA * e, d);
            c = d;
        }
        const double f = kF1 * std::exp(t / s.L);
        double y = 0.0;
        for (int k = 1; k < 8; ++k) {
            const double u = std::min(1.0, std::max(0.0, (k * f / kFs - 0.40) / 0.05));
            y += 2.0 * std::real(c[k] * std::polar(1.0, k * phi)) * (0.5 + 0.5 * std::cos(kPi * u));
        }
        s.y[i] = y;
    }
    return s;
}

// The response of y to x by the engine's regularised division, with a decay tail of 1 s as the FRA page's default,
// kept from `before_s` ahead of the origin (or L ln 6 by default) to 1.1 s after it, as an impulse result of the run `run` (excitation 0, complete).
// With noise_sigma > 0, white Gaussian noise of that standard deviation (FS) is added over the whole record, as a
// room's noise is.
static FraImpulse deconvolve(const Sim& s, const std::vector<double>& y, int64_t delay, double before_s = -1.0,
                             double noise_sigma = 0.0) {
    const auto before = static_cast<int64_t>(std::llround(0.1 * kFs)), tail = static_cast<int64_t>(std::llround(1.0 * kFs));
    const int64_t record = before + delay + static_cast<int64_t>(s.x.size()) + tail;
    uint32_t nfft = 4;
    while (nfft < 2 * record) nfft *= 2;
    std::vector<double> xr(nfft, 0.0), yr(nfft, 0.0), X(nfft + 2), Y(nfft + 2), work(nfft), ir(nfft);
    for (size_t i = 0; i < s.x.size(); ++i) {
        xr[static_cast<size_t>(before) + i] = s.x[i];
        yr[static_cast<size_t>(before + delay) + i] = y[i];
    }
    if (noise_sigma > 0.0) {
        std::mt19937 rng(12345);
        std::normal_distribution<double> gauss(0.0, noise_sigma);
        for (int64_t i = 0; i < record; ++i) yr[static_cast<size_t>(i)] += gauss(rng);
    }
    FftRealD* f = fft_reald_create(nfft);
    fft_reald_forward(f, xr.data(), X.data(), work.data());
    fft_reald_forward(f, yr.data(), Y.data(), work.data());
    const size_t bins = nfft / 2 + 1;
    double xmax = 0.0;
    for (size_t k = 0; k < bins; ++k) xmax = std::fmax(xmax, X[2 * k] * X[2 * k] + X[2 * k + 1] * X[2 * k + 1]);
    for (size_t k = 0; k < bins; ++k) {  // engine/src/fra.cpp, regularised_divide
        const double fk = static_cast<double>(k) * kFs / nfft;
        const double eps = (fk >= kF1 && fk <= kF2) ? 1e-8 * xmax : xmax;
        const double xr_ = X[2 * k], xi = X[2 * k + 1], yr_ = Y[2 * k], yi = Y[2 * k + 1];
        const double den = xr_ * xr_ + xi * xi + eps;
        X[2 * k] = (yr_ * xr_ + yi * xi) / den;
        X[2 * k + 1] = (yi * xr_ - yr_ * xi) / den;
    }
    fft_reald_inverse(f, X.data(), ir.data());
    fft_reald_destroy(f);
    const int64_t keep = before_s >= 0.0 ? static_cast<int64_t>(std::ceil(before_s * kFs))
                                         : static_cast<int64_t>(std::ceil(s.L * std::log(6.0) * kFs));
    const auto after = static_cast<int64_t>(std::llround(1.1 * kFs));
    FraImpulse imp = {};
    imp.run = 9;
    imp.level_dbfs = 20.0 * std::log10(kA);
    imp.low_hz = kF1;
    imp.high_hz = kF2;
    imp.sweep_s = static_cast<double>(s.x.size()) / kFs;
    imp.tail_s = 1.0;
    imp.first_frame = -keep;
    imp.end_frame = after;
    imp.sample_rate = static_cast<int32_t>(kFs);
    imp.reference = -1;
    imp.excitation = 0;
    imp.rms_dbfs = imp.level_dbfs;
    double peak = 0.0;
    for (int64_t fr = -keep; fr < after; ++fr) {
        const double v = ir[static_cast<size_t>((fr + nfft) % nfft)];
        imp.samples.push_back(static_cast<float>(v));
        if (std::fabs(v) > peak) {
            peak = std::fabs(v);
            imp.peak_frame = fr;
        }
    }
    return imp;
}

// The largest |level - exact| (dB) of harmonic k over the frequencies read where k f is inside the converter's band of
// the simulated device (below 0.40 fs), and the number of frequencies read.
static double worst_error(const SweepHarmonics& h, const SweepHarmonic& hk, int* read) {
    const double ref = 20.0 * std::log10(exact_hd(hk.k));
    double worst = 0.0;
    *read = 0;
    for (size_t i = 0; i < h.freq_hz.size(); ++i) {
        if (!std::isfinite(hk.dbc[i])) continue;
        ++*read;
        if (hk.k * h.freq_hz[i] <= 0.40 * kFs) worst = std::max(worst, std::fabs(hk.dbc[i] - ref));
    }
    return worst;
}

// ---- the poll ---------------------------------------------------------------------------------------------------------

static std::vector<std::string> g_sent;
static double g_status[4] = {9, 3, 3, 3};
static void send_hook(int, int, const std::string& text) { g_sent.push_back(text); }
static void cmd_hook(uint32_t code, uint32_t, const std::vector<double>&, const std::vector<int64_t>&, const char*,
                     CmdResult* out) {
    std::memset(out, 0, sizeof(*out));
    out->status = CS_DONE;
    if (code == CMD_FRA_STATUS) {
        for (int i = 0; i < 4; ++i) out->results[i] = g_status[i];
        std::snprintf(out->reply, sizeof(out->reply), "Measurement complete.");
    } else {
        std::snprintf(out->reply, sizeof(out->reply), "ok");
    }
}
static std::string type_of(const std::string& text) {
    const auto at = text.find("\"type\":\"");
    if (at == std::string::npos) return "";
    const auto end = text.find('"', at + 8);
    return text.substr(at + 8, end - at - 8);
}

int main() {
    std::setvbuf(stdout, nullptr, _IONBF, 0);  // every line out before a crash
    const Sim sim = simulate(2.0);
    const double L = sim.L;
    std::printf("the synchronised sweep of 2 s from 20 Hz to 20 kHz at 48 kHz, A = 0.5 FS, through the polynomial\n");
    check("L, 6 cycles at 20 Hz (s)", L, 0.3, 1e-15);
    const FraImpulse imp = deconvolve(sim, sim.y, 1234);
    check("the linear response's peak at the path's delay (frames)", static_cast<double>(imp.peak_frame), 1234, 0);
    check("the rate constant recovered from the length played (s)",
          sweep_rate_constant(imp.low_hz, imp.high_hz, imp.sweep_s), L, 1e-15);

    const SweepHarmonics h = sweep_harmonics(imp, nullptr);
    std::printf("the windows and the frequencies (Eqs. 167 to 169)\n");
    check("computed for a complete synchronised sweep (1 = yes)", h.ok ? 1 : 0, 1, 0);
    check("K = min(5, floor(f2/f1))", h.highest, 5, 0);
    const double w = 0.8 * L * std::log(1.25), p = w / 5;
    check("w = 0.8 L ln(5/4) (ms)", h.window_ms, 1000 * w, 1e-9);
    check("p = w/5 (ms)", h.pre_ms, 1000 * p, 1e-9);
    check("resolution 1/(w + p) (Hz)", h.resolution_hz, 1 / (w + p), 1e-9);
    check("frequencies: floor(24 log2(1000)) + 1", static_cast<double>(h.freq_hz.size()), 240, 0);
    check("the first frequency, f1 (Hz)", h.freq_hz.empty() ? kNaN : h.freq_hz[0], 20, 1e-12);
    check("the last frequency, 20 x 2^(239/24) (Hz)", h.freq_hz.empty() ? kNaN : h.freq_hz.back(),
          20 * std::pow(2.0, 239.0 / 24), 1e-9);
    check("harmonics 2 to 5", static_cast<double>(h.harmonics.size()), 4, 0);
    check("none cut", static_cast<double>(h.cut.size()), 0, 0);
    check_text("no message", h.message, "");
    const double f_lo = std::max(kF1 * std::exp(kFade / L), kF1 + 5 / (w + p));

    std::printf("the levels against the polynomial's (tolerance 0.2 dB, the prototype's largest error 0.16 dB)\n");
    for (const SweepHarmonic& hk : h.harmonics) {
        const std::string k = std::to_string(hk.k);
        check("harmonic " + k + ": its place, -1000 L ln k (ms)", hk.offset_ms, -1000 * L * std::log(hk.k), 1e-9);
        check("harmonic " + k + ": its low end, max(f1 e^(tau/L), f1 + 5/(w + p)) (Hz)", hk.low_hz, f_lo, 1e-9);
        check("harmonic " + k + ": its high end, f2 e^(-tau/L)/k (Hz)", hk.high_hz, kF2 * std::exp(-kFade / L) / hk.k,
              1e-9);
        int expected = 0;
        for (double f : h.freq_hz) expected += (f >= f_lo * (1 - 1e-12) && f <= hk.high_hz * (1 + 1e-12)) ? 1 : 0;
        int read = 0;
        const double worst = worst_error(h, hk, &read);
        check("harmonic " + k + ": frequencies read, those in its range", read, expected, 0);
        std::printf("    (exact %.3f dBc)\n", 20 * std::log10(exact_hd(hk.k)));
        check("harmonic " + k + ": largest |level - exact| (dB)", worst, 0, 0.2);
    }
    std::printf("the THD (Eq. 170)\n");
    {
        double worst = 0.0;
        int with = 0, hd2 = 0;
        for (size_t i = 0; i < h.freq_hz.size(); ++i) {
            double sum = 0.0;
            int n = 0;
            for (const SweepHarmonic& hk : h.harmonics)
                if (std::isfinite(hk.dbc[i])) {
                    sum += std::pow(10.0, hk.dbc[i] / 10);
                    ++n;
                }
            if (n > 0) worst = std::max(worst, std::fabs(h.thd_dbc[i] - 10 * std::log10(sum)));
            with += std::isfinite(h.thd_dbc[i]) ? 1 : 0;
            hd2 += std::isfinite(h.harmonics[0].dbc[i]) ? 1 : 0;
            if (n == 0 && std::isfinite(h.thd_dbc[i])) worst = 1e9;
        }
        check("THD against the root sum of squares of the harmonics read, largest difference (dB)", worst, 0, 1e-9);
        check("THD read where the 2nd harmonic is (the widest range)", with, hd2, 0);
    }

    // The same sweep, 20 Hz to 20 kHz, as the band played around an analysis band of 40 Hz to 14.1 kHz (margins of 1
    // and 0.5 octaves; fra_impulse_review.md, finding 1, option B): the rate comes from the band played, the levels
    // are read at the analysis band's frequencies, and each harmonic's range follows the band played.
    std::printf("a sweep played beyond the analysis band (finding 1, option B)\n");
    {
        FraImpulse wide = imp;
        wide.excite_low_hz = kF1;
        wide.excite_high_hz = kF2;
        wide.low_hz = 2.0 * kF1;
        wide.high_hz = kF2 / std::sqrt(2.0);
        const SweepHarmonics hw = sweep_harmonics(wide, nullptr);
        check("the rate from the band played (s)", hw.rate_constant_s, L, 1e-15);
        check("the first frequency, the analysis band's start (Hz)", hw.freq_hz.empty() ? kNaN : hw.freq_hz[0], 40,
              1e-12);
        check("K = min(5, floor(f2 played / f1 analysed))", hw.highest, 5, 0);
        for (const SweepHarmonic& hk : hw.harmonics) {
            const std::string k = std::to_string(hk.k);
            check("harmonic " + k + ": its high end from the band played, f2 e^(-tau/L)/k (Hz)", hk.high_hz,
                  kF2 * std::exp(-kFade / L) / hk.k, 1e-9);
            int read = 0;
            const double worst = worst_error(hw, hk, &read);
            check("harmonic " + k + ": read somewhere (1 = yes)", read > 0 ? 1 : 0, 1, 0);
            check("harmonic " + k + ": largest |level - exact| (dB)", worst, 0, 0.2);
        }
    }

    std::printf("the response kept too short for the 5th harmonic\n");
    {
        const FraImpulse shortened = deconvolve(sim, sim.y, 1234, L * std::log(4.2));
        const SweepHarmonics hs = sweep_harmonics(shortened, nullptr);
        check("cut: one harmonic", static_cast<double>(hs.cut.size()), 1, 0);
        check("cut: the 5th", hs.cut.empty() ? 0 : hs.cut[0], 5, 0);
        check_text("cut: the message", hs.message,
                   "Harmonic 5 cut: the response kept is too short. Shorten the tail or the sweep.");
        int read = 0;
        const double worst = hs.harmonics.size() == 4 ? worst_error(hs, hs.harmonics[2], &read) : 1e9;
        check("cut: the 4th still read, largest |level - exact| (dB)", worst, 0, 0.2);
        int read5 = 0;
        if (hs.harmonics.size() == 4) worst_error(hs, hs.harmonics[3], &read5);
        check("cut: the 5th read nowhere", read5, 0, 0);
    }

    std::printf("the impulses that give no levels\n");
    {
        FraImpulse other = imp;
        other.excitation = 1;
        check("a linear sweep: not computed (1 = none)", sweep_harmonics(other, nullptr).ok ? 0 : 1, 1, 0);
        other = imp;
        other.excitation = 3;
        check("periodic pink noise: not computed", sweep_harmonics(other, nullptr).ok ? 0 : 1, 1, 0);
        other = imp;
        other.partial = true;
        check("a partial impulse: not computed", sweep_harmonics(other, nullptr).ok ? 0 : 1, 1, 0);
        other = imp;
        other.low_hz = 1000;
        other.high_hz = 1900;
        const SweepHarmonics narrow = sweep_harmonics(other, nullptr);
        check("a band under an octave: computed (1 = yes)", narrow.ok ? 1 : 0, 1, 0);
        check("  K", narrow.highest, 1, 0);
        check("  no harmonics", static_cast<double>(narrow.harmonics.size()), 0, 0);
        check_text("  the message", narrow.message, "No harmonics: the band is less than an octave.");
    }

    std::printf("the input filter's correction: a 2nd-order Butterworth high-pass at 300 Hz on the response\n");
    {
        FilterCfg cfg = {};
        cfg.highpass = {true, "butterworth", 2, 300.0};
        cfg.lowpass = {false, "butterworth", 2, 20000.0};
        const FilterDesign design = filter_design(cfg, kFs);
        check("the design has no problems", static_cast<double>(design.problems.size()), 0, 0);
        const std::vector<double> yf = filter_signal(design, sim.y);
        const FraImpulse fimp = deconvolve(sim, yf, 1234);
        FilterRatio ratio;
        ratio.response = std::make_shared<const FilterDesign>(design);
        ratio.reference = nullptr;
        ratio.fs = kFs;
        const SweepHarmonics raw = sweep_harmonics(fimp, nullptr);
        const SweepHarmonics corr = sweep_harmonics(fimp, &ratio);
        check("corrected: filter_corrected (1 = yes)", corr.filter_corrected ? 1 : 0, 1, 0);
        double worst_corr = 0.0, worst_raw = 0.0;
        int n = 0;
        for (size_t j = 0; j < corr.harmonics.size() && j < raw.harmonics.size(); ++j) {
            const SweepHarmonic &c = corr.harmonics[j], &r = raw.harmonics[j];
            const double ref = 20 * std::log10(exact_hd(c.k));
            for (size_t i = 0; i < corr.freq_hz.size(); ++i) {
                const double f = corr.freq_hz[i];
                // where the filter leaves the fundamental within 20 dB of the pass band, and k f in the device's band
                if (!std::isfinite(c.dbc[i]) || f < 120.0 || c.k * f > 0.40 * kFs) continue;
                std::complex<double> h1, hk;
                const double fk = c.k * f;
                filter_ratio_eval(ratio, &f, 1, &h1);
                filter_ratio_eval(ratio, &fk, 1, &hk);
                worst_corr = std::max(worst_corr, std::fabs(c.dbc[i] - ref));
                worst_raw = std::max(worst_raw, std::fabs(r.dbc[i] - (ref + 20 * std::log10(std::abs(hk) / std::abs(h1)))));
                ++n;
            }
        }
        std::printf("    (%d levels from 120 Hz up)\n", n);
        check("uncorrected: the levels off by |F(kf)|/|F(f)|, largest difference (dB)", worst_raw, 0, 0.2);
        check("corrected: the levels against the polynomial's, largest difference (dB)", worst_corr, 0, 0.2);
    }

    std::printf("the message fra_harmonics\n");
    {
        yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
        const std::string text = json_text(d, sweep_harmonics_json(d, h));
        yyjson_mut_doc_free(d);
        yyjson_doc* doc = yyjson_read(text.data(), text.size(), 0);
        yyjson_val* o = doc ? yyjson_doc_get_root(doc) : nullptr;
        check("parses (1 = yes)", o != nullptr ? 1 : 0, 1, 0);
        if (o != nullptr) {
            check_text("type", yyjson_get_str(yyjson_obj_get(o, "type")), "fra_harmonics");
            check("run", static_cast<double>(yyjson_get_int(yyjson_obj_get(o, "run"))), 9, 0);
            check("highest", static_cast<double>(yyjson_get_int(yyjson_obj_get(o, "highest"))), 5, 0);
            check("rate_constant_s", yyjson_get_num(yyjson_obj_get(o, "rate_constant_s")), L, 1e-12);
            check("freq_hz: 240 values", static_cast<double>(yyjson_arr_size(yyjson_obj_get(o, "freq_hz"))), 240, 0);
            check("thd_dbc: 240 values", static_cast<double>(yyjson_arr_size(yyjson_obj_get(o, "thd_dbc"))), 240, 0);
            yyjson_val* hs = yyjson_obj_get(o, "harmonics");
            check("harmonics: 4 entries", static_cast<double>(yyjson_arr_size(hs)), 4, 0);
            yyjson_val* h2 = yyjson_arr_get(hs, 0);
            check("harmonics[0].k", static_cast<double>(yyjson_get_int(yyjson_obj_get(h2, "k"))), 2, 0);
            yyjson_val* dbc = yyjson_obj_get(h2, "dbc");
            size_t nulls = 0, idx, max;
            yyjson_val* v;
            yyjson_arr_foreach(dbc, idx, max, v) nulls += yyjson_is_null(v) ? 1 : 0;
            size_t nans = 0;
            for (double x : h.harmonics[0].dbc) nans += std::isfinite(x) ? 0 : 1;
            check("harmonics[0].dbc: null where not read", static_cast<double>(nulls), static_cast<double>(nans), 0);
            check("cut: an empty list", static_cast<double>(yyjson_arr_size(yyjson_obj_get(o, "cut"))), 0, 0);
            check("filter_corrected false (1 = false)", yyjson_is_false(yyjson_obj_get(o, "filter_corrected")) ? 1 : 0, 1,
                  0);
            check_text("message", yyjson_get_str(yyjson_obj_get(o, "message")), "");
        }
        yyjson_doc_free(doc);
    }

    std::printf("the noise floor (Eq. 172) and the window's cap (Eq. 167)\n");
    {
        check("the noise window found at the end of the tail (1 = yes)", std::isfinite(h.noise_from_ms) ? 1 : 0, 1, 0);
        check("  it ends where the tail does, tail_s = 1 s after the origin, and starts n = w + p before (ms)",
              h.noise_from_ms, 1000.0 * static_cast<double>(std::llround(1.0 * kFs) - std::llround(w * kFs) -
                                                            std::llround(p * kFs)) / kFs, 1e-9);
        double highest = -1e9;
        for (const SweepHarmonic& hk : h.harmonics)
            for (double v : hk.noise_dbc)
                if (std::isfinite(v)) highest = std::max(highest, v);
        // the smallest harmonic, the 5th, lies at -82.2 dBc: the floor without noise at least 6 dB under it keeps it
        // within 1 dB (10 log10(1 + 10^-0.6) = 0.97 dB); it reads within 0.1 dB above
        check("noiseless: the highest floor of any harmonic, at most -88.2 dBc (dBc)", std::min(highest, -88.2), highest,
              0);
        // white noise over the whole record, the floor near -68 dBc for the 2nd harmonic at 1 kHz (Eq. 172)
        const SweepHarmonics hn = sweep_harmonics(deconvolve(sim, sim.y, 1234, -1.0, 1e-3), nullptr);
        const double df_n = kFs / 32768.0;  // the transform of a window of 64.3 ms at 48 kHz
        std::vector<double> err2, err5;
        for (size_t i = 0; i < hn.freq_hz.size(); ++i) {
            const SweepHarmonic &h2 = hn.harmonics[0], &h5 = hn.harmonics[3];
            if (std::isfinite(h2.dbc[i]) && std::isfinite(h2.noise_dbc[i]) && 2 * hn.freq_hz[i] <= 0.40 * kFs &&
                h2.noise_dbc[i] <= 20 * std::log10(exact_hd(2)) - 10) {
                const double expect = 10 * std::log10(exact_hd(2) * exact_hd(2) + std::pow(10.0, h2.noise_dbc[i] / 10));
                err2.push_back(std::fabs(h2.dbc[i] - expect));
            }
            const double bins5 = 5 * hn.freq_hz[i] * (std::pow(2.0, 1.0 / 48) - std::pow(2.0, -1.0 / 48)) / df_n;
            if (std::isfinite(h5.dbc[i]) && std::isfinite(h5.noise_dbc[i]) && bins5 >= 16 &&
                h5.noise_dbc[i] >= 20 * std::log10(exact_hd(5)) + 10)
                err5.push_back(std::fabs(h5.dbc[i] - h5.noise_dbc[i]));
        }
        const auto median = [](std::vector<double> v) {
            if (v.empty()) return kNaN;
            std::sort(v.begin(), v.end());
            return v[v.size() / 2];
        };
        std::printf("    (2nd harmonic 10 dB or more above its floor at %zu frequencies; 5th 10 dB or more below at %zu)\n",
                    err2.size(), err5.size());
        check("noise: frequencies where the 2nd stands 10 dB or more above its floor, at least 20", std::min<double>(
              static_cast<double>(err2.size()), 20), 20, 0);
        // the window's noise and the noise window are independent draws of the same noise: the band powers of 1/24 of
        // an octave scatter by about 1 dB, the reading is the power sum of the level and its window's noise
        check("noise: the 2nd against the power sum of its level and its floor, median |difference| (dB)", median(err2),
              0, 1.0);
        check("noise: frequencies where the 5th lies 10 dB or more under its floor, at least 20",
              std::min<double>(static_cast<double>(err5.size()), 20), 20, 0);
        // two independent readings of the same noise over 16 bins or more: each scatters by 4.3/sqrt(16) = 1.1 dB,
        // their difference by 1.5 dB, its median magnitude about 1 dB
        check("noise: the 5th, far under its floor, reads the floor over bands of 16 bins or more: median |difference| "
              "(dB)", median(err5), 0, 2.0);
        // the window's cap: an 8 s sweep would give w = 0.8 L ln(5/4) = 0.21 s
        const Sim long_sim = simulate(8.0);
        const SweepHarmonics hl = sweep_harmonics(deconvolve(long_sim, long_sim.y, 1234), nullptr);
        check("an 8 s sweep: L (s)", long_sim.L, 1.15, 1e-12);
        check("  its window at the cap, 100 ms (ms)", hl.window_ms, 100.0, 1e-9);
        check("  p = w/5 (ms)", hl.pre_ms, 20.0, 1e-9);
        int read = 0;
        double worst = 0.0;
        for (const SweepHarmonic& hk : hl.harmonics) worst = std::max(worst, worst_error(hl, hk, &read));
        check("  its levels against the polynomial's, largest |difference| over the harmonics (dB)", worst, 0, 0.2);
    }

    std::printf("the poll: fra_impulse, then fra_harmonics, and their replay to a new subscriber\n");
    {
        gw_init(30.0);
        gw_lock();
        gw_set_command_hook(cmd_hook);
        fra_set_send_hook(send_hook);
        Result syn_fra = {};
        syn_fra.number = 1;
        syn_fra.h.channels = kFraRows;
        syn_fra.h.points = 1;
        syn_fra.h.sample_rate = kFs;
        FraResultInfo finfo = {9, -6.0, 0.07, 0.24, 12.5, 0, 0, -1, 1};
        std::memcpy(syn_fra.raw_header + 152, &finfo, sizeof(finfo));
        std::vector<float> fvals(kFraRows, std::numeric_limits<float>::quiet_NaN());
        fvals[0] = 1000.f;
        syn_fra.values.resize(fvals.size() * sizeof(float));
        std::memcpy(syn_fra.values.data(), fvals.data(), syn_fra.values.size());
        Result syn_imp = {};
        syn_imp.number = 1;
        syn_imp.h.channels = 1;
        syn_imp.h.points = static_cast<uint32_t>(imp.samples.size());
        syn_imp.h.sample_rate = kFs;
        ImpulseResultInfo iinfo = {9, imp.level_dbfs, kF1, kF2, imp.sweep_s, 0.5, imp.first_frame, imp.peak_frame,
                                   0, 0, -1, 0, imp.level_dbfs, 0, 0, static_cast<float>(kF1),
                                   static_cast<float>(kF2)};
        std::memcpy(syn_imp.raw_header + 152, &iinfo, sizeof(iinfo));
        syn_imp.values.resize(imp.samples.size() * sizeof(float));
        std::memcpy(syn_imp.values.data(), imp.samples.data(), syn_imp.values.size());
        g_sent.clear();
        fra_set_test_results(&syn_fra, &syn_imp);
        fra_poll_once_for_check();
        int at_imp = -1, at_harm = -1;
        for (size_t i = 0; i < g_sent.size(); ++i) {
            if (type_of(g_sent[i]) == "fra_impulse" && at_imp < 0) at_imp = static_cast<int>(i);
            if (type_of(g_sent[i]) == "fra_harmonics" && at_harm < 0) at_harm = static_cast<int>(i);
        }
        check("poll: fra_impulse sent (index)", at_imp >= 0 ? 1 : 0, 1, 0);
        check("poll: fra_harmonics sent right after it (index difference)", at_harm - at_imp, 1, 0);
        check("poll: the harmonics kept (1 = yes)", fra_harmonics_json().empty() ? 0 : 1, 1, 0);
        g_sent.clear();
        fra_views_added(3, 1u << V_FRA);
        at_imp = at_harm = -1;
        for (size_t i = 0; i < g_sent.size(); ++i) {
            if (type_of(g_sent[i]) == "fra_impulse" && at_imp < 0) at_imp = static_cast<int>(i);
            if (type_of(g_sent[i]) == "fra_harmonics" && at_harm < 0) at_harm = static_cast<int>(i);
        }
        check("replay: fra_harmonics right after fra_impulse (index difference)", at_harm - at_imp, 1, 0);
        fra_set_impulse_for_check(nullptr);
        check("an impulse forgotten forgets its harmonics (1 = empty)", fra_harmonics_json().empty() ? 1 : 0, 1, 0);
        gw_unlock();
    }

    std::printf("%d of %d checks failed\n", g_failed, g_count);
    return g_failed ? 1 : 0;
}
