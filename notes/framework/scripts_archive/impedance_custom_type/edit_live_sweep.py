"""The Impedance page's device sweep drawn as it measures (impedance_plan.md, Section 9.6; the user's go-ahead with the
choices proposed: the plots switch to the new sweep at its first point and fill in, the partial points stay marked
incomplete after Cancel or a failure while Save, ZMA, Clear and T/S keep the last complete sweep, and only the device's
sweep is drawn live).

- gateway/src/fra.cpp: a partial stepped result of a run the Impedance page started goes to impedance_on_fra_partial;
- gateway/src/impedance.cpp: the impedance_result message is built by one function for a complete sweep and for the
  points so far; impedance_on_fra_partial corrects the device sweep's points so far with the calibration in force and
  sends them with "partial": true, and stores nothing; impedance.h declares it;
- frontend/web/impedance.js: a partial result is drawn on the band set for the sweep (Start to Stop), so that the axes
  do not rescale with every point; the result bar says measuring or incomplete with the points so far; Save result CSV,
  Save ZMA, Clear and the T/S captures wait for a complete sweep;
- checks: gateway/checks/impedance_check.cpp part 7, frontend/checks/impedance_page_check.js.
Each replacement must find its text exactly once; refuses to run twice. Run from the repository root.
"""
from pathlib import Path

EDITS = []


def edit(path, old, new):
    EDITS.append((path, old, new))


edit("gateway/src/fra.cpp",
     "            if (!partial)  // the Impedance page's step takes the run's complete result only\n"
     "                impedance_on_fra_result(static_cast<int64_t>(info.run_id), rows, info.reference_channel,\n"
     "                                        static_cast<int64_t>(info.response_channel));\n",
     "            // the Impedance page's step takes the run's complete result; its device sweep shows the points so far as\n"
     "            // well (impedance_plan.md, Section 9.6)\n"
     "            if (!partial)\n"
     "                impedance_on_fra_result(static_cast<int64_t>(info.run_id), rows, info.reference_channel,\n"
     "                                        static_cast<int64_t>(info.response_channel));\n"
     "            else\n"
     "                impedance_on_fra_partial(static_cast<int64_t>(info.run_id), rows, info.reference_channel,\n"
     "                                         static_cast<int64_t>(info.response_channel));\n")

edit("gateway/src/impedance.h",
     "bool impedance_started_run(int64_t run);\n",
     "bool impedance_started_run(int64_t run);\n"
     "// A partial stepped result of a run (the columns measured so far, as impedance_on_fra_result takes rows): while the\n"
     "// Impedance page's device sweep measures, its points so far go to the pages as impedance_result with \"partial\":\n"
     "// true, corrected with the calibration in force; nothing is stored (impedance_plan.md, Section 9.6).\n"
     "void impedance_on_fra_partial(int64_t run, const std::vector<std::vector<double>>& rows, int64_t reference,\n"
     "                              int64_t response);\n")

S = "gateway/src/impedance.cpp"
edit(S,
     "// ---- the spot mode: two lock-in demodulators and the tone (Section 8, item 2) ----------------------------------------\n",
     "void impedance_on_fra_partial(int64_t run, const std::vector<std::vector<double>>& rows, int64_t reference,\n"
     "                              int64_t response) {\n"
     "    // the device's sweep only, and only the run this page started with the inputs it asked for (Section 9.6)\n"
     "    if (!g_pending || run != g_pending_run || g_pending_role != \"device\") return;\n"
     "    if (reference != g_pending_u1 || response != g_pending_u2) return;\n"
     "    RVec f, coh;\n"
     "    CVec h;\n"
     "    imp_from_fra_rows(rows, &f, &h, &coh);\n"
     "    if (f.empty()) return;\n"
     "    send_view(V_IMPEDANCE,\n"
     "              result_message(run, now_s(), f, h, coh, settings_rate(g_pending_settings), true, nullptr), false);\n"
     "}\n\n"
     "// ---- the spot mode: two lock-in demodulators and the tone (Section 8, item 2) ----------------------------------------\n")


# the last partial message, for the check (impedance_partial_text)
edit(S,
     "static std::string g_result;  // the corrected sweep as sent to the page (JSON text), \"\" for none\n",
     "static std::string g_result;  // the corrected sweep as sent to the page (JSON text), \"\" for none\n"
     "static std::string g_partial_last;  // the last partial impedance_result sent (Section 9.6), \"\" for none\n")
edit(S,
     "    send_view(V_IMPEDANCE,\n"
     "              result_message(run, now_s(), f, h, coh, settings_rate(g_pending_settings), true, nullptr), false);\n",
     "    g_partial_last = result_message(run, now_s(), f, h, coh, settings_rate(g_pending_settings), true, nullptr);\n"
     "    send_view(V_IMPEDANCE, g_partial_last, false);\n")
edit(S,
     "std::string impedance_spot_text() { return g_spot_last; }\n",
     "std::string impedance_spot_text() { return g_spot_last; }\n"
     "std::string impedance_partial_text() { return g_partial_last; }\n")
edit("gateway/src/impedance.h",
     "std::string impedance_spot_text();                  // the last impedance_spot message, \"\" if none\n",
     "std::string impedance_spot_text();                  // the last impedance_spot message, \"\" if none\n"
     "std::string impedance_partial_text();               // the last partial impedance_result sent, \"\" if none (9.6)\n")

J = "frontend/web/impedance.js"
edit(J,
     "function freqHome(f) { return [f[0], f.at(-1) > f[0] ? f.at(-1) : f[0] * 10]; }\n",
     "function freqHome(f) { return [f[0], f.at(-1) > f[0] ? f.at(-1) : f[0] * 10]; }\n"
     "// The frequencies a sweep spans on the plots: its first and last points, and while it is partial also the band set\n"
     "// for the sweep (Start to Stop), so that the axes do not rescale with every point, as on the FRA page\n"
     "// (impedance_plan.md, Section 9.6).\n"
     "function sweepHome(r) {\n"
     "    const home = freqHome(r.f), lo = imp?.cfg?.low_hz, hi = imp?.cfg?.high_hz;\n"
     "    return r.partial && lo > 0 && hi > lo ? [Math.min(lo, home[0]), Math.max(hi, home[1])] : home;\n"
     "}\n")
edit(J,
     "        const view = p.zoom.view({x: freqHome(f), xlog: true, y: [yHome.lo, yHome.hi], ylog: log});\n",
     "        const view = p.zoom.view({x: sweepHome(result), xlog: true, y: [yHome.lo, yHome.hi], ylog: log});\n")
edit(J,
     "    const f = result.f, [f0, f1] = p.zoom.last ? p.zoom.last.x : freqHome(f);  // the frequencies as drawn\n",
     "    const f = result.f, [f0, f1] = p.zoom.last ? p.zoom.last.x : sweepHome(result);  // the frequencies as drawn\n")
edit(J,
     "    showSpotState();\n    const has = Boolean(result?.f?.length);\n",
     "    showSpotState();\n"
     "    // a sweep still measuring, or left incomplete, is shown but not saved or cleared: those keep the last complete\n"
     "    // sweep (Section 9.6)\n"
     "    const has = Boolean(result?.f?.length) && !result.partial;\n")
edit(J,
     "    const hasSweep = Boolean(result?.f?.length);\n",
     "    const hasSweep = Boolean(result?.f?.length) && !result.partial;  // T/S captures a complete sweep (Section 9.6)\n")
edit(J,
     "function showResult(m) {\n"
     "    result = m.f?.length ? m : null;\n"
     "    if (result && cursor !== null && cursor >= result.f.length) cursor = null;\n"
     "    if (!result || cursor === null) pinned = false;\n"
     "    const info = $(\"result-info\");\n"
     "    if (result) {\n",
     "function showResult(m) {\n"
     "    result = m.f?.length ? m : null;\n"
     "    if (result && cursor !== null && cursor >= result.f.length) cursor = null;\n"
     "    if (!result || cursor === null) pinned = false;\n"
     "    showResultInfo();\n"
     "    redraw();\n"
     "    showState();\n"
     "}\n\n"
     "// The result bar: the sweep shown, its run, mode and correction; a partial sweep says how far it has come while it\n"
     "// measures, and that Save, ZMA and T/S keep the last complete sweep once it stopped (Section 9.6).\n"
     "function showResultInfo() {\n"
     "    const info = $(\"result-info\");\n"
     "    if (result?.partial) {\n"
     "        const measuring = status.run === result.run &&\n"
     "            (status.phase === \"aligning\" || status.phase === \"measuring\" || status.phase === \"analyzing\");\n"
     "        put(info, `Run ${result.run} · ` + (measuring ?\n"
     "            `measuring: ${result.f.length} of ${status.total || \"?\"} points` :\n"
     "            `incomplete: ${result.f.length} points; Save, ZMA and T/S keep the last complete sweep`) +\n"
     "            ` · ${result.mode} mode · corrected with ` + (result.used.length ? result.used.join(\", \") : \"no step\"));\n"
     "        return;\n"
     "    }\n"
     "    if (result) {\n")
edit(J,
     "            (result.set_name ? ` · set ${result.set_name}` : \"\"));\n"
     "    } else put(info, \"Measure the device to see its impedance.\");\n"
     "    redraw();\n"
     "    showState();\n"
     "}\n",
     "            (result.set_name ? ` · set ${result.set_name}` : \"\"));\n"
     "    } else put(info, \"Measure the device to see its impedance.\");\n"
     "}\n")
edit(J,
     "    p.max = own && m.total > 0 ? m.total : 1;\n"
     "    p.value = own ? m.done || 0 : 0;\n"
     "    showState();\n",
     "    p.max = own && m.total > 0 ? m.total : 1;\n"
     "    p.value = own ? m.done || 0 : 0;\n"
     "    if (result?.partial) showResultInfo();  // measuring or incomplete follows the run (Section 9.6)\n"
     "    showState();\n")

K = "gateway/checks/impedance_check.cpp"
edit(K,
     "    custom_type();\n    spot_settling();\n    gw_unlock();\n",
     "    custom_type();\n    spot_settling();\n    live_sweep();\n    gw_unlock();\n")
edit(K,
     "int main() {\n    std::string t1, t2;\n",
     "// The device's sweep drawn as it measures (impedance_plan.md, Section 9.6): a partial result of the device's run goes\n"
     "// out marked partial with its points so far and leaves the stored sweep as it was; a partial result of another run\n"
     "// goes nowhere; the complete result replaces the stored sweep, without the mark.\n"
     "static void live_sweep() {\n"
     "    std::printf(\"--- 7. The device's sweep drawn as it measures\\n\");\n"
     "    impedance_set_hooks(ImpedanceHooks{phase_stand_in, nullptr});\n"
     "    gw_set_command_hook(command_hook);\n"
     "    g_phase_now = \"idle\";\n"
     "    auto send = [](const std::string& body) {\n"
     "        Msg m;\n"
     "        if (msg_parse(body.data(), body.size(), &m)) {\n"
     "            m.page = 1;\n"
     "            gw_handle(\"impedance\", &m);\n"
     "            msg_free(&m);\n"
     "        }\n"
     "    };\n"
     "    // a run left pending by the parts before ends first, as a cancelled one\n"
     "    impedance_on_fra_status(\"{\\\"type\\\":\\\"fra_status\\\",\\\"run\\\":\" + std::to_string(g_run_no) +\n"
     "                            \",\\\"phase\\\":\\\"cancelled\\\",\\\"message\\\":\\\"\\\"}\");\n"
     '    send(R"({"type":"impedance","action":"settings","u1":0,"u2":1})");\n'
     '    const double nan = std::numeric_limits<double>::quiet_NaN();\n'
     '    const std::vector<std::vector<double>> first = {{50.0, 500.0, 5000.0}, {-6.0206, -6.0206, -6.0206},\n'
     '                                                    {0.0, 0.0, 0.0}, {nan, nan, nan}, {nan, nan, nan}, {1.0, 1.0, 1.0}};\n'
     '    send(R"({"type":"impedance","action":"measure","role":"device"})");  // a first complete sweep, stored\n'
     '    impedance_on_fra_result(g_run_no, first, 0, 1);\n'
     '    send(R"({"type":"impedance","action":"measure","role":"device"})");  // the run whose points come as it measures\n'
     '    const int64_t run = g_run_no;\n'
     '    const std::string stored = impedance_result_text(), before = impedance_partial_text();\n'
     '    check_int("a first sweep stored before the run (1 = yes)", stored.empty() ? 0 : 1, 1);\n'
     "    // the number of frequencies in a message, -1 when it is not JSON or has none\n"
     "    auto f_count = [](const std::string& text) {\n"
     "        yyjson_doc* doc = yyjson_read(text.data(), text.size(), YYJSON_READ_ALLOW_INF_AND_NAN);\n"
     "        yyjson_val* f = doc ? yyjson_obj_get(yyjson_doc_get_root(doc), \"f\") : nullptr;\n"
     "        const int64_t n = f && yyjson_is_arr(f) ? static_cast<int64_t>(yyjson_arr_size(f)) : -1;\n"
     "        if (doc) yyjson_doc_free(doc);\n"
     "        return n;\n"
     "    };\n"
     "    // rows as the FRA sends them: frequency, H1 in dB and degrees, rows 3 and 4 unused here, the coherence\n"
     "    const std::vector<std::vector<double>> two = {{100.0, 1000.0}, {-6.0206, -6.0206}, {0.0, 0.0}, {nan, nan},\n"
     "                                                  {nan, nan}, {1.0, 1.0}};\n"
     "    impedance_on_fra_partial(run + 99, two, 0, 1);\n"
     "    check_text(\"a partial result of another run: nothing sent\", impedance_partial_text(), before);\n"
     "    impedance_on_fra_partial(run, two, 0, 1);\n"
     "    const std::string part = impedance_partial_text();\n"
     "    check_int(\"the device run's partial result: sent marked partial (1 = yes)\",\n"
     "              part.find(\"\\\"partial\\\":true\") != std::string::npos ? 1 : 0, 1);\n"
     "    check_int(\"  with its run (1 = yes)\", part.find(\"\\\"run\\\":\" + std::to_string(run) + \",\") != std::string::npos ? 1 : 0, 1);\n"
     "    check_int(\"  and its two points so far (frequencies)\", f_count(part), 2);\n"
     "    check_text(\"the stored sweep unchanged by the partial result\", impedance_result_text(), stored);\n"
     "    const std::vector<std::vector<double>> three = {{100.0, 1000.0, 10000.0}, {-6.0206, -6.0206, -6.0206},\n"
     "                                                    {0.0, 0.0, 0.0}, {nan, nan, nan}, {nan, nan, nan}, {1.0, 1.0, 1.0}};\n"
     "    impedance_on_fra_result(run, three, 0, 1);\n"
     "    const std::string done = impedance_result_text();\n"
     "    check_int(\"the complete result: stored, its three points (frequencies)\", f_count(done), 3);\n"
     "    check_int(\"  without the partial mark (1 = none)\", done.find(\"\\\"partial\\\"\") == std::string::npos ? 1 : 0, 1);\n"
     "    gw_set_command_hook(nullptr);\n"
     "}\n\n"
     "int main() {\n    std::string t1, t2;\n")

C = "frontend/checks/impedance_page_check.js"
edit(C,
     "// Clear after Snapshot: usable with a sweep shown, asks, then sends the clear of the device's sweep\n",
     "// a partial sweep (impedance_plan.md, Section 9.6): drawn, the bar says how far it has come, Save and Clear wait; once\n"
     "// its run stopped it says incomplete; the complete sweep that follows takes its place\n"
     "{\n"
     "    const partialRes = {type: \"impedance_result\", run: 9, measured_at: now, mode: \"series\", r: {ohm: 100},\n"
     "        used: [\"thru\"], skipped: [], set_name: \"\", f: [100, 1000],\n"
     "        rep: Object.fromEntries(keys.map(k => [k, [1, 2]])), raw_re: [100, 100], raw_im: [0, 0], flags: [0, 0],\n"
     "        flag_names: {}, z_re: [1, 2], z_im: [0, 0], params: {}, coherence: [1, 1], h_re: [0.5, 0.5], h_im: [0, 0],\n"
     "        partial: true};\n"
     "    deliver({type: \"impedance_status\", run: 9, phase: \"measuring\", done: 2, total: 31, role: \"device\"});\n"
     "    deliver(partialRes);\n"
     "    checkText(\"a partial sweep while it measures: the bar says how far\", $(\"result-info\").textContent.split(\" · \").slice(0, 2).join(\" · \"),\n"
     "              \"Run 9 · measuring: 2 of 31 points\");\n"
     "    check(\"  Save result CSV, Save ZMA and Clear wait (1 = all greyed)\",\n"
     "          $(\"csv\").disabled && $(\"zma\").disabled && $(\"clear\").disabled ? 1 : 0, 1, 0);\n"
     "    checkText(\"  the plots span the band set for the sweep, 20 Hz to 20 kHz\", JSON.stringify(run(\"sweepHome(result)\")),\n"
     "              JSON.stringify([20, 20000]));\n"
     "    deliver({type: \"impedance_status\", run: 9, phase: \"cancelled\", done: 2, total: 31, role: \"device\"});\n"
     "    check(\"cancelled: the bar says incomplete (1 = yes)\", /^Run 9 · incomplete: 2 points/.test($(\"result-info\").textContent) ? 1 : 0, 1, 0);\n"
     "    deliver(Object.assign({}, partialRes, {partial: undefined, f: [100, 1000, 10000],\n"
     "        rep: Object.fromEntries(keys.map(k => [k, [1, 2, 3]])), raw_re: [100, 100, 100], raw_im: [0, 0, 0],\n"
     "        flags: [0, 0, 0], z_re: [1, 2, 3], z_im: [0, 0, 0], coherence: [1, 1, 1], h_re: [0.5, 0.5, 0.5],\n"
     "        h_im: [0, 0, 0]}));\n"
     "    check(\"the complete sweep that follows: the bar names its run and time (1 = yes)\",\n"
     "          /^Run 9 at /.test($(\"result-info\").textContent) ? 1 : 0, 1, 0);\n"
     "    check(\"  and Save result CSV is usable (0 = enabled)\", $(\"csv\").disabled ? 1 : 0, 0, 0);\n"
     "    // the run-3 sweep the checks below expect, back\n"
     "    deliver(Object.assign({}, partialRes, {partial: undefined, run: 3, f: [100, 1000, 10000],\n"
     "        rep: Object.fromEntries(keys.map(k => [k, [1, 2, 3]])), raw_re: [100, 100, 100], raw_im: [0, 0, 0],\n"
     "        flags: [0, 0, 0], z_re: [1, 2, 3], z_im: [0, 0, 0], coherence: [1, 1, 1], h_re: [0.5, 0.5, 0.5],\n"
     "        h_im: [0, 0, 0]}));\n"
     "}\n"
     "// Clear after Snapshot: usable with a sweep shown, asks, then sends the clear of the device's sweep\n")


BLOCK_START = "static double device_rate() {  // the device's settings' sample rate, 0 when there is none\n"
BLOCK_END = "    send_result(-1);\n    G->state_dirty = true;\n    return true;\n}\n"
BLOCK_NEW = """static double settings_rate(const std::string& settings) {  // a measurement's settings' sample rate, 0 when none
    double rate = 0.0;
    yyjson_doc* sd = yyjson_read(settings.data(), settings.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
    if (sd) {
        yyjson_val* r = oget(yyjson_doc_get_root(sd), "sample_rate");
        if (r != nullptr && yyjson_is_num(r)) rate = yyjson_get_num(r);
        yyjson_doc_free(sd);
    }
    return rate;
}

static double device_rate() { return settings_rate(g_device.settings); }  // the device's sweep's, 0 when none

// The impedance_result message of a sweep f, h, coh of run `run`, measured at t (rate: its sample rate, for the band
// edge's flag): the impedance corrected with the calibration in force and everything the page draws. partial marks the
// points so far of a sweep that still measures (impedance_plan.md, Section 9.6); arrays, when given, takes what the CSV
// and the Files page's trace keep.
static std::string result_message(int64_t run, double t, const RVec& f, const CVec& h, const RVec& coh, double rate,
                                  bool partial, ResultArrays* arrays) {
    std::vector<std::string> used;
    ImpResult res = correct_with(f, h, &used);
    std::vector<int64_t> bits = imp_flags(is_series(), f, res, g_cfg.r.ohm, &coh, rate, kImpLimits);
    ImpRep rep = imp_representations(f, res.z);
    std::vector<std::string> skipped;
    for (int s = 0; s < IMP_STEPS; ++s)
        if (std::find(used.begin(), used.end(), kImpSteps[s]) == used.end()) skipped.push_back(kImpSteps[s]);
    if (arrays != nullptr) {
        arrays->f = f;
        arrays->z = res.z;
        arrays->h = h;
        arrays->coh = coh;
        arrays->flags = bits;
        arrays->used = used;
        arrays->skipped = skipped;
    }
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* m = yyjson_mut_obj(d);
    jset_str(d, m, "type", "impedance_result");
    jset_int(d, m, "run", run);
    jset_num(d, m, "measured_at", t);
    jset_str(d, m, "mode", g_cfg.mode);
    jset_val(d, m, "r", spec_json(d, g_cfg.r));
    jset_val(d, m, "std", spec_json(d, g_cfg.std_));
    jset_val(d, m, "used", jstrs(d, used));
    jset_val(d, m, "skipped", jstrs(d, skipped));
    jset_str(d, m, "set_name", g_cfg.set_name);
    jset_val(d, m, "f", jlist(d, f));
    jset_val(d, m, "z_re", jlist(d, re_of(res.z)));
    jset_val(d, m, "z_im", jlist(d, im_of(res.z)));
    jset_val(d, m, "raw_re", jlist(d, re_of(res.z_raw)));
    jset_val(d, m, "raw_im", jlist(d, im_of(res.z_raw)));
    jset_val(d, m, "coherence", jlist(d, coh));
    yyjson_mut_val* fl = yyjson_mut_arr(d);
    for (int64_t b : bits) yyjson_mut_arr_add_sint(d, fl, b);
    jset_val(d, m, "flags", fl);
    jset_val(d, m, "h_re", jlist(d, re_of(h)));
    jset_val(d, m, "h_im", jlist(d, im_of(h)));
    yyjson_mut_val* ro = yyjson_mut_obj(d);
    for (int k = 0; k < IMP_REP_COUNT; ++k) jset_val(d, ro, kImpRepNames[k], jlist(d, rep.v[k]));
    jset_val(d, m, "rep", ro);
    yyjson_mut_val* po = yyjson_mut_obj(d);
    jset_val(d, po, "r_eff_re", jlist(d, re_of(res.p.r_eff)));
    jset_val(d, po, "r_eff_im", jlist(d, im_of(res.p.r_eff)));
    jset_val(d, po, "y_re", jlist(d, re_of(res.p.y)));
    jset_val(d, po, "y_im", jlist(d, im_of(res.p.y)));
    jset_val(d, po, "z_l_re", jlist(d, re_of(res.p.z_l)));
    jset_val(d, po, "z_l_im", jlist(d, im_of(res.p.z_l)));
    jset_val(d, po, "h_thru_re", jlist(d, re_of(res.h_thru)));
    jset_val(d, po, "h_thru_im", jlist(d, im_of(res.h_thru)));
    jset_val(d, m, "params", po);
    jset_val(d, m, "flag_names", flag_names_json(d));
    if (partial) jset_bool(d, m, "partial", true);  // left out of a complete sweep's message
    std::string text = json_text(d, m);
    yyjson_mut_doc_free(d);
    return text;
}

static bool recompute() {
    if (!step_findings()) return false;
    if (!g_has_device) {
        g_result.clear();
        g_has_arrays = false;
    } else {
        g_result = result_message(g_device_run, g_device_t, g_device.f, g_device.h, g_device.coh, device_rate(), false,
                                  &g_arrays);
        g_has_arrays = true;
    }
    send_result(-1);
    G->state_dirty = true;
    return true;
}
"""


def main():
    if "impedance_on_fra_partial" in Path(S).read_text(encoding="utf-8"):
        raise SystemExit("the change is there already: nothing written")
    texts = {}
    raw = Path(S).read_bytes().decode("utf-8")
    t = raw.replace("\r\n", "\n")
    if t.count(BLOCK_START) != 1:
        raise SystemExit("impedance.cpp: device_rate's start not found once; nothing written")
    i = t.index(BLOCK_START)
    j = t.index(BLOCK_END, i) + len(BLOCK_END)
    if "static bool recompute() {" not in t[i:j]:
        raise SystemExit("impedance.cpp: the block from device_rate does not end with recompute; nothing written")
    texts[S] = [t[:i] + BLOCK_NEW + t[j:], "\r\n" if "\r\n" in raw else "\n"]
    for path, old, new in EDITS:
        if path not in texts:
            raw = Path(path).read_bytes().decode("utf-8")
            texts[path] = [raw.replace("\r\n", "\n"), "\r\n" if "\r\n" in raw else "\n"]
        if texts[path][0].count(old) != 1:
            raise SystemExit(f"{path}: the text occurs {texts[path][0].count(old)} times, expected 1; nothing written:\n{old}")
        texts[path][0] = texts[path][0].replace(old, new)
    for path, (t, nl) in texts.items():
        Path(path).write_bytes(t.replace("\n", nl).encode("utf-8"))
        print(f"{path}: edited")


if __name__ == "__main__":
    main()
