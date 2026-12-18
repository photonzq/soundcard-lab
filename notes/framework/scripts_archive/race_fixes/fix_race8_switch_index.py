"""RACE-8 of race_audit.md: a generator trigger's new grid holds only from the input index its change reaches, the change's
output index plus Delta. TriggerConfig keeps the grid before the change and that switch index; trig_generator_next
places triggers on the previous grid before the switch (none when the tone had not played) and on the new one from it.
The render thread publishes the output index of a tone's stop as it does a start's, so that a stop gets its switch too.
Edits trigger.h/.cpp, gen_commands.cpp, live.cpp, engine_main.cpp and dsp_checks.cpp.
Usage: python fix_race8_switch_index.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: {n} matches for {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(rel, len(pairs), "edits")


edit("engine/src/trigger.h", [
    ("    uint64_t ref_phase;      // the trigger phase (0: the sine's rising zero crossing)\n};\n",
     "    uint64_t ref_phase;      // the trigger phase (0: the sine's rising zero crossing)\n"
     "    // TRIG_GENERATOR: the grid above holds from input index switch_index on, where its change (made at output index\n"
     "    // ref_index0) reaches the input; the frames before it still carry the tone as it was, on the grid below (prev_step\n"
     "    // 0: the tone did not play, so no trigger before the switch). switch_index 0: the grid above holds throughout\n"
     "    // (race_audit.md, RACE-8).\n"
     "    uint64_t prev_index0;\n"
     "    uint64_t prev_phase0;\n"
     "    uint64_t prev_step;\n"
     "    double prev_delta;\n"
     "    double switch_index;\n"
     "};\n"),
    ("// TRIG_GENERATOR: the first trigger time at or after input index t (fractional), or a negative value without a tone.\n",
     "// TRIG_GENERATOR: the first trigger time at or after input index t (fractional), or a negative value without a tone;\n"
     "// before switch_index on the previous grid, from it on the present one.\n"),
])

edit("engine/src/trigger.cpp", [
    ("double trig_generator_next(const TriggerConfig* c, double t) {\n"
     "    if (c->ref_step == 0) return -1.0;\n"
     "    const double period = kTwoTo64 / static_cast<double>(c->ref_step);  // frames per cycle\n"
     "    const double a = static_cast<double>(c->ref_phase - c->ref_phase0) / static_cast<double>(c->ref_step);\n"
     "    const double base = static_cast<double>(c->ref_index0) + a + c->ref_delta;  // one trigger time\n"
     "    double m = std::ceil((t - base) / period);\n"
     "    double tt = base + m * period;\n"
     "    if (tt < t) tt += period;  // rounding\n"
     "    return tt;\n"
     "}\n",
     "// The first trigger time at or after t on one grid: the tone's phase phase0 at output index index0, its step per frame\n"
     "// (0: no tone, no trigger), Delta, and the trigger phase.\n"
     "static double grid_next(uint64_t index0, uint64_t phase0, uint64_t step, double delta, uint64_t phase, double t) {\n"
     "    if (step == 0) return -1.0;\n"
     "    const double period = kTwoTo64 / static_cast<double>(step);  // frames per cycle\n"
     "    const double a = static_cast<double>(phase - phase0) / static_cast<double>(step);\n"
     "    const double base = static_cast<double>(index0) + a + delta;  // one trigger time\n"
     "    double m = std::ceil((t - base) / period);\n"
     "    double tt = base + m * period;\n"
     "    if (tt < t) tt += period;  // rounding\n"
     "    return tt;\n"
     "}\n\n"
     "double trig_generator_next(const TriggerConfig* c, double t) {\n"
     "    if (t < c->switch_index) {  // input that still carries the tone as it was before its last change (RACE-8)\n"
     "        const double tp = grid_next(c->prev_index0, c->prev_phase0, c->prev_step, c->prev_delta, c->ref_phase, t);\n"
     "        if (tp >= 0.0 && tp < c->switch_index) return tp;\n"
     "        t = c->switch_index;\n"
     "    }\n"
     "    return grid_next(c->ref_index0, c->ref_phase0, c->ref_step, c->ref_delta, c->ref_phase, t);\n"
     "}\n"),
])

edit("engine/src/gen_commands.cpp", [
    ("    const int s = q->source[t];\n"
     "    if (s < 0) {\n"
     "        r->playing = 0;\n"
     "    } else {\n"
     "        const ToneState* ts = &g->src[s].tone;\n"
     "        r->playing = 1;\n"
     "        r->index0 = index;\n",
     "    const int s = q->source[t];\n"
     "    if (s < 0) {\n"
     "        r->playing = 0;\n"
     "        r->index0 = index;  // where it stopped: the generator trigger's switch (race_audit.md, RACE-8)\n"
     "    } else {\n"
     "        const ToneState* ts = &g->src[s].tone;\n"
     "        r->playing = 1;\n"
     "        r->index0 = index;\n"),
    ("        if (r->seq.load(std::memory_order_relaxed) != s1) continue;\n"
     "        if (!playing) return false;\n"
     "        *index0 = a;\n"
     "        *phase0 = b;\n"
     "        *step = c;\n"
     "        return true;\n"
     "    }\n"
     "    if (busy != nullptr) *busy = true;\n",
     "        if (r->seq.load(std::memory_order_relaxed) != s1) continue;\n"
     "        *index0 = a;  // a silent tone's: the output index of its stop (RACE-8)\n"
     "        if (!playing) return false;\n"
     "        *phase0 = b;\n"
     "        *step = c;\n"
     "        return true;\n"
     "    }\n"
     "    if (busy != nullptr) *busy = true;\n"),
])

edit("engine/src/live.cpp", [
    ("        c->ref_step = trig->ref_step;\n        c->ref_delta = trig->ref_delta;\n    }\n",
     "        c->ref_step = trig->ref_step;\n        c->ref_delta = trig->ref_delta;\n"
     "        c->prev_index0 = trig->prev_index0;  // and the grid before the change, up to its switch (RACE-8)\n"
     "        c->prev_phase0 = trig->prev_phase0;\n"
     "        c->prev_step = trig->prev_step;\n"
     "        c->prev_delta = trig->prev_delta;\n"
     "        c->switch_index = trig->switch_index;\n"
     "    }\n"),
])

edit("engine/apps/engine_main.cpp", [
    ("    take_generator_reference(tc, keep, i0, p0, playing ? st : 0, delta);  // 0: no tone, so no trigger (auto mode\n"
     "                                                                          // then shows untriggered traces)\n"
     "    return playing;\n"
     "}\n",
     "    take_generator_reference(tc, keep, i0, p0, playing ? st : 0, delta);  // 0: no tone, so no trigger (auto mode\n"
     "                                                                          // then shows untriggered traces)\n"
     "    tc->prev_index0 = tc->prev_phase0 = tc->prev_step = 0;  // the grid holds throughout (RACE-8)\n"
     "    tc->prev_delta = 0.0;\n"
     "    tc->switch_index = 0.0;\n"
     "    return playing;\n"
     "}\n\n"
     "// The tone's new grid, from output index i0 (its change, or its stop) on: it reaches the input at i0 + Delta, and the\n"
     "// input frames before that still carry the tone as it was, so the grid before the change is kept for them\n"
     "// (race_audit.md, RACE-8).\n"
     "static void switch_generator_reference(TriggerConfig* tc, ScopeKeep* keep, uint64_t i0, uint64_t p0, uint64_t st,\n"
     "                                      double delta) {\n"
     "    tc->prev_index0 = tc->ref_index0;\n"
     "    tc->prev_phase0 = tc->ref_phase0;\n"
     "    tc->prev_step = tc->ref_step;\n"
     "    tc->prev_delta = tc->ref_delta;\n"
     "    take_generator_reference(tc, keep, i0, p0, st, delta);\n"
     "    tc->switch_index = static_cast<double>(i0) + delta;\n"
     "}\n"),
    ("                if (busy || same_grid(k, i0, p0, st)) return;\n"
     "                take_generator_reference(&k.s.scope.trigger, &k, i0, p0, st, delta);\n",
     "                if (busy || same_grid(k, i0, p0, st)) return;\n"
     "                switch_generator_reference(&k.s.scope.trigger, &k, i0, p0, st, delta);  // from i0 + Delta (RACE-8)\n"),
])

CHECK = r'''
    // RACE-8: the tone moved from 500 Hz to 1 kHz at output index 4800; with Delta = 123.25 the change reaches the input at
    // 4923.25. Before it the triggers lie on the old grid (500 Hz from index 0, every 96 frames from 123.25), from it on
    // the new one (1 kHz from 4800, every 48 frames from 4923.25), which here starts where the old one's 50th falls.
    std::memset(&tc, 0, sizeof(tc));
    tc.type = TRIG_GENERATOR;
    tc.prev_index0 = 0;
    tc.prev_phase0 = 0;
    tc.prev_step = nco_step(500.0, kFs);
    tc.prev_delta = 123.25;
    tc.ref_index0 = 4800;
    tc.ref_phase0 = 0;
    tc.ref_step = nco_step(1000.0, kFs);
    tc.ref_delta = 123.25;
    tc.switch_index = 4923.25;
    trig_init(&d, &tc);
    k = trig_scan(&d, nullptr, 1, 4600, 480, t.data(), 100);
    double worst_before = 0.0, worst_after = 0.0;
    uint32_t before = 0;
    for (uint32_t i = 0; i < k; ++i) {
        if (t[i] < 4923.25) {
            ++before;
            worst_before = std::max(worst_before, std::fabs(t[i] - (123.25 + 96.0 * std::round((t[i] - 123.25) / 96.0))));
        } else {
            worst_after = std::max(worst_after, std::fabs(t[i] - (4923.25 + 48.0 * std::round((t[i] - 4923.25) / 48.0))));
        }
    }
    check("RACE-8: before the switch, the old grid's triggers (3 of 500 Hz in 4600 .. 4923.25)", before, 3, 0);
    check("RACE-8: ... on the old grid (largest error, frames)", worst_before, 0.0, 1e-6);
    check("RACE-8: from the switch, the new grid's (4923.25 .. 5080: 4)", k - before, 4, 0);
    check("RACE-8: ... on the new grid (largest error, frames)", worst_after, 0.0, 1e-6);
    tc.prev_step = 0;  // the tone started at 4800: no trigger before the switch
    trig_init(&d, &tc);
    k = trig_scan(&d, nullptr, 1, 4600, 480, t.data(), 100);
    check("RACE-8: a tone just started: the first trigger at the switch", k > 0 ? t[0] : -1.0, 4923.25, 1e-9);
    tc.prev_step = nco_step(500.0, kFs);  // the tone stopped at 4800: the old grid's triggers, then none
    tc.ref_step = 0;
    trig_init(&d, &tc);
    k = trig_scan(&d, nullptr, 1, 4600, 960, t.data(), 100);
    check("RACE-8: a tone stopped: only the old grid's 3 triggers before the switch", k, 3, 0);
    check("RACE-8: ... the last before the switch", k > 0 ? t[k - 1] : -1.0, 123.25 + 96.0 * 49, 1e-6);
'''

edit("engine/diagnostics/dsp_checks.cpp", [
    ("    check(\"generator trigger: at n_out + Delta (largest error, frames)\", worst, 0.0, 1e-6);\n",
     "    check(\"generator trigger: at n_out + Delta (largest error, frames)\", worst, 0.0, 1e-6);\n" + CHECK),
])
