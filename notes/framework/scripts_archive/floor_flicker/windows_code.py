"""Heinzel's flat tops HFT90D, HFT116D and HFT144D in the engine, the gateway, the Python client and the pages, with
HFT144D the main page's default in place of SciPy's flat top, which stays listed as "Flat top, SciPy"
(framework_plan.md, Section 61). Every window coefficient, noise bandwidth and lobe width gets its source next to it.
Run from the repository root; each anchor must occur exactly once, and the files keep their CRLF line ends."""
import sys
from pathlib import Path

ROOT = Path.cwd()

REF_BLOCK = """\
// [H] G. Heinzel, A. Ruediger, R. Schilling, "Spectrum and spectral density estimation by the Discrete Fourier
//     transform (DFT), including a comprehensive list of window functions and some new flat-top windows",
//     Max-Planck-Institut fuer Gravitationsphysik (Albert-Einstein-Institut), Teilinstitut Hannover, 15 February 2002;
//     no DOI, handle hdl:11858/00-001M-0000-0013-557A-5. Pages are the report's printed page numbers.
// [S] SciPy 1.18.1, scipy/signal/windows/_windows.py (BSD-3-Clause licence).
// [K] A. Kapitanov, https://github.com/hukenovs/blackman_harris_win (GPL-3.0 licence), README.md at commit
//     c40ce8078ebe962a15b3f82b6f933950a98685b7, lines 45 to 51.
"""

EDITS = [
    # ---- engine ---------------------------------------------------------------------------------------------------
    ("engine/src/spectrum.h",
     "// The 4-term Blackman-Harris window's sidelobes reach -92 dB, which can hide distortion products near a strong tone;\n"
     "// the 7-term Blackman-Harris window (Albrecht 2001) has sidelobes below -180 dB at the cost of a wider main lobe.\n",
     "// Windows (WindowKind; the coefficients and their sources are in spectrum.cpp, window_fill_d): the 4-term\n"
     "// Blackman-Harris window's sidelobes reach -92 dB, which can hide distortion products near a strong tone; the 7-term\n"
     "// Blackman-Harris window's stay below -180 dB, at the cost of a wider main lobe. SciPy's flat top steps at the\n"
     "// segment's ends (w(0) = -4.21051e-4), so a tone between bins leaks a skirt that falls only 6 dB per octave and\n"
     "// changes from segment to segment with the tone's phase there; Heinzel's flat tops HFT90D, HFT116D and HFT144D are\n"
     "// continuous at the ends, so their sidelobes fall 18 dB per octave from -90.2, -116.8 and -144.1 dB\n"
     "// (framework_plan.md, Section 61).\n"),
    ("engine/src/spectrum.h",
     "    WIN_BLACKMAN_HARRIS = 2,    // 4 terms (Harris 1978), sidelobes -92 dB\n"
     "    WIN_FLATTOP = 3,\n"
     "    WIN_BLACKMAN_HARRIS_7 = 4,  // 7 terms (Albrecht 2001), sidelobes below -180 dB\n"
     "};\n",
     "    WIN_BLACKMAN_HARRIS = 2,    // 4 terms (Harris 1978), sidelobes -92 dB\n"
     "    WIN_FLATTOP = 3,            // SciPy's flat top (5 terms): its ends step\n"
     "    WIN_BLACKMAN_HARRIS_7 = 4,  // 7 terms, sidelobes below -180 dB\n"
     "    WIN_HFT90D = 5,             // Heinzel's flat tops, continuous at the ends: sidelobes -90.2 dB,\n"
     "    WIN_HFT116D = 6,            // -116.8 dB\n"
     "    WIN_HFT144D = 7,            // and -144.1 dB (the main page's default)\n"
     "};\n"
     "constexpr uint32_t kWindowKinds = 8;  // the window codes are 0 to kWindowKinds - 1\n"),
    ("engine/src/spectrum.cpp",
     "    case WIN_BLACKMAN_HARRIS_7: return \"blackman-harris-7\";\n"
     "    default: return \"unknown\";\n",
     "    case WIN_BLACKMAN_HARRIS_7: return \"blackman-harris-7\";\n"
     "    case WIN_HFT90D: return \"hft90d\";\n"
     "    case WIN_HFT116D: return \"hft116d\";\n"
     "    case WIN_HFT144D: return \"hft144d\";\n"
     "    default: return \"unknown\";\n"),
    ("engine/src/spectrum.cpp",
     "bool window_fill_d(WindowKind kind, uint32_t n, double* w) {\n"
     "    // Coefficients as in scipy.signal.windows (hann; blackmanharris; flattop), and the 7-term Blackman-Harris window\n"
     "    // of H.-H. Albrecht, \"A family of cosine-sum windows for high-resolution measurements\", ICASSP 2001.\n"
     "    static const double hann[2] = {0.5, 0.5};\n"
     "    static const double bh[4] = {0.35875, 0.48829, 0.14128, 0.01168};\n"
     "    static const double ft[5] = {0.21557895, 0.41663158, 0.277263158, 0.083578947, 0.006947368};\n"
     "    static const double bh7[7] = {0.27105140069342, 0.43329793923448, 0.21812299954311, 0.06592544638803,\n"
     "                                  0.01081174209837, 0.00077658482522, 0.00001388721735};\n"
     "    switch (kind) {\n"
     "    case WIN_RECT:\n"
     "        for (uint32_t i = 0; i < n; ++i) w[i] = 1.0;\n"
     "        return true;\n"
     "    case WIN_HANN: cosine_sum(hann, 2, n, w); return true;\n"
     "    case WIN_BLACKMAN_HARRIS: cosine_sum(bh, 4, n, w); return true;\n"
     "    case WIN_FLATTOP: cosine_sum(ft, 5, n, w); return true;\n"
     "    case WIN_BLACKMAN_HARRIS_7: cosine_sum(bh7, 7, n, w); return true;\n"
     "    default: return false;\n",
     "// The windows' coefficients and their sources (framework_plan.md, Section 61). Each window is a periodic cosine sum\n"
     "// (cosine_sum above), w[i] = a0 - a1 cos(x) + a2 cos(2x) - ..., x = 2 pi i / N, i = 0 .. N-1, every a_k >= 0. A\n"
     "// source that writes w_j = sum_k c_k cos(k z), z = 2 pi j / N, with signed c_k ([H] Eqs. 84, 85 and 159, 160) gives\n"
     "// a_k = (-1)^k c_k: its digits without the alternating signs. The scale is free, since the spectrum divides by\n"
     "// sum(w) and sum(w^2) ([H] Eqs. 23 and 24, pp. 15 and 16), so Heinzel's flat tops keep their c_0 = 1.\n"
     "//\n" + REF_BLOCK +
     "bool window_fill_d(WindowKind kind, uint32_t n, double* w) {\n"
     "    // Hann: [H] Section C.4, p. 31, Eq. 70, w_j = (1 - cos z) / 2; [S] hann, line 876, general_hamming(M, 0.5).\n"
     "    static const double hann[2] = {0.5, 0.5};\n"
     "    // Blackman-Harris, 4 terms (\"BH92\"): [H] Section C.6, p. 32, Eq. 80, w_j = 0.35875 - 0.48829 cos z\n"
     "    // + 0.14128 cos 2z - 0.01168 cos 3z, which [H] takes from F. J. Harris, Proc. IEEE 66(1), 51-83 (1978),\n"
     "    // doi:10.1109/PROC.1978.10837; [S] blackmanharris, line 613.\n"
     "    static const double bh[4] = {0.35875, 0.48829, 0.14128, 0.01168};\n"
     "    // SciPy's flat top: [S] flattop, line 682, whose docstring cites G. D'Antona, A. Ferrero, \"Digital Signal\n"
     "    // Processing for Measurement Systems\", Springer (2006), p. 70, doi:10.1007/0-387-28666-7 (not checked against\n"
     "    // the book). Its ends step: w(0) = a0 - a1 + a2 - a3 + a4 = -4.21051e-4.\n"
     "    static const double ft[5] = {0.21557895, 0.41663158, 0.277263158, 0.083578947, 0.006947368};\n"
     "    // Blackman-Harris, 7 terms: [K], \"Example: 7-term Blackman-Harris window coefficients\", printed with their signs\n"
     "    // (a1 = -0.43329793923448, ...) and \"up to 180 dB side lobe level\". Usually credited to H.-H. Albrecht, \"A family\n"
     "    // of cosine-sum windows for high-resolution measurements\", Proc. IEEE ICASSP 2001, vol. 5, pp. 3081-3084,\n"
     "    // doi:10.1109/ICASSP.2001.940309 (not checked against that paper).\n"
     "    static const double bh7[7] = {0.27105140069342, 0.43329793923448, 0.21812299954311, 0.06592544638803,\n"
     "                                  0.01081174209837, 0.00077658482522, 0.00001388721735};\n"
     "    // Heinzel's flat tops, continuous at the ends (1 + sum c_k = 0, [H] Eq. 161, p. 45, so the sidelobes fall as\n"
     "    // f^-3): HFT90D, [H] Section D.3.3, p. 46, Eq. 170 (NENBW 3.8832 bins, Eq. 171; first zero at 5.00 bins; highest\n"
     "    // sidelobe -90.2 dB at 5.58 bins); HFT116D, Section D.3.4, p. 47, Eq. 174 (4.2186 bins, Eq. 175; 6.00 bins;\n"
     "    // -116.8 dB at 7.52 bins); HFT144D, Section D.3.5, p. 47, Eq. 178 (4.5386 bins, Eq. 179; 7.00 bins; -144.1 dB\n"
     "    // at 7.07 bins).\n"
     "    static const double hft90d[5] = {1.0, 1.942604, 1.340318, 0.440811, 0.043097};\n"
     "    static const double hft116d[6] = {1.0, 1.9575375, 1.4780705, 0.6367431, 0.1228389, 0.0066288};\n"
     "    static const double hft144d[7] = {1.0,        1.96760033, 1.57983607, 0.81123644,\n"
     "                                      0.22583558, 0.02773848, 0.00090360};\n"
     "    switch (kind) {\n"
     "    case WIN_RECT:  // [H] Section C.1, p. 30, Eq. 55: w_j = 1\n"
     "        for (uint32_t i = 0; i < n; ++i) w[i] = 1.0;\n"
     "        return true;\n"
     "    case WIN_HANN: cosine_sum(hann, 2, n, w); return true;\n"
     "    case WIN_BLACKMAN_HARRIS: cosine_sum(bh, 4, n, w); return true;\n"
     "    case WIN_FLATTOP: cosine_sum(ft, 5, n, w); return true;\n"
     "    case WIN_BLACKMAN_HARRIS_7: cosine_sum(bh7, 7, n, w); return true;\n"
     "    case WIN_HFT90D: cosine_sum(hft90d, 5, n, w); return true;\n"
     "    case WIN_HFT116D: cosine_sum(hft116d, 6, n, w); return true;\n"
     "    case WIN_HFT144D: cosine_sum(hft144d, 7, n, w); return true;\n"
     "    default: return false;\n"),
    ("engine/apps/engine_main.cpp",
     "                if (window > WIN_BLACKMAN_HARRIS_7 || average > AVG_NONE || scaling > SCALE_DENSITY_DB) {\n",
     "                if (window >= kWindowKinds || average > AVG_NONE || scaling > SCALE_DENSITY_DB) {\n"),
    ("engine/apps/engine_main.cpp",
     "                           static_cast<unsigned>(WIN_BLACKMAN_HARRIS_7), average, static_cast<unsigned>(AVG_NONE),\n",
     "                           static_cast<unsigned>(kWindowKinds - 1), average, static_cast<unsigned>(AVG_NONE),\n"),
    # ---- gateway --------------------------------------------------------------------------------------------------
    ("gateway/src/processing.h",
     "// The windows by the engine's window code (spectrum.h, WindowKind): rect, hann, blackmanharris (4 terms), flattop,\n"
     "// blackmanharris7 (7 terms, H.-H. Albrecht, ICASSP 2001); cosine-sum coefficients as in scipy.signal.windows and\n"
     "// engine/src/spectrum.cpp.\n"
     "constexpr int kProcWindows = 5;\n",
     "// The windows by the engine's window code (spectrum.h, WindowKind): rect, hann, blackmanharris (4 terms), flattop\n"
     "// (SciPy's), blackmanharris7 (7 terms), hft90d, hft116d, hft144d (Heinzel's flat tops); the coefficients are\n"
     "// engine/src/spectrum.cpp's, with their sources in processing.cpp and in full in spectrum.cpp.\n"
     "constexpr int kProcWindows = 8;\n"),
    ("gateway/src/processing.h",
     "// Main-lobe half width in bins (a K-term cosine sum has its first zero at K bins): processing.py, LOBE_HALF_WIDTH.\n",
     "// Main-lobe half width in bins, the first zero of each window's response (sources in processing.cpp):\n"
     "// processing.py, LOBE_HALF_WIDTH.\n"),
    ("gateway/src/processing.cpp",
     "const char* const kWindowNames[kProcWindows] = {\"rect\", \"hann\", \"blackmanharris\", \"flattop\", \"blackmanharris7\"};\n"
     "const int kLobeHalfWidth[kProcWindows] = {1, 2, 4, 5, 7};\n"
     "\n"
     "static const double kRect[] = {1.0};\n"
     "static const double kHann[] = {0.5, 0.5};\n"
     "static const double kBH4[] = {0.35875, 0.48829, 0.14128, 0.01168};\n"
     "static const double kFlattop[] = {0.21557895, 0.41663158, 0.277263158, 0.083578947, 0.006947368};\n"
     "// The 7-term Blackman-Harris window of H.-H. Albrecht (ICASSP 2001), as in engine/src/spectrum.cpp.\n"
     "static const double kBH7[] = {0.27105140069342, 0.43329793923448, 0.21812299954311, 0.06592544638803,\n"
     "                              0.01081174209837, 0.00077658482522, 0.00001388721735};\n"
     "static const double* const kCoefs[kProcWindows] = {kRect, kHann, kBH4, kFlattop, kBH7};\n"
     "static const int kTerms[kProcWindows] = {1, 2, 4, 5, 7};\n",
     "// The windows, by the engine's window code, with engine/src/spectrum.cpp's coefficients (window_fill_d, where the\n"
     "// convention, w = a0 - a1 cos x + a2 cos 2x - ..., a_k = (-1)^k c_k of a source's signed c_k, and the sources are\n"
     "// given in full):\n" + REF_BLOCK +
     "const char* const kWindowNames[kProcWindows] = {\"rect\",            \"hann\",   \"blackmanharris\", \"flattop\",\n"
     "                                                \"blackmanharris7\", \"hft90d\", \"hft116d\",        \"hft144d\"};\n"
     "// The first zero of each window's response, in bins: rect [H] Section C.1, p. 30 (1.00); hann C.4, p. 31 (2.00);\n"
     "// blackmanharris C.6, p. 33 (4.00); hft90d D.3.3, p. 46 (5.00); hft116d D.3.4, p. 47 (6.00); hft144d D.3.5, p. 47\n"
     "// (7.00); flattop and blackmanharris7 the number of terms, 5 and 7: a K-term cosine sum's response vanishes at\n"
     "// every whole bin from K on, and for these windows nowhere before (framework_plan.md, Section 61).\n"
     "const int kLobeHalfWidth[kProcWindows] = {1, 2, 4, 5, 7, 5, 6, 7};\n"
     "\n"
     "static const double kRect[] = {1.0};  // [H] Section C.1, p. 30, Eq. 55\n"
     "static const double kHann[] = {0.5, 0.5};  // [H] Section C.4, p. 31, Eq. 70; [S] hann\n"
     "// [H] Section C.6, p. 32, Eq. 80; [S] blackmanharris, line 613\n"
     "static const double kBH4[] = {0.35875, 0.48829, 0.14128, 0.01168};\n"
     "// SciPy's flat top: [S] flattop, line 682\n"
     "static const double kFlattop[] = {0.21557895, 0.41663158, 0.277263158, 0.083578947, 0.006947368};\n"
     "// The 7-term Blackman-Harris window: [K], lines 45 to 51\n"
     "static const double kBH7[] = {0.27105140069342, 0.43329793923448, 0.21812299954311, 0.06592544638803,\n"
     "                              0.01081174209837, 0.00077658482522, 0.00001388721735};\n"
     "// Heinzel's flat tops: [H] Section D.3.3, p. 46, Eq. 170; D.3.4, p. 47, Eq. 174; D.3.5, p. 47, Eq. 178\n"
     "static const double kHFT90D[] = {1.0, 1.942604, 1.340318, 0.440811, 0.043097};\n"
     "static const double kHFT116D[] = {1.0, 1.9575375, 1.4780705, 0.6367431, 0.1228389, 0.0066288};\n"
     "static const double kHFT144D[] = {1.0, 1.96760033, 1.57983607, 0.81123644, 0.22583558, 0.02773848, 0.00090360};\n"
     "static const double* const kCoefs[kProcWindows] = {kRect, kHann, kBH4, kFlattop, kBH7, kHFT90D, kHFT116D, kHFT144D};\n"
     "static const int kTerms[kProcWindows] = {1, 2, 4, 5, 7, 5, 6, 7};\n"),
    ("gateway/src/files.cpp",
     "// The engine's window codes as the spectrum's info names them (filesweb.py, WINDOW_NAMES).\n"
     "const char* const kWindowCodeNames[] = {\"rect\", \"hann\", \"blackmanharris\", \"flattop\", \"blackmanharris7\"};\n",
     "// The engine's window codes as the spectrum's info names them (processing.cpp, kWindowNames; filesweb.py's\n"
     "// WINDOW_NAMES before it).\n"
     "const char* const kWindowCodeNames[] = {\"rect\",            \"hann\",   \"blackmanharris\", \"flattop\",\n"
     "                                        \"blackmanharris7\", \"hft90d\", \"hft116d\",        \"hft144d\"};\n"
     "constexpr unsigned kWindowCodeCount = sizeof(kWindowCodeNames) / sizeof(kWindowCodeNames[0]);\n"),
    ("gateway/src/files.cpp",
     "    put_str(t, \"window\", h.window < 5 ? kWindowCodeNames[h.window] : std::to_string(h.window));\n",
     "    put_str(t, \"window\", h.window < kWindowCodeCount ? kWindowCodeNames[h.window] : std::to_string(h.window));\n"),
    ("gateway/src/main_page.cpp",
     "static_assert(WIN_BLACKMAN_HARRIS_7 == 4 && AVG_NONE == 3 && CROSS_REAL == 2, \"spectrum codes\");\n",
     "static_assert(WIN_HFT144D == 7 && kWindowKinds == static_cast<uint32_t>(kProcWindows) && AVG_NONE == 3 &&\n"
     "                  CROSS_REAL == 2,\n"
     "              \"spectrum codes\");\n"
     "// The spectrum's window when a message or the state names none: Heinzel's HFT144D (framework_plan.md, Section 61).\n"
     "static const char* const kSpectrumDefaultWindow = \"hft144d\";\n"),
    ("gateway/src/main_page.cpp",
     "    cmd.iargs = {jint(c, \"nfft\", 8192), std::max(0, window_code(jstr(c, \"window\", \"flattop\").c_str())), avg,\n",
     "    cmd.iargs = {jint(c, \"nfft\", 8192), std::max(0, window_code(jstr(c, \"window\", kSpectrumDefaultWindow).c_str())),\n"
     "                 avg,\n"),
    ("gateway/src/main_page.cpp",
     "    spectrum_configure(sp, jnum(c, \"nfft\", 8192), window_code(jstr(c, \"window\", \"flattop\").c_str()),\n",
     "    spectrum_configure(sp, jnum(c, \"nfft\", 8192), window_code(jstr(c, \"window\", kSpectrumDefaultWindow).c_str()),\n"),
    ("gateway/src/main_page.cpp",
     "    k.window = jstr(c, \"window\", \"flattop\");\n",
     "    k.window = jstr(c, \"window\", kSpectrumDefaultWindow);\n"),
    ("gateway/src/main_page.cpp",
     "        jset_num(d, spec, \"enbw_bins\", window_enbw_bins(window_code(jstr(sc, \"window\", \"flattop\").c_str())));\n",
     "        jset_num(d, spec, \"enbw_bins\",\n"
     "                 window_enbw_bins(window_code(jstr(sc, \"window\", kSpectrumDefaultWindow).c_str())));\n"),
    ("gateway/src/state_defaults.inc", "\"window\":\"flattop\"}", "\"window\":\"hft144d\"}"),
    ("gateway/src/measure.h",
     "// Main-lobe half width in bins of the windows, by the engine's window code (a K-term cosine sum has its first zero at\n"
     "// K bins): rectangular, Hann, Blackman-Harris (4 terms), flat top (5 terms), Blackman-Harris (7 terms); `def` for any\n"
     "// other code (measure.py, LOBE_BY_CODE).\n",
     "// Main-lobe half width in bins of the windows, by the engine's window code, the first zero of each window's response\n"
     "// (sources in processing.cpp, kLobeHalfWidth): rectangular, Hann, Blackman-Harris (4 terms), SciPy's flat top\n"
     "// (5 terms), Blackman-Harris (7 terms), HFT90D, HFT116D, HFT144D; `def` for any other code (measure.py,\n"
     "// LOBE_BY_CODE).\n"),
    ("gateway/src/measure.cpp",
     "//   just outside a strong line is not noise; the flat-top window's far sidelobes can still lie above a low noise\n"
     "//   floor, so the 7-term Blackman-Harris window suits noise, SNR and THD+N next to a strong tone);\n",
     "//   just outside a strong line is not noise; SciPy's flat top's far sidelobes can still lie above a low noise floor,\n"
     "//   so a window with continuous ends, HFT144D or the 7-term Blackman-Harris, suits noise, SNR and THD+N next to a\n"
     "//   strong tone);\n"),
    ("gateway/src/sweep_calc.cpp",
     "static const double kBh7[7] = {0.27105140069342, 0.43329793923448, 0.21812299954311, 0.06592544638803,\n",
     "// engine/src/spectrum.cpp's 7-term Blackman-Harris coefficients, whose source is A. Kapitanov,\n"
     "// https://github.com/hukenovs/blackman_harris_win, README.md at commit c40ce8078ebe962a15b3f82b6f933950a98685b7,\n"
     "// lines 45 to 51 (usually credited to H.-H. Albrecht, ICASSP 2001, doi:10.1109/ICASSP.2001.940309).\n"
     "static const double kBh7[7] = {0.27105140069342, 0.43329793923448, 0.21812299954311, 0.06592544638803,\n"),
    ("gateway/src/sweep_calc.h",
     "// The engine's 7-term Blackman-Harris window (engine/src/spectrum.cpp, Albrecht 2001), periodic like the engine's,\n"
     "// and its main-lobe half width in bins (measure.LOBE_BY_CODE[4]).\n",
     "// The engine's 7-term Blackman-Harris window (engine/src/spectrum.cpp, with its source), periodic like the engine's,\n"
     "// and its main-lobe half width in bins, the number of terms (measure.LOBE_BY_CODE[4]).\n"),
    # ---- Python client --------------------------------------------------------------------------------------------
    ("frontend/scm_client/processing.py",
     "WINDOWS = {  # cosine-sum coefficients, as in scipy.signal.windows and engine/src/spectrum.cpp\n"
     "    \"rect\": (1.0,),\n"
     "    \"hann\": (0.5, 0.5),\n"
     "    \"blackmanharris\": (0.35875, 0.48829, 0.14128, 0.01168),\n"
     "    \"flattop\": (0.21557895, 0.41663158, 0.277263158, 0.083578947, 0.006947368),\n"
     "    # The 7-term Blackman-Harris window of H.-H. Albrecht (ICASSP 2001), as in engine/src/spectrum.cpp.\n"
     "    \"blackmanharris7\": (0.27105140069342, 0.43329793923448, 0.21812299954311, 0.06592544638803,\n"
     "                        0.01081174209837, 0.00077658482522, 0.00001388721735),\n"
     "}\n"
     "# Main-lobe half width in bins (a K-term cosine sum has its first zero at K bins).\n"
     "LOBE_HALF_WIDTH = {\"rect\": 1, \"hann\": 2, \"blackmanharris\": 4, \"flattop\": 5, \"blackmanharris7\": 7}\n",
     "# The windows: periodic cosine sums w = a0 - a1 cos x + a2 cos 2x - ..., x = 2 pi n / N, with engine/src/spectrum.cpp's\n"
     "# coefficients (window_fill_d, where the sources are given in full); a source's signed c_k (w = sum c_k cos(k x)) give\n"
     "# a_k = (-1)^k c_k. [H] Heinzel, Ruediger and Schilling 2002, hdl:11858/00-001M-0000-0013-557A-5, printed pages;\n"
     "# [S] SciPy 1.18.1, scipy/signal/windows/_windows.py; [K] github.com/hukenovs/blackman_harris_win, README.md at\n"
     "# commit c40ce8078ebe962a15b3f82b6f933950a98685b7, lines 45 to 51.\n"
     "WINDOWS = {\n"
     "    \"rect\": (1.0,),  # [H] Section C.1, p. 30, Eq. 55\n"
     "    \"hann\": (0.5, 0.5),  # [H] Section C.4, p. 31, Eq. 70; [S] hann\n"
     "    \"blackmanharris\": (0.35875, 0.48829, 0.14128, 0.01168),  # [H] Section C.6, p. 32, Eq. 80; [S] blackmanharris\n"
     "    \"flattop\": (0.21557895, 0.41663158, 0.277263158, 0.083578947, 0.006947368),  # SciPy's flat top: [S] flattop\n"
     "    \"blackmanharris7\": (0.27105140069342, 0.43329793923448, 0.21812299954311, 0.06592544638803,  # [K]\n"
     "                        0.01081174209837, 0.00077658482522, 0.00001388721735),\n"
     "    \"hft90d\": (1.0, 1.942604, 1.340318, 0.440811, 0.043097),  # [H] Section D.3.3, p. 46, Eq. 170\n"
     "    \"hft116d\": (1.0, 1.9575375, 1.4780705, 0.6367431, 0.1228389, 0.0066288),  # [H] Section D.3.4, p. 47, Eq. 174\n"
     "    \"hft144d\": (1.0, 1.96760033, 1.57983607, 0.81123644, 0.22583558, 0.02773848,  # [H] Section D.3.5, p. 47, Eq. 178\n"
     "                0.00090360),\n"
     "}\n"
     "# Main-lobe half width in bins, the first zero of each window's response: rect, hann, blackmanharris [H] pp. 30, 31\n"
     "# and 33 (1.00, 2.00 and 4.00 bins); hft90d, hft116d, hft144d [H] pp. 46, 47 and 47 (5.00, 6.00 and 7.00 bins);\n"
     "# flattop and blackmanharris7 the number of terms, 5 and 7 (framework_plan.md, Section 61).\n"
     "LOBE_HALF_WIDTH = {\"rect\": 1, \"hann\": 2, \"blackmanharris\": 4, \"flattop\": 5, \"blackmanharris7\": 7, \"hft90d\": 5,\n"
     "                   \"hft116d\": 6, \"hft144d\": 7}\n"),
    ("frontend/scm_client/processing.py",
     "        self.nfft, self.window_kind, self.overlap = 8192, \"flattop\", 0.5\n",
     "        self.nfft, self.window_kind, self.overlap = 8192, \"hft144d\", 0.5\n"),
    ("frontend/scm_client/layout.py",
     "WINDOW_CODES = {\"rect\": 0, \"hann\": 1, \"blackmanharris\": 2, \"flattop\": 3, \"blackmanharris7\": 4}\n",
     "WINDOW_CODES = {\"rect\": 0, \"hann\": 1, \"blackmanharris\": 2, \"flattop\": 3, \"blackmanharris7\": 4, \"hft90d\": 5,\n"
     "                \"hft116d\": 6, \"hft144d\": 7}\n"),
    ("frontend/scm_client/measure.py",
     "# Main-lobe half width in bins of the windows, by the engine's window code (a K-term cosine sum has its first zero at\n"
     "# K bins): rectangular, Hann, Blackman-Harris (4 terms), flat top (5 terms), Blackman-Harris (7 terms).\n"
     "LOBE_BY_CODE = {0: 1, 1: 2, 2: 4, 3: 5, 4: 7}\n",
     "# Main-lobe half width in bins of the windows, by the engine's window code, the first zero of each window's response\n"
     "# (sources in processing.py, LOBE_HALF_WIDTH): rectangular, Hann, Blackman-Harris (4 terms), SciPy's flat top\n"
     "# (5 terms), Blackman-Harris (7 terms), HFT90D, HFT116D, HFT144D.\n"
     "LOBE_BY_CODE = {0: 1, 1: 2, 2: 4, 3: 5, 4: 7, 5: 5, 6: 6, 7: 7}\n"),
    ("frontend/scm_client/measure.py",
     "      leakage just outside a strong line is not noise; the flat-top window's far sidelobes can still lie above a low\n"
     "      noise floor, so the 7-term Blackman-Harris window suits noise, SNR and THD+N next to a strong tone);\n",
     "      leakage just outside a strong line is not noise; SciPy's flat top's far sidelobes can still lie above a low\n"
     "      noise floor, so a window with continuous ends, HFT144D or the 7-term Blackman-Harris, suits noise, SNR and\n"
     "      THD+N next to a strong tone);\n"),
    # ---- pages ----------------------------------------------------------------------------------------------------
    ("frontend/web/fftdialog.js",
     "    // The windows' equivalent noise bandwidth in bins, N sum(w^2) / (sum w)^2 for the engine's coefficients\n"
     "    // (engine/src/spectrum.cpp): what the spectrum's noise is read in, ENBW times fs/N.\n"
     "    const ENBW_BINS = {rect: 1.0, hann: 1.5, blackmanharris: 2.004352935723232, flattop: 3.770290104008657,\n"
     "                       blackmanharris7: 2.631905310326395};\n",
     "    // The windows' equivalent noise bandwidth in bins, N sum(w^2) / (sum w)^2 (Heinzel, Ruediger and Schilling 2002,\n"
     "    // Eq. 21, p. 14), which for the engine's periodic cosine sums (engine/src/spectrum.cpp, with the coefficients'\n"
     "    // sources) is (a0^2 + sum_k a_k^2 / 2) / a0^2 at every length: what the spectrum's noise is read in, ENBW times\n"
     "    // fs/N. frontend/checks/processing_checks.py recomputes each value from the coefficients.\n"
     "    const ENBW_BINS = {rect: 1.0, hann: 1.5, blackmanharris: 2.0043529382170475, flattop: 3.7702464474434287,\n"
     "                       blackmanharris7: 2.6319050184450474, hft90d: 3.8831671655349997, hft116d: 4.21861028930838,\n"
     "                       hft144d: 4.5386047886163166};\n"),
    ("frontend/web/index.html",
     "                <select id=\"window\" hidden>\n"
     "                    <option value=\"flattop\" selected>Flat top</option>\n"
     "                    <option value=\"blackmanharris7\">Blackman-Harris, 7 terms</option>\n",
     "                <select id=\"window\" hidden>\n"
     "                    <option value=\"hft144d\" selected>Flat top, HFT144D</option>\n"
     "                    <option value=\"hft116d\">Flat top, HFT116D</option>\n"
     "                    <option value=\"hft90d\">Flat top, HFT90D</option>\n"
     "                    <option value=\"flattop\">Flat top, SciPy</option>\n"
     "                    <option value=\"blackmanharris7\">Blackman-Harris, 7 terms</option>\n"),
    ("frontend/web/index.html",
     "                    <option value=\"blackmanharris\">Blackman-Harris, 4 terms</option>\n"
     "                    <option value=\"flattop\">Flat top</option>\n"
     "                    <option value=\"rect\">Rectangular</option>\n",
     "                    <option value=\"blackmanharris\">Blackman-Harris, 4 terms</option>\n"
     "                    <option value=\"hft144d\">Flat top, HFT144D</option>\n"
     "                    <option value=\"hft116d\">Flat top, HFT116D</option>\n"
     "                    <option value=\"hft90d\">Flat top, HFT90D</option>\n"
     "                    <option value=\"flattop\">Flat top, SciPy</option>\n"
     "                    <option value=\"rect\">Rectangular</option>\n"),
    ("frontend/web/generator.html",
     "                        <option value=\"blackmanharris7\" selected>Blackman-Harris, 7 terms</option>\n"
     "                        <option value=\"flattop\">Flat top</option>\n",
     "                        <option value=\"blackmanharris7\" selected>Blackman-Harris, 7 terms</option>\n"
     "                        <option value=\"hft144d\">Flat top, HFT144D</option>\n"
     "                        <option value=\"hft116d\">Flat top, HFT116D</option>\n"
     "                        <option value=\"hft90d\">Flat top, HFT90D</option>\n"
     "                        <option value=\"flattop\">Flat top, SciPy</option>\n"),
]

ABOUT_OLD = "A click on a row applies its length; the dialog stays open.</span>"
ABOUT_NEW = ("Window: a flat top reads a tone's level to within 0.01 dB wherever the tone lies between two bins. "
             "HFT144D, HFT116D and HFT90D (Heinzel et al. 2002) end smoothly at the segment's ends, so their leakage "
             "falls 18 dB per octave from −144, −117 and −90 dB; SciPy's flat top steps there, so a tone "
             "between bins leaks a skirt that falls only 6 dB per octave and changes from frame to frame. " + ABOUT_OLD)
EDITS += [("frontend/web/index.html", ABOUT_OLD, ABOUT_NEW), ("frontend/web/generator.html", ABOUT_OLD, ABOUT_NEW)]


def main():
    texts = {}
    for path, old, new in EDITS:
        p = ROOT / path
        if path not in texts:
            raw = p.read_bytes().decode("utf-8")
            if "\r\n" not in raw:
                sys.exit(f"{path}: expected CRLF line ends")
            texts[path] = raw
        crlf_old, crlf_new = old.replace("\n", "\r\n"), new.replace("\n", "\r\n")
        n = texts[path].count(crlf_old)
        if n != 1:
            sys.exit(f"{path}: anchor found {n} times: {old[:90]!r}")
        texts[path] = texts[path].replace(crlf_old, crlf_new)
    for path, text in texts.items():
        (ROOT / path).write_bytes(text.encode("utf-8"))
        print("edited", path)


if __name__ == "__main__":
    main()
