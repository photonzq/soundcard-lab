// Floor flicker and phase-noise-like skirts with a single tone (framework plan, Section 63), from generated data and the
// engine's own code: the generator (gen_render), the Welch spectrum (welch_feed, welch_power), and for the capture path
// the synthetic source (test_source), the ingest and the stream reader. No device is used.
//
//   1. Window leakage frame by frame: a tone from the generator through the spectrum without averaging (the page's
//      default), for every window, the mean power in four bands away from the tone in every FFT frame. Far from the
//      tone a cosine-sum window leaks like the rectangular window scaled by w(0) / a0, its value at the frame's ends
//      over its mean, so the model of each frame is the rectangular window's level in the same frame plus
//      20 log10(|w(0)| / a0).
//   2. The generator's purity: its float32 tone against the exact sine rounded to float32.
//   3. Faults in the samples: samples lost or repeated without a record of it (as a driver might), against the faults
//      the capture path records (a repeated packet, a gap, stale frames), which it removes or turns into breaks.
//   4. Sampling jitter: a tone sampled at instants with white Gaussian timing error of a given rms.
//
// Usage: floor_flicker_tool OUTDIR   (writes CSV files there and prints the summaries)
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <new>
#include <random>
#include <string>
#include <vector>

#include "block_log.h"
#include "generator.h"
#include "ingest.h"
#include "ring.h"
#include "shm_layout.h"
#include "spectrum.h"
#include "stream_reader.h"
#include "test_source.h"

static const double kPi = 3.14159265358979323846;
static const uint32_t kFs = 48000, kN = 8192, kHop = 4096, kPacket = 480;

struct Band {
    const char* name;
    double lo, hi;  // Hz; relative to the tone when rel is true
    bool rel;
};
static const int kBandCount = 4;
static const Band kBands[kBandCount] = {{"f0+300..500 Hz", 300, 500, true},
                                        {"f0+3..4 kHz", 3000, 4000, true},
                                        {"10..12 kHz", 10000, 12000, false},
                                        {"20..22 kHz", 20000, 22000, false}};

// The mean power of the bins whose centres lie in [lo, hi], as the page's level 10 log10(2 P) (a sine of amplitude A
// centred on a bin reads 20 log10 A).
static double band_db(const std::vector<double>& p, double bin_hz, double lo, double hi) {
    double s = 0;
    int n = 0;
    for (size_t k = 0; k < p.size(); ++k) {
        const double f = k * bin_hz;
        if (f >= lo && f <= hi) {
            s += p[k];
            ++n;
        }
    }
    return n && s > 0 ? 10 * std::log10(2 * s / n) : -300.0;
}

static const int kWinCount = 8;
static const char* const kWinNames[kWinCount] = {"rectangular",       "hann",   "blackman-harris-4", "flattop",
                                                 "blackman-harris-7", "hft90d", "hft116d",           "hft144d"};
static const WindowKind kWins[kWinCount] = {WIN_RECT,    WIN_HANN,       WIN_BLACKMAN_HARRIS, WIN_FLATTOP,
                                            WIN_BLACKMAN_HARRIS_7, WIN_HFT90D, WIN_HFT116D, WIN_HFT144D};

static WelchConfig welch_config(WindowKind win, uint32_t n, uint32_t hop, AverageMode avg) {
    WelchConfig c;
    std::memset(&c, 0, sizeof(c));
    c.nfft = n;
    c.hop = hop;
    c.channels = 1;
    c.window = win;
    c.sample_rate = kFs;
    c.detrend_mean = true;
    c.average = avg;
    return c;
}

// Every FFT frame's spectrum of x (mono, fed in packets), without averaging: calls back with the frame's first index
// and its one-sided power.
template <class F>
static void frames_of(const std::vector<float>& x, WindowKind win, F&& each) {
    const WelchConfig c = welch_config(win, kN, kHop, AVG_NONE);
    Welch w;
    welch_init(&w, &c);
    std::vector<double> p(welch_bins(&w));
    for (size_t i = 0; i < x.size(); i += kPacket) {
        const uint32_t m = static_cast<uint32_t>(std::min<size_t>(kPacket, x.size() - i));
        if (welch_feed(&w, x.data() + i, m, i)) {
            welch_power(&w, 0, p.data());
            each(w.acc_first_index, p);
        }
    }
    welch_free(&w);
}

// The linear mean of every frame's power.
static std::vector<double> averaged(const std::vector<float>& x, WindowKind win, uint32_t n, uint32_t hop) {
    const WelchConfig c = welch_config(win, n, hop, AVG_LINEAR);
    Welch w;
    welch_init(&w, &c);
    welch_feed(&w, x.data(), x.size(), 0);
    std::vector<double> p(welch_bins(&w));
    welch_power(&w, 0, p.data());
    welch_free(&w);
    return p;
}

// The generator's tone of amplitude amp (peak, full scale 1), rendered in packets as the render thread renders it.
static std::vector<float> generator_tone(double f0, double amp, size_t frames) {
    Generator g;
    gen_init(&g, 1, kFs);
    gen_add_tone(&g, 1, f0, amp, 0.0, 0, UINT64_MAX, 0);
    std::vector<float> x(frames);
    for (size_t i = 0; i < frames; i += kPacket) {
        const uint32_t m = static_cast<uint32_t>(std::min<size_t>(kPacket, frames - i));
        gen_render(&g, i, m, x.data() + i);
    }
    gen_free(&g);
    return x;
}

static double median(std::vector<double> v) {
    if (v.empty()) return NAN;
    std::sort(v.begin(), v.end());
    return v.size() % 2 ? v[v.size() / 2] : 0.5 * (v[v.size() / 2 - 1] + v[v.size() / 2]);
}

// ---- 1. window leakage frame by frame --------------------------------------------------------------------------------------

static void part_windows(const std::string& out, double f0, double amp) {
    const size_t frames = size_t{kFs} * 12;
    const std::vector<float> x = generator_tone(f0, amp, frames);
    const double bin = double(kFs) / kN;
    std::printf("\n1. Window leakage, tone %.1f Hz at %.1f dBFS, %u points, hop %u, no averaging, 12 s\n", f0,
                20 * std::log10(amp), kN, kHop);
    // level[window][band][frame]
    std::vector<std::vector<std::vector<double>>> level(kWinCount, std::vector<std::vector<double>>(kBandCount));
    std::vector<uint64_t> first;
    double w0[kWinCount], a0[kWinCount];
    for (int wi = 0; wi < kWinCount; ++wi) {
        std::vector<double> win(kN);
        window_fill_d(kWins[wi], kN, win.data());
        double s1 = 0;
        for (double v : win) s1 += v;
        w0[wi] = win[0];
        a0[wi] = s1 / kN;
        frames_of(x, kWins[wi], [&](uint64_t at, const std::vector<double>& p) {
            if (wi == 0) first.push_back(at);
            for (int b = 0; b < kBandCount; ++b) {
                const double lo = kBands[b].lo + (kBands[b].rel ? f0 : 0), hi = kBands[b].hi + (kBands[b].rel ? f0 : 0);
                level[wi][b].push_back(band_db(p, bin, lo, hi));
            }
        });
    }
    std::printf("   window             w(0)        20log10(|w(0)|/a0)\n");
    for (int wi = 0; wi < kWinCount; ++wi)
        std::printf("   %-18s %11.4e %8.1f dB\n", kWinNames[wi], w0[wi],
                    w0[wi] != 0 ? 20 * std::log10(std::fabs(w0[wi]) / a0[wi]) : -INFINITY);
    std::printf("   %-18s %-15s %8s %8s %8s %8s %9s %10s %9s\n", "window", "band", "min", "max", "median", "spread",
                "averaged", "model med", "|err| med");
    char path[512];
    std::snprintf(path, sizeof(path), "%s/frames_%g.csv", out.c_str(), f0);
    FILE* csv = std::fopen(path, "w");
    if (csv) std::fprintf(csv, "window,frame,first_index,band,level_db,model_db\n");
    for (int wi = 0; wi < kWinCount; ++wi) {
        const std::vector<double> avg = averaged(x, kWins[wi], kN, kHop);
        const double scale = w0[wi] != 0 ? 20 * std::log10(std::fabs(w0[wi]) / a0[wi]) : NAN;
        for (int b = 0; b < kBandCount; ++b) {
            const double lo = kBands[b].lo + (kBands[b].rel ? f0 : 0), hi = kBands[b].hi + (kBands[b].rel ? f0 : 0);
            const std::vector<double>& L = level[wi][b];
            std::vector<double> model, err;
            for (size_t j = 0; j < L.size(); ++j) {
                const double m = level[0][b][j] + scale;
                model.push_back(m);
                err.push_back(std::fabs(L[j] - m));
                if (csv)
                    std::fprintf(csv, "%s,%zu,%llu,%d,%.4f,%.4f\n", kWinNames[wi], j,
                                 static_cast<unsigned long long>(first[j]), b, L[j], std::isnan(m) ? -300.0 : m);
            }
            const auto mm = std::minmax_element(L.begin(), L.end());
            std::printf("   %-18s %-15s %8.1f %8.1f %8.1f %8.1f %9.1f %10.1f %9.2f\n", b ? "" : kWinNames[wi],
                        kBands[b].name, *mm.first, *mm.second, median(L), *mm.second - *mm.first,
                        band_db(avg, bin, lo, hi), std::isnan(scale) ? NAN : median(model),
                        std::isnan(scale) ? NAN : median(err));
        }
    }
    if (csv) std::fclose(csv);
    std::printf("   flat top, 10..12 kHz, frames 0 to 8 (dBFS):");
    for (int j = 0; j < 9 && j < static_cast<int>(level[3][2].size()); ++j) std::printf(" %.1f", level[3][2][j]);
    std::printf("\n");
    // Three successive frames' spectra for the figure: rectangular, SciPy's flat top, 7-term Blackman-Harris and HFT144D.
    std::snprintf(path, sizeof(path), "%s/spectra_%g.csv", out.c_str(), f0);
    csv = std::fopen(path, "w");
    if (csv) {
        std::fprintf(csv, "window,frame,freq_hz,level_db\n");
        for (int wi : {0, 3, 4, 7}) {
            int frame = 0;
            frames_of(x, kWins[wi], [&](uint64_t, const std::vector<double>& p) {
                if (frame >= 20 && frame < 23)
                    for (size_t k = 0; k < p.size(); ++k)
                        std::fprintf(csv, "%s,%d,%.6f,%.4f\n", kWinNames[wi], frame, k * bin,
                                     p[k] > 0 ? 10 * std::log10(2 * p[k]) : -300.0);
                ++frame;
            });
        }
        std::fclose(csv);
    }
}

// ---- 2. the generator's purity -------------------------------------------------------------------------------------------

static void part_generator(uint32_t f0, double amp) {
    const size_t frames = size_t{1} << 21;  // 43.7 s
    const std::vector<float> g = generator_tone(f0, amp, frames);
    std::vector<float> d(frames);  // the exact sine, the phase reduced exactly in integers, rounded to float32
    size_t differ = 0;
    double diff_max = 0, err2 = 0;
    for (size_t i = 0; i < frames; ++i) {
        const uint64_t r = (uint64_t{f0} * i) % kFs;
        const double exact = amp * std::sin(2 * kPi * static_cast<double>(r) / kFs);
        d[i] = static_cast<float>(exact);
        if (g[i] != d[i]) ++differ;
        diff_max = std::max(diff_max, std::fabs(static_cast<double>(g[i]) - static_cast<double>(d[i])));
        err2 += (static_cast<double>(g[i]) - exact) * (static_cast<double>(g[i]) - exact);
    }
    const uint32_t n = 65536, hop = 32768;
    const double bin = double(kFs) / n;
    const std::vector<double> pg = averaged(g, WIN_BLACKMAN_HARRIS_7, n, hop);
    const std::vector<double> pd = averaged(d, WIN_BLACKMAN_HARRIS_7, n, hop);
    std::printf("\n2. The generator's tone (%u Hz, %.1f dBFS, %zu frames) against the exact sine rounded to float32:\n",
                f0, 20 * std::log10(amp), frames);
    std::printf("   samples that differ %zu, largest difference %.3g FS; error against the exact sine rms %.3g FS "
                "(%.1f dB below the tone's rms)\n", differ, diff_max, std::sqrt(err2 / frames),
                -20 * std::log10(std::sqrt(err2 / frames) / (amp / std::sqrt(2.0))));
    std::printf("   7-term Blackman-Harris, %u points, averaged, 5..10 kHz: %.1f dBFS per bin (generator), %.1f (exact "
                "sine in float32)\n", n, band_db(pg, bin, 5000, 10000), band_db(pd, bin, 5000, 10000));
}

// ---- 3. faults in the samples ----------------------------------------------------------------------------------------------

struct Block {
    void* p;
    uint64_t bytes;
};
static Block block_alloc(uint64_t bytes) {
    Block b = {::operator new(static_cast<size_t>(bytes), std::align_val_t(4096)), bytes};
    std::memset(b.p, 0, static_cast<size_t>(bytes));
    return b;
}
static void block_free(Block* b) { ::operator delete(b->p, std::align_val_t(4096)); }

// A slip the capture path is not told of, at index at: `count` samples left out (lose), or the `count` samples before
// at played again.
static std::vector<float> slipped(const std::vector<float>& x, size_t at, size_t count, bool lose) {
    std::vector<float> y;
    y.reserve(x.size() + count);
    y.insert(y.end(), x.begin(), x.begin() + at);
    if (lose)
        y.insert(y.end(), x.begin() + at + count, x.end());
    else {
        y.insert(y.end(), x.begin() + at - count, x.begin() + at);
        y.insert(y.end(), x.begin() + at, x.end());
    }
    return y;
}

static void part_faults(double f0, double amp) {
    std::printf("\n3. Faults in the samples, tone %.1f Hz at %.1f dBFS, the highest level in 10..12 kHz of any FFT frame\n",
                f0, 20 * std::log10(amp));
    const size_t frames = size_t{kFs} * 4, at = size_t{kFs} * 3 / 2;
    const std::vector<float> x = generator_tone(f0, amp, frames);
    const double bin = double(kFs) / kN;
    struct Slip {
        const char* name;
        size_t count;
        bool lose;
    };
    const Slip slips[5] = {{"no fault", 0, true},
                           {"1 sample lost, unrecorded", 1, true},
                           {"1 sample repeated, unrecorded", 1, false},
                           {"480 frames lost, unrecorded", 480, true},
                           {"480 frames repeated, unrecorded", 480, false}};
    for (int wi : {7, 4, 3}) {
        for (const Slip& s : slips) {
            const std::vector<float> y = s.count ? slipped(x, at, s.count, s.lose) : x;
            double clean = -300, hit = -300;
            int n_hit = 0;
            frames_of(y, kWins[wi], [&](uint64_t first, const std::vector<double>& p) {
                const double L = band_db(p, bin, 10000, 12000);
                const bool contains = first < at && first + kN > at;
                if (contains) {
                    hit = std::max(hit, L);
                    ++n_hit;
                } else
                    clean = std::max(clean, L);
            });
            std::printf("   %-18s %-32s frames without it %7.1f dBFS; the %d frames holding it %7.1f dBFS\n",
                        kWinNames[wi], s.name, clean, n_hit, n_hit ? hit : NAN);
        }
    }
    // The faults the capture path records, from the synthetic source through the ingest (position tolerance 1 ms and
    // the time rule at 5 ms, as the probe uses them) and the reader: the reader breaks the data at each, and the
    // spectrum starts a new frame after a break.
    struct Recorded {
        const char* name;
        TestFault fault;
    };
    const Recorded recorded[4] = {{"no fault", {0, FAULT_GAP, 0, 0}},
                                  {"repeated packet", {at, FAULT_REPEAT, 0, 0}},
                                  {"gap of 2000 frames", {at, FAULT_GAP, 2000, 0}},
                                  {"stale 480, lost 48 frames", {at, FAULT_STALE_BUFFER, 480, 48}}};
    for (int f = 0; f < 4; ++f) {
        TestSourceConfig cfg;
        std::memset(static_cast<void*>(&cfg), 0, sizeof(cfg));
        cfg.sample_rate = kFs;
        cfg.channels = 1;
        cfg.packet_frames = kPacket;
        cfg.tones[0] = {f0, amp};
        cfg.n_tones = 1;
        cfg.seed = 7;
        cfg.total_frames = frames;
        if (f > 0) {
            cfg.faults[0] = recorded[f].fault;
            cfg.n_faults = 1;
        }
        const uint64_t K = test_source_largest_packet(&cfg);
        const uint64_t capacity = uint64_t{1} << 19;
        StreamLayout L = stream_layout(capacity, 1, 4096);
        Block mem = block_alloc(L.total_bytes);
        StreamViews v;
        stream_init(mem.p, mem.bytes, 1, kFs, 1, capacity, K, 4096, &v);
        Ingest in;
        ingest_init(&in, &v.ring, &v.blocks, nullptr, FMT_F32, 1, kFs, K, kFs);
        ingest_set_policy(&in, 48, true);
        ingest_set_time_tolerance(&in, 240);
        test_source_run(&cfg, &in, nullptr);
        StreamReader rd;
        reader_init(&rd, &v, capacity);
        reader_start_at(&rd, 0);
        const WelchConfig c = welch_config(WIN_BLACKMAN_HARRIS_7, kN, kHop, AVG_NONE);
        Welch w;
        welch_init(&w, &c);
        std::vector<double> p(welch_bins(&w));
        double worst = -300;
        int breaks = 0, frames_n = 0;
        for (;;) {
            ReadResult res = reader_poll(&rd);
            if (res.frames == 0) break;
            for (uint32_t i = 0; i < res.n_pieces; ++i) {
                const DataPiece* pc = &res.pieces[i];
                if (pc->after_break) {
                    ++breaks;
                    welch_break(&w);
                }
                const float* d = rd.buf + (pc->first_index - res.first_index);
                for (uint64_t j = 0; j < pc->frames; j += kPacket) {
                    const uint32_t m = static_cast<uint32_t>(std::min<uint64_t>(kPacket, pc->frames - j));
                    if (welch_feed(&w, d + j, m, pc->first_index + j)) {
                        welch_power(&w, 0, p.data());
                        worst = std::max(worst, band_db(p, bin, 10000, 12000));
                        ++frames_n;
                    }
                }
            }
        }
        std::printf("   %-18s %-32s breaks %d, frames %d, highest %7.1f dBFS; repeats dropped %llu, time mismatches "
                    "%llu, gap frames %llu\n", "blackman-harris-7", recorded[f].name, breaks, frames_n, worst,
                    static_cast<unsigned long long>(in.counters.repeats_dropped.load()),
                    static_cast<unsigned long long>(in.counters.time_mismatches.load()),
                    static_cast<unsigned long long>(in.counters.gap_frames.load()));
        welch_free(&w);
        reader_free(&rd);
        ingest_free(&in);
        block_free(&mem);
    }
}

// ---- 4. sampling jitter ----------------------------------------------------------------------------------------------------

static void part_jitter(double f0, double amp) {
    std::printf("\n4. Sampling jitter, tone %.1f Hz at %.1f dBFS, 7-term Blackman-Harris, %u points, averaged over 12 s\n",
                f0, 20 * std::log10(amp), kN);
    const double bin = double(kFs) / kN;
    std::vector<double> win(kN);
    window_fill_d(WIN_BLACKMAN_HARRIS_7, kN, win.data());
    double s1 = 0, s2 = 0;
    for (double v : win) {
        s1 += v;
        s2 += v * v;
    }
    const double nenbw = kN * s2 / (s1 * s1);  // the window's noise bandwidth in bins
    for (double sigma : {0.0, 1e-9, 1e-8, 1e-7}) {
        std::mt19937_64 rng(11);
        std::normal_distribution<double> nd(0.0, 1.0);
        std::vector<float> x(size_t{kFs} * 12);
        for (size_t i = 0; i < x.size(); ++i)
            x[i] = static_cast<float>(amp * std::sin(2 * kPi * f0 * (static_cast<double>(i) / kFs + sigma * nd(rng))));
        const std::vector<double> p = averaged(x, WIN_BLACKMAN_HARRIS_7, kN, kHop);
        // White timing error of rms sigma adds noise of variance V = (A^2 / 2) (2 pi f0 sigma)^2, white over 0 .. fs/2;
        // one bin of the one-sided power spectrum holds P = 2 V NENBW / N, read as 10 log10(2 P).
        const double V = 0.5 * amp * amp * std::pow(2 * kPi * f0 * sigma, 2);
        const double P = 2 * V * nenbw / kN;
        std::printf("   rms %7.0e s: f0+300..500 Hz %7.1f dBFS, 10..12 kHz %7.1f dBFS; white jitter predicts %7.1f "
                    "dBFS per bin\n", sigma, band_db(p, bin, f0 + 300, f0 + 500), band_db(p, bin, 10000, 12000),
                    P > 0 ? 10 * std::log10(2 * P) : -INFINITY);
    }
}

int main(int argc, char** argv) {
    if (argc < 2) {
        std::printf("usage: floor_flicker_tool OUTDIR\n");
        return 2;
    }
    const std::string out = argv[1];
    part_windows(out, 1000.0, 0.1);
    part_windows(out, 997.0, 0.1);
    part_generator(997, 0.1);
    part_faults(997.0, 0.1);
    part_jitter(997.0, 0.1);
    return 0;
}
