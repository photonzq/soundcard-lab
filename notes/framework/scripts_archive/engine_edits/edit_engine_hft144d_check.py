"""Engine: dsp_checks gains check_hft144d_response (framework_plan.md, Section 84): the engine's own spectrum (the
generator's float32 tone, window_fill_d's HFT144D, the FFT and the scaling of welch_power) reproduces three points of
G. Heinzel et al. 2002, Figure 44, p. 80: the amplitude error within half a bin (e_max = +0.0021 dB, Eq. 181), the
-3 dB point at half the 3 dB width (Eq. 180) and the near-in sidelobe at 7.073 bins (-144.1 dB, p. 47). The expected
values are those of the window's response from its coefficients (hft144d_verify.py): +0.002130 dB at 0.3203 bins,
-0.002130 dB at 0.5 bins, -3.000 dB at 2.234906 bins, -144.065 dB at 7.07328 bins. Each anchor must match once.
Argument: the repository root.

    python edit_engine_hft144d_check.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()


def edit(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(new) == 1:
            continue
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: expected one match, found {n}: {old[:80]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{rel}: done")


FUNC = """
// HFT144D as the engine's spectrum gives it, against G. Heinzel, A. Ruediger, R. Schilling (2002), Figure 44, p. 80
// (framework_plan.md, Section 84): a float32 tone of 0.5 FS from the generator at 1000 + d bins of an 8192-point
// transform, one segment, no average; the level at bin k is 10 log10 (2 P_k), so that 20 log10 0.5 is the tone's.
// The expected values are the window's response from its coefficients (hft144d_verify.py): Heinzel's e_max,
// +0.0021 dB (Eq. 181), at 0.3203 bins and -0.0021 dB at half a bin; half the 3 dB width of 4.4697 bins (Eq. 180),
// 2.234906 bins, at -3.000 dB; the near-in sidelobe, -144.1 dB at 7.073 bins (p. 47), -144.065 dB at 7.07328 bins.
static void check_hft144d_response() {
    std::printf("HFT144D in the engine's spectrum, against Heinzel et al. 2002, Figure 44\\n");
    const uint32_t n = 8192;
    const double amp = 0.5, ref = 20.0 * std::log10(amp);
    // the level at bin `bin` of a tone at `bins` bins, in dB relative to the tone
    const auto level_at = [&](double bins, uint32_t bin) {
        Generator g;
        gen_init(&g, 1, kFs);
        gen_add_tone(&g, 1, bins * kFs / n, amp, 0.0, 0, UINT64_MAX, 0);
        const std::vector<float> x = render(&g, n);
        gen_free(&g);
        WelchConfig c = {n, n, 1, WIN_HFT144D, static_cast<double>(kFs), true};
        c.average = AVG_NONE;
        Welch w;
        welch_init(&w, &c);
        welch_feed(&w, x.data(), n, 0);
        std::vector<double> p(welch_bins(&w));
        welch_power(&w, 0, p.data());
        welch_free(&w);
        return 10.0 * std::log10(2.0 * p[bin]) - ref;
    };
    check("on a bin's centre: 0 dB (dB)", level_at(1000.0, 1000), 0.0, 1e-5);
    check("0.3203 bins off: e_max, +0.002130 dB (Heinzel Eq. 181: +0.0021) (dB)", level_at(1000.3203, 1000), 0.002130,
          1e-5);
    check("half a bin off: -0.002130 dB (dB)", level_at(1000.5, 1000), -0.002130, 1e-5);
    double worst = 0.0;
    for (int i = 0; i <= 50; ++i) worst = std::max(worst, std::fabs(level_at(1000.0 + 0.01 * i, 1000)));
    check("the largest error from 0 to 0.5 bins in steps of 0.01: 0.00213 dB (Heinzel Eq. 181: 0.0021) (dB)", worst,
          0.00213, 2e-5);
    check("2.234906 bins off: -3.000 dB, half the 3 dB width of Heinzel Eq. 180 (dB)", level_at(1000.765094, 1003),
          -3.0, 1e-3);
    check("7.07328 bins off: the near-in sidelobe, -144.065 dB (Heinzel p. 47: -144.1 at 7.073) (dB)",
          level_at(1000.92672, 1008), -144.065, 0.2);
}
"""

edit("engine/diagnostics/dsp_checks.cpp", [
    ("""static void check_cross_spectrum() {
    std::printf("cross-spectral frequency response (H1, H2, coherence)\\n");""",
     FUNC.lstrip("\n") + """
static void check_cross_spectrum() {
    std::printf("cross-spectral frequency response (H1, H2, coherence)\\n");"""),
    ("""    check_windows();
""", """    check_windows();
    check_hft144d_response();
"""),
])
