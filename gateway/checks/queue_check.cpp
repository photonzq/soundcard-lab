// Checks of each page's queue (notes/framework/interfaces.md, Section 8.11; gateway/src/server.cpp), driven with a
// clock of the check's own: no socket, no thread, no engine. One line per check: ok or FAIL, the name, the value, the
// reference, the error and the tolerance; at the end the number that failed, and exit code 1 if any failed.
//
//   1. The classes and the budget: must-deliver messages are never dropped; time series lose their oldest beyond the
//      budget, also to make room for a must-deliver message; newest-only messages do not count toward the backlog.
//   2. Replacement: a newer state, readout, snapshot or frame takes the place of the waiting one of its key, in its
//      place in the line; messages of other keys stay.
//   3. The two lanes: the page's number first, then the line and the time series in turn.
//   4. The page's rate for frames: at most R entries a second per view, a frame that comes early held as the view's
//      newest, none lost (every frame put is either sent or replaced by a newer one, and the newest goes out).
//   5. The spectrogram's rows at the page's rate: gathered into one message, every row once and in order, at most R
//      messages a second; messages of other settings not joined; a rate set to 0 lets what was held go at once.
//   6. Dropped rows: the oldest go, and the first row sent after them carries the break flag (a copy: the shared
//      message of the other pages keeps its flags).
//   7. The report {"type":"queue"}: at once for the first drop, then at most once a second, its counts exact, nothing
//      without drops.
//   8. Stalls: no progress of a write for 5 s, a backlog over the budget for 5 s (the time starts again once under),
//      a backlog past 8 budgets with more than one message; a single large frame or message alone closes nothing.
//   9. The WebSocket frame header against RFC 6455's examples; one copy of a message shared by two pages.
//  10. The page files' validator: the entity tag of a file, a changed file's new tag, and If-None-Match's matching.
//  11. A persistence picture sent again from the frame cache: its fade aged by the time it waited (Section 24.5), in a
//      copy, every other byte as cached; no change without bit 17, at a rate of 0, or for another kind.
//  12. The time series' age limit: a time series that has waited longer than the limit is dropped when the next
//      message is taken, reported with the budget's drops, the next rows marked with a break; rows joined at the
//      page's rate as old as their oldest row; nothing dropped for its age with the limit at 0; newest-only and
//      must-deliver messages never dropped for their age.
//  13. The rows after a pause (framework_plan.md, Section 186.6, the way G2): a new queue's first rows, and the first
//      after the page asks for the rows again, carry the break flag once, in a copy; rows that follow on do not.
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <thread>
#include <vector>

#include "gw.h"

static int g_checks = 0, g_failed = 0;

static void report(bool ok, const std::string& name, const std::string& value, const std::string& ref, double err,
                   double tol) {
    ++g_checks;
    if (!ok) ++g_failed;
    std::printf("%s  %s: value %s, reference %s, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL", name.c_str(),
                value.c_str(), ref.c_str(), err, tol);
}

static void check_int(const std::string& name, long long v, long long r) {
    report(v == r, name, std::to_string(v), std::to_string(r), static_cast<double>(v > r ? v - r : r - v), 0.0);
}

static void check_num(const std::string& name, double v, double r, double tol) {
    const double err = std::fabs(v - r);
    report(err <= tol, name, std::to_string(v), std::to_string(r), err, tol);
}

static void check_at_least(const std::string& name, double v, double lo) {
    report(v >= lo, name, std::to_string(v), "at least " + std::to_string(lo), v >= lo ? 0.0 : lo - v, 0.0);
}

static void check_at_most(const std::string& name, double v, double hi) {
    report(v <= hi, name, std::to_string(v), "at most " + std::to_string(hi), v <= hi ? 0.0 : v - hi, 0.0);
}

static void check_bool(const std::string& name, bool v, bool r) {
    report(v == r, name, v ? "true" : "false", r ? "true" : "false", v == r ? 0.0 : 1.0, 0.0);
}

static void check_text(const std::string& name, const std::string& v, const std::string& r) {
    report(v == r, name, "\"" + v + "\"", "\"" + r + "\"", v == r ? 0.0 : 1.0, 0.0);
}

// ---- messages -----------------------------------------------------------------------------------------------------------

// A message of `size` bytes whose first bytes name it: "id<N>;" and filler.
static std::string body(int id, size_t size) {
    std::string s = "id" + std::to_string(id) + ";";
    if (s.size() < size) s.append(size - s.size(), 'x');
    return s;
}

static SendMsg msg(int cls, int key, const std::string& bytes, bool binary = false) {
    return SendMsg{std::make_shared<const std::string>(bytes), binary, cls, key, 0.0};
}

static int id_of(const SendMsg& m) {
    const std::string& s = *m.data;
    if (s.compare(0, 2, "id") != 0) return -1;
    return std::atoi(s.c_str() + 2);
}

static bool is_report(const SendMsg& m) { return m.data->compare(0, 15, "{\"type\":\"queue\"") == 0; }

// A spectrogram message (interfaces.md, Section 8, kind 3) of n rows with `bins` bins; row r holds the value first + r
// in every bin, and its time is (first) x 0.01 s.
static std::string rows_msg(uint32_t bins, uint32_t first, uint32_t n, uint32_t channel = 0, double interval = 0.01) {
    std::string s = bin_header(3, 1, bins, 0, 0.0, 24.0);
    bin_append_u32(&s, n);
    bin_append_u32(&s, channel);
    bin_append_f64(&s, interval);
    bin_append_f64(&s, first * 0.01);
    s.append(n, '\0');
    s.append((4 - n % 4) % 4, '\0');
    for (uint32_t r = 0; r < n; ++r) {
        std::vector<float> row(bins, static_cast<float>(first + r));
        bin_append_f32s(&s, row.data(), row.size());
    }
    return s;
}

struct Rows {
    uint32_t bins = 0;
    double time0 = 0.0;
    std::vector<int> ids;
    std::vector<int> flags;
};

// The same rows with their levels as 16-bit integers of 0.01 dB, as the gateway sends them (the header's flag
// kBinSgramCentiDb; framework_plan.md, Section 162).
static std::string rows_msg16(uint32_t bins, uint32_t first, uint32_t n) {
    std::string s = bin_header(3, 1, bins, kBinSgramCentiDb, 0.0, 24.0);
    bin_append_u32(&s, n);
    bin_append_u32(&s, 0);
    bin_append_f64(&s, 0.01);
    bin_append_f64(&s, first * 0.01);
    s.append(n, '\0');
    s.append((4 - n % 4) % 4, '\0');
    for (uint32_t r = 0; r < n; ++r) {
        std::vector<float> row(bins, static_cast<float>(first + r));
        bin_append_centi_db(&s, row.data(), row.size());
    }
    return s;
}

// The rows of a spectrogram message of either form: each row's first level as its id, and its flag.
static bool parse_rows(const std::string& s, Rows* out) {
    if (s.size() < 56) return false;
    uint32_t kind, flags, n;
    std::memcpy(&kind, s.data(), 4);
    std::memcpy(&out->bins, s.data() + 8, 4);
    std::memcpy(&flags, s.data() + 12, 4);
    std::memcpy(&n, s.data() + 32, 4);
    std::memcpy(&out->time0, s.data() + 48, 8);
    const size_t at = 56 + n + (4 - n % 4) % 4, size = (flags & kBinSgramCentiDb) ? 2 : 4;
    if (kind != 3 || s.size() != at + static_cast<size_t>(n) * out->bins * size) return false;
    out->ids.clear();
    out->flags.clear();
    for (uint32_t r = 0; r < n; ++r) {
        const char* p = s.data() + at + static_cast<size_t>(r) * out->bins * size;
        if (size == 2) {
            int16_t q;
            std::memcpy(&q, p, 2);
            out->ids.push_back(q / 100);
        } else {
            float v;
            std::memcpy(&v, p, 4);
            out->ids.push_back(static_cast<int>(v));
        }
        out->flags.push_back(static_cast<unsigned char>(s[56 + r]));
    }
    return true;
}

// A JSON number field of a report, found by its key (the report is the gateway's own compact text).
static double field(const std::string& s, const std::string& key) {
    const size_t at = s.find("\"" + key + "\":");
    if (at == std::string::npos) return NAN;
    return std::atof(s.c_str() + at + key.size() + 3);
}

struct Taken {
    double t;
    SendMsg m;
};

// The page reads everything at once: what is due, then every message the queue gives.
static void drain(SendQueue* q, double now, std::vector<Taken>* out) {
    sq_service(q, now);
    SendMsg m;
    while (sq_take(q, now, &m)) {
        sq_wrote(q);
        out->push_back(Taken{now, m});
    }
}

// ---- 1. classes and budget ----------------------------------------------------------------------------------------------

static void check_classes() {
    std::printf("-- 1. The classes and the budget (budget 10300 bytes: room for the report a first drop adds)\n");
    SendQueue q;
    sq_init(&q, 0.0, 10300);
    for (int i = 0; i < 30; ++i) sq_put(&q, 0.0, msg(SEND_MUST, -1, body(i, 1000)));
    check_int("30 must-deliver messages of 1000 bytes: all kept", static_cast<long long>(q.line.size()), 30);
    check_int("30 must-deliver messages: the backlog counts them", static_cast<long long>(q.backlog_bytes), 30000);
    check_int("30 must-deliver messages: none dropped", static_cast<long long>(q.dropped_total), 0);
    sq_put(&q, 0.0, msg(SEND_SERIES, SERIES_METERS, body(99, 1000)));
    check_int("a time series message while the must-deliver alone pass the budget: dropped at once",
              static_cast<long long>(q.series.size()), 0);
    check_int("... and counted", static_cast<long long>(q.dropped_total), 1);

    SendQueue s;
    sq_init(&s, 0.0, 10300);
    for (int i = 0; i < 25; ++i) sq_put(&s, 0.0, msg(SEND_SERIES, SERIES_METERS, body(i, 1000)));
    check_int("25 time series messages of 1000 bytes: 10 kept", static_cast<long long>(s.series.size()), 10);
    check_int("... the oldest dropped: the first kept is number 15", id_of(s.series.front()), 15);
    check_int("... the newest kept: number 24", id_of(s.series.back()), 24);
    check_int("... 15 dropped", static_cast<long long>(s.dropped_total), 15);
    check_int("... the line holds the report alone", static_cast<long long>(s.line.size()), 1);
    check_at_most("... the backlog within the budget", static_cast<double>(s.backlog_bytes), 10300.0);

    SendQueue r;
    sq_init(&r, 0.0, 10300);
    for (int i = 0; i < 8; ++i) sq_put(&r, 0.0, msg(SEND_SERIES, SERIES_LOCKIN, body(i, 1000)));
    sq_put(&r, 0.0, msg(SEND_MUST, -1, body(100, 5000)));
    check_int("a must-deliver message of 5000 bytes on 8000 bytes of time series: 3 of them make room",
              static_cast<long long>(r.series.size()), 5);
    check_int("... the must-deliver message kept, first in the line (the report after it)",
              r.line.empty() ? -1 : id_of(r.line.front()), 100);
    check_at_most("... the backlog within the budget", static_cast<double>(r.backlog_bytes), 10300.0);

    SendQueue n;
    sq_init(&n, 0.0, 10300);
    sq_put(&n, 0.0, msg(SEND_NEWEST, V_SCOPE, body(1, 5000), true));
    sq_put(&n, 0.0, msg(SEND_NEWEST, V_SPECTRUM, body(2, 5000), true));
    sq_put(&n, 0.0, msg(SEND_NEWEST, V_PERSIST, body(3, 5000), true));
    sq_put(&n, 0.0, msg(SEND_NEWEST, KEY_STATE, body(4, 5000)));
    for (int i = 0; i < 8; ++i) sq_put(&n, 0.0, msg(SEND_SERIES, SERIES_SPECTROGRAM, body(10 + i, 1000), true));
    check_int("20000 bytes of newest-only messages and 8000 of time series: nothing dropped",
              static_cast<long long>(n.dropped_total), 0);
    check_int("... the newest-only bytes", static_cast<long long>(n.newest_bytes), 20000);
    check_int("... the backlog: the time series only", static_cast<long long>(n.backlog_bytes), 8000);
}

// ---- 2. replacement -----------------------------------------------------------------------------------------------------

static void check_replacement() {
    std::printf("-- 2. Replacement of newest-only messages\n");
    SendQueue q;
    sq_init(&q, 0.0, kPageBudget);
    sq_put(&q, 0.0, msg(SEND_NEWEST, KEY_STATE, body(1, 100)));
    sq_put(&q, 0.0, msg(SEND_MUST, -1, body(2, 100)));
    sq_put(&q, 0.1, msg(SEND_NEWEST, KEY_STATE, body(3, 100)));
    check_int("state, result, newer state: two wait", static_cast<long long>(q.line.size()), 2);
    check_int("... the newer state in the older one's place (first)", id_of(q.line[0]), 3);
    check_int("... the result after it", id_of(q.line[1]), 2);
    check_int("... one replaced", static_cast<long long>(q.replaced), 1);
    sq_put(&q, 0.2, msg(SEND_NEWEST, KEY_READOUT, body(4, 100)));
    sq_put(&q, 0.2, msg(SEND_NEWEST, KEY_LOCKIN, body(5, 100)));
    sq_put(&q, 0.2, msg(SEND_NEWEST, V_SCOPE, body(6, 100), true));
    sq_put(&q, 0.2, msg(SEND_NEWEST, V_SPECTRUM, body(7, 100), true));
    check_int("a readout, a snapshot, a scope frame and a spectrum: other keys, all wait",
              static_cast<long long>(q.line.size()), 6);
    sq_put(&q, 0.3, msg(SEND_NEWEST, V_SCOPE, body(8, 100), true));
    sq_put(&q, 0.3, msg(SEND_NEWEST, KEY_READOUT, body(9, 100)));
    sq_put(&q, 0.3, msg(SEND_NEWEST, KEY_LOCKIN, body(10, 100)));
    check_int("a newer scope frame, readout and snapshot: still six wait", static_cast<long long>(q.line.size()), 6);
    std::string order;
    for (const SendMsg& m : q.line) order += std::to_string(id_of(m)) + " ";
    check_text("... in their places: state, result, readout, snapshot, scope, spectrum", order, "3 2 9 10 8 7 ");
    check_int("... four replaced in all", static_cast<long long>(q.replaced), 4);
    check_int("... the newest-only bytes: five of 100", static_cast<long long>(q.newest_bytes), 500);
}

// ---- 3. lanes -----------------------------------------------------------------------------------------------------------

static void check_lanes() {
    std::printf("-- 3. The two lanes\n");
    SendQueue q;
    sq_init(&q, 0.0, kPageBudget);
    sq_put(&q, 0.0, msg(SEND_MUST, -1, body(0, 20)));  // the page's number, queued first
    for (int i = 1; i <= 3; ++i) sq_put(&q, 0.0, msg(SEND_SERIES, SERIES_SPECTROGRAM, body(10 + i, 20), true));
    sq_put(&q, 0.0, msg(SEND_NEWEST, KEY_STATE, body(20, 20)));
    std::vector<Taken> got;
    drain(&q, 0.0, &got);
    std::string order;
    for (const Taken& t : got) order += std::to_string(id_of(t.m)) + " ";
    check_text("page number, three rows, a state: the page number first, then in turn", order, "0 11 20 12 13 ");
}

// ---- 4. frames at the page's rate ---------------------------------------------------------------------------------------

static void check_frame_rate() {
    std::printf("-- 4. Frames at the page's rate (30 scope frames a second for 2 s, rate 10)\n");
    SendQueue q;
    sq_init(&q, 0.0, kPageBudget);
    sq_set_rate(&q, 10.0);
    std::vector<Taken> got;
    int k = 0;
    for (int ms = 0; ms <= 2300; ++ms) {
        const double t = ms / 1000.0;
        while (k < 60 && k / 30.0 <= t) {
            sq_put(&q, k / 30.0, msg(SEND_NEWEST, V_SCOPE, body(k, 3000), true));
            ++k;
        }
        drain(&q, t, &got);
    }
    double min_gap = 1e9;
    for (size_t i = 1; i < got.size(); ++i) min_gap = std::fmin(min_gap, got[i].t - got[i - 1].t);
    check_at_least("frames sent", static_cast<double>(got.size()), 20.0);
    check_at_most("frames sent", static_cast<double>(got.size()), 21.0);
    check_at_least("the shortest time between two frames (s)", min_gap, 0.1 - 1e-9);
    check_int("the last frame sent is the last one put", got.empty() ? -1 : id_of(got.back().m), 59);
    check_int("every frame put was sent or replaced by a newer one", static_cast<long long>(got.size() + q.replaced),
              60);
    bool ascending = true;
    for (size_t i = 1; i < got.size(); ++i) ascending = ascending && id_of(got[i].m) > id_of(got[i - 1].m);
    check_bool("the frames sent go forward in time", ascending, true);

    SendQueue u;
    sq_init(&u, 0.0, kPageBudget);
    std::vector<Taken> all;
    for (int i = 0; i < 60; ++i) {
        sq_put(&u, i / 30.0, msg(SEND_NEWEST, V_SPECTRUM, body(i, 3000), true));
        drain(&u, i / 30.0, &all);
    }
    check_int("no limit (rate 0), read at once: every frame sent", static_cast<long long>(all.size()), 60);

    SendQueue h;
    sq_init(&h, 0.0, kPageBudget);
    sq_set_rate(&h, 10.0);
    std::vector<Taken> two;
    sq_put(&h, 0.0, msg(SEND_NEWEST, V_HISTOGRAM, body(1, 100), true));
    drain(&h, 0.0, &two);
    sq_put(&h, 0.01, msg(SEND_NEWEST, V_HISTOGRAM, body(2, 100), true));
    drain(&h, 0.01, &two);
    check_int("rate 10: a second frame 0.01 s after the first is held", static_cast<long long>(two.size()), 1);
    check_num("... until 0.1 s (sq_next_due)", sq_next_due(&h), 0.1, 1e-12);
    sq_set_rate(&h, 0.0);
    drain(&h, 0.011, &two);
    check_int("the rate set to 0: the held frame goes at once", two.size() == 2 ? id_of(two[1].m) : -1, 2);
}

// ---- 5. rows at the page's rate -----------------------------------------------------------------------------------------

static void check_rows_rate() {
    std::printf("-- 5. The spectrogram's rows at the page's rate (30 one-row messages a second for 2 s, rate 5)\n");
    SendQueue q;
    sq_init(&q, 0.0, kPageBudget);
    sq_set_rate(&q, 5.0);
    std::vector<Taken> got;
    int k = 0;
    for (int ms = 0; ms <= 2300; ++ms) {
        const double t = ms / 1000.0;
        while (k < 60 && k / 30.0 <= t) {
            sq_put(&q, k / 30.0, msg(SEND_SERIES, SERIES_SPECTROGRAM, rows_msg(4, static_cast<uint32_t>(k), 1), true));
            ++k;
        }
        drain(&q, t, &got);
    }
    std::vector<int> ids;
    bool parsed = true, flags_clear = true, time0_ok = true;
    int first_flag = -1;
    double min_gap = 1e9;
    for (size_t i = 0; i < got.size(); ++i) {
        Rows r;
        parsed = parsed && parse_rows(*got[i].m.data, &r);
        // the queue's first row carries the break flag, as a new connection's does (13); nothing else is flagged
        for (size_t j = 0; j < r.flags.size(); ++j) {
            if (ids.empty() && j == 0) first_flag = r.flags[j];
            else flags_clear = flags_clear && r.flags[j] == 0;
        }
        if (!r.ids.empty()) time0_ok = time0_ok && std::fabs(r.time0 - r.ids[0] * 0.01) < 1e-12;
        ids.insert(ids.end(), r.ids.begin(), r.ids.end());
        if (i > 0) min_gap = std::fmin(min_gap, got[i].t - got[i - 1].t);
    }
    bool in_order = ids.size() == 60;
    for (size_t i = 0; in_order && i < ids.size(); ++i) in_order = ids[i] == static_cast<int>(i);
    check_bool("every message a valid spectrogram message", parsed, true);
    check_int("rows sent", static_cast<long long>(ids.size()), 60);
    check_bool("every row once, in order", in_order, true);
    check_at_most("messages sent (1 at once, then about 5 a second)", static_cast<double>(got.size()), 12.0);
    check_at_least("messages sent", static_cast<double>(got.size()), 10.0);
    check_at_least("the shortest time between two messages (s)", min_gap, 0.2 - 1e-9);
    check_int("the first row flagged, a new queue's first rows following a pause", first_flag, 1);
    check_bool("no other row flagged (nothing dropped)", flags_clear, true);
    check_bool("each message's time0 is its first row's", time0_ok, true);

    SendQueue c;
    sq_init(&c, 0.0, kPageBudget);
    sq_set_rate(&c, 5.0);
    std::vector<Taken> cg;
    sq_put(&c, 0.00, msg(SEND_SERIES, SERIES_SPECTROGRAM, rows_msg(4, 0, 1), true));
    sq_put(&c, 0.01, msg(SEND_SERIES, SERIES_SPECTROGRAM, rows_msg(4, 1, 1), true));
    sq_put(&c, 0.02, msg(SEND_SERIES, SERIES_SPECTROGRAM, rows_msg(4, 2, 1), true));
    sq_put(&c, 0.03, msg(SEND_SERIES, SERIES_SPECTROGRAM, rows_msg(8, 3, 1), true));
    sq_put(&c, 0.04, msg(SEND_SERIES, SERIES_SPECTROGRAM, rows_msg(8, 4, 2), true));
    drain(&c, 0.1, &cg);
    check_int("rows of new settings among held ones: before 0.2 s only the first message", static_cast<long long>(cg.size()),
              1);
    drain(&c, 0.2, &cg);
    check_int("... at 0.2 s two more, one per settings", static_cast<long long>(cg.size()), 3);
    Rows a, b;
    const bool pa = cg.size() == 3 && parse_rows(*cg[1].m.data, &a), pb = cg.size() == 3 && parse_rows(*cg[2].m.data, &b);
    check_text("... the first joined: 4 bins, rows 1 2", pa ? std::to_string(a.bins) + ": " + std::to_string(a.ids[0]) +
               " " + std::to_string(a.ids[1]) : "", "4: 1 2");
    check_text("... the second joined: 8 bins, rows 3 4 5", pb && b.ids.size() == 3 ? std::to_string(b.bins) + ": " +
               std::to_string(b.ids[0]) + " " + std::to_string(b.ids[1]) + " " + std::to_string(b.ids[2]) : "",
               "8: 3 4 5");
    check_bool("joinable: the same settings", spectrogram_joinable(rows_msg(4, 0, 1), rows_msg(4, 7, 3)), true);
    check_bool("not joinable: another input channel", spectrogram_joinable(rows_msg(4, 0, 1), rows_msg(4, 1, 1, 1)),
               false);
    check_bool("not joinable: another row interval",
               spectrogram_joinable(rows_msg(4, 0, 1), rows_msg(4, 1, 1, 0, 0.02)), false);
    check_bool("not joinable: not a spectrogram message", spectrogram_joinable(rows_msg(4, 0, 1), body(1, 76)), false);
    // The levels as 16-bit integers of 0.01 dB (framework_plan.md, Section 162): half the bytes, joined as the floats
    // are, never with a message of floats.
    check_int("16-bit rows: 256 bins in 572 bytes, against 1084 as floats",
              static_cast<long long>(rows_msg16(256, 0, 1).size()), 572);
    check_bool("16-bit rows: joinable among themselves", spectrogram_joinable(rows_msg16(4, 0, 1), rows_msg16(4, 7, 3)),
               true);
    check_bool("16-bit rows: not joinable with rows of floats (the flag differs)",
               spectrogram_joinable(rows_msg(4, 0, 1), rows_msg16(4, 1, 1)), false);
    const SendMsg parts16[2] = {msg(SEND_SERIES, SERIES_SPECTROGRAM, rows_msg16(4, 1, 1), true),
                                msg(SEND_SERIES, SERIES_SPECTROGRAM, rows_msg16(4, 2, 2), true)};
    Rows j16;
    const bool p16 = parse_rows(spectrogram_join(parts16, 2), &j16);
    check_text("16-bit rows joined: 4 bins, rows 1 2 3, their 16-bit levels in 56 + 4 + 24 bytes",
               p16 && j16.ids.size() == 3 ? std::to_string(j16.bins) + ": " + std::to_string(j16.ids[0]) + " " +
               std::to_string(j16.ids[1]) + " " + std::to_string(j16.ids[2]) + ", " +
               std::to_string(spectrogram_join(parts16, 2).size()) : "", "4: 1 2 3, 84");
    // each level to the nearest 0.01 dB, half away from zero; NaN and anything below the range to -32768, above it to
    // 32767 (gw.h, bin_append_centi_db)
    const float levels[] = {-300.0f, 3.0f, -12.344f, -12.346f, 0.006f, -327.68f, NAN, -400.0f, 400.0f};
    const int16_t want[] = {-30000, 300, -1234, -1235, 1, -32768, -32768, -32768, 32767};
    std::string codes;
    bin_append_centi_db(&codes, levels, 9);
    std::string coded, wanted;
    for (int i = 0; i < 9; ++i) {
        int16_t code;
        std::memcpy(&code, codes.data() + 2 * i, 2);
        coded += (i ? " " : "") + std::to_string(code);
        wanted += (i ? " " : "") + std::to_string(want[i]);
    }
    check_text("16-bit levels of -300, 3, -12.344, -12.346, 0.006, -327.68, NaN, -400 and 400 dB", coded, wanted);
    check_int("once the rows went at 0.2 s, nothing waits in the backlog",
              static_cast<long long>(c.backlog_bytes), 0);
}

// ---- 6. dropped rows ----------------------------------------------------------------------------------------------------

static void check_rows_gap() {
    std::printf("-- 6. Dropped rows and the break flag\n");
    const size_t one = rows_msg(256, 0, 1).size();  // 1084 bytes: three take far more than the report's 300
    SendQueue q;
    sq_init(&q, 0.0, 3 * one + 300);  // room for the report the first drop adds
    q.rows_gap = false;  // as a queue that has sent rows before: only the drops flag here (13 checks a new queue's)
    std::vector<SendData> put;
    for (uint32_t k = 0; k < 6; ++k) {
        SendMsg m = msg(SEND_SERIES, SERIES_SPECTROGRAM, rows_msg(256, k, 1), true);
        put.push_back(m.data);
        sq_put(&q, 0.0, m);
    }
    check_int("six one-row messages, room for three: three dropped", static_cast<long long>(q.dropped_total), 3);
    check_int("... the first reported at once, two pending for the next report",
              static_cast<long long>(q.dropped[SERIES_SPECTROGRAM]), 2);
    check_int("... their bytes", static_cast<long long>(q.dropped_bytes[SERIES_SPECTROGRAM]),
              static_cast<long long>(2 * one));
    std::vector<Taken> got;
    drain(&q, 0.0, &got);
    std::string rows_seen;
    for (const Taken& t : got) {
        Rows r;
        if (!is_report(t.m) && parse_rows(*t.m.data, &r))
            rows_seen += std::to_string(r.ids[0]) + (r.flags[0] & 1 ? "b " : " ");
    }
    check_text("the rows sent: 3 4 5, the first after the gap flagged (b)", rows_seen, "3b 4 5 ");
    check_int("the shared message of row 3 keeps its flag clear", static_cast<unsigned char>((*put[3])[56]), 0);
}

// ---- 7. the report ------------------------------------------------------------------------------------------------------

static void check_report() {
    std::printf("-- 7. The report of dropped messages\n");
    SendQueue q;
    sq_init(&q, 0.0, 2000);
    for (int i = 1; i <= 5; ++i) sq_put(&q, 0.0, msg(SEND_SERIES, SERIES_METERS, body(i, 1000)));
    std::vector<Taken> got;
    drain(&q, 0.0, &got);
    std::string first;
    int reports = 0;
    for (const Taken& t : got)
        if (is_report(t.m)) {
            ++reports;
            if (first.empty()) first = *t.m.data;
        }
    check_int("five meters messages of 1000 bytes, budget 2000, at once: one report so far", reports, 1);
    check_text("... the report", first,
               "{\"type\":\"queue\",\"dropped\":1,\"dropped_bytes\":1000,\"kinds\":{\"meters\":{\"messages\":1,"
               "\"bytes\":1000}},\"waiting_bytes\":2000,\"backlog_bytes\":2000,\"budget_bytes\":2000,\"seconds\":0.000}");
    check_int("... it goes before the time series (the line's turn)", got.empty() ? 0 : is_report(got[0].m), 1);
    check_int("... then the newest meters message alone", got.size() == 2 ? id_of(got[1].m) : -1, 5);
    check_int("... three more dropped meanwhile (the report counts toward the backlog)",
              static_cast<long long>(q.dropped[SERIES_METERS]), 3);
    check_num("the next report is due a second after the first", sq_next_due(&q), 1.0, 1e-12);
    std::vector<Taken> later;
    drain(&q, 0.5, &later);
    check_int("at 0.5 s no report", static_cast<long long>(later.size()), 0);
    drain(&q, 1.0, &later);
    const std::string second = later.size() == 1 ? *later[0].m.data : "";
    check_num("at 1 s the second report: dropped", field(second, "dropped"), 3, 0);
    check_num("... dropped_bytes", field(second, "dropped_bytes"), 3000, 0);
    check_num("... waiting_bytes (all read)", field(second, "waiting_bytes"), 0, 0);
    check_num("... seconds since the first", field(second, "seconds"), 1.0, 0);
    drain(&q, 5.0, &later);
    check_int("no drop since: no report at 5 s", static_cast<long long>(later.size()), 1);
    check_bool("nothing due without drops", std::isinf(sq_next_due(&q)), true);

    SendQueue k;
    sq_init(&k, 0.0, 2000);
    sq_put(&k, 0.0, msg(SEND_SERIES, SERIES_LOCKIN, body(1, 600), true));
    sq_put(&k, 0.0, msg(SEND_SERIES, SERIES_SPECTROGRAM, body(2, 600), true));
    sq_put(&k, 0.0, msg(SEND_SERIES, SERIES_METERS, body(3, 600)));
    sq_put(&k, 0.0, msg(SEND_MUST, -1, body(4, 1900)));
    const std::string r = k.line.size() == 2 && is_report(k.line[1]) ? *k.line[1].data : "";
    const std::string expected =
        "{\"type\":\"queue\",\"dropped\":3,\"dropped_bytes\":1800,\"kinds\":{\"spectrogram\":{\"messages\":1,"
        "\"bytes\":600},\"lockin_stream\":{\"messages\":1,\"bytes\":600},\"meters\":{\"messages\":1,\"bytes\":600}}"
        ",\"waiting_bytes\":1900,";
    check_text("a must-deliver message that pushes out three kinds: the report's kinds", r.substr(0, expected.size()),
               expected);
}

// ---- 8. stalls ----------------------------------------------------------------------------------------------------------

static void check_stalls() {
    std::printf("-- 8. Pages given up\n");
    SendQueue w;
    sq_init(&w, 0.0, kPageBudget);
    sq_put(&w, 0.0, msg(SEND_MUST, -1, body(1, 100000)));
    SendMsg m;
    sq_take(&w, 0.0, &m);
    sq_progress(&w, 2.0);
    sq_put(&w, 6.9, msg(SEND_NEWEST, KEY_STATE, body(2, 100)));
    check_int("a write that last progressed at 2 s: at 6.9 s the page is kept", w.stalled, STALL_NONE);
    sq_service(&w, 7.0);
    check_int("... at 7 s it is given up (no progress for 5 s)", w.stalled, STALL_WRITE);
    check_int("... its queue emptied", static_cast<long long>(sq_waiting(&w)), 0);
    check_bool("... and it takes nothing more", sq_put(&w, 7.1, msg(SEND_MUST, -1, body(3, 10))), false);

    SendQueue b;
    sq_init(&b, 0.0, 1000);
    sq_put(&b, 0.0, msg(SEND_MUST, -1, body(1, 2000)));
    sq_service(&b, 3.0);
    SendMsg x;
    sq_take(&b, 3.0, &x);
    sq_wrote(&b);
    check_bool("a backlog over the budget, read at 3 s: the time starts again", b.over_since < 0.0, true);
    sq_put(&b, 4.0, msg(SEND_MUST, -1, body(2, 2000)));
    check_num("over the budget again at 4 s: the check is due at 9 s", sq_next_due(&b), 9.0, 1e-12);
    sq_service(&b, 8.9);
    check_int("... at 8.9 s the page is kept", b.stalled, STALL_NONE);
    sq_service(&b, 9.0);
    check_int("... at 9 s it is given up (over the budget for 5 s)", b.stalled, STALL_BACKLOG);

    SendQueue h;
    sq_init(&h, 0.0, 1000);
    sq_put(&h, 0.0, msg(SEND_MUST, -1, body(1, 9000)));
    check_int("one must-deliver message of 9 budgets alone: the page is kept", h.stalled, STALL_NONE);
    sq_put(&h, 0.0, msg(SEND_MUST, -1, body(2, 10)));
    check_int("... with a second message waiting: given up at once (past 8 budgets)", h.stalled, STALL_LIMIT);

    SendQueue f;
    sq_init(&f, 0.0, 1000);
    for (int i = 0; i <= 100; ++i) sq_put(&f, i * 0.1, msg(SEND_NEWEST, V_PERSIST, body(i, 50000), true));
    check_int("a persistence picture of 50 budgets every 0.1 s for 10 s, never read: the page is kept", f.stalled,
              STALL_NONE);
    check_int("... one picture waits", static_cast<long long>(sq_waiting(&f)), 1);
}

// ---- 9. frames on the wire, shared copies -------------------------------------------------------------------------------

static std::string header_hex(int opcode, size_t len) {
    unsigned char h[10];
    const size_t n = ws_frame_header(h, opcode, len);
    std::string out;
    char b[4];
    for (size_t i = 0; i < n; ++i) {
        std::snprintf(b, sizeof(b), "%02x", h[i]);
        out += b;
    }
    return out;
}

static void check_wire() {
    std::printf("-- 9. The WebSocket frame header (RFC 6455, Section 5.7's examples) and shared copies\n");
    check_text("\"Hello\", text, unmasked", header_hex(1, 5), "8105");
    check_text("125 bytes, text", header_hex(1, 125), "817d");
    check_text("126 bytes, text: 16-bit length", header_hex(1, 126), "817e007e");
    check_text("256 bytes, binary", header_hex(2, 256), "827e0100");
    check_text("65535 bytes, binary", header_hex(2, 65535), "827effff");
    check_text("65536 bytes, binary: 64-bit length", header_hex(2, 65536), "827f0000000000010000");
    check_text("a close frame with a code (2 bytes and a reason of 30)", header_hex(8, 32), "8820");

    SendQueue a, b;
    sq_init(&a, 0.0, kPageBudget);
    sq_init(&b, 0.0, kPageBudget);
    const SendMsg m = msg(SEND_NEWEST, V_SCOPE, body(1, 4000), true);
    sq_put(&a, 0.0, m);
    sq_put(&b, 0.0, m);
    SendMsg ta, tb;
    sq_take(&a, 0.0, &ta);
    sq_take(&b, 0.0, &tb);
    check_bool("one frame to two pages: both take the same bytes, not copies", ta.data.get() == tb.data.get(), true);
}

// ---- 10. the page files' validator -------------------------------------------------------------------------------------

static bool write_file(const char* path, const std::string& text) {
    FILE* f = std::fopen(path, "wb");
    if (f == nullptr) return false;
    std::fwrite(text.data(), 1, text.size(), f);
    std::fclose(f);
    return true;
}

static void check_etag() {
    std::printf("-- 10. The page files' validator\n");
    const char* path = "queue_check_etag.tmp";  // in the folder the check runs in, removed at the end
    std::string t0, t1, t2, none;
    check_bool("no file: no tag", http_etag_of("queue_check_no_such_file.tmp", &none), false);
    check_bool("a folder: no tag", http_etag_of(".", &none), false);
    const bool ok = write_file(path, "abc") && http_etag_of(path, &t0);
    check_bool("a file: a tag", ok, true);
    check_bool("... quoted, size first (3 bytes: \"3-...)", t0.compare(0, 3, "\"3-") == 0 && t0.back() == '"', true);
    std::this_thread::sleep_for(std::chrono::milliseconds(50));
    write_file(path, "abd");
    http_etag_of(path, &t1);
    check_bool("the same size written again 50 ms later: a new tag", t1 != t0 && !t1.empty(), true);
    write_file(path, "abcd");
    http_etag_of(path, &t2);
    check_bool("another size: a new tag", t2 != t1 && t2.compare(0, 3, "\"4-") == 0, true);
    std::remove(path);
    const std::string tag = "\"1a2b-1d9c3e5f\"";
    check_bool("If-None-Match: the tag", http_etag_matches("\"1a2b-1d9c3e5f\"", tag), true);
    check_bool("If-None-Match: the tag as a weak one", http_etag_matches("W/\"1a2b-1d9c3e5f\"", tag), true);
    check_bool("If-None-Match: in a list", http_etag_matches("\"x\", W/\"y\",  \"1a2b-1d9c3e5f\"", tag), true);
    check_bool("If-None-Match: *", http_etag_matches("*", tag), true);
    check_bool("If-None-Match: another tag", http_etag_matches("\"1a2b-1d9c3e5e\"", tag), false);
    check_bool("If-None-Match: a tag that only begins the same", http_etag_matches("\"1a2b-1d9c3e5f0\"", tag), false);
    check_bool("If-None-Match: an unclosed quote", http_etag_matches("\"1a2b-1d9c3e5f", tag), false);
    check_bool("If-None-Match: absent", http_etag_matches(nullptr, tag), false);
}

// ---- 11. a persistence picture from the cache ---------------------------------------------------------------------------

// A persistence picture (kind 7, interfaces.md, Section 24.5) of 4 x 2 pixels and one channel, with the header's flags
// as given and, with bit 17, the fade and its rate at bytes 64 and 72, rows 0 to 2 touched, then the 8 bytes.
static std::string persist_msg(uint32_t flags, double fade, double rate, uint32_t kind = 7) {
    std::string s = bin_header(kind, 1, 8, flags, 0.01, 0.001);
    bin_append_u32(&s, 4);
    bin_append_u32(&s, 2);
    bin_append_u32(&s, 17);  // generation
    bin_append_u32(&s, 0);
    bin_append_f64(&s, 32.0);  // traces counted
    bin_append_f64(&s, 5.0);   // the page's seq
    if (flags & (1u << 17)) {
        bin_append_f64(&s, fade);
        bin_append_f64(&s, rate);
        bin_append_u32(&s, 0);
        bin_append_u32(&s, 2);
    }
    s.append("\x01\x02\x03\xff\x00\x10\x20\x30", 8);
    return s;
}

static double f64_at(const std::string& s, size_t at) {
    double v = 0.0;
    if (s.size() >= at + 8) std::memcpy(&v, s.data() + at, 8);
    return v;
}

static void check_persist_aged() {
    std::printf("-- 11. A persistence picture sent again from the cache, its fade aged\n");
    const double rate = std::log(255.0) / 2.0;  // a length of 2 s
    const std::string cached = persist_msg(1u << 17, 0.8, rate);
    const std::string before = cached;
    std::string out;
    const bool aged = persist_aged(cached, 1.0, &out);
    check_bool("bit 17, rate ln 255 / 2 s, held 1 s: a copy is made", aged, true);
    check_num("... its fade: 0.8 exp(-rate x 1 s) = 0.8 / sqrt(255)", f64_at(out, 64), 0.8 / std::sqrt(255.0), 1e-15);
    std::string a = out, b = cached;
    if (a.size() == b.size() && a.size() >= 72) {
        a.replace(64, 8, 8, '\0');
        b.replace(64, 8, 8, '\0');
    }
    check_bool("... every other byte as cached (size, header, rate, rows, the picture's bytes)", a == b, true);
    check_bool("... the cached message itself unchanged", cached == before, true);
    std::string untouched = "unchanged";
    check_bool("held 0 s: sent as it is", persist_aged(cached, 0.0, &untouched), false);
    check_bool("a rate of 0 (a length in traces, or infinite): sent as it is",
               persist_aged(persist_msg(1u << 17, 1.0, 0.0), 3.0, &untouched), false);
    check_bool("no bit 17 (the older layout, no fade field): sent as it is",
               persist_aged(persist_msg(1u << 16, 0.8, rate), 3.0, &untouched), false);
    check_bool("another kind with the same bytes (a scope frame): sent as it is",
               persist_aged(persist_msg(1u << 17, 0.8, rate, 1), 3.0, &untouched), false);
    check_bool("a message too short for the fields: sent as it is",
               persist_aged(cached.substr(0, 80), 3.0, &untouched), false);
    check_text("... and the output left alone each time", untouched, "unchanged");
}

// ---- 12. the time series' age limit ------------------------------------------------------------------------------------

static void check_series_age() {
    std::printf("-- 12. The time series' age limit (2 s)\n");
    // A slow page: messages put at t = 0 to 4.5 s, one every 0.5 s, nothing taken until t = 5 s, limit 2 s.
    SendQueue q;
    sq_init(&q, 0.0, kPageBudget);
    sq_set_max_age(&q, 2.0);
    for (int k = 0; k < 10; ++k) {
        const double t = 0.5 * k;
        sq_put(&q, t, msg(SEND_SERIES, SERIES_LOCKIN, body(k, 100), true));
        if (k == 3) sq_put(&q, t, msg(SEND_MUST, -1, body(100, 50)));
        if (k == 4) sq_put(&q, t, msg(SEND_NEWEST, KEY_STATE, body(200, 50)));
    }
    std::vector<Taken> got;
    drain(&q, 5.0, &got);
    std::vector<int> series, others;
    std::string rep;
    for (const Taken& t : got) {
        if (is_report(t.m)) rep = *t.m.data;
        else if (t.m.cls == SEND_SERIES) series.push_back(id_of(t.m));
        else others.push_back(id_of(t.m));
    }
    // waited more than 2 s at t = 5 s: put before t = 3 s, ids 0 to 5
    check_int("age 2 s, taken at 5 s: time series left (put at 3, 3.5, 4 and 4.5 s)",
              static_cast<long long>(series.size()), 4);
    check_int("age 2 s: the oldest left is the one put at 3 s", series.empty() ? -1 : series.front(), 6);
    check_int("age 2 s: the must-deliver message and the state kept, whatever their age",
              static_cast<long long>(others.size()), 2);
    check_num("age 2 s: the report counts the 6 dropped", field(rep, "dropped"), 6.0, 0.0);
    check_num("age 2 s: their bytes", field(rep, "dropped_bytes"), 600.0, 0.0);
    check_bool("age 2 s: the report names the lock-in stream",
               rep.find("\"lockin_stream\":{\"messages\":6") != std::string::npos, true);

    // The same with no limit: nothing dropped.
    SendQueue n;
    sq_init(&n, 0.0, kPageBudget);
    sq_set_max_age(&n, 0.0);
    for (int k = 0; k < 10; ++k) sq_put(&n, 0.5 * k, msg(SEND_SERIES, SERIES_LOCKIN, body(k, 100), true));
    got.clear();
    drain(&n, 60.0, &got);
    check_int("no limit (0): every time series delivered after 60 s", static_cast<long long>(got.size()), 10);

    // Spectrogram rows at a page's rate of 1 a second: rows put at 0, 0.1 and 0.2 s are joined into one message when
    // released at 1 s, as old as its oldest row; taken at 2.05 s it has waited more than 2 s since its oldest row.
    SendQueue r;
    sq_init(&r, 0.0, kPageBudget);
    r.rows_gap = false;  // as a queue that has sent rows before: only the age limit's drops flag here
    sq_set_max_age(&r, 2.0);
    sq_set_rate(&r, 1.0);
    sq_put(&r, 0.0, msg(SEND_SERIES, SERIES_SPECTROGRAM, rows_msg(8, 1, 1), true));  // goes into the lane at once
    sq_put(&r, 0.1, msg(SEND_SERIES, SERIES_SPECTROGRAM, rows_msg(8, 2, 1), true));  // gathered
    sq_put(&r, 0.2, msg(SEND_SERIES, SERIES_SPECTROGRAM, rows_msg(8, 3, 1), true));
    sq_service(&r, 1.0);  // the gathered rows released as one message
    sq_put(&r, 1.5, msg(SEND_SERIES, SERIES_SPECTROGRAM, rows_msg(8, 4, 1), true));  // gathered for t = 2 s
    got.clear();
    drain(&r, 2.15, &got);
    std::vector<int> ids, flags;
    for (const Taken& t : got) {
        Rows rw;
        if (t.m.cls == SEND_SERIES && parse_rows(*t.m.data, &rw)) {
            ids.insert(ids.end(), rw.ids.begin(), rw.ids.end());
            flags.insert(flags.end(), rw.flags.begin(), rw.flags.end());
        }
    }
    // at 2.15 s: row 1 (put at 0) and rows 2 and 3 (joined, oldest at 0.1 s) are older than 2 s; row 4 (put at 1.5 s)
    // is released at 2.15 s and goes
    check_int("rows at a rate: rows left after the age limit", static_cast<long long>(ids.size()), 1);
    check_int("rows at a rate: the row left is row 4", ids.empty() ? -1 : ids.front(), 4);
    check_int("rows at a rate: it carries the break flag (the rows before it were dropped)",
              flags.empty() ? -1 : flags.front(), 1);
}

// ---- 13. the rows after a pause -----------------------------------------------------------------------------------------

// The flags of the rows a queue sends for the messages put, as "1 0 0 ...", one per row in the order sent.
static std::string flags_sent(SendQueue* q, double t) {
    std::vector<Taken> got;
    drain(q, t, &got);
    std::string out;
    for (const Taken& k : got) {
        Rows r;
        if (k.m.cls != SEND_SERIES || !parse_rows(*k.m.data, &r)) continue;
        for (int f : r.flags) out += (out.empty() ? "" : " ") + std::to_string(f & 1);
    }
    return out;
}

static void check_rows_pause() {
    std::printf("-- 13. The rows after a pause: a new queue's first rows, and the first after the page asks again\n");
    SendQueue q;
    sq_init(&q, 0.0, kPageBudget);
    std::vector<SendData> put;
    for (uint32_t k = 0; k < 3; ++k) {
        SendMsg m = msg(SEND_SERIES, SERIES_SPECTROGRAM, rows_msg(8, k, 1), true);
        put.push_back(m.data);
        sq_put(&q, 0.0, m);
    }
    check_text("a new queue, three one-row messages: the first row flagged", flags_sent(&q, 0.0), "1 0 0");
    check_int("... the shared message of the first row keeps its flag clear", static_cast<unsigned char>((*put[0])[56]),
              0);
    for (uint32_t k = 3; k < 5; ++k) sq_put(&q, 0.1, msg(SEND_SERIES, SERIES_SPECTROGRAM, rows_msg(8, k, 1), true));
    check_text("more rows that follow on: none flagged", flags_sent(&q, 0.1), "0 0");
    sq_rows_again(&q);  // the page's views add the spectrogram again (set_page_views)
    sq_put(&q, 0.2, msg(SEND_SERIES, SERIES_SPECTROGRAM, rows_msg(8, 9, 2), true));
    sq_put(&q, 0.2, msg(SEND_SERIES, SERIES_SPECTROGRAM, rows_msg(8, 11, 1), true));
    check_text("the page asks again: the first row of the next message flagged, once", flags_sent(&q, 0.2), "1 0 0");
    // asked again while nothing is sent: the flag waits for the next rows, whatever else goes first
    sq_rows_again(&q);
    sq_put(&q, 0.3, msg(SEND_NEWEST, KEY_STATE, body(300, 50)));
    check_text("... a state message meanwhile takes no flag: no rows sent", flags_sent(&q, 0.3), "");
    sq_put(&q, 0.4, msg(SEND_SERIES, SERIES_SPECTROGRAM, rows_msg(8, 20, 1), true));
    check_text("... the next rows carry it", flags_sent(&q, 0.4), "1");
}

int main() {
    check_classes();
    check_replacement();
    check_lanes();
    check_frame_rate();
    check_rows_rate();
    check_rows_gap();
    check_report();
    check_stalls();
    check_wire();
    check_etag();
    check_persist_aged();
    check_series_age();
    check_rows_pause();
    std::printf("%d checks, %d failed\n", g_checks, g_failed);
    return g_failed ? 1 : 0;
}
