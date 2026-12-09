r"""The ingest's time rule no longer latches (engine/src/ingest.h and .cpp; framework plan, Section 30.7):

- a dropped packet shifts the rule's reference and the session offset by its frames only when its position ran ahead
  of the clock (a stale buffer); when the clock ran ahead (a late stamp), the reference stays;
- a packet that disagrees with the reference but agrees with the packet dropped just before it shows that the
  reference itself is off: the dropped packet becomes the reference, the shifts of the dropped run are undone, the
  packet is written and the dropped frames become a gap (event EV_TIME_REBASE, 24).

Also a fault for the test source, FAULT_STAMP_OFFSET (one packet's time stamp off by `frames` frames, early if `lost`
is 1), the event's name in layout.py, and checks in core_checks.cpp. Each anchor must occur once.
Run from the repository root:  python fix_time_rule_latch.py .
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")


def patch(rel, edits):
    p = ROOT / rel
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in edits:
        if s.count(old) != 1:
            sys.exit(f"{rel}: anchor found {s.count(old)} times: {old[:70]!r}")
        s = s.replace(old, new)
    for bad in ("\t", "\x08", "\x0c", "\x0b", "\x07"):
        if bad in s:
            sys.exit(f"{rel}: a control character {bad!r} would be written")
    if crlf:
        s = s.replace("\n", "\r\n")
    p.write_bytes(s.encode("utf-8"))
    print("edited", rel)


patch("engine/src/ingest.h", [
    (r"""    bool exact_next;          // after a dropped stale packet: the next packet's gap is real, not jitter
""",
     r"""    bool exact_next;          // after a dropped stale packet: the next packet's gap is real, not jitter
    // The packet dropped last by the time rule, while no packet has been written since: if the next packet agrees
    // with it and not with the reference, the reference is off and the dropped packet takes its place.
    bool has_cand;
    uint64_t cand_position;
    uint64_t cand_qpc;
    uint64_t drop_shift;      // frames taken out of the session offset for stale packets since the last packet written
"""),
])

patch("engine/src/ingest.cpp", [
    (r"""    in->has_last = false;
    in->exact_next = false;
""",
     r"""    in->has_last = false;
    in->exact_next = false;
    in->has_cand = false;
    in->cand_position = in->cand_qpc = in->drop_shift = 0;
"""),
    (r"""    in->has_prev = false;
    in->has_last = false;
}
""",
     r"""    in->has_prev = false;
    in->has_last = false;
    in->has_cand = false;
    in->drop_shift = 0;
}
"""),
    (r"""        if (mismatch > static_cast<double>(in->time_tolerance) || -mismatch > static_cast<double>(in->time_tolerance)) {
            bump(&in->counters.time_mismatches);
            event_write(in->events, in->stream_id, EV_TIME_MISMATCH, w, qpc_100ns, in->session,
                        static_cast<uint64_t>(static_cast<int64_t>(mismatch)), frames, nullptr);
            BlockRecord rec = {w, device_position, qpc_100ns, 0, BLK_TIME_MISMATCH};
            blocks_append(in->blocks, &rec);
            // The device position counted the stale frames and the clock did not: take them out of the session
            // offset and out of the reference of this rule. The next packet's gap is then what the device lost.
            in->session_offset -= frames;
            in->last_position += frames;
            in->exact_next = true;
            in->has_prev = false;
            return INGEST_DROPPED_TIME;
        }
""",
     r"""        const double tol = static_cast<double>(in->time_tolerance);
        if (mismatch > tol || -mismatch > tol) {
            // A packet that agrees with the packet dropped just before it, though not with the reference: the
            // reference is off (its time stamp or position), not the packets after it. The dropped packet becomes
            // the reference, the stale shifts of the dropped run are undone, and this packet is written below; the
            // dropped frames become a gap. Without this, one wrong reference would drop every later packet.
            bool rebase = false;
            if (in->has_cand && qpc_100ns >= in->cand_qpc) {
                const double e2 = static_cast<double>(qpc_100ns - in->cand_qpc) * 1e-7 * in->sample_rate;
                const double a2 = static_cast<double>(static_cast<int64_t>(device_position - in->cand_position));
                rebase = a2 - e2 <= tol && e2 - a2 <= tol;
            }
            if (rebase) {
                event_write(in->events, in->stream_id, EV_TIME_REBASE, w, qpc_100ns, in->session,
                            static_cast<uint64_t>(static_cast<int64_t>(mismatch)), in->drop_shift, nullptr);
                in->session_offset += in->drop_shift;
                in->last_position = in->cand_position;
                in->last_qpc = in->cand_qpc;
                in->drop_shift = 0;
                in->has_cand = false;
                in->exact_next = true;
            } else {
                bump(&in->counters.time_mismatches);
                event_write(in->events, in->stream_id, EV_TIME_MISMATCH, w, qpc_100ns, in->session,
                            static_cast<uint64_t>(static_cast<int64_t>(mismatch)), frames, nullptr);
                BlockRecord rec = {w, device_position, qpc_100ns, 0, BLK_TIME_MISMATCH};
                blocks_append(in->blocks, &rec);
                // A position ahead of the clock: the device position counted stale frames and the clock did not,
                // so take them out of the session offset and out of the reference of this rule; the next packet's
                // gap is then what the device lost. A clock ahead of the position (a late stamp) shifts nothing.
                const uint64_t shift = mismatch > 0.0 ? frames : 0;
                in->session_offset -= shift;
                in->last_position += shift;
                in->drop_shift += shift;
                in->has_cand = true;
                in->cand_position = device_position;
                in->cand_qpc = qpc_100ns;
                in->exact_next = true;
                in->has_prev = false;
                return INGEST_DROPPED_TIME;
            }
        }
"""),
    (r"""    in->has_last = true;
    in->exact_next = false;
""",
     r"""    in->has_last = true;
    in->exact_next = false;
    in->has_cand = false;
    in->drop_shift = 0;
"""),
])

patch("engine/src/events.h", [
    (r"""                             // chosen (two clocks); arg0: the drift in frames (signed), arg1: L
""",
     r"""                             // chosen (two clocks); arg0: the drift in frames (signed), arg1: L
    EV_TIME_REBASE = 24,     // capture: the time rule found its reference off (ingest.h): a packet agreed with the
                             // packet dropped before it, which became the reference; arg0: the packet's mismatch
                             // against the old reference in frames (signed), arg1: stale frames given back
"""),
    (r"""    case EV_PASS_DRIFT: return "pass drift";
""",
     r"""    case EV_PASS_DRIFT: return "pass drift";
    case EV_TIME_REBASE: return "time rebase";
"""),
])

patch("frontend/scm_client/layout.py", [
    ('22: "pass missing", 23: "pass drift"}', '22: "pass missing", 23: "pass drift", 24: "time rebase"}'),
])

patch("notes/framework/scripts_archive/engine_diagnostics/test_source.h", [
    (r"""                              // only the lost ones
};
""",
     r"""                              // only the lost ones
    FAULT_STAMP_OFFSET = 7,   // the packet's time stamp is off by `frames` frames, late, or early if `lost` is 1; the
                              // position and the samples are right
};
"""),
])

patch("notes/framework/scripts_archive/engine_diagnostics/test_source.cpp", [
    (r"""        uint32_t stale = 0, lost = 0;
""",
     r"""        uint32_t stale = 0, lost = 0;
        int64_t stamp_offset = 0;  // frames
"""),
    (r"""            if (f->kind == FAULT_STALE_BUFFER) {
                stale = f->frames;
                lost = f->lost;
            }
""",
     r"""            if (f->kind == FAULT_STALE_BUFFER) {
                stale = f->frames;
                lost = f->lost;
            }
            if (f->kind == FAULT_STAMP_OFFSET)
                stamp_offset = f->lost == 1 ? -static_cast<int64_t>(f->frames) : static_cast<int64_t>(f->frames);
"""),
    (r"""        uint64_t qpc = static_cast<uint64_t>(static_cast<double>(clock) * 1e7 / cfg->sample_rate);
""",
     r"""        uint64_t qpc = static_cast<uint64_t>(static_cast<double>(clock) * 1e7 / cfg->sample_rate);
        if (stamp_offset != 0)
            qpc = static_cast<uint64_t>(static_cast<int64_t>(qpc) +
                                        static_cast<int64_t>(static_cast<double>(stamp_offset) * 1e7 / cfg->sample_rate));
"""),
])

patch("notes/framework/scripts_archive/engine_diagnostics/core_checks.cpp", [
    (r"""// ---- generator ---------------------------------------------------------------------------------------------------
""",
     r"""// One packet's time stamp off, mid-stream (late or early), or the first packet's stamp 5 s early, as the built-in
// microphone's exclusive event-driven capture gives it: the time rule drops at most two packets, their frames become
// a gap, every other frame sits at the index of its device time, and the stream goes on in one session. Before the
// rule let go of a wrong reference, each of these dropped every later packet.
static void check_time_stamps() {
    std::printf("the time rule against wrong time stamps\n");
    struct Case {
        const char* name;
        uint64_t at;
        uint32_t frames;
        uint32_t early;
        double dropped_max;
    };
    const Case cases[] = {{"a stamp 20 ms late mid-stream", 20000, 960, 0, 1},
                          {"a stamp 20 ms early mid-stream", 20000, 960, 1, 2},
                          {"the first packet's stamp 5 s early", 0, 240000, 1, 1}};
    for (const Case& k : cases) {
        TestSourceConfig cfg;
        std::memset(&cfg, 0, sizeof(cfg));
        cfg.sample_rate = 48000;
        cfg.channels = 1;
        cfg.packet_frames = 480;
        cfg.tones[0] = {1000.0, 0.25};
        cfg.n_tones = 1;
        cfg.total_frames = 48000;
        cfg.faults[0] = {k.at, FAULT_STAMP_OFFSET, k.frames, k.early};
        cfg.n_faults = 1;
        TestStream t;
        test_stream(&t, 1 << 17, 1, 480, 1024);
        Ingest in;
        ingest_init(&in, &t.v.ring, &t.v.blocks, nullptr, FMT_F32, 1, 48000, 480, 48000);
        ingest_set_policy(&in, 48, true);
        ingest_set_time_tolerance(&in, 240);
        test_source_run(&cfg, &in, nullptr);
        std::printf("  %s\n", k.name);
        const double dropped = static_cast<double>(in.counters.time_mismatches.load());
        check("  packets dropped, at most this many", dropped <= k.dropped_max ? dropped : -dropped,
              dropped <= k.dropped_max ? dropped : k.dropped_max, 0);
        check("  frames written: every device frame", static_cast<double>(ring_write_count(&t.v.ring)), 48000, 0);
        check("  zeros for the dropped packets (frames)", static_cast<double>(in.counters.gap_frames.load()),
              480.0 * dropped, 0);
        check("  one session", static_cast<double>(in.counters.sessions.load()), 1, 0);
        std::vector<sample_t> buf(48000);
        LossyCopy c = ring_copy_lossy(&t.v.ring, 0, 48000, 480, buf.data());
        double worst = 0.0;
        for (uint64_t n = 0; n < c.frames; ++n) {
            if (buf[n] == 0.0f) continue;
            double ref = 0.25 * std::sin(2.0 * kPiD * 1000.0 * static_cast<double>(c.first_index + n) / 48000.0);
            worst = std::max(worst, std::fabs(buf[n] - ref));
        }
        check("  every frame at the index of its device time (largest error)", worst, 0, 1e-6);
        ingest_free(&in);
        block_free(&t.mem);
    }
}

// ---- generator ---------------------------------------------------------------------------------------------------
"""),
    (r"""    check_time_rule();
""",
     r"""    check_time_rule();
    check_time_stamps();
"""),
])
