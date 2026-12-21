# engine/diagnostics/mod_checks.cpp, section 13 (plan Section 126.8): the edges-on-frames check first modulated a row of
# DC, which the modulation leaves alone, so that its output was constant and every period trivially equal; run against
# the code before the fix it still passed. It now modulates a carrier tone at 8 times the square's frequency in cosine
# phase, so that the carrier peaks at the frames where the square's edges fall, and checks that the output swings to
# the square's levels. Run from the repository root.
import pathlib

p = pathlib.Path("engine/diagnostics/mod_checks.cpp")
s = p.read_text(encoding="utf-8")
a = s.index("// Edges on frames (framework_plan.md, Section 126.6): a row of DC amplitude-modulated")
b = s.index("int main() {", a)
new = '''// Edges on frames (framework_plan.md, Section 126.6): a carrier at 8 f_m, in cosine phase so that it peaks at the
// frames where the square's edges fall, amplitude-modulated by its own square at f_m = fs / N, the band-limiting kernel
// in use, where N times the oscillator's step falls short of 2^64 by at most 1024, so that the first periods' rising
// edges lie a few phase units after their frames. Such an edge was put on its frame, the square a whole step off there;
// every period must now repeat the last one's samples. (A row of DC is not modulated, so a carrier is needed.)
static void edges_on_frames() {
    std::printf("13. AM by a square whose edges fall on frames: every period the same\\n");
    int found = 0;
    for (int N = 500; N < 4000 && found < 3; ++N) {
        const double fm = static_cast<double>(kFs) / N;
        const uint64_t step = nco_step(fm, kFs), r = uint64_t(0) - static_cast<uint64_t>(N) * step;
        if (r == 0 || r > 1024) continue;  // N steps short of 2^64 by 1 to 1024
        ++found;
        Generator* g = new_gen();
        const int n = gen_add_tone(g, 1, 8.0 * fm, kA, 0.5 * kPi, 0, UINT64_MAX, 0);
        g->src[n].slot = 0;
        ModSet s = am_set(AM_ON, MOD_SQUARE, 0.5, fm, 0.0, band_of(8.0 * fm));
        gen_mod_set(g, 0, &s, 0);
        const int periods = 40;
        const std::vector<float> y = render(g, static_cast<uint64_t>(periods + 1) * N);
        free_gen(g);
        double worst = 0.0, hi = 0.0;
        // from the second period on: the first holds the modulation's fade-in (480 frames, new_gen); the edges that
        // fell wrong lay in the first periods after it, at frame N and on
        for (int i = N; i < periods * N; ++i) {
            worst = std::max(worst, std::fabs(static_cast<double>(y[i]) - y[i + N]));
            hi = std::max(hi, std::fabs(static_cast<double>(y[i])));
        }
        // kA (1 + 0.5 s), s from -1 to 1: the carrier's peaks reach 1.5 kA where s = 1
        check("  the output reaches 1.5 times the carrier's amplitude, the square's upper level (1 = yes)",
              hi > 1.49 * kA ? 1 : 0, 1, 0);
        char name[128];
        std::snprintf(name, sizeof(name), "N = %d (%.4f Hz, %llu phase units short): largest change from one period to "
                      "the next (FS)", N, fm, static_cast<unsigned long long>(r));
        check(name, worst, 0.0, 1e-6);
    }
    check("frequencies found with edges a few phase units after their frames", found, 3, 0);
}

'''
s = s[:a] + new + s[b:]
p.write_text(s, encoding="utf-8", newline="")
print("mod_checks.cpp written")
