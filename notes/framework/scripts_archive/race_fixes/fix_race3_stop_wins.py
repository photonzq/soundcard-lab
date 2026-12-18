"""RACE-3 of race_audit.md: a start accepted before a Stop never plays after it. The command thread checks for a stop
again right before it posts a tone or source start ("Stopped while starting."); as a backstop, every posted change
carries the stop the render thread had applied when the command was taken (gen_commands_accept), and the render
thread drops a tone start, a source start or rebuild, or an FRA start whose stamp is older than the stop it has
applied since, counting it; the command thread logs the count to the console. Edits gen_commands.h/.cpp,
engine_main.cpp and command_checks.cpp.
Usage: python fix_race3_stop_wins.py <repository root>"""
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
    ("    GenFilter* filter;\n    GfStream* stream;\n};\n",
     "    GenFilter* filter;\n    GfStream* stream;\n"
     "    // Set by gen_commands_post: the stop the render thread had applied when the command thread took the command\n"
     "    // (gen_commands_accept). A tone start, a source start or rebuild, or an FRA start with an older stamp than the\n"
     "    // stop applied by the time it is taken is dropped: Stop wins (race_audit.md, RACE-3).\n"
     "    uint64_t stop_gen;\n"
     "};\n"),
    ("    std::atomic<uint32_t> dropped;        // source changes dropped because the generator was full\n",
     "    std::atomic<uint32_t> dropped;        // source changes dropped because the generator was full\n"
     "    std::atomic<uint64_t> dropped_by_stop;  // starts dropped because a Stop overtook them (RACE-3; render thread)\n"
     "    uint64_t post_stop;                   // command thread only: the stamp gen_commands_post gives (stop_gen)\n"),
])

edit("engine/src/gen_commands.cpp", [
    ("    q->dropped.store(0, std::memory_order_relaxed);\n    q->fra_ticket.store(0, std::memory_order_relaxed);\n",
     "    q->dropped.store(0, std::memory_order_relaxed);\n"
     "    q->dropped_by_stop.store(0, std::memory_order_relaxed);\n"
     "    q->post_stop = 0;\n"
     "    q->fra_ticket.store(0, std::memory_order_relaxed);\n"),
    ("bool gen_commands_post(GenCommandQueue* q, const GenCommand* c) {\n"
     "    uint64_t h = q->head.load(std::memory_order_relaxed);\n"
     "    if (h - q->tail.load(std::memory_order_acquire) >= kGenQueue) return false;\n"
     "    q->items[h & (kGenQueue - 1)] = *c;\n",
     "void gen_commands_accept(GenCommandQueue* q) { q->post_stop = q->stop_seen.load(std::memory_order_acquire); }\n\n"
     "bool gen_commands_post(GenCommandQueue* q, const GenCommand* c) {\n"
     "    uint64_t h = q->head.load(std::memory_order_relaxed);\n"
     "    if (h - q->tail.load(std::memory_order_acquire) >= kGenQueue) return false;\n"
     "    q->items[h & (kGenQueue - 1)] = *c;\n"
     "    q->items[h & (kGenQueue - 1)].stop_gen = q->post_stop;\n"),
    ("            if (c->kind == GC_FILTER_SET && retire_room(q) < 3) break;\n"
     "            switch (c->kind) {\n",
     "            if (c->kind == GC_FILTER_SET && retire_room(q) < 3) break;\n"
     "            // A start taken by the command thread before a stop that this thread has applied since: built or queued\n"
     "            // while Stop went through, it is dropped, so that nothing plays after Stop (race_audit.md, RACE-3).\n"
     "            // Stops and filter changes always apply.\n"
     "            if ((c->kind == GC_TONE_SET || c->kind == GC_SOURCE_SET || c->kind == GC_FRA_SET) &&\n"
     "                c->stop_gen < q->stop_seen.load(std::memory_order_relaxed)) {\n"
     "                if (c->kind != GC_TONE_SET) retire_source(q, &c->source);\n"
     "                if (c->kind == GC_FRA_SET) {  // the FRA hears it as a refused start\n"
     "                    q->fra_start.store(UINT64_MAX, std::memory_order_relaxed);\n"
     "                    q->fra_ticket.store(c->ticket, std::memory_order_release);\n"
     "                }\n"
     "                q->dropped_by_stop.fetch_add(1, std::memory_order_relaxed);\n"
     "                continue;\n"
     "            }\n"
     "            switch (c->kind) {\n"),
])

# the declaration beside gen_commands_post
p = root / "engine/src/gen_commands.h"
s = p.read_bytes().decode("utf-8")
nl = "\r\n" if s.count("\r\n") > s.count("\n") / 2 else "\n"
key = "bool gen_commands_post(GenCommandQueue* q, const GenCommand* c);"
if s.count(key) != 1:
    raise SystemExit(f"gen_commands.h: {s.count(key)} declarations of gen_commands_post")
s = s.replace(key,
              "// Command thread, when it takes a command: the stamp of the changes it posts from now on is the stop the render"
              + nl + "// thread has applied (GenCommand::stop_gen; race_audit.md, RACE-3)." + nl
              + "void gen_commands_accept(GenCommandQueue* q);" + nl + key)
p.write_bytes(s.encode("utf-8"))
print("engine/src/gen_commands.h: gen_commands_accept declared")

edit("engine/apps/engine_main.cpp", [
    ("    uint64_t seen_stop = 0;\n    auto observe_stop = [&]() {\n",
     "    uint64_t seen_stop = 0;\n"
     "    uint64_t stop_drops_said = 0;  // starts the render thread dropped because a Stop overtook them, as logged\n"
     "    auto observe_stop = [&]() {\n"),
    ("    while (!g_stop.load() && !shutdown) {\n        observe_stop();\n        fra_poll(fra, queue, host.results);\n",
     "    while (!g_stop.load() && !shutdown) {\n        observe_stop();\n"
     "        if (queue != nullptr) {\n"
     "            gen_commands_accept(queue);  // the FRA's next steps are stamped with the stop applied now (RACE-3)\n"
     "            const uint64_t d = queue->dropped_by_stop.load(std::memory_order_relaxed);\n"
     "            if (d > stop_drops_said)\n"
     "                log_status(\"Stop overtook %llu start(s) taken before it; the render thread dropped them\",\n"
     "                           static_cast<unsigned long long>(d - stop_drops_said));\n"
     "            stop_drops_said = d;\n"
     "        }\n"
     "        fra_poll(fra, queue, host.results);\n"),
    ("                fail(r, &status, 6, \"Stop still settling. Try again.\");\n"
     "                command_finish(&cmd, r, number, status);\n"
     "                continue;\n"
     "            }\n",
     "                fail(r, &status, 6, \"Stop still settling. Try again.\");\n"
     "                command_finish(&cmd, r, number, status);\n"
     "                continue;\n"
     "            }\n"
     "            if (queue != nullptr) gen_commands_accept(queue);  // what it posts carries the stop applied now (RACE-3)\n"),
    ("                    r->results[1] = a;\n"
     "                }\n"
     "                if (!gen_commands_post(queue, &c)) {\n"
     "                    fail(r, &status, 4, \"output queue full\");\n"
     "                    break;\n"
     "                }\n"
     "                tone_owner[c.tone] = ",
     "                    r->results[1] = a;\n"
     "                }\n"
     "                // a Stop since the command was taken: the start is refused (race_audit.md, RACE-3)\n"
     "                if (r->code == CMD_TONE_SET && urgent->stop_requested.load(std::memory_order_acquire) != seen_stop) {\n"
     "                    fail(r, &status, 6, \"Stopped while starting.\");\n"
     "                    break;\n"
     "                }\n"
     "                if (!gen_commands_post(queue, &c)) {\n"
     "                    fail(r, &status, 4, \"output queue full\");\n"
     "                    break;\n"
     "                }\n"
     "                tone_owner[c.tone] = "),
    ("                GenCommand c = {};\n"
     "                c.kind = GC_SOURCE_SET;\n"
     "                c.tone = r->target;\n"
     "                c.source = src;\n",
     "                // a Stop while the source was built (up to about 100 ms for a long sequence): the start is refused\n"
     "                // (race_audit.md, RACE-3)\n"
     "                if (urgent->stop_requested.load(std::memory_order_acquire) != seen_stop) {\n"
     "                    gen_source_release(&src);\n"
     "                    fail(r, &status, 6, \"Stopped while starting.\");\n"
     "                    break;\n"
     "                }\n"
     "                GenCommand c = {};\n"
     "                c.kind = GC_SOURCE_SET;\n"
     "                c.tone = r->target;\n"
     "                c.source = src;\n"),
])

CHECK = r'''
// A start taken before a Stop that the render thread applies while the start is built or queued (race_audit.md,
// RACE-3): the render thread drops it, whatever the timing; a start taken after the Stop plays.
static void check_stop_wins() {
    std::printf("RACE-3: starts taken before a Stop are dropped once the Stop has been applied\n");
    const uint32_t fs = 48000;
    Generator g, staging;
    gen_init(&g, 1, fs);
    gen_init(&staging, 1, fs);
    GenCommandQueue* q = new GenCommandQueue;
    gen_commands_init(q, 480);
    uint64_t n = 0;
    std::vector<float> x;
    SourceRequest w = {};
    w.kind = SRK_WAVE;
    w.sub = WAVE_SQUARE;
    w.channel_mask = 1;
    w.freq = 1000.0;
    w.amplitude = 0.25;
    w.duty = 0.5;
    gen_commands_accept(q);          // the command thread takes the starts: no stop applied yet
    gen_commands_stop(q, &g, n, 1);  // the render thread applies Stop 1 while they are built
    check("RACE-3: a source start built and posted (1 = yes)", post_source(q, &staging, 0, w, nullptr), 1, 0);
    GenCommand t = {};
    t.kind = GC_TONE_SET;
    t.tone = 0;
    t.channel_mask = 1;
    t.freq_hz = 1000.0;
    t.amplitude = 0.25;
    check("RACE-3: a tone start posted (1 = yes)", gen_commands_post(q, &t), 1, 0);
    Source fra_src;
    double info = 0.0;
    const char* why = "";
    GenCommand f = {};
    f.kind = GC_FRA_SET;
    f.tone = kFraSourceSlot;
    f.ticket = 7;
    check("RACE-3: an FRA start built and posted (1 = yes)",
          gen_commands_build(&staging, &w, 480, &fra_src, &info, &why) && (f.source = fra_src, gen_commands_post(q, &f)),
          1, 0);
    render_blocks(q, &g, &n, 4, &x);
    check("RACE-3: nothing plays after the Stop (generator sources)", g.n_sources, 0, 0);
    check("RACE-3: source 0 is not reported playing", q->slot_playing.load() & 1u, 0, 0);
    check("RACE-3: the output is silent (peak)", peak(x, 0, x.size()), 0.0, 0.0);
    check("RACE-3: the FRA hears its start refused (ticket 7, no start index)",
          q->fra_ticket.load() == 7 && q->fra_start.load() == UINT64_MAX ? 1 : 0, 1, 0);
    check("RACE-3: three starts dropped by the Stop", static_cast<double>(q->dropped_by_stop.load()), 3, 0);
    gen_commands_reclaim(q);
    gen_commands_accept(q);  // a start taken after the Stop
    check("RACE-3: a source start taken after the Stop posted (1 = yes)", post_source(q, &staging, 0, w, nullptr), 1, 0);
    render_blocks(q, &g, &n, 4, &x);
    check("RACE-3: ... plays (source 0 reported playing)", q->slot_playing.load() & 1u, 1, 0);
    check("RACE-3: ... and is not counted as dropped", static_cast<double>(q->dropped_by_stop.load()), 3, 0);
    render_blocks(q, &g, &n, 1, &x);
    gen_commands_reclaim(q);
    gen_commands_free(q);
    delete q;
    gen_free(&g);
    gen_free(&staging);
}
'''

edit("engine/diagnostics/command_checks.cpp", [
    ("\n// A source's ramp (code 40's args[5]): 0 takes the queue's ramp,",
     CHECK + "\n// A source's ramp (code 40's args[5]): 0 takes the queue's ramp,"),
    ("    check_sources();\n    check_no_ramp();\n", "    check_sources();\n    check_stop_wins();\n    check_no_ramp();\n"),
])
