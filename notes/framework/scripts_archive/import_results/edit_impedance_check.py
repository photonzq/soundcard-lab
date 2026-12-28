"""Section 9 of gateway/checks/impedance_check.cpp, a ZMA file imported as the device's result (plan Section 169):
the reader's checks and the service's, put before main, called after the automatic level's, and named in the file's
heading.

    python edit_impedance_check.py gateway/checks/impedance_check.cpp
"""
import sys
p = sys.argv[1]
s = open(p, encoding="utf-8", newline="").read()
crlf = "\r\n" in s
s = s.replace("\r\n", "\n")
section = r'''// ---- 9. a ZMA file imported as the device's result (framework_plan.md, Section 169) --------------------------------

// A field of a JSON text by a dotted path, as text ("(none)" when missing, "null" for null, numbers as %.9g).
static std::string json_path(const std::string& text, const std::string& path) {
    yyjson_doc* d = yyjson_read(text.data(), text.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
    yyjson_val* v = d ? yyjson_doc_get_root(d) : nullptr;
    for (size_t start = 0; v != nullptr;) {
        const size_t dot = path.find('.', start);
        const std::string key = path.substr(start, dot == std::string::npos ? std::string::npos : dot - start);
        v = yyjson_is_obj(v) ? yyjson_obj_getn(v, key.data(), key.size()) : nullptr;
        if (dot == std::string::npos) break;
        start = dot + 1;
    }
    std::string out = v == nullptr        ? "(none)"
                      : yyjson_is_null(v) ? "null"
                      : yyjson_is_str(v)  ? yyjson_get_str(v)
                      : yyjson_is_num(v)  ? num(yyjson_get_num(v))
                                          : "?";
    if (d) yyjson_doc_free(d);
    return out;
}

static void zma_import() {
    std::printf("--- 9. A ZMA file imported as the device's result\n");
    // the reader: comments, a header and an empty line skipped; spaces, tabs, commas and semicolons; CRLF; sorted, a
    // repeated frequency kept once (its first line); |Z| and phase into Z
    RVec f;
    CVec z;
    std::string why;
    const std::string text = "* written by a loudspeaker program\r\nFreq(Hz)\tMag(ohm)\tPhase(deg)\r\n\r\n"
                             "1000\t10\t90\r\n100 8 0\r\n10000,12,-90\r\n1000;99;0\r\n# the end\r\n";
    const bool read = imp_zma_parse(text, &f, &z, &why);
    check_int("a ZMA file with a comment, a header and four lines is read (1 = yes)", read ? 1 : 0, 1);
    check_rvec("  its frequencies, sorted, 1 kHz once (Hz)", f, {100.0, 1000.0, 10000.0}, 0.0);
    check_cvec("  its Z from |Z| and phase, 1 kHz from its first line (ohm)", z,
               {cx(8.0), Cx{0.0, 10.0}, Cx{0.0, -12.0}}, 1e-12);
    // our own export read back gives the same export
    const RVec f0 = {20.0, 85.5, 1234.5678, 19999.0};
    const CVec z0 = {Cx{6.1, 0.4}, Cx{30.2, -11.7}, Cx{7.05, 2.25}, Cx{9.5, 14.0}};
    const std::string ours = imp_zma_text(f0, z0);
    RVec f1;
    CVec z1;
    const bool back = imp_zma_parse(ours, &f1, &z1, &why);
    check_int("this program's own ZMA export is read (1 = yes)", back ? 1 : 0, 1);
    check_text("  and written again, the same text", back ? imp_zma_text(f1, z1) : std::string(), ours);
    check_cvec("  its Z within the export's digits (|Z| 9, phase 6)", z1, z0, 1e-6);
    check_int("a UTF-8 byte-order mark before the first line is left out (1 = read)",
              imp_zma_parse("\xEF\xBB\xBF" "100 8 0\n200 9 5\n", &f1, &z1, &why) && f1.size() == 2 ? 1 : 0, 1);
    struct Refused {
        const char* text;
        const char* why;
    };
    const Refused refused[] = {
        {"100 8\n200 9 5\n", "line 1 starts with a number but does not hold three: frequency, |Z| and phase"},
        {"100 8 0\n0 9 5\n", "line 2 has a frequency that is not above 0 Hz"},
        {"100 -8 0\n200 9 5\n", "line 1 has a negative |Z|"},
        {"100 8 0\n200 nan 5\n", "line 2 holds a value that is not a finite number"},
        {"100,5 8,25 10,0\n200,5 9,0 5,0\n", "line 1 writes a decimal comma: the reader takes a decimal point"},
        {"100 8 0\n", "the file holds fewer than two points of frequency, |Z| and phase"},
        {"", "the file holds fewer than two points of frequency, |Z| and phase"},
    };
    for (const Refused& r : refused) {
        why.clear();
        const bool ok = imp_zma_parse(r.text, &f1, &z1, &why);
        check_text("refused, with its reason: " + clip(r.text, 30), ok ? std::string("(read)") : why, r.why);
    }

    // the service: the file stands as the device's result, its files and T/S capture follow, Clear and a sweep end it
    impedance_set_hooks(ImpedanceHooks{phase_stand_in, nullptr});
    gw_set_command_hook(command_hook);
    g_phase_now = "idle";
    auto send = [](const std::string& kind, const std::string& body) {
        Msg m;
        if (msg_parse(body.data(), body.size(), &m)) {
            m.page = 1;
            gw_handle(kind.c_str(), &m);
            msg_free(&m);
        }
    };
    const std::string file = R"({"type":"impedance","action":"device_import","name":"C:\\drivers\\cone.zma",)"
                             R"("text":"Freq Mag Phase\r\n100 8 0\r\n1000 10 90\r\n10000 12 -90\r\n"})";
    send("impedance", file);
    const std::string res = impedance_result_text();
    check_text("imported: the result names the file, without its folder", json_path(res, "imported.name"), "cone.zma");
    check_text("  its points", json_path(res, "imported.points"), "3");
    check_text("  run 0", json_path(res, "run"), "0");
    check_text("  measured_at, the time it was imported", json_path(res, "measured_at"), num(g_t0));
    check_text("  the device's reply", state_field("messages.device"),
               "Imported cone.zma: 3 points, 100 to 10000 Hz, shown as the device's result until its next sweep.");
    check_text("  the state's device: the file's name", state_field("device.imported"), "cone.zma");
    check_text("  the state's device: run 0", state_field("device.run"), "0");
    check_int("  a result for the Files page (1 = yes)", impedance_has_result() ? 1 : 0, 1);
    std::string csv;
    check_int("  the CSV is written (1 = yes)", impedance_csv(&csv) ? 1 : 0, 1);
    check_text("  its first line names the file", csv.substr(0, csv.find('\r')),
               "# impedance imported from cone.zma (a ZMA file: |Z| and phase; no calibration applied, no coherence or "
               "measured ratio)");
    std::string zma;
    check_int("  the ZMA is written (1 = yes)", impedance_zma(&zma) ? 1 : 0, 1);
    check_text("  as the file's points", zma, "100 8 0\r\n1000 10 90\r\n10000 12 -90\r\n");
    yyjson_mut_doc* td = yyjson_mut_doc_new(nullptr);
    check_int("  the Files page's trace (1 = given)", impedance_trace(td) != nullptr ? 1 : 0, 1);
    yyjson_mut_doc_free(td);
    send("impedance_ts", R"({"type":"impedance_ts","action":"capture_free"})");
    check_text("  captured as the free-air sweep for T/S: run 0", json_path(impedance_ts_text(), "free.run"), "0");
    check_text("  with its 3 points", json_path(impedance_ts_text(), "free.points"), "3");
    send("impedance_ts", R"({"type":"impedance_ts","action":"clear_all"})");
    // a file that is not read is refused in the device's panel, and the file in force stays
    send("impedance", R"({"type":"impedance","action":"device_import","name":"bad.zma","text":"100 8\n"})");
    check_text("a file that is not read: refused with its reason", state_field("messages.device"),
               "The file was not imported: line 1 starts with a number but does not hold three: frequency, |Z| and "
               "phase");
    check_text("  as an error", state_field("levels.device"), "error");
    check_text("  the file before stays", json_path(impedance_result_text(), "imported.name"), "cone.zma");
    // Clear of the device clears the file
    send("impedance", R"({"type":"impedance","action":"clear","role":"device"})");
    check_text("Clear: the device's reply", state_field("messages.device"), "The imported file was cleared.");
    check_text("  no result", json_path(impedance_result_text(), "f"), "(none)");
    check_text("  no device in the state", state_field("device"), "null");
    // refused while the device is being swept; the sweep's result replaces the file
    send("impedance", file);
    send("impedance", R"({"type":"impedance","action":"measure","role":"device"})");
    send("impedance", file);
    check_text("while the device is swept: refused", state_field("messages.device"),
               "The file was not imported: the device is being swept; wait for its sweep or cancel it");
    const double nan = std::numeric_limits<double>::quiet_NaN();
    const std::vector<double> nans(3, nan);
    const std::vector<std::vector<double>> rows = {{100.0, 1000.0, 10000.0}, {-6.0206, -6.0206, -6.0206},
                                                   {0.0, 0.0, 0.0}, nans, nans, {1.0, 1.0, 1.0}};
    impedance_on_fra_result(g_run_no, rows, 0, 1, 240.0, 240.0);
    check_text("the device's sweep replaces the file: the result names none", json_path(impedance_result_text(),
               "imported"), "(none)");
    check_text("  its run", json_path(impedance_result_text(), "run"), std::to_string(g_run_no));
    check_text("  nor the state's device", state_field("device.imported"), "(none)");
    gw_set_command_hook(nullptr);
}

int main() {'''
old = "int main() {"
assert s.count(old) == 1
s = s.replace(old, section, 1)
old2 = "    auto_level();\n    gw_unlock();"
assert s.count(old2) == 1
s = s.replace(old2, "    auto_level();\n    zma_import();\n    gw_unlock();")
old3 = "//\n// Each check prints ok or FAIL"
assert s.count(old3) == 1
s = s.replace(old3, '''//   9. A ZMA file imported as the device's result (framework_plan.md, Section 169): the reader on comments, separators,
//      order, repeated frequencies, this program's own export and the files it refuses; then the action device_import
//      through impedance_handle, the result, the state, the CSV, the ZMA, the trace and the T/S capture that follow it,
//      a refusal, Clear, the refusal while the device is swept and the sweep's result that replaces the file.
//
// Each check prints ok or FAIL''')
if crlf: s = s.replace("\n", "\r\n")
open(p, "w", encoding="utf-8", newline="").write(s)
print("done", crlf)
