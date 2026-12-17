// The absolute time in the header of every CSV (csv_time.h; interfaces.md, Section 37).
#include "csv_time.h"

#include <cmath>
#include <cstdio>
#include <ctime>

#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#else
#include <time.h>
#endif

#include "block_log.h"
#include "delta_est.h"
#include "engine_link.h"

namespace {

double (*g_check_clock)() = nullptr;
int g_check_offset = kCsvTimeLocalOffset;

// The precise wall clock in Unix seconds, and the clock of the packets' time stamps in 100-ns units, read as the
// engine reads them (engine/src/platform_win.cpp and platform_posix.cpp: plat_utc_100ns, plat_monotonic_100ns).
double utc_now_s() {
#ifdef _WIN32
    FILETIME ft;
    GetSystemTimePreciseAsFileTime(&ft);
    const uint64_t t = (uint64_t{ft.dwHighDateTime} << 32) | ft.dwLowDateTime;  // 100 ns since 1601-01-01
    constexpr uint64_t kUnixFrom1601 = 116444736000000000ull;                    // 11644473600 s in 100 ns
    return static_cast<double>(t - kUnixFrom1601) * 1e-7;
#else
    timespec ts;
    clock_gettime(CLOCK_REALTIME, &ts);
    return static_cast<double>(ts.tv_sec) + static_cast<double>(ts.tv_nsec) * 1e-9;
#endif
}

uint64_t monotonic_100ns() {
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

// A time split into whole seconds (rounded down) and milliseconds, after rounding to the millisecond.
void split_ms(double unix_s, int64_t* sec, int* ms) {
    const int64_t total = static_cast<int64_t>(std::llround(unix_s * 1000.0));
    int64_t s = total / 1000, m = total % 1000;
    if (m < 0) {
        m += 1000;
        s -= 1;
    }
    *sec = s;
    *ms = static_cast<int>(m);
}

// The local offset from UTC, in minutes, at the time `sec`; 0 where the system cannot say (before 1970 on Windows).
int local_offset_minutes(int64_t sec) {
    if (g_check_offset != kCsvTimeLocalOffset) return g_check_offset;
    const std::time_t tt = static_cast<std::time_t>(sec);
    std::tm local{};
#ifdef _WIN32
    if (localtime_s(&local, &tt) != 0) return 0;
    const std::time_t as_utc = _mkgmtime(&local);
#else
    if (localtime_r(&tt, &local) == nullptr) return 0;
    const std::time_t as_utc = timegm(&local);
#endif
    if (as_utc == static_cast<std::time_t>(-1)) return 0;
    return static_cast<int>((static_cast<int64_t>(as_utc) - sec) / 60);
}

// The civil date of a day counted from 1970-01-01, any sign (H. Hinnant's civil_from_days), so that no platform's
// gmtime limit applies.
void civil_from_days(int64_t z, int* y, int* m, int* d) {
    z += 719468;
    const int64_t era = (z >= 0 ? z : z - 146096) / 146097;
    const int64_t doe = z - era * 146097;
    const int64_t yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365;
    const int64_t doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    const int64_t mp = (5 * doy + 2) / 153;
    *d = static_cast<int>(doy - (153 * mp + 2) / 5 + 1);
    *m = static_cast<int>(mp < 10 ? mp + 3 : mp - 9);
    *y = static_cast<int>(yoe + era * 400 + (*m <= 2 ? 1 : 0));
}

}  // namespace

double csv_time_now() { return g_check_clock != nullptr ? g_check_clock() : utc_now_s(); }

double csv_time_ms(double unix_s) { return std::llround(unix_s * 1000.0) / 1000.0; }

std::string csv_time_unix(double unix_s) {
    // the sign, then the magnitude's seconds and milliseconds: -0.25 s is "-0.250"
    const int64_t total = static_cast<int64_t>(std::llround(unix_s * 1000.0));
    const uint64_t a = total < 0 ? static_cast<uint64_t>(-(total + 1)) + 1 : static_cast<uint64_t>(total);
    char buf[48];
    std::snprintf(buf, sizeof(buf), "%s%llu.%03u", total < 0 ? "-" : "", static_cast<unsigned long long>(a / 1000),
                  static_cast<unsigned>(a % 1000));
    return buf;
}

std::string csv_time_iso(double unix_s) {
    int64_t sec = 0;
    int ms = 0;
    split_ms(unix_s, &sec, &ms);
    const int offset = local_offset_minutes(sec);
    const int64_t local = sec + static_cast<int64_t>(offset) * 60;  // the local clock's reading as seconds
    const int64_t days = (local >= 0 ? local : local - 86399) / 86400, in_day = local - days * 86400;
    int y = 0, m = 0, d = 0;
    civil_from_days(days, &y, &m, &d);
    const int a = offset < 0 ? -offset : offset;
    char buf[96];  // room for every field at an int's widest, which gcc's -Wformat-truncation assumes
    std::snprintf(buf, sizeof(buf), "%04d-%02d-%02dT%02d:%02d:%02d.%03d%c%02d:%02d", y, m, d,
                  static_cast<int>(in_day / 3600), static_cast<int>(in_day % 3600 / 60), static_cast<int>(in_day % 60),
                  ms, offset < 0 ? '-' : '+', a / 60, a % 60);
    return buf;
}

std::vector<std::string> csv_time_lines(double written, double time_zero) {
    std::vector<std::string> out = {"written: " + csv_time_iso(written), "written_unix: " + csv_time_unix(written)};
    if (std::isfinite(time_zero)) {
        out.push_back("time_zero: " + csv_time_iso(time_zero));
        out.push_back("time_zero_unix: " + csv_time_unix(time_zero));
    }
    return out;
}

std::string csv_time_header(double written, double time_zero, const char* mark, const char* nl) {
    std::string out;
    for (const std::string& line : csv_time_lines(written, time_zero)) out += std::string(mark) + line + nl;
    return out;
}

double csv_time_zero_from(double utc_now_s, uint64_t mono_now_100ns, uint64_t rec_qpc_100ns, uint64_t rec_first_index,
                          double rate) {
    const double since = (static_cast<double>(mono_now_100ns) - static_cast<double>(rec_qpc_100ns)) * 1e-7;
    return utc_now_s - since - static_cast<double>(rec_first_index) / rate;
}

bool csv_capture_time_zero(StreamMap* capture, double* t0) {
    if (capture == nullptr || capture->rate == 0) return false;
    // the newest records first; one with a time stamp, frames and no gap or time-stamp error gives the mapping
    const std::vector<BlockRecord> recs = delta_recent_records(capture, 16);
    for (const BlockRecord& r : recs) {
        if (r.qpc_100ns == 0 || r.frames == 0 || (r.flags & (BLK_GAP | BLK_TIMESTAMP_ERROR | BLK_REPEAT_DROPPED)))
            continue;
        // the two clocks read back to back, the wall clock between two readings of the counter
        const uint64_t m1 = monotonic_100ns();
        const double utc = utc_now_s();
        const uint64_t m2 = monotonic_100ns();
        *t0 = csv_time_zero_from(utc, m1 + (m2 - m1) / 2, r.qpc_100ns, r.first_index, static_cast<double>(capture->rate));
        return true;
    }
    return false;
}

void csv_time_set_for_check(double (*now)(), int offset_minutes) {
    g_check_clock = now;
    g_check_offset = offset_minutes;
}
