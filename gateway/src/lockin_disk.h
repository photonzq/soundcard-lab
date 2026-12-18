// The lock-in stream's history behind the Lock-in page's Save CSV, kept on disk (framework_plan.md, Section 54;
// interfaces.md, Section 8.2): up to 1000 hours, 10 by default, in segment files of a folder `lockin_history` in the
// data folder, so that a long history does not take the gateway's memory.
//
// The frames come as the memory history takes them (stream_history_add_spaced): at indices first, first + step, ...
// of a time base of index_rate indices per second (by capture index: step D and the capture rate; index_rate 0: the
// lock-in frame's index at the output rate), the time of a frame being its index over index_rate (or over the rate).
// They are gathered in memory into blocks of up to 10 s (or a tenth of the length kept), each written to the newest
// segment as a 48-byte header (the magic "LKH2", the frames, the index of the first frame, the step, the output rate,
// the index rate, the mask of the demodulators and PLLs with values, bit j for demodulator j + 1 and bit 8 + p for PLL
// p + 1, and the values per frame) and then, frame by frame, X and Y of each demodulator in the mask, in the order of
// the bits, then the four values of each PLL in the mask (its frequency as two 32-bit parts, its lock, its phase error;
// framework_plan.md, Section 92), as 32-bit floats (NaN where a demodulator or a PLL had no value). "LKH1", the layout
// before the PLLs, is not read: an earlier run's files are deleted when the history is first used. A batch with another step or rate, a gap in the indices, or a demodulator with values
// that the block does not hold begins a new block. A segment spans at most an hour of the time base, or a tenth of the
// length kept when that is shorter; whole segments older than the length kept are deleted. As in the memory history,
// another output rate keeps the history; an index below the end of the frames before, another index rate, or another
// output rate by the lock-in frame's index start it again, and so do a change of the data folder and Clear. Files of an
// earlier run are deleted when the history is first used.
//
// Every function is called with the gateway's lock (G->mu) held, except lkd_scan and lkd_write_rows, which read the
// files of a view taken under the lock; while a view is out, deletions wait until lkd_release.
#pragma once

#include <cstdint>
#include <cstdio>
#include <functional>
#include <string>
#include <vector>

constexpr int kLockinDiskDemods = 8;
constexpr int kLockinDiskPlls = 2;

struct LockinDiskBlock {
    int64_t first = 0;    // the index of its first frame
    int64_t step = 1;     // indices between its frames
    uint64_t frames = 0;
};

struct LockinDiskSegment {
    std::string path;
    int64_t first = 0;     // the index of its first frame
    int64_t last = 0;      // the index of its last frame
    uint64_t frames = 0;   // frames written
    uint64_t bytes = 0;    // bytes written
    std::vector<LockinDiskBlock> blocks;  // for counting the frames within the length kept
};

struct LockinDisk {
    bool enabled = false;      // off in the check programs unless they switch it on (files_lockin_disk_enable)
    bool recording = false;    // the page's Start saving / Stop saving, off at the start (plan Section 56)
    std::string dir;           // the folder of the segments; empty until the first frames
    double seconds = 36000.0;  // the length kept
    double rate = 0.0;         // the newest frames' output rate; 0 until known
    double index_rate = 0.0;   // indices per second (0: the index counts frames at the rate)
    bool has_end = false;
    int64_t end = 0;           // the index after the newest frame, written or gathered
    std::vector<LockinDiskSegment> segs;
    std::FILE* cur = nullptr;  // the newest segment, open for appending
    uint64_t next_file = 1;
    // the block being gathered, not yet written
    LockinDiskBlock pend;
    double pend_rate = 0.0;
    uint32_t pend_mask = 0;
    std::vector<float> pend_values;
    int readers = 0;           // views out (lkd_view without lkd_release)
    std::vector<std::string> doomed;  // files to delete once no view is out
    std::string error;         // why the history is not being written, or empty
};

// A view of the history for one CSV: the files and bytes as they are now, and what the header needs.
struct LockinDiskView {
    std::vector<std::string> paths;
    std::vector<uint64_t> bytes;   // the bytes of each file the view takes; later blocks are the next CSV's
    int64_t cutoff = 0;            // frames before this index are older than the length kept
    double rate = 0.0;             // the newest frames' output rate
    double index_rate = 0.0;
    double per_s = 0.0;            // indices per second: index_rate, or the rate when that is 0
};

// What the first pass over a view finds: the frames within the length kept, their first and last index, and for each
// demodulator the first and last index at which its X has a value (has false when it has none).
struct LockinDiskScan {
    uint64_t frames = 0;
    int64_t first = 0, last = 0;
    bool has[kLockinDiskDemods] = {};
    int64_t first_at[kLockinDiskDemods] = {}, last_at[kLockinDiskDemods] = {};
    // and for each PLL the first and last index at which its frequency has a value
    bool pll_has[kLockinDiskPlls] = {};
    int64_t pll_first_at[kLockinDiskPlls] = {}, pll_last_at[kLockinDiskPlls] = {};
};

void lkd_set_seconds(LockinDisk* h, double seconds);
// Append frames at indices first, first + step, ... of the lock-in stream (frames x channels, frame-major; channels 2j
// and 2j + 1 are X and Y of demodulator j + 1, channels 16 + 4p to 19 + 4p the four values of PLL p + 1), as
// stream_history_add_spaced takes them. folder is the data folder.
void lkd_add(LockinDisk* h, const std::string& folder, int64_t first, int64_t step, double rate, double index_rate,
             const float* data, uint64_t frames, uint32_t channels);
void lkd_clear(LockinDisk* h);
// Start or stop saving (plan Section 56). Stopping writes the block being gathered and keeps the files for Save CSV;
// starting again appends to them, a gap in the indices where the stream ran unsaved, unless the rules above start the
// history again (a new capture, another index rate, another folder).
void lkd_set_recording(LockinDisk* h, bool on);
// The frames within the length kept (gathered ones included) and the bytes on disk.
uint64_t lkd_frames(const LockinDisk* h);
uint64_t lkd_bytes(const LockinDisk* h);
// Take a view (false when nothing is kept); the block being gathered is written and the files flushed first. Call
// lkd_release when done with it.
bool lkd_view(LockinDisk* h, LockinDiskView* v);
void lkd_release(LockinDisk* h);
// A column's calibration for the CSV (calexport.cpp, lockin_stream): X + jY times the demodulator's factor h gives the
// columns X_V and Y_V, after all the others.
struct LockinDiskCal {
    bool has = false;
    double re = 0.0, im = 0.0;
};

// The first pass: false if a file could not be read.
bool lkd_scan(const LockinDiskView& v, LockinDiskScan* out);
// The CSV rows of a view, for the demodulators in `columns` (0-based), written in pieces to `sink`: the time (index /
// per_s), then X and Y of each column, empty where it has no value, then X_V and Y_V of each column with a factor in
// `cal` (one entry per column, or none), as the memory trace's download writes them. f32: the values in the shortest
// digits of their 32-bit value (plan Section 54.7), as for a trace without calibrated columns; otherwise in full.
// False if a file could not be read or the sink refused (the client went away).
// Each frame within the length kept at which demodulator `demod` (0-based) has a value, in order: its index and its X
// and Y. fn returns false to stop. False if a file could not be read or fn stopped (plan Section 57: the Impedance
// spot CSV).
bool lkd_each_frame(const LockinDiskView& v, int demod, const std::function<bool(int64_t, float, float)>& fn);
// After X and Y of the columns come, for each PLL in `plls` (0-based), its frequency (the sum of its two parts, in full
// digits), its lock and its phase error, empty where it has no value; then the calibrated columns.
bool lkd_write_rows(const LockinDiskView& v, const std::vector<int>& columns, const std::vector<int>& plls,
                    const std::vector<LockinDiskCal>& cal, bool f32,
                    const std::function<bool(const std::string&)>& sink);
