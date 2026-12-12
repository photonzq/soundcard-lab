"""Engine: the phase references of the generator's periodic sources (sine and waveform sources) beside the tones', and
command 77, GEN_REFERENCE, which returns a tone's or a source's phase reference, for the generator page's preview to
trigger on the generator's phase (interfaces.md, Section 8.9). Argument: the root of the work tree.
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    b = p.read_bytes()
    crlf = b"\r\n" in b
    s = b.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            sys.exit(f"{rel}: passage not found once: {old[:80]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{rel}: {len(pairs)} edits")


edit("engine/src/gen_commands.h", [
    ("    ToneReference tone_ref[kMaxTones];\n",
     "    ToneReference tone_ref[kMaxTones];\n"
     "    // The phase references of the source slots whose source keeps a phase (SRC_TONE, SRC_WAVE), published after every\n"
     "    // batch of commands; playing is 0 for an empty slot and for a source without a phase (noise, sweep, pass-through).\n"
     "    ToneReference source_ref[kMaxSourceSlots];\n"),
    ("bool gen_commands_tone_reference(GenCommandQueue* q, uint32_t t, uint64_t* index0, uint64_t* phase0, uint64_t* step);\n",
     "bool gen_commands_tone_reference(GenCommandQueue* q, uint32_t t, uint64_t* index0, uint64_t* phase0, uint64_t* step);\n"
     "\n"
     "// Command thread: source slot k's phase reference; false if the slot is empty or its source keeps no phase.\n"
     "bool gen_commands_source_reference(GenCommandQueue* q, uint32_t k, uint64_t* index0, uint64_t* phase0, uint64_t* step);\n"),
])

edit("engine/src/gen_commands.cpp", [
    # initialise the source references
    ("""    for (int& slot : q->slot_source) slot = -1;
    for (GenFilter*& f : q->filter) f = nullptr;""",
     """    for (int& slot : q->slot_source) slot = -1;
    for (ToneReference& r : q->source_ref) {
        r.seq.store(0, std::memory_order_relaxed);
        r.playing = 0;
        r.index0 = r.phase0 = r.step = 0;
    }
    for (GenFilter*& f : q->filter) f = nullptr;"""),
    # publish a source slot's reference
    ("""void gen_commands_apply(GenCommandQueue* q, Generator* g, uint64_t index) {""",
     """// Source slot k's phase reference, as publish_tone does for a tone: only a sine or waveform source keeps a phase.
static void publish_source(GenCommandQueue* q, Generator* g, uint32_t k, uint64_t index) {
    ToneReference* r = &q->source_ref[k];
    const uint64_t s0 = r->seq.load(std::memory_order_relaxed);
    r->seq.store(s0 + 1, std::memory_order_relaxed);
    std::atomic_thread_fence(std::memory_order_release);
    const int s = q->slot_source[k];
    if (s < 0 || (g->src[s].kind != SRC_TONE && g->src[s].kind != SRC_WAVE)) {
        r->playing = 0;
    } else {
        const ToneState* ts = &g->src[s].tone;
        r->playing = 1;
        r->index0 = index;
        r->phase0 = gen_tone_phase(g, s, index);
        r->step = (ts->pending && index >= ts->pending_index) ? ts->pending_step : ts->step;
    }
    r->seq.store(s0 + 2, std::memory_order_release);
}

void gen_commands_apply(GenCommandQueue* q, Generator* g, uint64_t index) {"""),
    ("""            publish_tone(q, g, t, index);
        }
        q->applied_index.store(index, std::memory_order_release);""",
     """            publish_tone(q, g, t, index);
        }
        for (uint32_t k = 0; k < kMaxSourceSlots; ++k) publish_source(q, g, k, index);
        q->applied_index.store(index, std::memory_order_release);"""),
    ("""    collect(q, g, index);
    q->slot_playing.store(0, std::memory_order_relaxed);
    q->stop_seen.store(generation, std::memory_order_release);""",
     """    for (uint32_t k = 0; k < kMaxSourceSlots; ++k) publish_source(q, g, k, index);
    collect(q, g, index);
    q->slot_playing.store(0, std::memory_order_relaxed);
    q->stop_seen.store(generation, std::memory_order_release);"""),
    # the readout, beside the tone's
    ("""void gen_commands_free(GenCommandQueue* q) {""",
     """bool gen_commands_source_reference(GenCommandQueue* q, uint32_t k, uint64_t* index0, uint64_t* phase0, uint64_t* step) {
    if (k >= kMaxSourceSlots) return false;
    ToneReference* r = &q->source_ref[k];
    for (int tries = 0; tries < 1000; ++tries) {
        const uint64_t s1 = r->seq.load(std::memory_order_acquire);
        if (s1 & 1) continue;
        const uint32_t playing = r->playing;
        const uint64_t a = r->index0, b = r->phase0, c = r->step;
        std::atomic_thread_fence(std::memory_order_acquire);
        if (r->seq.load(std::memory_order_relaxed) != s1) continue;
        if (!playing) return false;
        *index0 = a;
        *phase0 = b;
        *step = c;
        return true;
    }
    return false;
}

void gen_commands_free(GenCommandQueue* q) {"""),
])

edit("engine/src/command_ring.h", [
    ("    CMD_LOCKIN_RETUNE = 76,\n",
     "    CMD_LOCKIN_RETUNE = 76,\n"
     "    // A tone's or source's phase reference (interfaces.md, Section 8.9): iargs[0] 0 a tone, 1 a source slot;\n"
     "    // iargs[1] its number. results: [0] the output index at which the phase holds, [1] and [2] the phase's high and\n"
     "    // low 32 bits (2^64 = one cycle), [3] the phase step per frame (as a double).\n"
     "    CMD_GEN_REFERENCE = 77,\n"),
])

# Also, by a second script run the same way: engine/apps/engine_main.cpp names code 77 GEN_REFERENCE in its log and
# answers it beside CMD_LOCKIN_RETUNE: result code 1 no output, 2 no such tone or source, 3 "no phase: not playing";
# results [0] index0, [1] the phase's high 32 bits, [2] its low 32 bits, [3] the step as a double.
