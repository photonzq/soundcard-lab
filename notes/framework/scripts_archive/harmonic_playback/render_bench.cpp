// The generator's harmonic playback timed through gen_render, as the render thread calls it (framework_plan.md, Section
// 133.4): a square's 4096-point table played by its harmonics at 192 kHz in blocks of 480 frames, 2 s of output, the
// best of two rounds, for one source at 100 Hz (864 harmonics a frame), one at 30 Hz (2047) and two at 30 Hz (4094
// before the budget, 2046 with it). Built against an engine_core library, the tree's before and after the fix, with the
// review's line (scripts_archive/opt_triage/opt_bench.sh):
//   g++ -O3 -DNDEBUG -std=c++20 -I<tree>/engine/src -o render_bench render_bench.cpp <build>/libengine_core.a
//       <build>/libengine_yyjson.a -lm -lpthread
// Prints, per case, the seconds for 2 s of output, the harmonics a frame and the time per harmonic and frame.
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <vector>

#include "generator.h"

static double now_s() {
    return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

static void run(const char* name, double f, int sources, double harmonics) {
    const uint32_t fs = 192000, block = 480, total = 2 * fs;
    std::vector<float> sq(4096), out(block);
    for (size_t i = 0; i < sq.size(); ++i) sq[i] = i < sq.size() / 2 ? 0.5f : -0.5f;
    Generator* g = new Generator();
    gen_init(g, 1, fs);
    for (int i = 0; i < sources; ++i) gen_add_table(g, 1, sq.data(), 4096, TABLE_HARMONIC, f, 0.25, 0, UINT64_MAX, 0);
    double best = 1e30;
    for (int r = 0; r < 2; ++r) {
        const double t0 = now_s();
        for (uint64_t b = 0; b < total; b += block)
            gen_render(g, static_cast<uint64_t>(r) * total + b, block, out.data());
        const double t = now_s() - t0;
        if (t < best) best = t;
    }
    gen_free(g);
    delete g;
    std::printf("%-34s %7.3f s for 2 s   %6.0f harmonics a frame   %6.3f ns a harmonic\n", name, best, harmonics,
                1e9 * best / (static_cast<double>(total) * harmonics));
}

int main(int argc, char** argv) {
    // argv[1]: the harmonics a frame of the two 30 Hz sources (4094 before the budget, 2046 with it)
    const double two = argc > 1 ? std::atof(argv[1]) : 4094.0;
    run("one square at 100 Hz", 100.0, 1, 864.0);
    run("one square at 30 Hz", 30.0, 1, 2047.0);
    run("two squares at 30 Hz", 30.0, 2, two);
    return 0;
}
