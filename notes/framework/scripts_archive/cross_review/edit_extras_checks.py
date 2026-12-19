"""One-off edit of engine/diagnostics/spectrum_extras_checks.cpp after the review of the cross-spectrum
(framework_plan.md, Section 101): three groups of checks.

 6. One signal on both channels (white noise whose level changes from segment to segment, and a tone whose phase
    changes) reads 1 at lag 0 in the plain correlation in every averaging mode: linear, exponential, Peak hold, None and
    the vector average, linear and exponential; at an even and an odd length.
 7. The equivalent count with overlapping segments against q = sum_i sum_k v_i v_k OC(t_k - t_i)^2 written out from the
    weights the average gives its segments and the window: Hann, HFT144D and the rectangular window, overlaps of 50 to
    96.875 %, linear and exponential averages; without overlap exactly the count; with a hold in the middle; and the
    vector average's segments, each after a break, counted independent.
 8. Two independent white noises: the mean over the bins of |G_ab|^2 over that of P_a P_b, times the equivalent count,
    is 1 within the scatter of 8 trials, at 50 and 96.875 % overlap.

Also updates the file's opening list. Argument: the path of spectrum_extras_checks.cpp.
"""
import sys

p = sys.argv[1]
t = open(p, encoding="utf-8", newline="").read()
crlf = "\r\n" in t
t = t.replace("\r\n", "\n")


def sub(old, new):
    global t
    if t.count(old) != 1:
        sys.exit(f"expected one of {old[:70]!r}, found {t.count(old)}")
    t = t.replace(old, new)


sub("""//  5. Channel b inverted (plan Section 85.6): both correlations read -1 at the true lag; with channel b taken with the
//     opposite sign the peak is at the lag with height 1; the cross-spectrum is exactly the negative; Off drops it.
""", """//  5. Channel b inverted (plan Section 85.6): both correlations read -1 at the true lag; with channel b taken with the
//     opposite sign the peak is at the lag with height 1; the cross-spectrum is exactly the negative; Off drops it.
//  6. One signal on both channels, its level and phase changing from segment to segment, reads 1 at lag 0 in the plain
//     correlation in every averaging mode, Peak hold and the vector average included, at an even and an odd length
//     (plan Section 101).
//  7. The equivalent count with overlapping segments against q = sum_i sum_k v_i v_k OC(t_k - t_i)^2 written out from
//     the weights and the window (plan Sections 84.4 and 101); without overlap exactly the count; with a hold; the
//     vector average's segments, each after a break, counted independent.
//  8. Two independent white noises: the averaged cross-spectrum's power over the channels' falls as 1/M, M the
//     equivalent count, at 50 and 96.875 % overlap.
""")

sub("""#include <cmath>
#include <cstdint>
#include <cstdio>
""", """#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
""")

NEW = r'''    std::printf("6. one signal on both channels reads 1 at lag 0 in the plain correlation, in every mode\n");
    {
        // Each segment holds white noise at a level that changes from segment to segment and a tone whose phase
        // changes, the same on both channels: the power rows of Peak hold (each bin's largest value) and of the vector
        // average (the power of the complex mean) then differ from the mean of the products.
        struct Mode {
            const char* name;
            AverageMode avg;
            bool vector;
            uint32_t count;
        };
        const Mode modes[] = {{"linear", AVG_LINEAR, false, 0},
                              {"exponential, N = 4", AVG_EXPONENTIAL, false, 4},
                              {"Peak hold", AVG_PEAK_HOLD, false, 0},
                              {"None", AVG_NONE, false, 0},
                              {"vector, linear", AVG_LINEAR, true, 0},
                              {"vector, exponential, N = 4", AVG_EXPONENTIAL, true, 4}};
        for (uint32_t n : {1024u, 1001u}) {
            for (const Mode& md : modes) {
                WelchConfig c = {};
                c.nfft = n;
                c.hop = n;
                c.channels = 2;
                c.window = WIN_HANN;
                c.sample_rate = 48000.0;
                c.detrend_mean = true;
                c.average = md.avg;
                c.average_count = md.count;
                c.vector = md.vector;
                Welch w;
                welch_init(&w, &c);
                welch_set_cross(&w, CROSS_CORRELATION, 0, 1);
                std::mt19937_64 rng(17);
                std::normal_distribution<double> g(0.0, 0.05);
                std::vector<float> seg(2 * size_t{n});
                for (int k = 0; k < 12; ++k) {
                    const double level = 1.0 + 0.8 * std::sin(1.3 * k), phase = 2.1 * k;
                    for (uint32_t i = 0; i < n; ++i) {
                        const double v = level * g(rng) + 0.3 * std::sin(2.0 * 3.14159265358979323846 * 50.0 * i / n + phase);
                        seg[2 * i] = seg[2 * i + 1] = static_cast<float>(v);
                    }
                    if (md.vector) {  // as live.cpp feeds a triggered segment
                        welch_break(&w);
                        welch_set_shift(&w, 0.0);
                    }
                    welch_feed(&w, seg.data(), n, static_cast<uint64_t>(k) * n);
                }
                std::vector<double> r(welch_bins(&w));
                welch_correlation(&w, false, r.data());
                check("N = " + std::to_string(n) + ", " + md.name + ": the value at lag 0", r[n / 4], 1.0, 1e-9);
                welch_free(&w);
            }
        }
    }
    std::printf("7. the equivalent count with overlapping segments, against the weights and the window directly\n");
    {
        const uint32_t n = 1024;
        // q = sum_i sum_k v_i v_k OC(t_k - t_i)^2, OC(s) = sum_j w[j] w[j + s] / sum_j w[j]^2 over the j where both lie
        // in the segment, written out from the weights the average gives the segments it holds
        auto direct = [n](WindowKind win, const std::vector<double>& v, const std::vector<uint64_t>& t) {
            std::vector<double> wd(n);
            window_fill_d(win, n, wd.data());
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
        // the weights after each segment enters: 1/(m + 1) for the mean, 1/N once the exponential has N segments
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
            WindowKind win;
            uint32_t hop;
            AverageMode avg;
            uint32_t count;
        };
        const Case cases[] = {{"Hann, 50 %, linear", WIN_HANN, 512, AVG_LINEAR, 0},
                              {"Hann, 96.875 %, linear", WIN_HANN, 32, AVG_LINEAR, 0},
                              {"HFT144D, 96.875 %, linear", WIN_HFT144D, 32, AVG_LINEAR, 0},
                              {"rectangular, 96.875 %, linear", WIN_RECT, 32, AVG_LINEAR, 0},
                              {"Hann, 87.5 %, exponential, N = 8", WIN_HANN, 128, AVG_EXPONENTIAL, 8},
                              {"HFT144D, 96.875 %, exponential, N = 16", WIN_HFT144D, 32, AVG_EXPONENTIAL, 16}};
        const size_t m = 60;
        for (const Case& cs : cases) {
            WelchConfig c = {n, cs.hop, 1, cs.win, 48000.0, true, cs.avg, cs.count};
            Welch w;
            welch_init(&w, &c);
            const size_t frames = (m - 1) * cs.hop + n;
            std::vector<float> x(frames, 0.01f);
            welch_feed(&w, x.data(), frames, 0);
            std::vector<uint64_t> t(m);
            for (size_t i = 0; i < m; ++i) t[i] = i * cs.hop;
            const double want = direct(cs.win, weights(cs.avg, cs.count, m), t), got = welch_equivalent_segments(&w);
            check(std::string(cs.name) + ", 60 segments: equivalent count", got, want, 1e-9 * want);
            welch_free(&w);
        }
        {  // without overlap, exactly the count, as before
            WelchConfig c = {n, n, 1, WIN_HANN, 48000.0, true, AVG_LINEAR, 0};
            Welch w;
            welch_init(&w, &c);
            std::vector<float> x(size_t{n} * 49, 0.01f);
            welch_feed(&w, x.data(), x.size(), 0);
            check("Hann, no overlap, 49 segments: equivalent count", welch_equivalent_segments(&w), 49.0, 0.0);
            welch_free(&w);
        }
        {  // a hold in the middle: segments 20 to 29 of the hop grid are formed but not added
            WelchConfig c = {n, 256, 1, WIN_HANN, 48000.0, true, AVG_LINEAR, 0};
            Welch w;
            welch_init(&w, &c);
            const size_t frames = 59 * 256 + n;
            std::vector<float> x(frames, 0.01f);
            std::vector<uint64_t> t;
            size_t fed = 0;
            for (size_t i = 0; i < 60; ++i) {  // feed segment by segment, so that the hold falls where it should
                const size_t end = i * 256 + n;
                welch_hold(&w, i >= 20 && i < 30);
                welch_feed(&w, x.data() + fed, end - fed, fed);
                fed = end;
                if (!(i >= 20 && i < 30)) t.push_back(i * 256);
            }
            const double want = direct(WIN_HANN, weights(AVG_LINEAR, 0, t.size()), t);
            check("Hann, 75 %, a hold of 10 segments in the middle: equivalent count", welch_equivalent_segments(&w), want,
                  1e-9 * want);
            check("... segments in the average", static_cast<double>(w.segments), 50.0, 0.0);
            welch_free(&w);
        }
        {  // the vector average: each segment after a break, as live.cpp feeds triggered segments; they overlap by half
            WelchConfig c = {n, n, 1, WIN_HANN, 48000.0, true, AVG_LINEAR, 0};
            c.vector = true;
            Welch w;
            welch_init(&w, &c);
            std::vector<float> x(size_t{n} * 40, 0.01f);
            for (uint64_t k = 0; k < 30; ++k) {
                welch_break(&w);
                welch_set_shift(&w, 0.0);
                welch_feed(&w, x.data() + k * (n / 2), n, k * (n / 2));
            }
            check("vector average, 30 triggered segments overlapping by half: counted independent", welch_equivalent_segments(&w),
                  30.0, 0.0);
            welch_free(&w);
        }
    }
    std::printf("8. two independent noises: the averaged cross-spectrum's power over the channels' falls as 1/M\n");
    {
        struct Case {
            const char* name;
            WindowKind win;
            uint32_t hop;
        };
        const uint32_t n = 1024;
        const Case cases[] = {{"Hann, 50 %", WIN_HANN, 512},
                              {"Hann, 96.875 %", WIN_HANN, 32},
                              {"HFT144D, 96.875 %", WIN_HFT144D, 32},
                              {"rectangular, 96.875 %", WIN_RECT, 32}};
        for (const Case& cs : cases) {
            double ratio = 0.0, mm = 0.0;
            const int trials = 8;
            for (int trial = 0; trial < trials; ++trial) {
                WelchConfig c = {n, cs.hop, 2, cs.win, 48000.0, true, AVG_LINEAR, 0};
                Welch w;
                welch_init(&w, &c);
                welch_set_cross(&w, CROSS_MAGNITUDE, 0, 1);
                std::mt19937_64 rng(1000 + trial);
                std::normal_distribution<double> g(0.0, 0.1);
                const size_t frames = 99 * size_t{cs.hop} + n;  // 100 segments
                std::vector<float> x(2 * frames);
                for (float& v : x) v = static_cast<float>(g(rng));
                welch_feed(&w, x.data(), frames, 0);
                const uint32_t bins = welch_bins(&w);
                std::vector<double> gab(2 * size_t{bins}), pa(bins), pb(bins);
                welch_cross(&w, false, gab.data());
                welch_power(&w, 0, pa.data());
                welch_power(&w, 1, pb.data());
                double num = 0.0, den = 0.0;
                for (uint32_t k = 8; k + 8 < bins; ++k) {  // away from 0 Hz (the mean removed) and Nyquist
                    num += gab[2 * k] * gab[2 * k] + gab[2 * k + 1] * gab[2 * k + 1];
                    den += pa[k] * pb[k];
                }
                ratio += num / den / trials;
                mm = welch_equivalent_segments(&w);
                welch_free(&w);
            }
            check(std::string(cs.name) + ", 100 segments: mean |G|^2 / mean P_a P_b times M (M = " +
                      std::to_string(mm).substr(0, 6) + ", counted independent 100)",
                  ratio * mm, 1.0, 0.15);
        }
    }
    std::printf("%d checks, %d failed\n", g_checks, g_failures);
'''

sub("""    std::printf("%d checks, %d failed\\n", g_checks, g_failures);
""", NEW)

if crlf:
    t = t.replace("\n", "\r\n")
open(p, "w", encoding="utf-8", newline="").write(t)
print("spectrum_extras_checks.cpp edited")
