"""RACE-4 of race_audit.md, option C: code 43 (SOURCE_STATUS) counts the source starts and stops the command thread has
posted but the render thread has not yet applied, so that a source started just before the gateway's poll is not
reported ended. Edits gen_commands.h/.cpp (posted_at, posted_on, gen_commands_playing, gen_commands_forget_posted),
engine_main.cpp (code 43, the urgent stop), command_checks.cpp and interfaces.md (code 43).
Usage: python fix_race4_posted_starts.py <repository root>"""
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
    ("    uint64_t post_stop;                   // command thread only: the stamp gen_commands_post gives (stop_gen)\n",
     "    uint64_t post_stop;                   // command thread only: the stamp gen_commands_post gives (stop_gen)\n"
     "    // Command thread only: each source number's last start (true) or stop posted, and the head just after it; the\n"
     "    // render thread has applied it once tail reaches that head (gen_commands_playing; race_audit.md, RACE-4).\n"
     "    uint64_t posted_at[kMaxSourceSlots];\n"
     "    bool posted_on[kMaxSourceSlots];\n"),
    ("void gen_commands_accept(GenCommandQueue* q);\n",
     "void gen_commands_accept(GenCommandQueue* q);\n"
     "// Command thread: the source numbers that play (bit k), as the render thread reports them, with the starts and stops\n"
     "// posted but not yet applied counted as done; a client polling right after a start then does not see the source\n"
     "// ended (code 43; race_audit.md, RACE-4).\n"
     "uint32_t gen_commands_playing(const GenCommandQueue* q);\n"
     "// Command thread, at an urgent stop: the posted starts and stops no longer count (the stop ends every source).\n"
     "void gen_commands_forget_posted(GenCommandQueue* q);\n"),
])

edit("engine/src/gen_commands.cpp", [
    ("    q->post_stop = 0;\n",
     "    q->post_stop = 0;\n"
     "    gen_commands_forget_posted(q);\n"),
    ("    q->items[h & (kGenQueue - 1)].stop_gen = q->post_stop;\n",
     "    q->items[h & (kGenQueue - 1)].stop_gen = q->post_stop;\n"
     "    if ((c->kind == GC_SOURCE_SET || c->kind == GC_SOURCE_OFF) && c->tone < kMaxSourceSlots) {  // RACE-4\n"
     "        q->posted_at[c->tone] = h + 1;\n"
     "        q->posted_on[c->tone] = c->kind == GC_SOURCE_SET;\n"
     "    }\n"),
    ("void gen_commands_accept(GenCommandQueue* q) { q->post_stop = q->stop_seen.load(std::memory_order_acquire); }\n",
     "void gen_commands_accept(GenCommandQueue* q) { q->post_stop = q->stop_seen.load(std::memory_order_acquire); }\n\n"
     "uint32_t gen_commands_playing(const GenCommandQueue* q) {\n"
     "    // tail first: the render thread stores slot_playing before it moves tail, so a change found applied here is\n"
     "    // in the bits read after it\n"
     "    const uint64_t tail = q->tail.load(std::memory_order_acquire);\n"
     "    uint32_t bits = q->slot_playing.load(std::memory_order_acquire);\n"
     "    for (uint32_t k = 0; k < kMaxSourceSlots; ++k) {\n"
     "        if (q->posted_at[k] <= tail) continue;  // applied (or nothing posted)\n"
     "        if (q->posted_on[k]) bits |= 1u << k;\n"
     "        else bits &= ~(1u << k);\n"
     "    }\n"
     "    return bits;\n"
     "}\n\n"
     "void gen_commands_forget_posted(GenCommandQueue* q) {\n"
     "    for (uint32_t k = 0; k < kMaxSourceSlots; ++k) {\n"
     "        q->posted_at[k] = 0;\n"
     "        q->posted_on[k] = false;\n"
     "    }\n"
     "}\n"),
])

edit("engine/apps/engine_main.cpp", [
    ("            seen_stop = requested;\n            fra_cancel(fra, queue);\n",
     "            seen_stop = requested;\n"
     "            if (queue != nullptr) gen_commands_forget_posted(queue);  // the stop ends them all (RACE-4)\n"
     "            fra_cancel(fra, queue);\n"),
    ("                r->results[0] = static_cast<double>(queue->slot_playing.load(std::memory_order_relaxed));\n",
     "                // with the starts and stops posted but not yet applied (race_audit.md, RACE-4)\n"
     "                r->results[0] = static_cast<double>(gen_commands_playing(queue));\n"),
])

CHECK = r'''
// Code 43 right after a start or a stop (race_audit.md, RACE-4): the starts and stops the command thread has posted but
// the render thread has not yet applied count as done, so a client does not see a source it just started as ended.
static void check_posted_playing() {
    std::printf("RACE-4: the sources reported playing count the starts and stops posted but not yet applied\n");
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
    gen_commands_accept(q);
    check("RACE-4: source 2 started (1 = yes)", post_source(q, &staging, 2, w, nullptr), 1, 0);
    check("RACE-4: before the render thread's block, the render thread's own bits lack it", q->slot_playing.load(), 0, 0);
    check("RACE-4: ... and code 43's bits have it (bit 2)", gen_commands_playing(q), 4, 0);
    render_blocks(q, &g, &n, 2, &x);
    check("RACE-4: after the block, both have it", q->slot_playing.load() * 10 + gen_commands_playing(q), 44, 0);
    GenCommand off = {};
    off.kind = GC_SOURCE_OFF;
    off.tone = 2;
    check("RACE-4: source 2 switched off (1 = yes)", gen_commands_post(q, &off), 1, 0);
    check("RACE-4: before the block, code 43's bits lack it while the render thread's still have it",
          q->slot_playing.load() * 10 + gen_commands_playing(q), 40, 0);
    render_blocks(q, &g, &n, 4, &x);
    check("RACE-4: after the ramp, neither has it", q->slot_playing.load() * 10 + gen_commands_playing(q), 0, 0);
    check("RACE-4: source 5 started again (1 = yes)", post_source(q, &staging, 5, w, nullptr), 1, 0);
    gen_commands_forget_posted(q);  // an urgent stop seen by the command thread
    check("RACE-4: after an urgent stop the posted start no longer counts", gen_commands_playing(q), 0, 0);
    render_blocks(q, &g, &n, 4, &x);
    gen_commands_stop(q, &g, n, 1);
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
    ("    check_stop_wins();\n    check_no_ramp();\n",
     "    check_stop_wins();\n    check_posted_playing();\n    check_no_ramp();\n"),
])

edit("notes/framework/interfaces.md", [
    ("| 43 | `SOURCE_STATUS` | none | none | `results[0]`: bit $k$ set while source number $k$ plays, ",
     "| 43 | `SOURCE_STATUS` | none | none | `results[0]`: bit $k$ set while source number $k$ plays, a start or stop of it "
     "that the engine has posted but the render thread not yet applied counted as done (race_audit.md, RACE-4), "),
])
