"""The recording sidecar's `time` (interfaces.md, Section 15.5): anchors that pair the engine's packet clock with UTC
(at the start, every 60 s and at the end), the clock's synchronization where the system says, and the first frame's
time on the packet clock and in UTC. Run from the repository's root."""
from pathlib import Path


def patch(path, pairs):
    p = Path(path); raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for o, n in pairs:
        assert s.count(o) == 1, (path, s.count(o), o[:80]); s = s.replace(o, n)
    p.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", path)


patch("gateway/recorder/recorder_core.h", [
("""struct RecordedChannelMap {""",
 """// The engine's packet clock and UTC read together (interfaces.md, Section 15.5, `time`): the clock of the block records'
// qpc_100ns (engine/src/platform_*.cpp, plat_monotonic_100ns: CLOCK_MONOTONIC on Linux, the performance counter on
// Windows) and UTC (plat_utc_100ns: since 1601-01-01, as a Windows FILETIME), both in 100-ns units, the clock's reading
// taken as the middle of two reads around the UTC read, and half the time between those two.
struct RecTimeAnchor {
    uint64_t clock_100ns, utc_100ns, half_gap_100ns;
};

struct RecordedChannelMap {"""),
("""    std::string started_utc;
    std::atomic<bool>* gate;  // checks only: a disk that stalls; the writer waits until it is true
};""",
 """    std::string started_utc;
    std::atomic<bool>* gate;  // checks only: a disk that stalls; the writer waits until it is true
    // the sidecar's time (under mu): the anchors, the system's synchronization at the start (1 yes, 0 no, -1 not known)
    // and its estimated error (microseconds, < 0 not known), and the first frame's time on the packet clock as the
    // mean over the first packets that carry a time (first_clock_base plus the mean of their offsets from it)
    std::vector<RecTimeAnchor> anchors;
    int sync_state;
    double sync_error_us;
    uint64_t first_clock_base;
    double first_clock_sum;
    uint32_t first_clock_n;
};

// One anchor: the best of five reads, the one whose clock reads lie closest together.
RecTimeAnchor rec_time_anchor();
// Add an anchor to the recording's sidecar (the recorder adds one every 60 s; rec_start and the end add their own).
void rec_add_anchor(StreamRecorder* r, const RecTimeAnchor& a);"""),
])

patch("gateway/recorder/recorder_core.cpp", [
("""#include <cstring>
#include <filesystem>
#include <system_error>
""", """#include <cstring>
#include <ctime>
#include <filesystem>
#include <system_error>
#ifdef _WIN32
#include <windows.h>
#else
#include <sys/timex.h>
#include <time.h>
#endif
"""),
("""    r->started_utc.clear();
    r->gate = nullptr;
    return ok;
}""", """    r->started_utc.clear();
    r->gate = nullptr;
    r->anchors.clear();
    r->sync_state = -1;
    r->sync_error_us = -1.0;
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

// Whether the system keeps its clock synchronized, and the kernel's estimate of its error: on Linux from adjtimex
// (TIME_ERROR or STA_UNSYNC: not synchronized; esterror in microseconds); not known on Windows.
static void clock_sync(int* state, double* error_us) {
    *state = -1;
    *error_us = -1.0;
#ifndef _WIN32
    struct timex tx = {};
    const int s = adjtimex(&tx);
    if (s < 0) return;
    *state = s == TIME_ERROR || (tx.status & STA_UNSYNC) ? 0 : 1;
    *error_us = static_cast<double>(tx.esterror);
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
    double sync_error, sum;
    uint64_t base;
    uint32_t n;
    {
        std::lock_guard<std::mutex> lock(r->mu);
        anchors = r->anchors;
        sync = r->sync_state;
        sync_error = r->sync_error_us;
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
    if (sync_error < 0) yyjson_mut_obj_add_null(d, t, "estimated_error_us");
    else yyjson_mut_obj_add_real(d, t, "estimated_error_us", sync_error);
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
    const RecTimeAnchor* near = &anchors[0];
    for (const RecTimeAnchor& a : anchors)
        if (std::llabs(static_cast<int64_t>(a.clock_100ns) - clock) <
            std::llabs(static_cast<int64_t>(near->clock_100ns) - clock))
            near = &a;
    const uint64_t utc = static_cast<uint64_t>(static_cast<int64_t>(near->utc_100ns) +
                                               (clock - static_cast<int64_t>(near->clock_100ns)));
    yyjson_mut_obj_add_sint(d, t, "first_frame_clock_100ns", clock);
    yyjson_mut_obj_add_uint(d, t, "first_frame_utc_100ns", utc);
    yyjson_mut_obj_add_strcpy(d, t, "first_frame_utc", utc_text_100ns(utc).c_str());
    yyjson_mut_obj_add_uint(d, t, "first_frame_packets", n);
}"""),
("""    yyjson_mut_obj_add_str(d, s, "block_record", kBlockRecord);
""", """    yyjson_mut_obj_add_str(d, s, "block_record", kBlockRecord);
    write_time(d, s, r);
"""),
("""    std::string serr;
    if (!write_sidecar(r, "ended", &serr) && !failed) {""",
 """    rec_add_anchor(r, rec_time_anchor());  // the end's anchor
    std::string serr;
    if (!write_sidecar(r, "ended", &serr) && !failed) {"""),
("""    std::string out;
    for (size_t i = start; i < recs.size(); ++i) {
        int64_t fi = static_cast<int64_t>(recs[i].first_index), fr = recs[i].frames;
        bool keep = fr > 0 ? fi + fr > r->first_index : fi >= r->first_index;
        if (r->has_stop) keep = keep && fi < r->stop_index;
        if (keep) out.append(reinterpret_cast<const char*>(&recs[i]), sizeof(BlockRecord));
    }""",
 """    std::string out;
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
    if (n != n0) {
        std::lock_guard<std::mutex> lock(r->mu);
        r->first_clock_base = base;
        r->first_clock_sum += sum;
        r->first_clock_n = n;
    }"""),
("""    r->started_utc = utc_time_text("%Y-%m-%dT%H:%M:%SZ");
""", """    r->started_utc = utc_time_text("%Y-%m-%dT%H:%M:%SZ");
    clock_sync(&r->sync_state, &r->sync_error_us);
    rec_add_anchor(r, rec_time_anchor());  // the start's anchor
"""),
])

patch("gateway/recorder/recorder_main.cpp", [
("""        double t_status = 0.0;
        bool status_error = false;""",
 """        double t_status = 0.0;
        double t_anchor = mono_seconds() + 60.0;  // an anchor of the packet clock against UTC every 60 s (Section 15.5)
        bool status_error = false;"""),
("""            double now = mono_seconds();
            if (now >= t_status) {""",
 """            double now = mono_seconds();
            if (now >= t_anchor) {
                t_anchor = now + 60.0;
                const RecTimeAnchor a = rec_time_anchor();
                for (Recording& x : recs)
                    if (!rec_ended(x.r)) rec_add_anchor(x.r, a);
            }
            if (now >= t_status) {"""),
])
