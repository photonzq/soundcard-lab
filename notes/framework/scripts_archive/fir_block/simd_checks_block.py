"""simd_checks: the FIR over blocks (plan Section 71): each kind against its exact reference at many lengths and block
sizes, the same output however a stream is cut into blocks, and its timings beside the dot product's; the
diagnostics' CMake compiles simd_checks.cpp and dsp_checks.cpp (and gen_filter.cpp in the engine) with
-ffp-contract=off outside MSVC, so that the references are the arithmetic as written. Run once from the root."""
from pathlib import Path


def edit(rel, pairs):
    p = Path(rel)
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        assert s.count(a) == 1, (rel, s.count(a), a[:70])
        s = s.replace(a, b)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)


CHECK = r'''
// vk_fir_block (plan Section 71): every kind against its exact reference at lengths 0 to 40 and longer ones and at
// block sizes around each group's width, x placed after a history of 4100 values. The kinds without fused multiply-add
// must give the plain loop's values exactly, the kinds with it the chain of std::fma in tap order exactly. And the
// kind chosen gives the same outputs for a stream however it is cut into blocks.
static void check_fir_block() {
    const size_t H = 4100;
    std::vector<double> h(4100), x(H + 2000);
    uint64_t r = 192837465;
    for (auto* v : {&h, &x})
        for (double& e : *v) {
            r = r * 6364136223846793005ULL + 1442695040888963407ULL;
            e = static_cast<double>(static_cast<int64_t>(r >> 11)) / 9007199254740992.0 - 0.5;
        }
    std::vector<uint32_t> lengths;
    for (uint32_t L = 0; L <= 40; ++L) lengths.push_back(L);
    for (uint32_t L : {63u, 64u, 65u, 127u, 128u, 129u, 255u, 256u, 1023u, 1024u, 4095u}) lengths.push_back(L);
    const uint32_t sizes[] = {0, 1, 2, 3, 4, 5, 7, 15, 16, 17, 31, 32, 33, 63, 64, 65, 100, 257};
    std::vector<double> y(300), ref(300);
    int kinds = 0;
    size_t cases = 0;
    for (auto kind : {VKF_SCALAR, VKF_SSE2, VKF_AVX, VKF_AVX_FMA, VKF_NEON}) {
        if (!vk_fir_block_kind(kind, h.data(), 1, x.data() + H, y.data(), 1)) continue;
        ++kinds;
        const bool fused = kind == VKF_AVX_FMA || kind == VKF_NEON;
        for (uint32_t L : lengths)
            for (uint32_t n : sizes) {
                const double* xb = x.data() + H;
                for (uint32_t j = 0; j < n; ++j) {
                    double s = 0.0;
                    for (uint32_t k = 0; k < L; ++k) s = fused ? std::fma(h[k], *(xb + j - k), s) : s + h[k] * *(xb + j - k);
                    ref[j] = s;
                }
                std::fill(y.begin(), y.end(), -1.0);
                require(vk_fir_block_kind(kind, h.data(), L, xb, y.data(), n), "FIR block");
                for (uint32_t j = 0; j < n; ++j)
                    require(y[j] == ref[j], fused ? "fused kind equals the std::fma chain in tap order"
                                                  : "kind equals the plain loop in tap order");
                require(y[n] == -1.0, "nothing written past the block");
                ++cases;
            }
    }
    // a stream of 1500 outputs at once and cut into blocks of 1, 7, 31, 32, 33 and 257 frames
    for (uint32_t L : {31u, 255u, 1023u}) {
        std::vector<double> whole(1500), cut(1500);
        vk_fir_block(h.data(), L, x.data() + H, whole.data(), 1500);
        const uint32_t pieces[] = {1, 7, 31, 32, 33, 257};
        for (uint32_t done = 0, c = 0; done < 1500; ++c) {
            const uint32_t m = std::min(pieces[c % 6], 1500u - done);
            vk_fir_block(h.data(), L, x.data() + H + done, cut.data() + done, m);
            done += m;
        }
        require(whole == cut, "the same outputs however the stream is cut");
    }
    std::printf("FIR over blocks: %d kinds, %zu cases exact; this processor uses %s\n", kinds, cases,
                vk_fir_name(vk_fir_best()));
}
'''

TIMING = r'''
    // the FIR over blocks (plan Section 71): 4096 outputs in blocks of 256, as the filters run it
    for (uint32_t taps : {31u, 255u, 1023u, 4095u}) {
        std::vector<double> sig(taps + 4096), t(taps), y(4096);
        for (size_t i = 0; i < sig.size(); ++i) sig[i] = std::sin(0.001 * static_cast<double>(i));
        for (uint32_t i = 0; i < taps; ++i) t[i] = 1.0 / taps;
        for (auto kind : {VKF_SCALAR, VKF_SSE2, VKF_AVX, VKF_AVX_FMA, VKF_NEON}) {
            if (!vk_fir_block_kind(kind, t.data(), taps, sig.data() + taps, y.data(), 1)) continue;
            double acc = 0.0;
            const auto run = [&] {
                for (uint32_t b = 0; b < 4096; b += 256) vk_fir_block_kind(kind, t.data(), taps, sig.data() + taps + b,
                                                                            y.data() + b, 256);
                acc += y[4095];
            };
            const double fir_ns = ns_per(64, run) / 4096;
            std::printf("FIR block of %4u taps, %-13s: %8.2f ns/frame, %6.2f%% of one core at 48 kHz, %6.2f%% at "
                        "192 kHz (checksum %.6g)\n", taps, vk_fir_name(kind), fir_ns, fir_ns * 0.0048, fir_ns * 0.0192,
                        acc);
        }
    }
'''

edit("engine/diagnostics/simd_checks.cpp", [
    ("""template<class F> static double ns_per(size_t iterations, F fn) {""", CHECK.lstrip("\n") + "\ntemplate<class F> static double ns_per(size_t iterations, F fn) {"),
    ("""    LockinBank bank{};
    lockin_init(&bank, 192000, 1);""", TIMING.lstrip("\n") + "\n    LockinBank bank{};\n    lockin_init(&bank, 192000, 1);"),
    ("""    check_dot();
    std::puts("SIMD checks passed");""", """    check_dot();
    check_fir_block();
    std::puts("SIMD checks passed");"""),
])

edit("engine/diagnostics/CMakeLists.txt", [
    ("""add_engine_diagnostic(simd_checks engine_core)""",
     """add_engine_diagnostic(simd_checks engine_core)
# The references of the FIR over blocks (plan Section 71) are the arithmetic as written: no contraction into fused
# multiply-adds by GCC or Clang where the processor has them (MSVC contracts only when asked).
if(NOT MSVC)
    set_source_files_properties(simd_checks.cpp dsp_checks.cpp PROPERTIES COMPILE_OPTIONS "-ffp-contract=off")
endif()"""),
])
