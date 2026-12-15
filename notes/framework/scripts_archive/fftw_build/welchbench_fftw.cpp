// The FFT's part of the engine's spectrum (performance_review.md, "The FFT engines and zlib on the Linux computer"):
// the time of one segment of the engine's Welch spectrum (engine/src/spectrum.cpp, welch_feed: the copy into the
// segment, the mean removed, the window, the transform and the average of every channel) against the time of the
// transforms alone (fft_reald_forward, once per channel), two channels, the main page's window (HFT144D) and averaging
// (the latest segment only, AVG_NONE), with and without the vector average (Trigger with scope), which rotates every
// bin by a cos and a sin. The frames, white noise of a third of full scale, are fed in packets of 480 frames with
// continuous indices; the time per segment is the median of five runs, each of at least 0.5 s of segments.
// Built against fft.cpp with FFTW (SCM_FFTW) it plans as the engine does: measured, the wisdom kept in the file named by
// the first argument ("off": estimated); the time of the first welch_init of each length is printed as well (the
// engine's wait when a length is first used, or planned from the wisdom).
//
//     welchbench [wisdom|off]   prints: N  overlap  vector  init_s  ns/segment  ns of the transforms  transforms' share
#include <algorithm>
#include <bit>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <string>
#include <vector>

#include "fft.h"
#include "spectrum.h"

int main(int argc, char** argv) {
    const bool measure = !(argc > 1 && std::string(argv[1]) == "off");
    char why[1200] = "";
    if (!fft_planning_configure(measure, argc > 1 && measure ? argv[1] : nullptr, why, sizeof(why)))
        std::printf("# %s\n", why);
    std::printf("# FFT: %s\n", fft_backend_text());
    struct Case {
        uint32_t nfft;
        double overlap;
        bool vector;
    };
    const Case cases[] = {{1024, 0.96875, false}, {8192, 0.5, false},       {8192, 0.5, true},
                          {65536, 0.75, false},   {524288, 0.96875, false}, {524288, 0.96875, true}};
    const uint32_t channels = 2, packet = 480;
    std::printf("N  overlap  vector  init_s  ns/segment  ns_transforms  share\n");
    for (const Case& k : cases) {
        WelchConfig cfg{};
        cfg.nfft = k.nfft;
        cfg.hop = welch_hop_from_overlap(k.nfft, k.overlap);
        cfg.channels = channels;
        cfg.window = WIN_HFT144D;
        cfg.sample_rate = 48000.0;
        cfg.detrend_mean = true;
        cfg.average = AVG_NONE;
        cfg.vector = k.vector;
        Welch w{};
        const auto ti = std::chrono::steady_clock::now();
        const bool inited = welch_init(&w, &cfg);
        const double init_s = std::chrono::duration<double>(std::chrono::steady_clock::now() - ti).count();
        if (!inited) {
            std::printf("%u: welch_init failed\n", k.nfft);
            return 1;
        }
        // segments per run: enough for about 0.5 s at 6 ns per value and transform, at least 8
        const double est_ns = 6.0 * k.nfft * channels * (std::bit_width(k.nfft) - 1);
        const uint64_t segs = std::max<uint64_t>(8, static_cast<uint64_t>(0.5e9 / est_ns));
        const uint64_t frames = k.nfft + segs * cfg.hop;
        std::vector<float> x(frames * channels);
        uint64_t r = 0x9E3779B97F4A7C15ULL;
        for (float& v : x) {
            r = r * 6364136223846793005ULL + 1442695040888963407ULL;
            v = static_cast<float>((static_cast<double>(r >> 11) / 9007199254740992.0 - 0.5) * 0.667);
        }
        double t[5];
        uint64_t index = 0;
        for (double& tv : t) {
            welch_clear(&w);
            // fill the first segment untimed, so that every timed packet advances the hop grid
            uint64_t pos = 0;
            uint32_t added = 0;
            while (pos < k.nfft) {
                const uint64_t n = std::min<uint64_t>(packet, k.nfft - pos);
                added += welch_feed(&w, x.data() + pos * channels, n, index + pos);
                pos += n;
            }
            added = 0;
            const auto t0 = std::chrono::steady_clock::now();
            while (pos < frames) {
                const uint64_t n = std::min<uint64_t>(packet, frames - pos);
                added += welch_feed(&w, x.data() + pos * channels, n, index + pos);
                pos += n;
            }
            const double ns = std::chrono::duration<double, std::nano>(std::chrono::steady_clock::now() - t0).count();
            tv = ns / std::max<uint32_t>(added, 1);
            index += frames + 1000000;  // a gap: the next run starts a new segment
        }
        std::sort(t, t + 5);
        // the transforms alone: one per channel, on the same lengths, with a plan of the spectrum's kind
        FftRealD* f = fft_reald_create_reused(k.nfft);
        std::vector<double> in(k.nfft), out(k.nfft + 2), work(k.nfft);
        for (uint32_t i = 0; i < k.nfft; ++i) in[i] = x[i * channels];
        double tf[5];
        const uint64_t reps = std::max<uint64_t>(8, segs);
        for (double& tv : tf) {
            const auto t0 = std::chrono::steady_clock::now();
            for (uint64_t i = 0; i < reps; ++i)
                for (uint32_t c = 0; c < channels; ++c) fft_reald_forward(f, in.data(), out.data(), work.data());
            tv = std::chrono::duration<double, std::nano>(std::chrono::steady_clock::now() - t0).count() / reps;
        }
        std::sort(tf, tf + 5);
        std::printf("%u  %.5f  %d  %.3f  %.0f  %.0f  %.3f\n", k.nfft, k.overlap, k.vector ? 1 : 0, init_s, t[2], tf[2],
                    tf[2] / t[2]);
        std::fflush(stdout);
        fft_reald_destroy(f);
        welch_free(&w);
    }
    return 0;
}
