// The recording portion of the Files page (interfaces.md, Sections 8.2 and 15.5).
#include "record_web.h"

#include <algorithm>
#include <chrono>
#include <cstring>
#include <map>
#include <set>

#include "civetweb.h"
#include "gw.h"
#include "modules.h"
#include "record_files.h"
#include "record_zip.h"

namespace {
namespace fs = std::filesystem;

struct File {
    fs::path path;
    std::string file, stream, ext;
    uint64_t size;
    fs::file_time_type modified;
};

using Folder = std::map<std::string, std::vector<File>>;
// The data folder's reply (files.folder_message): a deletion's, of a recording or of a saved snapshot, tagged with the
// page that asked (reply.h); g_error gives its level.
GwReply g_folder_message;
bool g_error = false;
std::set<std::string> g_pending_deletes;
RecordWebSnapshots g_snapshots = nullptr;

std::string text(yyjson_val* v, const char* key) {
    const char* s = yyjson_get_str(yyjson_obj_get(v, key));
    return s ? s : "";
}

Folder scan(const std::string& folder) {
    Folder out;
    std::error_code ec;
    for (fs::directory_iterator it(fs_path(folder), ec), end; !ec && it != end; it.increment(ec)) {
        std::string file = fs_text(it->path().filename()), name, stream, ext;
        if (!rec_file_parts(file, &name, &stream, &ext)) continue;
        std::error_code error;
        if (it->is_symlink(error) || !it->is_regular_file(error) || error) continue;
        const auto bytes = it->file_size(error);
        if (error) continue;
        const auto modified = it->last_write_time(error);
        if (!error) out[name].push_back({it->path(), std::move(file), std::move(stream), std::move(ext), bytes, modified});
    }
    for (auto& [name, files] : out)
        std::sort(files.begin(), files.end(), [](const File& a, const File& b) { return a.file < b.file; });
    return out;
}

std::set<std::string> running_names(const std::string& folder) {
    std::set<std::string> out;
    std::error_code ec;
    for (fs::directory_iterator it(fs_path(recorder_registry()), ec), end; !ec && it != end; it.increment(ec)) {
        if (it->path().extension() != ".json") continue;
        const auto doc = rec_read_json(fs_text(it->path()));
        auto* status = yyjson_doc_get_root(doc.get());
        const uint64_t pid = yyjson_get_uint(yyjson_obj_get(status, "pid"));
        const auto dir = text(status, "dir");
        const auto name = text(status, "name");
        if (!dir.empty() && rec_valid_name(name) && pid > 0 && pid <= UINT32_MAX &&
            fs::equivalent(fs_path(dir), fs_path(folder), ec) && process_alive(static_cast<int64_t>(pid)))
            out.insert(name);
        ec.clear();
    }
    return out;
}

void export_info(yyjson_mut_doc* d, yyjson_mut_val* stream, const File& sidecar, yyjson_val* side,
                 const std::vector<File>& files) {
    const auto raw = text(yyjson_obj_get(side, "files"), "samples");
    const auto stem = path_stem(raw);
    const File* samples = nullptr;
    const File* wav = nullptr;
    const File* h5 = nullptr;
    for (const auto& f : files) {
        if (f.file == raw) samples = &f;
        if (f.file == stem + ".wav" && f.modified >= sidecar.modified) wav = &f;
        if (f.file == stem + ".h5" && f.modified >= sidecar.modified) h5 = &f;
    }
    const bool ready = wav && samples && wav->size >= samples->size + 58;
    jset_bool(d, stream, "wav", ready);
    jset_bool(d, stream, "h5", h5 != nullptr);
    // the fraction written while the export runs: the WAV's length over the samples', at most 1 (datafiles.listing)
    if (wav && samples && samples->size)
        jset_num(d, stream, "wav_done", std::min(static_cast<double>(wav->size) / static_cast<double>(samples->size), 1.0));
    else jset_null(d, stream, "wav_done");
}

int listing(mg_connection* conn, void*) {
    if (std::strcmp(mg_get_request_info(conn)->request_method, "GET") != 0) {
        http_not_found(conn);
        return 404;
    }
    gw_lock();
    const auto folder = record_folder();
    gw_unlock();
    const auto running = running_names(folder);
    const auto data = scan(folder);
    std::vector<std::pair<fs::file_time_type, std::string>> order;
    for (const auto& [name, files] : data) {
        const auto newest = std::max_element(files.begin(), files.end(),
            [](const File& a, const File& b) { return a.modified < b.modified; });
        order.emplace_back(newest->modified, name);
    }
    std::sort(order.rbegin(), order.rend());
    auto* d = yyjson_mut_doc_new(nullptr);
    auto* root = yyjson_mut_obj(d);
    jset_str(d, root, "dir", folder);
    jset_bool(d, root, "hdf5", rec_hdf5_available());
    auto* rows = yyjson_mut_obj_add_arr(d, root, "recordings");
    auto* snapshots = yyjson_mut_obj_add_arr(d, root, "snapshots");
    if (g_snapshots != nullptr) g_snapshots(d, snapshots, folder);
    for (const auto& [time, name] : order) {
        const auto& files = data.at(name);
        auto* row = yyjson_mut_arr_add_obj(d, rows);
        jset_str(d, row, "name", name);
        const auto modified = std::chrono::clock_cast<std::chrono::system_clock>(time);
        jset_num(d, row, "mtime", std::chrono::duration<double>(modified.time_since_epoch()).count());
        jset_bool(d, row, "running", running.contains(name));
        auto* listed = yyjson_mut_obj_add_arr(d, row, "files");
        auto* streams = yyjson_mut_obj_add_arr(d, row, "streams");
        uint64_t bytes = 0;
        for (const auto& f : files) {
            auto* item = yyjson_mut_arr_add_obj(d, listed);
            jset_str(d, item, "file", f.file);
            yyjson_mut_obj_add_uint(d, item, "bytes", f.size);
            bytes += f.size;
        }
        for (const char* direction : {"input", "output", "filtered"}) {
            for (const auto& f : files) {
                if (f.stream != direction || f.ext != ".json") continue;
                const auto doc = rec_read_json(fs_text(f.path));
                auto* side = yyjson_doc_get_root(doc.get());
                // The CLI only publishes one sidecar per selected stream.
                auto* item = yyjson_mut_arr_add_obj(d, streams);
                jset_str(d, item, "sidecar", f.file);
                jset_str(d, item, "stream", direction);
                jset_str(d, item, "device", text(yyjson_obj_get(side, "stream"), "device"));
                jset_str(d, item, "started_utc", text(side, "started_utc"));
                for (const char* key : {"phase", "channels", "frames", "frames_missed", "ended"})
                    jset_val(d, item, key, jcopy_imm(d, yyjson_obj_get(side, key)));
                const double rate = yyjson_get_num(yyjson_obj_get(side, "sample_rate"));
                jset_num(d, item, "sample_rate", rate);
                auto* frames = yyjson_obj_get(side, "frames");
                if (yyjson_is_num(frames) && rate > 0) jset_num(d, item, "seconds", yyjson_get_num(frames) / rate);
                else jset_null(d, item, "seconds");
                export_info(d, item, f, side, files);
            }
        }
        yyjson_mut_obj_add_uint(d, row, "bytes", bytes);
    }
    const auto body = json_text(d, root);
    yyjson_mut_doc_free(d);
    http_send(conn, 200, "application/json", body, "Cache-Control: no-store\r\n");
    return 200;
}

bool current_export(const std::string& out, const std::string& sidecar) {
    std::error_code ec;
    const auto a = fs::last_write_time(fs_path(out), ec);
    if (ec) return false;
    const auto b = fs::last_write_time(fs_path(sidecar), ec);
    return !ec && a >= b;
}

void download(mg_connection* conn, const std::string& path, const char* mime) {
    const std::string headers = "Content-Disposition: attachment; filename=\"" + path_name(path) +
                                "\"\r\nCache-Control: no-store\r\n";
    mg_send_mime_file2(conn, path.c_str(), mime, headers.c_str());
}

int download_route(mg_connection* conn, void*) {
    const auto* request = mg_get_request_info(conn);
    const std::string uri = request->local_uri ? request->local_uri : "";
    const auto first = uri.rfind('/');
    const std::string file = first != uri.npos ? uri.substr(first + 1) : "";
    const auto prefix = first != uri.npos ? uri.substr(0, first + 1) : "";
    std::string name, stream, ext;
    bool zip = prefix == "/api/zip/recording/";
    if ((std::strcmp(request->request_method, "GET") && std::strcmp(request->request_method, "HEAD")) ||
        (zip ? !rec_valid_name(file) : !rec_file_parts(file, &name, &stream, &ext))) {
        http_not_found(conn);
        return 404;
    }
    gw_lock();
    const auto folder = record_folder();
    gw_unlock();
    if (zip) {
        const auto data = scan(folder);
        const auto group = data.find(file);
        if (group == data.end()) {
            http_not_found(conn);
            return 404;
        }
        std::vector<RecordingZipFile> entries;
        for (const auto& f : group->second) entries.push_back({f.path, f.file, f.size});
        if (std::strcmp(request->request_method, "HEAD") == 0) http_send(conn, 200, "application/zip", "");
        else recording_zip(conn, file, entries);
        return 200;
    }
    const auto source = rec_local_file(folder, file);
    if (source.empty() || !path_is_file(source)) {
        http_not_found(conn);
        return 404;
    }
    if (prefix == "/api/download/") {
        download(conn, source, "application/octet-stream");
        return 200;
    }
    const bool h5 = prefix == "/api/h5/";
    if (ext != ".json" || (prefix != "/api/wav/" && !h5)) {
        http_not_found(conn);
        return 404;
    }
    if (h5 && !rec_hdf5_available()) {
        http_send(conn, 501, "text/plain", "HDF5 support is unavailable in this build.");
        return 501;
    }
    const auto doc = rec_read_json(source);
    auto* side = yyjson_doc_get_root(doc.get());
    if (text(side, "phase") != "ended") {
        http_send(conn, 409, "text/plain", "the recording has not ended");
        return 409;
    }
    const auto raw = text(yyjson_obj_get(side, "files"), "samples");
    if (raw != name + "_" + stream + ".f32") {
        http_send(conn, 400, "text/plain", "the recording sidecar does not name the expected samples");
        return 400;
    }
    const auto out = rec_local_file(folder, path_with_suffix(raw, h5 ? ".h5" : ".wav"));
    if (out.empty()) {
        http_not_found(conn);
        return 404;
    }
    if (!current_export(out, source)) {
        RecExport e;
        const bool ok = h5 ? rec_export_hdf5(source, out, &e) : rec_export(source, out, "auto", &e);
        if (!ok) {
            http_send(conn, 500, "text/plain", e.error);
            return 500;
        }
    }
    download(conn, out, h5 ? "application/x-hdf5" : "audio/wav");
    return 200;
}

}  // namespace

void record_web_init() {
    server_route("/api/files$", listing);
    for (const char* path : {"/api/wav/", "/api/h5/", "/api/download/", "/api/zip/recording/"})
        server_route(path, download_route);
}

bool record_web_delete(const Msg* m) {
    if (!mstr_is(m, "action", "delete_recording")) return false;
    const auto folder = record_folder(), name = mstr(m, "name", "");
    const auto id = path_join(folder, name);
    if (!rec_valid_name(name) || record_busy(folder, name) || !g_pending_deletes.insert(id).second) {
        record_web_folder_say("Choose a finished recording that is available to delete.", true);
        return true;
    }
    gw_spawn([folder, name, id] {
        gw_unlock();
        std::string error;
        size_t count = 0;
        if (running_names(folder).contains(name)) error = name + " is still recording; stop it first.";
        else {
            const auto files = scan(folder);
            const auto group = files.find(name);
            if (group == files.end()) error = "No recording " + name + " in the data folder.";
            else {
                for (const auto& f : group->second) {
                    std::error_code ec;
                    if (fs::remove(f.path, ec)) ++count;
                    if (ec) {
                        error = "Deleted " + std::to_string(count) + " files before " + f.file + " failed: " + ec.message();
                        break;
                    }
                }
            }
        }
        gw_lock();
        g_pending_deletes.erase(id);
        // the task keeps the origin of the request that spawned it (gw_spawn), so the reply answers that page
        record_web_folder_say(error.empty() ? "Deleted recording " + name + " (" + std::to_string(count) + " files)."
                                            : error,
                              !error.empty());
    });
    return true;
}

void record_web_set_snapshots_hook(RecordWebSnapshots fill) { g_snapshots = fill; }

void record_web_folder_say(const std::string& text, bool error) {
    g_folder_message = text;
    g_error = error;
    G->state_dirty = true;
}

void record_web_state(yyjson_mut_doc* d, yyjson_mut_val* files) {
    if (g_folder_message.empty()) return;
    jset_reply(d, files, "folder_message", g_folder_message, "files.folder_message");
    jset_str(d, files, "folder_level", g_error ? "error" : "ok");
}
