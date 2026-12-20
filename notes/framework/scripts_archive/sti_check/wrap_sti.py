"""One-off: wrap the STI build's lines over 120 characters. Argument: the repository root."""
import sys
from pathlib import Path

R = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
EDITS = {
    "gateway/src/sti.cpp": [
        ("        if ((i & 4095) == 0) z = std::complex<double>(std::cos(w * static_cast<double>(i)), std::sin(w * static_cast<double>(i)));",
         "        if ((i & 4095) == 0) {\n            const double a = w * static_cast<double>(i);\n"
         "            z = std::complex<double>(std::cos(a), std::sin(a));\n        }"),
        ("        const double iam = k == 0 ? 0.0 : std::pow(10.0, sti_masking_slope_db(10.0 * std::log10(ik[k - 1])) / 10.0) * ik[k - 1];",
         "        const double iam =\n            k == 0 ? 0.0 : std::pow(10.0, sti_masking_slope_db(10.0 * std::log10(ik[k - 1])) / 10.0) * ik[k - 1];"),
        ("    const auto at = [&](int64_t f) { return static_cast<double>(imp.samples[static_cast<size_t>(f - imp.first_frame)]); };",
         "    const auto at = [&](int64_t f) {\n        return static_cast<double>(imp.samples[static_cast<size_t>(f - imp.first_frame)]);\n    };"),
        ("yyjson_mut_val* sti_json(yyjson_mut_doc* d, const StiMtf& mtf, const StiLevels* levels, const std::string& speech_source,\n"
         "                         const std::string& noise_source, const std::string& levels_note) {",
         "yyjson_mut_val* sti_json(yyjson_mut_doc* d, const StiMtf& mtf, const StiLevels* levels,\n"
         "                         const std::string& speech_source, const std::string& noise_source,\n"
         "                         const std::string& levels_note) {"),
    ],
    "gateway/src/sti.h": [
        ("// The speech transmission index (STI) from a measured impulse response and the levels at the listener\n"
         "// (framework_plan.md, Section 106; interfaces.md, Section 13.6). The response gives, per octave from 125 Hz to 8 kHz, the\n"
         "// modulation transfer",
         "// The speech transmission index (STI) from a measured impulse response and the levels at the listener\n"
         "// (framework_plan.md, Section 106; interfaces.md, Section 13.6). The response gives, per octave from 125 Hz to 8 kHz,\n"
         "// the modulation transfer"),
        ("// IEC 60268-16:2020 Tables A.1 (male weights alpha_k and redundancy factors beta_k), A.3 (absolute speech reception\n"
         "// threshold A_k, dB SPL) and A.4 (male speech: octave levels relative to the A-weighted speech level, dB), from 125 Hz to\n"
         "// 8 kHz,",
         "// IEC 60268-16:2020 Tables A.1 (male weights alpha_k and redundancy factors beta_k), A.3 (absolute speech reception\n"
         "// threshold A_k, dB SPL) and A.4 (male speech: octave levels relative to the A-weighted speech level, dB), from 125 Hz\n"
         "// to 8 kHz,"),
        ("yyjson_mut_val* sti_json(yyjson_mut_doc* d, const StiMtf& mtf, const StiLevels* levels, const std::string& speech_source,\n"
         "                         const std::string& noise_source, const std::string& levels_note);",
         "yyjson_mut_val* sti_json(yyjson_mut_doc* d, const StiMtf& mtf, const StiLevels* levels,\n"
         "                         const std::string& speech_source, const std::string& noise_source,\n"
         "                         const std::string& levels_note);"),
    ],
    "gateway/src/sti_levels.cpp": [
        ("// ---- the octave meter (sti_levels.h) -----------------------------------------------------------------------------------",
         "// ---- the octave meter (sti_levels.h) ----------------------------------------------------------------------------------"),
        ("// ---- the module ------------------------------------------------------------------------------------------------------",
         "// ---- the module -----------------------------------------------------------------------------------------------------"),
    ],
    "gateway/checks/sti_check.cpp": [
        ('    std::printf("  %s %s: value %.10g, reference %.10g, error %.3g, tolerance %.3g\\n", ok ? "ok  " : "FAIL", name.c_str(),\n'
         "                value, reference, err, tol);",
         '    std::printf("  %s %s: value %.10g, reference %.10g, error %.3g, tolerance %.3g\\n", ok ? "ok  " : "FAIL",\n'
         "                name.c_str(), value, reference, err, tol);"),
        ("// The closed form of an exponential decay (Eq. 433 for h^2 ~ exp(-13.8 t/T)), the same in every octave, through Eq. 436.",
         "// The closed form of an exponential decay (Eq. 433 for h^2 ~ exp(-13.8 t/T)), the same in every octave, through\n"
         "// Eq. 436."),
        ("        imp.samples[pre + i] = static_cast<float>(portable_normal(g) * std::exp(-6.9 * static_cast<double>(i) / (kFs * T)));",
         "        imp.samples[pre + i] =\n"
         "            static_cast<float>(portable_normal(g) * std::exp(-6.9 * static_cast<double>(i) / (kFs * T)));"),
        ('        check("attenuation at the next octave\'s centre, at least 52 dB (1 = yes)", -20.0 * std::log10(std::abs(h[1])) >= 52.0,\n'
         "              1, 0);",
         '        check("attenuation at the next octave\'s centre, at least 52 dB (1 = yes)",\n'
         "              -20.0 * std::log10(std::abs(h[1])) >= 52.0, 1, 0);"),
        ('        check("noise and auditory terms applied (2 = both)", (r.noise_applied ? 1 : 0) + (r.auditory_applied ? 1 : 0), 2, 0);',
         '        check("noise and auditory terms applied (2 = both)", (r.noise_applied ? 1 : 0) + (r.auditory_applied ? 1 : 0),\n'
         "              2, 0);"),
        ('        check("defaults: no noise, absolute (2 = absolute and no noise)", (lv.absolute ? 1 : 0) + (lv.has_noise ? 0 : 1),\n'
         "              2, 0);",
         '        check("defaults: no noise, absolute (2 = absolute and no noise)",\n'
         "              (lv.absolute ? 1 : 0) + (lv.has_noise ? 0 : 1), 2, 0);"),
        ("        const double lk[kStiBands] = {-20, -21, -22, -23, -24, -25, -26}, ln[kStiBands] = {-30, -31, -32, -33, -34, -35, -36};",
         "        const double lk[kStiBands] = {-20, -21, -22, -23, -24, -25, -26};\n"
         "        const double ln[kStiBands] = {-30, -31, -32, -33, -34, -35, -36};"),
        ('                if (sent[i].find(std::string("\\"type\\":\\"") + type + "\\"") != std::string::npos) return static_cast<int>(i);',
         '                if (sent[i].find(std::string("\\"type\\":\\"") + type + "\\"") != std::string::npos)\n'
         "                    return static_cast<int>(i);"),
        ('        check("fra_sti: the STI with the speech at 66 dB(A)", o ? yyjson_get_num(yyjson_obj_get(o, "sti")) : kNaN, want.sti,\n'
         "              1e-12);",
         '        check("fra_sti: the STI with the speech at 66 dB(A)", o ? yyjson_get_num(yyjson_obj_get(o, "sti")) : kNaN,\n'
         "              want.sti, 1e-12);"),
    ],
}
for rel, pairs in EDITS.items():
    p = R / rel
    s = p.read_text(encoding="utf-8")
    for a, b in pairs:
        assert s.count(a) == 1, (rel, a[:70])
        s = s.replace(a, b)
    p.write_text(s, encoding="utf-8")
    long = [(i, len(l)) for i, l in enumerate(s.splitlines(), 1) if len(l) > 120]
    print(rel, "long:", long)
