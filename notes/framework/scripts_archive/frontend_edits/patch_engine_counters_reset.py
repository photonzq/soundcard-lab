"""Engine: a reset of the streams' health counters (command 66, COUNTERS_RESET), applied by each counter's one writer
(the capture thread at its next packet, the render thread at its next block) through a request and an acknowledgement,
so that no count is lost to a race. Also the checks in core_checks.cpp. Argument: the repository root."""
import sys

OUTPUT_FN = r'''// ---- a reset of the output counters -----------------------------------------------------------------------------

// CMD_COUNTERS_RESET on the output: the render thread zeroes packets, underruns, skipped frames and clipped samples at
// its next block. A tone beyond full scale in the first block only, an underrun, then a reset applied by a silent block.
static void check_output_counter_reset() {
    std::printf("output counters: a reset applied at the next block\n");
    const uint32_t fs = 48000;
    const uint64_t K = 480;
    Generator g;
    gen_init(&g, 1, fs);
    gen_add_tone(&g, 1, 100.0, 2.0, 0.0, 0, 480, 10);
    TestStream out;
    test_stream(&out, 1 << 14, 1, K, 256);
    Output o;
    output_init(&o, &out.v.ring, &out.v.blocks, nullptr, 1, 1, fs, K, &g, -1.0);
    output_render(&o, 480, 0, 0, 0);
    output_skip(&o, 1000, 0, 0);
    check("before: samples clipped in the first block", o.counters.clipped_samples.load() > 0, 1, 0);
    check("before: frames skipped", static_cast<double>(o.counters.skipped_frames.load()), 1000, 0);
    o.counters.reset_request.fetch_add(1);
    check("reset asked: the counts stay until the next block", o.counters.clipped_samples.load() > 0, 1, 0);
    output_render(&o, 480, 0, 0, 0);  // the tone has ended: nothing clips
    check("reset at the next block: clipped samples", static_cast<double>(o.counters.clipped_samples.load()), 0, 0);
    check("reset: frames skipped", static_cast<double>(o.counters.skipped_frames.load()), 0, 0);
    check("reset: underruns", static_cast<double>(o.counters.underruns.load()), 0, 0);
    check("reset: the first clip after it is reported again", !o.clip_reported, 1, 0);
    check("reset acknowledged", o.counters.reset_done.load() == o.counters.reset_request.load(), 1, 0);
    output_free(&o);
    gen_free(&g);
    block_free(&out.mem);
}

'''
LOOPBACK = "// ---- output ring and a software loopback ----"
OUTPUT_CHECK = (LOOPBACK, OUTPUT_FN + LOOPBACK)
MAIN_CALL = ("    check_output_loopback();\n", "    check_output_loopback();\n    check_output_counter_reset();\n")

root = sys.argv[1]


def patch(rel, reps):
    path = f"{root}/{rel}"
    s = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in reps:
        old = old.replace("\n", nl)
        new = new.replace("\n", nl)
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: anchor found {s.count(old)} times: {old[:70]!r}")
        s = s.replace(old, new)
    open(path, "w", encoding="utf-8", newline="").write(s)
    print("patched", rel)


patch("engine/src/command_ring.h", [
    ('''    CMD_LOCKIN_STATS = 65,
''',
     '''    CMD_LOCKIN_STATS = 65,
    // The streams' health counters (packets, gaps, discontinuities, time-stamp errors, repeats, corrections, clipped
    // samples, ...) back to zero: iargs[0] bit 0 the input stream, bit 1 the output stream (0: both). Each stream's own
    // thread zeroes them at its next packet or block; frames written, sessions and the ring's write count stay.
    CMD_COUNTERS_RESET = 66,
'''),
])

patch("engine/src/ingest.h", [
    ('''    std::atomic<uint64_t> time_mismatches;     // packets dropped by the time rule
};''',
     '''    std::atomic<uint64_t> time_mismatches;     // packets dropped by the time rule
    // A reset of the counts above except frames and sessions (CMD_COUNTERS_RESET): another thread increments
    // reset_request; the capture thread, their one writer, zeroes them at its next packet and copies reset_request into
    // reset_done.
    std::atomic<uint32_t> reset_request;
    std::atomic<uint32_t> reset_done;
};'''),
])

patch("engine/src/ingest.cpp", [
    ('''    for (std::atomic<uint64_t>* a : all) a->store(0, std::memory_order_relaxed);
    return in->prev_raw != nullptr;''',
     '''    for (std::atomic<uint64_t>* a : all) a->store(0, std::memory_order_relaxed);
    c->reset_request.store(0, std::memory_order_relaxed);
    c->reset_done.store(0, std::memory_order_relaxed);
    return in->prev_raw != nullptr;'''),
    ('''int ingest_packet(Ingest* in, const void* data, uint32_t frames, uint64_t device_position, uint64_t qpc_100ns,
                  uint32_t flags) {
    uint64_t w = ring_write_count(in->ring);''',
     '''// A reset of the counters asked for by another thread: zeroed here, by their one writer, so that no count is lost.
// The first repeat after it is reported again.
static void apply_counter_reset(Ingest* in) {
    IngestCounters* c = &in->counters;
    const uint32_t rq = c->reset_request.load(std::memory_order_acquire);
    if (rq == c->reset_done.load(std::memory_order_relaxed)) return;
    std::atomic<uint64_t>* reset[] = {&c->packets, &c->gap_events, &c->gap_frames, &c->refused_packets,
                                      &c->discontinuities, &c->timestamp_errors, &c->silent_packets, &c->position_back,
                                      &c->long_gaps, &c->repeats_dropped, &c->position_corrections,
                                      &c->largest_correction, &c->time_mismatches};
    for (std::atomic<uint64_t>* a : reset) a->store(0, std::memory_order_relaxed);
    in->repeat_reported = false;
    c->reset_done.store(rq, std::memory_order_release);
}

int ingest_packet(Ingest* in, const void* data, uint32_t frames, uint64_t device_position, uint64_t qpc_100ns,
                  uint32_t flags) {
    apply_counter_reset(in);
    uint64_t w = ring_write_count(in->ring);'''),
])

patch("engine/src/output.h", [
    ('''    std::atomic<uint64_t> clipped_samples;
};''',
     '''    std::atomic<uint64_t> clipped_samples;
    // A reset of packets, underruns, skipped frames and clipped samples (CMD_COUNTERS_RESET), applied by the render
    // thread at its next block as for IngestCounters.
    std::atomic<uint32_t> reset_request;
    std::atomic<uint32_t> reset_done;
};'''),
])

patch("engine/src/output.cpp", [
    ('''    for (std::atomic<uint64_t>* a : all) a->store(0, std::memory_order_relaxed);
    output_new_session(o);''',
     '''    for (std::atomic<uint64_t>* a : all) a->store(0, std::memory_order_relaxed);
    o->counters.reset_request.store(0, std::memory_order_relaxed);
    o->counters.reset_done.store(0, std::memory_order_relaxed);
    output_new_session(o);'''),
    ('''const float* output_render(Output* o, uint32_t frames, uint64_t play_position, uint64_t qpc_100ns, uint32_t flags) {
    if (frames > o->largest_write) frames = static_cast<uint32_t>(o->largest_write);''',
     '''// A reset of the counters asked for by another thread, applied here by their one writer; the first clip after it is
// reported again.
static void apply_counter_reset(Output* o) {
    OutputCounters* c = &o->counters;
    const uint32_t rq = c->reset_request.load(std::memory_order_acquire);
    if (rq == c->reset_done.load(std::memory_order_relaxed)) return;
    std::atomic<uint64_t>* reset[] = {&c->packets, &c->underruns, &c->skipped_frames, &c->clipped_samples};
    for (std::atomic<uint64_t>* a : reset) a->store(0, std::memory_order_relaxed);
    o->clip_reported = false;
    c->reset_done.store(rq, std::memory_order_release);
}

const float* output_render(Output* o, uint32_t frames, uint64_t play_position, uint64_t qpc_100ns, uint32_t flags) {
    apply_counter_reset(o);
    if (frames > o->largest_write) frames = static_cast<uint32_t>(o->largest_write);'''),
])

patch("engine/apps/engine_main.cpp", [
    ('''    case CMD_LOCKIN_STATS: return "LOCKIN_STATS";
''',
     '''    case CMD_LOCKIN_STATS: return "LOCKIN_STATS";
    case CMD_COUNTERS_RESET: return "COUNTERS_RESET";
'''),
    ('''            case CMD_LOCKIN_STATS: {  // every demodulator's statistics window, and a new start of the statistics''',
     '''            case CMD_COUNTERS_RESET: {  // the streams' health counters, zeroed by each stream's own thread
                const uint64_t which = r->iargs[0] & 3 ? static_cast<uint64_t>(r->iargs[0]) & 3 : 3;
                uint32_t asked = 0;
                for (uint32_t i = 0; i < kMaxStreams; ++i) {
                    StreamSlot* sl = &host.slots[i];
                    if (!sl->open) continue;
                    if (sl->direction == DIR_CAPTURE && (which & 1)) {
                        sl->ingest.counters.reset_request.fetch_add(1, std::memory_order_release);
                        ++asked;
                    } else if (sl->direction != DIR_CAPTURE && (which & 2)) {
                        sl->output.counters.reset_request.fetch_add(1, std::memory_order_release);
                        ++asked;
                    }
                }
                if (asked == 0) {
                    fail(r, &status, 1, "no such stream open");
                    break;
                }
                r->results[0] = asked;
                reply(r, 0, "counters reset at each stream's next packet");
                break;
            }
            case CMD_LOCKIN_STATS: {  // every demodulator's statistics window, and a new start of the statistics'''),
])

patch("notes/framework/scripts_archive/engine_diagnostics/core_checks.cpp", [
    ('''    uint64_t ev = event_count(&cv.events);
    check("events recorded (sessions, gaps, refusal, long gap, step back)", ev >= 7, 1, 0);''',
     '''    uint64_t ev = event_count(&cv.events);
    check("events recorded (sessions, gaps, refusal, long gap, step back)", ev >= 7, 1, 0);

    // A reset of the counters (CMD_COUNTERS_RESET): asked for, applied by the writer at the next packet.
    const uint64_t frames_before = in.counters.frames.load(), sessions_before = in.counters.sessions.load();
    in.counters.reset_request.fetch_add(1);
    check("reset asked: the counts stay until the next packet (gap events)", in.counters.gap_events.load() > 0, 1, 0);
    ingest_packet(&in, packet.data(), 100, p + 200, 0, 0);
    check("reset at the next packet: gap events", static_cast<double>(in.counters.gap_events.load()), 0, 0);
    check("reset: gap frames", static_cast<double>(in.counters.gap_frames.load()), 0, 0);
    check("reset: refused packets", static_cast<double>(in.counters.refused_packets.load()), 0, 0);
    check("reset: long gaps", static_cast<double>(in.counters.long_gaps.load()), 0, 0);
    check("reset: packets counted again from the packet that applied it", static_cast<double>(in.counters.packets.load()),
          1, 0);
    check("reset: frames written are kept (frames)", static_cast<double>(in.counters.frames.load()),
          static_cast<double>(frames_before + 100), 0);
    check("reset: sessions are kept", static_cast<double>(in.counters.sessions.load()),
          static_cast<double>(sessions_before), 0);
    check("reset acknowledged", in.counters.reset_done.load() == in.counters.reset_request.load(), 1, 0);'''),
    OUTPUT_CHECK,
    MAIN_CALL,
])
