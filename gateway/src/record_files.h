// What the recorder program (gateway/recorder) and the gateway's side of it (record.cpp) share: the recorder's
// folders and named stop event, the process checks, the export of a recording as WAV or RF64 (a port of
// frontend/recorder/export.py), and the few pieces of Python's behaviour that the files and messages depend on, so that
// both write exactly what the Python recorder and gateway write (notes/framework/interfaces.md, Section 15.5):
// json.dumps with indent, repr() of the recorder's printed status, str() of a pathlib.Path, float() and int() of a
// page's value, and Path.write_text, which on Windows turns each newline into CRLF.
//
// Nothing here uses the gateway's state (gw.h), so that the recorder program links it without the rest of the gateway.
#pragma once

#include <cstdint>
#include <filesystem>
#include <functional>
#include <memory>
#include <mutex>
#include <string>

#include "yyjson.h"

// ---- Python's text of values ------------------------------------------------------------------------------------------

// json.dumps(v, indent=indent) with Python's defaults (ensure_ascii, "," and ": " with an indent, ", " and ": "
// without one when indent < 0, NaN and Infinity as Python writes them).
std::string py_json(yyjson_mut_val* v, int indent);
// repr() of a value made of dictionaries, lists, strings, numbers, None and booleans: {'file': 'x', 'error': None}.
std::string py_repr(yyjson_mut_val* v);
std::string py_repr_str(const std::string& s);  // repr() of a string
// str() of a page's value: a string as it is, 12, 12.0, True, None.
std::string py_str(yyjson_val* v);
// f"{v:.{prec}g}" (nan and inf as Python writes them).
std::string py_format_g(double v, int prec);
// float(x) of a page's value (a number, a boolean, or a string Python's float() reads); false where Python raises.
bool py_float_of(yyjson_val* v, double* out);
bool py_float_text(const std::string& s, double* out);  // float() of a string
// int(x) of a page's value (an integer, a float truncated, a boolean, or a string of an integer); false where Python
// raises.
bool py_int_of(yyjson_val* v, int64_t* out);
// Text of a fixed-size UTF-8 field as Python's bytes.decode("utf-8", errors="replace") gives it.
std::string utf8_replace(const char* p, size_t n);

// ---- paths as pathlib gives them ------------------------------------------------------------------------------------

// str(Path(p)): separators made the system's, repeated separators and "." parts removed, no trailing separator.
std::string py_path(const std::string& p);
std::string path_join(const std::string& dir, const std::string& name);  // str(Path(dir) / name)
std::string path_name(const std::string& p);                             // Path(p).name
std::string path_parent(const std::string& p);                           // str(Path(p).parent)
std::string path_stem(const std::string& p);                             // Path(p).stem
std::string path_with_suffix(const std::string& p, const char* suffix);  // str(Path(p).with_suffix(suffix))
std::filesystem::path fs_path(const std::string& utf8);
std::string fs_text(const std::filesystem::path& p);  // UTF-8
bool path_exists(const std::string& p);
bool path_is_dir(const std::string& p);
bool path_is_file(const std::string& p);
void path_unlink(const std::string& p);  // Path.unlink(missing_ok=True), errors ignored
// Path.mkdir(parents=True, exist_ok=True); false with the text of Python's OSError in *err.
bool make_dirs(const std::string& p, std::string* err);
// A recording base name shared by the gateway and CLI, using the portable filename characters.
bool rec_valid_name(const std::string& name);
using RecordJson = std::unique_ptr<yyjson_doc, decltype(&yyjson_doc_free)>;
RecordJson rec_read_json(const std::string& path);
// A recording file is either a stream file or one of its status, log or stop files.
bool rec_file_parts(const std::string& file, std::string* name, std::string* stream, std::string* ext);
// Resolve one filename inside a recording folder. Refuse paths, symlinks leaving the folder and Windows ADS names.
std::string rec_local_file(const std::string& folder, const std::string& file);
// A file of the data folder named relative to it (framework_plan.md, Section 86.18; preset_file_format.md, Section
// 5.3): a bare name as rec_local_file takes it, or up to 8 folders and the name separated by "/" or "\" (either, on
// either system). Each folder is 1 to 120 ASCII letters, digits, spaces, dots, hyphens and underscores, not "." or
// "..", neither beginning with a space nor ending with a space or a dot; the name is any text without "/", "\" or ":".
// The folders must lie inside the data folder once links are followed. The full path, or "" for a name refused.
std::string rec_data_file(const std::string& folder, const std::string& rel);
// A folder name as rec_data_file allows it.
bool rec_data_folder_part(const std::string& part);
// Whether a folder at the data folder's top level is the program's own (snapshots, presets, calibration,
// impedance_sets, lockin_history, meters_log, without regard to case): a file may be read there, but the data folder's
// upload, list and Delete leave those folders to the pages that keep them.
bool rec_data_reserved(const std::string& top);
// Text of Python's OSError for a system error code and a file name: "[WinError 3] The system cannot find the path
// specified: 'Q:\\x'" on Windows, "[Errno 2] No such file or directory: 'x'" elsewhere.
std::string py_oserror(int code, const std::string& path);
// Path.write_text(text, encoding="utf-8"): each "\n" becomes the system's newline (CRLF on Windows).
bool write_text(const std::string& path, const std::string& text, std::string* err);
bool read_file(const std::string& path, std::string* out);
// os.replace(src, dst)
bool replace_file(const std::string& src, const std::string& dst, std::string* err);

// ---- the recorder's folders, stop event and process -------------------------------------------------------------------

// The status folder (record.py, REGISTRY): soundcard-recorder in %LOCALAPPDATA% on Windows, or in the home folder
// without it; on Linux in the user's runtime folder $XDG_RUNTIME_DIR (/run/user/<uid>, emptied at logout), or in
// ~/.local/state without it.
std::string recorder_registry();
// The default folder of the recordings (record.py and recordings.py), which is the gateway's data folder:
// soundcard-recordings in the home folder, or the folder that the gateway's --data-dir names.
std::string recorder_default_dir();
// The gateway's --data-dir (main.cpp) and the check programs' own folder (checks/check_data_dir.cpp): the data folder in
// place of soundcard-recordings in the home folder, so that the gateways and the check programs the checks run keep
// their files apart from the user's (framework_plan.md, Section 185.18).
void recorder_set_default_dir(const std::string& dir);
std::string home_dir();
uint32_t own_process_id();
// Whether a process with this number runs (recordings.py, process_alive).
bool process_alive(int64_t pid);
// The recorder's stop (record.py, stop_event): on Windows the named event Local\scm-rec-stop-PID, created by the
// recorder (manual reset) and set by `--stop PID` and by the gateway; on Linux SIGTERM, which the recorder catches,
// sent only to a process that registered as a recorder in the status folder (interfaces.md, Section 27.5).
// rec_stop_event_set returns false when no recorder of that process takes a stop.
void* rec_stop_event_create(uint32_t pid);
bool rec_stop_event_signalled(void* h);
bool rec_stop_event_set(int64_t pid);
// Disarm a recorder armed on a trigger (recording.md, Section 7.6): the file NAME.disarm in its folder, both read from
// its status file in the status folder, which the recorder looks for at every poll (on Windows and on Linux alike).
// False, with the reason in *err, when no recorder of that process is registered or the file cannot be written.
bool rec_disarm(int64_t pid, std::string* err);
// The line of a recorder's log that says why it ended: the crash report's first line ("crash: ..."; interfaces.md,
// Section 38) when the log holds one, else its last line that is not blank; "" for a blank log.
std::string rec_log_reason(const std::string& log_text);
// Closes a stop handle or a recorder's process handle. On Linux a recorder that has not ended yet is waited for by a
// thread of its own, so that it leaves no zombie.
void* rec_child_handle(int64_t pid);           // Linux: the handle of a child process started by the gateway
#if defined(__ANDROID__)
// Android, inside the app: the handle of the app's recorder, followed through its connection (app_recorder.h).
void* rec_app_handle(int64_t pid, int link);
#endif
bool rec_child_running(void* h, uint32_t* code);  // Linux: false once it ended, with its exit code
void rec_handle_close(void* h);
// time.strftime(fmt) in local time, and in UTC (time.gmtime()).
std::string local_time_text(const char* fmt);
std::string utc_time_text(const char* fmt);

// ---- the export (frontend/recorder/export.py) -------------------------------------------------------------------------

struct RecExport {
    std::string out;   // the file written
    std::string fmt;   // "wav" or "rf64"
    uint64_t frames;
    std::string error;  // Python's text of the error, when it failed
};

// The bytes a WAV file of 32-bit float samples holds before its samples' data chunk, less the data chunk's header
// (export.py: 4 + the fmt chunk + the fact chunk): the WAV limit is header + 8 + data bytes < 2^32.
uint64_t rec_wav_riff_bytes(uint64_t data_bytes);
// Export a recording's raw frames, from its sidecar, as WAV (32-bit float) or, past the WAV limit or when asked, as
// RF64 (EBU Tech 3306); fmt "auto", "wav" or "rf64"; out "" for the samples' file with the suffix .wav. Blocking: the
// gateway calls it without its lock.
bool rec_export(const std::string& sidecar, const std::string& out, const std::string& fmt, RecExport* r);
std::string rec_export_temp(const std::string& out);
bool rec_hdf5_available();
// The one lock of the HDF5 library's calls (its builds can be non-thread-safe): the recordings' and the snapshots'.
std::mutex& rec_hdf5_lock();
bool rec_export_hdf5(const std::string& sidecar, const std::string& out, RecExport* r);

// ---- a normalized copy for listening (framework_plan.md, Sections 164.3 and 164.4) ---------------------------------

// The suffix of a stream's normalized copy, NAME_STREAM.norm.wav, which rec_file_parts takes as one of the recording's
// files, and the copy's peak: -1 dBFS, the user's choice (framework_plan.md, Section 164.4).
inline constexpr const char* kRecNormSuffix = ".norm.wav";
inline constexpr double kRecNormTargetDb = -1.0;

struct RecNormalize {
    std::string out;        // the file written
    std::string fmt;        // "wav" or "rf64"
    uint64_t frames = 0;
    double peak = 0.0;      // p, the largest absolute sample (full scale 1)
    double gain_db = 0.0;   // G = T - 20 log10 p (framework_plan.md, Eq. 564)
    std::string note;       // the comment written into the copy (its LIST INFO chunk's ICMT)
    std::string error;      // why no copy was made
};
// A stream's normalized copy, from its sidecar: its raw frames times one gain g = 10^(T/20) / p for all its channels,
// p the largest absolute sample over the whole file and T = target_db (framework_plan.md, Section 164.3, Eq. 564), as
// 24-bit integer PCM in a WAV file, or RF64 past the WAV limit or when fmt is "rf64", the gain, the peak and the target
// in a comment of its own. The samples are read twice in blocks of `block` bytes (16 MiB for 0): first for p and for a
// sample that is not finite, then to write. No copy for silence (p = 0) or a sample that is not finite. out "" for the
// samples' file with the suffix .norm.wav; progress, when given, receives the share done, 0 to 1. Blocking: the gateway
// calls it without its lock.
bool rec_normalize(const std::string& sidecar, const std::string& out, double target_db, RecNormalize* r,
                   const std::string& fmt = "auto", size_t block = 0,
                   const std::function<void(double)>& progress = {});
// The comment of a normalized copy (the ICMT of its LIST INFO chunk before the samples), "" when it has none.
std::string rec_norm_note(const std::string& path);
