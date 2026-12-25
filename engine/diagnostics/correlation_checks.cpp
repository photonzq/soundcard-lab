// Checks of the correlation page's averager (correlation.h; framework_plan.md, Section 145) through its API, with
// known signals. Each check prints its value, the reference, the error and the tolerance, as in core_checks.cpp. No
// audio device is needed; the random numbers have fixed seeds.
//
//  1. Channel b is channel a's white noise delayed by +37 and by -120 frames: with both estimators the plain and the
//     phase-transformed peaks lie at those lags, with heights 1.
//  2. Channel b is channel a delayed by 37 frames plus independent noise of the same power: the plain peak is the
//     correlation coefficient 1/sqrt(2) with both estimators.
//  3. Low-passed noise delayed by 37 frames: the phase transform's peak is narrower than the plain one's.
//  4. Autocorrelations read exactly 1 at lag 0 in every mode offered and with both estimators, one signal's level and
//     phase changing from record to record; they are even in the lag; a sine's reads 1 at its period.
//  5. Channel b inverted: -1 at the true lag; with the entry's invert, +1.
//  6. Rejection: of 20 records, the 5 holding a sample at 0.9995 FS are counted and left out; off, all 20 enter.
//  7. Output signals: an output's frames paired with an input's by the offset Delta (Eq. 14): the peak at lag 0 when
//     Delta is the streams' offset, at the difference otherwise, half a frame for half a frame of offset; the states
//     when the offset is not known, the output stream is missing, lacks the channel, or has not written the frames.
//  8. The slot's room (Section 145.17): the most entries at each record length and estimator, and the refusals.
//  9. The equivalent count with overlapping records, against q = sum_i sum_k v_i v_k OC(t_k - t_i)^2 written out from
//     the weights and the record's weighting (Hann, or the plain record of the linear estimator).
// 10. The entries' descriptors: corr_entry_bits round trip, and the rows' descriptors after the rows.
// 11. Latest-record mode with skip_ahead: of ten records fed at once only the last is transformed, and the rows are
//     those of the last record alone.
// 12. The linear estimator reaches a delay of 700 frames at 1024 points, beyond the circular one's lags, within its
//     search limit 0.7 (N - 1).
// 13. A DC offset on each input (framework_plan.md, Section 149.6): with the records as they are (the default) the
//     coefficient away from lag 0 is the offsets' product over the signals' rms, mu_a mu_b / sqrt((s^2 + mu_a^2)
//     (s^2 + mu_b^2)), at every lag and with both estimators; with each record's mean removed it is about 0.
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <new>
#include <random>
#include <string>
#include <vector>

#include "correlation.h"
#include "ring.h"
#include "shm_layout.h"

static int g_failures = 0;
static int g_checks = 0;

static void check(const std::string& what, double value, double reference, double tolerance) {
    const double err = std::fabs(value - reference);
    const bool ok = err <= tolerance;
    ++g_checks;
    if (!ok) ++g_failures;
    std::printf("  %s %s: value %.9g, reference %.9g, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL",
                what.c_str(), value, reference, err, tolerance);
}

static CorrSettings settings(uint32_t nfft, uint32_t hop, CorrEstimator est, const std::vector<CorrEntry>& e,
                             AverageMode avg = AVG_LINEAR, uint32_t count = 0) {
    CorrSettings s = {};
    s.nfft = nfft;
    s.hop = hop;
    s.estimator = est;
    s.average = avg;
    s.average_count = count;
    s.offset = CORR_OFFSET_NONE;
    s.entries = static_cast<uint32_t>(e.size());
    s.entry = e.data();
    return s;
}

// Interleaved two-channel frames: a, and a delayed by `delay` frames (negative: earlier) plus noise of rms `extra`.
static std::vector<float> pair(size_t frames, int delay, double extra, bool lowpass, uint64_t seed) {
    std::mt19937_64 rng(seed);
    std::normal_distribution<double> g(0.0, 0.1);
    const size_t pad = 4096;
    std::vector<double> a(frames + 2 * pad);
    double y = 0.0;
    for (double& v : a) {
        const double x = g(rng);
        y = lowpass ? 0.95 * y + 0.05 * x * 4.0 : x;
        v = y;
    }
    std::vector<float> out(2 * frames);
    std::normal_distribution<double> e(0.0, extra > 0.0 ? extra : 1.0);
    for (size_t i = 0; i < frames; ++i) {
        out[2 * i] = static_cast<float>(a[pad + i]);
        out[2 * i + 1] = static_cast<float>(a[pad + i - delay] + (extra > 0.0 ? e(rng) : 0.0));
    }
    return out;
}

// The rows of an averager (rows * (lags + 1) values, the descriptors after the rows).
static std::vector<float> rows_of(Corr* c) {
    const uint32_t lags = corr_lags(c->set.nfft, c->set.estimator);
    std::vector<float> v(size_t{c->n_rows} * (lags + 1));
    corr_rows(c, v.data());
    return v;
}

struct Peak {
    int lag;
    double height;
    double refined;  // the lag refined by a parabola through the peak and its neighbours
    double width;    // frames between the half-height points around the peak
};

// The value of largest magnitude in row `row` within `limit` frames of lag 0.
static Peak peak_of(Corr* c, const std::vector<float>& v, uint32_t row, double limit) {
    const uint32_t lags = corr_lags(c->set.nfft, c->set.estimator);
    const int center = static_cast<int>(corr_center(c->set.nfft, c->set.estimator));
    const float* r = v.data() + size_t{row} * lags;
    int best = center;
    for (int i = 0; i < static_cast<int>(lags); ++i)
        if (std::fabs(i - center) <= limit && std::fabs(r[i]) > std::fabs(r[best])) best = i;
    const double s = r[best] < 0.0f ? -1.0 : 1.0;
    double refined = best - center;
    if (best > 0 && best + 1 < static_cast<int>(lags)) {
        const double a = s * r[best - 1], b = s * r[best], cc = s * r[best + 1], den = a - 2.0 * b + cc;
        if (den < 0.0) refined += 0.5 * (a - cc) / den;
    }
    int lo = best, hi = best;
    while (lo > 0 && std::fabs(r[lo]) > 0.5 * std::fabs(r[best])) --lo;
    while (hi + 1 < static_cast<int>(lags) && std::fabs(r[hi]) > 0.5 * std::fabs(r[best])) ++hi;
    return {best - center, r[best], refined, static_cast<double>(hi - lo)};
}

static const char* est_name(CorrEstimator e) { return e == CORR_LINEAR ? "linear" : "circular"; }

// A stream in memory, as the engine lays out its output stream (shm_layout.h).
struct MemStream {
    void* p = nullptr;
    StreamViews v = {};
    explicit MemStream(uint32_t channels, uint64_t capacity) {
        const StreamLayout L = stream_layout(capacity, channels, 64);
        p = ::operator new(static_cast<size_t>(L.total_bytes), std::align_val_t(4096));
        std::memset(p, 0, static_cast<size_t>(L.total_bytes));
        stream_init(p, L.total_bytes, 1, 48000, channels, capacity, 1024, 64, &v);
    }
    ~MemStream() { ::operator delete(p, std::align_val_t(4096)); }
    void write(const std::vector<float>& frames) {
        const uint32_t ch = v.ring.channels;
        const uint64_t n = frames.size() / ch;
        for (uint64_t i = 0; i < n; i += 1024) {
            const uint64_t k = n - i < 1024 ? n - i : 1024;
            ring_write(&v.ring, frames.data() + i * ch, k);
        }
    }
};

int main() {
    std::setvbuf(stdout, nullptr, _IONBF, 0);
    const uint32_t nfft = 4096;
    const CorrEstimator ests[] = {CORR_CIRCULAR, CORR_LINEAR};

    std::printf("1. white noise, channel b delayed\n");
    for (CorrEstimator est : ests) {
        for (int delay : {37, -120}) {
            for (bool phat : {false, true}) {
                const std::vector<CorrEntry> e = {{0, 1, false, phat}};
                const CorrSettings s = settings(nfft, nfft / 2, est, e);
                Corr* c = corr_create(&s, 48000.0, 2);
                const auto x = pair(size_t{nfft} * 40, delay, 0.0, false, 7);
                corr_feed(c, x.data(), x.size() / 2, 0, nullptr);
                const auto v = rows_of(c);
                const Peak p = peak_of(c, v, 0, corr_search_lag(nfft, est));
                const std::string what = std::string(est_name(est)) + (phat ? ", phase transform" : ", plain") +
                                         ", delay " + std::to_string(delay);
                check(what + ": lag of the peak (frames)", p.lag, delay, 0.0);
                check(what + ": height of the peak", p.height, 1.0, 0.03);
                corr_destroy(c);
            }
        }
    }

    std::printf("2. white noise delayed by 37 frames plus independent noise of the same power\n");
    for (CorrEstimator est : ests) {
        const std::vector<CorrEntry> e = {{0, 1, false, false}};
        const CorrSettings s = settings(nfft, nfft / 2, est, e);
        Corr* c = corr_create(&s, 48000.0, 2);
        const auto x = pair(size_t{nfft} * 200, 37, 0.1, false, 11);
        corr_feed(c, x.data(), x.size() / 2, 0, nullptr);
        const auto v = rows_of(c);
        const Peak p = peak_of(c, v, 0, corr_search_lag(nfft, est));
        check(std::string(est_name(est)) + ": lag of the peak (frames)", p.lag, 37, 0.0);
        check(std::string(est_name(est)) + ": height, the correlation coefficient 1/sqrt(2)", p.height,
              1.0 / std::sqrt(2.0), 0.03);
        corr_destroy(c);
    }

    std::printf("3. low-passed noise delayed by 37 frames: the phase transform's peak is narrower\n");
    {
        const std::vector<CorrEntry> e = {{0, 1, false, false}, {0, 1, false, true}};
        const CorrSettings s = settings(nfft, nfft / 2, CORR_CIRCULAR, e);
        Corr* c = corr_create(&s, 48000.0, 2);
        const auto x = pair(size_t{nfft} * 60, 37, 0.0, true, 13);
        corr_feed(c, x.data(), x.size() / 2, 0, nullptr);
        const auto v = rows_of(c);
        const Peak a = peak_of(c, v, 0, corr_search_lag(nfft, CORR_CIRCULAR));
        const Peak b = peak_of(c, v, 1, corr_search_lag(nfft, CORR_CIRCULAR));
        check("plain: lag (frames)", a.lag, 37, 0.0);
        check("phase transform: lag (frames)", b.lag, 37, 0.0);
        check("phase transform's half-height width under a quarter of the plain one's (1 = yes)",
              b.width * 4.0 < a.width ? 1.0 : 0.0, 1.0, 0.0);
        std::printf("  (half-height widths: plain %.0f frames, phase transform %.0f frames)\n", a.width, b.width);
        corr_destroy(c);
    }

    std::printf("4. autocorrelations: 1 at lag 0 in every mode, even in the lag, 1 at a sine's period\n");
    {
        struct Mode {
            const char* name;
            AverageMode avg;
            uint32_t count;
        };
        const Mode modes[] = {{"linear", AVG_LINEAR, 0}, {"exponential, N = 4", AVG_EXPONENTIAL, 4},
                              {"latest record", AVG_NONE, 0}};
        const uint32_t n = 1024;
        for (CorrEstimator est : ests) {
            for (const Mode& md : modes) {
                const std::vector<CorrEntry> e = {{0, 0, false, false}, {1, 1, false, false}};
                const CorrSettings s = settings(n, n, est, e, md.avg, md.count);
                Corr* c = corr_create(&s, 48000.0, 2);
                std::mt19937_64 rng(17);
                std::normal_distribution<double> g(0.0, 0.05);
                std::vector<float> seg(2 * size_t{n});
                for (int k = 0; k < 12; ++k) {
                    const double level = 1.0 + 0.8 * std::sin(1.3 * k), phase = 2.1 * k;
                    for (uint32_t i = 0; i < n; ++i) {
                        const double t = 0.3 * std::sin(2.0 * 3.14159265358979323846 * 50.0 * i / n + phase);
                        seg[2 * i] = static_cast<float>(level * g(rng) + t);
                        seg[2 * i + 1] = static_cast<float>(0.5 * g(rng));
                    }
                    corr_feed(c, seg.data(), n, static_cast<uint64_t>(k) * n, nullptr);
                }
                const auto v = rows_of(c);
                const uint32_t lags = corr_lags(n, est), center = corr_center(n, est);
                const std::string what = std::string(est_name(est)) + ", " + md.name;
                check(what + ": input 1's value at lag 0", v[center], 1.0, 1e-6);
                check(what + ": input 2's value at lag 0", v[lags + center], 1.0, 1e-6);
                double odd = 0.0;
                for (uint32_t k = 1; k <= center; ++k) odd = std::fmax(odd, std::fabs(v[center + k] - v[center - k]));
                check(what + ": largest |r(tau) - r(-tau)|", odd, 0.0, 1e-6);
                corr_destroy(c);
            }
            // a sine of period 48 frames: 1 at lag 48
            const std::vector<CorrEntry> e = {{0, 0, false, false}};
            const CorrSettings s = settings(nfft, nfft / 2, est, e);
            Corr* c = corr_create(&s, 48000.0, 1);
            std::vector<float> x(size_t{nfft} * 10);
            for (size_t i = 0; i < x.size(); ++i)
                x[i] = static_cast<float>(0.5 * std::sin(2.0 * 3.14159265358979323846 * i / 48.0));
            corr_feed(c, x.data(), x.size(), 0, nullptr);
            const auto v = rows_of(c);
            check(std::string(est_name(est)) + ": a sine's autocorrelation at its period, 48 frames",
                  v[corr_center(nfft, est) + 48], 1.0, 0.01);
            corr_destroy(c);
        }
    }

    std::printf("5. channel b inverted, and the entry's invert\n");
    {
        auto x = pair(size_t{nfft} * 40, 37, 0.0, false, 7);
        for (size_t i = 0; i < x.size() / 2; ++i) x[2 * i + 1] = -x[2 * i + 1];
        for (CorrEstimator est : ests) {
            for (bool phat : {false, true}) {
                const std::vector<CorrEntry> e = {{0, 1, false, phat}, {0, 1, true, phat}};
                const CorrSettings s = settings(nfft, nfft / 2, est, e);
                Corr* c = corr_create(&s, 48000.0, 2);
                corr_feed(c, x.data(), x.size() / 2, 0, nullptr);
                const auto v = rows_of(c);
                const uint32_t lags = corr_lags(nfft, est), center = corr_center(nfft, est);
                const std::string what = std::string(est_name(est)) + (phat ? ", phase transform" : ", plain");
                check(what + ", b inverted: the value at lag 37", v[center + 37], -1.0, 0.03);
                check(what + ", with invert: the value at lag 37", v[lags + center + 37], 1.0, 0.03);
                corr_destroy(c);
            }
        }
    }

    std::printf("6. rejection of clipped records\n");
    for (bool reject : {true, false}) {
        const std::vector<CorrEntry> e = {{1, 1, false, false}};
        CorrSettings s = settings(1024, 1024, CORR_CIRCULAR, e);
        s.reject_overload = reject;
        Corr* c = corr_create(&s, 48000.0, 2);
        std::vector<float> x(2 * 1024 * 20, 0.01f);
        for (int r : {2, 5, 9, 14, 18}) x[2 * (static_cast<size_t>(r) * 1024 + 500)] = 0.9995f;  // on input 1
        corr_feed(c, x.data(), x.size() / 2, 0, nullptr);
        const std::string what = reject ? "rejection on" : "rejection off";
        check(what + " (a clip on another input than the entry's): records averaged", static_cast<double>(c->segments),
              reject ? 15.0 : 20.0, 0.0);
        check(what + ": records rejected", static_cast<double>(c->rejected), reject ? 5.0 : 0.0, 0.0);
        corr_clear(c);
        check(what + ": the count starts again with the average", static_cast<double>(c->rejected), 0.0, 0.0);
        corr_destroy(c);
    }

    std::printf("7. output signals paired by the offset\n");
    {
        // the output's channel 0 holds white noise s[n_out]; the input's channel 0 holds s[n_in - 300]: the streams'
        // offset is Delta = 300 (n_in = n_out + Delta)
        const uint32_t n = 4096;
        const size_t total = size_t{n} * 40;
        std::mt19937_64 rng(23);
        std::normal_distribution<double> g(0.0, 0.1);
        std::vector<double> sig(total + 3000);
        for (double& v : sig) v = g(rng);
        MemStream out(2, 262144);
        std::vector<float> of(2 * (total + 2000), 0.0f);  // every output frame the inputs pair with, and more
        for (size_t i = 0; i < total + 2000; ++i) of[2 * i] = static_cast<float>(sig[i]);
        out.write(of);
        std::vector<float> in(total);
        const size_t first = 1000;  // the input's first index
        for (size_t i = 0; i < total; ++i) in[i] = static_cast<float>(sig[first + i - 300]);
        const std::vector<CorrEntry> e = {{kCorrOutput + 0, 0, false, false}};
        struct Case {
            const char* name;
            double offset;
            double lag;
        };
        const Case cases[] = {{"Delta 300, the streams' offset: the peak at lag 0", 300.0, 0.0},
                              {"Delta 250: the input 50 frames later", 250.0, 50.0},
                              {"Delta 299.5: half a frame", 299.5, 0.5}};
        for (const Case& cs : cases) {
            const CorrSettings s = settings(n, n / 2, CORR_CIRCULAR, e);
            Corr* c = corr_create(&s, 48000.0, 1);
            corr_set_offset(c, true, cs.offset);
            corr_feed(c, in.data(), total, first, &out.v);
            const auto v = rows_of(c);
            const Peak p = peak_of(c, v, 0, corr_search_lag(n, CORR_CIRCULAR));
            check(std::string(cs.name) + ": state running", c->state, CORR_RUNNING, 0.0);
            check(std::string(cs.name) + ": the lag refined (frames)", p.refined, cs.lag, cs.lag == 0.5 ? 0.05 : 1e-3);
            if (cs.lag != 0.5) check(std::string(cs.name) + ": the height", p.height, 1.0, 0.03);
            corr_destroy(c);
        }
        {
            const CorrSettings s = settings(n, n / 2, CORR_CIRCULAR, e);
            Corr* c = corr_create(&s, 48000.0, 1);
            corr_feed(c, in.data(), total, first, &out.v);  // no offset handed over
            check("no offset known: state", c->state, CORR_NO_OFFSET, 0.0);
            check("no offset known: records averaged", static_cast<double>(c->segments), 0.0, 0.0);
            check("no offset known: the input frames counted lost", static_cast<double>(c->output_lost), total, 0.0);
            corr_set_offset(c, true, 300.0);
            corr_feed(c, in.data(), total, first, nullptr);
            check("no output stream: state", c->state, CORR_NO_OUTPUT, 0.0);
            corr_destroy(c);
        }
        {
            const std::vector<CorrEntry> e5 = {{kCorrOutput + 5, 0, false, false}};
            const CorrSettings s = settings(n, n / 2, CORR_CIRCULAR, e5);
            Corr* c = corr_create(&s, 48000.0, 1);
            corr_set_offset(c, true, 300.0);
            corr_feed(c, in.data(), total, first, &out.v);
            check("output 6 of an output of 2 channels: state", c->state, CORR_NO_OUTPUT, 0.0);
            corr_destroy(c);
        }
        {
            const CorrSettings s = settings(n, n / 2, CORR_CIRCULAR, e);
            Corr* c = corr_create(&s, 48000.0, 1);
            corr_set_offset(c, true, 0.0);
            // the output has written total + 2000 frames; inputs from index 200000 on need frames it has not written
            corr_feed(c, in.data(), n, 200000, &out.v);
            check("the output's frames not written yet: state", c->state, CORR_OUTPUT_BEHIND, 0.0);
            check("... a new offset starts the average again (1 = yes)", corr_set_offset(c, true, 10.0) ? 1.0 : 0.0,
                  1.0, 0.0);
            check("... the same offset again does not (1 = yes)", corr_set_offset(c, true, 10.0) ? 1.0 : 0.0, 0.0,
                  0.0);
            corr_destroy(c);
        }
    }

    std::printf("8. the slot's room and the refusals\n");
    {
        struct Room {
            uint32_t n;
            CorrEstimator est;
            double most;
        };
        const Room rooms[] = {{524288, CORR_CIRCULAR, 15}, {524288, CORR_LINEAR, 4}, {131072, CORR_CIRCULAR, 63},
                              {131072, CORR_LINEAR, 16},   {8192, CORR_CIRCULAR, 1023}, {8192, CORR_LINEAR, 256},
                              {1024, CORR_CIRCULAR, 1024}};
        for (const Room& r : rooms)
            check(std::to_string(r.n) + " points, " + est_name(r.est) + ": the most entries",
                  corr_max_entries(r.n, r.est), r.most, 0.0);
        check("2^22 values: the room", kCorrValues, 4194304.0, 0.0);
        char buf[200];
        std::vector<CorrEntry> many(16, CorrEntry{0, 0, false, false});
        CorrSettings s = settings(524288, 262144, CORR_CIRCULAR, many);
        const char* p = corr_settings_problem(&s, 2, buf, sizeof(buf));
        check(std::string("16 entries at 524288 points circular refused: ") + (p ? p : "(none)"),
              p && std::strstr(p, "at most 15") ? 1.0 : 0.0, 1.0, 0.0);
        many.resize(15);
        s = settings(524288, 262144, CORR_CIRCULAR, many);
        check("15 there taken (1 = yes)", corr_settings_problem(&s, 2, buf, sizeof(buf)) == nullptr ? 1.0 : 0.0, 1.0,
              0.0);
        const std::vector<CorrEntry> one = {{0, 1, false, false}};
        struct Bad {
            const char* name;
            CorrSettings s;
            const char* says;
        };
        CorrSettings b1 = settings(3000, 1500, CORR_CIRCULAR, one);
        CorrSettings b2 = settings(4096, 64, CORR_CIRCULAR, one);
        CorrSettings b3 = settings(4096, 2048, CORR_CIRCULAR, one, AVG_PEAK_HOLD);
        const std::vector<CorrEntry> ap = {{0, 0, false, true}};
        CorrSettings b4 = settings(4096, 2048, CORR_CIRCULAR, ap);
        const std::vector<CorrEntry> far = {{0, 5, false, false}};
        CorrSettings b5 = settings(4096, 2048, CORR_CIRCULAR, far);
        CorrSettings b6 = settings(512, 256, CORR_CIRCULAR, one);
        const Bad bads[] = {{"3000 points", b1, "record length"},
                            {"an overlap of 63/64", b2, "overlap"},
                            {"peak hold", b3, "average mode"},
                            {"an autocorrelation's phase transform", b4, "autocorrelation"},
                            {"input 6 of a stream of 2", b5, "not in the stream"},
                            {"512 points", b6, "record length"}};
        for (const Bad& bd : bads) {
            const char* q = corr_settings_problem(&bd.s, 2, buf, sizeof(buf));
            check(std::string(bd.name) + " refused: " + (q ? q : "(none)"), q && std::strstr(q, bd.says) ? 1.0 : 0.0,
                  1.0, 0.0);
        }
        const std::vector<CorrEntry> outs = {{kCorrOutput + 3, 1, false, false}};
        CorrSettings g1 = settings(4096, 2048, CORR_CIRCULAR, outs);
        check("output 4 with input 2 taken whatever the output stream (1 = yes)",
              corr_settings_problem(&g1, 2, buf, sizeof(buf)) == nullptr ? 1.0 : 0.0, 1.0, 0.0);
    }

    std::printf("9. the equivalent count with overlapping records, against the weights directly\n");
    {
        const uint32_t n = 1024;
        auto direct = [n](bool hann, const std::vector<double>& v, const std::vector<uint64_t>& t) {
            std::vector<double> wd(n, 1.0);
            if (hann) window_fill_d(WIN_HANN, n, wd.data());
            double w2 = 0.0;
            for (double x : wd) w2 += x * x;
            double q = 0.0;
            for (size_t i = 0; i < v.size(); ++i)
                for (size_t k = 0; k < v.size(); ++k) {
                    const uint64_t d = t[i] > t[k] ? t[i] - t[k] : t[k] - t[i];
                    if (d >= n) continue;
                    double l = 0.0;
                    for (uint64_t j = 0; j + d < n; ++j) l += wd[j] * wd[j + d];
                    q += v[i] * v[k] * (l / w2) * (l / w2);
                }
            return 1.0 / q;
        };
        auto weights = [](AverageMode avg, uint32_t count, size_t m) {
            std::vector<double> v;
            for (size_t j = 0; j < m; ++j) {
                double a = 1.0 / static_cast<double>(j + 1);
                if (avg == AVG_EXPONENTIAL && count > 0 && j + 1 > count) a = 1.0 / count;
                for (double& x : v) x *= 1.0 - a;
                v.push_back(j == 0 ? 1.0 : a);
            }
            return v;
        };
        struct Case {
            const char* name;
            CorrEstimator est;
            uint32_t hop;
            AverageMode avg;
            uint32_t count;
        };
        const Case cases[] = {{"circular (Hann), 50 %, linear", CORR_CIRCULAR, 512, AVG_LINEAR, 0},
                              {"circular (Hann), 96.875 %, linear", CORR_CIRCULAR, 32, AVG_LINEAR, 0},
                              {"linear (plain record), 75 %, linear", CORR_LINEAR, 256, AVG_LINEAR, 0},
                              {"linear (plain record), 87.5 %, exponential, N = 8", CORR_LINEAR, 128, AVG_EXPONENTIAL,
                               8}};
        const size_t m = 60;
        for (const Case& cs : cases) {
            const std::vector<CorrEntry> e = {{0, 0, false, false}};
            const CorrSettings s = settings(n, cs.hop, cs.est, e, cs.avg, cs.count);
            Corr* c = corr_create(&s, 48000.0, 1);
            const size_t frames = (m - 1) * cs.hop + n;
            std::vector<float> x(frames, 0.01f);
            corr_feed(c, x.data(), frames, 0, nullptr);
            std::vector<uint64_t> t(m);
            for (size_t i = 0; i < m; ++i) t[i] = i * cs.hop;
            const double want = direct(cs.est == CORR_CIRCULAR, weights(cs.avg, cs.count, m), t);
            check(std::string(cs.name) + ", 60 records: equivalent count", corr_equivalent_records(c), want,
                  1e-9 * want);
            corr_destroy(c);
        }
    }

    std::printf("10. the entries' descriptors\n");
    {
        const CorrEntry e = {kCorrOutput + 1023, 1023, true, true};
        const CorrEntry f = corr_entry_of(corr_entry_bits(e));
        check("round trip: a", f.a, e.a, 0.0);
        check("round trip: b", f.b, e.b, 0.0);
        check("round trip: invert and phase transform (2 = both)", (f.invert ? 1 : 0) + (f.phat ? 1 : 0), 2.0, 0.0);
        check("the bits within 24 (a command's double holds them exactly)", corr_entry_bits(e) < (1u << 24) ? 1 : 0,
              1.0, 0.0);
        const std::vector<CorrEntry> es = {{0, 0, false, false}, {0, 1, true, false}, {1, 0, false, true}};
        const CorrSettings s = settings(1024, 512, CORR_CIRCULAR, es);
        Corr* c = corr_create(&s, 48000.0, 2);
        const auto v = rows_of(c);
        const uint32_t lags = corr_lags(1024, CORR_CIRCULAR);
        for (uint32_t r = 0; r < 3; ++r) {
            uint32_t bits = 0;
            std::memcpy(&bits, &v[size_t{3} * lags + r], sizeof(bits));
            check("row " + std::to_string(r + 1) + "'s descriptor after the rows", bits, corr_entry_bits(es[r]), 0.0);
        }
        check("signals transformed for three entries on two inputs", c->n_sig, 2.0, 0.0);
        corr_destroy(c);
    }

    std::printf("11. latest-record mode with skip_ahead: one transform for ten records\n");
    {
        const uint32_t n = 1024;
        const std::vector<CorrEntry> e = {{0, 1, false, false}};
        const CorrSettings s = settings(n, n, CORR_CIRCULAR, e, AVG_NONE);
        const auto x = pair(size_t{n} * 10, 5, 0.05, false, 31);
        Corr* a = corr_create(&s, 48000.0, 2);
        a->skip_ahead = true;
        corr_feed(a, x.data(), size_t{n} * 10, 0, nullptr);
        Corr* b = corr_create(&s, 48000.0, 2);
        corr_feed(b, x.data() + 2 * size_t{n} * 9, n, size_t{n} * 9, nullptr);
        check("records skipped", static_cast<double>(a->skipped), 9.0, 0.0);
        check("records in the average", static_cast<double>(a->segments), 1.0, 0.0);
        const auto va = rows_of(a), vb = rows_of(b);
        double worst = 0.0;
        for (size_t i = 0; i < corr_lags(n, CORR_CIRCULAR); ++i) worst = std::fmax(worst, std::fabs(va[i] - vb[i]));
        check("largest difference from the last record alone", worst, 0.0, 0.0);
        corr_destroy(a);
        corr_destroy(b);
    }

    std::printf("12. the linear estimator's reach\n");
    {
        const uint32_t n = 1024;
        check("circular search limit at 1024 points: 0.7 N/4 (frames)", corr_search_lag(n, CORR_CIRCULAR), 179.2,
              1e-9);
        check("linear search limit at 1024 points: 0.7 (N - 1) (frames)", corr_search_lag(n, CORR_LINEAR), 716.1,
              1e-9);
        const std::vector<CorrEntry> e = {{0, 1, false, false}};
        const CorrSettings s = settings(n, n / 2, CORR_LINEAR, e);
        Corr* c = corr_create(&s, 48000.0, 2);
        const auto x = pair(size_t{n} * 400, 700, 0.0, false, 37);
        corr_feed(c, x.data(), x.size() / 2, 0, nullptr);
        const auto v = rows_of(c);
        const Peak p = peak_of(c, v, 0, corr_search_lag(n, CORR_LINEAR));
        check("white noise delayed by 700 frames: lag of the peak", p.lag, 700, 0.0);
        check("... its height", p.height, 1.0, 0.05);
        check("... beyond the circular estimator's lags, N/4 = 256 (1 = yes)", 700 > static_cast<int>(n / 4) ? 1 : 0,
              1.0, 0.0);
        corr_destroy(c);
    }

    std::printf("13. a DC offset: kept by default, each record's mean removed when asked\n");
    {
        // white noise of rms s = 0.1 on both inputs, input 1 offset by 0.05 and input 2 by 0.03
        const double s2 = 0.01, ma = 0.05, mb = 0.03;
        auto x = pair(size_t{nfft} * 40, 0, 0.0, false, 11);
        for (size_t i = 0; i < x.size() / 2; ++i) {
            x[2 * i] += static_cast<float>(ma);
            x[2 * i + 1] += static_cast<float>(mb);
        }
        const double auto_ref = ma * ma / (s2 + ma * ma);                             // 0.2
        const double pair_ref = ma * mb / std::sqrt((s2 + ma * ma) * (s2 + mb * mb));  // 0.1285
        for (CorrEstimator est : ests) {
            for (bool remove : {false, true}) {
                const std::vector<CorrEntry> e = {{0, 0, false, false}, {0, 1, false, false}};
                CorrSettings s = settings(nfft, nfft / 2, est, e);
                s.remove_mean = remove;
                Corr* c = corr_create(&s, 48000.0, 2);
                corr_feed(c, x.data(), x.size() / 2, 0, nullptr);
                const auto v = rows_of(c);
                const uint32_t lags = corr_lags(nfft, est), center = corr_center(nfft, est);
                const std::string what =
                    std::string(est_name(est)) + (remove ? ", each record's mean removed" : ", records as they are");
                for (int lag : {100, 700}) {
                    check(what + ": input 1's autocorrelation at lag " + std::to_string(lag), v[center + lag],
                          remove ? 0.0 : auto_ref, 0.01);
                    check(what + ": the pair at lag " + std::to_string(lag), v[lags + center + lag],
                          remove ? 0.0 : pair_ref, 0.01);
                }
                check(what + ": the autocorrelation at lag 0", v[center], 1.0, 1e-6);
                corr_destroy(c);
            }
        }
        const CorrSettings d = {};
        check("a setting made without the flag takes the records as they are (0 = yes)", d.remove_mean ? 1 : 0, 0, 0);
    }

    std::printf("%d checks, %d failed\n", g_checks, g_failures);
    return g_failures == 0 ? 0 : 1;
}
