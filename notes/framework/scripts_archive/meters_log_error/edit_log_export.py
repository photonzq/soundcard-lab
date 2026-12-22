"""The Meters log's fixes as the user chose them (framework_plan.md, Section 138), in two groups of edits:

  notice       a write error of the log is no longer silent: the gateway's console says it once with the folder and
               the reason, the state carries the time of the first value not written (error_time), and when Save CSV
               falls back to the page's own hour the trend's line says so and the file's header lines say it too
  calibration  the log records the calibration in force for its values (when it starts and at each change: its name,
               each input's factor K and full-scale level, the input volume's warning), and its CSV in physical units
               converts each value with the calibration of its time, naming it on the row; the page sends only the
               unit system chosen (`system`), the gateway applying the page's rules (units.js, meters.js)

Each edit replaces a text found exactly once; the files keep their line ends. Arguments: the groups to apply, in order.
Run from the repository's root.
"""
import pathlib
import sys

NOTICE = {
    "gateway/src/meters_log.h": [
        ("""    std::vector<std::string> doomed;
    std::string error;
};
""",
         """    std::vector<std::string> doomed;
    std::string error;
    double error_t = 0.0;  // with an error: the time of the first value not written (Unix seconds)
};
"""),
    ],
    "gateway/src/meters_log.cpp": [
        ("""        h->error = "the log could not be written to " + h->dir + (why.empty() ? "" : ": " + why);
        return false;
""",
         """        h->error = "the log could not be written to " + h->dir + (why.empty() ? "" : ": " + why);
        h->error_t = first;
        return false;
"""),
        ("""        h->error = "the log could not be written to " + h->dir + " (the disk may be full)";
        close_current(h);
""",
         """        h->error = "the log could not be written to " + h->dir + " (the disk may be full)";
        h->error_t = h->pend.front().t;
        close_current(h);
"""),
    ],
    "gateway/src/meters.cpp": [
        ("""void meters_log_readout(const std::string& readout) { mlog_sample(&g_mlog, record_folder(), "readout", readout, unix_now()); }
""",
         """// A write error stops the log (Section 55): the console says so once, with the folder and the reason, since the log
// goes on with no page open and the Meters page is the only one that shows it (framework_plan.md, Section 138).
static void log_error_say() {
    static std::string said;
    if (g_mlog.error == said) return;
    said = g_mlog.error;
    if (!said.empty())
        gw_log("meters log: %s; logging stopped until Clear or another data folder, and the Meters page's Save CSV "
               "writes its own last hour", said.c_str());
}

void meters_log_readout(const std::string& readout) {
    mlog_sample(&g_mlog, record_folder(), "readout", readout, unix_now());
    log_error_say();
}
"""),
        ("""    mlog_sample(&g_mlog, record_folder(), "meters", text, unix_now());  // the trend's traces (plan Section 55)
""",
         """    mlog_sample(&g_mlog, record_folder(), "meters", text, unix_now());  // the trend's traces (plan Section 55)
    log_error_say();
"""),
        ("""        jset_str(d, lg, "error", g_mlog.error);
""",
         """        jset_str(d, lg, "error", g_mlog.error);
        // the first value not written, for the page's Save CSV notice (framework_plan.md, Section 138)
        if (!g_mlog.error.empty()) jset_num(d, lg, "error_time", g_mlog.error_t);
"""),
    ],
    "frontend/web/meters.js": [
        ("""    const physical = CalUnits.system() !== "fs";
    const cal = physical ? `,"${CalUnits.describe().replace(/"/g, '""')}"` : "";
    const convOf = new Map(trend.traces.map(t => [t, converter(t.unit, t.ch, t.reading)]));
""",
         """    const physical = CalUnits.system() !== "fs";
    const cal = physical ? `,"${CalUnits.describe().replace(/"/g, '""')}"` : "";
    const convOf = new Map(trend.traces.map(t => [t, converter(t.unit, t.ch, t.reading)]));
    // after a write error of the gateway's log this file is the page's own hour: a header line says so
    // (framework_plan.md, Section 138)
    const lg = lastState && lastState.meters_log;
    const logError = lg && lg.error ? [`# log_error: ${lg.error}` +
        (Number.isFinite(lg.error_time) ? `, at ${CsvTime.iso(lg.error_time)}` : "") +
        "; this file holds the Meters page's last hour"] : [];
"""),
        ("""    const rows = [...CsvTime.header(CsvTime.now(), all.length ? first : NaN),
""",
         """    const rows = [...CsvTime.header(CsvTime.now(), all.length ? first : NaN), ...logError,
"""),
        ("""    if (!trend.traces.some(t => t.ts.length)) return trendSay("Nothing to save yet.");
""",
         """    if (!trend.traces.some(t => t.ts.length)) return trendSay("Nothing to save yet.");
    // the gateway's log could not be written: the file is this page's hour, and the line says so (Section 138)
    const stopped = lg && lg.error ? (Number.isFinite(lg.error_time) ? CsvTime.iso(lg.error_time).slice(11, 19)
                                                                     : "an unknown time") : "";
"""),
        ("""    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    trendSay("");  // the download is the answer: "Saved …" would be a plain confirmation (ui_audit.md, MTR-10)
""",
         """    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    // the download is the answer: "Saved …" would be a plain confirmation (ui_audit.md, MTR-10), unless the gateway's
    // log stopped at a write error, which the saved file does not cover
    trendSay(stopped ? `Saved this page's last hour only: the log on disk stopped at ${stopped} with a write error.`
                     : "");
"""),
    ],
    "gateway/checks/meters_log_check.cpp": [
        ("""    check("an error is said (1 = yes)", bad.error.empty() ? 0 : 1, 1, 0);
""",
         """    check("an error is said (1 = yes)", bad.error.empty() ? 0 : 1, 1, 0);
    check("  the time of the first value not written (framework_plan.md, Section 138)", bad.error_t, t0, 0);
"""),
    ],
    "frontend/checks/meters_page_check.js": [
        ("""check("  and Save CSV writes this page's own hour (1 = a Blob)", L.blobs.length === nBlobs + 1 ? 1 : 0, 1, 0);
""",
         """check("  and Save CSV writes this page's own hour (1 = a Blob)", L.blobs.length === nBlobs + 1 ? 1 : 0, 1, 0);
check("  saying so, with no time of the error known (1 = yes)", L.byId("mt-tr-info").textContent ===
      "Saved this page's last hour only: the log on disk stopped at an unknown time with a write error." ? 1 : 0, 1, 0);
// with the time of the first value not written (framework_plan.md, Section 138): the line and the file's header
L.deliver(logState({error: "the log could not be written to D:/data/meters_log (the disk may be full)",
                    error_time: Date.UTC(2025, 11, 13, 5, 6, 7) / 1000}));
L.byId("mt-tr-csv").fire("click");
const stoppedAt = L.ev("CsvTime.iso(Date.UTC(2025, 11, 13, 5, 6, 7) / 1000)");
check("  with its time: the line names it (1 = yes)", L.byId("mt-tr-info").textContent ===
      `Saved this page's last hour only: the log on disk stopped at ${stoppedAt.slice(11, 19)} with a write error.` ?
      1 : 0, 1, 0);
check("  and the file's header line says what the file holds (1 = yes)",
      L.ev("trendCsv()").split("\\r\\n").includes("# log_error: the log could not be written to D:/data/meters_log " +
          `(the disk may be full), at ${stoppedAt}; this file holds the Meters page's last hour`) ? 1 : 0, 1, 0);
"""),
    ],
}

CALIBRATION = {
    "gateway/src/meters_log.h": [
        ("""struct MetersLog {
""",
         """// The calibration in force for the log's values (framework_plan.md, Section 138): its name, each input's factor K in
// V/FS and full-scale level in dB SPL (NaN where the file has none), and the input volume's warning (empty while the
// volume agrees with the calibration's), from the time of its first value on.
struct MlogCalInput {
    int ch = 0;
    double k_v_per_fs = 0.0, fs_spl_db = 0.0;
};
struct MlogCalibration {
    double t = 0.0;
    std::string name, volume_warning;
    std::vector<MlogCalInput> inputs;
};

struct MetersLog {
"""),
        ("""    double error_t = 0.0;  // with an error: the time of the first value not written (Unix seconds)
};
""",
         """    double error_t = 0.0;  // with an error: the time of the first value not written (Unix seconds)
    // The calibrations of the values kept, oldest first: one is added at the first value logged under a calibration
    // other than the newest's; the newest at or before the oldest value kept stays (Section 138). Like the trace
    // table they are held in memory, as the log itself is readable only while the gateway runs.
    std::vector<MlogCalibration> cals;
    MlogCalibration cal_now;  // the calibration in force, as mlog_set_calibration gave it last
};
"""),
        ("""    std::vector<MlogTrace> traces;    // a copy of the table, by number
};

// The conversion of one trace to the units a page shows (meters.js, converter and unitLabel), for a CSV under physical
// units: value = exp ? 10^(v / 20) * a : v * a + b, in `unit`.
struct MlogConversion {
    std::string unit;
    double a = 1.0, b = 0.0;
    bool exp = false;
};
""",
         """    std::vector<MlogTrace> traces;    // a copy of the table, by number
    std::vector<MlogCalibration> cals;  // a copy of the calibrations of the values
};

// The calibration in force now (the gateway's, as the pages convert with it): the next values logged are recorded
// under it.
void mlog_set_calibration(MetersLog* h, const MlogCalibration& c);
"""),
        ("""// The CSV of a view, as the Meters page's Save CSV wrote it (meters.js, trendCsv): the header, then a row per value in
// time order: the time in UTC, the seconds from the first value, the trace's title, the value and its unit. With
// conversions (a page under physical units), the value and unit converted and three more columns: the value in
// full-scale terms, its unit and `calibration`. False if a file could not be read or the sink refused. Before the header,
""",
         """// The CSV of a view, as the Meters page's Save CSV wrote it (meters.js, trendCsv): the header, then a row per value in
// time order: the time in UTC, the seconds from the first value, the trace's title, the value and its unit. With a
// system of physical units ("dbv", "dbu" or "spl", the page's choice), each value converted by the page's rules with
// the calibration in force when it was logged (Section 138) and three more columns: the value in full-scale terms,
// its unit and `calibration`, that calibration as the page describes one. False if a file could not be read or
// the sink refused. Before the header,
"""),
        ("""bool mlog_write_csv(const MlogView& v, const std::map<std::string, MlogConversion>* conv, const std::string& calibration,
                    double written, const std::function<bool(const std::string&)>& sink);
""",
         """bool mlog_write_csv(const MlogView& v, const std::string& system, double written,
                    const std::function<bool(const std::string&)>& sink);
"""),
    ],
    "gateway/src/meters_log.cpp": [
        ("""    h->segs.clear();
    h->pend.clear();
    h->has_last = false;
    h->last = 0.0;
}
""",
         """    h->segs.clear();
    h->pend.clear();
    h->cals.clear();
    h->has_last = false;
    h->last = 0.0;
}
"""),
        ("""        drop_file(h, h->segs.front().path);
        h->segs.erase(h->segs.begin());
    }
}
""",
         """        drop_file(h, h->segs.front().path);
        h->segs.erase(h->segs.begin());
    }
    // the calibrations: the newest at or before the cutoff stays, for the oldest values kept (Section 138)
    while (h->cals.size() > 1 && h->cals[1].t <= cut) h->cals.erase(h->cals.begin());
}

bool same_number(double a, double b) { return a == b || (std::isnan(a) && std::isnan(b)); }

bool same_calibration(const MlogCalibration& a, const MlogCalibration& b) {
    if (a.name != b.name || a.volume_warning != b.volume_warning || a.inputs.size() != b.inputs.size()) return false;
    for (size_t i = 0; i < a.inputs.size(); ++i)
        if (a.inputs[i].ch != b.inputs[i].ch || !same_number(a.inputs[i].k_v_per_fs, b.inputs[i].k_v_per_fs) ||
            !same_number(a.inputs[i].fs_spl_db, b.inputs[i].fs_spl_db))
            return false;
    return true;
}
"""),
        ("""    if (h->pend.size() == before) return;  // the message feeds none of the traces
""",
         """    if (h->pend.size() == before) return;  // the message feeds none of the traces
    // the calibration of these values, recorded at the first value logged under it (framework_plan.md, Section 138)
    if (h->cals.empty() || !same_calibration(h->cals.back(), h->cal_now)) {
        h->cals.push_back(h->cal_now);
        h->cals.back().t = t;
    }
"""),
        ("""void mlog_clear(MetersLog* h) {
""",
         """void mlog_set_calibration(MetersLog* h, const MlogCalibration& c) { h->cal_now = c; }

void mlog_clear(MetersLog* h) {
"""),
        ("""    v->cutoff = cutoff_of(h);
    v->traces = h->traces;
""",
         """    v->cutoff = cutoff_of(h);
    v->traces = h->traces;
    v->cals = h->cals;
"""),
        ("""bool mlog_write_csv(const MlogView& v, const std::map<std::string, MlogConversion>* conv, const std::string& calibration,
                    double written, const std::function<bool(const std::string&)>& sink) {
    const bool physical = conv != nullptr;
""",
         """// One value in a system of physical units with the calibration of its time, by the page's rules (frontend/web/units.js,
// factor and offset; meters.js, converter and shownUnit): a level in dBFS plus the channel's offset, 20 log10(K/sqrt 2)
// in dBV, 2.2185 dB more in dBu, L_FS in dB SPL; a value in FS times its factor, K in V or sqrt(2) p0 10^(L_FS / 20)
// in Pa; a peak kept in dBFS and shown as a value, 10^(v / 20) times the factor. A channel the calibration cannot
// convert keeps its value and full-scale unit, and any other unit passes as it is (framework_plan.md, Section 138).
static void convert_value(const MlogTrace& tr, double v, const std::string& sys, const MlogCalibration* c, double* out,
                          std::string* unit) {
    const double nan = std::nan("");
    const double p0 = 20e-6;                                   // Pa, 0 dB SPL (units.js, P0)
    const double dbu = -20.0 * std::log10(std::sqrt(0.6));     // dBu - dBV (units.js, DBU)
    double factor = nan, offset = nan;
    const MlogCalInput* in = nullptr;
    if (c != nullptr)
        for (const MlogCalInput& e : c->inputs)
            if (e.ch == tr.ch) in = &e;
    if (in != nullptr && sys == "spl" && std::isfinite(in->fs_spl_db)) {
        factor = std::sqrt(2.0) * p0 * std::pow(10.0, in->fs_spl_db / 20.0);
        offset = in->fs_spl_db;
    } else if (in != nullptr && sys != "spl" && std::isfinite(in->k_v_per_fs) && in->k_v_per_fs != 0.0) {
        factor = in->k_v_per_fs;  // a factor of 0 (a damaged file) converts nothing, as units.js says
        offset = 20.0 * std::log10(in->k_v_per_fs / std::sqrt(2.0)) + (sys == "dbu" ? dbu : 0.0);
    }
    const char* level = sys == "dbv" ? "dBV" : sys == "dbu" ? "dBu" : "dB SPL";
    const char* linear = sys == "spl" ? "Pa" : "V";
    const bool in_dbfs = tr.unit == "dBFS";
    if (in_dbfs && (tr.reading == "peak" || tr.reading == "peak_hold") && std::isfinite(factor)) {
        *out = std::pow(10.0, v / 20.0) * factor;
        *unit = linear;
    } else if (in_dbfs) {
        *out = std::isfinite(offset) ? v + offset : v;
        *unit = std::isfinite(offset) ? level : "dBFS";
    } else if (tr.unit == "FS") {
        *out = std::isfinite(factor) ? v * factor : v;
        *unit = std::isfinite(factor) ? linear : "FS";
    } else {
        *out = v;
        *unit = tr.csv_unit.empty() ? tr.unit : tr.csv_unit;
    }
}

// A calibration as the page describes one under physical units (units.js, describe): the system, the calibration's
// name, and the input volume's warning when it disagreed.
static std::string calibration_text(const std::string& sys, const MlogCalibration* c) {
    std::string s = sys == "dbv" ? "Volts (dBV, V)" : sys == "dbu" ? "Volts (dBu, V)" : "Pascals (dB SPL, Pa)";
    s += ", calibration " + (c != nullptr && !c->name.empty() ? c->name : std::string("(unsaved)"));
    if (c != nullptr && !c->volume_warning.empty()) {
        std::string w = c->volume_warning;
        if (w.rfind("The ", 0) == 0) w[0] = 't';  // after a semicolon
        s += "; " + w;
    }
    return s;
}

bool mlog_write_csv(const MlogView& v, const std::string& system, double written,
                    const std::function<bool(const std::string&)>& sink) {
    const bool physical = system == "dbv" || system == "dbu" || system == "spl";
    // each record's calibration: the newest of the view's that began at or before its time, else the oldest
    std::vector<std::string> cal_texts;
    for (const MlogCalibration& c : v.cals) cal_texts.push_back("," + csv_quoted(calibration_text(system, &c)));
    const std::string no_cal = "," + csv_quoted(calibration_text(system, nullptr));
    const auto cal_of = [&v](double t) -> size_t {
        size_t k = 0;
        while (k + 1 < v.cals.size() && v.cals[k + 1].t <= t) ++k;
        return k;
    };
"""),
        ("""    std::string out;
    const std::string cal = physical ? "," + csv_quoted(calibration) : "";
    bool have_first = false;
""",
         """    std::string out;
    bool have_first = false;
"""),
        ("""                std::string value = has ? mlog_js_number(r.v) : "", unit = named;
                if (physical) {
                    const auto c = conv->find(tr.key);
                    if (c != conv->end()) {
                        unit = csv_field(c->second.unit);
                        if (has)
                            value = mlog_js_number(c->second.exp ? std::pow(10.0, r.v / 20.0) * c->second.a
                                                                 : r.v * c->second.a + c->second.b);
                    }
                }
""",
         """                std::string value = has ? mlog_js_number(r.v) : "", unit = named, cal;
                if (physical) {
                    const size_t ci = cal_of(r.t);
                    const MlogCalibration* c = v.cals.empty() ? nullptr : &v.cals[ci];
                    double x = r.v;
                    std::string u;
                    convert_value(tr, r.v, system, c, &x, &u);
                    unit = csv_field(u);
                    if (has) value = mlog_js_number(x);
                    cal = c != nullptr ? cal_texts[ci] : no_cal;
                }
"""),
    ],
    "gateway/src/meters.cpp": [
        ("""#include "meters_log.h"
""",
         """#include "calibration.h"
#include "meters_log.h"
"""),
        ("""// A write error stops the log (Section 55): the console says so once, with the folder and the reason, since the log
""",
         """// The calibration in force, for the log's record of the calibration of its values (framework_plan.md, Section
// 138): the numbers the pages convert with (the calibration part's file entries) and the input volume's warning.
static void log_calibration_now() {
    if (!g_mlog.enabled || !g_mlog.recording) return;
    MlogCalibration c;
    c.name = cal_name();
    std::vector<int> chans;
    cal_channels("input", &chans);
    for (int ch : chans) {
        MlogCalInput e;
        e.ch = ch;
        e.k_v_per_fs = e.fs_spl_db = std::nan("");
        cal_k("input", ch, &e.k_v_per_fs);
        cal_fs_spl(ch, &e.fs_spl_db);
        c.inputs.push_back(e);
    }
    CalVolumeStatus vol;
    cal_volume_parts(&vol);
    if (!vol.input_ok) c.volume_warning = vol.input_message;
    mlog_set_calibration(&g_mlog, c);
}

// A write error stops the log (Section 55): the console says so once, with the folder and the reason, since the log
"""),
        ("""void meters_log_readout(const std::string& readout) {
    mlog_sample(&g_mlog, record_folder(), "readout", readout, unix_now());
""",
         """void meters_log_readout(const std::string& readout) {
    log_calibration_now();
    mlog_sample(&g_mlog, record_folder(), "readout", readout, unix_now());
"""),
        ("""    mlog_sample(&g_mlog, record_folder(), "meters", text, unix_now());  // the trend's traces (plan Section 55)
""",
         """    log_calibration_now();
    mlog_sample(&g_mlog, record_folder(), "meters", text, unix_now());  // the trend's traces (plan Section 55)
"""),
    ],
    "gateway/src/files.cpp": [
        ("""    const mg_request_info* ri = mg_get_request_info(conn);
    std::map<std::string, MlogConversion> conv;
    const std::string conv_text = query_var(ri, "conv"), cal = query_var(ri, "cal");
    const bool physical = !conv_text.empty();
    if (physical) {
        yyjson_doc* doc = yyjson_read(conv_text.data(), conv_text.size(), 0);
        yyjson_val* list = doc != nullptr ? yyjson_doc_get_root(doc) : nullptr;
        size_t i, n;
        yyjson_val* o;
        if (list != nullptr && yyjson_is_arr(list)) yyjson_arr_foreach(list, i, n, o) {
            yyjson_val* key = yyjson_obj_get(o, "key");
            if (key == nullptr || !yyjson_is_str(key)) continue;
            MlogConversion c;
            yyjson_val* u = yyjson_obj_get(o, "unit");
            if (u != nullptr && yyjson_is_str(u)) c.unit = yyjson_get_str(u);
            yyjson_val* a = yyjson_obj_get(o, "a");
            if (a != nullptr && yyjson_is_num(a)) c.a = yyjson_get_num(a);
            yyjson_val* b = yyjson_obj_get(o, "b");
            if (b != nullptr && yyjson_is_num(b)) c.b = yyjson_get_num(b);
            c.exp = yyjson_is_true(yyjson_obj_get(o, "exp"));
            conv[yyjson_get_str(key)] = c;
        }
        if (doc != nullptr) yyjson_doc_free(doc);
    }
""",
         """    const mg_request_info* ri = mg_get_request_info(conn);
    // the page's system of physical units (dbv, dbu or spl; anything else: full scale), each value converted with the
    // calibration of its time (framework_plan.md, Section 138)
    const std::string system = query_var(ri, "system");
"""),
        ("""        mlog_write_csv(view, physical ? &conv : nullptr, cal, csv_time_now(), [conn](const std::string& s) {
""",
         """        mlog_write_csv(view, system, csv_time_now(), [conn](const std::string& s) {
"""),
    ],
    "gateway/checks/meters_log_check.cpp": [
        ('static std::vector<std::string> csv_lines(MetersLog* h, const std::map<std::string, MlogConversion>* conv = nullptr,\n                                          const std::string& cal = "") {\n',
         'static std::vector<std::string> csv_lines(MetersLog* h, const std::string& system = "") {\n'),
        ('    mlog_write_csv(v, conv, cal, kWritten, [&](const std::string& s) { all += s; return true; });\n',
         '    mlog_write_csv(v, system, kWritten, [&](const std::string& s) { all += s; return true; });\n'),
        ('        std::map<std::string, MlogConversion> nconv;\n        nconv[cr.key] = {"RPM (four-stroke, 4 cylinders)", 1.0, 0.0, false};\n        const std::vector<std::string> prows = csv_lines(&nl, &nconv, "cal");\n        check("under physical units the RPM row keeps its unit in both unit columns, quoted (1 = yes)",\n              prows.size() == 3 && ends(prows[2], ",13890,\\"RPM (four-stroke, 4 cylinders)\\",13890,"\n                                                  "\\"RPM (four-stroke, 4 cylinders)\\",\\"cal\\"") ? 1 : 0, 1, 0);\n        check("  and the Note row its own (1 = yes)",\n              prows.size() == 3 && ends(prows[1], ",70,MIDI (A4=440 Hz),70,MIDI (A4=440 Hz),\\"cal\\"") ? 1 : 0, 1, 0);\n',
         '        // in volts, with no calibration recorded: the calibration column says so (plan Section 138)\n        const std::vector<std::string> prows = csv_lines(&nl, "dbv");\n        check("under physical units the RPM row keeps its unit in both unit columns, quoted (1 = yes)",\n              prows.size() == 3 && ends(prows[2], ",13890,\\"RPM (four-stroke, 4 cylinders)\\",13890,"\n                                                  "\\"RPM (four-stroke, 4 cylinders)\\","\n                                                  "\\"Volts (dBV, V), calibration (unsaved)\\"") ? 1 : 0, 1, 0);\n        check("  and the Note row its own (1 = yes)",\n              prows.size() == 3 && ends(prows[1], ",70,MIDI (A4=440 Hz),70,MIDI (A4=440 Hz),"\n                                                  "\\"Volts (dBV, V), calibration (unsaved)\\"") ? 1 : 0, 1, 0);\n'),
        ('    std::printf("the CSV under physical units: each trace converted as the page says\\n");\n    std::map<std::string, MlogConversion> conv;\n    conv[trace("rms", 0, "dBFS").key] = {"dBV", 1.0, -3.0103, false};\n    conv[trace("level", 0, "dBFS").key] = {"dB SPL", 1.0, 120.0, false};\n    rows = csv_lines(&h, &conv, "Bench mic, dB SPL");\n    check_text("header with the full-scale columns", rows.empty() ? "" : rows[0],\n               "time_utc,seconds,trace,value,unit,value_fs,unit_fs,calibration");\n    check_text("the rms row: plus the offset, in dBV", rows.size() > 1 ? rows[1] : "",\n               "2025-12-13T00:00:00.000Z,0.000,\\"Channel 1: rms\\"," + mlog_js_number(-3.0102999566398116 - 3.0103) +\n                   ",dBV,-3.0102999566398116,dBFS,\\"Bench mic, dB SPL\\"");\n    check_text("the readout\'s row, no conversion given: as it is", rows.size() > 3 ? rows[3] : "",\n               "2025-12-13T00:00:00.100Z,0.100,\\"Channel 1: peak_freq\\",997.5,Hz,997.5,Hz,\\"Bench mic, dB SPL\\"");\n    MlogConversion peak_v = {"V", 2.0, 0.0, true};\n    std::map<std::string, MlogConversion> conv2 = {{trace("rms", 0, "dBFS").key, peak_v}};\n    rows = csv_lines(&h, &conv2, "x");\n    check_text("a peak kept in dBFS shown as a value: 10^(v/20) x factor", rows.size() > 1 ? rows[1] : "",\n               "2025-12-13T00:00:00.000Z,0.000,\\"Channel 1: rms\\"," +\n                   mlog_js_number(std::pow(10.0, -3.0102999566398116 / 20.0) * 2.0) +\n                   ",V,-3.0102999566398116,dBFS,\\"x\\"");\n\n',
         '    std::printf("the CSV under physical units: each value with the calibration of its time (plan Section 138)\\n");\n    {\n        MetersLog ph;\n        ph.enabled = true;\n        ph.recording = true;\n        const std::string pf = (base / "phys").string();\n        mlog_set_page_traces(&ph, 1, {trace("rms", 0, "dBFS"), trace("rms", 0, "FS"), trace("peak", 0, "dBFS"),\n                                      trace("level", 0, "dBFS")});\n        // calibration A: K = 1 V/FS and a full-scale level of 120 dB SPL; then B: K = 2 V/FS, no dB SPL, and the\n        // input\'s volume differing from the calibration\'s\n        MlogCalibration a, b;\n        a.name = "Cal A";\n        a.inputs = {{0, 1.0, 120.0}};\n        b.name = "Cal B";\n        b.inputs = {{0, 2.0, std::nan("")}};\n        b.volume_warning = "The system volume differs from the calibration\'s: input 50 % against 40 %";\n        mlog_set_calibration(&ph, a);\n        mlog_sample(&ph, pf, "meters", mm, t0);\n        mlog_set_calibration(&ph, b);\n        mlog_sample(&ph, pf, "meters", mm, t0 + 1.0);\n        // the rows: the header, then rms dBFS, rms FS, peak dBFS and level dBFS at t0 under A, the same at t0 + 1\n        // under B; the fields: time, seconds, title, value, unit, value_fs, unit_fs, calibration\n        const std::vector<std::string> fs = csv_lines(&ph), dbv = csv_lines(&ph, "dbv"), dbu = csv_lines(&ph, "dbu"),\n                                       spl = csv_lines(&ph, "spl");\n        const auto field = [](const std::vector<std::string>& rows, size_t row, size_t col) -> std::string {\n            if (row >= rows.size()) return "";\n            std::vector<std::string> out(1);\n            bool quoted = false;\n            const std::string& s = rows[row];\n            for (size_t i = 0; i < s.size(); ++i) {\n                if (s[i] == \'"\' && quoted && i + 1 < s.size() && s[i + 1] == \'"\') {\n                    out.back() += \'"\';\n                    ++i;\n                } else if (s[i] == \'"\') {\n                    quoted = !quoted;\n                } else if (s[i] == \',\' && !quoted) {\n                    out.emplace_back();\n                } else {\n                    out.back() += s[i];\n                }\n            }\n            return col < out.size() ? out[col] : "";\n        };\n        const auto num = [&field](const std::vector<std::string>& rows, size_t row) {\n            const std::string s = field(rows, row, 3);\n            return s.empty() ? std::nan("") : std::stod(s);\n        };\n        check("rows: the header and 8 values", static_cast<double>(dbv.size()), 9, 0);\n        const double rms_db = num(fs, 1), rms = num(fs, 2), peak = num(fs, 3), level = num(fs, 4);\n        const double sq2 = std::sqrt(2.0), dbu_dbv = -20.0 * std::log10(std::sqrt(0.6));\n        const std::string cal_a = "Volts (dBV, V), calibration Cal A";\n        const std::string cal_b = "Volts (dBV, V), calibration Cal B; the system volume differs from the "\n                                  "calibration\'s: input 50 % against 40 %";\n        check("dBV, rms dBFS under A: plus 20 log10(1/sqrt 2)", num(dbv, 1), rms_db + 20.0 * std::log10(1.0 / sq2),\n              1e-12);\n        check_text("  its unit", field(dbv, 1, 4), "dBV");\n        check_text("  its calibration, A\'s", field(dbv, 1, 7), cal_a);\n        check("  its full-scale value kept", num(fs, 1), std::stod(field(dbv, 1, 5)), 0);\n        check("dBV, the same under B: plus 20 log10(2/sqrt 2)", num(dbv, 5), rms_db + 20.0 * std::log10(2.0 / sq2),\n              1e-12);\n        check_text("  its calibration, B\'s with the volume\'s warning", field(dbv, 5, 7), cal_b);\n        check("dBV, rms FS under A: times 1, in V", num(dbv, 2), rms * 1.0, 1e-15);\n        check("  under B: times 2", num(dbv, 6), rms * 2.0, 1e-15);\n        check_text("  its unit", field(dbv, 6, 4), "V");\n        check("dBV, a peak kept in dBFS under B: 10^(v/20) x 2, in V", num(dbv, 7), std::pow(10.0, peak / 20.0) * 2.0,\n              1e-15);\n        check_text("  its unit", field(dbv, 7, 4), "V");\n        check("dBu, rms dBFS under A: dBV\'s plus 2.2185 dB", num(dbu, 1),\n              rms_db + 20.0 * std::log10(1.0 / sq2) + dbu_dbv, 1e-12);\n        check_text("  its unit and calibration", field(dbu, 1, 4) + " | " + field(dbu, 1, 7),\n                   "dBu | Volts (dBu, V), calibration Cal A");\n        check("dB SPL, the level under A: plus 120", num(spl, 4), level + 120.0, 1e-12);\n        check_text("  its unit", field(spl, 4, 4), "dB SPL");\n        check("  under B, which has no dB SPL: as it is", num(spl, 8), level, 0);\n        check_text("  in dBFS", field(spl, 8, 4), "dBFS");\n        check("Pa, rms FS under A: times sqrt(2) p0 10^(120/20)", num(spl, 2), rms * sq2 * 20e-6 * 1e6, 1e-12);\n        check_text("  its unit", field(spl, 2, 4), "Pa");\n        check("  under B: as it is, in FS", num(spl, 6), rms, 0);\n        check_text("  its unit", field(spl, 6, 4), "FS");\n        check("a peak under B in dB SPL, no factor: a level as it is", num(spl, 7), peak, 0);\n        check_text("  in dBFS", field(spl, 7, 4), "dBFS");\n        // the length kept: 10 s, a value at t0 + 100; the cutoff t0 + 90 passes B\'s start, so A leaves and B stays\n        mlog_set_seconds(&ph, 10.0);\n        mlog_sample(&ph, pf, "meters", mm, t0 + 100.0);\n        MlogView pv;\n        const bool viewed = mlog_view(&ph, &pv);\n        check("the length passed: the calibrations kept, B alone (1 = yes)",\n              viewed && pv.cals.size() == 1 && pv.cals[0].name == "Cal B" ? 1 : 0, 1, 0);\n        if (viewed) mlog_release(&ph);\n        mlog_clear(&ph);\n        check("Clear: no calibration kept", static_cast<double>(ph.cals.size()), 0, 0);\n    }\n\n'),
    ],
    "gateway/checks/files_check.cpp": [
        ('    gw_lock();\n    for (int i = 0; i < 5; ++i) mlog_sample(meters_log(), record_folder(), "meters", mm, 1765584000.0 + 0.1 * i);\n',
         '    // the calibration in force for these values (framework_plan.md, Section 138): "bench", input 1 at 1 V/FS\n    MlogCalibration bench;\n    bench.name = "bench";\n    bench.inputs = {{0, 1.0, std::nan("")}};\n    gw_lock();\n    mlog_set_calibration(meters_log(), bench);\n    for (int i = 0; i < 5; ++i) mlog_sample(meters_log(), record_folder(), "meters", mm, 1765584000.0 + 0.1 * i);\n'),
        ('    // converted: the page under dBV sends each trace\'s conversion and the calibration\n    r = http(port, "GET", "/api/trace/meters_log.csv?conv=%5B%7B%22key%22%3A%22rms%7C0%7CdBFS%22%2C%22unit%22%3A%22dBV%22"\n                          "%2C%22a%22%3A1%2C%22b%22%3A-3%2C%22exp%22%3Afalse%7D%5D&cal=bench%2C%20dBV");\n    check_text("  converted for dBV, with the full-scale columns",\n               r.body.substr(0, std::min<size_t>(r.body.size(), times.size() + 153)),\n               times + std::string("time_utc,seconds,trace,value,unit,value_fs,unit_fs,calibration\\r\\n"\n                                   "2025-12-13T00:00:00.000Z,0.000,\\"Channel 1: RMS\\",-6.010299956639812,dBV,"\n                                   "-3.0102999566398116,dBFS,\\"bench, dBV\\"\\r\\n")\n                           .substr(0, 153));\n',
         '    // converted: the page under dBV names its system, and the gateway converts each value with the calibration of\n    // its time, "bench" at 1 V/FS (framework_plan.md, Section 138)\n    r = http(port, "GET", "/api/trace/meters_log.csv?system=dbv");\n    const std::string conv_head = times + "time_utc,seconds,trace,value,unit,value_fs,unit_fs,calibration\\r\\n" +\n                                  "2025-12-13T00:00:00.000Z,0.000,\\"Channel 1: RMS\\"," +\n                                  mlog_js_number(-3.0102999566398116 + 20.0 * std::log10(1.0 / std::sqrt(2.0))) +\n                                  ",dBV,-3.0102999566398116,dBFS,\\"Volts (dBV, V), calibration bench\\"\\r\\n";\n    check_text("  converted for dBV with the calibration of its time, with the full-scale columns",\n               r.body.substr(0, std::min(r.body.size(), conv_head.size())), conv_head);\n'),
    ],
    "frontend/checks/meters_page_check.js": [
        ('// under dBV the link carries each trace\'s conversion and the calibration\nL.deliver(Object.assign(stateWith(calOf(K1, LFS1)), {meters_log: logState().meters_log}));\nL.byId("mt-units").value = "dbv";\nL.byId("mt-units").fire("change");\nconst nC2 = (L.created || []).length;\nL.byId("mt-tr-csv").fire("click");\nconst link2 = (L.created || [])[nC2];\nconst q = link2 ? new URLSearchParams(link2.href.split("?")[1] || "") : new URLSearchParams("");\nconst conv = q.get("conv") ? JSON.parse(q.get("conv")) : [];\ncheck("dBV: the link names each trace\'s conversion (traces)", conv.length, L.ev("trend.traces.length"), 0);\ncheck("dBV: the level\'s conversion adds 20 log10(K / sqrt 2) and says dBV (dB)",\n      conv[0] && conv[0].unit === "dBV" && conv[0].a === 1 && !conv[0].exp ? conv[0].b : NaN,\n      20 * Math.log10(K1 / Math.SQRT2), 1e-9);\ncheck("dBV: and the calibration in force (1 = yes)", (q.get("cal") || "").length > 0 ? 1 : 0, 1, 0);\n\n',
         '// under dBV the link names the system of units alone: the gateway converts each value with the calibration of its\n// time (framework_plan.md, Section 138)\nL.deliver(Object.assign(stateWith(calOf(K1, LFS1)), {meters_log: logState().meters_log}));\nL.byId("mt-units").value = "dbv";\nL.byId("mt-units").fire("change");\nconst nC2 = (L.created || []).length;\nL.byId("mt-tr-csv").fire("click");\nconst link2 = (L.created || [])[nC2];\ncheck("dBV: the link names the system alone (1 = ?system=dbv)",\n      link2 && link2.href === "/api/trace/meters_log.csv?system=dbv" ? 1 : 0, 1, 0);\n\n'),
    ],
    "frontend/web/meters.js": [
        ("""        const physical = CalUnits.system() !== "fs";
        const q = physical ? `?conv=${encodeURIComponent(JSON.stringify(logConversions()))}` +
            `&cal=${encodeURIComponent(CalUnits.describe())}` : "";
""",
         """        // the system of units chosen; the gateway converts each value with the calibration of its time
        // (framework_plan.md, Section 138)
        const q = CalUnits.system() !== "fs" ? `?system=${CalUnits.system()}` : "";
"""),
        # the conversions the page sent before: the gateway now makes them per value
        ('// Each trace\'s conversion to the units shown (converter and unitLabel), for the gateway\'s CSV under physical units.\nfunction logConversions() {\n    return trend.traces.map(t => {\n        const c = {key: logKey(t), unit: csvUnit(t), a: 1, b: 0, exp: false};\n        if (peakAsValue(t.unit, t.ch, t.reading)) { c.a = CalUnits.factor(t.ch, "input"); c.exp = true; }\n        else if (t.unit === "dBFS") c.b = CalUnits.offset(t.ch, "input") ?? 0;\n        else if (t.unit === "FS") c.a = CalUnits.factor(t.ch, "input") ?? 1;\n        return c;\n    });\n}\n\n',
         ""),
    ],
}

GROUPS = {"notice": NOTICE, "calibration": CALIBRATION}


def apply_group(name):
    for path, edits in GROUPS[name].items():
        p = pathlib.Path(path)
        raw = p.read_bytes()
        if b"\0" in raw:
            raise SystemExit(f"{path}: a NUL byte, the file was read stale")
        crlf = b"\r\n" in raw
        text = raw.decode("utf-8").replace("\r\n", "\n")
        for old, new in edits:
            if text.count(old) != 1:
                raise SystemExit(f"{path}: not found once: {old[:80]!r}")
            text = text.replace(old, new)
        if crlf:
            text = text.replace("\n", "\r\n")
        p.write_bytes(text.encode("utf-8"))
        print(name, "edited", path, len(edits))


if __name__ == "__main__":
    if len(sys.argv) < 2 or any(a not in GROUPS for a in sys.argv[1:]):
        raise SystemExit(__doc__)
    for group in sys.argv[1:]:
        apply_group(group)
