// Before-and-after benchmark of the gateway's costs fixed in framework_plan.md, Section 137: built twice, against the
// gateway library of main and against the same library with the fixes (cost_bench_run.sh), and run on the Linux
// computer only. Every case prints its median time and a hash of what it computed (FNV-1a over the bytes).
//   A-weighting  meas_spectrum per row, as the readout calls it on a miss of its kept measurements, at 524 288
//                points and 48 kHz (262 145 bins), two rows and eight; the rows hold a 1 kHz line on a floor
//   waveform     meas_waveform without frequency hints (no spectrum), the readout's cost per trace that the kept
//                readings now save while the trace stays: two channels of 0.2 s at 48 kHz and of 1 s at 192 kHz
//   previews     filter_analysis for the Filters page at 192 kHz, a Butterworth high-pass of order 4 at 1 Hz and a
//                Gaussian low-pass at 1 kHz (201 taps), with the time responses and without them
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include "input_filter.h"
#include "json.h"
#include "measure.h"

static uint64_t fnv(uint64_t h, const void* p, size_t n) {
    const unsigned char* b = static_cast<const unsigned char*>(p);
    for (size_t i = 0; i < n; ++i) h = (h ^ b[i]) * 1099511628211ull;
    return h;
}
static const uint64_t kFnv0 = 1469598103934665603ull;
static const double kPi = 3.14159265358979323846;

static double now_s() {
    return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

static double median(std::vector<double> v) {
    std::sort(v.begin(), v.end());
    return v[v.size() / 2];
}

static void report(const char* name, const std::vector<double>& t, uint64_t hash) {
    std::printf("%-58s median %12.4f ms  (min %12.4f, %zu runs)  hash %016llx\n", name, 1e3 * median(t),
                1e3 * *std::min_element(t.begin(), t.end()), t.size(), static_cast<unsigned long long>(hash));
    std::fflush(stdout);
}

static uint64_t lcg_state = 12345;
static double uniform() {
    lcg_state = lcg_state * 6364136223846793005ull + 1442695040888963407ull;
    return static_cast<double>(lcg_state >> 11) / 9007199254740992.0;
}

// rows of a power spectrum at nfft points and fs: a 1 kHz line of 0.25 FS^2 spread over a Hann lobe, a floor of 1e-12
static std::vector<double> spectrum_rows(uint32_t rows, uint32_t nfft, double fs) {
    const uint32_t bins = nfft / 2 + 1;
    std::vector<double> p(static_cast<size_t>(rows) * bins);
    const double k1 = 1000.0 * nfft / fs;
    for (uint32_t r = 0; r < rows; ++r)
        for (uint32_t i = 0; i < bins; ++i) {
            const double d = std::fabs(static_cast<double>(i) - k1);
            p[static_cast<size_t>(r) * bins + i] =
                1e-12 * (0.5 + uniform()) + (d <= 2.0 ? 0.25 * std::exp(-d * d) : 0.0);
        }
    return p;
}

static void bench_a_weighting(uint32_t rows) {
    const uint32_t nfft = 524288, bins = nfft / 2 + 1;
    const double fs = 48000.0;
    const std::vector<double> p = spectrum_rows(rows, nfft, fs);
    std::vector<double> t;
    uint64_t h = kFnv0;
    for (int run = 0; run < 7; ++run) {
        const double t0 = now_s();
        std::vector<MeasSpectrum> ms(rows);
        for (uint32_t r = 0; r < rows; ++r)
            ms[r] = meas_spectrum(p.data() + static_cast<size_t>(r) * bins, bins, fs, nfft, 1.5, 2, 20.0, 20000.0, 9);
        t.push_back(now_s() - t0);
        if (run == 0) {
            yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
            for (const MeasSpectrum& m : ms) {
                char* txt = yyjson_mut_val_write(meas_spectrum_json(d, &m), 0, nullptr);
                if (txt) h = fnv(h, txt, std::strlen(txt));
                std::free(txt);
            }
            yyjson_mut_doc_free(d);
        }
    }
    char name[96];
    std::snprintf(name, sizeof name, "A-weighting: meas_spectrum, %u rows of 262 145 bins", rows);
    report(name, t, h);
}

static void bench_waveform(double seconds, double fs) {
    const uint32_t ch = 2;
    const uint64_t frames = static_cast<uint64_t>(seconds * fs);
    std::vector<float> x(static_cast<size_t>(frames) * ch);
    for (uint64_t i = 0; i < frames; ++i)
        for (uint32_t c = 0; c < ch; ++c)
            x[i * ch + c] = static_cast<float>(0.5 * std::sin(2.0 * kPi * 997.0 * static_cast<double>(i) / fs + c) +
                                               1e-3 * (uniform() - 0.5));
    std::vector<double> t;
    uint64_t h = kFnv0;
    for (int run = 0; run < 5; ++run) {
        const double t0 = now_s();
        const std::vector<MeasWaveform> w = meas_waveform(x.data(), frames, ch, fs, nullptr, 0);
        t.push_back(now_s() - t0);
        if (run == 0)
            for (const MeasWaveform& m : w) h = fnv(h, &m.freq_hz, sizeof m.freq_hz);
    }
    char name[96];
    std::snprintf(name, sizeof name, "waveform: meas_waveform, 2 channels, %.1f s at %.0f kHz, no hint", seconds,
                  fs / 1000.0);
    report(name, t, h);
}

static void bench_preview(bool time_responses) {
    const double fs = 192000.0;
    FilterCfg c = filter_default_cfg();
    c.highpass.on = true;
    c.highpass.type = "butterworth";
    c.highpass.order = 4;
    c.highpass.corner_hz = 1.0;
    c.lowpass.on = true;
    c.lowpass.type = "gaussian";
    c.lowpass.order = 4;
    c.lowpass.corner_hz = 1000.0;
    const FilterDesign d = filter_design(c, fs);
    if (!d.problems.empty()) {
        std::printf("previews: the design was refused: %s\n", d.problems[0].c_str());
        return;
    }
    std::vector<double> t;
    uint64_t h = kFnv0;
    for (int run = 0; run < 5; ++run) {
        const double t0 = now_s();
        const FilterAnalysis a = filter_analysis(d, fs, time_responses);
        t.push_back(now_s() - t0);
        if (run == 0) {
            h = fnv(h, a.mag_db.data(), a.mag_db.size() * sizeof(double));
            h = fnv(h, a.phase_deg.data(), a.phase_deg.size() * sizeof(double));
            h = fnv(h, a.group_delay_s.data(), a.group_delay_s.size() * sizeof(double));
            h = fnv(h, &a.enbw_hz, sizeof a.enbw_hz);
            h = fnv(h, a.impulse_per_s.data(), a.impulse_per_s.size() * sizeof(double));
            h = fnv(h, a.step.data(), a.step.size() * sizeof(double));
            if (run == 0 && time_responses)
                std::printf("previews: %zu FIR taps, time responses over %lld frames\n", filter_fir_taps(d).size(),
                            static_cast<long long>(a.time_frames));
        }
    }
    report(time_responses ? "previews: filter_analysis with the time responses"
                          : "previews: filter_analysis without the time responses",
           t, h);
}

int main() {
    bench_a_weighting(2);
    bench_a_weighting(8);
    bench_waveform(0.2, 48000.0);
    bench_waveform(1.0, 192000.0);
    bench_preview(false);
    bench_preview(true);
    return 0;
}
