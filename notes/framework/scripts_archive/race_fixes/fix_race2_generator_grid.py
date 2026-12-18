"""RACE-2 of race_audit.md: the generator trigger follows its tone's grid, not each published reference. The main loop
compares the tone's step and its phase at output index 0 with those the trigger was set with, so a change of level
alone (a new reference on the same grid) changes nothing; a real change (frequency, phase, start, stop, or Delta Set)
writes the new grid into the running scope (live_scope_follow_generator), keeping its settings, Stop, Single's held
trace and its queue, and restarting only the average. A reference still being written (a busy sequence count) is read
again at the next pass instead of being taken as silence. Edits gen_commands.h/.cpp, live.h/.cpp, engine_main.cpp and
core_checks.cpp.
Usage: python fix_race2_generator_grid.py <repository root>"""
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


edit("engine/src/gen_commands.h", [
    ("bool gen_commands_tone_reference(GenCommandQueue* q, uint32_t t, uint64_t* index0, uint64_t* phase0, uint64_t* step);\n",
     "// *busy (if given) is set when the reference was being written at every try: false is then not \"silent\" (RACE-2).\n"
     "bool gen_commands_tone_reference(GenCommandQueue* q, uint32_t t, uint64_t* index0, uint64_t* phase0, uint64_t* step,\n"
     "                                 bool* busy = nullptr);\n"),
])

edit("engine/src/gen_commands.cpp", [
    ("bool gen_commands_tone_reference(GenCommandQueue* q, uint32_t t, uint64_t* index0, uint64_t* phase0, uint64_t* step) {\n"
     "    if (t >= kMaxTones) return false;\n"
     "    ToneReference* r = &q->tone_ref[t];\n"
     "    for (int tries = 0; tries < 1000; ++tries) {\n",
     "bool gen_commands_tone_reference(GenCommandQueue* q, uint32_t t, uint64_t* index0, uint64_t* phase0, uint64_t* step,\n"
     "                                 bool* busy) {\n"
     "    if (busy != nullptr) *busy = false;\n"
     "    if (t >= kMaxTones) return false;\n"
     "    ToneReference* r = &q->tone_ref[t];\n"
     "    for (int tries = 0; tries < 1000; ++tries) {\n"),
    ("        *index0 = a;\n        *phase0 = b;\n        *step = c;\n        return true;\n    }\n    return false;\n}\n\n"
     "bool gen_commands_source_reference(",
     "        *index0 = a;\n        *phase0 = b;\n        *step = c;\n        return true;\n    }\n"
     "    if (busy != nullptr) *busy = true;\n"
     "    return false;\n}\n\n"
     "bool gen_commands_source_reference("),
])

edit("engine/src/live.h", [
    ("void live_scope_off(Live* L);\n",
     "void live_scope_off(Live* L);\n"
     "// The generator trigger's new reference (its tone on a new grid, or a new offset Delta) written into the scope: its\n"
     "// settings, whether it is on, Single's held trace and the triggers waiting stay; the average starts again, since its\n"
     "// records would now lie on another grid (race_audit.md, RACE-2).\n"
     "void live_scope_follow_generator(Live* L, const TriggerConfig* trig);\n"),
])

edit("engine/src/live.cpp", [
    ("void live_scope_off(Live* L) { L->scope_on = false; }\n",
     "void live_scope_off(Live* L) { L->scope_on = false; }\n\n"
     "void live_scope_follow_generator(Live* L, const TriggerConfig* trig) {\n"
     "    TriggerConfig* held[] = {&L->scope_set.scope.trigger, &L->scope.cfg.trigger, &L->scope.det.cfg};\n"
     "    for (TriggerConfig* c : held) {\n"
     "        c->ref_index0 = trig->ref_index0;\n"
     "        c->ref_phase0 = trig->ref_phase0;\n"
     "        c->ref_step = trig->ref_step;\n"
     "        c->ref_delta = trig->ref_delta;\n"
     "    }\n"
     "    if (L->scope_on && L->savg_ready && scope_average_on(&L->savg)) savg_restart(L);\n"
     "}\n"),
])

edit("engine/apps/engine_main.cpp", [
    ("// Fill the generator trigger's reference from the tone's published phase. False if the tone does not play.\n"
     "static bool fill_generator_reference(GenCommandQueue* q, uint32_t tone, double delta, TriggerConfig* tc,\n"
     "                                     ScopeKeep* keep) {\n"
     "    uint64_t i0 = 0, p0 = 0, st = 0;\n"
     "    const bool playing = q != nullptr && gen_commands_tone_reference(q, tone, &i0, &p0, &st);\n"
     "    tc->ref_index0 = i0;\n"
     "    tc->ref_phase0 = p0;\n"
     "    tc->ref_step = playing ? st : 0;  // 0: no tone, so no trigger (auto mode then shows untriggered traces)\n"
     "    tc->ref_delta = delta;\n"
     "    keep->tone_index0 = i0;\n"
     "    keep->tone_phase0 = p0;\n"
     "    keep->tone_step = tc->ref_step;\n"
     "    return playing;\n"
     "}\n",
     "// Write a tone's reference (step 0: no tone) into the generator trigger and its keep.\n"
     "static void take_generator_reference(TriggerConfig* tc, ScopeKeep* keep, uint64_t i0, uint64_t p0, uint64_t st,\n"
     "                                     double delta) {\n"
     "    tc->ref_index0 = i0;\n"
     "    tc->ref_phase0 = p0;\n"
     "    tc->ref_step = st;\n"
     "    tc->ref_delta = delta;\n"
     "    keep->tone_index0 = i0;\n"
     "    keep->tone_phase0 = p0;\n"
     "    keep->tone_step = st;\n"
     "}\n\n"
     "// Fill the generator trigger's reference from the tone's published phase. False if the tone does not play.\n"
     "static bool fill_generator_reference(GenCommandQueue* q, uint32_t tone, double delta, TriggerConfig* tc,\n"
     "                                     ScopeKeep* keep) {\n"
     "    uint64_t i0 = 0, p0 = 0, st = 0;\n"
     "    const bool playing = q != nullptr && gen_commands_tone_reference(q, tone, &i0, &p0, &st);\n"
     "    take_generator_reference(tc, keep, i0, p0, playing ? st : 0, delta);  // 0: no tone, so no trigger (auto mode\n"
     "                                                                          // then shows untriggered traces)\n"
     "    return playing;\n"
     "}\n\n"
     "// Whether a tone's reference (i0, p0, st) lies on the grid the trigger was set with: the same step and the same phase\n"
     "// at output index 0. A change of level alone republishes the reference at a new index on the same grid, and must not\n"
     "// disturb the trigger (race_audit.md, RACE-2).\n"
     "static bool same_grid(const ScopeKeep& k, uint64_t i0, uint64_t p0, uint64_t st) {\n"
     "    if (st != k.tone_step) return false;\n"
     "    return st == 0 || p0 - st * i0 == k.tone_phase0 - k.tone_step * k.tone_index0;\n"
     "}\n"),
    ("            // The generator trigger follows its tone: when the render thread has published a new reference for it\n"
     "            // (a new frequency, or the tone started or stopped), the scope is set again.\n"
     "            if (scope.set && scope.s.scope.trigger.type == TRIG_GENERATOR) {\n"
     "                uint64_t i0 = 0, p0 = 0, st = 0;\n"
     "                if (queue == nullptr || !gen_commands_tone_reference(queue, scope.tone, &i0, &p0, &st)) st = 0;\n"
     "                if (st != scope.tone_step || (st != 0 && (i0 != scope.tone_index0 || p0 != scope.tone_phase0))) {\n"
     "                    fill_generator_reference(queue, scope.tone, delta, &scope.s.scope.trigger, &scope);\n"
     "                    live_set_scope(&live, &scope.s);\n"
     "                }\n"
     "            }\n"
     "            if (rectrig.k.set && rectrig.k.s.scope.trigger.type == TRIG_GENERATOR) {  // the recording trigger's too\n"
     "                ScopeKeep& k = rectrig.k;\n"
     "                uint64_t i0 = 0, p0 = 0, st = 0;\n"
     "                if (queue == nullptr || !gen_commands_tone_reference(queue, k.tone, &i0, &p0, &st)) st = 0;\n"
     "                if (st != k.tone_step || (st != 0 && (i0 != k.tone_index0 || p0 != k.tone_phase0))) {\n"
     "                    fill_generator_reference(queue, k.tone, delta, &k.s.scope.trigger, &k);\n"
     "                    live_rec_trigger_reconfigure(&live, &k.s.scope.trigger);\n"
     "                }\n"
     "            }\n",
     "            // The generator trigger follows its tone: when the render thread has put the tone on a new grid (a new\n"
     "            // frequency or phase, or the tone started or stopped), the new grid is written into the running trigger,\n"
     "            // whose settings, Stop and Single stay; a change of level alone leaves the grid, and the trigger, as they\n"
     "            // are. A reference that was being written is read again at the next pass (race_audit.md, RACE-2).\n"
     "            auto follow_tone = [&](ScopeKeep& k, bool rec) {\n"
     "                uint64_t i0 = 0, p0 = 0, st = 0;\n"
     "                bool busy = false;\n"
     "                if (queue == nullptr || !gen_commands_tone_reference(queue, k.tone, &i0, &p0, &st, &busy)) st = 0;\n"
     "                if (busy || same_grid(k, i0, p0, st)) return;\n"
     "                take_generator_reference(&k.s.scope.trigger, &k, i0, p0, st, delta);\n"
     "                if (rec) live_rec_trigger_reconfigure(&live, &k.s.scope.trigger);  // the recording trigger's too\n"
     "                else live_scope_follow_generator(&live, &k.s.scope.trigger);\n"
     "            };\n"
     "            if (scope.set && scope.s.scope.trigger.type == TRIG_GENERATOR) follow_tone(scope, false);\n"
     "            if (rectrig.k.set && rectrig.k.s.scope.trigger.type == TRIG_GENERATOR) follow_tone(rectrig.k, true);\n"),
    ("                if (live_ready && scope.set && scope.s.scope.trigger.type == TRIG_GENERATOR) {\n"
     "                    fill_generator_reference(queue, scope.tone, delta, &scope.s.scope.trigger, &scope);\n"
     "                    live_set_scope(&live, &scope.s);\n"
     "                }\n",
     "                if (live_ready && scope.set && scope.s.scope.trigger.type == TRIG_GENERATOR) {\n"
     "                    fill_generator_reference(queue, scope.tone, delta, &scope.s.scope.trigger, &scope);\n"
     "                    live_scope_follow_generator(&live, &scope.s.scope.trigger);  // Stop and Single stay (RACE-2)\n"
     "                }\n"),
])

CHECK = r'''
// The generator trigger's new reference written into the running scope (race_audit.md, RACE-2): Stop and Single's held
// trace stay, the detector takes the new grid.
static void check_generator_follow() {
    std::printf("RACE-2: the generator trigger's new grid keeps the scope's Stop and Single\n");
    TestStream t;
    test_stream(&t, 1 << 17, 2, 480, 1024);
    ResultSlotRequest req[kLiveSlots];
    live_slot_requests(0, 2, 1000, 8192, req);
    const uint64_t bytes = results_layout_bytes(req, kLiveSlots);
    Block mem = block_alloc(bytes);
    results_init(mem.p, bytes, req, kLiveSlots, 1234);
    Live L;
    check("RACE-2: live processor set up", live_init(&L, &t.v, mem.p, 0, 1, 48000, 8192), 1, 0);
    LiveScopeSettings ss;
    std::memset(&ss, 0, sizeof(ss));
    ss.scope.trigger.type = TRIG_GENERATOR;
    ss.scope.trigger.ref_step = 0x0555555555555555ull;  // 1 kHz at 48 kHz (2^64 / 48)
    ss.scope.mode = TRIG_SINGLE;
    ss.scope.span = 480;
    ss.scope.pre_frames = 120;
    ss.scope.auto_timeout = 4800;
    ss.max_points = 1000;
    check("RACE-2: a Single scope on the generator trigger set", live_set_scope(&L, &ss), 1, 0);
    L.scope.stopped = true;  // Single has taken its trace
    TriggerConfig moved = ss.scope.trigger;
    moved.ref_step = 0x02AAAAAAAAAAAAAAull;  // 500 Hz
    moved.ref_index0 = 4800;
    moved.ref_phase0 = 123;
    moved.ref_delta = 37.5;
    live_scope_follow_generator(&L, &moved);
    check("RACE-2: Single's held trace stays (stopped)", L.scope.stopped ? 1 : 0, 1, 0);
    check("RACE-2: the scope stays on", L.scope_on ? 1 : 0, 1, 0);
    check("RACE-2: the detector, the scope's settings and the kept settings take the new grid",
          L.scope.det.cfg.ref_step == moved.ref_step && L.scope.cfg.trigger.ref_index0 == 4800 &&
                  L.scope_set.scope.trigger.ref_delta == 37.5 && L.scope.det.cfg.ref_phase0 == 123
              ? 1
              : 0,
          1, 0);
    live_scope_off(&L);
    live_scope_follow_generator(&L, &ss.scope.trigger);
    check("RACE-2: a stopped scope stays stopped", L.scope_on ? 1 : 0, 0, 0);
    live_free(&L);
    block_free(&mem);
    block_free(&t.mem);
}
'''

edit("engine/diagnostics/core_checks.cpp", [
    ("\nint main() {\n    std::printf(\"checks of the engine core\\n\");\n",
     CHECK + "\nint main() {\n    std::printf(\"checks of the engine core\\n\");\n"),
    ("    check_live_persist();\n    check_live_xy_persist();\n",
     "    check_live_persist();\n    check_generator_follow();\n    check_live_xy_persist();\n"),
])
