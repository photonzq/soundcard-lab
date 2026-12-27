// The recorder of one stream (recorder_core.h), a port of frontend/recorder/core.py.
#include "recorder_core.h"

#include <algorithm>
#include <cerrno>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <filesystem>
#include <system_error>
#ifdef _WIN32
#include <windows.h>
#else
#include <sys/timex.h>
#include <time.h>
#endif

#include "record_files.h"

static const char* kSampleFormat = "float32 little-endian, interleaved, full scale = 1";
static const char* kBlockRecord = "32 bytes: first_index u64, device_position u64, qpc_100ns u64, frames u32, flags u32";

bool rec_init(StreamRecorder* r, StreamViews* v, const std::string& base, int64_t first_index, bool has_stop,
              int64_t stop_index, double queue_seconds, yyjson_mut_val* info, uint64_t max_poll_frames) {
    r->v = v;
    r->rate = v->hdr->sample_rate;
    r->channels = v->hdr->channels;
    r->base = py_path(base);
    r->base_name = path_name(r->base);
    r->first_index = first_index;
    r->has_stop = has_stop;
    r->stop_index = stop_index;
    r->limit_index = INT64_MAX;
    r->trigger_json.clear();
    r->doc = yyjson_mut_doc_new(nullptr);
    r->info = info ? yyjson_mut_val_mut_copy(r->doc, info) : yyjson_mut_obj(r->doc);
    const char* direction = yyjson_mut_get_str(yyjson_mut_obj_get(r->info, "direction"));
    r->track_channel_map = r->channels == 2 && direction != nullptr && std::strcmp(direction, "input") == 0;
    r->initial_channel_map = CHMAP_COUNT;
    r->channel_map_segments.clear();
    r->frame_bytes = static_cast<uint64_t>(r->channels) * 4;
    const double queue_frames = queue_seconds * r->rate;
    if (!r->rate || !r->frame_bytes || !std::isfinite(queue_frames) || queue_frames < 0 ||
        queue_frames >= static_cast<double>(INT64_MAX / r->frame_bytes)) return false;
    r->queue_limit = static_cast<int64_t>(queue_frames) * static_cast<int64_t>(r->frame_bytes);
    r->max_frames = max_poll_frames ? max_poll_frames : r->rate;
    bool ok = reader_init(&r->reader, v, r->max_frames);
    reader_start_at(&r->reader, static_cast<uint64_t>(first_index));
    r->next_index = first_index;
    r->missed.clear();
    r->events.clear();
    r->block_seq = 0;
    r->blocks_lost = 0;
    r->q.clear();
    r->queued_bytes = 0;
    r->written_frames = 0;
    r->ended.clear();
    r->error.clear();
    r->has_error = false;
    r->writer_done = false;
    r->started_utc.clear();
    r->gate = nullptr;
    r->anchors.clear();
    r->sync_state = -1;
    r->first_clock_base = 0;
    r->first_clock_sum = 0.0;
    r->first_clock_n = 0;
    return ok;
}

// ---- time: the engine's packet clock against UTC -----------------------------------------------------------------------

// The block records' clock, computed as the engine computes it (engine/src/platform_*.cpp, plat_monotonic_100ns).
static uint64_t packet_clock_100ns() {
#ifdef _WIN32
    static const uint64_t freq = [] {
        LARGE_INTEGER f;
        QueryPerformanceFrequency(&f);
        return static_cast<uint64_t>(f.QuadPart);
    }();
    LARGE_INTEGER c;
    QueryPerformanceCounter(&c);
    const uint64_t t = static_cast<uint64_t>(c.QuadPart);
    return (t / freq) * 10000000ull + (t % freq) * 10000000ull / freq;
#else
    timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return static_cast<uint64_t>(ts.tv_sec) * 10000000ull + static_cast<uint64_t>(ts.tv_nsec) / 100u;
#endif
}

// Seconds from 1601-01-01 to 1970-01-01: 369 years with 89 leap days.
constexpr uint64_t kUnixEpochFrom1601s = 11644473600ull;

// UTC in 100-ns units since 1601, as the engine reads it (plat_utc_100ns).
static uint64_t utc_now_100ns() {
#ifdef _WIN32
    FILETIME ft;
    GetSystemTimePreciseAsFileTime(&ft);
    return (uint64_t{ft.dwHighDateTime} << 32) | ft.dwLowDateTime;
#else
    timespec ts;
    clock_gettime(CLOCK_REALTIME, &ts);
    return (static_cast<uint64_t>(ts.tv_sec) + kUnixEpochFrom1601s) * 10000000ull +
           static_cast<uint64_t>(ts.tv_nsec) / 100u;
#endif
}

RecTimeAnchor rec_time_anchor() {
    RecTimeAnchor best{0, 0, UINT64_MAX};
    for (int k = 0; k < 5; ++k) {
        const uint64_t t1 = packet_clock_100ns();
        const uint64_t u = utc_now_100ns();
        const uint64_t t2 = packet_clock_100ns();
        const uint64_t half = (t2 - t1 + 1) / 2;
        if (half < best.half_gap_100ns) best = {t1 + (t2 - t1) / 2, u, half};
    }
    return best;
}

void rec_add_anchor(StreamRecorder* r, const RecTimeAnchor& a) {
    std::lock_guard<std::mutex> lock(r->mu);
    r->anchors.push_back(a);
}

// Whether the system keeps its clock synchronized: on Linux from adjtimex (TIME_ERROR or STA_UNSYNC: not
// synchronized); not known on Windows, and not on Android, where an app may not call adjtimex: the seccomp filter of
// every app's process forbids it (AOSP bionic, SECCOMP_BLOCKLIST_APP.TXT, line 33), and the kernel answers the call
// with SIGSYS, which ends the process (framework_plan.md, Section 159.27). The kernel's error estimate (esterror) is
// left out: systemd-timesyncd, Ubuntu's time service, leaves it at 0, which would read as no error.
static void clock_sync(int* state) {
    *state = -1;
#if !defined(_WIN32) && !defined(__ANDROID__)
    struct timex tx = {};
    const int s = adjtimex(&tx);
    if (s < 0) return;
    *state = s == TIME_ERROR || (tx.status & STA_UNSYNC) ? 0 : 1;
#endif
}

// UTC in 100-ns units since 1601 as text, to the microsecond: 2026-12-12T07:43:12.345678Z.
static std::string utc_text_100ns(uint64_t utc) {
    const uint64_t s1601 = utc / 10000000ull;
    if (s1601 < kUnixEpochFrom1601s) return "";
    const time_t t = static_cast<time_t>(s1601 - kUnixEpochFrom1601s);
    struct tm tm = {};
#ifdef _WIN32
    if (gmtime_s(&tm, &t) != 0) return "";
#else
    if (gmtime_r(&t, &tm) == nullptr) return "";
#endif
    char date[32], text[48];
    std::strftime(date, sizeof(date), "%Y-%m-%dT%H:%M:%S", &tm);
    std::snprintf(text, sizeof(text), "%s.%06uZ", date, static_cast<unsigned>((utc % 10000000ull) / 10u));
    return text;
}

// The sidecar's `time`: the clock, the synchronization, the anchors, and the first frame's time on the packet clock and,
// through the anchor nearest to it, in UTC.
static void write_time(yyjson_mut_doc* d, yyjson_mut_val* s, StreamRecorder* r) {
    std::vector<RecTimeAnchor> anchors;
    int sync;
    double sum;
    uint64_t base;
    uint32_t n;
    {
        std::lock_guard<std::mutex> lock(r->mu);
        anchors = r->anchors;
        sync = r->sync_state;
        base = r->first_clock_base;
        sum = r->first_clock_sum;
        n = r->first_clock_n;
    }
    yyjson_mut_val* t = yyjson_mut_obj_add_obj(d, s, "time");
#ifdef _WIN32
    yyjson_mut_obj_add_str(d, t, "clock", "QueryPerformanceCounter");
#else
    yyjson_mut_obj_add_str(d, t, "clock", "CLOCK_MONOTONIC");
#endif
    yyjson_mut_obj_add_str(d, t, "units", "100 ns");
    yyjson_mut_obj_add_str(d, t, "utc_epoch", "1601-01-01T00:00:00Z");
    if (sync < 0) yyjson_mut_obj_add_null(d, t, "synchronized");
    else yyjson_mut_obj_add_bool(d, t, "synchronized", sync == 1);
    yyjson_mut_val* arr = yyjson_mut_obj_add_arr(d, t, "anchors");
    for (const RecTimeAnchor& a : anchors) {
        yyjson_mut_val* row = yyjson_mut_arr_add_arr(d, arr);
        yyjson_mut_arr_add_uint(d, row, a.clock_100ns);
        yyjson_mut_arr_add_uint(d, row, a.utc_100ns);
        yyjson_mut_arr_add_uint(d, row, a.half_gap_100ns);
    }
    if (n == 0 || anchors.empty()) {
        yyjson_mut_obj_add_null(d, t, "first_frame_clock_100ns");
        yyjson_mut_obj_add_null(d, t, "first_frame_utc_100ns");
        yyjson_mut_obj_add_null(d, t, "first_frame_utc");
        yyjson_mut_obj_add_uint(d, t, "first_frame_packets", 0);
        return;
    }
    const int64_t clock = static_cast<int64_t>(base) + static_cast<int64_t>(std::llround(sum / n));
    const RecTimeAnchor* nearest = &anchors[0];
    for (const RecTimeAnchor& a : anchors)
        if (std::llabs(static_cast<int64_t>(a.clock_100ns) - clock) <
            std::llabs(static_cast<int64_t>(nearest->clock_100ns) - clock))
            nearest = &a;
    const uint64_t utc = static_cast<uint64_t>(static_cast<int64_t>(nearest->utc_100ns) +
                                               (clock - static_cast<int64_t>(nearest->clock_100ns)));
    yyjson_mut_obj_add_sint(d, t, "first_frame_clock_100ns", clock);
    yyjson_mut_obj_add_uint(d, t, "first_frame_utc_100ns", utc);
    yyjson_mut_obj_add_strcpy(d, t, "first_frame_utc", utc_text_100ns(utc).c_str());
    yyjson_mut_obj_add_uint(d, t, "first_frame_packets", n);
}

void rec_free(StreamRecorder* r) {
    if (r->writer.joinable()) {
        rec_finish(r, "stopped");
        rec_wait(r);
    }
    reader_free(&r->reader);
    if (r->doc) yyjson_mut_doc_free(r->doc);
    r->doc = nullptr;
    r->info = nullptr;
}

std::string rec_path(const StreamRecorder* r, const char* ext) { return r->base + ext; }

uint64_t rec_frames_missed(StreamRecorder* r) {
    uint64_t n = 0;
    for (size_t i = 1; i < r->missed.size(); i += 2) n += static_cast<uint64_t>(r->missed[i]);
    return n;
}

// ---- the sidecar and the status ---------------------------------------------------------------------------------------

static void event_obj(yyjson_mut_doc* d, yyjson_mut_val* arr, const EventData& e) {
    yyjson_mut_val* o = yyjson_mut_arr_add_obj(d, arr);
    yyjson_mut_obj_add_uint(d, o, "number", e.number);
    yyjson_mut_obj_add_uint(d, o, "code", e.code);
    yyjson_mut_obj_add_str(d, o, "name", e.code >= 1 && e.code <= 24 ? event_name(e.code) : "?");
    yyjson_mut_obj_add_uint(d, o, "stream", e.stream);
    yyjson_mut_obj_add_uint(d, o, "index", e.index);
    yyjson_mut_obj_add_uint(d, o, "session", e.session);
    yyjson_mut_obj_add_uint(d, o, "arg0", e.arg0);
    yyjson_mut_obj_add_uint(d, o, "arg1", e.arg1);
}

static void write_channel_maps(yyjson_mut_doc* d, yyjson_mut_val* sidecar, const StreamRecorder& r, bool ended) {
    if (!r.track_channel_map) return;
    const uint64_t first = static_cast<uint64_t>(r.first_index);
    uint32_t initial = r.initial_channel_map;
    if (ended) {
        const uint64_t end = first + r.written_frames;
        initial = CHMAP_COUNT;
        yyjson_mut_val* segments = yyjson_mut_obj_add_arr(d, sidecar, "channel_map_segments");
        for (const auto& segment : r.channel_map_segments) {
            if (segment.first_index >= end) break;
            if (segment.first_index == first) initial = segment.map;
            yyjson_mut_val* item = yyjson_mut_arr_add_obj(d, segments);
            yyjson_mut_obj_add_uint(d, item, "first_index", segment.first_index);
            yyjson_mut_obj_add_uint(d, item, "frames", std::min(segment.end_index, end) - segment.first_index);
            yyjson_mut_obj_add_str(d, item, "map", kChannelMapNames[segment.map]);
        }
    }
    if (initial < CHMAP_COUNT) yyjson_mut_obj_add_str(d, sidecar, "channel_map", kChannelMapNames[initial]);
    else yyjson_mut_obj_add_null(d, sidecar, "channel_map");
}

static bool write_sidecar(StreamRecorder* r, const char* phase, std::string* err) {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* s = yyjson_mut_obj(d);
    yyjson_mut_obj_add_str(d, s, "phase", phase);
    yyjson_mut_obj_add_strcpy(d, s, "started_utc", r->started_utc.c_str());
    yyjson_mut_obj_add_val(d, s, "stream", yyjson_mut_val_mut_copy(d, r->info));
    yyjson_mut_obj_add_uint(d, s, "sample_rate", r->rate);
    yyjson_mut_obj_add_uint(d, s, "channels", r->channels);
    yyjson_mut_obj_add_str(d, s, "sample_format", kSampleFormat);
    yyjson_mut_obj_add_sint(d, s, "first_index", r->first_index);
    if (r->has_stop) yyjson_mut_obj_add_sint(d, s, "stop_index", r->stop_index);
    else yyjson_mut_obj_add_null(d, s, "stop_index");
    yyjson_mut_val* files = yyjson_mut_obj_add_obj(d, s, "files");
    yyjson_mut_obj_add_strcpy(d, files, "samples", path_name(rec_path(r, ".f32")).c_str());
    yyjson_mut_obj_add_strcpy(d, files, "blocks", path_name(rec_path(r, ".blocks")).c_str());
    yyjson_mut_obj_add_str(d, s, "block_record", kBlockRecord);
    write_time(d, s, r);
    std::string trig;
    {
        std::lock_guard<std::mutex> lock(r->mu);
        trig = r->trigger_json;
    }
    if (!trig.empty()) {  // a recording on a trigger: the event (recording.md, Section 7)
        yyjson_doc* t = yyjson_read(trig.data(), trig.size(), 0);
        if (t != nullptr) yyjson_mut_obj_add_val(d, s, "trigger", yyjson_val_mut_copy(d, yyjson_doc_get_root(t)));
        yyjson_doc_free(t);
    }
    const bool ended = std::strcmp(phase, "ended") == 0;
    write_channel_maps(d, s, *r, ended);
    if (ended) {
        std::lock_guard<std::mutex> lock(r->mu);
        if (r->ended.empty()) yyjson_mut_obj_add_null(d, s, "ended");
        else yyjson_mut_obj_add_strcpy(d, s, "ended", r->ended.c_str());
        yyjson_mut_obj_add_uint(d, s, "frames", r->written_frames);
        yyjson_mut_obj_add_sint(d, s, "last_index", r->first_index + static_cast<int64_t>(r->written_frames));
        yyjson_mut_obj_add_uint(d, s, "frames_missed", rec_frames_missed(r));
        yyjson_mut_val* m = yyjson_mut_obj_add_arr(d, s, "missed");
        for (size_t i = 0; i + 1 < r->missed.size(); i += 2) {
            yyjson_mut_val* pair = yyjson_mut_arr_add_arr(d, m);
            yyjson_mut_arr_add_sint(d, pair, r->missed[i]);
            yyjson_mut_arr_add_sint(d, pair, r->missed[i + 1]);
        }
        yyjson_mut_obj_add_uint(d, s, "block_records_lost", r->blocks_lost);
        yyjson_mut_val* ev = yyjson_mut_obj_add_arr(d, s, "events");
        for (const EventData& e : r->events) event_obj(d, ev, e);
        if (r->has_error) yyjson_mut_obj_add_strcpy(d, s, "error", r->error.c_str());
        else yyjson_mut_obj_add_null(d, s, "error");
    }
    std::string text = py_json(s, 1);
    yyjson_mut_doc_free(d);
    // Written to a temporary file and renamed, so that a reader never sees half a sidecar.
    std::string tmp = rec_path(r, ".json.tmp");
    if (!write_text(tmp, text, err)) return false;
    return replace_file(tmp, rec_path(r, ".json"), err);
}

yyjson_mut_val* rec_status(StreamRecorder* r, yyjson_mut_doc* d) {
    std::lock_guard<std::mutex> lock(r->mu);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    yyjson_mut_obj_add_strcpy(d, o, "file", r->base_name.c_str());
    yyjson_mut_obj_add_uint(d, o, "frames", r->written_frames);
    yyjson_mut_obj_add_sint(d, o, "next_index", r->next_index);
    yyjson_mut_obj_add_uint(d, o, "frames_missed", rec_frames_missed(r));
    yyjson_mut_obj_add_real(d, o, "queue_seconds",
                            static_cast<double>(r->queued_bytes) / static_cast<double>(r->frame_bytes) / r->rate);
    if (r->ended.empty()) yyjson_mut_obj_add_null(d, o, "ended");
    else yyjson_mut_obj_add_strcpy(d, o, "ended", r->ended.c_str());
    if (r->has_error) yyjson_mut_obj_add_strcpy(d, o, "error", r->error.c_str());
    else yyjson_mut_obj_add_null(d, o, "error");
    return o;
}

// ---- the writer thread ------------------------------------------------------------------------------------------------

static std::string write_error_text(int e) {
    // Python's text of the exception: its type and its message ("OSError: [Errno 28] No space left on device").
    char buf[160];
    std::snprintf(buf, sizeof(buf), "OSError: [Errno %d] %s", e, std::strerror(e));
    return buf;
}

static void track_written_blocks(StreamRecorder* r, const std::string& data) {
    if (!r->track_channel_map) return;
    auto& segments = r->channel_map_segments;
    for (size_t i = 0; i < data.size(); i += sizeof(BlockRecord)) {
        BlockRecord block;
        std::memcpy(&block, data.data() + i, sizeof(block));
        const uint32_t map = block_channel_map(block.flags);
        const uint64_t first = std::max(block.first_index, static_cast<uint64_t>(r->first_index));
        const uint64_t end = block.first_index + block.frames;
        if (map == CHMAP_COUNT || first >= end) continue;
        if (!segments.empty() && segments.back().end_index == first && segments.back().map == map) {
            segments.back().end_index = end;
        } else {
            segments.push_back({first, end, map});
        }
    }
}

static void write_loop(StreamRecorder* r) {
    if (r->gate != nullptr)  // checks: a disk that stalls before the files are opened
        while (!r->gate->load()) std::this_thread::sleep_for(std::chrono::milliseconds(1));
    std::string err;
    std::FILE* fs = r->samples;
    std::FILE* fb = r->blocks;
    bool failed = false;
    while (!failed) {
        RecItem it;
        {
            std::unique_lock<std::mutex> lock(r->mu);
            r->cv.wait(lock, [r] { return !r->q.empty(); });
            it = std::move(r->q.front());
            r->q.pop_front();
        }
        if (it.kind == REC_END) break;
        std::FILE* f = it.kind == REC_FRAMES ? fs : fb;
        if (!it.data.empty() && std::fwrite(it.data.data(), 1, it.data.size(), f) != it.data.size()) {
            err = write_error_text(errno);
            failed = true;
        }
        if (!failed && it.kind == REC_BLOCKS) track_written_blocks(r, it.data);
        std::lock_guard<std::mutex> lock(r->mu);
        if (!failed && it.kind == REC_FRAMES) r->written_frames += it.data.size() / r->frame_bytes;
        r->queued_bytes -= static_cast<int64_t>(it.data.size());
    }
    if (fs != nullptr && std::fclose(fs) != 0 && !failed) {
        err = write_error_text(errno);
        failed = true;
    }
    if (fb != nullptr && std::fclose(fb) != 0 && !failed) {
        err = write_error_text(errno);
        failed = true;
    }
    if (failed) {  // a failing disk, or a file at its file system's limit: the copy step sees it through the status
        // What reached the sample file is a prefix of the frames written, which may end inside a frame (FAT32 stops a
        // file at 4 GiB - 1 byte) or reach past the frames counted (part of the write that failed). The file keeps its
        // whole frames and the sidecar counts exactly those, so that the file, the sidecar and an export agree.
        std::error_code ec;
        const std::filesystem::path path = fs_path(rec_path(r, ".f32"));
        const uint64_t size = std::filesystem::file_size(path, ec);
        uint64_t whole = 0;
        if (!ec) {
            whole = size / r->frame_bytes;
            if (whole * r->frame_bytes != size) std::filesystem::resize_file(path, whole * r->frame_bytes, ec);
        }
        std::lock_guard<std::mutex> lock(r->mu);
        if (!ec) r->written_frames = whole;
        r->error = err;
        r->has_error = true;
        r->ended = "write error";
    }
    rec_add_anchor(r, rec_time_anchor());  // the end's anchor
    std::string serr;
    if (!write_sidecar(r, "ended", &serr) && !failed) {
        std::lock_guard<std::mutex> lock(r->mu);
        r->error = "OSError: " + serr;
        r->has_error = true;
        r->ended = "write error";
    }
    std::lock_guard<std::mutex> lock(r->mu);
    r->writer_done = true;  // the last thing it does: joining it no longer waits (rec_writer_done)
}

// ---- the copy step ----------------------------------------------------------------------------------------------------

// The sequence number of the newest block record that starts at or before the first index, as far back as the block
// ring still holds.
static uint64_t first_block_seq(StreamRecorder* r) {
    const BlockRing* b = &r->v->blocks;
    uint64_t c = b->count->load(std::memory_order_acquire);
    uint64_t oldest = c + 1 > b->capacity ? c + 1 - b->capacity : 0;
    uint64_t seq = c;
    while (seq > oldest) {
        BlockRecord rec = b->recs[(seq - 1) & b->mask];
        --seq;
        if (static_cast<int64_t>(rec.first_index) <= r->first_index) break;
    }
    return seq;
}

static void put(StreamRecorder* r, int kind, std::string&& data) {
    std::lock_guard<std::mutex> lock(r->mu);
    r->queued_bytes += static_cast<int64_t>(data.size());
    r->q.push_back(RecItem{kind, std::move(data)});
    r->cv.notify_all();
}

static void copy_blocks(StreamRecorder* r) {
    const BlockRing* b = &r->v->blocks;
    uint64_t c = b->count->load(std::memory_order_acquire);
    uint64_t oldest = c + 1 > b->capacity ? c + 1 - b->capacity : 0;
    uint64_t lost = 0;
    if (r->block_seq < oldest) {
        lost += oldest - r->block_seq;
        r->block_seq = oldest;
    }
    if (c <= r->block_seq) return;
    std::vector<BlockRecord> recs(static_cast<size_t>(c - r->block_seq));
    for (uint64_t s = r->block_seq; s < c; ++s) recs[static_cast<size_t>(s - r->block_seq)] = b->recs[s & b->mask];
    std::atomic_thread_fence(std::memory_order_acquire);
    uint64_t c2 = b->count->load(std::memory_order_relaxed);
    uint64_t oldest2 = c2 + 1 > b->capacity ? c2 + 1 - b->capacity : 0;
    size_t start = 0;
    if (r->block_seq < oldest2) {  // overwritten during the copy: drop those
        const uint64_t drop = std::min(oldest2, c) - r->block_seq;
        lost += drop;
        start = drop < recs.size() ? static_cast<size_t>(drop) : recs.size();
    }
    const uint64_t seq0 = c - recs.size();  // the sequence number of recs[0]
    uint64_t next_seq = c;
    if (lost) {
        std::lock_guard<std::mutex> lock(r->mu);
        r->blocks_lost += lost;
    }
    // Keep the records whose frames overlap the span, and the records of no frames (a dropped repeat or stale packet)
    // inside it.
    std::string out;
    // The first frame's time on the packet clock: each of the first kFirstPackets packets that carry a time gives it as
    // its own time less its frames from the first frame at the nominal rate, and the mean of them is kept (a hundred
    // packets of 10 ms: the packets' scatter falls tenfold, while 19 ppm of rate error over that second adds 10 us).
    constexpr uint32_t kFirstPackets = 100;
    uint32_t n = 0;
    double sum = 0.0;
    uint64_t base;
    {
        std::lock_guard<std::mutex> lock(r->mu);
        n = r->first_clock_n;
        base = r->first_clock_base;
    }
    const uint32_t n0 = n;
    for (size_t i = start; i < recs.size(); ++i) {
        int64_t fi = static_cast<int64_t>(recs[i].first_index), fr = recs[i].frames;
        if (fi >= r->limit_index) {  // past an event's end as it stands: taken at a later poll if the end moves
            next_seq = seq0 + i;
            break;
        }
        bool keep = fr > 0 ? fi + fr > r->first_index : fi >= r->first_index;
        if (r->has_stop) keep = keep && fi < r->stop_index;
        if (keep) out.append(reinterpret_cast<const char*>(&recs[i]), sizeof(BlockRecord));
        if (keep && fr > 0 && recs[i].qpc_100ns != 0 && !(recs[i].flags & BLK_GAP) && n < kFirstPackets) {
            const double t = static_cast<double>(recs[i].qpc_100ns) -
                             static_cast<double>(fi - r->first_index) * 1e7 / static_cast<double>(r->rate);
            if (n == 0) base = static_cast<uint64_t>(std::llround(t));
            sum += t - static_cast<double>(base);
            ++n;
        }
    }
    r->block_seq = next_seq;
    if (n != n0) {
        std::lock_guard<std::mutex> lock(r->mu);
        r->first_clock_base = base;
        r->first_clock_sum += sum;
        r->first_clock_n = n;
    }
    if (!out.empty()) put(r, REC_BLOCKS, std::move(out));
}

static uint32_t map_at_start(StreamRecorder* r) {
    const uint64_t first = static_cast<uint64_t>(r->first_index);
    if (first >= r->v->ring.counts->write_count.load(std::memory_order_acquire)) return CHMAP_COUNT;
    bool complete;
    const auto count = blocks_copy_since(&r->v->blocks, first, r->reader.recs, r->reader.recs_cap, &complete);
    for (uint64_t i = 0; i < count; ++i) {
        const BlockRecord& block = r->reader.recs[i];
        if (block.first_index <= first && first - block.first_index < block.frames)
            return block_channel_map(block.flags);
    }
    return CHMAP_COUNT;
}

static std::FILE* create_new(const std::string& path) {
#ifdef _WIN32
    return _wfopen(fs_path(path).c_str(), L"wbx");
#else
    return std::fopen(path.c_str(), "wbx");
#endif
}

bool rec_start(StreamRecorder* r, std::string* err) {
    if (!make_dirs(path_parent(r->base), err)) return false;
    const auto samples = rec_path(r, ".f32");
    const auto blocks = rec_path(r, ".blocks");
    if (path_exists(rec_path(r, ".json")) || path_exists(rec_path(r, ".wav")) || path_exists(rec_path(r, ".h5"))) {
        *err = r->base_name + " already exists";
        return false;
    }
    // Claim the sample path exclusively before publishing the sidecar so two recorder processes cannot overwrite it.
    r->samples = create_new(samples);
    if (!r->samples) {
        *err = samples + ": " + write_error_text(errno);
        return false;
    }
    r->blocks = create_new(blocks);
    if (!r->blocks) {
        *err = blocks + ": " + write_error_text(errno);
        std::fclose(r->samples);
        path_unlink(samples);
        return false;
    }
    r->started_utc = utc_time_text("%Y-%m-%dT%H:%M:%SZ");
    clock_sync(&r->sync_state);
    rec_add_anchor(r, rec_time_anchor());  // the start's anchor
    r->block_seq = first_block_seq(r);
    if (r->track_channel_map) r->initial_channel_map = map_at_start(r);
    if (!write_sidecar(r, "recording", err)) {
        std::fclose(r->samples);
        std::fclose(r->blocks);
        path_unlink(samples);
        path_unlink(blocks);
        path_unlink(rec_path(r, ".json.tmp"));
        return false;
    }
    r->writer = std::thread(write_loop, r);
    return true;
}

bool rec_ended(StreamRecorder* r) {
    std::lock_guard<std::mutex> lock(r->mu);
    return !r->ended.empty();
}

bool rec_poll(StreamRecorder* r) {
    const int64_t poll_start = r->next_index;
    while ((!r->has_stop || r->next_index < r->stop_index) && r->next_index < r->limit_index) {
        {
            std::lock_guard<std::mutex> lock(r->mu);
            if (!r->ended.empty()) return false;
            if (r->queued_bytes > r->queue_limit) {
                if (r->next_index == poll_start) return true;  // let the disk catch up without queuing more blocks
                break;  // queue the metadata for the samples already copied, even if Stop comes before the next poll
            }
        }
        uint64_t nmax = r->max_frames;
        if (r->has_stop) nmax = std::min(nmax, static_cast<uint64_t>(r->stop_index - r->next_index));
        nmax = std::min(nmax, static_cast<uint64_t>(r->limit_index - r->next_index));
        // The file needs every raw frame, including frames marked as gaps by the engine. Block metadata is copied
        // separately. When the ring overtakes us, catch up a buffer at a time with zeros, keeping the queue bounded.
        const LossyCopy copy = ring_copy_lossy(&r->v->ring, static_cast<uint64_t>(r->next_index), nmax,
                                               r->v->hdr->largest_write_frames, r->reader.buf);
        const bool missed = copy.missed > 0;
        const uint64_t n = missed ? std::min(nmax, copy.missed) : copy.frames;
        if (n == 0) break;
        const auto bytes = static_cast<size_t>(n * r->frame_bytes);
        std::string data = missed ? std::string(bytes, '\0')
                                  : std::string(reinterpret_cast<const char*>(r->reader.buf), bytes);
        {
            std::lock_guard<std::mutex> lock(r->mu);
            if (missed) {
                auto& ranges = r->missed;
                if (ranges.size() >= 2 && ranges[ranges.size() - 2] + ranges.back() == r->next_index)
                    ranges.back() += static_cast<int64_t>(n);
                else {
                    ranges.push_back(r->next_index);
                    ranges.push_back(static_cast<int64_t>(n));
                }
            }
            r->next_index += static_cast<int64_t>(n);
        }
        put(r, REC_FRAMES, std::move(data));
        if (!missed && n < nmax) break;
    }
    copy_blocks(r);
    if (r->has_stop && r->next_index >= r->stop_index) {
        rec_finish(r, "complete");
        return false;
    }
    return true;
}

void rec_set_trigger_info(StreamRecorder* r, const std::string& json) {
    std::lock_guard<std::mutex> lock(r->mu);
    r->trigger_json = json;
}

void rec_add_events(StreamRecorder* r, const std::vector<EventData>& events) {
    std::lock_guard<std::mutex> lock(r->mu);
    r->events.insert(r->events.end(), events.begin(), events.end());
}

void rec_finish(StreamRecorder* r, const char* how) {
    std::lock_guard<std::mutex> lock(r->mu);
    if (!r->ended.empty()) return;
    r->ended = how;
    r->q.push_back(RecItem{REC_END, std::string()});
    r->cv.notify_all();
}

void rec_wait(StreamRecorder* r) {
    if (r->writer.joinable()) r->writer.join();
}

bool rec_writer_done(StreamRecorder* r) {
    if (!r->writer.joinable()) return true;
    std::lock_guard<std::mutex> lock(r->mu);
    return r->writer_done;
}
