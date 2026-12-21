// A probe of amplitude modulation on a wave carrier (plan Section 129): the real gen_add_wave, gen_mod_attach,
// gen_mod_set and gen_render (engine/src/generator.cpp, gen_mod.cpp) play a band-limited 50 % square of 997 Hz and
// level 0.5 at 48 kHz on row 4, amplitude-modulated 100 % by the row's own sine of f_m with the band the gateway sends
// for a row with a carrier, 0.45 fs - fc (gateway/src/genmod.cpp, gm_command). For each f_m (and with no modulation)
// it renders 2.5 s and writes the last 48 000 frames, one second holding whole periods of every line, as float32 to
// <folder>/am_<f_m>.f32, which am_fold_lines.py reads. Build against engine_core, as probe_am_windows.cmd does.
// With the second argument `harmonic` the modulated wave is first made a harmonic table (gf_wave_harmonic), as the
// engine's code 88 does since the fix (engine/apps/engine_main.cpp, GEN_MOD_SET; plan Section 129), and the files are
// am_<f_m>_harmonic.f32; the unmodulated case is the same either way.
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

#include "gen_filter.h"
#include "gen_mod.h"
#include "generator.h"

static const uint32_t kFs = 48000;

static void play(const char* folder, double fm, bool harmonic) {
    Generator* g = new Generator;
    gen_init(g, 1, kFs);
    gen_mod_attach(g, 480);
    const int n = gen_add_wave(g, 1, WAVE_SQUARE, 997.0, 0.5, 0.5, 0.0, 0, UINT64_MAX, 480);
    g->src[n].slot = 4;  // a source's row (rows 4 to 11), where code 88 rebuilds a wave
    if (harmonic && fm > 0.0) {
        if (const char* why = gf_wave_harmonic(nullptr, &g->src[n])) std::printf("not a harmonic table: %s\n", why);
    }
    if (fm > 0.0) {
        ModSet s = {};
        s.am.kind = AM_ON;
        s.am.from = MOD_OWN;
        s.am.shape = MOD_SINE;
        s.am.depth = 1.0;
        s.am.freq = fm;
        s.am.phase = 0.0;
        s.am.band = 0.45 * kFs - 997.0;
        gen_mod_set(g, 4, &s, 0);
    }
    const uint64_t total = 120000;  // 2.5 s; the last 48 000 frames are kept
    std::vector<float> out(total, 0.0f);
    for (uint64_t i = 0; i < total; i += 480) gen_render(g, i, 480, out.data() + i);
    gen_free(g);
    delete g;
    const std::string path = std::string(folder) + "/am_" + std::to_string(static_cast<int>(fm)) +
                             (harmonic ? "_harmonic" : "") + ".f32";
    FILE* f = std::fopen(path.c_str(), "wb");
    if (!f) {
        std::printf("cannot write %s\n", path.c_str());
        return;
    }
    std::fwrite(out.data() + (total - kFs), sizeof(float), kFs, f);
    std::fclose(f);
    std::printf("wrote %s\n", path.c_str());
}

int main(int argc, char** argv) {
    const char* folder = argc > 1 ? argv[1] : ".";
    const bool harmonic = argc > 2 && std::strcmp(argv[2], "harmonic") == 0;
    for (double fm : {0.0, 1000.0, 3001.0, 5003.0, 10007.0}) play(folder, fm, harmonic);
    return 0;
}
