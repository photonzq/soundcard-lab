// The recorder of one stream (a port of frontend/recorder/core.py; notes/framework/recording.md, Sections 3.3, 5 and
// 6): a copy step that reads the stream's ring and block records as a reader the engine does not wait for, a queue in
// RAM, and a writer thread that writes three files:
//
// - `<base>.f32`: the interleaved 32-bit float frames, little-endian; frame k of the file is engine index first + k;
// - `<base>.blocks`: the stream's 32-byte block records (framework_plan.md, Section 5) whose frames overlap the span;
// - `<base>.json`: the sidecar: stream, device, format, the first index and its time, the frames missed and filled with
//   zeros, the events of the span, and at the end the last index and how the recording ended.
//
// Frames the reader could not copy in time (overwritten in the ring) are written as zeros, and their index range is
// listed in the sidecar, so the file's time line never shifts. The copy step never waits for the disk: when the queue
// holds more than its limit it copies nothing until the writer has caught up, and the ring's own slack then applies.
// The frames are read with the engine's own reader (engine/src/stream_reader.h), the block records from the engine's
// block ring (block_log.h).
#pragma once

#include <atomic>
#include <condition_variable>
#include <cstdio>
#include <cstdint>
#include <deque>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

#include "events.h"
#include "shm_layout.h"
#include "stream_reader.h"
#include "yyjson.h"

enum RecItemKind { REC_FRAMES = 0, REC_BLOCKS = 1, REC_END = 2 };

struct RecItem {
    int kind;
    std::string data;
};

// The engine's packet clock and UTC read together (interfaces.md, Section 15.5, `time`): the clock of the block records'
// qpc_100ns (engine/src/platform_*.cpp, plat_monotonic_100ns: CLOCK_MONOTONIC on Linux, the performance counter on
// Windows) and UTC (plat_utc_100ns: since 1601-01-01, as a Windows FILETIME), both in 100-ns units, the clock's reading
// taken as the middle of two reads around the UTC read, and half the time between those two.
struct RecTimeAnchor {
    uint64_t clock_100ns, utc_100ns, half_gap_100ns;
};

struct RecordedChannelMap {
    uint64_t first_index;
    uint64_t end_index;  // exclusive
    uint32_t map;
};

struct StreamRecorder {
    StreamViews* v;
    uint32_t rate, channels;
    std::string base;  // the files' path without their extension (the base name may itself contain dots)
    std::string base_name;
    int64_t first_index;
    bool has_stop;
    int64_t stop_index;  // exclusive, when has_stop
    // A recording on a trigger (recording.md, Section 7): the copy goes up to this index (exclusive) and waits there,
    // without ending, while the event's end may still move; INT64_MAX for none. The block records past it wait too.
    int64_t limit_index;
    yyjson_mut_doc* doc;
    yyjson_mut_val* info;  // the sidecar's "stream" (record.py's stream_info), in doc
    uint64_t frame_bytes;
    int64_t queue_limit;  // bytes
    StreamReader reader;
    uint64_t max_frames;  // frames per poll of the reader
    int64_t next_index;   // the next frame the file expects
    std::vector<int64_t> missed;  // pairs: first index, frames filled with zeros
    std::vector<EventData> events;
    uint64_t block_seq;  // the next block record to copy
    uint64_t blocks_lost;
    bool track_channel_map;
    uint32_t initial_channel_map;
    std::vector<RecordedChannelMap> channel_map_segments;  // built by the writer from the blocks it writes

    std::mutex mu;  // the queue, the counts the writer changes, the end and the error
    std::condition_variable cv;
    std::deque<RecItem> q;
    int64_t queued_bytes;
    uint64_t written_frames;
    std::string ended;  // how the recording ended, "" until it has
    std::string error;  // "" when there is none
    bool has_error;
    bool writer_done;   // the writer thread has closed the files and written the last sidecar
    std::FILE* samples = nullptr;
    std::FILE* blocks = nullptr;
    std::thread writer;
    std::string started_utc;
    std::atomic<bool>* gate;  // checks only: a disk that stalls; the writer waits until it is true
    // the sidecar's time (under mu): the anchors, the system's synchronization at the start (1 yes, 0 no, -1 not
    // known), and the first frame's time on the packet clock as the mean over the first packets that carry a time
    // (first_clock_base plus the mean of their offsets from it)
    std::vector<RecTimeAnchor> anchors;
    int sync_state;
    uint64_t first_clock_base;
    double first_clock_sum;
    uint32_t first_clock_n;
    std::string trigger_json;  // (under mu) the sidecar's `trigger` object as JSON text, "" for none
};

// One anchor: the best of five reads, the one whose clock reads lie closest together.
RecTimeAnchor rec_time_anchor();
// Add an anchor to the recording's sidecar (the recorder adds one every 60 s; rec_start and the end add their own).
void rec_add_anchor(StreamRecorder* r, const RecTimeAnchor& a);

// A recorder of the stream from first_index (inclusive) to stop_index (exclusive; has_stop false: until rec_finish).
// info is copied; max_poll_frames 0 means the stream's rate.
bool rec_init(StreamRecorder* r, StreamViews* v, const std::string& base, int64_t first_index, bool has_stop,
              int64_t stop_index, double queue_seconds, yyjson_mut_val* info, uint64_t max_poll_frames);
void rec_free(StreamRecorder* r);
// The file of this recording with extension `ext`.
std::string rec_path(const StreamRecorder* r, const char* ext);
// Write the first sidecar and start the writer thread; false with the error's text in *err if the sidecar could not be
// written (record.py then ends with that error).
bool rec_start(StreamRecorder* r, std::string* err);
// Copy what is new; true while the recording goes on.
bool rec_poll(StreamRecorder* r);
void rec_add_events(StreamRecorder* r, const std::vector<EventData>& events);
// The sidecar's `trigger` object (interfaces.md, Section 15.5) as JSON text, written with the next sidecar: the start's
// and the end's.
void rec_set_trigger_info(StreamRecorder* r, const std::string& json);
// End the recording: the writer drains the queue, closes the files and completes the sidecar.
void rec_finish(StreamRecorder* r, const char* how);
bool rec_ended(StreamRecorder* r);
// Wait for the writer to drain and close the files.
void rec_wait(StreamRecorder* r);
// True once the writer has finished (or never started), so that rec_wait returns at once: the armed recorder joins a
// finished event's writers only then, instead of waiting while it drains its queue (race_audit.md, RACE-7).
bool rec_writer_done(StreamRecorder* r);
// The status record.py writes once a second: file, frames, next_index, frames_missed, queue_seconds, ended, error.
yyjson_mut_val* rec_status(StreamRecorder* r, yyjson_mut_doc* d);
uint64_t rec_frames_missed(StreamRecorder* r);
