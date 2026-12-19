"""C13 (performance_review.md, "Suggested optimizations"): a filtered wave's preparation (gen_filter.cpp, prepare_wave)
evaluated the filter at every harmonic below 0.45 fs, K = floor(0.45 / f) in cycles per frame, while harmonic_value
plays at most kMaxCycleHarmonics (2047) a frame; at 1 Hz and 192 kHz that was 86 400 harmonics, 97.6 % of them never
played, and the conversion of K to 32 bits was undefined below 0.45 fs / 2^32 (a frequency the engine accepts), with
allocations of gigabytes long before. K is now capped at 2047 in double before the conversion. The phase-table path
caps n_coef the same way before evaluating H. Nothing played changes: only harmonic_value reads the coefficients, and
only the first min(n_coef, 2047, 0.45 / f) of them, each computed on its own. dsp_checks gains
check_gen_filter_wave_cap. Argument: the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        if s.count(a) != 1:
            sys.exit(f"{rel}: not found once: {a[:80]!r}")
        s = s.replace(a, b)
    p.write_bytes(s.replace("\n", eol).encode("utf-8"))
    print("edited", rel)


edit("engine/src/gen_filter.cpp", [
    ("""    const double kmax = 0.45 / fc;  // as harmonic_value limits it
    const uint32_t K = kmax < 1.0 ? 0u : static_cast<uint32_t>(kmax);""",
     """    const double kmax = 0.45 / fc;  // as harmonic_value limits it
    // and at most the kMaxCycleHarmonics harmonic_value plays a frame, capped in double before the conversion: a very
    // low frequency would otherwise ask for harmonics never played, gigabytes of them, or overflow 32 bits
    // (performance_review.md, "Suggested optimizations", C13)
    const uint32_t K = kmax < 1.0 ? 0u : kmax >= kMaxCycleHarmonics ? kMaxCycleHarmonics : static_cast<uint32_t>(kmax);"""),
    ("""    const uint64_t step = s->tone.step;
    const double fc = static_cast<double>(step) / kTwoTo64;
    const double kmax = fc > 0.0 ? 0.45 / fc : 0.0;
    for (uint32_t k = 1; k <= s->n_coef; ++k) {""",
     """    const uint64_t step = s->tone.step;
    const double fc = static_cast<double>(step) / kTwoTo64;
    const double kmax = fc > 0.0 ? 0.45 / fc : 0.0;
    if (s->n_coef > kMaxCycleHarmonics) s->n_coef = kMaxCycleHarmonics;  // never played beyond it (C13)
    for (uint32_t k = 1; k <= s->n_coef; ++k) {"""),
])

CHECK = r"""
// A filtered wave keeps at most the 2047 harmonics harmonic_value plays a frame (performance_review.md, "Suggested
// optimizations", C13): at 21 Hz all 1028 below 0.45 fs (0.45 x 48 000 / 21 = 1028.6), at 1 Hz 2047 of 21 600, at
// 1e-5 Hz 2047 of 2.16e9 (which asked for 34.6 GB before), and at 1e-6 Hz, where 2.16e10 does not fit 32 bits, 2047.
static void check_gen_filter_wave_cap() {
    std::printf("generator filter: a filtered wave keeps at most the harmonics it plays\n");
    GenFilter* F = gf_new(kGfSos, 3, nullptr, 0, kGfFir, 255);
    for (const auto& c : {std::pair<double, uint32_t>{21.0, 1028}, {1.0, 2047}, {1e-5, 2047}, {1e-6, 2047}}) {
        Generator g;
        gen_init(&g, 1, kFs);
        gen_add_wave(&g, 1, WAVE_SQUARE, c.first, 0.5, 0.5, 0.0, 0, UINT64_MAX, 480);
        const char* why = gf_prepare(F, &g.src[0], 480);
        char what[96];
        std::snprintf(what, sizeof(what), "square at %g Hz: built, harmonics kept", c.first);
        check(what, why == nullptr ? static_cast<double>(g.src[0].n_coef) : -1.0, c.second, 0);
        gen_free(&g);
    }
    std::free(F);
}
"""

edit("engine/diagnostics/dsp_checks.cpp", [
    ("""static void check_gen_filter_exact() {""",
     CHECK.lstrip("\n") + """
static void check_gen_filter_exact() {"""),
    ("""    check_gen_filter_exact();""",
     """    check_gen_filter_exact();
    check_gen_filter_wave_cap();"""),
])
