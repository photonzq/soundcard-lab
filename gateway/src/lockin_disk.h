// The lock-in stream's history behind the Lock-in page's Save CSV, kept on disk (framework_plan.md, Section 53;
// interfaces.md, Section 8.2): up to 1000 hours, 10 by default, in segment files of a folder `lockin_history` in the
// data folder, so that a long history does not take the gateway's memory.
//
// Each segment file holds blocks, one per batch of the stream that the lock-in part reads: a 32-byte header (the
// magic "LKH1", the frames, the stream index of the first frame, the output rate, the mask of the demodulators that
// were on, bit j for demodulator j + 1, and the values per frame) and then, frame by frame, X and Y of each demodulator
// in the mask, in the order of the bits, as 32-bit floats. A segment holds at most an hour of the stream, or a tenth of
// the length kept when that is shorter; whole segments older than the length kept are deleted. A change of the output
// rate, an index that goes back (a new lock-in stream), a change of the data folder and Clear start the history again.
// Files of an earlier run are deleted when the history is first used.
//
// Every function is called with the gateway's lock (G->mu) held, except lkd_write_rows, which reads the files of a
// view taken under the lock; while a view is out, deletions wait until lkd_release.
#pragma once

#include <cstdint>
#include <cstdio>
#include <functional>
#include <string>
#include <vector>

constexpr int kLockinDiskDemods = 8;

struct LockinDiskSegment {
    std::string path;
    int64_t first = 0;     // the stream index of its first frame
    int64_t end = 0;       // the index after its last frame
    uint64_t frames = 0;   // frames written
    uint64_t bytes = 0;    // bytes written
    uint32_t mask = 0;     // the demodulators on in any of its blocks
};

struct LockinDisk {
    bool enabled = false;      // off in the check programs unless they switch it on (files_lockin_disk_enable)
    std::string dir;           // the folder of the segments; empty until the first frames
    double seconds = 36000.0;  // the length kept
    double rate = 0.0;         // the output rate; 0 until known
    bool has_end = false;
    int64_t end = 0;           // the index after the newest frame written
    std::vector<LockinDiskSegment> segs;
    std::FILE* cur = nullptr;  // the newest segment, open for appending
    uint64_t next_file = 1;
    int readers = 0;           // views out (lkd_view without lkd_release)
    std::vector<std::string> doomed;  // files to delete once no view is out
    std::string error;         // why the history is not being written, or empty
};

// A view of the history for one CSV: the segments as they are now, the first index kept, the rate.
struct LockinDiskView {
    std::vector<LockinDiskSegment> segs;
    int64_t cutoff = 0;  // frames before it are older than the length kept
    double rate = 0.0;
    uint32_t mask = 0;   // the demodulators on in any segment of the view
    int64_t first = 0, last = 0;
    uint64_t frames = 0;
};

void lkd_set_seconds(LockinDisk* h, double seconds);
// Append frames first .. first + frames - 1 of the lock-in stream (frames x channels, frame-major; channels 2j and
// 2j + 1 are X and Y of demodulator j + 1), the demodulators in `mask` written. folder is the data folder.
void lkd_add(LockinDisk* h, const std::string& folder, int64_t first, double rate, const float* data, uint64_t frames,
             uint32_t channels, uint32_t mask);
void lkd_clear(LockinDisk* h);
// The frames kept and the bytes on disk.
uint64_t lkd_frames(const LockinDisk* h);
uint64_t lkd_bytes(const LockinDisk* h);
// Take a view (false when nothing is kept); the files are flushed first. Call lkd_release when done with it.
bool lkd_view(LockinDisk* h, LockinDiskView* v);
void lkd_release(LockinDisk* h);
// The CSV rows of a view, for the demodulators in `columns` (0-based), written in pieces to `sink`: the time
// (index / rate), then X and Y of each column, empty where that demodulator was off. False if a file could not be
// read or the sink refused (the client went away).
bool lkd_write_rows(const LockinDiskView& v, const std::vector<int>& columns,
                    const std::function<bool(const std::string&)>& sink);
