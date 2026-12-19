"""One-off edit of gateway/src/files.cpp for plan Section 97: GET /api/calibrations (the calibration files and the
fixture calibration sets for the Files page's two tables), and the upload's .json files placed by their format: a
preset to presets/, a calibration file to calibration/, a fixture calibration set to impedance_sets/, each only when its
own page could read it, and any other JSON refused. A .json body is read whole first (16 MB at most), since its format
names its folder.

Argument: the repository root.
"""
import os
import sys

ROOT = sys.argv[1]
p = os.path.join(ROOT, "gateway", "src", "files.cpp")
t = open(p, encoding="utf-8", newline="").read()
crlf = "\r\n" in t
t = t.replace("\r\n", "\n")


def sub(old, new):
    global t
    if t.count(old) != 1:
        sys.exit(f"expected one of {old[:70]!r}, found {t.count(old)}")
    t = t.replace(old, new)


sub('#include "calexport.h"\n', '#include "calexport.h"\n#include "calibration.h"\n')

# the listing route, before the upload
sub('''// POST /api/data/upload?dir=SUB&name=NAME[&replace=1]: the request's body written as the file NAME (upload_name) in the
// data folder's subfolder SUB ("files" when empty; folders joined by "/"), the folders made as needed. A WAV, RF64, CSV
// or text file goes there; a preset (.json whose format is "soundcard-preset") goes to presets/ whatever SUB says.
// The program's own folders are refused, as is a file that exists unless replace is 1. Written as NAME.part and then
// renamed, so that no half-written file is ever listed or played. The answer: {ok, message, file, bytes, exists}.
''', '''// GET /api/calibrations: the Calibration page's files and the Impedance page's fixture calibration sets, for the Files
// page's two tables (framework_plan.md, Section 97): {calibrations: [...], fixture_sets: [...]}, as cal_files_listing
// and impedance_sets_listing give them. Each downloads from its page's own route (GET /calibration/file/NAME.json, GET
// /impedance/sets/NAME.json).
int calibrations_route(mg_connection* conn, void*) {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    yyjson_mut_val* cals = yyjson_mut_obj_add_arr(d, o, "calibrations");
    yyjson_mut_val* sets = yyjson_mut_obj_add_arr(d, o, "fixture_sets");
    {
        std::lock_guard<std::mutex> lock(G->mu);  // both folders follow the data folder's setting
        cal_files_listing(d, cals);
        impedance_sets_listing(d, sets);
    }
    yyjson_write_err err;
    size_t len = 0;
    char* text = yyjson_mut_val_write_opts(o, YYJSON_WRITE_ALLOW_INF_AND_NAN, nullptr, &len, &err);
    const std::string body = text ? std::string(text, len) : "{}";
    std::free(text);
    yyjson_mut_doc_free(d);
    http_send(conn, 200, "application/json; charset=utf-8", body, "Cache-Control: no-store\\r\\n");
    return 200;
}

// POST /api/data/upload?dir=SUB&name=NAME[&replace=1]: the request's body written as the file NAME (upload_name) in the
// data folder's subfolder SUB ("files" when empty; folders joined by "/"), the folders made as needed. A WAV, RF64, CSV
// or text file goes there. A .json file goes by its format, whatever SUB says (framework_plan.md, Sections 86.18 and
// 97): a preset ("soundcard-preset") to presets/, a calibration file ("scm-calibration-1") to calibration/ when the
// Calibration page could load it, a fixture calibration set ("soundcard-impedance-calibration") to impedance_sets/
// when the Impedance page could; any other JSON is refused. The program's own folders are refused for the other
// kinds, and a file that exists unless replace is 1. Written as NAME.part and then renamed, so that no half-written
// file is ever listed or played; a JSON file is read whole first, as its format names its folder. The answer: {ok,
// message, file, bytes, exists}.
''')

sub('''    const bool preset = ext == ".json";
    if (name.empty() || (!preset && ext != ".wav" && ext != ".rf64" && ext != ".csv" && ext != ".txt")) {
        drain();
        json_reply(conn, 400, false, "Not uploaded: the data folder takes WAV, RF64, CSV and text files, and presets "
                                     "(.json).", "");
        return 400;
    }
''', '''    const bool json = ext == ".json";
    if (name.empty() || (!json && ext != ".wav" && ext != ".rf64" && ext != ".csv" && ext != ".txt")) {
        drain();
        json_reply(conn, 400, false, "Not uploaded: the data folder takes WAV, RF64, CSV and text files, and presets, "
                                     "calibration files and fixture calibration sets (.json).", "");
        return 400;
    }
    if (json) {
        // read whole, then placed by its format; a preset is a few kilobytes, a calibration file or a set some hundreds
        constexpr uint64_t kJsonMax = 16u << 20;
        const std::string too_large = "Not uploaded: the file is too large for a preset, a calibration file or a fixture "
                                      "calibration set (16 MB at most).";
        const int64_t length = request->content_length;
        if (length > static_cast<int64_t>(kJsonMax)) {
            drain();
            json_reply(conn, 400, false, too_large, "");
            return 400;
        }
        std::string text;
        std::vector<char> buf(1 << 16);
        bool over = false;
        for (int got; (got = mg_read(conn, buf.data(), buf.size())) > 0;) {
            if (text.size() + static_cast<size_t>(got) > kJsonMax) {
                over = true;
                break;
            }
            text.append(buf.data(), static_cast<size_t>(got));
        }
        if (over) {
            drain();
            json_reply(conn, 400, false, too_large, "");
            return 400;
        }
        if (length >= 0 && text.size() != static_cast<uint64_t>(length)) {
            json_reply(conn, 400, false, "Not uploaded: the file did not arrive whole.", "");
            return 400;
        }
        std::string fmt;
        {
            // NaN and Infinity as a calibration file may hold them; a preset as the gear's loader reads it
            yyjson_doc* doc = yyjson_read(text.data(), text.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
            if (doc == nullptr) doc = preset_parse(text);
            yyjson_val* root = doc ? yyjson_doc_get_root(doc) : nullptr;
            yyjson_val* f = root && yyjson_is_obj(root) ? yyjson_obj_get(root, "format") : nullptr;
            if (f && yyjson_is_str(f)) fmt = yyjson_get_str(f);
            if (doc) yyjson_doc_free(doc);
        }
        const std::string stem = name.substr(0, name.size() - 5);
        std::string dir, why;
        bool fits = true;
        if (fmt == "soundcard-preset") {
            dir = "presets";
        } else if (fmt == "scm-calibration-1") {
            dir = "calibration";
            std::lock_guard<std::mutex> lock(G->mu);
            fits = cal_upload_check(stem, text, &why);
            if (!fits) why = name + " is a calibration file, but " + why + ".";
        } else if (fmt == "soundcard-impedance-calibration") {
            dir = "impedance_sets";
            std::lock_guard<std::mutex> lock(G->mu);
            fits = impedance_upload_check(stem, text, &why);
            if (!fits) why = name + " is a fixture calibration set, but " + why + ".";
        } else {
            fits = false;
            why = name + " is not a preset, a calibration file or a fixture calibration set (its format is none of "
                         "soundcard-preset, scm-calibration-1 and soundcard-impedance-calibration); the data folder "
                         "takes WAV, RF64, CSV and text files besides.";
        }
        if (!fits) {
            json_reply(conn, 400, false, "Not uploaded: " + why, "");
            return 400;
        }
        const std::string rel = dir + "/" + name;
        const std::string base = folder_locked();
        std::string err;
        if (!make_dirs(path_join(base, dir), &err)) {
            json_reply(conn, 500, false, "Not uploaded: " + err, rel);
            return 500;
        }
        const std::string path = rec_data_file(base, rel);
        if (path.empty()) {
            json_reply(conn, 400, false, "Not uploaded: " + rel + " is not a name inside the data folder.", rel);
            return 400;
        }
        if (path_exists(path) && http_query(conn, "replace") != "1") {
            json_reply(conn, 409, false, rel + " exists in the data folder; upload again to replace it.", rel, -1, true);
            return 409;
        }
        const std::string part = path + ".part";
        std::error_code ec;
        if (!write_text(part, text, &err)) {
            path_unlink(part);
            json_reply(conn, 500, false, "Not uploaded: the file could not be written in the data folder.", rel);
            return 500;
        }
        std::filesystem::rename(fs_path(part), fs_path(path), ec);
        if (ec) {
            path_unlink(part);
            json_reply(conn, 500, false, "Not uploaded: " + py_oserror(ec.value(), path), rel);
            return 500;
        }
        {
            // the Calibration page's list follows its folder at the next state; the Impedance page's is read again
            std::lock_guard<std::mutex> lock(G->mu);
            if (dir == "impedance_sets") impedance_sets_changed();
            G->state_dirty = true;
        }
        gw_log("uploaded to the data folder: %s (%llu bytes)", rel.c_str(), static_cast<unsigned long long>(text.size()));
        char mb[32];
        std::snprintf(mb, sizeof(mb), "%.1f MB", static_cast<double>(text.size()) / 1e6);
        json_reply(conn, 200, true, "Uploaded " + rel + " (" + mb + ").", rel, static_cast<int64_t>(text.size()));
        return 200;
    }
''')

# the rest of the upload: no preset left there
sub('''    if (sub.empty()) sub = "files";
    if (!preset) {
        size_t start = 0;''', '''    if (sub.empty()) sub = "files";
    {
        size_t start = 0;''')
sub('''    const std::string rel = preset ? "presets/" + name : sub + "/" + name;
    const std::string base = folder_locked();
    std::string err;
    if (!make_dirs(path_join(base, preset ? std::string("presets") : sub), &err)) {''',
    '''    const std::string rel = sub + "/" + name;
    const std::string base = folder_locked();
    std::string err;
    if (!make_dirs(path_join(base, sub), &err)) {''')
sub('''    constexpr uint64_t kPresetMax = 4u << 20;  // a preset is a few kilobytes; more is not one
    std::vector<char> buf(1 << 16);
    uint64_t total = 0;
    bool ok = true;
    for (int got; (got = mg_read(conn, buf.data(), buf.size())) > 0;) {
        total += static_cast<uint64_t>(got);
        if ((preset && total > kPresetMax) || std::fwrite(buf.data(), 1, static_cast<size_t>(got), f) != static_cast<size_t>(got)) {
            ok = false;
            break;
        }
    }
    ok = std::fclose(f) == 0 && ok;
    if (!ok || (length >= 0 && total != static_cast<uint64_t>(length))) {
        path_unlink(part);
        drain();
        json_reply(conn, 400, false, preset && total > kPresetMax ? "Not uploaded: the file is too large for a preset."
                                                                  : "Not uploaded: the file did not arrive whole.", rel);
        return 400;
    }
    if (preset) {  // only a preset goes to presets/
        std::string text;
        yyjson_doc* doc = read_file(part, &text) ? preset_parse(text) : nullptr;
        yyjson_val* root = doc ? yyjson_doc_get_root(doc) : nullptr;
        yyjson_val* fmt = root && yyjson_is_obj(root) ? yyjson_obj_get(root, "format") : nullptr;
        const bool is_preset = fmt && yyjson_is_str(fmt) && std::strcmp(yyjson_get_str(fmt), "soundcard-preset") == 0;
        if (doc) yyjson_doc_free(doc);
        if (!is_preset) {
            path_unlink(part);
            json_reply(conn, 400, false, "Not uploaded: " + name + " is not a preset (its format is not "
                                         "soundcard-preset); the data folder takes WAV, RF64, CSV and text files besides.",
                       rel);
            return 400;
        }
    }
''', '''    std::vector<char> buf(1 << 16);
    uint64_t total = 0;
    bool ok = true;
    for (int got; (got = mg_read(conn, buf.data(), buf.size())) > 0;) {
        total += static_cast<uint64_t>(got);
        if (std::fwrite(buf.data(), 1, static_cast<size_t>(got), f) != static_cast<size_t>(got)) {
            ok = false;
            break;
        }
    }
    ok = std::fclose(f) == 0 && ok;
    if (!ok || (length >= 0 && total != static_cast<uint64_t>(length))) {
        path_unlink(part);
        drain();
        json_reply(conn, 400, false, "Not uploaded: the file did not arrive whole.", rel);
        return 400;
    }
''')

sub('''    server_route("/api/data/upload$", data_upload_route);
''', '''    server_route("/api/data/upload$", data_upload_route);
    // the calibration files and the fixture calibration sets (framework_plan.md, Section 97)
    server_route("/api/calibrations$", calibrations_route);
''')

if crlf:
    t = t.replace("\n", "\r\n")
open(p, "w", encoding="utf-8", newline="").write(t)
print("files.cpp edited")
