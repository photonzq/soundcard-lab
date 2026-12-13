"""Adds to engine/diagnostics/simd_checks.cpp the checks and timings of vk_dot (plan Section 62): every kind against
the plain loop at lengths 0 to 4100 (the vector kinds within the rounding bound gamma_n sum |a b|, gamma_n =
n eps / (1 - n eps), the scalar kind exactly), and with --time the FIR's sum per output frame at 31, 255, 1023 and 4095
taps, in nanoseconds and as a share of one core at 48 kHz and 192 kHz. Run once from the repository's root."""

from pathlib import Path

p = Path("engine/diagnostics/simd_checks.cpp")
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")


def rep(a, b):
    global s
    assert s.count(a) == 1, (s.count(a), a[:60])
    s = s.replace(a, b)


rep("""template<class F> static double ns_per(size_t iterations, F fn) {""",
    """// vk_dot (plan Section 62): each kind against the plain loop, at every length from 0 to 40 and at longer ones with
// every tail, the vector kinds within the bound of any order of summation, gamma_n sum |a b|.
static void check_dot() {
    std::vector<double> a(4100), b(4100);
    uint64_t r = 987654321;
    for (size_t i = 0; i < a.size(); ++i) {
        r = r * 6364136223846793005ULL + 1442695040888963407ULL;
        a[i] = static_cast<double>(static_cast<int64_t>(r >> 11)) / 9007199254740992.0 - 0.25;
        r = r * 6364136223846793005ULL + 1442695040888963407ULL;
        b[i] = static_cast<double>(static_cast<int64_t>(r >> 11)) / 9007199254740992.0 - 0.75;
    }
    std::vector<uint32_t> lengths;
    for (uint32_t n = 0; n <= 40; ++n) lengths.push_back(n);
    for (uint32_t n : {63u, 64u, 65u, 127u, 255u, 256u, 1021u, 1023u, 1024u, 4093u, 4095u, 4096u, 4100u})
        lengths.push_back(n);
    double worst = 0.0;
    int kinds = 0;
    for (auto kind : {VK_SCALAR, VK_SSE2, VK_AVX, VK_NEON}) {
        double out = 0.0;
        if (!vk_dot_kind(kind, a.data(), b.data(), 0, &out)) continue;
        ++kinds;
        for (uint32_t n : lengths) {
            double plain = 0.0, mag = 0.0;
            for (uint32_t i = 0; i < n; ++i) {
                plain += a[i] * b[i];
                mag += std::fabs(a[i] * b[i]);
            }
            require(vk_dot_kind(kind, a.data(), b.data(), n, &out), "dot product");
            const double eps = std::numeric_limits<double>::epsilon() / 2.0;
            const double gamma = 2.0 * n * eps / (1.0 - 2.0 * n * eps);  // two sums' worth: the loop's and the kind's
            if (kind == VK_SCALAR) require(out == plain, "scalar dot product equals the plain loop");
            else require(std::fabs(out - plain) <= gamma * mag + 1e-300, "vector dot product within rounding");
            if (mag > 0.0) worst = std::max(worst, std::fabs(out - plain) / mag);
        }
    }
    require(vk_dot(a.data(), b.data(), 0) == 0.0, "an empty sum");
    std::printf("dot product: %d kinds, %zu lengths, largest error %.3g of sum |a b|\\n", kinds, lengths.size(), worst);
}

template<class F> static double ns_per(size_t iterations, F fn) {""")
rep("""    LockinBank bank{};
    lockin_init(&bank, 192000, 1);""",
    """    // the FIR's sum per output frame (gf_stream_run, the input filter): a window sliding over a history, as they run it
    for (uint32_t taps : {31u, 255u, 1023u, 4095u}) {
        std::vector<double> h(2 * taps + 4096), t(taps);
        for (size_t i = 0; i < h.size(); ++i) h[i] = std::sin(0.001 * static_cast<double>(i));
        for (uint32_t i = 0; i < taps; ++i) t[i] = 1.0 / taps;
        for (auto kind : {VK_SCALAR, VK_SSE2, VK_AVX, VK_NEON}) {
            double out = 0.0;
            if (!vk_dot_kind(kind, t.data(), h.data(), taps, &out)) continue;
            double acc = 0.0;
            const auto run = [&] {
                for (uint32_t k = 0; k < 4096; ++k) {
                    double y = 0.0;
                    vk_dot_kind(kind, t.data(), h.data() + k, taps, &y);
                    acc += y;
                }
            };
            const double fir_ns = ns_per(64, run) / 4096;
            std::printf("FIR of %4u taps, %-6s: %8.2f ns/frame, %6.2f%% of one core at 48 kHz, %6.2f%% at 192 kHz "
                        "(checksum %.6g)\\n", taps, vk_name(kind), fir_ns, fir_ns * 0.0048, fir_ns * 0.0192, acc);
        }
    }

    LockinBank bank{};
    lockin_init(&bank, 192000, 1);""")
rep("""    check_rotation();
    std::puts("SIMD checks passed");""",
    """    check_rotation();
    check_dot();
    std::puts("SIMD checks passed");""")
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("patched", p)
