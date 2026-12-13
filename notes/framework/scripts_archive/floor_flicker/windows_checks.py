"""Checks of the windows against their sources (framework_plan.md, Section 63): dsp_checks.cpp (the engine's noise
bandwidths against the printed values, Heinzel's ends at zero, the leakage of a tone between bins), processing_checks.py
(the client's, the engine's, the gateway's and the page's tables against each other and the sources) and
page_logic_check.js (the lists, the default, the ENBW line for HFT144D). Run from the repository root; each anchor must
occur exactly once, and the files keep their CRLF line ends. It ran before main moved the engine's diagnostics from
notes/framework/scripts_archive/engine_diagnostics to engine/diagnostics, where dsp_checks.cpp now lives."""
import sys
from pathlib import Path

ROOT = Path.cwd()

DSP_FUNC = r'''// The windows against their sources (framework_plan.md, Section 63; the sources are cited in engine/src/spectrum.cpp,
// window_fill_d): the equivalent noise bandwidth N sum(w^2) / (sum w)^2 against the value each source prints (Heinzel,
// Ruediger and Schilling 2002: rectangular Eq. 56, Hann Eq. 71, 4-term Blackman-Harris Eq. 81, HFT90D Eq. 171,
// HFT116D Eq. 175, HFT144D Eq. 179, to half a unit of the last printed digit) or, for SciPy's flat top and the 7-term
// Blackman-Harris window, whose sources print none, against (a0^2 + sum_k a_k^2 / 2) / a0^2 of their coefficients;
// the value at the ends, w(0), zero for Heinzel's flat tops (his Eq. 161); and the leakage of a tone between bins.
static void check_windows() {
    std::printf("the windows against their sources\n");
    struct Ref {
        WindowKind kind;
        const char* name;
        double nenbw;  // bins
        double tol;
    };
    const Ref refs[kWindowKinds] = {
        {WIN_RECT, "rectangular (Heinzel Eq. 56)", 1.0000, 5e-5},
        {WIN_HANN, "Hann (Heinzel Eq. 71)", 1.5000, 5e-5},
        {WIN_BLACKMAN_HARRIS, "Blackman-Harris, 4 terms (Heinzel Eq. 81)", 2.0044, 5e-5},
        {WIN_FLATTOP, "SciPy's flat top (from its coefficients)", 3.7702464474434287, 1e-12},
        {WIN_BLACKMAN_HARRIS_7, "Blackman-Harris, 7 terms (from its coefficients)", 2.6319050184450474, 1e-12},
        {WIN_HFT90D, "HFT90D (Heinzel Eq. 171)", 3.8832, 5e-5},
        {WIN_HFT116D, "HFT116D (Heinzel Eq. 175)", 4.2186, 5e-5},
        {WIN_HFT144D, "HFT144D (Heinzel Eq. 179)", 4.5386, 5e-5},
    };
    const uint32_t n = 8192;
    for (const Ref& r : refs) {
        WelchConfig c = {n, n / 2, 1, r.kind, static_cast<double>(kFs), true};
        Welch w;
        welch_init(&w, &c);
        char what[160];
        std::snprintf(what, sizeof(what), "%s: equivalent noise bandwidth (bins)", r.name);
        check(what, welch_enbw_bins(&w), r.nenbw, r.tol);
        welch_free(&w);
    }
    std::vector<double> win(n);
    for (WindowKind k : {WIN_HFT90D, WIN_HFT116D, WIN_HFT144D}) {
        window_fill_d(k, n, win.data());
        double peak = 0;
        for (double v : win) peak = std::max(peak, std::fabs(v));
        char what[160];
        std::snprintf(what, sizeof(what), "%s: w(0) over the peak, 0 for a continuous end (Heinzel Eq. 161)",
                      window_name(k));
        check(what, win[0] / peak, 0.0, 1e-15);
    }
    // A -20 dBFS tone at 1000 Hz, between bins at 8192 points (170.67 bins), one segment from index 0, the mean level
    // from 10 to 12 kHz: SciPy's flat top leaks -151.0 dBFS there in this segment (floor_flicker_tool, Section 63);
    // HFT144D's leakage lies below the float32 tone's own rounding, near -204 dBFS.
    Generator g;
    gen_init(&g, 1, kFs);
    gen_add_tone(&g, 1, 1000.0, 0.1, 0.0, 0, UINT64_MAX, 0);
    const std::vector<float> x = render(&g, n);
    gen_free(&g);
    for (WindowKind k : {WIN_FLATTOP, WIN_HFT144D}) {
        WelchConfig c = {n, n, 1, k, static_cast<double>(kFs), true};
        c.average = AVG_NONE;
        Welch w;
        welch_init(&w, &c);
        welch_feed(&w, x.data(), n, 0);
        std::vector<double> p(welch_bins(&w));
        welch_power(&w, 0, p.data());
        double s = 0;
        int m = 0;
        for (uint32_t b = 0; b < p.size(); ++b) {
            const double f = b * welch_bin_hz(&w);
            if (f >= 10000.0 && f <= 12000.0) {
                s += p[b];
                ++m;
            }
        }
        const double level = 10 * std::log10(2 * s / m);
        char what[160];
        std::snprintf(what, sizeof(what), "%s: a -20 dBFS tone between bins, mean level 10 to 12 kHz (dBFS)",
                      window_name(k));
        if (k == WIN_FLATTOP)
            check(what, level, -151.0, 0.1);
        else
            check(what, level < -190.0 ? 1 : 0, 1, 0);
        welch_free(&w);
    }
}

'''

PY_FUNC = '''def check_window_sources():
    """The window tables against their sources (framework_plan.md, Section 63; the sources are cited in
    engine/src/spectrum.cpp, window_fill_d): the noise bandwidths Heinzel et al. print, the ends of their flat tops, the
    first zero of every window's response, and the same numbers in the engine, the gateway, the client and the page."""
    print("window tables against their sources")
    from scm_client.processing import LOBE_HALF_WIDTH, WINDOWS
    root = Path(__file__).resolve().parents[2]
    # Heinzel, Ruediger and Schilling 2002, NENBW printed to four decimals (Eqs. 56, 71, 81, 171, 175, 179): to half a
    # unit of the last digit.
    printed = {"rect": 1.0000, "hann": 1.5000, "blackmanharris": 2.0044, "hft90d": 3.8832, "hft116d": 4.2186,
               "hft144d": 4.5386}
    for kind, value in printed.items():
        check(f"{kind}: NENBW against the value Heinzel et al. print (bins)", window_enbw_bins(kind), value, 5e-5)
    for kind in ("hft90d", "hft116d", "hft144d"):
        check(f"{kind}: w(0) = sum (-1)^k a_k, 0 for a continuous end (Heinzel Eq. 161)",
              sum((-1) ** k * ak for k, ak in enumerate(WINDOWS[kind])), 0.0, 1e-12)
    # The first zero: the window's response over one period (the limit of a long transform),
    # W(f) = sin(pi f) / pi * sum_m c_m f / (f^2 - m^2), c_m = (-1)^m a_m / a_0, is positive from 0 to the lobe half
    # width and changes sign there.
    for kind, a in WINDOWS.items():
        c = np.array([(-1) ** m * am / a[0] for m, am in enumerate(a)])
        m = np.arange(len(c))
        lobe = LOBE_HALF_WIDTH[kind]

        def resp(f):
            f = np.atleast_1d(np.asarray(f, dtype=float))
            terms = c[None, :] * f[:, None] / (f[:, None] ** 2 - m[None, :] ** 2)
            return np.sin(np.pi * f) / np.pi * np.sum(terms, axis=1)

        inside = resp(np.arange(5e-4, lobe, 1e-3))  # off the whole bins, where the formula is 0 / 0
        check(f"{kind}: response positive from 0 to {lobe} bins (1 = yes)", float(inside.min() > 0), 1.0, 0.0)
        check(f"{kind}: response changes sign at {lobe} bins (1 = yes)",
              float(resp(lobe - 1e-4)[0] > 0 > resp(lobe + 1e-4)[0]), 1.0, 0.0)
    # The page's table of noise bandwidths (frontend/web/fftdialog.js) against the coefficients.
    js = (root / "frontend" / "web" / "fftdialog.js").read_text(encoding="utf-8")
    body = re.search(r"const ENBW_BINS = \\{([^}]*)\\}", js).group(1)
    page = {k: float(v) for k, v in re.findall(r"(\\w+): ([0-9.]+)", body)}
    check("the page's ENBW table lists every window (1 = yes)", float(set(page) == set(WINDOWS)), 1.0, 0.0)
    for kind in WINDOWS:
        check(f"{kind}: the page's ENBW against the coefficients' (bins)", page.get(kind, math.nan),
              window_enbw_bins(kind), 1e-15)

    # The engine's, the gateway's and the client's coefficients, names, codes and lobe half widths are the same.
    def source(path):
        return re.sub(r"//[^\\n]*", "", (root / path).read_text(encoding="utf-8"))

    def array(text, name):
        hit = re.search(r"static const double " + name + r"\\[\\d*\\] = \\{([^}]*)\\}", text)
        return tuple(float(v) for v in hit.group(1).split(",")) if hit else None

    eng = source("engine/src/spectrum.cpp")
    gw = source("gateway/src/processing.cpp")
    sw = source("gateway/src/sweep_calc.cpp")
    pairs = {"hann": ("hann", "kHann"), "blackmanharris": ("bh", "kBH4"), "flattop": ("ft", "kFlattop"),
             "blackmanharris7": ("bh7", "kBH7"), "hft90d": ("hft90d", "kHFT90D"), "hft116d": ("hft116d", "kHFT116D"),
             "hft144d": ("hft144d", "kHFT144D")}
    for kind, (e, g) in pairs.items():
        check(f"{kind}: the engine's, the gateway's and the client's coefficients are equal (1 = yes)",
              float(array(eng, e) == array(gw, g) == tuple(WINDOWS[kind])), 1.0, 0.0)
    check("blackmanharris7: gateway/src/sweep_calc.cpp's copy is equal (1 = yes)",
          float(array(sw, "kBh7") == tuple(WINDOWS["blackmanharris7"])), 1.0, 0.0)
    codes = {k.lower().replace("_", ""): int(v)
             for k, v in re.findall(r"WIN_(\\w+) = (\\d+)", source("engine/src/spectrum.h"))}
    check("the engine's window codes equal layout.WINDOW_CODES (1 = yes)", float(codes == L.WINDOW_CODES), 1.0, 0.0)
    names = re.findall(r'"(\\w+)"', re.search(r"kWindowNames\\[kProcWindows\\] = \\{([^}]*)\\}", gw).group(1))
    check("the gateway's window names in the engine's code order (1 = yes)",
          float(names == sorted(L.WINDOW_CODES, key=L.WINDOW_CODES.get)), 1.0, 0.0)
    files_names = re.findall(r'"(\\w+)"', re.search(r"kWindowCodeNames\\[\\] = \\{([^}]*)\\}",
                                                    source("gateway/src/files.cpp")).group(1))
    check("gateway/src/files.cpp's window names are the same (1 = yes)", float(files_names == names), 1.0, 0.0)
    lobes = [int(v) for v in re.search(r"kLobeHalfWidth\\[kProcWindows\\] = \\{([^}]*)\\}", gw).group(1).split(",")]
    check("the gateway's lobe half widths equal the client's (1 = yes)",
          float(lobes == [LOBE_HALF_WIDTH[n] for n in names]), 1.0, 0.0)
    check("measure.LOBE_BY_CODE equals the client's lobe half widths (1 = yes)",
          float(measure.LOBE_BY_CODE == {L.WINDOW_CODES[n]: LOBE_HALF_WIDTH[n] for n in names}), 1.0, 0.0)


'''

PAGE_CHECKS = '''
    // The windows (framework_plan.md, Section 63): Heinzel's flat tops first in the spectrum's list, HFT144D the
    // default in index.html, SciPy's flat top kept; the same three in the spectrogram's list; HFT144D's ENBW line.
    const specWindows = elements["window"].options.map(o => o.value).join(", ");
    check(`the spectrum's window list ("${specWindows}")`,
          specWindows === "hft144d, hft116d, hft90d, flattop, blackmanharris7, blackmanharris, hann, rect" ? 1 : 0, 1, 0);
    check("index.html selects HFT144D as the spectrum's window (1 = yes)",
          /<select id="window" hidden>\\s*<option value="hft144d" selected>Flat top, HFT144D<\\/option>/.test(html) ? 1 : 0,
          1, 0);
    const sgWindows = elements["sg-window"].options.map(o => o.value).join(", ");
    check(`the spectrogram's window list ("${sgWindows}")`,
          sgWindows === "hann, blackmanharris, hft144d, hft116d, hft90d, flattop, rect" ? 1 : 0, 1, 0);
    deliver(JSON.stringify(Object.assign({}, state0, {spectrum: Object.assign({}, state0.spectrum, {window: "hft144d"})})));
    run("updateSpecInfo()");
    check(`the spectrum's line with HFT144D: bin 5.859 Hz, ENBW 26.59 Hz (4.5386 bins) ("${elements["spec-res"].textContent}")`,
          elements["spec-res"].textContent === "bin 5.859 Hz \\u00b7 ENBW 26.59 Hz" ? 1 : 0, 1, 0);
    deliver(JSON.stringify(state0));
    run("updateSpecInfo()");
'''

EDITS = [
    ("notes/framework/scripts_archive/engine_diagnostics/dsp_checks.cpp",
     "static void check_cross_spectrum() {\n", DSP_FUNC + "static void check_cross_spectrum() {\n"),
    ("notes/framework/scripts_archive/engine_diagnostics/dsp_checks.cpp",
     "    check_averaging();\n", "    check_averaging();\n    check_windows();\n"),
    ("frontend/checks/processing_checks.py",
     "import math\nimport sys\n", "import math\nimport re\nimport sys\n"),
    ("frontend/checks/processing_checks.py",
     "    for kind in (\"hann\", \"blackmanharris\", \"flattop\"):\n",
     "    for kind in (\"hann\", \"blackmanharris\", \"flattop\", \"hft90d\", \"hft116d\", \"hft144d\"):\n"),
    ("frontend/checks/processing_checks.py",
     "        tol = {\"hann\": 0.05, \"blackmanharris\": 0.01, \"flattop\": 0.005}[kind]\n",
     "        tol = {\"hann\": 0.05, \"blackmanharris\": 0.01, \"flattop\": 0.005, \"hft90d\": 0.005, \"hft116d\": 0.005,\n"
     "               \"hft144d\": 0.005}[kind]\n"),
    ("frontend/checks/processing_checks.py",
     "    for kind in (\"rect\", \"hann\", \"blackmanharris\", \"flattop\", \"blackmanharris7\"):\n"
     "        sp = Spectrum(fs, 1)\n",
     "    for kind in (\"rect\", \"hann\", \"blackmanharris\", \"flattop\", \"blackmanharris7\", \"hft90d\", \"hft116d\", \"hft144d\"):\n"
     "        sp = Spectrum(fs, 1)\n"),
    ("frontend/checks/processing_checks.py", "def main():\n", PY_FUNC + "def main():\n"),
    ("frontend/checks/processing_checks.py",
     "    check_fractional_octave()\n", "    check_fractional_octave()\n    check_window_sources()\n"),
    ("frontend/checks/page_logic_check.js",
     "          elements[\"sum-spectrum\"].textContent.endsWith(\"· ENBW 22.09 Hz\") ? 1 : 0, 1, 0);\n",
     "          elements[\"sum-spectrum\"].textContent.endsWith(\"· ENBW 22.09 Hz\") ? 1 : 0, 1, 0);\n" + PAGE_CHECKS),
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
            sys.exit(f"{path}: anchor found {n} times: {old[:90]!r}")
        texts[path] = texts[path].replace(crlf_old, crlf_new)
    for path, text in texts.items():
        (ROOT / path).write_bytes(text.encode("utf-8"))
        print("edited", path)


if __name__ == "__main__":
    main()
