"""Albrecht's minimum-sidelobe 7-term window as window code 8 (`albrecht7`) in the engine, the gateway, the client and
the pages, beside the 7-term Blackman-Harris set (code 4), whose comments now say it is not Albrecht's window
(framework_plan.md, Section 63). The coefficients are Table 1 of H.-H. Albrecht, ICASSP 2001 (p. 3084), as printed.
Run from the repository root; each anchor must occur exactly once, and the files keep their CRLF line ends."""
import sys
from pathlib import Path

ROOT = Path.cwd()

REF_A = ("// [A] H.-H. Albrecht, \"A family of cosine-sum windows for high-resolution measurements\", Proc. IEEE ICASSP 2001,\n"
         "//     vol. 5, pp. 3081-3084, doi:10.1109/ICASSP.2001.940309 (a scan that prints no minus signs).\n")
K_LAST = "//     c40ce8078ebe962a15b3f82b6f933950a98685b7, lines 45 to 51.\n"
A7 = ("2.712203605850388e-001, 4.334446123274422e-001, 2.180041228929303e-001, 6.578534329560609e-002,\n"
      "1.076186730534183e-002, 7.700127105808265e-004, 1.368088305992921e-005")

EDITS = [
    # ---- engine ---------------------------------------------------------------------------------------------------
    ("engine/src/spectrum.h",
     "    WIN_HFT144D = 7,            // and -144.1 dB (the main page's default)\n"
     "};\n"
     "constexpr uint32_t kWindowKinds = 8;  // the window codes are 0 to kWindowKinds - 1\n",
     "    WIN_HFT144D = 7,            // and -144.1 dB (the main page's default)\n"
     "    WIN_ALBRECHT7 = 8,          // Albrecht's minimum-sidelobe window, 7 terms: sidelobes -180.468 dB\n"
     "};\n"
     "constexpr uint32_t kWindowKinds = 9;  // the window codes are 0 to kWindowKinds - 1\n"),
    ("engine/src/spectrum.h",
     "// Blackman-Harris window's stay below -180 dB, at the cost of a wider main lobe.",
     "// Blackman-Harris window's stay below -180.05 dB and Albrecht's minimum-sidelobe 7-term window's below -180.47 dB,\n"
     "// at the cost of a wider main lobe."),
    ("engine/src/spectrum.cpp",
     "    case WIN_HFT144D: return \"hft144d\";\n",
     "    case WIN_HFT144D: return \"hft144d\";\n"
     "    case WIN_ALBRECHT7: return \"albrecht-7\";\n"),
    ("engine/src/spectrum.cpp", K_LAST, K_LAST + REF_A),
    ("engine/src/spectrum.cpp",
     "    // (a1 = -0.43329793923448, ...) and \"up to 180 dB side lobe level\". Usually credited to H.-H. Albrecht, \"A family\n"
     "    // of cosine-sum windows for high-resolution measurements\", Proc. IEEE ICASSP 2001, vol. 5, pp. 3081-3084,\n"
     "    // doi:10.1109/ICASSP.2001.940309 (not checked against that paper).\n",
     "    // (a1 = -0.43329793923448, ...) and \"up to 180 dB side lobe level\"; its highest sidelobe is -180.05 dB at\n"
     "    // 7.29 bins (framework_plan.md, Section 63). It is not Albrecht's minimum-sidelobe window (albrecht7 below):\n"
     "    // [A] cites \"the 7-term Blackman-Harris window\" as its reference [3], O. M. Solomon Jr., \"The use of DFT\n"
     "    // windows in signal-to-noise ratio and harmonic distortion computations\", IEEE Trans. Instrum. Meas. 43(2),\n"
     "    // 194-199 (1994), doi:10.1109/19.293419, which was not read.\n"),
    ("engine/src/spectrum.cpp",
     "    switch (kind) {\n    case WIN_RECT:  // [H] Section C.1, p. 30, Eq. 55: w_j = 1\n",
     "    // Albrecht's minimum-sidelobe window, 7 terms: [A], Table 1, p. 3084, \"7-term window\", A_0 to A_6 as printed, for\n"
     "    // w(t) = sum_p (-1)^p A_p cos(2 pi p t / T_w), [A] Eq. (1), p. 3081, so a_k = A_k (the scan prints \"( 1)^p\": its\n"
     "    // minus signs are lost, and framework_plan.md, Section 63, derives them back). [A], Table 2, p. 3084, row \"7-term\":\n"
     "    // highest sidelobe -180.468 dB, coherent gain -11.33355 dB, scallop loss 0.48523 dB, ENBW 2.63025 bins (the dB\n"
     "    // values printed without their minus signs); its zeros lie at every whole Q >= G + 1 = 7 bins ([A], Section 3.1,\n"
     "    // p. 3082). The same digits to 15 places: H.-H. Albrecht, \"Tailored Minimum Sidelobe and Minimum Sidelobe\n"
     "    // Cosine-Sum Windows. A Catalog\", Version 1.0, PTB (2012), doi:10.7795/110.20121022AA, p. 161, window\n"
     "    // w-06-00-18046.\n"
     "    static const double albrecht7[7] = {2.712203605850388e-001, 4.334446123274422e-001, 2.180041228929303e-001,\n"
     "                                        6.578534329560609e-002, 1.076186730534183e-002, 7.700127105808265e-004,\n"
     "                                        1.368088305992921e-005};\n"
     "    switch (kind) {\n    case WIN_RECT:  // [H] Section C.1, p. 30, Eq. 55: w_j = 1\n"),
    ("engine/src/spectrum.cpp",
     "    case WIN_HFT144D: cosine_sum(hft144d, 7, n, w); return true;\n",
     "    case WIN_HFT144D: cosine_sum(hft144d, 7, n, w); return true;\n"
     "    case WIN_ALBRECHT7: cosine_sum(albrecht7, 7, n, w); return true;\n"),
    # ---- gateway --------------------------------------------------------------------------------------------------
    ("gateway/src/processing.h",
     "// (SciPy's), blackmanharris7 (7 terms), hft90d, hft116d, hft144d (Heinzel's flat tops); the coefficients are\n",
     "// (SciPy's), blackmanharris7 (7 terms), hft90d, hft116d, hft144d (Heinzel's flat tops), albrecht7 (Albrecht's\n"
     "// minimum-sidelobe window, 7 terms); the coefficients are\n"),
    ("gateway/src/processing.h", "constexpr int kProcWindows = 8;\n", "constexpr int kProcWindows = 9;\n"),
    ("gateway/src/processing.cpp", K_LAST, K_LAST + REF_A),
    ("gateway/src/processing.cpp",
     "                                                \"blackmanharris7\", \"hft90d\", \"hft116d\",        \"hft144d\"};\n",
     "                                                \"blackmanharris7\", \"hft90d\", \"hft116d\",        \"hft144d\",\n"
     "                                                \"albrecht7\"};\n"),
    ("gateway/src/processing.cpp",
     "// every whole bin from K on, and for these windows nowhere before (framework_plan.md, Section 63).\n"
     "const int kLobeHalfWidth[kProcWindows] = {1, 2, 4, 5, 7, 5, 6, 7};\n",
     "// every whole bin from K on, and for these windows nowhere before (framework_plan.md, Section 63); albrecht7 the\n"
     "// same, 7, as [A] states (zeros at every whole Q >= G + 1, Section 3.1, p. 3082).\n"
     "const int kLobeHalfWidth[kProcWindows] = {1, 2, 4, 5, 7, 5, 6, 7, 7};\n"),
    ("gateway/src/processing.cpp",
     "static const double* const kCoefs[kProcWindows] = {kRect, kHann, kBH4, kFlattop, kBH7, kHFT90D, kHFT116D, kHFT144D};\n"
     "static const int kTerms[kProcWindows] = {1, 2, 4, 5, 7, 5, 6, 7};\n",
     "// Albrecht's minimum-sidelobe window, 7 terms: [A], Table 1, p. 3084, \"7-term window\", as printed\n"
     "static const double kAlbrecht7[] = {2.712203605850388e-001, 4.334446123274422e-001, 2.180041228929303e-001,\n"
     "                                    6.578534329560609e-002, 1.076186730534183e-002, 7.700127105808265e-004,\n"
     "                                    1.368088305992921e-005};\n"
     "static const double* const kCoefs[kProcWindows] = {kRect,   kHann,   kBH4,     kFlattop,  kBH7,\n"
     "                                                   kHFT90D, kHFT116D, kHFT144D, kAlbrecht7};\n"
     "static const int kTerms[kProcWindows] = {1, 2, 4, 5, 7, 5, 6, 7, 7};\n"),
    ("gateway/src/files.cpp",
     "                                        \"blackmanharris7\", \"hft90d\", \"hft116d\",        \"hft144d\"};\n",
     "                                        \"blackmanharris7\", \"hft90d\", \"hft116d\",        \"hft144d\",\n"
     "                                        \"albrecht7\"};\n"),
    ("gateway/src/measure.h",
     "// (5 terms), Blackman-Harris (7 terms), HFT90D, HFT116D, HFT144D; `def` for any other code (measure.py,\n"
     "// LOBE_BY_CODE).\n",
     "// (5 terms), Blackman-Harris (7 terms), HFT90D, HFT116D, HFT144D, Albrecht's minimum-sidelobe window (7 terms);\n"
     "// `def` for any other code (measure.py, LOBE_BY_CODE).\n"),
    ("gateway/src/sweep_calc.cpp",
     "// lines 45 to 51 (usually credited to H.-H. Albrecht, ICASSP 2001, doi:10.1109/ICASSP.2001.940309).\n",
     "// lines 45 to 51. Not Albrecht's minimum-sidelobe window (ICASSP 2001, Table 1): Albrecht credits \"the 7-term\n"
     "// Blackman-Harris window\" to O. M. Solomon Jr., IEEE Trans. Instrum. Meas. 43(2), 194-199 (1994),\n"
     "// doi:10.1109/19.293419, which was not read (framework_plan.md, Section 63).\n"),
    # ---- Python client --------------------------------------------------------------------------------------------
    ("frontend/scm_client/processing.py",
     "# commit c40ce8078ebe962a15b3f82b6f933950a98685b7, lines 45 to 51.\n",
     "# commit c40ce8078ebe962a15b3f82b6f933950a98685b7, lines 45 to 51; [A] H.-H. Albrecht, ICASSP 2001, vol. 5,\n"
     "# pp. 3081-3084, doi:10.1109/ICASSP.2001.940309.\n"),
    ("frontend/scm_client/processing.py",
     "                0.00090360),\n}\n",
     "                0.00090360),\n"
     "    # Albrecht's minimum-sidelobe window, 7 terms: [A], Table 1, p. 3084, \"7-term window\", as printed\n"
     "    \"albrecht7\": (" + A7.replace("\n", "\n                  ") + "),\n}\n"),
    ("frontend/scm_client/processing.py",
     "# flattop and blackmanharris7 the number of terms, 5 and 7 (framework_plan.md, Section 63).\n"
     "LOBE_HALF_WIDTH = {\"rect\": 1, \"hann\": 2, \"blackmanharris\": 4, \"flattop\": 5, \"blackmanharris7\": 7, \"hft90d\": 5,\n"
     "                   \"hft116d\": 6, \"hft144d\": 7}\n",
     "# flattop and blackmanharris7 the number of terms, 5 and 7 (framework_plan.md, Section 63); albrecht7 7 bins ([A],\n"
     "# Section 3.1, p. 3082: zeros at every whole Q >= G + 1).\n"
     "LOBE_HALF_WIDTH = {\"rect\": 1, \"hann\": 2, \"blackmanharris\": 4, \"flattop\": 5, \"blackmanharris7\": 7, \"hft90d\": 5,\n"
     "                   \"hft116d\": 6, \"hft144d\": 7, \"albrecht7\": 7}\n"),
    ("frontend/scm_client/layout.py",
     "                \"hft116d\": 6, \"hft144d\": 7}\n",
     "                \"hft116d\": 6, \"hft144d\": 7, \"albrecht7\": 8}\n"),
    ("frontend/scm_client/measure.py",
     "# (5 terms), Blackman-Harris (7 terms), HFT90D, HFT116D, HFT144D.\n"
     "LOBE_BY_CODE = {0: 1, 1: 2, 2: 4, 3: 5, 4: 7, 5: 5, 6: 6, 7: 7}\n",
     "# (5 terms), Blackman-Harris (7 terms), HFT90D, HFT116D, HFT144D, Albrecht's minimum-sidelobe window (7 terms).\n"
     "LOBE_BY_CODE = {0: 1, 1: 2, 2: 4, 3: 5, 4: 7, 5: 5, 6: 6, 7: 7, 8: 7}\n"),
    # ---- pages ----------------------------------------------------------------------------------------------------
    ("frontend/web/fftdialog.js",
     "                       hft144d: 4.5386047886163166};\n",
     "                       hft144d: 4.5386047886163166, albrecht7: 2.6302513170971005};\n"),
    ("frontend/web/index.html",
     "                    <option value=\"blackmanharris7\">Blackman-Harris, 7 terms</option>\n",
     "                    <option value=\"blackmanharris7\">Blackman-Harris, 7 terms</option>\n"
     "                    <option value=\"albrecht7\">Albrecht minimum sidelobe, 7 terms</option>\n"),
    ("frontend/web/index.html",
     "                    <option value=\"hann\" selected>Hann</option>\n"
     "                    <option value=\"blackmanharris\">Blackman-Harris, 4 terms</option>\n",
     "                    <option value=\"hann\" selected>Hann</option>\n"
     "                    <option value=\"blackmanharris\">Blackman-Harris, 4 terms</option>\n"
     "                    <option value=\"albrecht7\">Albrecht minimum sidelobe, 7 terms</option>\n"),
    ("frontend/web/generator.html",
     "                        <option value=\"blackmanharris7\" selected>Blackman-Harris, 7 terms</option>\n",
     "                        <option value=\"blackmanharris7\" selected>Blackman-Harris, 7 terms</option>\n"
     "                        <option value=\"albrecht7\">Albrecht minimum sidelobe, 7 terms</option>\n"),
]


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
            sys.exit(f"{path}: anchor found {n} times: {old[:100]!r}")
        texts[path] = texts[path].replace(crlf_old, crlf_new)
    for path, text in texts.items():
        (ROOT / path).write_bytes(text.encode("utf-8"))
        print("edited", path)


if __name__ == "__main__":
    main()
