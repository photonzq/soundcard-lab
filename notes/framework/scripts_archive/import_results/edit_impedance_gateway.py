"""The gateway's edits for a ZMA file imported as the device's result (plan Section 169): the CSV header, the
Files page's trace, the T/S capture, the state's device, the reset, the action device_import and its refusal text,
each an exact replacement that must occur once, in a CRLF file.

    python edit_impedance_gateway.py gateway/src/impedance.cpp
"""
import sys
p = sys.argv[1]
s = open(p, encoding="utf-8", newline="").read()
assert "\r\n" in s
s = s.replace("\r\n", "\n")
reps = [
 ('''    std::string used = join(a.used, ", "), skipped = join(a.skipped, ", ");
    std::vector<std::string> out = {
        "impedance sweep, run " + std::to_string(g_device_run),''',
  '''    std::string used = join(a.used, ", "), skipped = join(a.skipped, ", ");
    if (g_imported) {  // a ZMA file (Section 169): its impedance as written, no correction applied, nothing measured
        std::vector<std::string> out = {
            "impedance imported from " + g_imp_name + " (a ZMA file: |Z| and phase; no calibration applied, no "
            "coherence or measured ratio)",
            "flags: " + flags};
        for (const std::string& line : measured_lines("imported", g_imp_t)) out.push_back(line);
        for (const std::string& line : csv_time_lines(csv_time_now(), std::nan(""))) out.push_back(line);
        return out;
    }
    std::vector<std::string> out = {
        "impedance sweep, run " + std::to_string(g_device_run),'''),
 ('''bool impedance_csv(std::string* text) {
    if (!g_has_arrays || !g_has_device) return false;''',
  '''bool impedance_csv(std::string* text) {
    if (!g_has_arrays || !has_device_result()) return false;'''),
 ('''        if (!g_has_arrays || !g_has_device || g_arrays.f.empty()) {
            ts_recompute("Measure the device first before capturing the free-air sweep.", "error");
            return true;
        }
        g_ts_free = TsSweep{g_arrays.f, g_arrays.z, g_arrays.flags, g_device_run, g_device_t};''',
  '''        if (!g_has_arrays || !has_device_result() || g_arrays.f.empty()) {
            ts_recompute("Measure the device first before capturing the free-air sweep.", "error");
            return true;
        }
        g_ts_free = TsSweep{g_arrays.f, g_arrays.z, g_arrays.flags, result_run(), result_time()};'''),
 ('''        if (!g_has_arrays || !g_has_device || g_arrays.f.empty()) {
            ts_recompute("Measure the device first before capturing the loaded sweep.", "error");
            return true;
        }
        g_ts_loaded = TsSweep{g_arrays.f, g_arrays.z, g_arrays.flags, g_device_run, g_device_t};''',
  '''        if (!g_has_arrays || !has_device_result() || g_arrays.f.empty()) {
            ts_recompute("Measure the device first before capturing the loaded sweep.", "error");
            return true;
        }
        g_ts_loaded = TsSweep{g_arrays.f, g_arrays.z, g_arrays.flags, result_run(), result_time()};'''),
 ('''yyjson_mut_val* impedance_trace(yyjson_mut_doc* d) {
    if (!g_has_arrays || !g_has_device) return nullptr;''',
  '''yyjson_mut_val* impedance_trace(yyjson_mut_doc* d) {
    if (!g_has_arrays || !has_device_result()) return nullptr;'''),
 ('''    jset_int(d, info, "run", g_device_run);
    jset_val(d, info, "flags", flag_names_json(d));
    jset_str(d, info, "interpolation", c.interp);
    yyjson_mut_val* t = yyjson_mut_obj(d);
    jset_str(d, t, "kind", "table");
    jset_str(d, t, "title",
             "Impedance, run " + std::to_string(g_device_run) + ", " + c.mode + " mode, corrected with " +
                 (used.empty() ? std::string("no step") : used) +
                 (a.skipped.empty() ? std::string() : " (skipped: " + join(a.skipped, ", ") + ")") +
                 ", fixture calibration set " + set_name);''',
  '''    jset_int(d, info, "run", result_run());
    if (g_imported) jset_str(d, info, "imported", g_imp_name);
    jset_val(d, info, "flags", flag_names_json(d));
    jset_str(d, info, "interpolation", c.interp);
    yyjson_mut_val* t = yyjson_mut_obj(d);
    jset_str(d, t, "kind", "table");
    if (g_imported)
        jset_str(d, t, "title", "Impedance imported from " + g_imp_name + " (a ZMA file, no calibration applied)");
    else
        jset_str(d, t, "title",
                 "Impedance, run " + std::to_string(g_device_run) + ", " + c.mode + " mode, corrected with " +
                     (used.empty() ? std::string("no step") : used) +
                     (a.skipped.empty() ? std::string() : " (skipped: " + join(a.skipped, ", ") + ")") +
                     ", fixture calibration set " + set_name);'''),
 ('''    if (ok) stamp = local_time(g_device_t, "%Y%m%d-%H%M%S");''',
  '''    if (ok) stamp = local_time(result_time(), "%Y%m%d-%H%M%S");'''),
 ('''    g_has_arrays = false;
    g_arrays = ResultArrays();
    g_spot_on = g_spot_tone_was_on = false;''',
  '''    g_has_arrays = false;
    g_arrays = ResultArrays();
    g_imported = false;
    g_imp_f.clear();
    g_imp_z.clear();
    g_imp_name.clear();
    g_imp_t = 0.0;
    g_spot_on = g_spot_tone_was_on = false;'''),
 ('''    if (act == "set_import") return "The set was not imported: ";''',
  '''    if (act == "set_import") return "The set was not imported: ";
    if (act == "device_import") return "The file was not imported: ";'''),
 ('''    else if (act == "cancel") fail_panel = PN_DEVICE;''',
  '''    else if (act == "cancel" || act == "device_import") fail_panel = PN_DEVICE;'''),
 ('''    } else if (act == "set_import") {
        ok = set_import(mget(m, "data"), py_strip(text_of("name")));
    } else if (act == "hello") {''',
  '''    } else if (act == "set_import") {
        ok = set_import(mget(m, "data"), py_strip(text_of("name")));
    } else if (act == "device_import") {
        ok = device_import(mget(m, "text"), text_of("name"));
    } else if (act == "hello") {'''),
 ('''    if (g_has_device) {
        yyjson_mut_val* dv = yyjson_mut_obj(d);
        jset_num(d, dv, "measured_at", g_device_t);
        jset_int(d, dv, "run", g_device_run);
        yyjson_mut_val* diff = yyjson_mut_arr(d);
        device_differs(d, diff);
        jset_val(d, dv, "differs", diff);
        jset_val(d, o, "device", dv);''',
  '''    if (has_device_result()) {
        yyjson_mut_val* dv = yyjson_mut_obj(d);
        jset_num(d, dv, "measured_at", result_time());
        jset_int(d, dv, "run", result_run());
        yyjson_mut_val* diff = yyjson_mut_arr(d);
        device_differs(d, diff);  // none for a file, which was not measured with this page's settings
        jset_val(d, dv, "differs", diff);
        if (g_imported) jset_str(d, dv, "imported", g_imp_name);
        jset_val(d, o, "device", dv);'''),
]
for a, b in reps:
    n = s.count(a)
    if n != 1:
        print("COUNT", n, a[:80]); sys.exit(1)
    s = s.replace(a, b)
s = s.replace("\n", "\r\n")
open(p, "w", encoding="utf-8", newline="").write(s)
print("done")
