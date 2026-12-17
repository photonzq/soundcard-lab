"""Impedance page: U2's type Custom, a real resistance entered in ohms (impedance_plan.md, Section 8.3; the user's
request and choices: the field beside the list, only the type counts as a change of settings, Custom starts at the
resistance of the type chosen before it).

Gateway:
- impedance_calc: "custom" is an input type; imp_input_ohm, imp_correct and imp_step_checks take the entered
  resistance (custom_ohm, 0 or less when none was entered: the line input's, as for an unknown type); the open's check
  names the value entered for Custom;
- impedance.cpp: the setting input_ohm (finite and above 0), in the state and a set's cfg once entered, in a
  measurement's settings and in the CSV header and the trace's info while the type is Custom; Custom chosen with no
  resistance entered yet starts at the resistance of the type before it; "Custom" in the texts of differing settings;
  the comparisons of settings keep comparing the type alone;
- preset.cpp: input_ohm saved and loaded with the impedance's settings.
Checks: gateway/checks/impedance_check.cpp gains part 5 (the input type Custom).

Each replacement must find its text exactly once; refuses to run twice. Files keep their line endings.
Run from the repository root.
"""
from pathlib import Path

EDITS = []


def edit(path, old, new):
    EDITS.append((path, old, new))


C = "gateway/src/impedance_calc.cpp"
H = "gateway/src/impedance_calc.h"
S = "gateway/src/impedance.cpp"
P = "gateway/src/preset.cpp"
K = "gateway/checks/impedance_check.cpp"

edit(H,
     "// The stated input resistance of each input type of the interface the plan was written for (impedance_plan.md,\n"
     "// Section 5.2): mic 3 kOhm, line 60 kOhm, instrument 1 MOhm. Used only where the open (series mode) or the load (shunt\n"
     "// mode) is skipped (Table 3) and for the checks of Section 5.7.\n",
     "// The stated input resistance of each input type of the interface the plan was written for (impedance_plan.md,\n"
     "// Section 5.2): mic 3 kOhm, line 60 kOhm, instrument 1 MOhm. Used only where the open (series mode) or the load (shunt\n"
     "// mode) is skipped (Table 3) and for the checks of Section 5.7. The type \"custom\" takes a real resistance the user\n"
     "// enters instead (custom_ohm below; impedance_plan.md, Section 8.3), not one of these.\n")
edit(H,
     "bool imp_is_input_type(const std::string& type);\n"
     "double imp_input_ohm(const std::string& type);  // the line input's for an unknown type, as INPUT_TYPES.get(..., line)\n",
     "bool imp_is_input_type(const std::string& type);  // one of kImpInputTypes, or \"custom\"\n"
     "// The type's stated resistance; for \"custom\" custom_ohm when it is above 0. The line input's for an unknown type, as\n"
     "// INPUT_TYPES.get(..., line), and for \"custom\" with no resistance entered.\n"
     "double imp_input_ohm(const std::string& type, double custom_ohm = 0.0);\n")
edit(H,
     "// input_type: input 2's type (kImpInputTypes), for the stand-ins.\n"
     "ImpResult imp_correct(bool series, const RVec& f, const CVec& h_m, const ImpStep* const steps[IMP_STEPS],\n"
     "                      const ImpElement& r_spec, const ImpElement& std_spec, const std::string& input_type, bool pchip);\n",
     "// input_type: input 2's type (kImpInputTypes or \"custom\"), for the stand-ins; custom_ohm: the resistance entered for\n"
     "// \"custom\" (imp_input_ohm).\n"
     "ImpResult imp_correct(bool series, const RVec& f, const CVec& h_m, const ImpStep* const steps[IMP_STEPS],\n"
     "                      const ImpElement& r_spec, const ImpElement& std_spec, const std::string& input_type, bool pchip,\n"
     "                      double custom_ohm = 0.0);\n")
edit(H,
     "void imp_step_checks(bool series, const ImpResult& result, const ImpElement& r_spec, const std::string& input_type,\n"
     "                     const bool measured[IMP_STEPS], std::string out[IMP_STEPS]);\n",
     "void imp_step_checks(bool series, const ImpResult& result, const ImpElement& r_spec, const std::string& input_type,\n"
     "                     const bool measured[IMP_STEPS], std::string out[IMP_STEPS], double custom_ohm = 0.0);\n")

edit(C,
     "bool imp_is_input_type(const std::string& type) {\n"
     "    for (int i = 0; i < IMP_INPUT_TYPES; ++i)\n"
     "        if (type == kImpInputTypes[i]) return true;\n"
     "    return false;\n"
     "}\n\n"
     "double imp_input_ohm(const std::string& type) {\n"
     "    for (int i = 0; i < IMP_INPUT_TYPES; ++i)\n"
     "        if (type == kImpInputTypes[i]) return kImpInputOhm[i];\n"
     "    return kImpInputOhm[1];\n"
     "}\n",
     "bool imp_is_input_type(const std::string& type) {\n"
     "    if (type == \"custom\") return true;  // a resistance the user enters (impedance_plan.md, Section 8.3)\n"
     "    for (int i = 0; i < IMP_INPUT_TYPES; ++i)\n"
     "        if (type == kImpInputTypes[i]) return true;\n"
     "    return false;\n"
     "}\n\n"
     "double imp_input_ohm(const std::string& type, double custom_ohm) {\n"
     "    if (type == \"custom\" && custom_ohm > 0.0 && std::isfinite(custom_ohm)) return custom_ohm;\n"
     "    for (int i = 0; i < IMP_INPUT_TYPES; ++i)\n"
     "        if (type == kImpInputTypes[i]) return kImpInputOhm[i];\n"
     "    return kImpInputOhm[1];\n"
     "}\n")
edit(C,
     "                      const ImpElement& r_spec, const ImpElement& std_spec, const std::string& input_type, bool pchip) {\n"
     "    ImpResult res;\n",
     "                      const ImpElement& r_spec, const ImpElement& std_spec, const std::string& input_type, bool pchip,\n"
     "                      double custom_ohm) {\n"
     "    ImpResult res;\n")
edit(C,
     "    Cx y_in2 = cx(1.0 / imp_input_ohm(input_type));\n",
     "    Cx y_in2 = cx(1.0 / imp_input_ohm(input_type, custom_ohm));\n")
edit(C,
     "    if (key == \"instrument\") return \"Instrument\";\n    return key;\n}\n",
     "    if (key == \"instrument\") return \"Instrument\";\n    if (key == \"custom\") return \"Custom\";\n    return key;\n}\n")
edit(C,
     "                     const bool measured[IMP_STEPS], std::string out[IMP_STEPS]) {\n"
     "    for (int s = 0; s < IMP_STEPS; ++s) out[s].clear();\n"
     "    double r_ohm = r_spec.ohm;\n"
     "    double r_in2 = imp_input_ohm(input_type);\n",
     "                     const bool measured[IMP_STEPS], std::string out[IMP_STEPS], double custom_ohm) {\n"
     "    for (int s = 0; s < IMP_STEPS; ++s) out[s].clear();\n"
     "    double r_ohm = r_spec.ohm;\n"
     "    double r_in2 = imp_input_ohm(input_type, custom_ohm);\n")
edit(C,
     "                            \", not within a factor \" + pyfmt(\"%g\", k) + \" of the \" + imp_ohm_text(r_in2) +\n"
     "                            \" stated for the type \" + input_type_name(input_type) +\n"
     "                            \": check the input type and the wiring\";\n",
     "                            \", not within a factor \" + pyfmt(\"%g\", k) + \" of the \" + imp_ohm_text(r_in2) +\n"
     "                            (input_type == \"custom\" ? std::string(\" entered for Custom\")\n"
     "                                                     : \" stated for the type \" + input_type_name(input_type)) +\n"
     "                            \": check the input type and the wiring\";\n")

edit(S,
     "    if (k == \"input_type\" && yyjson_is_str(v)) {\n"
     "        const std::string t = py_str(v);\n"
     "        if (t == \"mic\") return \"Mic\";\n"
     "        if (t == \"line\") return \"Line\";\n"
     "        if (t == \"instrument\") return \"Instrument\";\n"
     "        return t;\n"
     "    }\n",
     "    if (k == \"input_type\" && yyjson_is_str(v)) {\n"
     "        const std::string t = py_str(v);\n"
     "        if (t == \"mic\") return \"Mic\";\n"
     "        if (t == \"line\") return \"Line\";\n"
     "        if (t == \"instrument\") return \"Instrument\";\n"
     "        if (t == \"custom\") return \"Custom\";\n"
     "        return t;\n"
     "    }\n")
edit(S,
     "    std::string input_type;\n    int64_t outputs;\n",
     "    std::string input_type;\n"
     "    double input_ohm;  // U2's resistance entered for the type \"custom\", ohms; 0 until one is entered (Section 8.3)\n"
     "    int64_t outputs;\n")
edit(S,
     "    c.input_type = \"line\";\n    c.outputs = 1;\n",
     "    c.input_type = \"line\";\n    c.input_ohm = 0.0;\n    c.outputs = 1;\n")
edit(S,
     "    v = oget(m, \"input_type\");\n"
     "    if (v != nullptr && yyjson_is_str(v) && imp_is_input_type(yyjson_get_str(v))) c.input_type = yyjson_get_str(v);\n",
     "    const std::string type_before = c.input_type;\n"
     "    v = oget(m, \"input_type\");\n"
     "    if (v != nullptr && yyjson_is_str(v) && imp_is_input_type(yyjson_get_str(v))) c.input_type = yyjson_get_str(v);\n"
     "    // U2's resistance for Custom: a real number above 0, in ohms (impedance_plan.md, Section 8.3)\n"
     "    if ((v = oget(m, \"input_ohm\")) != nullptr && yyjson_is_num(v)) {\n"
     "        const double ohm = yyjson_get_num(v);\n"
     "        if (std::isfinite(ohm) && ohm > 0.0) c.input_ohm = ohm;\n"
     "    }\n"
     "    // Custom chosen before any resistance was entered starts at the resistance of the type chosen before it\n"
     "    if (c.input_type == \"custom\" && type_before != \"custom\" && !(c.input_ohm > 0.0))\n"
     "        c.input_ohm = imp_input_ohm(type_before);\n")
edit(S,
     "    jset_str(d, o, \"input_type\", c.input_type);\n    jset_int(d, o, \"outputs\", c.outputs);\n",
     "    jset_str(d, o, \"input_type\", c.input_type);\n"
     "    if (c.input_ohm > 0.0) jset_num(d, o, \"input_ohm\", c.input_ohm);  // once entered (Section 8.3)\n"
     "    jset_int(d, o, \"outputs\", c.outputs);\n")
edit(S,
     "    jset_str(d, o, \"input_type\", g_cfg.input_type);\n    jset_val(d, o, \"r\", spec_json(d, g_cfg.r));\n",
     "    jset_str(d, o, \"input_type\", g_cfg.input_type);\n"
     "    // recorded with the measurement while it applies; the comparisons of settings take the type alone (Section 8.3)\n"
     "    if (g_cfg.input_type == \"custom\") jset_num(d, o, \"input_ohm\", imp_input_ohm(\"custom\", g_cfg.input_ohm));\n"
     "    jset_val(d, o, \"r\", spec_json(d, g_cfg.r));\n")
edit(S,
     "    return imp_correct(is_series(), f, h_m, steps, g_cfg.r, g_cfg.std_, g_cfg.input_type, g_cfg.interp == \"pchip\");\n",
     "    return imp_correct(is_series(), f, h_m, steps, g_cfg.r, g_cfg.std_, g_cfg.input_type, g_cfg.interp == \"pchip\",\n"
     "                       g_cfg.input_ohm);\n")
edit(S,
     "        imp_step_checks(is_series(), res_g, g_cfg.r, g_cfg.input_type, measured, checks);\n",
     "        imp_step_checks(is_series(), res_g, g_cfg.r, g_cfg.input_type, measured, checks, g_cfg.input_ohm);\n")
edit(S,
     "        \"mode: \" + c.mode + \"; R: \" + spec_text(c.r) + \"; load standard: \" + spec_text(c.std_) + \"; U2's type: \" +\n"
     "            c.input_type + \"; U1 input \" + std::to_string(c.u1 + 1) + \", U2 input \" + std::to_string(c.u2 + 1),\n",
     "        \"mode: \" + c.mode + \"; R: \" + spec_text(c.r) + \"; load standard: \" + spec_text(c.std_) + \"; U2's type: \" +\n"
     "            c.input_type +\n"
     "            (c.input_type == \"custom\" ? \" \" + imp_ohm_text(imp_input_ohm(\"custom\", c.input_ohm)) : std::string()) +\n"
     "            \"; U1 input \" + std::to_string(c.u1 + 1) + \", U2 input \" + std::to_string(c.u2 + 1),\n")
edit(S,
     "    jset_str(d, info, \"input_type\", c.input_type);\n    jset_int(d, info, \"u1\", c.u1);\n",
     "    jset_str(d, info, \"input_type\", c.input_type);\n"
     "    if (c.input_type == \"custom\") jset_num(d, info, \"input_ohm\", imp_input_ohm(\"custom\", c.input_ohm));\n"
     "    jset_int(d, info, \"u1\", c.u1);\n")
edit(S,
     "    std::string input_type, mode, set_name, used_text;\n    double f = 0.0, t0 = std::nan(\"\");\n",
     "    std::string input_type, mode, set_name, used_text;\n    double input_ohm = 0.0;\n    double f = 0.0, t0 = std::nan(\"\");\n")
edit(S,
     "        input_type = g_cfg.input_type;\n        mode = g_cfg.mode;\n",
     "        input_type = g_cfg.input_type;\n        input_ohm = g_cfg.input_ohm;\n        mode = g_cfg.mode;\n")
edit(S,
     "        const ImpResult res = imp_correct(series, fv, h, steps, r_spec, std_spec, input_type, pchip);\n",
     "        const ImpResult res = imp_correct(series, fv, h, steps, r_spec, std_spec, input_type, pchip, input_ohm);\n")

edit(P,
     "    keys(d, s, c, {\"input_type\"});\n    jset_val(d, s, \"outputs\", outputs_list(d, inum(get(c, \"outputs\"), 1)));\n",
     "    keys(d, s, c, {\"input_type\", \"input_ohm\"});  // input_ohm: U2's resistance for Custom, once entered\n"
     "    jset_val(d, s, \"outputs\", outputs_list(d, inum(get(c, \"outputs\"), 1)));\n")
edit(P,
     "        unknown(\"impedance\", x, {\"mode\", \"u1\", \"u2\", \"input_type\", \"outputs\", \"dbfs\", \"r\", \"low_hz\", \"high_hz\", \"points\",\n",
     "        unknown(\"impedance\", x, {\"mode\", \"u1\", \"u2\", \"input_type\", \"input_ohm\", \"outputs\", \"dbfs\", \"r\", \"low_hz\",\n"
     "                                 \"high_hz\", \"points\",\n")
edit(P,
     "        keys(o.d, o.o, x, {\"mode\", \"input_type\", \"dbfs\", \"r\", \"low_hz\", \"high_hz\", \"points\", \"settle_ms\", \"dwell_ms\", \"std\",\n",
     "        keys(o.d, o.o, x, {\"mode\", \"input_type\", \"input_ohm\", \"dbfs\", \"r\", \"low_hz\", \"high_hz\", \"points\", \"settle_ms\",\n"
     "                           \"dwell_ms\", \"std\",\n")

# ---- the check: part 5 --------------------------------------------------------------------------------------------------
edit(K,
     "//   4. Each panel's reply, with its level, is tagged with the page whose request it answers, a sweep's end with the\n"
     "//      page that started it, and leaves the other panels' replies alone; a warning of other signals on the driven\n"
     "//      outputs stays in its panel while the last reply keeps the whole text.\n",
     "//   4. Each panel's reply, with its level, is tagged with the page whose request it answers, a sweep's end with the\n"
     "//      page that started it, and leaves the other panels' replies alone; a warning of other signals on the driven\n"
     "//      outputs stays in its panel while the last reply keeps the whole text.\n"
     "//   5. U2's type Custom (impedance_plan.md, Section 8.3): the resistance it stands in with, the correction with it\n"
     "//      against the fixed type of the same resistance, and the settings: Custom first chosen starts at the type before\n"
     "//      it, a resistance entered is kept across a change of type, a value that is not above 0 is refused.\n")
edit(K,
     "int main() {\n    std::string t1, t2;\n",
     "// The number at a dotted path of the state message, NaN when it is missing or not a number.\n"
     "static double state_number(const std::string& path) {\n"
     "    std::string state = gw_state_message();\n"
     "    yyjson_doc* sd = yyjson_read(state.data(), state.size(), YYJSON_READ_ALLOW_INF_AND_NAN);\n"
     "    yyjson_val* v = sd ? yyjson_doc_get_root(sd) : nullptr;\n"
     "    for (size_t start = 0; v != nullptr;) {\n"
     "        const size_t dot = path.find('.', start);\n"
     "        const std::string key = path.substr(start, dot == std::string::npos ? std::string::npos : dot - start);\n"
     "        v = yyjson_is_obj(v) ? yyjson_obj_getn(v, key.data(), key.size()) : nullptr;\n"
     "        if (dot == std::string::npos) break;\n"
     "        start = dot + 1;\n"
     "    }\n"
     "    const double out = v != nullptr && yyjson_is_num(v) ? yyjson_get_num(v) : std::nan(\"\");\n"
     "    if (sd) yyjson_doc_free(sd);\n"
     "    return out;\n"
     "}\n\n"
     "static void check_number(const std::string& name, double v, double r, double tol) {\n"
     "    const double err = std::fabs(v - r);\n"
     "    report(err <= tol, name, num(v), num(r), std::isnan(err) ? INFINITY : err, tol);\n"
     "}\n\n"
     "static void custom_type() {\n"
     "    std::printf(\"--- 5. U2's type Custom\\n\");\n"
     "    check_int(\"custom is an input type (1 = yes)\", imp_is_input_type(\"custom\") ? 1 : 0, 1);\n"
     "    check_number(\"Custom with 12 kOhm entered stands in with it (Ohm)\", imp_input_ohm(\"custom\", 12e3), 12e3, 0);\n"
     "    check_number(\"Custom with nothing entered: the line input's (Ohm)\", imp_input_ohm(\"custom\"), 60e3, 0);\n"
     "    check_number(\"Line ignores a custom resistance (Ohm)\", imp_input_ohm(\"line\", 12e3), 60e3, 0);\n"
     "    // the correction with every step skipped, where U2's input enters only as the stand-in: Custom at 1 MOhm is the\n"
     "    // Instrument type exactly, and Custom at 12 kOhm in the series mode is Z_raw in parallel with -12 kOhm, so\n"
     "    // that 1/Z = 1/Z_raw - 1/12 kOhm\n"
     "    const RVec f = {100.0, 1000.0, 10000.0};\n"
     "    const CVec h = {cx(0.5), Cx{0.3, 0.1}, Cx{0.1, -0.05}};\n"
     "    const ImpStep* none[IMP_STEPS] = {nullptr, nullptr, nullptr, nullptr};\n"
     "    const ImpElement r100{100.0, \"none\", 0.0, 0.0};\n"
     "    for (bool series : {true, false}) {\n"
     "        const std::string mode = series ? \"series\" : \"shunt\";\n"
     "        const ImpResult a = imp_correct(series, f, h, none, r100, r100, \"instrument\", false);\n"
     "        const ImpResult b = imp_correct(series, f, h, none, r100, r100, \"custom\", false, 1e6);\n"
     "        check_cvec(\"Custom 1 MOhm against Instrument, every step skipped, \" + mode + \": Z\", b.z, a.z, 0.0);\n"
     "    }\n"
     "    const ImpResult s12 = imp_correct(true, f, h, none, r100, r100, \"custom\", false, 12e3);\n"
     "    CVec want(f.size());\n"
     "    for (size_t i = 0; i < f.size(); ++i) {\n"
     "        const Cx zr = cx(100.0) * h[i] / (cx(1.0) - h[i]);\n"
     "        want[i] = cx(1.0) / (cx(1.0) / zr - cx(1.0 / 12e3));\n"
     "    }\n"
     "    check_cvec(\"Custom 12 kOhm, series, every step skipped: 1/Z = 1/Z_raw - 1/12 kOhm\", s12.z, want, 1e-9);\n"
     "    // the settings through the page's messages\n"
     "    auto send = [](const std::string& body) {\n"
     "        Msg m;\n"
     "        if (msg_parse(body.data(), body.size(), &m)) {\n"
     "            m.page = 1;\n"
     "            gw_handle(\"impedance\", &m);\n"
     "            msg_free(&m);\n"
     "        }\n"
     "    };\n"
     "    send(R\"({\"type\":\"impedance\",\"action\":\"settings\",\"input_type\":\"instrument\"})\");\n"
     "    const double before = state_number(\"impedance.cfg.input_ohm\");\n"
     "    send(R\"({\"type\":\"impedance\",\"action\":\"settings\",\"input_type\":\"custom\"})\");\n"
     "    check_text(\"Custom chosen: the type\", state_path(\"impedance.cfg.input_type\"), \"custom\");\n"
     "    if (std::isnan(before))\n"
     "        check_number(\"Custom first chosen after Instrument starts at 1 MOhm (Ohm)\",\n"
     "                     state_number(\"impedance.cfg.input_ohm\"), 1e6, 0);\n"
     "    send(R\"({\"type\":\"impedance\",\"action\":\"settings\",\"input_ohm\":12000})\");\n"
     "    check_number(\"12 kOhm entered (Ohm)\", state_number(\"impedance.cfg.input_ohm\"), 12e3, 0);\n"
     "    send(R\"({\"type\":\"impedance\",\"action\":\"settings\",\"input_ohm\":-5})\");\n"
     "    check_number(\"-5 Ohm refused: 12 kOhm kept (Ohm)\", state_number(\"impedance.cfg.input_ohm\"), 12e3, 0);\n"
     "    send(R\"({\"type\":\"impedance\",\"action\":\"settings\",\"input_ohm\":0})\");\n"
     "    check_number(\"0 Ohm refused: 12 kOhm kept (Ohm)\", state_number(\"impedance.cfg.input_ohm\"), 12e3, 0);\n"
     "    send(R\"({\"type\":\"impedance\",\"action\":\"settings\",\"input_type\":\"mic\"})\");\n"
     "    send(R\"({\"type\":\"impedance\",\"action\":\"settings\",\"input_type\":\"custom\"})\");\n"
     "    check_number(\"Custom chosen again after Mic keeps the 12 kOhm entered (Ohm)\",\n"
     "                 state_number(\"impedance.cfg.input_ohm\"), 12e3, 0);\n"
     "    send(R\"({\"type\":\"impedance\",\"action\":\"settings\",\"input_type\":\"line\"})\");\n"
     "}\n\n"
     "int main() {\n    std::string t1, t2;\n")
edit(K,
     "    run_in_progress();\n    panel_tags();\n    gw_unlock();\n",
     "    run_in_progress();\n    panel_tags();\n    custom_type();\n    gw_unlock();\n")


def main():
    if "\"custom\"" in Path(C).read_text(encoding="utf-8"):
        raise SystemExit("the change is there already: nothing written")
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


if __name__ == "__main__":
    main()
