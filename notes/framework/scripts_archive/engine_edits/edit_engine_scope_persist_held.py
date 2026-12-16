"""Engine: the scope's persistence publishes the traces its picture holds (framework_plan.md, Section 81), in
PersistResultInfo's frames_held, which until now only the X-Y picture filled. persistence.h/.cpp gain a ring of the
recent trigger times (PERSIST_SECONDS on the scope, kPersistHeldTimes of them) and persist_held(); live.cpp fills the
field for the scope's picture; results layout version 8 to 9 (engine/src/results_layout.h, frontend/scm_client/
layout.py), so that a gateway that reads the count never runs with an engine that leaves it 0; dsp_checks gains
check_persist_held and core_checks one check of the live picture. Each replacement must match exactly once.
Argument: the repository root.

    python edit_engine_scope_persist_held.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()


def edit(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: expected one match, found {n}: {old[:80]!r}")
        s = s.replace(old, new)
    if crlf:
        s = s.replace("\n", "\r\n")
    p.write_bytes(s.encode("utf-8"))
    print(f"{rel}: {len(pairs)} edits")


edit("engine/src/persistence.h", [
    ("""// (framework_plan.md, Section 76.9).
#pragma once""",
     """// (framework_plan.md, Section 76.9).
//
// The traces the scope's picture holds (persist_held; framework_plan.md, Section 81), the count the main page shows:
// with a length in records the last `length` traces, so the smaller of the traces counted and the length; with a
// length in seconds those triggered within the last `length` seconds of capture, counted from a ring of the recent
// trigger times; with an infinite length every trace since the last clear. A trace older than the length has faded
// below 1/255 of a fresh one, so the count rises as traces come and stays level once new traces replace old ones.
#pragma once"""),
    ("""constexpr uint32_t kPersistXySpans = 128;    // PERSIST_XY: spans of frame numbers without a break, for persist_xy_held
""",
     """constexpr uint32_t kPersistXySpans = 128;    // PERSIST_XY: spans of frame numbers without a break, for persist_xy_held
// PERSIST_SECONDS on the scope: trigger times kept for persist_held. The page's shortest span (1 ms) and longest length
// (10 s) give at most 10 000 traces within one length (traces do not overlap); more are estimated from the rate.
constexpr uint32_t kPersistHeldTimes = 16384;
"""),
    ("""    uint32_t xy_span_at, xy_spans;
};""",
     """    uint32_t xy_span_at, xy_spans;
    // PERSIST_SECONDS on the scope: the trigger times (s of capture) of the traces counted within the last `length`
    // seconds, a ring of times_n from the oldest at times_at (kPersistHeldTimes, allocated by persist_set), in
    // increasing order; with the ring full the oldest is overwritten, times_lost set and its time kept in
    // times_lost_u, until that time falls out of the length
    double* times;
    uint32_t times_at, times_n;
    bool times_lost;
    double times_lost_u;
};"""),
    ("""// spans are taken as one, counting the frames lost between them.
uint64_t persist_xy_held(const Persist* p);""",
     """// spans are taken as one, counting the frames lost between them.
uint64_t persist_xy_held(const Persist* p);

// What the picture holds at capture time now_s (seconds), the count the pages show (framework_plan.md, Section 81):
// the X-Y picture's frames (persist_xy_held); the scope's traces, with a length in records the smaller of the traces
// counted and round(length), with a length in seconds those triggered after max(now_s, the latest trace) - length,
// counted from the ring of trigger times (estimated from the rate of those it holds when more than kPersistHeldTimes
// fall within the length), with an infinite length every trace since the last clear (records); 0 after a clear.
uint64_t persist_held(const Persist* p, double now_s);"""),
])

edit("engine/src/persistence.cpp", [
    ("""        if (!p->lo || !p->hi) return false;
    }
    p->cfg = *cfg;""",
     """        if (!p->lo || !p->hi) return false;
    }
    // the trigger times for persist_held, with a length in seconds on the scope
    if ((cfg->flags & PERSIST_SECONDS) && !xy && !p->times) {
        p->times = static_cast<double*>(std::malloc(sizeof(double) * kPersistHeldTimes));
        if (!p->times) return false;
    }
    p->cfg = *cfg;"""),
    ("""    p->xy_span_at = p->xy_spans = 0;
    ++p->generation;""",
     """    p->xy_span_at = p->xy_spans = 0;
    p->times_at = p->times_n = 0;
    p->times_lost = false;
    p->times_lost_u = 0.0;
    ++p->generation;"""),
    ("""    std::free(p->hi);
    std::memset(p, 0, sizeof(*p));""",
     """    std::free(p->hi);
    std::free(p->times);
    std::memset(p, 0, sizeof(*p));"""),
    ("""bool persist_add(Persist* p, const float* frames, uint32_t stride, uint64_t first_index, uint64_t n, double trigger_time,
                 uint64_t pre_frames, uint64_t span, double fs) {""",
     """// PERSIST_SECONDS on the scope: the trigger time u (s) of a trace just counted, for persist_held. The times at or
// before u - length are dropped; a time below the newest (a stream counted afresh) starts the ring again; with the ring
// full the oldest is overwritten and remembered as lost.
static void held_time_add(Persist* p, double u) {
    constexpr uint32_t cap = kPersistHeldTimes;
    if (p->times_n > 0 && u < p->times[(p->times_at + p->times_n - 1) % cap]) {
        p->times_n = 0;
        p->times_lost = false;
    }
    const double lo = u - p->cfg.length;
    while (p->times_n > 0 && p->times[p->times_at] <= lo) {
        p->times_at = (p->times_at + 1) % cap;
        --p->times_n;
    }
    if (p->times_lost && p->times_lost_u <= lo) p->times_lost = false;
    if (p->times_n == cap) {
        p->times_lost = true;
        p->times_lost_u = p->times[p->times_at];
        p->times_at = (p->times_at + 1) % cap;
        --p->times_n;
    }
    p->times[(p->times_at + p->times_n) % cap] = u;
    ++p->times_n;
}

bool persist_add(Persist* p, const float* frames, uint32_t stride, uint64_t first_index, uint64_t n, double trigger_time,
                 uint64_t pre_frames, uint64_t span, double fs) {"""),
    ("""    p->last_end = first_index + n;
    p->last_u = u;
    ++p->records;
    return true;
}""",
     """    p->last_end = first_index + n;
    p->last_u = u;
    ++p->records;
    if ((p->cfg.flags & PERSIST_SECONDS) && p->times) held_time_add(p, u);
    return true;
}"""),
    ("""    return std::min(held, p->records);
}

void persist_encode(""",
     """    return std::min(held, p->records);
}

uint64_t persist_held(const Persist* p, double now_s) {
    if (p->cfg.flags & PERSIST_XY) return persist_xy_held(p);
    if (!(p->cfg.length > 0.0)) return p->records;  // an infinite length: every trace since the last clear
    if (!(p->cfg.flags & PERSIST_SECONDS)) {        // the last round(length) traces
        const uint64_t n = static_cast<uint64_t>(std::max(1LL, std::llround(p->cfg.length)));
        return std::min(n, p->records);
    }
    if (!p->times || p->times_n == 0) return 0;
    constexpr uint32_t cap = kPersistHeldTimes;
    const double oldest = p->times[p->times_at], newest = p->times[(p->times_at + p->times_n - 1) % cap];
    const double lo = std::max(now_s, newest) - p->cfg.length;
    uint32_t a = 0, b = p->times_n;  // the first time after lo, by bisection: the times increase
    while (a < b) {
        const uint32_t m = a + (b - a) / 2;
        if (p->times[(p->times_at + m) % cap] <= lo)
            a = m + 1;
        else
            b = m;
    }
    uint64_t held = p->times_n - a;
    // More traces within the length than the ring holds: those before its oldest time at the rate of those it holds.
    if (a == 0 && p->times_lost && p->times_lost_u > lo && held > 1 && newest > oldest)
        held += static_cast<uint64_t>(std::llround((oldest - lo) * static_cast<double>(held - 1) / (newest - oldest)));
    return std::min(held, p->records);
}

void persist_encode("""),
])

edit("engine/src/live.cpp", [
    ("""    info.dropped = L->scope.dropped;
    persist_rows(p, &info.first_row, &info.end_row);""",
     """    info.dropped = L->scope.dropped;
    info.frames_held = persist_held(p, static_cast<double>(newest) / L->fs);  // the traces it holds (plan Section 81)
    persist_rows(p, &info.first_row, &info.end_row);"""),
])

edit("engine/src/results_layout.h", [
    ("""// plan Section 76.7. Version 8 added PersistResultInfo's frames_held, the frames an X-Y picture holds, plan Section
// 76.9.
constexpr uint32_t kResultsLayoutVersion = 8;""",
     """// plan Section 76.7. Version 8 added PersistResultInfo's frames_held, the frames an X-Y picture holds, plan Section
// 76.9. Version 9 fills frames_held in the scope's pictures too, the traces the picture holds, plan Section 81: a
// gateway that reads it there must not run with an engine that leaves it 0.
constexpr uint32_t kResultsLayoutVersion = 9;"""),
    ("""    // The X-Y picture (PERSIST_XY): the frames it holds, those of the last `length` seconds by frame number, the frames
    // lost at a break left out, or every frame since the last clear with an infinite length (persist_xy_held); 0 in
    // the scope's pictures.
    uint64_t frames_held;""",
     """    // What the picture holds (persist_held): the X-Y picture's frames, those of the last `length` seconds by frame
    // number, the frames lost at a break left out (persist_xy_held); the scope's traces, the last `length` of them, or
    // those triggered within the last `length` seconds (plan Section 81); every frame or trace since the last clear with
    // an infinite length.
    uint64_t frames_held;"""),
])

edit("frontend/scm_client/layout.py", [
    ("""RESULTS_VERSION = 8  # the results mapping""", """RESULTS_VERSION = 9  # the results mapping"""),
    ("""# 8 added PersistResultInfo's frames_held, the frames an X-Y picture holds, plan Section 76.9
""",
     """# 8 added PersistResultInfo's frames_held, the frames an X-Y picture holds, plan Section 76.9
# 9 fills frames_held in the scope's pictures too, the traces the picture holds, plan Section 81
"""),
])

edit("engine/diagnostics/dsp_checks.cpp", [
    ("""static void check_persistence() {
    std::printf("scope persistence: every trace, and the picture of them\\n");""",
     """// The traces the scope's picture holds (persist_held, plan Section 81): one channel, traces of 48 frames whose
// trigger times are 0.15 s apart unless the case says otherwise, so that no trigger time falls on the edge of the
// length.
static void check_persist_held() {
    std::printf("scope persistence: the traces the picture holds\\n");
    Persist p;
    std::memset(&p, 0, sizeof(p));
    PersistConfig pc;
    std::memset(&pc, 0, sizeof(pc));
    pc.width = 64;
    pc.height = 32;
    pc.flags = PERSIST_ON;
    pc.length = 8.0;
    for (uint32_t c = 0; c < kPersistMaxChannels; ++c) {
        pc.y_min[c] = -1.0f;
        pc.y_max[c] = 1.0f;
    }
    std::vector<float> fr(48, 0.0f);
    const auto add = [&](uint64_t k, uint64_t step) {  // trace k, triggered at frame k * step + 24
        return persist_add(&p, fr.data(), 1, k * step, 48, static_cast<double>(k * step + 24), 24, 48, kFs);
    };
    const auto held = [&](double now) { return static_cast<double>(persist_held(&p, now)); };
    const uint64_t step = 7200;  // 0.15 s at 48 kHz
    check("held: length 8 traces set (1 = yes)", persist_set(&p, &pc, 1), 1, 0);
    check("held: none before the first trace (traces)", held(0.0), 0, 0);
    for (uint64_t k = 0; k < 5; ++k) add(k, step);
    check("held: 5 traces of a length of 8, all of them (traces)", held(1.0), 5, 0);
    for (uint64_t k = 5; k < 20; ++k) add(k, step);
    check("held: 20 traces of a length of 8, the last 8 (traces)", held(3.0), 8, 0);
    check("  while the traces counted are all 20 (traces)", static_cast<double>(p.records), 20, 0);
    persist_clear(&p);
    check("held: none after a clear (traces)", held(3.0), 0, 0);
    pc.flags = PERSIST_ON | PERSIST_SECONDS;
    pc.length = 2.0;
    check("held: length 2 s set (1 = yes)", persist_set(&p, &pc, 1), 1, 0);
    for (uint64_t k = 0; k < 7; ++k) add(k, step);
    check("held: 7 traces in 0.9 s, shorter than 2 s: all of them (traces)", held(0.9005), 7, 0);
    for (uint64_t k = 7; k < 20; ++k) add(k, step);
    // the latest trigger at 19 x 0.15 + 0.0005 = 2.8505 s: those after 0.8505 s are k = 6 .. 19
    check("held: 20 traces in 2.85 s, those of the last 2 s, 14 (traces)", held(2.8505), 14, 0);
    check("held: 1.5 s after the latest trace, those of the last 2 s, 4 (traces)", held(4.3505), 4, 0);
    check("held: 3 s after the latest trace, none (traces)", held(5.8505), 0, 0);
    check("held: a time before the latest trace counts from the latest trace (traces)", held(1.0), 14, 0);
    // More traces within the length than the ring holds: traces of 2 frames every 4 frames (12 000 a second) for 3 s,
    // 36 000 traces; those triggered after the latest minus 2 s are the last 24 000, estimated within one.
    persist_clear(&p);
    std::vector<float> two(2, 0.0f);
    for (uint64_t k = 0; k < 36000; ++k)
        persist_add(&p, two.data(), 1, 4 * k, 2, static_cast<double>(4 * k + 1), 1, 2, kFs);
    check("held: 36 000 traces in 3 s, more within 2 s than the ring's 16 384: 24 000 (traces)",
          held(static_cast<double>(4 * 35999 + 1) / kFs), 24000, 1);
    pc.length = 0.0;
    check("held: infinite length set (1 = yes)", persist_set(&p, &pc, 1), 1, 0);
    for (uint64_t k = 0; k < 20; ++k) add(k, step);
    check("held: an infinite length holds every trace since the clear (traces)", held(3.0), 20, 0);
    persist_free(&p);
}

static void check_persistence() {
    std::printf("scope persistence: every trace, and the picture of them\\n");"""),
    ("""    check_persistence();
    check_xy_persistence();""",
     """    check_persistence();
    check_persist_held();
    check_xy_persistence();"""),
])

edit("engine/diagnostics/core_checks.cpp", [
    ("""    check("picture: traces counted (every third crossing)", static_cast<double>(info.records), 333, 0);""",
     """    check("picture: traces counted (every third crossing)", static_cast<double>(info.records), 333, 0);
    check("picture: traces held, with an infinite length every trace counted (plan Section 81)",
          static_cast<double>(info.frames_held), 333, 0);"""),
])
