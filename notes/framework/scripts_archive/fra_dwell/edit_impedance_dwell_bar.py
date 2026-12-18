"""The dwell on the Impedance page's result bar (impedance_plan.md, Section 9.8; the user: "Add it to the result bar"):
- gateway/src/impedance.h, impedance.cpp: impedance_on_fra_result and impedance_on_fra_partial take the run's shortest
  and longest point's dwell (ms; below 0 when not known); the device's sweep keeps them, and impedance_result carries
  them as dwell_ms and dwell_max_ms when known;
- gateway/src/fra.cpp: passes them from the result's info, as fra_result's dwell_ms and dwell_max_ms;
- gateway/checks/impedance_check.cpp, part 7: a sweep whose dwell is not known gives none; the partial and the complete
  result give 240 and 800;
- frontend/web/impedance.js: the bar gives "240 ms/point", or the range "240–800 ms/point", after the run;
- frontend/checks/impedance_page_check.js: the partial and the complete sweep with the range, one value, none.
Usage: python edit_impedance_dwell_bar.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: {s.count(old)} occurrences of {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(rel, "edited;", "CRLF" if crlf else "LF")


edit("gateway/src/impedance.h", [
    ("""// the page gets null) and the result's reference and response inputs. Stored when this page started the run.
void impedance_on_fra_result(int64_t run, const std::vector<std::vector<double>>& rows, int64_t reference,
                             int64_t response);""",
     """// the page gets null) and the result's reference and response inputs. Stored when this page started the run.
// dwell_ms and dwell_max_ms are the run's shortest and longest point's dwell (fra_result's; framework_plan.md, Section
// 90), below 0 when not known; the device's sweep keeps them for the result bar (impedance_plan.md, Section 9.8).
void impedance_on_fra_result(int64_t run, const std::vector<std::vector<double>>& rows, int64_t reference,
                             int64_t response, double dwell_ms = -1.0, double dwell_max_ms = -1.0);"""),
    ("""// true, corrected with the calibration in force; nothing is stored (impedance_plan.md, Section 9.6).
void impedance_on_fra_partial(int64_t run, const std::vector<std::vector<double>>& rows, int64_t reference,
                              int64_t response);""",
     """// true, corrected with the calibration in force; nothing is stored (impedance_plan.md, Section 9.6). The dwells as
// impedance_on_fra_result takes them.
void impedance_on_fra_partial(int64_t run, const std::vector<std::vector<double>>& rows, int64_t reference,
                              int64_t response, double dwell_ms = -1.0, double dwell_max_ms = -1.0);"""),
])

edit("gateway/src/impedance.cpp", [
    ("""    std::string run;          // JSON text
    std::string check, found;
};""",
     """    std::string run;          // JSON text
    std::string check, found;
    // the run's shortest and longest point's dwell (ms; framework_plan.md, Section 90), below 0 when not known
    double dwell_ms = -1.0, dwell_max_ms = -1.0;
};"""),
    ("""static std::string result_message(int64_t run, double t, const RVec& f, const CVec& h, const RVec& coh, double rate,
                                  bool partial, ResultArrays* arrays) {""",
     """static std::string result_message(int64_t run, double t, const RVec& f, const CVec& h, const RVec& coh, double rate,
                                  bool partial, double dwell_ms, double dwell_max_ms, ResultArrays* arrays) {"""),
    ("""    jset_num(d, m, "measured_at", t);
    jset_str(d, m, "mode", g_cfg.mode);""",
     """    jset_num(d, m, "measured_at", t);
    // the run's shortest and longest point's dwell, for the result bar (impedance_plan.md, Section 9.8); left out when
    // not known
    if (dwell_ms >= 0.0) {
        jset_num(d, m, "dwell_ms", dwell_ms);
        jset_num(d, m, "dwell_max_ms", std::max(dwell_max_ms, dwell_ms));
    }
    jset_str(d, m, "mode", g_cfg.mode);"""),
    ("""        g_result = result_message(g_device_run, g_device_t, g_device.f, g_device.h, g_device.coh, device_rate(), false,
                                  &g_arrays);""",
     """        g_result = result_message(g_device_run, g_device_t, g_device.f, g_device.h, g_device.coh, device_rate(), false,
                                  g_device.dwell_ms, g_device.dwell_max_ms, &g_arrays);"""),
    ("""void impedance_on_fra_result(int64_t run, const std::vector<std::vector<double>>& rows, int64_t reference,
                             int64_t response) {""",
     """void impedance_on_fra_result(int64_t run, const std::vector<std::vector<double>>& rows, int64_t reference,
                             int64_t response, double dwell_ms, double dwell_max_ms) {"""),
    ("""    reading.run = std::to_string(run);
    std::string role = g_pending_role;""",
     """    reading.run = std::to_string(run);
    reading.dwell_ms = dwell_ms;
    reading.dwell_max_ms = dwell_max_ms;
    std::string role = g_pending_role;"""),
    ("""void impedance_on_fra_partial(int64_t run, const std::vector<std::vector<double>>& rows, int64_t reference,
                              int64_t response) {""",
     """void impedance_on_fra_partial(int64_t run, const std::vector<std::vector<double>>& rows, int64_t reference,
                              int64_t response, double dwell_ms, double dwell_max_ms) {"""),
    ("""    g_partial_last = result_message(run, now_s(), f, h, coh, settings_rate(g_pending_settings), true, nullptr);""",
     """    g_partial_last = result_message(run, now_s(), f, h, coh, settings_rate(g_pending_settings), true, dwell_ms,
                                    dwell_max_ms, nullptr);"""),
])

edit("gateway/src/fra.cpp", [
    ("""            // the Impedance page's step takes the run's complete result; its device sweep shows the points so far as
            // well (impedance_plan.md, Section 9.6)
            if (!partial)
                impedance_on_fra_result(static_cast<int64_t>(info.run_id), rows, info.reference_channel,
                                        static_cast<int64_t>(info.response_channel));
            else
                impedance_on_fra_partial(static_cast<int64_t>(info.run_id), rows, info.reference_channel,
                                         static_cast<int64_t>(info.response_channel));""",
     """            // the Impedance page's step takes the run's complete result; its device sweep shows the points so far as
            // well (impedance_plan.md, Section 9.6), and its result bar the dwells as fra_result gives them (9.8)
            const double dwell_lo_ms = 1000.0 * info.dwell_s;
            const double dwell_hi_ms = 1000.0 * std::max(info.dwell_max_s, info.dwell_s);
            if (!partial)
                impedance_on_fra_result(static_cast<int64_t>(info.run_id), rows, info.reference_channel,
                                        static_cast<int64_t>(info.response_channel), dwell_lo_ms, dwell_hi_ms);
            else
                impedance_on_fra_partial(static_cast<int64_t>(info.run_id), rows, info.reference_channel,
                                         static_cast<int64_t>(info.response_channel), dwell_lo_ms, dwell_hi_ms);"""),
])

edit("gateway/checks/impedance_check.cpp", [
    ("""    const std::string stored = impedance_result_text(), before = impedance_partial_text();
    check_int("a first sweep stored before the run (1 = yes)", stored.empty() ? 0 : 1, 1);""",
     """    const std::string stored = impedance_result_text(), before = impedance_partial_text();
    check_int("a first sweep stored before the run (1 = yes)", stored.empty() ? 0 : 1, 1);
    // a number field of a message, NaN when it is not there (impedance_plan.md, Section 9.8: the dwells)
    auto field = [](const std::string& text, const char* key) {
        yyjson_doc* doc = yyjson_read(text.data(), text.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
        yyjson_val* v = doc ? yyjson_obj_get(yyjson_doc_get_root(doc), key) : nullptr;
        const double x = v && yyjson_is_num(v) ? yyjson_get_num(v) : std::numeric_limits<double>::quiet_NaN();
        if (doc) yyjson_doc_free(doc);
        return x;
    };
    check_int("a sweep whose dwell is not known: no dwell_ms or dwell_max_ms (1 = none)",
              stored.find("\\"dwell_ms\\"") == std::string::npos && stored.find("\\"dwell_max_ms\\"") == std::string::npos
                  ? 1 : 0, 1);"""),
    ("""    impedance_on_fra_partial(run, two, 0, 1);
    const std::string part = impedance_partial_text();""",
     """    impedance_on_fra_partial(run, two, 0, 1, 240.0, 800.0);
    const std::string part = impedance_partial_text();
    check_number("  the run's shortest point's dwell (dwell_ms, ms)", field(part, "dwell_ms"), 240.0, 0.0);
    check_number("  and its longest (dwell_max_ms, ms)", field(part, "dwell_max_ms"), 800.0, 0.0);"""),
    ("""    impedance_on_fra_result(run, three, 0, 1);
    const std::string done = impedance_result_text();
    check_int("the complete result: stored, its three points (frequencies)", f_count(done), 3);""",
     """    impedance_on_fra_result(run, three, 0, 1, 240.0, 800.0);
    const std::string done = impedance_result_text();
    check_int("the complete result: stored, its three points (frequencies)", f_count(done), 3);
    check_number("  the stored sweep's shortest point's dwell (dwell_ms, ms)", field(done, "dwell_ms"), 240.0, 0.0);
    check_number("  and its longest (dwell_max_ms, ms)", field(done, "dwell_max_ms"), 800.0, 0.0);"""),
])

edit("frontend/web/impedance.js", [
    ("""// The result bar: the sweep shown, its run, mode and correction; a partial sweep says how far it has come while it
// measures, and that Save, ZMA and T/S keep the last complete sweep once it stopped (Section 9.6).
function showResultInfo() {""",
     """// The dwell after the run on the result bar (impedance_plan.md, Section 9.8), as the FRA page's result line gives it:
// one value where every point dwelt the same, the range where the points dwelt by their own frequencies, dwell_ms the
// shortest and dwell_max_ms the longest (framework_plan.md, Section 90); nothing for a sweep whose dwell is not known.
function dwellText(m) {
    if (typeof m.dwell_ms !== "number") return "";
    const lo = Math.round(m.dwell_ms), hi = Math.round(m.dwell_max_ms ?? m.dwell_ms);
    return hi > lo ? ` · ${lo}–${hi} ms/point` : ` · ${lo} ms/point`;
}

// The result bar: the sweep shown, its run, dwell, mode and correction; a partial sweep says how far it has come while
// it measures, and that Save, ZMA and T/S keep the last complete sweep once it stopped (Section 9.6).
function showResultInfo() {"""),
    ("""        put(info, `Run ${result.run} · ` + (measuring ?""",
     """        put(info, `Run ${result.run}${dwellText(result)} · ` + (measuring ?"""),
    ("""        put(info, `Run ${result.run} at ${t} · ${result.mode} mode · R ${si(result.r.ohm, "Ω", 4)} · corrected with ` +""",
     """        put(info, `Run ${result.run} at ${t}${dwellText(result)} · ${result.mode} mode · ` +
            `R ${si(result.r.ohm, "Ω", 4)} · corrected with ` +"""),
])

edit("frontend/checks/impedance_page_check.js", [
    ("""    check("  and Save result CSV is usable (0 = enabled)", $("csv").disabled ? 1 : 0, 0, 0);
    // the run-3 sweep the checks below expect, back""",
     """    check("  and Save result CSV is usable (0 = enabled)", $("csv").disabled ? 1 : 0, 0, 0);
    // the dwell after the run (impedance_plan.md, Section 9.8): the range while it measures and once complete, one
    // value where the points dwelt alike to the millisecond; the sweeps above, without dwell_ms, give none
    check(`a sweep whose dwell is not known: no dwell on the bar ("${$("result-info").textContent}"; 1 = none)`,
          /ms\\/point/.test($("result-info").textContent) ? 0 : 1, 1, 0);
    deliver({type: "impedance_status", run: 10, phase: "measuring", done: 2, total: 31, role: "device"});
    deliver(Object.assign({}, partialRes, {run: 10, dwell_ms: 240, dwell_max_ms: 800}));
    checkText("the dwell: the range after the run while it measures",
              $("result-info").textContent.split(" · ").slice(0, 3).join(" · "),
              "Run 10 · 240–800 ms/point · measuring: 2 of 31 points");
    deliver({type: "impedance_status", run: 10, phase: "complete", done: 31, total: 31, role: "device"});
    const complete10 = Object.assign({}, partialRes, {partial: undefined, run: 10, f: [100, 1000, 10000],
        rep: Object.fromEntries(keys.map(k => [k, [1, 2, 3]])), raw_re: [100, 100, 100], raw_im: [0, 0, 0],
        flags: [0, 0, 0], z_re: [1, 2, 3], z_im: [0, 0, 0], coherence: [1, 1, 1], h_re: [0.5, 0.5, 0.5],
        h_im: [0, 0, 0], dwell_ms: 240, dwell_max_ms: 800});
    deliver(complete10);
    check(`the dwell: the range after the run and its time once complete ("${$("result-info").textContent}"; 1 = yes)`,
          /^Run 10 at \\d\\d:\\d\\d:\\d\\d · 240–800 ms\\/point · series mode · /.test($("result-info").textContent)
          ? 1 : 0, 1, 0);
    deliver(Object.assign({}, complete10, {dwell_max_ms: 240.2}));
    check(`the dwell: one value where the points dwelt alike to the millisecond ("${$("result-info").textContent}"; ` +
          "1 = yes)", /^Run 10 at \\d\\d:\\d\\d:\\d\\d · 240 ms\\/point · series mode · /.test($("result-info").textContent)
          ? 1 : 0, 1, 0);
    // the run-3 sweep the checks below expect, back"""),
])
