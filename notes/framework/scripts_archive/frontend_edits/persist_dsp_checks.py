"""dsp_checks.cpp: the scope's trigger queue and non-overlapping traces, and the persistence picture (Section 23)."""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")


def rep(old, new):
    global s
    assert s.count(old) == 1, old[:70]
    s = s.replace(old, new)


rep('''#include "nco.h"
#include "fra.h"
''', '''#include "nco.h"
#include "fra.h"
#include "persistence.h"
''')

rep('''// cross-spectra, the scope trigger, and the frequency-response methods.''',
    '''// cross-spectra, the scope trigger and its persistence picture, and the frequency-response methods.''')

# the scope modes check: traces do not overlap any more
rep('''    // Scope modes on the clean sine, fed in blocks of 480 frames: normal mode takes traces at triggers 1 period
    // apart (holdoff 0); auto mode without a trigger in sight (level above the signal) gives untriggered traces.
''', '''    // Scope modes on the clean sine, fed in blocks of 480 frames: normal mode takes a trace at every trigger whose trace
    // does not overlap the one before (holdoff 0; a span of two periods takes every other trigger); auto mode without
    // a trigger in sight (level above the signal) gives untriggered traces.
''')
rep('''    int counts[3] = {0, 0, 0};
    double worst_x0 = 0.0;
''', '''    int counts[3] = {0, 0, 0};
    double worst_x0 = 0.0;
    // The reference for normal mode: the rule of interfaces.md, Section 23.1, applied to the detector's own trigger
    // times. A trigger is accepted when its trace starts at or after the end of the trace accepted before it; it
    // becomes a trace once its post-trigger frames have arrived, here by the end of the second.
    uint32_t by_rule = 0;
    {
        TriggerDetector rd;
        trig_init(&rd, &sc.trigger);
        std::vector<double> rt(4000);
        const uint32_t rk = trig_scan(&rd, clean.data(), 1, 0, n, rt.data(), 4000);
        uint64_t accepted_end = 0;
        for (uint32_t i = 0; i < rk; ++i) {
            if (rt[i] + 1.0 < static_cast<double>(sc.pre_frames)) continue;
            const uint64_t start = static_cast<uint64_t>(std::floor(rt[i])) + 1 - sc.pre_frames;
            if (start < accepted_end) continue;
            accepted_end = start + sc.span;
            if (start + sc.span <= n) ++by_rule;
        }
    }
''')
rep('''    std::printf("  (traces in 1 s: normal %d, single %d, auto without triggers %d)\\n", counts[0], counts[1], counts[2]);
    check("scope, normal mode: at most one trace per block of 480 frames, here 100", counts[0], 100, 0);
''', '''    std::printf("  (traces in 1 s: normal %d, single %d, auto without triggers %d)\\n", counts[0], counts[1], counts[2]);
    check("scope, normal mode: a trace at every trigger whose trace does not overlap the one before", counts[0], by_rule,
          0);
''')

new_fn = r'''
// ---- the scope's persistence picture --------------------------------------------------------------------------------

// The weighted hits of one pixel of channel c: row r from the top, column x.
static double hits_at(const Persist* p, uint32_t c, uint32_t r, uint32_t x) {
    return p->hits[(static_cast<uint64_t>(c) * p->cfg.height + r) * p->cfg.width + x];
}

// Scope traces fed as one piece of n frames and then taken until none is ready; returns how many.
static uint32_t traces_in_one_piece(ScopeState* s, const float* x, uint32_t n, double* worst_from_grid) {
    ScopeTrace tr;
    uint32_t count = 0;
    *worst_from_grid = 0.0;
    bool got = scope_feed(s, x, 1, 0, n, true, n, &tr);
    while (got) {
        ++count;
        *worst_from_grid = std::max(*worst_from_grid, std::fabs(tr.trigger_time - 48.0 * std::round(tr.trigger_time / 48.0)));
        got = scope_feed(s, nullptr, 1, n, 0, true, n, &tr);
    }
    return count;
}

static void check_persistence() {
    std::printf("scope persistence: every trace, and the picture of them\n");
    // Every trigger in a piece becomes a trace, however many there are: 1 s of a 1 kHz sine fed as one piece has its
    // rising zero crossings at 48 m frames, m = 1 .. 999; with a span of 24 frames (half a period) no two traces
    // overlap, so all 999 are taken, although the detector reports 64 triggers per scan.
    const uint32_t n = kFs;
    std::vector<float> sine(n);
    for (uint32_t i = 0; i < n; ++i) sine[i] = static_cast<float>(0.5 * std::sin(2.0 * kPiD * 1000.0 * i / kFs));
    ScopeConfig sc;
    std::memset(&sc, 0, sizeof(sc));
    sc.trigger.type = TRIG_EDGE;
    sc.trigger.slope = SLOPE_RISING;
    sc.trigger.level = 0.0;
    sc.mode = TRIG_NORMAL;
    sc.span = 24;
    sc.pre_frames = 12;
    sc.auto_timeout = 4800;
    ScopeState s;
    scope_init(&s, &sc);
    double worst = 0.0;
    check("one piece of 1 s with 999 rising edges: every edge gives a trace", traces_in_one_piece(&s, sine.data(), n, &worst),
          999, 0);
    check("each trace's trigger at its crossing (largest distance from 48 m, frames)", worst, 0.0, 1e-3);
    // The generator trigger likewise: a 1 kHz tone from index 0 with Delta = 0.25 frames triggers at 48 m + 0.25; the
    // trigger at 0.25 has too few frames before it, so m = 1 .. 999 give traces.
    sc.trigger.type = TRIG_GENERATOR;
    sc.trigger.ref_index0 = 0;
    sc.trigger.ref_phase0 = 0;
    sc.trigger.ref_step = nco_step(1000.0, kFs);
    sc.trigger.ref_delta = 0.25;
    scope_init(&s, &sc);
    check("generator trigger, one piece of 1 s: every trigger gives a trace",
          traces_in_one_piece(&s, nullptr, n, &worst), 999, 0);
    check("generator trigger: at 48 m + 0.25 (largest distance from 48 m, frames)", worst, 0.25, 1e-6);

    // The picture: 64 columns by 32 rows over levels -1 .. 1 FS (16 rows per FS: a level v lies on row (1 - v) 16), a
    // span of 640 frames with the trigger 320 frames in. A trace's first frame lies 0.3 frames after the left edge, so
    // sample j lies at column 0.03 + 0.1 j: no sample and no midpoint between two samples falls on a column border.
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
    const uint64_t span = 640, pre = 320;
    std::vector<float> tr(span);
    uint64_t first = 1000;
    auto add = [&](Persist* p, double t_offset = 0.0) {
        const bool ok = persist_add(p, tr.data(), 1, first, span, static_cast<double>(first + pre) - 0.3 + t_offset, pre,
                                    span, kFs);
        first += span;
        return ok;
    };
    auto flat = [&](float v) { std::fill(tr.begin(), tr.end(), v); };
    Persist p;
    std::memset(&p, 0, sizeof(p));
    PersistConfig bad = pc;
    bad.width = 66;
    check("persistence refuses a width that is not a multiple of 4", persist_set(&p, &bad, 1), 0, 0);
    bad = pc;
    bad.y_min[0] = 1.0f;
    check("persistence refuses an empty level range", persist_set(&p, &bad, 1), 0, 0);

    // Fading in records (length 8): record 0 on row 8 (0.5 FS), records 1 .. 7 on row 16, record 8 on row 24 (-0.5 FS).
    // A hit 8 records old counts exp(-8 ln(255) / 8) = 1/255 of a fresh one.
    check("persistence set: 64 x 32, length 8 records", persist_set(&p, &pc, 1), 1, 0);
    flat(0.5f);
    add(&p);
    flat(0.0f);
    for (int k = 1; k <= 7; ++k) add(&p);
    flat(-0.5f);
    add(&p);
    check("records: a hit 8 records old over a fresh hit (length 8)", hits_at(&p, 0, 8, 10) / hits_at(&p, 0, 24, 10),
          1.0 / 255.0, 1e-12);

    // A trace that overlaps the one counted before it is not counted.
    first -= span / 2;
    const uint64_t records = p.records;
    check("a trace overlapping the one before is skipped", add(&p) ? 1 : 0, 0, 0);
    check("skipped traces counted, records unchanged", static_cast<double>(p.skipped) + 100.0 * (p.records - records), 1, 0);
    first += span;

    // Fading in seconds (length 0.5 s): a trace, then another 0.5 s (24000 frames) later: the first counts 1/255; the
    // whole picture fades by exp(-ln(255) dt / 0.5 s) after the latest trace, so that its brightest pixel, 255 at once,
    // reads 255 sqrt(1/255) = 16 after another 0.5 s.
    pc.flags = PERSIST_ON | PERSIST_SECONDS;
    pc.length = 0.5;
    check("persistence set: length 0.5 s", persist_set(&p, &pc, 1), 1, 0);
    flat(0.5f);
    add(&p);
    first += 24000 - span;
    flat(-0.5f);
    add(&p);
    check("seconds: a hit 0.5 s old over a fresh hit (length 0.5 s)", hits_at(&p, 0, 8, 10) / hits_at(&p, 0, 24, 10),
          1.0 / 255.0, 1e-9);
    const double t_last = p.last_u;
    check("seconds: no fade at the latest trace", persist_fade(&p, t_last), 1.0, 0.0);
    check("seconds: fade 0.5 s after the latest trace", persist_fade(&p, t_last + 0.5), 1.0 / 255.0, 1e-12);
    std::vector<uint8_t> img(64 * 32);
    persist_encode(&p, 0, persist_fade(&p, t_last + 0.5), img.data());
    check("seconds: the brightest pixel 0.5 s after the latest trace (byte)", img[24 * 64 + 10], 16, 0);

    // Rescaling: with a length of 1 record a trace weighs 255 times the one before, and the buffer is rescaled every
    // 108 records or so. 200 records alternating between rows 8 and 24: row 24 holds the odd records, each 255 times
    // the even one before it, so its hits are 255 times row 8's, however often the buffer was rescaled.
    pc.flags = PERSIST_ON;
    pc.length = 1.0;
    check("persistence set: length 1 record", persist_set(&p, &pc, 1), 1, 0);
    for (int k = 0; k < 200; ++k) {
        flat(k % 2 == 0 ? 0.5f : -0.5f);
        add(&p);
    }
    std::printf("  (the weights' origin moved to record %.0f by rescaling)\n", p.u0);
    check("rescaled: the buffer was rescaled (weights' origin after record 100)", p.u0 > 100.0 ? 1 : 0, 1, 0);
    check("rescaled: the odd records over the even ones", hits_at(&p, 0, 24, 10) / hits_at(&p, 0, 8, 10), 255.0,
          255.0 * 1e-9);

    // Counting per record: a step from -0.9 FS (row 30.4) to +0.9 FS (row 1.6) between samples 324 and 325, both in
    // column 32. One trace hits every pixel at most once: 32 columns on row 30, 31 on row 1, and rows 1 .. 30 of column
    // 32, 93 pixels.
    pc.length = 0.0;  // infinite persistence: the hits are plain counts
    check("persistence set: infinite, per record", persist_set(&p, &pc, 1), 1, 0);
    for (uint64_t j = 0; j < span; ++j) tr[j] = j <= 324 ? -0.9f : 0.9f;
    add(&p);
    double top = 0.0, edge = 0.0;
    uint32_t lit = 0;
    for (uint32_t r = 0; r < 32; ++r)
        for (uint32_t x = 0; x < 64; ++x) {
            const double h = hits_at(&p, 0, r, x);
            top = std::max(top, h);
            if (h > 0.0) ++lit;
            if (x == 32) edge += h;
        }
    check("per record: no pixel counted twice in one trace (largest hits)", top, 1.0, 0.0);
    check("per record: pixels hit by the step (32 + 31 flat, 30 in the step's column)", lit, 93, 0);
    check("per record: the step's column filled from row 1 to row 30 (hits)", edge, 30.0, 0.0);
    persist_encode(&p, 0, 1.0, img.data());
    uint32_t full = 0;
    for (uint8_t b : img) full += b == 255 ? 1u : 0u;
    check("per record: every pixel hit by the one trace reads 255", full, 93, 0);
    // Two traces on row 8 and one on row 24: row 24 holds half the hits of row 8 and reads 255 sqrt(1/2) = 180.
    persist_clear(&p);
    flat(0.5f);
    add(&p);
    add(&p);
    flat(-0.5f);
    add(&p);
    persist_encode(&p, 0, 1.0, img.data());
    check("share: a pixel with the most hits (byte)", img[8 * 64 + 10], 255, 0);
    check("share: a pixel with half the most hits, 255 sqrt(1/2) (byte)", img[24 * 64 + 10], 180, 0);

    // Counting per sample: every interval between two samples adds one, spread along its line. The step's trace has
    // 639 intervals; a flat pixel holds the 10 intervals whose midpoints (column 0.08 + 0.1 j) lie in its column; the
    // step's own interval crosses 28.8 rows and is spread as 29 parts of 1/29 over rows 2 .. 29.
    pc.flags = PERSIST_ON | PERSIST_PER_SAMPLE;
    check("persistence set: infinite, per sample", persist_set(&p, &pc, 1), 1, 0);
    for (uint64_t j = 0; j < span; ++j) tr[j] = j <= 324 ? -0.9f : 0.9f;
    add(&p);
    double total = 0.0, steep = 0.0, steep_top = 0.0;
    for (uint32_t r = 0; r < 32; ++r)
        for (uint32_t x = 0; x < 64; ++x) {
            const double h = hits_at(&p, 0, r, x);
            total += h;
            if (x == 32 && r >= 2 && r <= 29) {
                steep += h;
                steep_top = std::max(steep_top, h);
            }
        }
    check("per sample: one per interval in all (639 intervals)", total, 639.0, 1e-9);
    check("per sample: a flat pixel holds the 10 intervals that dwell in it", hits_at(&p, 0, 30, 10), 10.0, 1e-12);
    check("per sample: the step's interval spread over the rows it crosses (sum)", steep, 1.0, 1e-12);
    check("per sample: no part of the step above 2/29", steep_top <= 2.0 / 29.0 + 1e-12 ? 1 : 0, 1, 0);
    persist_free(&p);
}
'''

rep('''// ---- frequency response from a sweep and from stepped sines ---------------------------------------------------------
''', new_fn.lstrip("\n") + '''
// ---- frequency response from a sweep and from stepped sines ---------------------------------------------------------
''')
rep('''    check_trigger();
    check_fra();''', '''    check_trigger();
    check_persistence();
    check_fra();''')

p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("ok")
