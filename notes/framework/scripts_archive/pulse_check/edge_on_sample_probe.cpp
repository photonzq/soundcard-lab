// A probe of the engine's band-limited square where an edge falls on a sample (plan Section 126.6): the real
// gen_add_wave and gen_render (engine/src/generator.cpp) at frequencies fs / N, so that every edge lies on a frame, with
// a pulse one frame wide (duty 1 / N) and a 50 % square. Each period of the output should repeat the same samples; the
// probe prints the samples around the first edges at 1000 Hz and counts, for N = 8 to 400, the periods among the first
// 2000 whose samples differ from the period after them by more than 1e-3. Build against engine_core:
//   g++ -O2 -std=c++17 -I engine/src edge_on_sample_probe.cpp <build>/libengine_core.a <its libraries> -o probe
#include <cmath>
#include <cstdio>
#include <vector>

#include "generator.h"

static std::vector<float> render(double f, double duty, uint32_t frames) {
    Generator g;
    gen_init(&g, 1, 48000);
    gen_add_wave(&g, 1, WAVE_SQUARE, f, 0.5, duty, 0.0, 0, UINT64_MAX, 0);
    std::vector<float> out(frames);
    for (uint32_t i = 0; i < frames; i += 4096) gen_render(&g, i, std::min<uint32_t>(4096, frames - i), &out[i]);
    gen_free(&g);
    return out;
}

int main() {
    std::vector<float> x = render(1000.0, 1.0 / 48.0, 400);
    std::printf("1000 Hz, a pulse one frame wide, A = 0.5: frames 0 to 3, 46 to 51, 94 to 99\n ");
    for (int n : {0, 1, 2, 3, 46, 47, 48, 49, 50, 51, 94, 95, 96, 97, 98, 99}) std::printf(" %d:%+.4f", n, x[n]);
    std::printf("\n");
    int total_bad_n = 0;
    for (double duty_kind : {0.0, 0.5}) {
        std::printf("%s: N with periods that differ (count of such periods among 2000)\n ",
                    duty_kind == 0.0 ? "pulse one frame wide" : "square of 50 %");
        int listed = 0;
        for (int N = 8; N <= 400; ++N) {
            if (duty_kind == 0.5 && N % 2) continue;
            const double f = 48000.0 / N, d = duty_kind == 0.0 ? 1.0 / N : 0.5;
            const int periods = 2000;
            std::vector<float> y = render(f, d, static_cast<uint32_t>((periods + 1) * N));
            int bad = 0;
            for (int p = 0; p < periods; ++p) {
                double worst = 0.0;
                for (int i = 0; i < N; ++i)
                    worst = std::max(worst, std::fabs(static_cast<double>(y[p * N + i]) - y[(p + 1) * N + i]));
                if (worst > 1e-3) ++bad;
            }
            if (bad > 0) {
                ++total_bad_n;
                if (listed++ < 40) std::printf(" N=%d:%d", N, bad);
            }
        }
        std::printf("\n");
    }
    std::printf("frequencies with differing periods: %d\n", total_bad_n);
    return 0;
}
