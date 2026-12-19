// Plain check runner for the zoom spectrum (zoom.h; framework_plan.md, Section 99.4's checks, at 160 dB as decided in
// Section 99.9). Each check prints its value, its reference or limit, the error and the tolerance; the program returns
// 1 if any check fails.
//
//   1. Each stage's response from the coefficients as the engine holds them (zoom_coeffs.h), on 2^14 frequencies of its
//      pass band and of its stop band: the passband deviation, and a rejection of at least 160 dB (Table 225).
//   2. The chain's response, the product of its stages' responses at the input rate (an output of a cascade of
//      decimating stages is the output of one filter, prod_j H_j(z^(2^j)), taken every 2^m frames): within 0.001 dB
//      over the span S = 25/32 f_out, and at least 160 dB down at every frequency up to fs/2 that folds into the span,
//      for m = 1 to 12 every fold, for m = 16 and 20 the first 4096 folds and every 64th after them.
//   3. The chain as it runs against that response: complex tones inside the span and one that folds into it, fed in
//      uneven pieces, read back from its outputs after it has settled.
//   4. The delay tau of Eq. (375) from an impulse: the outputs peak tau frames after it, symmetric about the peak.
//   5. The multiplies per input sample of Eq. (374) and the delay at m = 10 against Section 99.8 (8.21 and 29.1 output
//      periods), from the stages the chain was built with.
//   6. The whole zoom (the lock-in's tap, the chain, the ring and the worker thread) on a tone 7 lines above the centre
//      and one that folds onto line -20: the tone's level in its line, the alias rejected, the floor, the rows; the
//      average's count and Clear, Stop and Continue; a phase offset set live mid-record (the record goes on without a
//      step); a new reference (the zoom starts again); a missing reference, a demodulator switched off and a band out
//      of the input's band (their states); the band rule; and the result that the zoom is off.
//   7. The record in progress and the centre line (Section 99.14), with a carrier at the centre frequency: its level in
//      the centre line, in the average and in the record in progress; then the input stopped for 0.6 s, results going on
//      at 30 a second while the record in progress is not transformed again and stays as it was; then one more output,
//      which transforms it once.
//
// With --dump DIR it also writes the chain's input and every stage's outputs at m = 10 (zoom_chain.json and
// zoom_chain.f64 in DIR) for zoom_reference_check.py, which compares them with scipy.signal.upfirdn stage by stage.
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <limits>
#include <new>
#include <string>
#include <thread>
#include <utility>
#include <vector>

#include "live.h"
#include "lockin.h"
#include "nco.h"
#include "results_layout.h"
#include "zoom.h"
#include "zoom_coeffs.h"

static int g_failures = 0;
static const double kPi = 3.14159265358979323846;

static void check(const char* name, double value, double reference, double tolerance) {
    const double error = std::fabs(value - reference);
    const bool ok = error <= tolerance;
    if (!ok) ++g_failures;
    std::printf("  %s %s: value %.9g, reference %.9g, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL", name, value,
                reference, error, tolerance);
}
// value at least `limit`, or at most it (at_most)
static void check_bound(const char* name, double value, double limit, bool at_most) {
    const bool ok = at_most ? value <= limit : value >= limit;
    if (!ok) ++g_failures;
    std::printf("  %s %s: value %.9g, %s %.9g\n", ok ? "ok  " : "FAIL", name, value, at_most ? "at most" : "at least",
                limit);
}

// ---- the stages' and the chain's responses ----------------------------------------------------------------------------

// The amplitude of design d at nu cycles per input sample: A(nu) = 1/2 + 2 sum_t c[t] cos(2 pi nu (2K - 1 - 2t)), the
// response about its centre (its phase is linear); |H| = |A|.
static double stage_amplitude(uint32_t d, double nu) {
    const uint32_t K = kZoomPairs[d];
    const double* c = kZoomTaps[d];
    double a = 0.5;
    for (uint32_t t = 0; t < K; ++t) a += 2.0 * c[t] * std::cos(2.0 * kPi * nu * (2.0 * K - 1.0 - 2.0 * t));
    return a;
}

// |H_eq(f)| of a chain of m stages at f Hz for the input rate fs: the product of stage j's amplitude at f 2^j / fs.
static double chain_gain(uint32_t m, double fs, double f) {
    double g = 1.0;
    for (uint32_t j = 0; j < m; ++j) g *= stage_amplitude(zoom_stage_design(m, j), f * std::ldexp(1.0, j) / fs);
    return std::fabs(g);
}

static void stages_check() {
    std::printf("1. the stages from the coefficients as the engine holds them (Table 225, 160 dB)\n");
    const uint32_t lengths[8] = {95, 31, 19, 15, 11, 11, 7, 7};
    for (uint32_t d = 0; d < kZoomDesigns; ++d) {
        const double fp = (25.0 / 64.0) / std::ldexp(1.0, d + 1);  // the pass edge over the stage's input rate
        double dev = 0.0, worst = 0.0;
        const int n = 1 << 14;
        for (int i = 0; i <= n; ++i) {
            const double a = std::fabs(stage_amplitude(d, fp * i / n));
            dev = std::fmax(dev, std::fabs(20.0 * std::log10(a)));
            worst = std::fmax(worst, std::fabs(stage_amplitude(d, 0.5 - fp + fp * i / n)));
        }
        char name[160];
        std::snprintf(name, sizeof(name), "stage d = %u: length 4K - 1", d);
        check(name, 4.0 * kZoomPairs[d] - 1.0, lengths[d], 0.0);
        std::snprintf(name, sizeof(name), "stage d = %u: passband deviation (dB)", d);
        check_bound(name, dev, 1e-6, true);
        std::snprintf(name, sizeof(name), "stage d = %u: rejection over its stop band (dB)", d);
        check_bound(name, -20.0 * std::log10(worst), 160.0, false);
    }
}

static void chain_response_check() {
    std::printf("2. the chain's response: flat over the span, at least 160 dB down wherever it folds into the span\n");
    const double fs = 48000.0;
    const uint32_t ms[] = {1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20};
    for (uint32_t m : ms) {
        const double fout = fs / std::ldexp(1.0, m), half = 0.5 * 25.0 / 32.0 * fout;
        double flat = 0.0;
        for (int i = -64; i <= 64; ++i) flat = std::fmax(flat, std::fabs(20.0 * std::log10(chain_gain(m, fs, half * i / 64))));
        double worst = 0.0;
        const uint64_t folds = static_cast<uint64_t>(std::floor((0.5 * fs + half) / fout));
        uint64_t tested = 0;
        for (uint64_t a = 1; a <= folds; ++a) {
            if (m >= 16 && a > 4096 && a % 64 != 0) continue;
            for (int i = -16; i <= 16; ++i) {
                const double f = a * fout + half * i / 16.0;
                if (f > 0.5 * fs) continue;
                worst = std::fmax(worst, chain_gain(m, fs, f));
            }
            ++tested;
        }
        char name[200];
        std::snprintf(name, sizeof(name), "m = %u: largest deviation over the span (dB)", m);
        check_bound(name, flat, 1e-3, true);
        std::snprintf(name, sizeof(name), "m = %u: rejection of what folds into the span, %llu folds (dB)", m,
                      static_cast<unsigned long long>(tested));
        check_bound(name, worst > 0.0 ? -20.0 * std::log10(worst) : 999.0, 160.0, false);
    }
}

// ---- the chain as it runs ---------------------------------------------------------------------------------------------

// Feed a chain the complex tone exp(i 2 pi f n / fs) for n = first .. first + frames - 1 in uneven pieces; returns the
// outputs' rms amplitude after 2 tau frames of settling, and the largest change of the outputs' magnitude (a single
// tone through a linear chain gives a single tone: constant magnitude).
static double chain_tone(uint32_t m, double fs, double f, uint64_t first, uint64_t frames, double* spread) {
    ZoomChain c;
    if (!zoom_chain_init(&c, m, kZoomChunk)) return -1.0;
    std::vector<double> z(2 * kZoomChunk);
    const uint32_t sizes[] = {4096, 1000, 3, 4093, 517, 1};
    double sum = 0.0, lo = 1e300, hi = 0.0;
    uint64_t count = 0, n = first, step = 0;
    while (n < first + frames) {
        const uint32_t len = static_cast<uint32_t>(std::min<uint64_t>(sizes[step++ % 6], first + frames - n));
        for (uint32_t i = 0; i < len; ++i) {
            const double ph = 2.0 * kPi * std::fmod(f * static_cast<double>(n + i) / fs, 1.0);
            z[2 * i] = std::cos(ph);
            z[2 * i + 1] = std::sin(ph);
        }
        uint64_t idx0 = 0;
        const uint32_t q = zoom_chain_feed(&c, z.data(), n, len, &idx0);
        for (uint32_t i = 0; i < q; ++i) {
            const uint64_t idx = idx0 + (static_cast<uint64_t>(i) << m);
            if (idx < first + 2 * c.tau) continue;
            const double mag = std::hypot(c.out[2 * i], c.out[2 * i + 1]);
            sum += mag * mag;
            lo = std::fmin(lo, mag);
            hi = std::fmax(hi, mag);
            ++count;
        }
        n += len;
    }
    zoom_chain_free(&c);
    if (spread) *spread = count ? hi - lo : 0.0;
    return count ? std::sqrt(sum / count) : -1.0;
}

static void chain_run_check() {
    std::printf("3. the chain as it runs, against its response (m = 6 at 48 kHz, from capture index 1, in uneven pieces)\n");
    const double fs = 48000.0;
    const uint32_t m = 6;
    const double fout = fs / 64.0, half = 0.5 * 25.0 / 32.0 * fout;
    for (double g : {0.0, 0.37 * half, -0.81 * half, half}) {
        double spread = 0.0;
        const double a = chain_tone(m, fs, g, 1, 200000, &spread);
        char name[160];
        std::snprintf(name, sizeof(name), "tone at %+.3f Hz in the span: gain as run against the response (dB)", g);
        check(name, 20.0 * std::log10(a), 20.0 * std::log10(chain_gain(m, fs, g)), 1e-9);
        std::snprintf(name, sizeof(name), "tone at %+.3f Hz: its outputs' magnitude constant (spread)", g);
        check_bound(name, spread, 1e-12, true);
    }
    // a tone that folds onto 0.3 S/2 of the span from the third fold: rejected as the response says
    const double f = 3.0 * fout + 0.3 * half;
    double spread = 0.0;
    const double a = chain_tone(m, fs, f, 0, 400000, &spread);
    check("tone folding into the span: rejection as run (dB)", -20.0 * std::log10(a),
          -20.0 * std::log10(chain_gain(m, fs, f)), 0.05);
    check_bound("tone folding into the span: rejection as run (dB, at least)", -20.0 * std::log10(a), 160.0, false);
}

static void delay_check() {
    std::printf("4. the delay tau from an impulse (m = 6)\n");
    const uint32_t m = 6;
    ZoomChain c;
    if (!zoom_chain_init(&c, m, kZoomChunk)) {
        check("chain made", 0, 1, 0);
        return;
    }
    const uint64_t step = uint64_t{1} << m;
    const uint64_t peak_at = 400 * step;            // a multiple of 2^m: an output falls there
    const uint64_t c0 = peak_at - c.tau;            // the impulse
    const uint64_t total = peak_at + 4 * c.tau + 10 * step;
    std::vector<double> z(2 * kZoomChunk);
    std::vector<std::pair<uint64_t, double>> outs;
    for (uint64_t n = 0; n < total;) {
        const uint32_t len = static_cast<uint32_t>(std::min<uint64_t>(kZoomChunk, total - n));
        std::fill(z.begin(), z.end(), 0.0);
        if (c0 >= n && c0 < n + len) z[2 * (c0 - n)] = 1.0;
        uint64_t idx0 = 0;
        const uint32_t q = zoom_chain_feed(&c, z.data(), n, len, &idx0);
        for (uint32_t i = 0; i < q; ++i) outs.push_back({idx0 + i * step, c.out[2 * i]});
        n += len;
    }
    uint64_t best = 0;
    double bv = -1e300;
    for (auto& o : outs)
        if (o.second > bv) {
            bv = o.second;
            best = o.first;
        }
    check("the largest output lies tau frames after the impulse (frames from it)", static_cast<double>(best - c0),
          static_cast<double>(c.tau), 0.0);
    double asym = 0.0;
    for (auto& o : outs) {
        if (o.first <= best) continue;
        const uint64_t mirror = 2 * best - o.first;
        for (auto& p : outs)
            if (p.first == mirror) asym = std::fmax(asym, std::fabs(o.second - p.second));
    }
    check_bound("the outputs symmetric about it (largest difference)", asym, 1e-15, true);
    zoom_chain_free(&c);
}

static void cost_check() {
    std::printf("5. the chain's cost (Eq. 374) and delay (Eq. 375) at m = 10, against Section 99.8\n");
    ZoomChain c;
    if (!zoom_chain_init(&c, 10, kZoomChunk)) {
        check("chain made", 0, 1, 0);
        return;
    }
    double M = 2.0;
    for (uint32_t j = 0; j < 10; ++j) M += 2.0 * (c.st[j].K + 1.0) / std::ldexp(1.0, j + 1);
    check("multiplies per input sample and channel, the product included", M, 8.21, 0.005);
    check("delay tau in output periods", c.tau / 1024.0, 29.1, 0.05);
    zoom_chain_free(&c);
}

// ---- the dump for the Python reference ----------------------------------------------------------------------------------

struct Dump {
    std::vector<std::vector<double>> stage;  // each stage's outputs (re, im)
    std::vector<uint64_t> first;             // the first output's index in its stage's output rate
};
static void observe(void* ctx, uint32_t j, const double* out, uint32_t n, uint64_t p0) {
    Dump* d = static_cast<Dump*>(ctx);
    if (d->stage[j].empty()) d->first[j] = p0;
    d->stage[j].insert(d->stage[j].end(), out, out + 2 * static_cast<size_t>(n));
}

static bool write_dump(const char* dir) {
    std::printf("dump for zoom_reference_check.py: m = 10, 2^18 complex inputs from capture index 0, uneven pieces\n");
    const uint32_t m = 10;
    const uint64_t frames = uint64_t{1} << 18;
    ZoomChain c;
    if (!zoom_chain_init(&c, m, kZoomChunk)) return false;
    Dump d;
    d.stage.resize(m);
    d.first.assign(m, 0);
    c.observe = observe;
    c.observe_ctx = &d;
    std::vector<double> in(2 * frames);
    uint64_t s = 0x2545F4914F6CDD1Dull;
    for (uint64_t i = 0; i < 2 * frames; ++i) {  // uniform in (-1, 1), with a tone, from a fixed seed
        s ^= s << 13;
        s ^= s >> 7;
        s ^= s << 17;
        in[i] = (static_cast<double>(s >> 11) / 9007199254740992.0 - 0.5) * 2.0 * 0.1 +
                (i % 2 ? std::sin(2.0 * kPi * 0.001 * (i / 2)) : std::cos(2.0 * kPi * 0.001 * (i / 2)));
    }
    const uint32_t sizes[] = {4096, 1000, 3, 4093, 517, 1, 2048};
    for (uint64_t n = 0, k = 0; n < frames; ++k) {
        const uint32_t len = static_cast<uint32_t>(std::min<uint64_t>(sizes[k % 7], frames - n));
        uint64_t idx0 = 0;
        zoom_chain_feed(&c, in.data() + 2 * n, n, len, &idx0);
        n += len;
    }
    const std::string base(dir);
    FILE* f = std::fopen((base + "/zoom_chain.f64").c_str(), "wb");
    if (!f) return false;
    std::fwrite(in.data(), sizeof(double), in.size(), f);
    for (uint32_t j = 0; j < m; ++j) std::fwrite(d.stage[j].data(), sizeof(double), d.stage[j].size(), f);
    std::fclose(f);
    FILE* j = std::fopen((base + "/zoom_chain.json").c_str(), "w");
    if (!j) return false;
    std::fprintf(j, "{\"m\": %u, \"frames\": %llu, \"designs\": [", m, static_cast<unsigned long long>(frames));
    for (uint32_t q = 0; q < m; ++q) std::fprintf(j, "%s%u", q ? ", " : "", zoom_stage_design(m, q));
    std::fprintf(j, "], \"outputs\": [");
    for (uint32_t q = 0; q < m; ++q)
        std::fprintf(j, "%s%llu", q ? ", " : "", static_cast<unsigned long long>(d.stage[q].size() / 2));
    std::fprintf(j, "], \"first\": [");
    for (uint32_t q = 0; q < m; ++q) std::fprintf(j, "%s%llu", q ? ", " : "", static_cast<unsigned long long>(d.first[q]));
    std::fprintf(j, "], \"tau\": %llu}\n", static_cast<unsigned long long>(c.tau));
    std::fclose(j);
    zoom_chain_free(&c);
    std::printf("  written: %s/zoom_chain.json and zoom_chain.f64\n", dir);
    return true;
}

// ---- the whole zoom -----------------------------------------------------------------------------------------------------

struct Mem {
    void* p;
    uint64_t bytes;
};
static Mem mem_alloc(uint64_t bytes) {
    Mem b = {::operator new(static_cast<size_t>(bytes), std::align_val_t(4096)), bytes};
    std::memset(b.p, 0, static_cast<size_t>(bytes));
    return b;
}

struct Rig {
    double fs = 48000.0;
    LockinBank bank;
    Mem res;
    Zoom* z = nullptr;
    std::vector<LockinOutput> out;
    std::vector<float> frames;
    uint64_t next = 0;
    double f1 = 0, f2 = 0, a1 = 0, a2 = 0;
};

// Feed `count` frames of a1 sin(2 pi f1 t) + a2 sin(2 pi f2 t) on input 1 (input 2 silent) through the bank and the
// zoom, kZoomChunk frames at a time, as the live processor does.
static void rig_feed(Rig* r, uint64_t count) {
    for (uint64_t done = 0; done < count;) {
        const uint32_t n = static_cast<uint32_t>(std::min<uint64_t>(kZoomChunk, count - done));
        for (uint32_t i = 0; i < n; ++i) {
            const double t = static_cast<double>(r->next + i) / r->fs;
            r->frames[2 * i] = static_cast<float>(r->a1 * std::sin(2.0 * kPi * std::fmod(r->f1 * t, 1.0)) +
                                                  r->a2 * std::sin(2.0 * kPi * std::fmod(r->f2 * t, 1.0)));
            r->frames[2 * i + 1] = 0.0f;
        }
        lockin_feed(&r->bank, r->frames.data(), r->next, n, r->out.data(), static_cast<uint32_t>(r->out.size()));
        if (r->z) zoom_feed(r->z, &r->bank);
        r->next += n;
        done += n;
    }
}

struct Read {
    ResultBuffer h;
    ZoomResultInfo info;
    std::vector<float> v;
    uint64_t number = 0;
};
static bool rig_read(Rig* r, Read* out) {
    out->v.assign(kZoomValues, 0.0f);
    const uint64_t n = results_read(r->res.p, kZoomSlot, &out->h, out->v.data(), kZoomValues);
    if (!n) return false;
    std::memcpy(&out->info, reinterpret_cast<const uint8_t*>(&out->h) + 152, sizeof(ZoomResultInfo));
    out->number = n;
    return true;
}
// The newest row's last record in a result, or -1 without rows.
static int64_t newest_row(const Read& x) {
    if (x.info.rows == 0) return -1;
    const uint32_t L = x.info.lines, rows = x.info.rows;
    const uint32_t* q = reinterpret_cast<const uint32_t*>(x.v.data() + 2 * static_cast<size_t>(L) + static_cast<size_t>(rows) * L);
    return static_cast<int64_t>(q[2 * (rows - 1)]) | (static_cast<int64_t>(q[2 * (rows - 1) + 1]) << 32);
}

// Wait (at most `seconds`) for a result that satisfies `ok`.
template <typename F>
static bool rig_wait(Rig* r, Read* out, double seconds, F ok) {
    const auto until = std::chrono::steady_clock::now() + std::chrono::duration<double>(seconds);
    while (std::chrono::steady_clock::now() < until) {
        if (rig_read(r, out) && ok(*out)) return true;
        std::this_thread::sleep_for(std::chrono::milliseconds(10));
    }
    return false;
}

// Feed `records` records' worth of frames one record at a time, each time waiting (up to 2 s) until the worker has
// taken every record completed so far, as a capture in real time lets it: the ring holds 4 records at this span.
static void rig_feed_paced(Rig* r, uint64_t records, uint64_t record_frames, uint32_t N) {
    Read x;
    for (uint64_t i = 0; i < records; ++i) {
        rig_feed(r, record_frames);
        const int64_t want = static_cast<int64_t>(r->z->written.load() / N) - 1;  // the newest completed record
        rig_wait(r, &x, 2.0, [want](const Read& y) { return newest_row(y) >= want; });
    }
}

static void zoom_whole_check() {
    std::printf("6. the whole zoom: demodulator 1 on a 1000 Hz oscillator, m = 6 (f_out 750 Hz), N = 128 (101 lines "
                "5.859 Hz apart), HFT144D\n");
    Rig r;
    lockin_init(&r.bank, r.fs, 2);
    DemodConfig c = {};
    c.input = LI_SINGLE;
    c.a = 0;
    c.ref = REF_OSCILLATOR;
    c.freq = 1000.0;
    c.harmonic = 1;
    c.poles = 1;
    c.tau = 0.01;
    c.stats_window = 1.0;
    c.ratio_to = -1;
    check("demodulator set (1 = yes)", lockin_set_demod(&r.bank, 0, &c, nullptr, nullptr), 1, 0);
    ResultSlotRequest req[kLiveSlots];
    live_slot_requests(0, 2, 1024, 1024, req);
    r.res = mem_alloc(results_layout_bytes(req, kLiveSlots));
    check("results mapping laid out (1 = yes)", results_init(r.res.p, r.res.bytes, req, kLiveSlots, 1), 1, 0);
    r.out.resize(kZoomChunk + 16);
    r.frames.resize(2 * static_cast<size_t>(kZoomChunk));
    const uint32_t m = 6, N = 128, L = zoom_lines(N), half = (L - 1) / 2;
    const double fout = r.fs / 64.0, df = fout / N;
    ZoomSettings s = {0, m, N, WIN_HFT144D, 0, 30.0, 7.0};
    char why[200] = "";
    check("setting accepted (1 = yes)", zoom_settings_problem(&s, r.fs) == nullptr, 1, 0);
    r.z = zoom_create(&s, r.fs, r.res.p, kZoomSlot, &r.bank, 1);
    check("zoom made (1 = yes)", r.z != nullptr, 1, 0);
    if (!r.z) return;
    r.a1 = 0.5;
    r.f1 = 1000.0 + 7.0 * df;            // line 7
    r.a2 = 0.5;
    r.f2 = 1000.0 + fout - 20.0 * df;    // folds onto line -20
    const uint64_t record = static_cast<uint64_t>(N) << m;
    // forty records at once, far faster than a capture brings them: the ring (512 outputs, 4 records) is overwritten
    // before the worker reads most of them, which it counts as lost and leaves out. How many it reads depends on when
    // it wakes during the burst (at most 50 ms apart), so the checks are what always holds: every completed record is
    // either averaged or lost, and with 4 records in the ring at least one of the forty is lost
    rig_feed(&r, 2 * r.z->chain.tau + 40 * record + 100);
    Read rd;
    bool got = rig_wait(&r, &rd, 3.0, [](const Read& x) { return x.info.state == ZOOM_RUNNING && newest_row(x) >= 39; });
    check("forty records fed at once: the last taken (1 = yes)", got, 1, 0);
    const double lost = static_cast<double>(zoom_take_lost(r.z));
    std::printf("  forty records fed at once: %.0f lost, %llu averaged\n", lost,
                static_cast<unsigned long long>(rd.h.segments));
    check_bound("forty records fed at once: records lost (zoom_take_lost), at least", lost, 1, false);
    check("forty records fed at once: every record averaged or lost", lost + static_cast<double>(rd.h.segments), 40, 0);
    check("forty records fed at once: the result's count of lost records", static_cast<double>(rd.info.lost), lost, 0);
    const uint64_t before = rd.h.segments;
    rig_feed_paced(&r, 3, record, N);
    got = rig_wait(&r, &rd, 3.0, [before](const Read& x) { return x.info.state == ZOOM_RUNNING && x.h.segments >= before + 3; });
    check("then three records in real time: each averaged, none lost (1 = yes)", got && rd.info.lost == lost, 1, 0);
    if (!got) {
        std::printf("  the last result: number %llu, state %u, records %llu, n %u, epoch %llu, rows %u, written %llu, "
                    "frames fed %llu, valid from %llu\n", static_cast<unsigned long long>(rd.number), rd.info.state,
                    static_cast<unsigned long long>(rd.h.segments), rd.info.progress,
                    static_cast<unsigned long long>(rd.info.epoch), rd.info.rows,
                    static_cast<unsigned long long>(r.z->written.load()), static_cast<unsigned long long>(r.next),
                    static_cast<unsigned long long>(r.z->valid_from));
        return;
    }
    check("kind 13", rd.h.kind, RES_ZOOM, 0);
    check("lines L = 25 N / 32 + 1", rd.info.lines, L, 0);
    check("first line's offset x0 (Hz)", rd.h.x0, -static_cast<double>(half) * df, 1e-12);
    check("lines' spacing dx (Hz)", rd.h.dx, df, 1e-12);
    check("centre (Hz)", rd.info.centre_hz, 1000.0, 1e-9);
    check("tag carried back", rd.info.tag, 7.0, 0);
    check("tau (frames)", static_cast<double>(rd.info.tau), static_cast<double>(r.z->chain.tau), 0);
    check("window's noise bandwidth (lines, HFT144D)", rd.h.enbw_bins, 4.5386048, 1e-4);
    const float* avg = rd.v.data();
    check("tone 7 lines above the centre: its line reads 20 log10 0.5 (dBFS)", avg[half + 7], 20.0 * std::log10(0.5), 1e-3);
    check_bound("the alias folding onto line -20 (dBFS, 160 dB under the tone's -6.02)", avg[half - 20], -166.0, true);
    double floor = -1e9;
    for (uint32_t i = 0; i < L; ++i) {
        const int k = static_cast<int>(i) - static_cast<int>(half);
        if (std::abs(k - 7) <= 6 || k == -20) continue;
        floor = std::fmax(floor, avg[i]);
    }
    check_bound("every other line beyond the tone's main lobe (dBFS, float32 input's floor)", floor, -140.0, true);
    const uint32_t rows = rd.info.rows;
    check_bound("rows held", rows, 1, false);
    if (rows >= 2) {
        const uint32_t* q = reinterpret_cast<const uint32_t*>(rd.v.data() + 2 * L + static_cast<size_t>(rows) * L);
        check("rows' records consecutive", static_cast<double>(q[2 * (rows - 1)]) - q[2 * (rows - 2)], 1, 0);
        const float* last = rd.v.data() + 2 * L + static_cast<size_t>(rows - 1) * L;
        check("the newest row's tone line (dBFS)", last[half + 7], 20.0 * std::log10(0.5), 1e-3);
    }
    check("records per row (5.9 records a second)", rd.info.records_per_row, 1, 0);

    // the count, Clear, Stop and Continue
    ZoomSettings s3 = s;
    s3.avg_count = 3;
    zoom_update(r.z, &s3);
    zoom_average(r.z, ZOOM_AVG_CLEAR);
    check("Clear taken (1 = yes)",
          rig_wait(&r, &rd, 2.0, [](const Read& x) { return x.h.segments == 0; }), 1, 0);
    rig_feed_paced(&r, 5, record, N);
    const bool done3 = rig_wait(&r, &rd, 3.0, [](const Read& x) { return (x.h.flags & RESF_COMPLETE) != 0; });
    check("count 3: complete (1 = yes)", done3, 1, 0);
    check("count 3: records averaged", static_cast<double>(rd.h.segments), 3, 0);
    s3.avg_count = 0;
    zoom_update(r.z, &s3);
    zoom_average(r.z, ZOOM_AVG_STOP);
    check("Stop taken (1 = yes)", rig_wait(&r, &rd, 2.0, [](const Read& x) { return (x.h.flags & RESF_HELD) != 0; }), 1, 0);
    const uint64_t held = rd.h.segments;
    rig_feed_paced(&r, 3, record, N);
    rig_read(&r, &rd);
    check("stopped: no record added", static_cast<double>(rd.h.segments), static_cast<double>(held), 0);
    zoom_average(r.z, ZOOM_AVG_CONTINUE);
    rig_feed_paced(&r, 3, record, N);
    check("Continue: records added again (1 = yes)",
          rig_wait(&r, &rd, 3.0, [held](const Read& x) { return x.h.segments > held && !(x.h.flags & RESF_HELD); }), 1, 0);

    // a phase offset set live in the middle of a record: the record goes on without a step
    const uint64_t epoch = rd.info.epoch;
    rig_feed(&r, (record - (r.next - r.z->first_out.load()) % record) + record / 2);  // half way through a record
    zoom_average(r.z, ZOOM_AVG_CLEAR);
    rig_wait(&r, &rd, 2.0, [](const Read& x) { return x.h.segments == 0; });
    check("phase offset set live (null = accepted)", lockin_set_phase(&r.bank, 0, 1.0) == nullptr, 1, 0);
    rig_feed_paced(&r, 1, record, N);
    check("a record across the offset averaged (1 = yes)",
          rig_wait(&r, &rd, 2.0, [](const Read& x) { return x.h.segments >= 1; }), 1, 0);
    check("no reset for an offset (epoch)", static_cast<double>(rd.info.epoch), static_cast<double>(epoch), 0);
    check("the tone's line across the offset (dBFS)", rd.v[half + 7], 20.0 * std::log10(0.5), 1e-3);

    // a new reference: the zoom starts again
    bool restarted = false;
    check("retuned to 1001 Hz (null = accepted)", lockin_retune(&r.bank, 0, 1001.0, r.bank.next_index, &restarted) == nullptr,
          1, 0);
    rig_feed(&r, 2 * r.z->chain.tau);
    rig_feed_paced(&r, 2, record, N);
    check("a new reference starts the zoom again (1 = a new epoch, counting)",
          rig_wait(&r, &rd, 3.0, [epoch](const Read& x) { return x.info.epoch > epoch && x.h.segments >= 1; }), 1, 0);
    check("centre after the retune (Hz)", rd.info.centre_hz, 1001.0, 1e-9);

    // a missing reference: a generator reference without the offset Delta
    DemodConfig g = c;
    g.ref = REF_GENERATOR;
    g.gen_step = nco_step(1000.0, r.fs);
    lockin_set_demod(&r.bank, 0, &g, nullptr, nullptr);
    rig_feed(&r, record);
    check("no reference: state 4",
          rig_wait(&r, &rd, 2.0, [](const Read& x) { return x.info.state == ZOOM_NO_REFERENCE; }), 1, 0);
    // out of the input's band: a centre below half the span
    c.freq = 100.0;
    lockin_set_demod(&r.bank, 0, &c, nullptr, nullptr);
    rig_feed(&r, record);
    check("band below 0 Hz: state 5",
          rig_wait(&r, &rd, 2.0, [](const Read& x) { return x.info.state == ZOOM_OUT_OF_BAND; }), 1, 0);
    char buf[200];
    check("band rule refuses 100 Hz at m = 6 (1 = refused)", zoom_band_problem(100.0, r.fs, 6, buf, sizeof(buf)) != nullptr,
          1, 0);
    check("band rule takes 1000 Hz at m = 6 (1 = taken)", zoom_band_problem(1000.0, r.fs, 6, nullptr, 0) == nullptr, 1, 0);
    check("band rule refuses 22 400 Hz at m = 6 (1 = refused)",
          zoom_band_problem(22400.0, r.fs, 6, nullptr, 0) != nullptr, 1, 0);
    // the demodulator switched off
    lockin_demod_off(&r.bank, 0);
    rig_feed(&r, record);
    check("demodulator off: state 3",
          rig_wait(&r, &rd, 2.0, [](const Read& x) { return x.info.state == ZOOM_DEMOD_OFF; }), 1, 0);
    zoom_destroy(r.z, &r.bank, true);
    r.z = nullptr;
    rig_read(&r, &rd);
    check("off: state 0", rd.info.state, ZOOM_OFF, 0);
    check("off: the bank's tap given back (demod -1)", r.bank.tap.demod, -1, 0);
    (void)why;
    ::operator delete(r.res.p, std::align_val_t(4096));
}

static void zoom_progress_check() {
    std::printf("7. the record in progress and the centre line: demodulator 1 on a 1000 Hz oscillator with a carrier at "
                "1000 Hz, m = 6, N = 128, HFT144D, 30 updates a second\n");
    Rig r;
    lockin_init(&r.bank, r.fs, 2);
    DemodConfig c = {};
    c.input = LI_SINGLE;
    c.a = 0;
    c.ref = REF_OSCILLATOR;
    c.freq = 1000.0;
    c.harmonic = 1;
    c.poles = 1;
    c.tau = 0.01;
    c.stats_window = 1.0;
    c.ratio_to = -1;
    check("demodulator set (1 = yes)", lockin_set_demod(&r.bank, 0, &c, nullptr, nullptr), 1, 0);
    ResultSlotRequest req[kLiveSlots];
    live_slot_requests(0, 2, 1024, 1024, req);
    r.res = mem_alloc(results_layout_bytes(req, kLiveSlots));
    check("results mapping laid out (1 = yes)", results_init(r.res.p, r.res.bytes, req, kLiveSlots, 1), 1, 0);
    r.out.resize(kZoomChunk + 16);
    r.frames.resize(2 * static_cast<size_t>(kZoomChunk));
    const uint32_t m = 6, N = 128, L = zoom_lines(N), half = (L - 1) / 2;
    ZoomSettings s = {0, m, N, WIN_HFT144D, 0, 30.0, 0.0};
    r.z = zoom_create(&s, r.fs, r.res.p, kZoomSlot, &r.bank, 1);
    check("zoom made (1 = yes)", r.z != nullptr, 1, 0);
    if (!r.z) {
        ::operator delete(r.res.p, std::align_val_t(4096));
        return;
    }
    r.a1 = 0.5;
    r.f1 = 1000.0;  // on the centre line
    const uint64_t record = static_cast<uint64_t>(N) << m, step = uint64_t{1} << m;
    const double level = 20.0 * std::log10(0.5);
    // settled, three records and about half of the next, within the ring (512 outputs, 4 records): none lost
    rig_feed(&r, 2 * r.z->chain.tau + 3 * record + record / 2);
    const uint32_t n1 = static_cast<uint32_t>(r.z->written.load() % N);
    Read rd;
    bool got = rig_wait(&r, &rd, 3.0, [n1](const Read& x) {
        return x.info.state == ZOOM_RUNNING && x.h.segments >= 3 && (x.info.flags & 4u) != 0 && x.info.progress == n1;
    });
    check("three records averaged and the record in progress at the outputs fed (1 = yes)", got, 1, 0);
    if (!got) {
        zoom_destroy(r.z, &r.bank, true);
        ::operator delete(r.res.p, std::align_val_t(4096));
        return;
    }
    std::printf("  the record in progress holds %u outputs\n", n1);
    check("carrier on the centre line: the average's line 0 reads 20 log10 0.5 (dBFS)", rd.v[half], level, 1e-3);
    check("carrier on the centre line: the record in progress's line 0 (dBFS)", rd.v[L + half], level, 1e-3);
    const float* p = rd.v.data();
    double beside = -1e9;  // lines beyond the window's main lobe, as check 6 takes them (7 lines on)
    for (int k = 7; k <= 20; ++k) beside = std::fmax(beside, std::fmax(p[half + k], p[half - k]));
    check_bound("lines 7 to 20 either side of the carrier, in the average (dBFS, float32 input's floor)", beside, -140.0,
                true);

    // the input stopped: results go on at the update rate, the record in progress is not transformed again
    const uint64_t t0 = r.z->progress_transforms.load();
    const uint64_t number0 = rd.number;
    const std::vector<float> prog0(rd.v.begin() + L, rd.v.begin() + 2 * L);
    std::this_thread::sleep_for(std::chrono::milliseconds(600));
    Read rs;
    rig_read(&r, &rs);
    const uint64_t t1 = r.z->progress_transforms.load();
    std::printf("  input stopped 0.6 s: %llu results published, the record in progress transformed %llu times\n",
                static_cast<unsigned long long>(rs.number - number0), static_cast<unsigned long long>(t1 - t0));
    check_bound("input stopped 0.6 s: results published meanwhile (30 a second; at least)",
                static_cast<double>(rs.number - number0), 5, false);
    check("input stopped: the record in progress transformed again (times)", static_cast<double>(t1 - t0), 0, 0);
    check("input stopped: its outputs n", rs.info.progress, n1, 0);
    check("input stopped: it still has a value (flags bit 2)", (rs.info.flags & 4u) ? 1 : 0, 1, 0);
    check("input stopped: its trace as before (1 = every line equal)",
          std::equal(prog0.begin(), prog0.end(), rs.v.begin() + L) ? 1 : 0, 1, 0);

    // one more output: the record in progress transformed once
    rig_feed(&r, step);
    const uint32_t n2 = static_cast<uint32_t>(r.z->written.load() % N);
    check("one more output fed (outputs in the record in progress)", n2, n1 + 1, 0);
    got = rig_wait(&r, &rs, 2.0, [n2](const Read& x) { return x.info.progress == n2 && (x.info.flags & 4u) != 0; });
    std::this_thread::sleep_for(std::chrono::milliseconds(200));
    rig_read(&r, &rs);
    const uint64_t t2 = r.z->progress_transforms.load();
    check("one more output: the record in progress taken (1 = yes)", got, 1, 0);
    check("one more output: the record in progress transformed (times)", static_cast<double>(t2 - t1), 1, 0);
    check("one more output: its line 0 (dBFS)", rs.v[L + half], level, 1e-3);
    zoom_destroy(r.z, &r.bank, true);
    r.z = nullptr;
    ::operator delete(r.res.p, std::align_val_t(4096));
}

int main(int argc, char** argv) {
    const char* dump = nullptr;
    for (int i = 1; i < argc; ++i)
        if (!std::strcmp(argv[i], "--dump") && i + 1 < argc) dump = argv[++i];
    stages_check();
    chain_response_check();
    chain_run_check();
    delay_check();
    cost_check();
    zoom_whole_check();
    zoom_progress_check();
    if (dump && !write_dump(dump)) {
        std::printf("  FAIL the dump could not be written to %s\n", dump);
        ++g_failures;
    }
    std::printf("%s: %d failure(s)\n", g_failures ? "FAILED" : "passed", g_failures);
    return g_failures ? 1 : 0;
}
