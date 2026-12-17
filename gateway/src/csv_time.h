// The absolute time in the header of every CSV the program writes (interfaces.md, Section 37): when the file was
// written, and for a time series the absolute time of its time axis' zero, each as ISO 8601 local time with its UTC
// offset and as Unix seconds.
#pragma once

#include <cstdint>
#include <string>
#include <vector>

struct StreamMap;

// The wall clock in Unix seconds (UTC), or the check's clock when one is set.
double csv_time_now();

// A time to the millisecond as ISO 8601 local time with its UTC offset, e.g. 2026-12-16T21:14:28.123-05:00 (the
// offset in force at that time; a check's fixed offset when one is set).
std::string csv_time_iso(double unix_s);

// A time to the millisecond as Unix seconds with three decimals, e.g. 1797466468.123.
std::string csv_time_unix(double unix_s);

// A time rounded to the millisecond, as the two texts above show it.
double csv_time_ms(double unix_s);

// The header's lines without a comment mark: "written: <iso>", "written_unix: <s>" and, when time_zero is finite,
// "time_zero: <iso>", "time_zero_unix: <s>".
std::vector<std::string> csv_time_lines(double written, double time_zero);

// The same lines, each after `mark` ("# ", or "* " in a REW-style curve) and ended by `nl`.
std::string csv_time_header(double written, double time_zero, const char* mark, const char* nl);

// The Unix time of a capture stream's engine index 0 (Eq. 3 of interfaces.md), from its newest block record that has a
// time stamp: the record's performance-counter time of its first frame, the counter read now beside the wall clock,
// less the record's first index over the stream's rate. False without such a record.
bool csv_capture_time_zero(StreamMap* capture, double* t0);

// Its arithmetic: utc_now_s - (mono_now - rec_qpc) * 1e-7 - rec_first_index / rate.
double csv_time_zero_from(double utc_now_s, uint64_t mono_now_100ns, uint64_t rec_qpc_100ns, uint64_t rec_first_index,
                          double rate);

// For a check: a fixed clock (null: the real one) and a fixed UTC offset in minutes (kCsvTimeLocalOffset: the
// computer's own time zone).
constexpr int kCsvTimeLocalOffset = -100000;
void csv_time_set_for_check(double (*now)(), int offset_minutes);
