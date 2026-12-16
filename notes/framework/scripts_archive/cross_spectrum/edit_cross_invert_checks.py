"""Checks for the inverted second input (plan Section 85.6, the user's case 3 of Section 85.5):

- engine/diagnostics/spectrum_extras_checks.cpp, new part 5: channel b inverted gives -1 at the true lag in both
  correlations; with invert the peak is at the lag with height 1; the cross-spectrum is exactly the negative; Off
  drops the invert;
- engine/diagnostics/core_checks.cpp: the live cross row with invert is flagged RESF_CROSS_INVERTED, its real part
  is not positive (-300 dB), its magnitude unchanged;
- gateway/checks/main_check.cpp: the peak finder on a negative parabola (lag and negative height), no peak only for a
  row of zeros (the old check of a row without a positive value no longer holds), and the gateway's own spectrum
  with invert giving exactly the negative cross-spectrum;
- gateway/checks/data/main_gateway.json (reference data, maintained with the change): code 37 gains iargs[3] = 0 in
  every recorded command, and args.spectrum gains a case with "invert": true whose code 37 carries iargs[3] = 1.

Each replacement must find its text exactly once; refuses to run twice. Run from the repository root.
"""
import copy
import json
from pathlib import Path

EDITS = []


def edit(path, old, new):
    EDITS.append((path, old, new))


edit("engine/diagnostics/spectrum_extras_checks.cpp",
     "//  4. Rejection: of 20 segments, the 5 holding a sample at 0.9995 FS are counted and left out; with rejection off, all\n"
     "//     20 are averaged.\n",
     "//  4. Rejection: of 20 segments, the 5 holding a sample at 0.9995 FS are counted and left out; with rejection off, all\n"
     "//     20 are averaged.\n"
     "//  5. Channel b inverted (plan Section 85.6): both correlations read -1 at the true lag; with channel b taken with the\n"
     "//     opposite sign the peak is at the lag with height 1; the cross-spectrum is exactly the negative; Off drops it.\n")
edit("engine/diagnostics/spectrum_extras_checks.cpp",
     "        check(what + \": the count starts again with the average\", static_cast<double>(w.rejected), 0.0, 0.0);\n"
     "        welch_free(&w);\n"
     "    }\n"
     "    std::printf(\"%d checks, %d failed\\n\", g_checks, g_failures);\n",
     "        check(what + \": the count starts again with the average\", static_cast<double>(w.rejected), 0.0, 0.0);\n"
     "        welch_free(&w);\n"
     "    }\n"
     "    std::printf(\"5. channel b inverted, and taken with the opposite sign\\n\");\n"
     "    {\n"
     "        auto x = pair(nfft * 40, 37, 0.0, false, 7);\n"
     "        for (size_t i = 0; i < x.size() / 2; ++i) x[2 * i + 1] = -x[2 * i + 1];\n"
     "        for (bool phat : {false, true}) {\n"
     "            const CrossForm form = phat ? CROSS_CORRELATION_PHAT : CROSS_CORRELATION;\n"
     "            const std::string what = std::string(phat ? \"phase transform\" : \"plain\") + \", b inverted\";\n"
     "            Welch w = make(nfft, false, form);\n"
     "            welch_feed(&w, x.data(), x.size() / 2, 0);\n"
     "            std::vector<double> r(welch_bins(&w));\n"
     "            welch_correlation(&w, phat, r.data());\n"
     "            check(what + \": the value at lag 37\", r[nfft / 4 + 37], -1.0, 0.03);\n"
     "            check(\"... taken with the opposite sign: set\", welch_set_cross(&w, form, 0, 1, true) ? 1.0 : 0.0, 1.0, 0.0);\n"
     "            welch_feed(&w, x.data(), x.size() / 2, 0);\n"
     "            const Peak p = peak_of(w, phat);\n"
     "            check(what + \", taken with the opposite sign: lag of the peak (frames)\", p.lag, 37, 0.0);\n"
     "            check(what + \", taken with the opposite sign: height of the peak\", p.height, 1.0, 0.03);\n"
     "            welch_free(&w);\n"
     "        }\n"
     "        Welch a = make(1024, false, CROSS_REAL), b = make(1024, false, CROSS_REAL);\n"
     "        welch_set_cross(&b, CROSS_REAL, 0, 1, true);\n"
     "        welch_feed(&a, x.data(), x.size() / 2, 0);\n"
     "        welch_feed(&b, x.data(), x.size() / 2, 0);\n"
     "        std::vector<double> ga(2 * welch_bins(&a)), gb(2 * welch_bins(&b));\n"
     "        welch_cross(&a, false, ga.data());\n"
     "        welch_cross(&b, false, gb.data());\n"
     "        double worst = 0.0, big = 0.0;\n"
     "        for (size_t k = 0; k < ga.size(); ++k) {\n"
     "            worst = std::fmax(worst, std::fabs(ga[k] + gb[k]));\n"
     "            big = std::fmax(big, std::fabs(ga[k]));\n"
     "        }\n"
     "        check(\"cross-spectrum taken with b's sign reversed: largest |G + G'| (exactly the negative)\", worst, 0.0, 0.0);\n"
     "        check(\"... of a cross-spectrum that is not zero (1 = largest |G| above 0)\", big > 0.0 ? 1.0 : 0.0, 1.0, 0.0);\n"
     "        welch_set_cross(&b, CROSS_OFF, 0, 1, true);\n"
     "        check(\"Off drops the opposite sign (1 = still set)\", b.cross_invert ? 1.0 : 0.0, 0.0, 0.0);\n"
     "        welch_free(&a);\n"
     "        welch_free(&b);\n"
     "    }\n"
     "    std::printf(\"%d checks, %d failed\\n\", g_checks, g_failures);\n")

edit("engine/diagnostics/core_checks.cpp",
     "    live_spectrum_cross(&L, CROSS_MAGNITUDE, 0, 1);\n"
     "    reader_start_at(&L.reader, 0);\n"
     "    live_poll(&L);\n"
     "    results_read(mem.p, 1, &hdr, vals.data(), vals.size());\n"
     "    check(\"cross row, magnitude at 1 kHz (dB)\", vals[2 * 2401 + 100], 20.0 * std::log10(0.25), 1e-3);\n",
     "    check(\"spectrum with the cross row: channel b as it is (0 = not flagged inverted)\",\n"
     "          (hdr.flags & RESF_CROSS_INVERTED) != 0, 0, 0);\n"
     "    // Channel b taken with the opposite sign (plan Section 85.6): G_01 = -|X|^2 e^(i pi/4), so the real part is\n"
     "    // negative and written as -300 dB, the magnitude stays, and the result says so.\n"
     "    check(\"cross row set, channel b taken with the opposite sign\", live_spectrum_cross(&L, CROSS_REAL, 0, 1, true), 1, 0);\n"
     "    reader_start_at(&L.reader, 0);\n"
     "    live_poll(&L);\n"
     "    results_read(mem.p, 1, &hdr, vals.data(), vals.size());\n"
     "    check(\"channel b inverted: flagged\", (hdr.flags & RESF_CROSS_INVERTED) != 0, 1, 0);\n"
     "    check(\"channel b inverted: real part at 1 kHz, not positive (dB)\", vals[2 * 2401 + 100], -300.0, 0);\n"
     "    live_spectrum_cross(&L, CROSS_MAGNITUDE, 0, 1, true);\n"
     "    reader_start_at(&L.reader, 0);\n"
     "    live_poll(&L);\n"
     "    results_read(mem.p, 1, &hdr, vals.data(), vals.size());\n"
     "    check(\"channel b inverted: magnitude at 1 kHz unchanged (dB)\", vals[2 * 2401 + 100], 20.0 * std::log10(0.25), 1e-3);\n"
     "    live_spectrum_cross(&L, CROSS_MAGNITUDE, 0, 1);\n"
     "    reader_start_at(&L.reader, 0);\n"
     "    live_poll(&L);\n"
     "    results_read(mem.p, 1, &hdr, vals.data(), vals.size());\n"
     "    check(\"cross row, magnitude at 1 kHz (dB)\", vals[2 * 2401 + 100], 20.0 * std::log10(0.25), 1e-3);\n"
     "    check(\"cross row, channel b as it is again (0 = not flagged inverted)\", (hdr.flags & RESF_CROSS_INVERTED) != 0, 0, 0);\n")

edit("gateway/checks/main_check.cpp",
     "        std::vector<float> neg(nr, -0.1f);\n"
     "        check_num(\"correlation peak of a row without a positive value: valid (0 = no)\",\n"
     "                  meas_correlation_peak(neg.data(), nr, centre, fs).valid ? 1.0 : 0.0, 0.0, 0);\n",
     "        // An inverted pair (plan Section 85.6): the value of largest magnitude is the negative parabola's vertex, and\n"
     "        // the height keeps its sign.\n"
     "        for (double lag : {37.3, -12.75}) {\n"
     "            std::vector<float> r(nr);\n"
     "            for (uint32_t k = 0; k < nr; ++k) {\n"
     "                const double dk = static_cast<double>(k) - centre - lag;\n"
     "                r[k] = static_cast<float>(-std::max(0.8 - 0.01 * dk * dk, -0.2));\n"
     "            }\n"
     "            const MeasCorrelation m = meas_correlation_peak(r.data(), nr, centre, fs);\n"
     "            const std::string nm = \"correlation peak of a negative parabola at lag \" + num_text(lag);\n"
     "            check_num(nm + \": valid\", m.valid ? 1.0 : 0.0, 1.0, 0);\n"
     "            check_num(nm + \": lag (frames)\", m.lag_frames, lag, 1e-5);\n"
     "            check_num(nm + \": peak, negative\", m.peak, -0.8, 1e-6);\n"
     "        }\n"
     "        std::vector<float> zero(nr, 0.0f);\n"
     "        check_num(\"correlation peak of a row of zeros: valid (0 = no)\",\n"
     "                  meas_correlation_peak(zero.data(), nr, centre, fs).valid ? 1.0 : 0.0, 0.0, 0);\n")
edit("gateway/checks/main_check.cpp",
     "        const MeasCorrelation e = meas_correlation_peak(edge.data(), nr, centre, fs);\n"
     "        check_num(\"correlation peak at the first lag: lag (frames, no interpolation)\", e.lag_frames, -100.0, 0);\n"
     "    }\n",
     "        const MeasCorrelation e = meas_correlation_peak(edge.data(), nr, centre, fs);\n"
     "        check_num(\"correlation peak at the first lag: lag (frames, no interpolation)\", e.lag_frames, -100.0, 0);\n"
     "    }\n"
     "    // The gateway's own spectrum with channel b taken with the opposite sign (plan Section 85.6): the setting starts\n"
     "    // the average again, and the cross-spectrum of the same frames is exactly the negative.\n"
     "    {\n"
     "        const uint32_t nb = 1024;\n"
     "        std::vector<float> x(2 * nb);\n"
     "        for (uint32_t k = 0; k < nb; ++k) {\n"
     "            const double t = static_cast<double>(k);\n"
     "            x[2 * k] = static_cast<float>(0.5 * std::sin(2.0 * 3.14159265358979 * 37.0 * t / nb));\n"
     "            x[2 * k + 1] = static_cast<float>(0.25 * std::sin(2.0 * 3.14159265358979 * 37.0 * t / nb + 0.7) +\n"
     "                                              0.01 * std::cos(0.37 * t));\n"
     "        }\n"
     "        Spectrum sp;\n"
     "        spectrum_init(&sp, 48000.0, 2);\n"
     "        spectrum_configure(&sp, nb, window_code(\"hann\"), SPEC_LINEAR, LEN_UNBOUNDED, 1, 1.0, XS_REAL, true, 0, 1, 0.5);\n"
     "        std::vector<double> g0, g1;\n"
     "        spectrum_feed_triggered(&sp, x.data(), nb);\n"
     "        check_int(\"own spectrum: a cross-spectrum (1 = yes)\", spectrum_cross_power(&sp, &g0) ? 1 : 0, 1);\n"
     "        spectrum_set_invert(&sp, true);\n"
     "        check_int(\"own spectrum, b taken with the opposite sign: the average starts again (segments)\", sp.segments, 0);\n"
     "        spectrum_feed_triggered(&sp, x.data(), nb);\n"
     "        check_int(\"own spectrum, b taken with the opposite sign: a cross-spectrum (1 = yes)\",\n"
     "                  spectrum_cross_power(&sp, &g1) ? 1 : 0, 1);\n"
     "        double worst = 0.0, big = 0.0;\n"
     "        for (size_t k = 0; k < g0.size() && k < g1.size(); ++k) {\n"
     "            worst = std::max(worst, std::fabs(g0[k] + g1[k]));\n"
     "            big = std::max(big, std::fabs(g0[k]));\n"
     "        }\n"
     "        check_num(\"own spectrum, b taken with the opposite sign: largest |G + G'| (exactly the negative)\", worst, 0.0, 0.0);\n"
     "        check_int(\"... of a cross-spectrum that is not zero (1 = largest |G| above 0)\", big > 0.0 ? 1 : 0, 1);\n"
     "        spectrum_free(&sp);\n"
     "    }\n")


def reference(path):
    """code 37 gains iargs[3] = 0 everywhere; args.spectrum gains an inverted copy of its real-part case."""
    p = Path(path)
    d = json.loads(p.read_text(encoding="utf-8"))
    count = 0

    def walk(o):
        nonlocal count
        if isinstance(o, dict):
            if o.get("code") == 37 and isinstance(o.get("iargs"), list):
                if len(o["iargs"]) != 3:
                    raise SystemExit(f"a code 37 with {len(o['iargs'])} iargs: nothing written")
                o["iargs"].append(0)
                count += 1
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    walk(d)
    real = [c for c in d["args"]["spectrum"] if c["cfg"].get("cross") == "real"]
    if not real:
        raise SystemExit("no real-part case in args.spectrum: nothing written")
    case = copy.deepcopy(real[0])
    case["cfg"]["invert"] = True
    for c in case["commands"]:
        if c["code"] == 37:
            c["iargs"][3] = 1
    d["args"]["spectrum"].append(case)
    p.write_text(json.dumps(d), encoding="utf-8")
    print(f"{path}: {count} code 37 commands gained iargs[3] = 0; an inverted real-part case added")


def main():
    if "taken with the opposite sign" in Path("engine/diagnostics/core_checks.cpp").read_text(encoding="utf-8"):
        raise SystemExit("the checks are there already: nothing written")
    texts = {}
    for path, old, new in EDITS:
        if path not in texts:
            raw = Path(path).read_bytes().decode("utf-8")
            texts[path] = [raw.replace("\r\n", "\n"), "\r\n" if "\r\n" in raw else "\n"]
        t = texts[path][0]
        if t.count(old) != 1:
            raise SystemExit(f"{path}: the text to replace occurs {t.count(old)} times, expected 1; nothing written:\n{old}")
        texts[path][0] = t.replace(old, new)
    for path, (t, nl) in texts.items():
        Path(path).write_bytes(t.replace("\n", nl).encode("utf-8"))
        print(f"{path}: edited")
    reference("gateway/checks/data/main_gateway.json")


if __name__ == "__main__":
    main()
