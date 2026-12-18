// The Files page's data (notes/framework/interfaces.md, Section 8.2): a port of the parts of
// frontend/scm_client/datafiles.py that record_files.h does not already hold: traces and their CSV text (trace_csv),
// snapshots of them kept in a history and written into the data folder's `snapshots/NAME/` as CSV with JSON settings
// and as HDF5 (History, write_snapshot, write_hdf5), the snapshots' part of the folder's listing, the names checked
// against the folder (inside), and the newest frames of the lock-in stream (StreamHistory).
//
// A trace is what datafiles.py describes: kind (time, frequency or table), title, unit; for time and frequency traces
// x0 and dx (s or Hz), columns (the names of the rows of values) and values (rows x points); for a table columns and
// rows (lists of values); and info (an object of what the trace was made with). A time trace whose points are not
// evenly spaced (a history with gaps) carries its axis as x as well.
//
// Nothing here uses the gateway's state (gw.h), so that the checks call it directly.
#pragma once

#include <cstdint>
#include <deque>
#include <memory>
#include <string>
#include <vector>

#include "yyjson.h"

// ---- a value of a table ---------------------------------------------------------------------------------------------

// A table cell keeps the Python type of its value: the CSV writes numbers (booleans and integers as floats, as
// _num(float(v)) does) and None as empty, and the HDF5 copy of the rows writes them as json.dumps does.
enum CellKind { CELL_NULL, CELL_BOOL, CELL_INT, CELL_REAL, CELL_TEXT };

struct Cell {
    CellKind kind;
    double num;       // the value as a float (booleans 0 or 1, integers converted)
    int64_t integer;  // integers and booleans
    std::string text;
};

Cell cell_null();
Cell cell_real(double v);
Cell cell_int(int64_t v);
Cell cell_bool(bool v);
Cell cell_text(const std::string& v);
// A JSON value as a cell: null, booleans, integers, reals and strings as they are; arrays and objects as their Python
// str() (as the CSV writes them).
Cell cell_of_json(yyjson_mut_val* v);
// The cell is a number for calexport (isinstance(v, (int, float)) and not a bool).
bool cell_is_number(const Cell& c);

// ---- a trace ----------------------------------------------------------------------------------------------------------

enum TraceKind { TRACE_TIME, TRACE_FREQUENCY, TRACE_TABLE };

struct Trace {
    TraceKind kind;
    std::string title, unit;
    std::vector<std::string> columns;
    // time and frequency traces
    double x0, dx;
    bool has_x;             // the axis is x (points not evenly spaced)
    std::vector<double> x;
    std::vector<std::vector<double>> values;  // rows x points; NaN for a value that is not finite
    bool float32;           // the values are float32 data (the HDF5 dataset's type, as numpy keeps it)
    // columns whose values are full 64-bit numbers even in a float32 trace: the lock-in history's PLL frequency, the sum
    // of its two 32-bit parts (framework_plan.md, Section 92); empty for none. Such a column makes the HDF5 dataset
    // 64-bit.
    std::vector<bool> exact;
    // tables
    std::vector<std::vector<Cell>> rows;
    // info: an object of doc (shared by copies of the trace)
    std::shared_ptr<yyjson_mut_doc> doc;
    yyjson_mut_val* info;
};

// An empty trace of a kind, with its own document and an empty info object.
Trace trace_new(TraceKind kind);
// The trace's points: values' columns for time and frequency traces, rows for a table (History.state).
size_t trace_points(const Trace& t);
// The trace's x axis: x, or x0 + i dx.
double trace_x(const Trace& t, size_t i);
// A trace as CSV text (datafiles.trace_csv): comment lines starting with '#' (title, unit, info as JSON), one header
// line, then one line per point (time or frequency, then one column per row of values) or per table row. False, with
// Python's ValueError text, when the info holds a value that is not finite (json.dumps with allow_nan=False).
bool trace_csv(const Trace& t, std::string* out, std::string* error);
// repr(float(v)) as Python writes it ("0.0", "1e-05", "123456789.0", "inf", "nan"); quick, for long CSV texts.
std::string repr_float(double v);
// The same for a 32-bit value, in the shortest digits that read back to it as a 32-bit value ("0.1", not
// "0.10000000149011612"): the lock-in history's CSV, from memory and from disk (plan Section 54.7).
std::string repr_float32(float v);

// ---- snapshots ------------------------------------------------------------------------------------------------------

constexpr size_t kSnapshotHistory = 20;  // snapshots kept in memory (datafiles.HISTORY)

struct Snapshot {
    std::string name, time_utc;
    std::shared_ptr<yyjson_mut_doc> settings_doc;  // the gateway's state message without its events
    yyjson_mut_val* settings;
    std::vector<std::pair<std::string, Trace>> traces;  // in the order the traces were taken
    std::string preset;  // the settings as a preset when taken (preset.h; plan Section 86.11), written as preset.json
};

struct SnapshotItem {
    int64_t id;
    bool saved;
    std::string saved_dir;  // str() of the folder written
    Snapshot snap;
};

// The newest snapshots in memory (datafiles.History), as LabOne's history list: each can be saved to the data folder
// later or discarded. With autosave a snapshot is saved as soon as it is taken.
struct SnapshotHistory {
    std::deque<SnapshotItem> items;
    int64_t next_id;
    bool autosave;
    std::vector<std::string> formats;  // "csv", and "hdf5" where it can be written
};

// HDF5 can be written (h5py is not None).
bool files_hdf5_available();
void history_init(SnapshotHistory* h);
// Add a snapshot taken at the time `now` (seconds since 1970): named snap-YYYYMMDD-HHMMSS in local time, with -2, -3
// for names the history already holds; the oldest item goes when the history is full. Returns the item.
SnapshotItem* history_add(SnapshotHistory* h, std::shared_ptr<yyjson_mut_doc> settings_doc, yyjson_mut_val* settings,
                          std::vector<std::pair<std::string, Trace>> traces, double now);
// The item of an id (History.find: compared as int(ident)), null if it is not in the history.
SnapshotItem* history_find(SnapshotHistory* h, int64_t id);
bool history_discard(SnapshotHistory* h, int64_t id);
// Write an item into the data folder (History.save): its name made unique among the folder's snapshots, then
// write_snapshot. A saved item is not written again. *dir is the folder written; false with the error's text.
bool history_save(SnapshotHistory* h, const std::string& folder, SnapshotItem* item, std::string* dir,
                  std::string* error);
// The history's part of the state's `files` record: items (newest first: id, name, time_utc, saved, traces with key,
// title and points), autosave, formats, hdf5.
void history_state(yyjson_mut_doc* d, yyjson_mut_val* out, const SnapshotHistory& h);
// Write a snapshot into snapshots/NAME/ of the data folder (write_snapshot): settings.json and, as formats asks, one
// CSV per trace and snapshot.h5. *dir is the folder written; false with Python's error text, the files written so far
// kept as Python leaves them.
bool write_snapshot(const std::string& folder, const Snapshot& snap, const std::vector<std::string>& formats,
                    std::string* dir, std::string* error);
// One HDF5 file of a snapshot (write_hdf5): the settings and time as attributes of the root, one group per trace with
// x and values (rows x points, the rows named by the attribute columns), or rows as text for a table.
bool write_hdf5(const std::string& path, const Snapshot& snap, std::string* error);

// ---- the data folder ----------------------------------------------------------------------------------------------

// The path of rel (a name or names joined by '/') inside folder (datafiles.inside), or "" if it would lie outside it.
std::string files_inside(const std::string& folder, const std::string& rel);
// The snapshots of the data folder for the listing (datafiles.listing): per folder of snapshots/ with a valid name its
// name, time_utc and traces from its settings.json, its files (file, bytes; by name) and mtime, newest first, appended
// to the array arr. Reads the disk: called without the gateway's lock.
void snapshot_listing(yyjson_mut_doc* d, yyjson_mut_val* arr, const std::string& folder);
// Delete snapshots/NAME (datafiles.delete_snapshot); false with Python's error text.
bool delete_snapshot(const std::string& folder, const std::string& name, std::string* error);
// The user's files of the data folder (framework_plan.md, Section 86.18): every file of a subfolder that is not the
// program's own (rec_data_reserved), up to 8 folders deep, as {file, bytes, mtime}: its name relative to the data
// folder with "/", its size and its time (seconds since 1970), sorted by name, appended to the array arr; hidden
// folders and files, links, folders whose names rec_data_file would refuse, and uploads still being written (".part")
// are left out; at most 5000 files. Reads the disk: called without the gateway's lock.
void data_files_listing(yyjson_mut_doc* d, yyjson_mut_val* arr, const std::string& folder);
// The full path of one of those files by its relative name, or "" with the reason in *error: a file outside a
// subfolder, in one of the program's own folders, or not there.
std::string data_file_of_user(const std::string& folder, const std::string& rel, std::string* error);
// Delete one of those files; false with the reason, or Python's error text.
bool delete_data_file(const std::string& folder, const std::string& rel, std::string* error);

// ---- the newest frames of a stream (datafiles.StreamHistory) ----------------------------------------------------------

// The lock-in history kept for download: a length in seconds that the lock-in page sets, within a range, and a cap in
// frames so that a high output rate cannot exhaust memory (4 000 000 frames of 24 float32 values and an index: 416 MB;
// 16 values for the demodulators' X and Y, 8 for the two PLLs' frequency, lock and phase error, plan Section 92).
constexpr double kLockinHistorySeconds = 600.0;
constexpr double kLockinHistoryMinSeconds = 10.0;
constexpr double kLockinHistoryMaxSeconds = 3600.0;
constexpr double kLockinDiskMaxSeconds = 3600000.0;  // the history on disk: 1000 h at most, 10 h by default
constexpr uint64_t kLockinHistoryMaxFrames = 4000000;
constexpr uint32_t kLockinHistoryChannels = 24;  // the lock-in stream's frame (engine/src/lockin.h)

// The newest frames of a stream with their indices, in a ring, for a download of what a strip chart shows. Its length
// is set in seconds; the ring holds round(seconds x rate) frames, at most max_frames, and is made when the stream's
// rate is known. Frames that the reader missed leave a gap in the indices, so the times of a download keep it. A new
// stream (another rate, or a first index below the last one kept) starts the history again; a new length keeps the
// newest frames that fit.
struct StreamHistory {
    double seconds;
    uint32_t channels;
    uint64_t max_frames;
    uint64_t capacity;
    std::vector<float> values;     // capacity x channels
    std::vector<int64_t> index;    // capacity
    uint64_t n, head;
    double rate;                   // 0: not known yet (Python's None); the newest frames' rate
    bool has_end;
    int64_t end;                   // the index after the newest frame, kept or not
    double index_rate;             // stream_history_add_spaced: indices per second (0: the index counts frames at rate)
};

void stream_history_init(StreamHistory* h, double seconds, uint32_t channels, uint64_t max_frames);
uint64_t stream_history_frames_for(const StreamHistory* h, double rate);
void stream_history_set_seconds(StreamHistory* h, double seconds);
// Frames first.. of a stream at rate (frames x data_channels, frame-major); channels beyond the history's are dropped,
// missing ones are zero.
void stream_history_add(StreamHistory* h, int64_t first, double rate, const float* data, uint64_t frames,
                        uint32_t data_channels);
// The frames kept, the oldest first: indices and values (frames x channels).
void stream_history_frames(const StreamHistory* h, std::vector<int64_t>* index, std::vector<float>* values);
// Frames at indices first, first + step, ... of a time base of index_rate indices per second (the lock-in stream's
// outputs by capture index: step D, index_rate the capture rate), at rate frames per second. Unlike stream_history_add,
// another rate keeps the frames held, the ring growing to the new rate's length when that is longer; only an index
// below the end of the frames added before, or another index_rate, starts the history again. index_rate 0: the index
// counts frames at rate (the lock-in frame's index), and another rate starts the history again too.
void stream_history_add_spaced(StreamHistory* h, int64_t first, int64_t step, double rate, double index_rate,
                               const float* data, uint64_t frames, uint32_t data_channels);
// The time in seconds of a frame's index: index / index_rate, or index / rate for frames that stream_history_add took.
double stream_history_time(const StreamHistory* h, int64_t index);
