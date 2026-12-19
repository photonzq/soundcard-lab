// Before-and-after benchmark of the gateway's parts named in performance_review.md, "Suggested optimizations": built
// twice, against the gateway library of main and against the same library with the fixes (opt_bench.sh), and run on
// the Linux computer only. Every case prints its median time and a hash of what it computed (FNV-1a over the bytes).
//   C9   meas_peak_frequency on 10 s of digital silence at 192 kHz (no frequency hint)
//   C10  meas_peak_frequency on 10 s of a 1 kHz tone in noise at 192 kHz
//   C23  sweep_power_spectrum on ten blocks of 5 s at 192 kHz, one after the other (a Calibration reading of ten)
//   C7   the main readout's spectral part at 524 288 points and two channels, as main_readout does it: the published
//        dB rows back to power (spectrum_power_rows), meas_spectrum per row, meas_crosstalk
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>

#include "fft.h"
#include "measure.h"
#include "processing.h"
#include "sweep_calc.h"

static uint64_t fnv(uint64_t h, const void* p, size_t n) {
    const unsigned char* b = static_cast<const unsigned char*>(p);
    for (size_t i = 0; i < n; ++i) h = (h ^ b[i]) * 1099511628211ull;
    return h;
}
static const uint64_t kFnv0 = 1469598103934665603ull;

static double now_s() {
    return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

static double median(std::vector<double> v) {
    std::sort(v.begin(), v.end());
    return v[v.size() / 2];
}

static void report(const char* name, const std::vector<double>& t, uint64_t hash) {
    std::printf("%-44s median %12.4f ms  (min %12.4f, %zu runs)  hash %016llx\n", name, 1e3 * median(t),
                1e3 * *std::min_element(t.begin(), t.end()), t.size(), static_cast<unsigned long long>(hash));
}

struct Lcg {
    uint64_t s;
    double next() {
        s = s * 6364136223846793005ull + 1442695040888963407ull;
        return static_cast<double>(s >> 11) / 4503599627370496.0 - 1.0;
    }
};

static const double kPi = 3.14159265358979323846;

// float samples, as the gateway's traces hold them: a tone of amplitude a at f in uniform noise of half-range e
static std::vector<double> trace(size_t n, double fs, double f, double a, double e, uint64_t seed) {
    std::vector<double> y(n);
    Lcg r{seed};
    for (size_t i = 0; i < n; ++i)
        y[i] = static_cast<double>(static_cast<float>(a * std::sin(2.0 * kPi * f * static_cast<double>(i) / fs) + e * r.next()));
    return y;
}

static void bench_peak(const char* name, const std::vector<double>& y, double fs, int reps) {
    std::vector<double> t;
    double f = 0.0;
    for (int r = 0; r < reps; ++r) {
        const double t0 = now_s();
        f = meas_peak_frequency(y.data(), y.size(), fs);
        t.push_back(now_s() - t0);
    }
    report(name, t, fnv(kFnv0, &f, sizeof f));
    std::printf("    result %.17g\n", f);
}

static void bench_sweep_blocks() {
    const double fs = 192000.0;
    const size_t n = 960000;  // 5 s
    std::vector<std::vector<double>> blocks;
    for (int b = 0; b < 10; ++b) blocks.push_back(trace(n, fs, 997.0, 0.5, 1e-5, 1000 + b));
    std::vector<double> t;
    uint64_t h = kFnv0;
    for (int r = 0; r < 3; ++r) {
        const double t0 = now_s();
        for (const auto& y : blocks) {
            std::vector<double> p;
            double enbw = 0.0;
            sweep_power_spectrum(y.data(), y.size(), &p, &enbw);
            if (r == 0) {
                h = fnv(h, p.data(), p.size() * sizeof(double));
                h = fnv(h, &enbw, sizeof enbw);
            }
        }
        t.push_back(now_s() - t0);
    }
    report("C23 sweep_power_spectrum 10 x 960000", t, h);
}

// The readout's spectral part: a published spectrum of two rows (float dB, as the engine writes them) back to power,
// then the measurements of each row and the crosstalk of the pair.
static void bench_readout() {
    const uint32_t nfft = 524288, bins = nfft / 2 + 1, rows = 2;
    const double fs = 48000.0;
    // two rows from a Hann-windowed transform of a 1 kHz tone with harmonics in noise
    FftRealD* plan = fft_plan_d(nfft);
    std::vector<double> x(nfft), X(nfft + 2), work(nfft);
    std::vector<float> db(static_cast<size_t>(rows) * bins);
    double sw = 0.0, sw2 = 0.0;
    for (uint32_t i = 0; i < nfft; ++i) {
        const double w = 0.5 - 0.5 * std::cos(2.0 * kPi * i / nfft);
        sw += w;
        sw2 += w * w;
    }
    for (uint32_t c = 0; c < rows; ++c) {
        Lcg r{55 + c};
        for (uint32_t i = 0; i < nfft; ++i) {
            const double t = i / fs;
            double v = 0.3 * std::sin(2 * kPi * 1000.0 * t) + 3e-5 * std::sin(2 * kPi * 2000.0 * t) +
                       1e-5 * std::sin(2 * kPi * 3000.0 * t) + 1e-6 * r.next();
            if (c == 1) v *= 0.01;  // the second row: the tone leaking 40 dB down
            x[i] = v * (0.5 - 0.5 * std::cos(2.0 * kPi * i / nfft));
        }
        fft_reald_forward(plan, x.data(), X.data(), work.data());
        for (uint32_t k = 0; k < bins; ++k) {
            double p = 2.0 * (X[2 * k] * X[2 * k] + X[2 * k + 1] * X[2 * k + 1]) / (sw * sw);
            if (k == 0 || k == bins - 1) p *= 0.5;
            db[static_cast<size_t>(c) * bins + k] = static_cast<float>(p > 0 ? 10.0 * std::log10(p) : -300.0);
        }
    }
    const double enbw = nfft * sw2 / (sw * sw);
    const int lobe = 2;
    std::vector<double> tc, tm, tx;
    uint64_t h = kFnv0;
    for (int r = 0; r < 7; ++r) {
        std::vector<double> p(static_cast<size_t>(rows) * bins);
        const double t0 = now_s();
        for (size_t i = 0; i < p.size(); ++i) {  // spectrum_power_rows (main_page.cpp)
            const double d = static_cast<double>(db[i]);
            p[i] = d <= -299.0 ? 0.0 : std::pow(10.0, d / 10.0) / 2.0;
        }
        const double t1 = now_s();
        std::vector<MeasSpectrum> ms(rows);
        for (uint32_t c = 0; c < rows; ++c)
            ms[c] = meas_spectrum(p.data() + static_cast<size_t>(c) * bins, bins, fs, nfft, enbw, lobe, 20.0, 20000.0, 9);
        const double t2 = now_s();
        std::vector<MeasCrosstalk> xt = meas_crosstalk(p.data(), rows, bins, fs, nfft, enbw, lobe, 20.0, 20000.0);
        const double t3 = now_s();
        tc.push_back(t1 - t0);
        tm.push_back(t2 - t1);
        tx.push_back(t3 - t2);
        if (r == 0)
            for (uint32_t c = 0; c < rows; ++c) {
                h = fnv(h, &ms[c].f1_hz, sizeof(double));
                h = fnv(h, &ms[c].thdn_db, sizeof(double));
                h = fnv(h, &ms[c].level_dbfs, sizeof(double));
            }
    }
    report("C7  readout: dB rows to power 2 x 262145", tc, 0);
    report("C7  readout: meas_spectrum 2 rows", tm, h);
    report("C7  readout: meas_crosstalk 2 rows", tx, 0);
}

int main() {
    std::printf("gateway benchmark (performance_review.md, Suggested optimizations)\n");
    const double fs = 192000.0;
    const size_t n = 1920000;  // 10 s
    bench_peak("C9  meas_peak_frequency silence 10 s 192 kHz", std::vector<double>(n, 0.0), fs, 5);
    bench_peak("C10 meas_peak_frequency tone 10 s 192 kHz", trace(n, fs, 1000.0, 0.1, 1e-4, 7), fs, 5);
    bench_sweep_blocks();
    bench_readout();
    return 0;
}
