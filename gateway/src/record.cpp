// Recorder process supervision and the Record panel's state (interfaces.md, Section 15.5).
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <map>
#include <optional>
#include <set>

#include "gw.h"
#include "modules.h"
#include "record_files.h"
#include "record_web.h"

#ifdef _WIN32
#include <windows.h>
#else
#include <fcntl.h>
#include <signal.h>
#include <spawn.h>
#include <sys/vfs.h>
#include <unistd.h>
extern char** environ;
#endif

namespace {
namespace fs = std::filesystem;
using Json = RecordJson;

constexpr double kGB = 1e9;
constexpr std::array kStreams = {"input", "output", "filtered"};
constexpr std::array kChoices = {"input", "output", "input,output", "filtered", "filtered,output", "input,filtered"};

struct Settings {
    std::string streams = "input", dir, format = "none";
    double pre = 0;
    std::optional<double> seconds, limit;
};

struct StreamFormat {
    uint32_t rate = 0, channels = 0;
    uint64_t bytes_per_s() const { return uint64_t{rate} * channels * sizeof(float) + 32 * 100; }
};

struct Estimate {
    std::array<StreamFormat, kStreams.size()> streams{};
    std::optional<double> bytes_per_s, seconds, limit_seconds;
};

// The largest file the recording folder's file system holds (interfaces.md, Section 15.5), 0 when none is known, and
// the file system's name where it is known.
struct FileLimit {
    uint64_t max_bytes = 0;
    std::string fs;
};

struct Job {
    std::string name, folder, format;
    int page;  // the page whose request started the recording: its exports' replies answer that page (reply.h)
};

Settings g_settings;
std::map<uint32_t, Job> g_exports;
std::set<std::string> g_starting;
std::map<std::string, std::string> g_exporting;  // the sidecars being exported (their paths), with "wav" or "h5"
Json g_running{nullptr, yyjson_doc_free}, g_finished{nullptr, yyjson_doc_free};
// The replies, each tagged with the page whose request it answers (reply.h; interfaces.md, Section 8.3).
GwReply g_message;
std::string g_level = "ok", g_listed_folder;
GwReply g_export_message;
std::string g_export_level = "ok";
std::optional<uint64_t> g_free_bytes;
FileLimit g_file_limit;  // of the listed folder, with g_free_bytes
double g_next_scan = 0;
bool g_scanning = false;

std::string trim(const std::string& s) {
    const auto first = s.find_first_not_of(" \t\r\n");
    return first == s.npos ? "" : s.substr(first, s.find_last_not_of(" \t\r\n") - first + 1);
}

// The folder a Record panel's field names (ui_audit.md, FIL-17): empty for the default folder, "~" or "~/..." (also
// "~\..." on Windows) in the home folder; false for a path that is not absolute after that, which the gateway refuses.
bool record_folder_from(const std::string& field, std::string* out) {
    std::string folder = trim(field);
    if (folder.empty()) folder = recorder_default_dir();
    else if (folder == "~") folder = home_dir();
    else if (folder.starts_with("~/") || folder.starts_with("~\\")) {
        const auto rest = folder.find_first_not_of("/\\", 2);
        folder = rest == folder.npos ? home_dir() : path_join(home_dir(), folder.substr(rest));
    }
    if (!fs_path(folder).is_absolute()) return false;
    *out = folder;
    return true;
}

// How far back a start in the past reaches (interfaces.md, Section 15.5; recorder_main.cpp): the ring's slack less the
// tenth of a second the recorder keeps, (C - K)/f_s - 0.1 s, from the stream the gateway has open (the input, or the
// filtered input); none without one (ui_audit.md, FIL-21).
std::optional<double> pre_reach() {
    const StreamMap* s = G->stream;
    if (s == nullptr || s->v.hdr == nullptr || s->rate == 0) return std::nullopt;
    const double slack = static_cast<double>(s->v.hdr->capacity_frames) -
                         static_cast<double>(s->v.hdr->largest_write_frames) - static_cast<double>(s->rate / 10);
    return std::max(slack, 0.0) / static_cast<double>(s->rate);
}

void say(const std::string& text, bool error = false) {
    g_message = text;
    g_level = error ? "error" : "ok";
    g_next_scan = 0;
    G->state_dirty = true;
}

// The exports answer on a line of their own (record.export_message), apart from the start and stop replies, because
// several run at once. An export that starts while none runs begins a new set and clears the last set's line; within
// a set an error stays, a later error is added to it, and another export's start or success does not replace it.
void export_clear() {
    g_export_message.clear();
    g_export_level = "ok";
    G->state_dirty = true;
}

void export_say(const std::string& text, bool error = false) {
    if (g_export_level == "error" && !error) return;
    const bool add = g_export_level == "error" && !g_export_message.empty();
    g_export_message = add ? g_export_message.text + " " + text : text;
    g_export_level = error ? "error" : "ok";
    g_next_scan = 0;
    G->state_dirty = true;
}

// A sidecar's recording and stream ("rec-x_input" for "rec-x_input.json"), and the format an export writes.
std::string export_label(const std::string& file) {
    return file.ends_with(".json") ? file.substr(0, file.size() - 5) : file;
}

const char* export_kind(const std::string& fmt) { return fmt == "h5" ? "HDF5" : fmt == "rf64" ? "RF64" : "WAV"; }

std::string str(yyjson_val* v, const char* key) {
    const char* s = yyjson_get_str(yyjson_obj_get(v, key));
    return s ? s : "";
}

void number(yyjson_mut_doc* d, yyjson_mut_val* obj, const char* key, std::optional<double> v) {
    jset_num_or_null(d, obj, key, v.value_or(NAN));
}

void duration(yyjson_mut_doc* d, yyjson_mut_val* obj, yyjson_val* frames, double rate) {
    number(d, obj, "seconds", yyjson_is_num(frames) && rate > 0
        ? std::optional(yyjson_get_num(frames) / rate) : std::nullopt);
}

std::vector<fs::path> json_paths(const std::string& folder) {
    std::vector<fs::path> out;
    std::error_code ec;
    for (fs::directory_iterator it(fs_path(folder), ec), end; !ec && it != end; it.increment(ec)) {
        std::error_code file_error;
        if (it->path().extension() == ".json" && it->is_regular_file(file_error)) out.push_back(it->path());
    }
    return out;
}

Json running() {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* rows = yyjson_mut_arr(d);
    auto paths = json_paths(recorder_registry());
    std::sort(paths.begin(), paths.end());
    for (const auto& p : paths) {
        const auto doc = rec_read_json(fs_text(p));
        yyjson_val* src = yyjson_doc_get_root(doc.get());
        const uint64_t pid = yyjson_get_uint(yyjson_obj_get(src, "pid"));
        if (pid == 0 || pid > UINT32_MAX) continue;
        yyjson_mut_val* row = yyjson_mut_arr_add_obj(d, rows);
        const std::string folder = str(src, "dir");
        jset_int(d, row, "pid", static_cast<int64_t>(pid));
        jset_str(d, row, "name", str(src, "name"));
        jset_str(d, row, "dir", folder);
        jset_bool(d, row, "alive", process_alive(static_cast<int64_t>(pid)));
        yyjson_mut_val* streams = yyjson_mut_obj_add_arr(d, row, "streams");
        size_t i, n;
        yyjson_val* s;
        yyjson_arr_foreach(yyjson_obj_get(src, "streams"), i, n, s) {
            if (!yyjson_is_obj(s)) continue;
            const auto side_path = rec_local_file(folder, str(s, "file") + ".json");
            const auto info = side_path.empty() ? Json(nullptr, yyjson_doc_free) : rec_read_json(side_path);
            yyjson_val* side = yyjson_doc_get_root(info.get());
            auto* item = jcopy_imm(d, s);
            duration(d, item, yyjson_obj_get(s, "frames"), yyjson_get_num(yyjson_obj_get(side, "sample_rate")));
            yyjson_mut_arr_append(streams, item);
        }
    }
    auto* out = yyjson_mut_val_imut_copy(rows, nullptr);
    yyjson_mut_doc_free(d);
    return Json(out, yyjson_doc_free);
}

Json finished(const std::string& folder) {
    std::vector<std::pair<fs::file_time_type, fs::path>> paths;
    for (const auto& p : json_paths(folder)) {
        if (fs_text(p.filename()).ends_with(".status.json")) continue;
        std::error_code ec;
        const auto time = fs::last_write_time(p, ec);
        if (!ec) paths.emplace_back(time, p);
    }
    std::sort(paths.rbegin(), paths.rend());
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* rows = yyjson_mut_arr(d);
    for (const auto& [time, p] : paths) {
        (void)time;
        const auto doc = rec_read_json(fs_text(p));
        auto* side = yyjson_doc_get_root(doc.get());
        const std::string raw = str(yyjson_obj_get(side, "files"), "samples");
        if (str(side, "phase") != "ended" || path_name(raw) != raw || raw.empty()) continue;
        auto* row = yyjson_mut_arr_add_obj(d, rows);
        const auto name = fs_text(p.stem());
        const auto wav = path_with_suffix(raw, ".wav"), h5 = path_with_suffix(raw, ".h5");
        const auto* stream_key = raw.ends_with("_filtered.f32") ? "filtered" : "direction";
        auto* stream = yyjson_obj_get(side, "stream");
        jset_str(d, row, "file", fs_text(p.filename()));
        jset_str(d, row, "name", name.substr(0, name.rfind('_')));
        jset_str(d, row, "stream", std::strcmp(stream_key, "filtered") == 0 ? "filtered" : str(stream, stream_key));
        jset_str(d, row, "device", str(stream, "device"));
        jset_str(d, row, "started_utc", str(side, "started_utc"));
        for (const char* key : {"sample_rate", "channels", "frames", "frames_missed", "ended", "error"})
            jset_val(d, row, key, jcopy_imm(d, yyjson_obj_get(side, key)));
        duration(d, row, yyjson_obj_get(side, "frames"), yyjson_get_num(yyjson_obj_get(side, "sample_rate")));
        if (path_is_file(path_join(folder, wav))) jset_str(d, row, "exported", wav);
        else jset_null(d, row, "exported");
        if (path_is_file(path_join(folder, h5))) jset_str(d, row, "exported_h5", h5);
        else jset_null(d, row, "exported_h5");
        if (yyjson_mut_arr_size(rows) == 12) break;
    }
    auto* out = yyjson_mut_val_imut_copy(rows, nullptr);
    yyjson_mut_doc_free(d);
    return Json(out, yyjson_doc_free);
}

std::optional<uint64_t> free_space(const std::string& folder) {
    std::error_code ec;
    auto p = fs::absolute(fs_path(folder), ec);
    while (!ec && !p.empty()) {
        if (fs::exists(p, ec)) {
            const auto space = fs::space(p, ec);
            if (!ec) return space.available;
        }
        if (p == p.parent_path()) break;
        p = p.parent_path();
    }
    return std::nullopt;
}

// The file-size limit of the folder's file system, from the folder or its nearest parent that exists: FAT, FAT12, FAT16
// and FAT32 hold a file of at most 2^32 - 1 bytes. On Windows the volume's file system name decides; Windows also
// reports Google Drive's virtual drive as FAT32, which counts as FAT32 (the user's choice). On Linux pathconf's
// _PC_FILESIZEBITS gives the bits of a file's size (32 on vfat, 64 on ext4, btrfs, ZFS, exFAT and NTFS).
FileLimit file_limit(const std::string& folder) {
    FileLimit out;
    std::error_code ec;
    auto p = fs::absolute(fs_path(folder), ec);
    while (!ec && !p.empty() && !fs::exists(p, ec)) {
        if (p == p.parent_path()) return out;
        p = p.parent_path();
    }
    if (ec || p.empty()) return out;
#ifdef _WIN32
    wchar_t root[MAX_PATH + 1] = {}, name[MAX_PATH + 1] = {};
    if (!GetVolumePathNameW(p.c_str(), root, MAX_PATH + 1)) return out;
    if (!GetVolumeInformationW(root, nullptr, 0, nullptr, nullptr, nullptr, name, MAX_PATH + 1)) return out;
    const std::wstring fsname(name);
    out.fs = fs_text(fs::path(fsname));
    if (fsname == L"FAT" || fsname == L"FAT12" || fsname == L"FAT16" || fsname == L"FAT32") out.max_bytes = 0xFFFFFFFFull;
#else
    const long bits = pathconf(p.c_str(), _PC_FILESIZEBITS);
    if (bits > 0 && bits < 64) out.max_bytes = (uint64_t{1} << bits) - 1;
    struct statfs st;
    if (statfs(p.c_str(), &st) == 0) {
        if (st.f_type == 0x4d44) out.fs = "FAT";  // MSDOS_SUPER_MAGIC: vfat, msdos
        else if (st.f_type == 0x2011BAB0) out.fs = "exFAT";
    }
#endif
    return out;
}

// A duration as the Record panel writes one: hours with a decimal, else minutes, else seconds.
std::string duration_text(double s) {
    char text[32];
    if (s >= 3600) std::snprintf(text, sizeof(text), "%.1f h", s / 3600);
    else if (s >= 60) std::snprintf(text, sizeof(text), "%.0f min", s / 60);
    else std::snprintf(text, sizeof(text), "%.0f s", s);
    return text;
}

// The largest sample file the WAV export still writes as WAV: its RIFF size must stay below 2^32 (record_files.cpp).
uint64_t wav_max_data_bytes() { return 0xFFFFFFFFull - rec_wav_riff_bytes(0); }

Estimate estimate(const Settings& cfg) {
    Estimate e;
    e.seconds = cfg.seconds;
    uint64_t total = 0;
    bool complete = true;
    const int input = gw_input_slot(), output = gw_output_slot();
    const bool filtered = G->stream && G->stream->name.find("-flt-") != std::string::npos;
    const int slots[] = {input, output, filtered ? input : -1};
    for (size_t i = 0; i < kStreams.size(); ++i) {
        // The allowed stream lists have no overlapping names.
        if (cfg.streams.find(kStreams[i]) == std::string::npos) continue;
        if (slots[i] < 0) {
            complete = false;
            continue;
        }
        const auto& s = G->state.streams[slots[i]];
        e.streams[i] = {s.sample_rate, s.channels};
        total += e.streams[i].bytes_per_s();
    }
    if (complete && total > 0) {
        e.bytes_per_s = static_cast<double>(total);
        if (cfg.limit) {
            e.limit_seconds = *cfg.limit * kGB / *e.bytes_per_s;
            e.seconds = std::min(e.seconds.value_or(INFINITY), *e.limit_seconds);
        }
    }
    return e;
}

#ifdef _WIN32
// Quote a path or argument for the Windows process command line, including trailing backslashes before a quote.
std::wstring quote(const std::wstring& arg) {
    std::wstring out = L"\"";
    size_t slashes = 0;
    for (wchar_t c : arg) {
        if (c == L'\\') {
            ++slashes;
            continue;
        }
        out.append(c == L'"' ? 2 * slashes + 1 : slashes, L'\\');
        slashes = 0;
        out += c;
    }
    out.append(2 * slashes, L'\\');
    return out + L'"';
}
#endif

uint32_t start_process(const Job& job, const Settings& cfg, const Estimate& est, void** process, std::string* error) {
    // A recording with a length or a size limit whose file would pass the folder's file-size limit is not started
    // (the user's choice); one without stops there with a write error, which the Record panel says beforehand.
    if (est.seconds) {
        const FileLimit lim = file_limit(job.folder);
        for (size_t i = 0; lim.max_bytes && i < kStreams.size(); ++i) {
            const auto& s = est.streams[i];
            if (s.rate == 0) continue;
            const double frame_bytes = 4.0 * s.channels;
            const double bytes = std::ceil((*est.seconds + cfg.pre) * s.rate) * frame_bytes;
            if (bytes <= static_cast<double>(lim.max_bytes)) continue;
            const double reach = std::floor(static_cast<double>(lim.max_bytes) / frame_bytes) / s.rate;
            char text[320];
            std::snprintf(text, sizeof(text),
                          " would write %.2f GB to its %s file, and the folder's file system%s stops a file at %.2f GB,"
                          " after %s of that stream.",
                          bytes / kGB, kStreams[i], lim.fs.empty() ? "" : (" (" + lim.fs + ")").c_str(),
                          static_cast<double>(lim.max_bytes) / kGB, duration_text(reach).c_str());
            *error = job.name + text + " Set a shorter length or limit, or a folder on another drive.";
            return 0;
        }
    }
    if (!make_dirs(job.folder, error)) {
        *error = "The folder cannot be made: " + *error;
        return 0;
    }
    for (const auto* stream : kStreams) {
        for (const auto* ext : {".f32", ".blocks", ".json", ".wav", ".h5"}) {
            if (path_exists(path_join(job.folder, job.name + "_" + stream + ext))) {
                *error = "A recording named " + job.name + " is already in " + job.folder + "; choose another name.";
                return 0;
            }
        }
    }
    if (cfg.limit && !est.bytes_per_s) {
        *error = "A size limit needs the rate of every stream chosen, and one of them is not open in the engine.";
        return 0;
    }
    const auto free = free_space(job.folder);
    if (free && est.bytes_per_s && est.seconds) {
        const double need = *est.bytes_per_s * *est.seconds * (cfg.format == "none" ? 1 : 2);
        if (need > static_cast<double>(*free)) {
            char text[180];
            std::snprintf(text, sizeof(text), " would need about %.2f GB%s, and the folder's disk has %.2f GB free.",
                          need / kGB, cfg.format == "none" ? "" : " with its export", static_cast<double>(*free) / kGB);
            *error = job.name + text + " Set a shorter length or limit, or another folder.";
            return 0;
        }
    }
#ifdef _WIN32
    std::wstring module(32768, L'\0');
    const DWORD n = GetModuleFileNameW(nullptr, module.data(), static_cast<DWORD>(module.size()));
    if (!n || n == module.size()) {
        *error = "The gateway executable's folder could not be found.";
        return 0;
    }
    module.resize(n);
    const auto executable = fs::path(module).parent_path() / L"recorder.exe";
    const auto log_path = fs_path(path_join(job.folder, job.name + ".log"));
    SECURITY_ATTRIBUTES inherit{sizeof(inherit), nullptr, TRUE};
    HANDLE log = CreateFileW(log_path.c_str(), GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
                             &inherit, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (log == INVALID_HANDLE_VALUE) {
        const DWORD code = GetLastError();
        *error = code == ERROR_FILE_EXISTS ? "A recording named " + job.name + " is already in " + job.folder + "."
                                           : "The recorder's log could not be opened: " + py_oserror(code, fs_text(log_path));
        return 0;
    }
    HANDLE input = CreateFileW(L"NUL", GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, &inherit, OPEN_EXISTING, 0, nullptr);
    HANDLE handles[] = {log, input};
    STARTUPINFOEXW start{};
    start.StartupInfo.cb = sizeof(start);
    start.StartupInfo.dwFlags = STARTF_USESTDHANDLES;
    start.StartupInfo.hStdInput = input;
    start.StartupInfo.hStdOutput = start.StartupInfo.hStdError = log;
    SIZE_T bytes = 0;
    InitializeProcThreadAttributeList(nullptr, 1, 0, &bytes);
    std::vector<uintptr_t> attrs((bytes + sizeof(uintptr_t) - 1) / sizeof(uintptr_t));
    start.lpAttributeList = reinterpret_cast<LPPROC_THREAD_ATTRIBUTE_LIST>(attrs.data());
    const bool initialized = input != INVALID_HANDLE_VALUE && bytes &&
        InitializeProcThreadAttributeList(start.lpAttributeList, 1, 0, &bytes);
    const bool inherited = initialized && UpdateProcThreadAttribute(start.lpAttributeList, 0,
        PROC_THREAD_ATTRIBUTE_HANDLE_LIST, handles, sizeof(handles), nullptr, nullptr);
    std::wstring command = quote(executable.native());
    // Use name=value for strings so a path or recording name beginning with a hyphen stays a value.
    for (const auto& arg : {"--streams=" + cfg.streams, "--dir=" + job.folder, "--name=" + job.name})
        command += L" " + quote(fs_path(arg).native());
    command += L" --pre";
    command += L" " + quote(fs_path(py_format_g(cfg.pre, 6)).native());
    if (est.seconds) command += L" --seconds " + quote(fs_path(py_format_g(*est.seconds, 6)).native());
    PROCESS_INFORMATION child{};
    const bool launched = inherited && CreateProcessW(executable.c_str(), command.data(), nullptr, nullptr, TRUE,
        DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | EXTENDED_STARTUPINFO_PRESENT, nullptr, nullptr,
        &start.StartupInfo, &child);
    const DWORD failure = GetLastError();
    if (initialized) DeleteProcThreadAttributeList(start.lpAttributeList);
    if (input != INVALID_HANDLE_VALUE) CloseHandle(input);
    CloseHandle(log);
    if (!launched) {
        path_unlink(fs_text(log_path));
        *error = "The recorder did not start: " + py_oserror(failure, fs_text(executable));
        return 0;
    }
    CloseHandle(child.hThread);
    *process = child.hProcess;
    return child.dwProcessId;
#else
    // The recorder beside the gateway's own program, its output into NAME.log (a new file), no input, in a session of
    // its own so that the gateway's Ctrl+C does not reach it, with the default signal mask and dispositions.
    char self[4096];
    const ssize_t len = readlink("/proc/self/exe", self, sizeof(self) - 1);
    if (len <= 0) {
        *error = "The gateway executable's folder could not be found.";
        return 0;
    }
    self[len] = 0;
    const auto executable = fs::path(self).parent_path() / "recorder";
    const auto log_path = fs_path(path_join(job.folder, job.name + ".log"));
    const int log = open(log_path.c_str(), O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0644);
    if (log < 0) {
        const int code = errno;
        *error = code == EEXIST ? "A recording named " + job.name + " is already in " + job.folder + "."
                                : "The recorder's log could not be opened: " + py_oserror(code, fs_text(log_path));
        return 0;
    }
    const int input = open("/dev/null", O_RDONLY | O_CLOEXEC);
    // name=value for strings, so that a path or recording name beginning with a hyphen stays a value.
    std::vector<std::string> args = {executable.string(), "--streams=" + cfg.streams, "--dir=" + job.folder,
                                     "--name=" + job.name, "--pre", py_format_g(cfg.pre, 6)};
    if (est.seconds) {
        args.push_back("--seconds");
        args.push_back(py_format_g(*est.seconds, 6));
    }
    std::vector<char*> argv;
    for (auto& a : args) argv.push_back(a.data());
    argv.push_back(nullptr);
    posix_spawn_file_actions_t files;
    posix_spawn_file_actions_init(&files);
    if (input >= 0) posix_spawn_file_actions_adddup2(&files, input, 0);
    posix_spawn_file_actions_adddup2(&files, log, 1);
    posix_spawn_file_actions_adddup2(&files, log, 2);
    posix_spawnattr_t attr;
    posix_spawnattr_init(&attr);
    sigset_t none, defaults;
    sigemptyset(&none);
    sigemptyset(&defaults);
    sigaddset(&defaults, SIGPIPE);
    sigaddset(&defaults, SIGINT);
    sigaddset(&defaults, SIGTERM);
    posix_spawnattr_setsigmask(&attr, &none);
    posix_spawnattr_setsigdefault(&attr, &defaults);
    posix_spawnattr_setflags(&attr, POSIX_SPAWN_SETSID | POSIX_SPAWN_SETSIGMASK | POSIX_SPAWN_SETSIGDEF);
    pid_t pid = 0;
    const int failure = posix_spawn(&pid, executable.c_str(), &files, &attr, argv.data(), environ);
    posix_spawnattr_destroy(&attr);
    posix_spawn_file_actions_destroy(&files);
    if (input >= 0) close(input);
    close(log);
    if (failure != 0) {
        path_unlink(fs_text(log_path));
        *error = "The recorder did not start: " + py_oserror(failure, fs_text(executable));
        return 0;
    }
    *process = rec_child_handle(pid);
    return static_cast<uint32_t>(pid);
#endif
}

bool child_running(void* process, uint32_t* code) {
#ifdef _WIN32
    DWORD result = 0;
    if (!GetExitCodeProcess(static_cast<HANDLE>(process), &result)) return false;
    *code = result;
    return WaitForSingleObject(static_cast<HANDLE>(process), 0) == WAIT_TIMEOUT;
#else
    return rec_child_running(process, code);
#endif
}

std::string log_tail(const Job& job) {
    std::ifstream in(fs_path(path_join(job.folder, job.name + ".log")), std::ios::binary | std::ios::ate);
    if (!in) return "";
    const auto end = static_cast<std::streamoff>(in.tellg());
    in.seekg(std::max<std::streamoff>(0, end - 8192));
    std::string line, last;
    while (std::getline(in, line))
        if (!trim(line).empty()) last = trim(line);
    return last;
}

void export_sidecar(const std::string& folder, const std::string& file, const std::string& fmt) {
    const auto p = path_join(folder, file);
    if (g_exporting.contains(p)) return;
    if (g_exporting.empty()) export_clear();  // a new set of exports
    g_exporting.emplace(p, fmt == "h5" ? "h5" : "wav");
    const std::string label = export_label(file), kind = export_kind(fmt);
    export_say("Exporting " + label + " to " + kind + ".");
    gw_spawn([p, file, fmt, label, kind] {
        gw_unlock();
        RecExport result;
        const auto safe = rec_local_file(path_parent(p), file);
        const auto side = safe.empty() ? Json(nullptr, yyjson_doc_free) : rec_read_json(safe);
        const bool ended = str(yyjson_doc_get_root(side.get()), "phase") == "ended";
        const bool ok = ended && (fmt == "h5" ? rec_export_hdf5(safe, "", &result) : rec_export(safe, "", fmt, &result));
        gw_lock();
        g_exporting.erase(p);
        if (ok) {
            export_say("Wrote " + path_name(result.out) + " (" + export_kind(result.fmt) + ", " +
                       std::to_string(result.frames) + " frames).");
        } else if (!ended) export_say(label + " is not a finished recording in " + path_parent(p) + ".", true);
        else export_say("Export of " + label + " to " + kind + " failed: " + result.error, true);
    });
}

void start_recording(std::string name) {
    if (name.empty()) name = local_time_text("rec-%Y%m%d-%H%M%S");
    if (!rec_valid_name(name)) {
        say("A name may hold letters, digits, dots, hyphens and underscores only.", true);
        return;
    }
    if (!g_starting.insert(name).second) {
        say("A recording named " + name + " is already starting.", true);
        return;
    }
    const Settings cfg = g_settings;
    const Estimate est = estimate(cfg);
    const Job job{name, cfg.dir, cfg.format, gw_origin()};
    gw_spawn([job, cfg, est] {
        gw_unlock();
        std::string error;
        void* process = nullptr;
        const uint32_t pid = start_process(job, cfg, est, &process, &error);
        gw_lock();
        if (!pid) {
            g_starting.erase(job.name);
            say(error, true);
            return;
        }
        const std::string label = job.name + " (process " + std::to_string(pid) + ")";
        say("Starting " + label + ".");
        uint32_t code = 1;
        bool alive = true, registered = false;
        const auto reg = path_join(recorder_registry(), std::to_string(pid) + ".json");
        const double deadline = mono_seconds() + 4;
        gw_unlock();
        while (mono_seconds() < deadline) {
            if (path_is_file(reg)) {
                registered = true;
                break;
            }
            alive = child_running(process, &code);
            if (!alive) break;
            std::this_thread::sleep_for(std::chrono::milliseconds(100));
        }
        const std::string why = registered ? "" : log_tail(job);
        if (!registered) alive = child_running(process, &code);
        rec_handle_close(process);
        gw_lock();
        g_starting.erase(job.name);
        if (job.format != "none" && (registered || alive || code == 0)) g_exports.emplace(pid, job);
        if (registered) say("Recording " + label + " to " + job.folder + ".");
        else if (alive) say(job.name + " has not registered after 4 s; see " + job.name + ".log.", true);
        else say(job.name + (code == 0 ? " ended: " : " did not record: ") + (why.empty() ? "no output" : why), code != 0);
    });
}

}  // namespace

void record_init() {
    g_settings.dir = recorder_default_dir();
    record_web_init();
}

bool record_handle(const char* kind, const Msg* m) {
    if (std::strcmp(kind, "record") != 0) return false;
    const std::string streams = mstr(m, "streams", "");
    if (std::find(kChoices.begin(), kChoices.end(), streams) != kChoices.end()) g_settings.streams = streams;
    for (const char* key : {"seconds", "limit_gb"}) {
        if (!mhas(m, key)) continue;
        const double v = mnum(m, key, 0);
        auto& field = std::strcmp(key, "seconds") == 0 ? g_settings.seconds : g_settings.limit;
        field = v > 0 ? std::optional(v) : std::nullopt;
    }
    g_settings.pre = std::clamp(mnum(m, "pre", g_settings.pre), 0.0, 3600.0);
    // The folder (ui_audit.md, FIL-17): an empty field is the default folder, "~/" stands for the home folder, and a
    // path that is still not absolute is refused, since it would resolve against the gateway's working folder.
    bool folder_refused = false;
    if (mhas(m, "dir")) {
        std::string folder;
        if (!record_folder_from(mstr(m, "dir", ""), &folder)) {
            say("The folder must be a full path, such as " + recorder_default_dir() + ", or begin with ~/.", true);
            folder_refused = true;
        } else if (folder != g_settings.dir) {
            g_settings.dir = folder;
            g_next_scan = 0;
        }
    }
    const auto format = mstr(m, "export", "");
    if (format == "none" || format == "wav" || (format == "h5" && rec_hdf5_available())) g_settings.format = format;
    const auto action = mstr(m, "action", "");
    // The user's next action ends the line of the last set of exports, once none runs (an export starts a new set).
    if ((action == "start" || action == "stop" || action == "forget") && g_exporting.empty()) export_clear();
    if (action == "start" && folder_refused) return true;  // the refusal stays; nothing starts in another folder
    if (action == "start") start_recording(trim(mstr(m, "name", "")));
    else if (action == "stop" || action == "forget") {
        int64_t pid = 0;
        if (!py_int_of(mget(m, "pid"), &pid) || pid <= 0 || pid > UINT32_MAX) {
            say("The recorder process ID is invalid.", true);
        } else if (action == "stop") {
            if (rec_stop_event_set(pid)) say("Asked recorder " + std::to_string(pid) + " to stop.");
            else say("No recorder with process " + std::to_string(pid) + " takes a stop now.", true);
        } else if (process_alive(pid)) say("Recorder " + std::to_string(pid) + " still runs; stop it instead.", true);
        else {
            path_unlink(path_join(recorder_registry(), std::to_string(pid) + ".json"));
            say("Forgot the status of recorder " + std::to_string(pid) + ", which had ended without removing it.");
        }
    } else if (action == "export") {
        const auto file = mstr(m, "file", "");
        const auto fmt = mstr(m, "format", "auto");
        std::string name, stream, ext;
        const bool named = rec_file_parts(file, &name, &stream, &ext) && ext == ".json";
        if ((!named || (fmt == "h5" && !rec_hdf5_available())) && g_exporting.empty()) export_clear();
        if (!named) export_say("Choose a finished recording in " + g_settings.dir + ".", true);
        else if (fmt == "h5" && !rec_hdf5_available()) export_say("HDF5 support is unavailable in this build.", true);
        else export_sidecar(g_settings.dir, file, fmt == "rf64" || fmt == "h5" ? fmt : "auto");
    }
    return true;
}

// Whether two listings are the same document (both absent counts as the same).
static bool same_json(const Json& a, const Json& b) {
    if (!a || !b) return !a && !b;
    size_t la = 0, lb = 0;
    char* sa = yyjson_write(a.get(), 0, &la);
    char* sb = yyjson_write(b.get(), 0, &lb);
    const bool same = sa != nullptr && sb != nullptr && la == lb && std::memcmp(sa, sb, la) == 0;
    std::free(sa);
    std::free(sb);
    return same;
}

void record_tick(double t) {
    if (g_scanning || t < g_next_scan) return;
    g_next_scan = t + 0.5;
    g_scanning = true;
    const auto folder = g_settings.dir;
    const auto watched = g_exports;
    gw_spawn([folder, watched] {
        gw_unlock();
        auto active = running();
        auto done = finished(folder);
        const auto space = free_space(folder);
        const auto limit = file_limit(folder);
        std::map<uint32_t, std::vector<std::string>> due;
        for (const auto& [pid, job] : watched) {
            if (process_alive(pid) || path_is_file(path_join(recorder_registry(), std::to_string(pid) + ".json"))) continue;
            auto& sides = due[pid];
            for (const auto* stream : kStreams) {
                auto file = job.name + "_" + stream + ".json";
                const auto side = rec_read_json(path_join(job.folder, file));
                if (str(yyjson_doc_get_root(side.get()), "phase") == "ended") sides.push_back(std::move(file));
            }
        }
        gw_lock();
        // the state is sent again at once only when the recordings changed; the free space alone goes with the
        // state of the next second (performance_review.md: the scan marked it changed twice a second)
        bool changed = !due.empty() || !same_json(g_running, active);
        if (folder == g_settings.dir)
            changed = changed || g_listed_folder != folder || !same_json(g_finished, done);
        g_running = std::move(active);
        if (folder == g_settings.dir) {
            g_finished = std::move(done);
            g_free_bytes = space;
            g_file_limit = limit;
            g_listed_folder = folder;
        }
        for (const auto& [pid, sides] : due) {
            const auto& job = watched.at(pid);
            const GwOrigin origin(job.page);  // the exports continue the recording the page started
            g_exports.erase(pid);
            for (const auto& file : sides) export_sidecar(job.folder, file, job.format == "wav" ? "auto" : job.format);
        }
        g_scanning = false;
        if (changed) G->state_dirty = true;
    });
}

void record_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    auto* record = yyjson_mut_obj_add_obj(d, m, "record");
    auto* cfg = yyjson_mut_obj_add_obj(d, record, "settings");
    jset_str(d, cfg, "streams", g_settings.streams);
    jset_str(d, cfg, "dir", g_settings.dir);
    jset_str(d, cfg, "export", g_settings.format);
    jset_num(d, cfg, "pre", g_settings.pre);
    number(d, cfg, "seconds", g_settings.seconds);
    number(d, cfg, "limit_gb", g_settings.limit);
    jset_val(d, record, "running", g_running ? jcopy_imm(d, yyjson_doc_get_root(g_running.get())) : yyjson_mut_arr(d));
    auto* done = yyjson_mut_obj_add_arr(d, record, "finished");
    if (g_finished && g_listed_folder == g_settings.dir) {
        size_t i, n;
        yyjson_val* item;
        yyjson_arr_foreach(yyjson_doc_get_root(g_finished.get()), i, n, item) {
            auto* row = jcopy_imm(d, item);
            jset_bool(d, row, "exporting", g_exporting.contains(path_join(g_settings.dir, str(item, "file"))));
            yyjson_mut_arr_append(done, row);
        }
    }
    auto* starting = yyjson_mut_obj_add_arr(d, record, "starting");
    for (const auto& name : g_starting) yyjson_mut_arr_add_strcpy(d, starting, name.c_str());
    auto* exports = yyjson_mut_obj_add_obj(d, record, "exports");
    for (const auto& [pid, job] : g_exports) jset_str(d, exports, std::to_string(pid).c_str(), job.format);
    jset_reply(d, record, "message", g_message, "record.message");
    jset_str(d, record, "level", g_level);
    jset_reply(d, record, "export_message", g_export_message, "record.export_message");
    jset_str(d, record, "export_level", g_export_level);
    jset_str(d, record, "default_dir", recorder_default_dir());
    number(d, record, "pre_max_s", pre_reach());
    jset_bool(d, record, "hdf5", rec_hdf5_available());
    const Estimate e = estimate(g_settings);
    auto* est = yyjson_mut_obj_add_obj(d, record, "estimate");
    auto* streams = yyjson_mut_obj_add_obj(d, est, "streams");
    for (size_t i = 0; i < kStreams.size(); ++i) {
        const auto& s = e.streams[i];
        if (s.rate == 0) continue;
        auto* stream = yyjson_mut_obj_add_obj(d, streams, kStreams[i]);
        jset_int(d, stream, "rate", s.rate);
        jset_int(d, stream, "channels", s.channels);
        jset_val(d, stream, "bytes_per_s", yyjson_mut_uint(d, s.bytes_per_s()));
        // how long until the stream's sample file reaches the folder's file-size limit, and WAV's
        const double frame_bytes = 4.0 * s.channels;
        const uint64_t lim = g_listed_folder == g_settings.dir ? g_file_limit.max_bytes : 0;
        number(d, stream, "file_seconds",
               lim ? std::optional(std::floor(static_cast<double>(lim) / frame_bytes) / s.rate) : std::nullopt);
        number(d, stream, "wav_seconds",
               std::optional(std::floor(static_cast<double>(wav_max_data_bytes()) / frame_bytes) / s.rate));
    }
    const auto free = g_listed_folder == g_settings.dir ? g_free_bytes : std::nullopt;
    number(d, est, "bytes_per_s", e.bytes_per_s);
    number(d, est, "seconds", e.seconds);
    number(d, est, "limit_seconds", e.limit_seconds);
    number(d, est, "bytes", e.bytes_per_s && e.seconds ? std::optional(*e.bytes_per_s * *e.seconds) : std::nullopt);
    number(d, est, "free_seconds", free && e.bytes_per_s ? std::optional(static_cast<double>(*free) / *e.bytes_per_s)
                                                        : std::nullopt);
    jset_val(d, est, "free_bytes", free ? yyjson_mut_uint(d, *free) : yyjson_mut_null(d));
    const bool listed = g_listed_folder == g_settings.dir;
    jset_val(d, est, "file_limit_bytes",
             listed && g_file_limit.max_bytes ? yyjson_mut_uint(d, g_file_limit.max_bytes) : yyjson_mut_null(d));
    if (listed && !g_file_limit.fs.empty()) jset_str(d, est, "file_system", g_file_limit.fs);
    else jset_null(d, est, "file_system");
}

std::string record_folder() { return g_settings.dir.empty() ? recorder_default_dir() : g_settings.dir; }

bool record_busy(const std::string& folder, const std::string& name) {
    if (g_starting.contains(name)) return true;
    for (const auto* stream : kStreams)
        if (g_exporting.contains(path_join(folder, name + "_" + stream + ".json"))) return true;
    return false;
}

std::map<std::string, std::string> record_exports_now() { return g_exporting; }
