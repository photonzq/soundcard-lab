"""One-off edit of gateway/checks/files_check.cpp for plan Section 97: in check_data_files, a calibration file and a
fixture calibration set uploaded into their own folders whatever the Folder field says, the same name answered 409 and
replaced with replace=1, a calibration file that does not read, a name a calibration does not take and a set of a later
version refused with nothing left behind, and GET /api/calibrations listing both with their notes, sizes and the
calibration in force, a file of another format left out; a download of the calibration through its page's route.

Argument: the repository root.
"""
import os
import sys

p = os.path.join(sys.argv[1], "gateway", "checks", "files_check.cpp")
t = open(p, encoding="utf-8", newline="").read()
crlf = "\r\n" in t
t = t.replace("\r\n", "\n")

OLD = '''    // the run's files removed
    std::error_code ec;
    std::filesystem::remove_all(fs_path(path_join(data, "sounds")), ec);
    std::filesystem::remove_all(fs_path(path_join(data, "files")), ec);
    std::filesystem::remove_all(fs_path(path_join(data, "presets")), ec);
}
'''
NEW = '''    check_calibration_files(port, data);
    // the run's files removed
    std::error_code ec;
    std::filesystem::remove_all(fs_path(path_join(data, "sounds")), ec);
    std::filesystem::remove_all(fs_path(path_join(data, "files")), ec);
    std::filesystem::remove_all(fs_path(path_join(data, "presets")), ec);
    std::filesystem::remove_all(fs_path(path_join(data, "calibration")), ec);
    std::filesystem::remove_all(fs_path(path_join(data, "impedance_sets")), ec);
}
'''

FUNC = r'''// The calibration files and the fixture calibration sets on the Files page (framework_plan.md, Section 97): the upload
// places each by its format when its page could read it, and GET /api/calibrations lists both.
static void check_calibration_files(int port, const std::string& data) {
    std::printf("the calibration files and the fixture calibration sets (plan Section 97)\n");
    const std::string cal_dir = path_join(data, "calibration"), set_dir = path_join(data, "impedance_sets");
    const std::string cal_json = R"({"format": "scm-calibration-1", "name": "bench A", "note": "E2x2 line", )"
                                 R"("created": "2026-12-10 09:00:00", "instruments": "DMM", "outputs": [], "inputs": []})";
    const std::string up_cal = "/api/data/upload?dir=sounds&name=" + url_encode("bench A.json");
    Reply r = http_post(port, up_cal, cal_json);
    check_text("a calibration file: into calibration, whatever the folder (HTTP status, file)",
               std::to_string(r.status) + " " + answer_field(r.body, "file"), "200 calibration/bench A.json");
    std::string text;
    read_file(path_join(cal_dir, "bench A.json"), &text);
    check_text("  written as sent", text, cal_json);
    r = http_post(port, up_cal, cal_json);
    check_text("  the same name again: 409, it exists", std::to_string(r.status) + " " + answer_field(r.body, "exists"),
               "409 true");
    r = http_post(port, up_cal + "&replace=1", cal_json);
    check_int("  with replace=1: replaced (HTTP status)", r.status, 200);
    r = http_post(port, "/api/data/upload?dir=sounds&name=bad.json",
                  R"({"format": "scm-calibration-1", "outputs": 5, "inputs": []})");
    check_text("a calibration file that does not read: refused (HTTP status, message)",
               std::to_string(r.status) + " " + answer_field(r.body, "message").substr(0, 85),
               "400 Not uploaded: bad.json is a calibration file, but it does not read as a calibration file: ");
    check_int("  nothing left of it (files)",
              path_exists(path_join(cal_dir, "bad.json")) + path_exists(path_join(cal_dir, "bad.json.part")), 0);
    const std::string long_name(61, 'a');
    r = http_post(port, "/api/data/upload?name=" + long_name + ".json", cal_json);
    check_text("a calibration file under a name of 61 characters: refused (HTTP status, message)",
               std::to_string(r.status) + " " + answer_field(r.body, "message"),
               "400 Not uploaded: " + long_name + ".json is a calibration file, but a calibration's name is letters, "
               "digits, spaces, dots, dashes and underscores, up to 60 characters, not beginning or ending with a space "
               "or a dot.");
    const std::string set_json = R"({"format": "soundcard-impedance-calibration", "version": 1, "name": "fix 1", )"
                                 R"("comment": "10 ohm", "saved_at": 1766000000, "cfg": {}, "steps": {"thru": )"
                                 R"({"f": [100, 1000], "re": [1, 1], "im": [0, 0]}, "open": null, "short": null, )"
                                 R"("load": null}})";
    r = http_post(port, "/api/data/upload?dir=sounds&name=" + url_encode("fix 1.json"), set_json);
    check_text("a fixture calibration set: into impedance_sets, whatever the folder (HTTP status, file)",
               std::to_string(r.status) + " " + answer_field(r.body, "file"), "200 impedance_sets/fix 1.json");
    r = http_post(port, "/api/data/upload?name=fix2.json",
                  R"({"format": "soundcard-impedance-calibration", "version": 2, "steps": {}})");
    check_text("a set of a later version: refused (HTTP status, message)",
               std::to_string(r.status) + " " + answer_field(r.body, "message"),
               "400 Not uploaded: fix2.json is a fixture calibration set, but it is a fixture calibration set of a later "
               "version of the program.");
    check_int("  nothing left of it (files)", path_exists(path_join(set_dir, "fix2.json")), 0);
    r = http_post(port, "/api/data/upload?name=x2.json", R"({"format": "something else"})");
    check_text("a JSON file of another format: refused (HTTP status, message)",
               std::to_string(r.status) + " " + answer_field(r.body, "message"),
               "400 Not uploaded: x2.json is not a preset, a calibration file or a fixture calibration set (its format "
               "is none of soundcard-preset, scm-calibration-1 and soundcard-impedance-calibration); the data folder "
               "takes WAV, RF64, CSV and text files besides.");
    // the list: the calibration in force named by current.txt, a file of another format left out
    std::string err;
    write_text(path_join(cal_dir, "current.txt"), "bench A\n", &err);
    write_text(path_join(cal_dir, "other.json"), R"({"format": "something else"})", &err);
    const Reply list = http(port, "GET", "/api/calibrations");
    check_int("GET /api/calibrations: HTTP status", list.status, 200);
    yyjson_doc* ld = yyjson_read(list.body.data(), list.body.size(), 0);
    yyjson_val* root = ld ? yyjson_doc_get_root(ld) : nullptr;
    yyjson_val* cals = root ? get(root, "calibrations") : nullptr;
    yyjson_val* sets = root ? get(root, "fixture_sets") : nullptr;
    check_int("  calibrations: one, the file of another format left out", cals ? yyjson_arr_size(cals) : -1, 1);
    yyjson_val* c0 = cals ? yyjson_arr_get(cals, 0) : nullptr;
    check_text("  its file, name, note, created and instruments",
               c0 ? str(get(c0, "file")) + " | " + str(get(c0, "name")) + " | " + str(get(c0, "note")) + " | " +
                        str(get(c0, "created")) + " | " + str(get(c0, "instruments"))
                  : "(none)",
               "bench A.json | bench A | E2x2 line | 2026-12-10 09:00:00 | DMM");
    check_int("  its size, the file's", c0 ? static_cast<int>(num(get(c0, "bytes"))) : -1,
              static_cast<int>(cal_json.size()));
    check_int("  in force, as current.txt names it (1 = yes)", c0 && yyjson_get_bool(get(c0, "in_force")) ? 1 : 0, 1);
    check_int("  a modification time (1 = after 2020)", c0 && num(get(c0, "mtime")) > 1.58e9 ? 1 : 0, 1);
    check_int("fixture_sets: one", sets ? yyjson_arr_size(sets) : -1, 1);
    yyjson_val* s0 = sets ? yyjson_arr_get(sets, 0) : nullptr;
    std::string steps;
    if (s0) {
        size_t i, n;
        yyjson_val* it;
        yyjson_arr_foreach(get(s0, "steps"), i, n, it) { steps += (steps.empty() ? "" : " ") + str(it); }
    }
    check_text("  its file, name, comment, saved_at and steps",
               s0 ? str(get(s0, "file")) + " | " + str(get(s0, "name")) + " | " + str(get(s0, "comment")) + " | " +
                        std::to_string(static_cast<long long>(num(get(s0, "saved_at")))) + " | " + steps
                  : "(none)",
               "fix 1.json | fix 1 | 10 ohm | 1766000000 | thru");
    check_int("  its size, the file's", s0 ? static_cast<int>(num(get(s0, "bytes"))) : -1,
              static_cast<int>(set_json.size()));
    if (ld) yyjson_doc_free(ld);
    write_text(path_join(cal_dir, "current.txt"), "old\n", &err);
    const Reply again = http(port, "GET", "/api/calibrations");
    check_int("  another file in force: bench A no longer is (1 = not)",
              again.body.find("\"in_force\":false") != std::string::npos ? 1 : 0, 1);
    const Reply got = http(port, "GET", "/calibration/file/" + url_encode("bench A") + ".json");
    check_text("the calibration downloads through its page's route (HTTP status, content)",
               std::to_string(got.status) + " " + got.body, "200 " + cal_json);
}

'''

ANCHOR = "static void check_data_files(int port, const std::string& data) {\n"
for old, new in ((OLD, NEW), (ANCHOR, FUNC + ANCHOR)):
    if t.count(old) != 1:
        sys.exit(f"expected one of {old[:60]!r}, found {t.count(old)}")
    t = t.replace(old, new)
if crlf:
    t = t.replace("\n", "\r\n")
open(p, "w", encoding="utf-8", newline="").write(t)
print("files_check.cpp edited")
