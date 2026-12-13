"""Adds to engine/diagnostics/dsp_checks.cpp an even-length FIR that is not symmetric (plan Section 62): 256 decaying
taps with one negative tap, whose H(f) is checked against the DFT of its impulse response, and white noise through
it in the streaming form (the vector sum vk_dot) against the double-double offline filter. Run once from the
repository's root."""
from pathlib import Path

p = Path("engine/diagnostics/dsp_checks.cpp")
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")


def rep(a, b):
    global s
    assert s.count(a) == 1, (s.count(a), a[:60])
    s = s.replace(a, b)


rep("""static void check_gen_filter_response() {""",
    """// A FIR of an even length that is not symmetric (plan Section 62): 256 taps decaying as 0.97^m, one of them negative,
// as an imported minimum-phase design might be.
static std::vector<double> gf_asym_fir() {
    std::vector<double> h(256);
    double sum = 0.0;
    for (size_t m = 0; m < h.size(); ++m) sum += h[m] = std::pow(0.97, static_cast<double>(m));
    h[3] = -0.4 * h[3];
    for (double& v : h) v /= sum;
    return h;
}

static void check_gen_filter_response() {""")
rep("""    GenFilter* fl[4] = {gf_new(kGfSos, 3, nullptr, 0, nullptr, 0), gf_new(kGfSos, 2, kGfPar, 2, nullptr, 0),
                        gf_new(nullptr, 0, nullptr, 0, kGfFir, 255), gf_new(kGfSos, 3, kGfPar, 2, kGfFir, 255)};
    const char* names[4] = {"sections (high-pass 20 Hz, peaking 1 kHz)", "a parallel group after the high-pass",
                            "a 255-tap FIR", "sections, a parallel group and an FIR"};""",
    """    const std::vector<double> asym = gf_asym_fir();
    GenFilter* fl[5] = {gf_new(kGfSos, 3, nullptr, 0, nullptr, 0), gf_new(kGfSos, 2, kGfPar, 2, nullptr, 0),
                        gf_new(nullptr, 0, nullptr, 0, kGfFir, 255), gf_new(kGfSos, 3, kGfPar, 2, kGfFir, 255),
                        gf_new(nullptr, 0, nullptr, 0, asym.data(), 256)};
    const char* names[5] = {"sections (high-pass 20 Hz, peaking 1 kHz)", "a parallel group after the high-pass",
                            "a 255-tap FIR", "sections, a parallel group and an FIR",
                            "a 256-tap FIR that is not symmetric (plan Section 62)"};""")
rep("""    for (int i = 0; i < 4; ++i) {
        DdFilter d(fl[i]);
        std::vector<double> h(N);""",
    """    for (int i = 0; i < 5; ++i) {
        DdFilter d(fl[i]);
        std::vector<double> h(N);""")
rep("""        std::free(s);
        check("white noise: float32 output against the offline filter (largest, FS)", eo, 0.0, kGfFloatTol);
        check("white noise: the streaming filter in double against it (largest)", ed, 0.0, kGfDoubleTol);
        gen_free(&g);
    }""",
    """        std::free(s);
        check("white noise: float32 output against the offline filter (largest, FS)", eo, 0.0, kGfFloatTol);
        check("white noise: the streaming filter in double against it (largest)", ed, 0.0, kGfDoubleTol);
        gen_free(&g);
    }
    // White noise through a FIR of an even length that is not symmetric (plan Section 62), the vector sum's path
    {
        const std::vector<double> asym = gf_asym_fir();
        GenFilter* Fa = gf_new(kGfSos, 3, nullptr, 0, asym.data(), 256);
        Generator g;
        gen_init(&g, 1, kFs);
        gen_add_noise(&g, 1, 0.1, 5, false, 0, UINT64_MAX, 0);
        const char* why = gf_prepare(Fa, &g.src[0], 480);
        check("white noise, 256 taps not symmetric: given a stream (1 = yes)",
              why == nullptr && g.src[0].gf.stream != nullptr, 1, 0);
        const uint32_t N = 20000;
        const std::vector<float> out = render(&g, N);
        DdFilter d(Fa);
        GfStream* s = gf_stream_new(Fa);
        double eo = 0.0, ed = 0.0;
        for (uint32_t n = 0; n < N; ++n) {
            const double x = 0.1 * gen_noise_value(&g.src[0], n);
            const double r = d.step(x);
            eo = std::max(eo, std::fabs(out[n] - r));
            ed = std::max(ed, std::fabs(gf_stream_run(s, x) - r));
        }
        std::free(s);
        check("white noise, 256 taps not symmetric: float32 output against the offline filter (largest, FS)", eo, 0.0,
              kGfFloatTol);
        check("white noise, 256 taps not symmetric: the streaming filter in double against it (largest)", ed, 0.0,
              kGfDoubleTol);
        gen_free(&g);
        std::free(Fa);
    }""")
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("patched", p)
