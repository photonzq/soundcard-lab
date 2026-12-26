// Checks of the triggered averages (framework_plan.md, Section 52): the scope's average of triggered records
// (scope_average.h) and the spectrum's vector average (spectrum.h, WelchConfig.vector), first on their own with known
// signals, then through the live processor (live.h) on a synthetic stream written packet by packet, with the results
// read back as a client reads them. Each check prints its value, the reference, the error and the tolerance, as in
// core_checks.cpp. No audio device is needed; the random numbers have fixed seeds.
//
//  1. The interpolation: its gain within 0.003 dB of 1 up to 0.40 fs at every shift, and at least -0.39 dB at 0.45 fs.
//  2. A tone of 0.4 cycles per frame, its records triggered at random fractional times: the average keeps its
//     amplitude (interpolated), where whole-frame alignment would lose up to 0.9 dB at fs/4 and more here.
//  3. Noise of rms sigma on the records: the average's residual falls as sigma / sqrt(m).
//  4. Linear count, until stopped, exponential weights, hold.
//  5. The vector spectrum: a tone off the bin grid in frames started at random fractions of a frame after the trigger
//     keeps its level; the noise floor falls 10 log10 m dB below the power average's; without the rotation (shift 0)
//     the tone's level falls, which shows the rotation's sign is right.
//  6. Live: a 1 kHz tone with noise, the scope triggered on its rising crossings and averaging 16 records: the scope's
//     slot holds the average (RESF_AVERAGED, ScopeResultInfo), slot 9 the same at full rate, its noise down by about 4;
//     the triggered spectrum with the vector average lowers the floor against the power average. The triggered
//     spectrum is then published only when a trigger's segment entered the average or was left out: not again once
//     the average is complete or held, and at once for a clipped trigger (framework_plan.md, Section 134.4).
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <new>
#include <random>
#include <string>
#include <vector>

#include "ingest.h"
#include "live.h"
#include "scope_average.h"
#include "shm_layout.h"
#include "spectrum.h"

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
static double db(double x) { return 20.0 * std::log10(x); }
constexpr double kPi = 3.14159265358979323846;

// One channel's record for a trigger at fractional index t of the signal s(n) (frames from first_frame).
static std::vector<float> record_of(const ScopeAverage& a, const std::vector<double>& s, double t, uint32_t ch = 1) {
    const uint64_t first = scope_average_first_frame(&a, t), n = scope_average_record_frames(&a);
    std::vector<float> x(n * ch);
    for (uint64_t i = 0; i < n; ++i)
        for (uint32_t c = 0; c < ch; ++c) x[i * ch + c] = static_cast<float>(s[first + i]);
    return x;
}

static void check_interpolation() {
    std::printf("1. the interpolation's gain\n");
    double worst40 = 0.0, worst45 = 0.0;
    for (double mu = 0.0; mu < 1.0; mu += 0.05) {
        for (double f = 0.0; f <= 0.40 + 1e-12; f += 0.01) worst40 = std::max(worst40, std::fabs(db(scope_average_gain(f, mu))));
        worst45 = std::max(worst45, -db(scope_average_gain(0.45, mu)));
    }
    check("largest |gain| up to 0.40 fs over the shifts (dB)", worst40, 0.0, 0.003);
    check("largest loss at 0.45 fs over the shifts (dB, at most 0.39)", worst45 <= 0.39 ? 1.0 : 0.0, 1.0, 0.0);
}

static void check_scope_average() {
    std::printf("2. to 4. the scope's average\n");
    const uint64_t span = 400, pre = 100;
    ScopeAverage a;
    scope_average_init(&a, 1, 1000);
    std::mt19937_64 rng(5);
    std::uniform_real_distribution<double> u(0.0, 1.0);
    std::normal_distribution<double> g(0.0, 1.0);
    // 2: a tone of 0.4 cycles per frame, triggered at times where its phase is 0, the times at random fractions
    const double f = 0.4, amp = 0.5;
    std::vector<double> s(200000);
    scope_average_set(&a, SAVG_LINEAR, 0, span, pre);
    for (int k = 0; k < 64; ++k) {
        const double t = 500.0 + 2500.0 * k + u(rng);  // the trigger time; the tone below has phase 0 there
        for (uint64_t i = 0; i < span + 40; ++i) {
            const double n = std::floor(t - pre) - 15.0 + i;
            s[static_cast<size_t>(n)] = amp * std::cos(2.0 * kPi * f * (n - t));
        }
        const auto x = record_of(a, s, t);
        scope_average_add(&a, x.data(), t);
    }
    std::vector<float> out(span);
    scope_average_frames(&a, out.data());
    // sample i lies at t - pre + i: the average should be amp cos(2 pi f (i - pre))
    double worst = 0.0;
    for (uint64_t i = 0; i < span; ++i)
        worst = std::max(worst, std::fabs(out[i] - amp * std::cos(2.0 * kPi * f * (static_cast<double>(i) - pre))));
    check("tone at 0.4 fs, 64 records at random fractions: largest error over the record (FS)", worst, 0.0, 2e-4);
    check("  records in the average", static_cast<double>(a.records), 64, 0);
    // 3: noise only; the residual's rms after m records against sigma / sqrt(m)
    for (uint64_t m : {16, 256}) {
        scope_average_set(&a, SAVG_LINEAR, 0, span, pre);
        const double sigma = 0.1;
        for (uint64_t k = 0; k < m; ++k) {
            for (auto& v : s) v = 0.0;
            const double t = 1000.0 + u(rng);
            for (uint64_t i = 0; i < span + 40; ++i) s[static_cast<size_t>(std::floor(t - pre) - 15.0 + i)] = sigma * g(rng);
            const auto x = record_of(a, s, t);
            scope_average_add(&a, x.data(), t);
        }
        scope_average_frames(&a, out.data());
        double ss = 0.0;
        for (float v : out) ss += static_cast<double>(v) * v;
        const double rms = std::sqrt(ss / span), want = 0.1 / std::sqrt(static_cast<double>(m));
        // the interpolation passes white noise at a power gain sum(h^2) of 0.94 to 1 over the shifts (0.97 on average,
        // an rms factor of 0.985); 15 % for the estimate's scatter
        check("noise, " + std::to_string(m) + " records: residual rms over sigma / sqrt(m)", rms / want, 0.985, 0.15);
    }
    // 4: counts and weights, on constant records
    auto constant = [&](double c) {
        std::vector<float> x(scope_average_record_frames(&a), static_cast<float>(c));
        return x;
    };
    scope_average_set(&a, SAVG_LINEAR, 10, span, pre);
    int added = 0;
    for (int k = 0; k < 15; ++k) added += scope_average_add(&a, constant(1.0).data(), 1000.0) ? 1 : 0;
    check("linear count 10: records taken of 15", added, 10, 0);
    check("  complete", scope_average_complete(&a) ? 1.0 : 0.0, 1.0, 0.0);
    scope_average_set(&a, SAVG_EXPONENTIAL, 4, span, pre);
    for (int k = 0; k < 4; ++k) scope_average_add(&a, constant(1.0).data(), 1000.0);
    scope_average_add(&a, constant(5.0).data(), 1000.0);  // weight 1/4 once past the count: 1 + (5 - 1) / 4 = 2
    scope_average_frames(&a, out.data());
    check("exponential, time constant 4: the mean of 4, then weight 1/4", out[200], 2.0, 1e-6);
    a.held = true;
    check("held: a record is not taken (0 = not taken)", scope_average_add(&a, constant(9.0).data(), 1000.0) ? 1 : 0, 0, 0);
    scope_average_free(&a);
}

// Welch with the vector average, fed triggered frames whose start lies `shift` frames after the trigger.
static double vector_peak(bool use_shift, double* floor_db, double noise, bool vector, uint64_t frames) {
    const uint32_t nfft = 4096;
    WelchConfig c = {};
    c.nfft = nfft;
    c.hop = nfft;
    c.channels = 1;
    c.window = WIN_BLACKMAN_HARRIS_7;
    c.sample_rate = 48000.0;
    c.detrend_mean = true;
    c.average = AVG_LINEAR;
    c.vector = vector;
    Welch w;
    welch_init(&w, &c);
    std::mt19937_64 rng(9);
    std::uniform_real_distribution<double> u(0.0, 1.0);
    std::normal_distribution<double> g(0.0, noise > 0.0 ? noise : 1.0);
    const double f = 0.3123;  // cycles per frame, off the bin grid
    std::vector<float> x(nfft);
    for (uint64_t k = 0; k < frames; ++k) {
        const double d = u(rng);  // the frame starts d frames after the trigger, where the tone has phase 0
        for (uint32_t n = 0; n < nfft; ++n)
            x[n] = static_cast<float>(0.25 * std::cos(2.0 * kPi * f * (n + d)) + (noise > 0.0 ? g(rng) : 0.0));
        welch_break(&w);
        welch_set_shift(&w, use_shift ? d : 0.0);
        welch_feed(&w, x.data(), nfft, k * 100000);
    }
    std::vector<double> p(nfft / 2 + 1);
    welch_power(&w, 0, p.data());
    double peak = 0.0;
    for (double v : p) peak = std::max(peak, v);
    // the floor: the mean of the bins far from the tone (not the median: |mean X|^2 is exponentially distributed, its
    // median ln 2 = 1.59 dB under its mean, while the power average of many frames has its median near its mean)
    double sum = 0.0;
    uint32_t nb = 0;
    for (uint32_t k = 50; k < nfft / 2; ++k)
        if (std::fabs(k - f * nfft) > 40) { sum += p[k]; ++nb; }
    if (floor_db) *floor_db = 10.0 * std::log10(sum / nb);
    welch_free(&w);
    return 10.0 * std::log10(2.0 * peak);
}

static void check_vector_spectrum() {
    std::printf("5. the vector spectrum\n");
    const double one = vector_peak(true, nullptr, 0.0, true, 1);
    const double many = vector_peak(true, nullptr, 0.0, true, 64);
    const double unrotated = vector_peak(false, nullptr, 0.0, true, 64);
    check("tone's level, 64 frames at random fractions, rotated, against one frame (dB)", many - one, 0.0, 0.01);
    check("without the rotation the tone falls (1 = more than 1 dB lower)", one - unrotated > 1.0 ? 1.0 : 0.0, 1.0, 0.0);
    std::printf("  (without the rotation: %.2f dB below one frame)\n", one - unrotated);
    double fv = 0.0, fp = 0.0;
    vector_peak(true, &fv, 0.01, true, 64);
    vector_peak(true, &fp, 0.01, false, 64);
    check("noise floor, vector against power average, 64 frames (dB, -10 log10 64 = -18.06)", fv - fp, -18.06, 0.5);
}

// ---- 6. live ----------------------------------------------------------------------------------------------------------

struct Block {
    void* p;
    uint64_t bytes;
};
static Block block_alloc(uint64_t bytes) {
    Block b = {::operator new(static_cast<size_t>(bytes), std::align_val_t(4096)), bytes};
    std::memset(b.p, 0, static_cast<size_t>(bytes));
    return b;
}

// the live tone: bin 85 of a 4096-point FFT at 48 kHz exactly, so that the window reads its level without scalloping
constexpr double kTone = 48000.0 * 85 / 4096;

static void check_live() {
    std::printf("6. live: the scope's average and the vector spectrum through the results mapping\n");
    const uint32_t ch = 2, fs = 48000, cap = 1 << 18, pkt = 480;
    StreamLayout lay = stream_layout(cap, ch, 4096);
    Block sm = block_alloc(lay.total_bytes);
    StreamViews v;
    stream_init(sm.p, sm.bytes, 1, fs, ch, cap, pkt, 4096, &v);
    Ingest in;
    ingest_init(&in, &v.ring, &v.blocks, nullptr, FMT_F32, ch, fs, pkt, 48000);
    ResultSlotRequest req[kLiveSlots];
    live_slot_requests(0, ch, 1000, 8192, req, fs);
    const uint64_t bytes = results_layout_bytes(req, kLiveSlots);
    Block mem = block_alloc(bytes);
    check("results mapping of ten slots laid out", results_init(mem.p, bytes, req, kLiveSlots, 1), 1, 0);
    Live L;
    check("live processor set up", live_init(&L, &v, mem.p, 0, 1, fs, 8192), 1, 0);
    check("the average's slot attached", live_savg_init(&L, kScopeAvgSlot), 1, 0);
    reader_start_at(&L.reader, 0);
    LiveScopeSettings ss;
    std::memset(&ss, 0, sizeof(ss));
    ss.scope.trigger.type = TRIG_EDGE;
    ss.scope.trigger.slope = SLOPE_RISING;
    ss.scope.trigger.level = 0.0;
    ss.scope.trigger.hysteresis = 0.1;
    ss.scope.mode = TRIG_NORMAL;
    ss.scope.span = 480;
    ss.scope.pre_frames = 120;
    ss.scope.auto_timeout = 4800;
    ss.max_points = 1000;
    live_set_scope(&L, &ss);
    check("average: linear, 16 records", live_scope_average(&L, SAVG_LINEAR, 16), 1, 0);
    WelchConfig wc = {};
    wc.nfft = 4096;
    wc.hop = 4096;
    wc.window = WIN_BLACKMAN_HARRIS_7;
    wc.detrend_mean = true;
    wc.average = AVG_LINEAR;
    wc.average_count = 16;
    wc.vector = true;
    check("spectrum: triggered, vector average of 16", live_set_spectrum(&L, &wc, SCALE_POWER_DBFS, 0, true), 1, 0);
    // channel 0: a tone of 0.5 FS at bin 85 (996.1 Hz) with noise 0.02 rms; channel 1: the same tone with noise 0.2 rms
    std::mt19937_64 rng(21);
    std::normal_distribution<double> g(0.0, 1.0);
    std::vector<float> buf(pkt * ch);
    uint64_t pos = 0;
    for (int p = 0; p < 2000; ++p) {  // 20 s; the poll after each packet, as the engine's thread polls
        for (uint32_t i = 0; i < pkt; ++i) {
            const double s = 0.5 * std::sin(2.0 * kPi * kTone * static_cast<double>(pos + i) / fs);
            buf[i * ch] = static_cast<float>(s + 0.02 * g(rng));
            buf[i * ch + 1] = static_cast<float>(s + 0.2 * g(rng));
        }
        ingest_packet(&in, buf.data(), pkt, pos, 0, 0);
        pos += pkt;
        live_poll(&L);
    }
    std::vector<float> vals(2 * 48000);
    ResultBuffer hdr;
    results_read(mem.p, 0, &hdr, vals.data(), vals.size());
    ScopeResultInfo info;
    std::memcpy(&info, reinterpret_cast<const uint8_t*>(&hdr) + 152, sizeof(info));
    check("scope slot: the average (RESF_AVERAGED)", (hdr.flags & RESF_AVERAGED) ? 1.0 : 0.0, 1.0, 0.0);
    check("  records in it", static_cast<double>(info.records), 16, 0);
    check("  complete", info.complete, 1, 0);
    check("  x0 = -pre / fs (s)", hdr.x0, -120.0 / fs, 1e-12);
    // the average reaches kScopeMargin frames beyond each end of the span, sent with it (RESF_MARGIN; plan Section
    // 155.11): value m + i is the span's frame i
    check("  sent with frames beyond each end (RESF_MARGIN; 1 = yes)", (hdr.flags & RESF_MARGIN) ? 1.0 : 0.0, 1.0, 0.0);
    check("  points per channel, the span's 480 and kScopeMargin at each end", hdr.points, 480 + 2 * kScopeMargin, 0);
    check("  trace_frames, the span", static_cast<double>(hdr.trace_frames), 480, 0);
    const uint32_t P = hdr.points, m = kScopeMargin;
    // channel 1's residual against the tone: noise 0.2 / sqrt(16) = 0.05, times the interpolation's rms factor 0.985,
    // over the span and its margins
    double ss2 = 0.0;
    for (uint32_t i = 0; i < P; ++i) {
        const double want =
            0.5 * std::sin(2.0 * kPi * kTone * (static_cast<double>(i) - 120.0 - static_cast<double>(m)) / fs);
        const double e = vals[P + i] - want;
        ss2 += e * e;
    }
    check("  channel 1's residual rms (FS, 0.2 / sqrt 16 = 0.05 times 0.985)", std::sqrt(ss2 / P), 0.04925, 0.008);
    std::vector<float> full(2 * 48000);
    ResultBuffer fh;
    results_read(mem.p, kScopeAvgSlot, &fh, full.data(), full.size());
    check("slot 9: kind", fh.kind, RES_SCOPE_AVG, 0);
    check("  frames per channel, the span alone", fh.points, 480, 0);
    check("  x0, the span's (s)", fh.x0, -120.0 / fs, 1e-12);
    double diff = 0.0;
    for (uint32_t c = 0; c < 2; ++c)
        for (uint32_t i = 0; i < 480; ++i)
            diff = std::max(diff, static_cast<double>(std::fabs(full[c * 480 + i] - vals[c * P + m + i])));
    check("  equal to the scope slot's span (not reduced at 480 frames)", diff, 0.0, 0.0);
    results_read(mem.p, 1, &hdr, vals.data(), vals.size());
    check("spectrum: 16 triggered frames in the vector average", static_cast<double>(hdr.segments), 16, 0);
    const double tone = vals[85];
    check("spectrum: the tone at bin 85 (dBFS, 20 log10 0.5 = -6.02)", tone, -6.02, 0.1);
    // The triggered spectrum is published only when a trigger's segment entered the average or was left out for a
    // clipped sample (framework_plan.md, Section 134.4): a complete average and a held one are not published again
    // at the triggers that follow, and a clipped trigger is, so that the left-out count goes up at once.
    auto feed = [&](int packets, double amp, double n1) {  // n1: channel 1's noise rms
        for (int p = 0; p < packets; ++p) {
            for (uint32_t i = 0; i < pkt; ++i) {
                const double s = amp * std::sin(2.0 * kPi * kTone * static_cast<double>(pos + i) / fs);
                buf[i * ch] = static_cast<float>(s + 0.02 * g(rng));
                buf[i * ch + 1] = static_cast<float>(s + n1 * g(rng));
            }
            ingest_packet(&in, buf.data(), pkt, pos, 0, 0);
            pos += pkt;
            live_poll(&L);
        }
    };
    auto number = [&]() { return results_read(mem.p, 1, &hdr, vals.data(), vals.size()); };
    const uint64_t n_complete = number();
    feed(100, 0.5, 0.2);  // 1 s: about eleven more triggered segments' time
    check("triggered spectrum, complete: results published at the triggers of 1 s more",
          static_cast<double>(number() - n_complete), 0, 0);
    live_spectrum_clear(&L);
    feed(40, 0.5, 0.2);  // 0.4 s: a few segments of a new average
    const uint64_t n_running = number();
    const uint64_t seg_running = hdr.segments;
    check("  a new average after Clear: published, not yet complete (segments 1 to 15)",
          n_running > n_complete && seg_running >= 1 && seg_running < 16 ? 1 : 0, 1, 0);
    live_spectrum_hold(&L, true);
    const uint64_t n_held = number();
    check("  Hold: published once more, flagged held (1 = yes)",
          n_held == n_running + 1 && (hdr.flags & RESF_HELD) != 0 ? 1 : 0, 1, 0);
    feed(100, 0.5, 0.2);
    check("  held: results published at the triggers of 1 s more", static_cast<double>(number() - n_held), 0, 0);
    live_spectrum_hold(&L, false);
    WelchConfig rj = wc;
    rj.reject_overload = true;
    check("  with overload rejection", live_set_spectrum(&L, &rj, SCALE_POWER_DBFS, 0, true), 1, 0);
    feed(40, 0.5, 0.02);  // far from 0.999 FS on both channels
    const uint64_t n_clean = number();
    const uint64_t seg_clean = hdr.segments;
    feed(40, 1.2, 0.02);  // every trigger's segment holds samples beyond 0.999 FS
    const uint64_t n_clipped = number();
    SpectrumResultInfo si;
    std::memcpy(&si, reinterpret_cast<const uint8_t*>(&hdr) + 152, sizeof(si));
    check("  clipped triggers: published, their segments left out and none added (1 = yes)",
          seg_clean >= 1 && n_clipped > n_clean && si.rejected_segments > 0 && hdr.segments == seg_clean ? 1 : 0, 1,
          0);
    live_free(&L);
}

int main() {
    std::setvbuf(stdout, nullptr, _IONBF, 0);
    check_interpolation();
    check_scope_average();
    check_vector_spectrum();
    check_live();
    std::printf("%d checks, %d failed\n", g_checks, g_failures);
    return g_failures == 0 ? 0 : 1;
}
