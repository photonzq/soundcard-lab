// Checks of the histogram of the samples (histogram.h; interfaces.md, Section 29; framework plan, Section 42): the bins'
// edges worked out by hand, a ramp spread evenly over the range, a sine over whole periods (its statistics exact and its
// counts against the arcsine distribution), a square wave, Gaussian noise within its sampling tolerance, the samples
// below and above the range and at full scale, blocks combined against one pass, the last second, the message's layout
// and the settings refused. Each check prints ok or FAIL, its name, value, reference, error and tolerance.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

#include "histogram.h"

static int g_failed = 0, g_count = 0;

static void check(const std::string& name, double value, double reference, double tol) {
    const double err = std::fabs(value - reference);
    const bool ok = err <= tol || (std::isnan(value) && std::isnan(reference));
    ++g_count;
    if (!ok) ++g_failed;
    std::printf("  %s %s: value %.10g, reference %.10g, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL", name.c_str(),
                value, reference, err, tol);
}

static const double kPi = 3.14159265358979323846;

static void feed(HistAccum* h, const std::vector<sample_t>& x) {
    if (h->channels == 0) {  // settings refused: the checks that follow fail instead of dividing by zero
        check("the accumulator was set (1 = yes)", 0, 1, 0);
        return;
    }
    hist_add(h, x.data(), x.size() / h->channels, h->channels);
}

int main() {
    std::setvbuf(stdout, nullptr, _IONBF, 0);  // every line out before a crash
    std::printf("the bins' edges (range -1 to 1 FS, 4 bins of 0.5)\n");
    int where = 0;
    check("x = -1, the range's low end: bin 0", hist_bin(-1.0, -1, 1, 4, &where), 0, 0);
    check("x = -0.5: bin 1", hist_bin(-0.5, -1, 1, 4, &where), 1, 0);
    check("x = 0: bin 2", hist_bin(0.0, -1, 1, 4, &where), 2, 0);
    check("x = 1, the range's high end: the last bin, 3", hist_bin(1.0, -1, 1, 4, &where), 3, 0);
    check("  and inside the range (0 = inside)", where, 0, 0);
    hist_bin(1.0000001, -1, 1, 4, &where);
    check("x = 1.0000001: above the range (1 = above)", where, 1, 0);
    hist_bin(-1.0000001, -1, 1, 4, &where);
    check("x = -1.0000001: below the range (-1 = below)", where, -1, 0);

    std::printf("a ramp spread evenly: 256 bins of 1000 samples each\n");
    {
        HistAccum h;
        hist_init(&h, 1, 256, -1.0, 1.0, 0.0, 48000.0);
        const size_t N = 256000;
        std::vector<sample_t> x(N);
        for (size_t i = 0; i < N; ++i) x[i] = static_cast<sample_t>(-1.0 + (i + 0.5) * 2.0 / N);
        feed(&h, x);
        HistBlock s;
        hist_snapshot(&h, &s);
        double lo = 1e300, hi = -1e300;
        for (uint32_t k = 0; k < 256; ++k) {
            lo = std::min(lo, s.counts[k]);
            hi = std::max(hi, s.counts[k]);
        }
        check("the fewest samples in a bin", lo, 1000, 0);
        check("the most samples in a bin", hi, 1000, 0);
        const HistStats st = hist_stats(s, 0);
        // N points spread evenly over a width of 2: sigma^2 = (4/12)(1 - 1/N^2), excess kurtosis -1.2 (N^2+1)/(N^2-1)
        check("deviation, w / sqrt(12)", st.sd, 2.0 / std::sqrt(12.0), 1e-6);
        check("excess kurtosis, -1.2", st.exkurt, -1.2, 1e-5);
        check("skewness, 0", st.skew, 0.0, 1e-5);
    }

    std::printf("a sine of amplitude 0.5 over 100 whole periods of 480 frames, 64 bins over full scale\n");
    {
        HistAccum h;
        hist_init(&h, 1, 64, -1.0, 1.0, 0.0, 48000.0);
        const size_t P = 480, N = 100 * P;
        const double A = 0.5;
        std::vector<sample_t> x(N);
        for (size_t i = 0; i < N; ++i) x[i] = static_cast<sample_t>(A * std::sin(2 * kPi * i / P + 0.3));
        feed(&h, x);
        HistBlock s;
        hist_snapshot(&h, &s);
        const HistStats st = hist_stats(s, 0);
        check("mean, 0", st.mean, 0.0, 1e-7);
        check("deviation, A / sqrt(2)", st.sd, A / std::sqrt(2.0), 1e-7);
        check("RMS, A / sqrt(2)", st.rms, A / std::sqrt(2.0), 1e-7);
        check("skewness, 0", st.skew, 0.0, 1e-6);
        check("excess kurtosis, -1.5", st.exkurt, -1.5, 1e-6);
        check("largest sample, A (float)", st.max, A, 1e-6);
        // the arcsine distribution: a bin from a to b holds N (asin(b/A) - asin(a/A)) / pi, within a sample or two per
        // period at its edges
        double worst = 0, worst_ref = 0;
        uint32_t worst_k = 0;
        for (uint32_t k = 0; k < 64; ++k) {
            const double a = std::max(-A, -1.0 + k / 32.0), b = std::min(A, -1.0 + (k + 1) / 32.0);
            const double ref = b > a ? N * (std::asin(b / A) - std::asin(a / A)) / kPi : 0.0;
            if (std::fabs(s.counts[k] - ref) > std::fabs(worst - worst_ref)) {
                worst = s.counts[k];
                worst_ref = ref;
                worst_k = k;
            }
        }
        check("the bin farthest from the arcsine distribution (bin " + std::to_string(worst_k) + "), samples", worst,
              worst_ref, 2.0 * 100);
        check("the bins beyond 0.5 hold nothing (bin 0)", s.counts[0], 0, 0);
    }

    std::printf("a square wave of +-0.25, 1000 periods of 2 x 24 frames\n");
    {
        HistAccum h;
        hist_init(&h, 1, 64, -1.0, 1.0, 0.0, 48000.0);
        std::vector<sample_t> x(48000);
        for (size_t i = 0; i < x.size(); ++i) x[i] = (i / 24) % 2 ? -0.25f : 0.25f;
        feed(&h, x);
        HistBlock s;
        hist_snapshot(&h, &s);
        const HistStats st = hist_stats(s, 0);
        check("deviation, A", st.sd, 0.25, 1e-12);
        check("excess kurtosis, -2", st.exkurt, -2.0, 1e-9);
        check("skewness, 0", st.skew, 0.0, 1e-9);
    }

    std::printf("Gaussian noise of deviation 0.1, 10^6 samples (Box-Muller from a linear congruential generator)\n");
    {
        HistAccum h;
        hist_init(&h, 1, 256, -1.0, 1.0, 0.0, 48000.0);
        const size_t N = 1000000;
        std::vector<sample_t> x(N);
        uint64_t st64 = 88172645463325252ull;
        auto uni = [&st64]() {
            st64 = st64 * 6364136223846793005ull + 1442695040888963407ull;
            return ((st64 >> 11) + 0.5) / 9007199254740992.0;
        };
        for (size_t i = 0; i + 1 < N; i += 2) {
            const double r = std::sqrt(-2.0 * std::log(uni())), th = 2 * kPi * uni();
            x[i] = static_cast<sample_t>(0.1 * r * std::cos(th));
            x[i + 1] = static_cast<sample_t>(0.1 * r * std::sin(th));
        }
        feed(&h, x);
        HistBlock s;
        hist_snapshot(&h, &s);
        const HistStats st = hist_stats(s, 0);
        const double n = static_cast<double>(N);
        check("mean, 0 (within 3 sigma / sqrt(N))", st.mean, 0.0, 3 * 0.1 / std::sqrt(n));
        check("deviation, 0.1 (within 3 sigma / sqrt(2N))", st.sd, 0.1, 3 * 0.1 / std::sqrt(2 * n));
        check("skewness, 0 (within 3 sqrt(6/N))", st.skew, 0.0, 3 * std::sqrt(6.0 / n));
        check("excess kurtosis, 0 (within 3 sqrt(24/N))", st.exkurt, 0.0, 3 * std::sqrt(24.0 / n));
    }

    std::printf("samples outside the range -0.5 to 0.5 and at full scale\n");
    {
        HistAccum h;
        hist_init(&h, 1, 64, -0.5, 0.5, 0.0, 48000.0);
        feed(&h, {1.5f, -1.5f, 1.0f, -1.0f, 0.5f, -0.5f, 0.0f, 0.75f});
        HistBlock s;
        hist_snapshot(&h, &s);
        double inside = 0;
        for (double c : s.counts) inside += c;
        check("below the range (-1.5, -1)", s.below[0], 2, 0);
        check("above the range (1.5, 1, 0.75)", s.above[0], 3, 0);
        check("in the range (0.5, -0.5, 0)", inside, 3, 0);
        check("at or beyond full scale (1.5, -1.5, 1, -1)", s.full_scale[0], 4, 0);
        check("the moments count them all", s.mom[0].n, 8, 0);
    }

    std::printf("blocks combined against one pass, two channels, 4800 frames per block\n");
    {
        HistAccum h;
        hist_init(&h, 2, 128, -1.0, 1.0, 0.0, 48000.0);
        std::vector<sample_t> x(2 * 100000);
        uint32_t r = 12345;
        for (size_t i = 0; i < x.size(); ++i) {
            r = r * 1664525u + 1013904223u;
            const double u = (r >> 8) / 16777216.0;
            x[i] = static_cast<sample_t>((i % 2 ? 0.3 : -0.2) + 0.4 * u * u * u);  // skewed, with an offset
        }
        feed(&h, x);
        HistBlock s;
        hist_snapshot(&h, &s);
        for (uint32_t c = 0; c < 2; ++c) {
            HistMoments one;
            for (size_t i = c; i < x.size(); i += 2) hist_moments_add(&one, x[i]);
            const HistMoments& m = s.mom[c];
            const std::string ch = "channel " + std::to_string(c + 1) + ": ";
            check(ch + "mean, blocks against one pass (relative)", m.mean / one.mean, 1.0, 1e-12);
            check(ch + "M2 (relative)", m.m2 / one.m2, 1.0, 1e-12);
            check(ch + "M3 (relative)", m.m3 / one.m3, 1.0, 1e-10);
            check(ch + "M4 (relative)", m.m4 / one.m4, 1.0, 1e-12);
        }
    }

    std::printf("the last second: rate 100, blocks of 10 frames, 25 blocks of the values 0, 0.01, ..., 0.24\n");
    {
        HistAccum h;
        hist_init(&h, 1, 64, -1.0, 1.0, 1.0, 100.0);
        std::vector<sample_t> x;
        for (int b = 0; b < 25; ++b)
            for (int i = 0; i < 10; ++i) x.push_back(static_cast<sample_t>(b / 100.0));
        feed(&h, x);
        HistBlock s;
        hist_snapshot(&h, &s);
        check("frames held, the newest 10 blocks", static_cast<double>(s.frames), 100, 0);
        check("their mean, of 0.15 to 0.24", s.mom[0].mean, 0.195, 1e-7);
        check("the smallest held, 0.15", s.mom[0].min, 0.15, 1e-7);
    }

    std::printf("the message (interfaces.md, Section 29): 2 channels of 64 bins, held, seq 7\n");
    {
        HistAccum h;
        hist_init(&h, 2, 64, -0.5, 0.5, 0.0, 48000.0);
        feed(&h, {0.1f, -0.2f, 0.3f, -0.4f});
        HistBlock s;
        hist_snapshot(&h, &s);
        const std::string m = hist_message(&h, s, 7.0, true);
        check("length, 32 + 48 + 2 x 12 x 8 + 2 x 64 x 8 bytes", static_cast<double>(m.size()),
              32 + 48 + 2 * 12 * 8 + 2 * 64 * 8, 0);
        uint32_t u[4];
        double f[2];
        std::memcpy(u, m.data(), 16);
        std::memcpy(f, m.data() + 16, 16);
        check("kind", u[0], 8, 0);
        check("channels", u[1], 2, 0);
        check("points, the bins", u[2], 64, 0);
        check("flags, bit 0 held", u[3], 1, 0);
        check("x0, the range's low end", f[0], -0.5, 0);
        check("dx, the bin width", f[1], 1.0 / 64, 0);
        double seq, n1, mean2;
        std::memcpy(&seq, m.data() + 32, 8);
        std::memcpy(&n1, m.data() + 80, 8);
        std::memcpy(&mean2, m.data() + 80 + 12 * 8 + 8, 8);
        check("seq", seq, 7, 0);
        check("channel 1's samples", n1, 2, 0);
        check("channel 2's mean, (-0.2 - 0.4) / 2", mean2, -0.3, 1e-7);
        double c0;  // channel 1's bin of 0.1: floor((0.1 + 0.5) 64) = 38
        std::memcpy(&c0, m.data() + 80 + 2 * 12 * 8 + 38 * 8, 8);
        check("channel 1's count in bin 38 (x = 0.1)", c0, 1, 0);
    }

    std::printf("settings refused\n");
    {
        HistAccum h;
        check("no bins (1 = refused)", hist_init(&h, 1, 0, -1, 1, 0, 48000) ? 0 : 1, 1, 0);
        check("low end above the high end", hist_init(&h, 1, 256, 0.5, 0.2, 0, 48000) ? 0 : 1, 1, 0);
        check("a range beyond full scale", hist_init(&h, 1, 256, -2, 1, 0, 48000) ? 0 : 1, 1, 0);
        check("a time below 0 s", hist_init(&h, 1, 256, -1, 1, -1, 48000) ? 0 : 1, 1, 0);
        check("65536 bins over a day on 16 channels: blocks over 512 MB", hist_init(&h, 16, 65536, -1, 1, 86400, 48000)
              ? 0 : 1, 1, 0);
        check("good settings accepted (1 = accepted)", hist_init(&h, 1, 256, -1, 1, 10, 48000) ? 1 : 0, 1, 0);
    }

    std::printf("any number of bins and any time (plan Section 57)\n");
    {
        HistAccum h;
        check("100 bins, not a power of two (1 = accepted)", hist_init(&h, 1, 100, -1, 1, 0, 48000) ? 1 : 0, 1, 0);
        check("8192 bins (1 = accepted)", hist_init(&h, 1, 8192, -1, 1, 0, 48000) ? 1 : 0, 1, 0);
        check("the last 5 s (1 = accepted)", hist_init(&h, 1, 256, -1, 1, 5, 48000) ? 1 : 0, 1, 0);
        check("  its blocks: 50 of 0.1 s", static_cast<double>(h.ring.size()), 50, 0);
        check("the last hour (1 = accepted)", hist_init(&h, 2, 1024, -1, 1, 3600, 48000) ? 1 : 0, 1, 0);
        check("  its blocks: 100", static_cast<double>(h.ring.size()), 100, 0);
        check("  each 36 s long (frames)", static_cast<double>(h.block_frames), 36.0 * 48000, 0);
    }

    std::printf("%d of %d checks failed\n", g_failed, g_count);
    return g_failed ? 1 : 0;
}
