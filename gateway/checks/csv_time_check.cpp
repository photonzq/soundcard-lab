// Checks of the absolute time in the CSVs' headers (src/csv_time.h; interfaces.md, Section 37): the ISO 8601 text at
// fixed UTC offsets either side of UTC, the rounding to the millisecond, times before 1970, the Unix seconds' text, the
// header's lines, and the time zero of a capture stream from a block record's time stamp. The references are Python's
// datetime (astimezone(...).isoformat(timespec="milliseconds")) and the arithmetic written out. Each check prints ok or
// FAIL, its name, value, reference, error and tolerance.
#include <cmath>
#include <cstdio>
#include <string>
#include <vector>

#include "csv_time.h"

static int g_failed = 0, g_count = 0;

static void check_text(const std::string& name, const std::string& value, const std::string& reference) {
    const bool ok = value == reference;
    ++g_count;
    if (!ok) ++g_failed;
    std::printf("  %s %s: value \"%s\", reference \"%s\", error %d, tolerance 0\n", ok ? "ok  " : "FAIL", name.c_str(),
                value.c_str(), reference.c_str(), ok ? 0 : 1);
}

static void check(const std::string& name, double value, double reference, double tolerance) {
    const double err = std::fabs(value - reference);
    const bool ok = err <= tolerance;
    ++g_count;
    if (!ok) ++g_failed;
    std::printf("  %s %s: value %.6f, reference %.6f, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL", name.c_str(),
                value, reference, err, tolerance);
}

static double g_now = 1765900000.25;
static double fixed_clock() { return g_now; }

int main() {
    std::printf("ISO 8601 local time with its offset, at fixed offsets (references: Python's datetime)\n");
    struct Case {
        double t;
        int offset;
        const char* iso;
    };
    const Case cases[] = {
        {1765900000.25, -300, "2025-12-16T10:46:40.250-05:00"},
        {1765900000.25, 330, "2025-12-16T21:16:40.250+05:30"},
        {1765900000.25, 0, "2025-12-16T15:46:40.250+00:00"},
        {1765900000.2496, 0, "2025-12-16T15:46:40.250+00:00"},  // rounded to the millisecond
        {1765900000.9996, 0, "2025-12-16T15:46:41.000+00:00"},  // rounded up into the next second
        {-0.25, 0, "1969-12-31T23:59:59.750+00:00"},            // before 1970
        {0.0, -300, "1969-12-31T19:00:00.000-05:00"},           // the epoch in a zone west of UTC
        {1797466468.0, -300, "2026-12-16T19:14:28.000-05:00"},
        {1783000000.0, -240, "2026-07-02T09:46:40.000-04:00"},  // a summer offset
    };
    for (const Case& c : cases) {
        csv_time_set_for_check(nullptr, c.offset);
        char name[96];
        std::snprintf(name, sizeof(name), "%.4f s at %+d min", c.t, c.offset);
        check_text(name, csv_time_iso(c.t), c.iso);
    }

    std::printf("Unix seconds to the millisecond\n");
    check_text("1765900000.25", csv_time_unix(1765900000.25), "1765900000.250");
    check_text("rounded up into the next second", csv_time_unix(1765900000.9996), "1765900001.000");
    check_text("-0.25 s, before 1970", csv_time_unix(-0.25), "-0.250");
    check_text("0", csv_time_unix(0.0), "0.000");
    check("csv_time_ms rounds to the millisecond", csv_time_ms(1765900000.2496), 1765900000.25, 1e-6);

    std::printf("the header's lines\n");
    csv_time_set_for_check(fixed_clock, -300);
    check("csv_time_now: the check's clock", csv_time_now(), 1765900000.25, 0);
    const std::vector<std::string> two = csv_time_lines(csv_time_now(), std::nan(""));
    check("without a time zero: two lines", static_cast<double>(two.size()), 2, 0);
    check_text("written", two.size() > 0 ? two[0] : "", "written: 2025-12-16T10:46:40.250-05:00");
    check_text("written_unix", two.size() > 1 ? two[1] : "", "written_unix: 1765900000.250");
    const std::vector<std::string> four = csv_time_lines(1765900000.25, 1765584000.0);
    check("with a time zero: four lines", static_cast<double>(four.size()), 4, 0);
    check_text("time_zero", four.size() > 2 ? four[2] : "", "time_zero: 2025-12-12T19:00:00.000-05:00");
    check_text("time_zero_unix", four.size() > 3 ? four[3] : "", "time_zero_unix: 1765584000.000");
    check_text("a REW-style header: '* ' and LF", csv_time_header(1765900000.25, std::nan(""), "* ", "\n"),
               "* written: 2025-12-16T10:46:40.250-05:00\n* written_unix: 1765900000.250\n");

    std::printf("time zero from a block record: utc_now - (mono_now - qpc) * 1e-7 - first_index / rate\n");
    // the record's first frame stamped 1 s before now (counter 4999 s against 5000 s), its first index 9 600 000 at
    // 48 kHz: 200 s of the stream before it, so index 0 lay 201 s before now
    check("time zero", csv_time_zero_from(1765900000.5, 50000000000ull, 49990000000ull, 9600000ull, 48000.0),
          1765900000.5 - 1.0 - 200.0, 1e-6);
    check("a stamp in the same tick as now", csv_time_zero_from(1000.0, 7ull, 7ull, 0ull, 48000.0), 1000.0, 0);
    double t0 = 0.0;
    check("no capture stream: no time zero", csv_capture_time_zero(nullptr, &t0) ? 1 : 0, 0, 0);

    csv_time_set_for_check(nullptr, kCsvTimeLocalOffset);
    std::printf("%d of %d checks passed\n", g_count - g_failed, g_count);
    return g_failed ? 1 : 0;
}
