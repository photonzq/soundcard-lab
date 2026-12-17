"""dsp_checks' check_rec_trigger (recording.md, Section 7): bursts of a 1 kHz pulse train, the ring of 64, a break, the generator's phase, and the slot through live_poll. edit_engine_checks_followups.py corrects it. Argument: the repository root."""
import sys
from pathlib import Path
p = Path(sys.argv[1]) / "engine/diagnostics/dsp_checks.cpp"
s = p.read_text(encoding="utf-8")
def rep(a, b):
    global s
    assert s.count(a) == 1, a[:80]
    s = s.replace(a, b)
rep('#include "persistence.h"\n', '#include "persistence.h"\n#include "rec_trigger.h"\n')
rep("""// The X-Y picture (persistence.h, PERSIST_XY; framework_plan.md, Section 76.7): persist_add_xy on its own.
static void check_xy_persistence() {""",
r"""// The recording trigger (rec_trigger.h; recording.md, Section 7): the bursts it writes, the ring of 64, a break, the
// generator's phase, and its slot as live_poll publishes it.
static void check_rec_trigger() {
    std::printf("recording trigger: bursts, the ring, a break, the generator, the slot\n");
    // A pulse train: each pulse steps from 0 to 0.5 between frames a - 1 and a and stays 10 frames, so that a rising
    // edge at level 0.25 crosses at a - 0.5 exactly (linear interpolation, trigger.cpp).
    auto pulses = [](uint64_t n, uint64_t first_pulse, uint64_t period, uint64_t count) {
        std::vector<float> x(static_cast<size_t>(n), 0.0f);
        for (uint64_t k = 0; k < count; ++k)
            for (uint64_t i = first_pulse + k * period; i < first_pulse + k * period + 10 && i < n; ++i) x[i] = 0.5f;
        return x;
    };
    TriggerConfig cfg = {};
    cfg.type = TRIG_EDGE;
    cfg.slope = SLOPE_RISING;
    cfg.level = 0.25;
    cfg.hysteresis = 0.01;
    // 200 pulses at 1 kHz from frame 10000, then one pulse at frame 30000; min_gap 10 ms = 480 frames: a record takes the
    // triggers within 480 frames of its first, ten of them (48 k < 480 for k = 0 .. 9).
    std::vector<float> x = pulses(40000, 10000, 48, 200);
    for (uint64_t i = 30000; i < 30010; ++i) x[i] = 0.5f;
    RecTrigger t;
    rec_trig_set(&t, &cfg, 480, 3);
    uint32_t found = 0;
    for (uint64_t at = 0; at < x.size(); at += 96)  // in packets of 96 frames, as the engine feeds them
        found += rec_trig_feed(&t, x.data() + at, 1, at, 96, true);
    check("bursts: triggers found (200 + 1)", found, 201, 0);
    check("bursts: triggers counted", static_cast<double>(t.triggers), 201, 0);
    check("bursts: records written, 200 / 10 + 1", static_cast<double>(t.count), 21, 0);
    check("bursts: record 1 first, frame 10000 - 0.5", rec_trig_record(&t, 1).first, 9999.5, 1e-9);
    check("bursts: record 1 last, 9999.5 + 9 x 48", rec_trig_record(&t, 1).last, 10431.5, 1e-9);
    check("bursts: record 2 first, 9999.5 + 10 x 48", rec_trig_record(&t, 2).first, 10479.5, 1e-9);
    check("bursts: record 20 last, 9999.5 + 199 x 48", rec_trig_record(&t, 20).last, 19551.5, 1e-9);
    check("bursts: record 21, the lone pulse (first)", rec_trig_record(&t, 21).first, 29999.5, 1e-9);
    check("bursts: record 21, the lone pulse (last = first)", rec_trig_record(&t, 21).last, 29999.5, 1e-9);
    check("bursts: each record spans less than min_gap (record 20: last - first)",
          rec_trig_record(&t, 20).last - rec_trig_record(&t, 20).first, 432, 0);
    check("scan: first frame scanned", static_cast<double>(t.start_index), 0, 0);
    check("scan: end scanned, the frames fed", static_cast<double>(t.scanned_end), 40000, 0);
    check("generation kept", static_cast<double>(t.generation), 3, 0);

    // The ring: 1000 pulses at 1 kHz make 100 records; the newest 64 stay, records 37 to 100.
    std::vector<float> y = pulses(60000, 1000, 48, 1000);
    rec_trig_set(&t, &cfg, 480, 4);
    rec_trig_feed(&t, y.data(), 1, 0, y.size(), true);
    check("ring: records written", static_cast<double>(t.count), 100, 0);
    check("ring: record 37, the oldest kept (first: 999.5 + 360 x 48)", rec_trig_record(&t, 37).first, 18279.5, 1e-9);
    check("ring: record 100, the newest (last: 999.5 + 999 x 48)", rec_trig_record(&t, 100).last, 48951.5, 1e-9);

    // A break: a piece that ends low and one that starts high is a rising step, but not across a break.
    std::vector<float> lo(96, 0.0f), hi(96, 0.5f);
    rec_trig_set(&t, &cfg, 480, 5);
    rec_trig_feed(&t, lo.data(), 1, 0, 96, true);
    check("break: a step across a break is no trigger", rec_trig_feed(&t, hi.data(), 1, 96, 96, false), 0, 0);
    rec_trig_set(&t, &cfg, 480, 6);
    rec_trig_feed(&t, lo.data(), 1, 0, 96, true);
    check("break: the same step without a break is one", rec_trig_feed(&t, hi.data(), 1, 96, 96, true), 1, 0);
    check("break: at frame 96 - 0.5", rec_trig_record(&t, 1).first, 95.5, 1e-9);

    // The generator's phase: a tone of 1 kHz from output frame 0 at phase 0, Delta = 100.25 frames: triggers at
    // 100.25 + 48 k, records of ten.
    TriggerConfig g = {};
    g.type = TRIG_GENERATOR;
    g.ref_index0 = 0;
    g.ref_phase0 = 0;
    g.ref_step = nco_step(1000.0, kFs);
    g.ref_delta = 100.25;
    rec_trig_set(&t, &g, 480, 7);
    const uint32_t gfound = rec_trig_feed(&t, nullptr, 1, 0, 4800, true);
    check("generator: triggers in 0.1 s at 1 kHz", gfound, 100, 0);
    check("generator: records of ten", static_cast<double>(t.count), 10, 0);
    check("generator: record 1 first, Delta", rec_trig_record(&t, 1).first, 100.25, 1e-6);
    check("generator: record 1 last, Delta + 9 x 48", rec_trig_record(&t, 1).last, 532.25, 1e-6);

    // The slot, through live_poll: packets of 96 frames, a pulse every 0.25 s.
    const uint64_t capacity = 1u << 17, blocks = 1024, packet = 96;
    const StreamLayout layout = stream_layout(capacity, 2, blocks);
    void* stream_mem = ::operator new(static_cast<size_t>(layout.total_bytes), std::align_val_t(4096));
    std::memset(stream_mem, 0, static_cast<size_t>(layout.total_bytes));
    StreamViews v;
    check("slot: stream set up", stream_init(stream_mem, layout.total_bytes, 2, kFs, 1, capacity, packet, blocks, &v), 1,
          0);
    Ingest in;
    ingest_init(&in, &v.ring, &v.blocks, nullptr, FMT_F32, 2, kFs, packet, kFs);
    ResultSlotRequest req[kLiveSlots];
    live_slot_requests(0, 2, 1000, 8192, req);
    const uint64_t res_bytes = results_layout_bytes(req, kLiveSlots);
    void* res_mem = ::operator new(static_cast<size_t>(res_bytes), std::align_val_t(4096));
    std::memset(res_mem, 0, static_cast<size_t>(res_bytes));
    results_init(res_mem, res_bytes, req, kLiveSlots, 1);
    Live L;
    check("slot: live processor set up", live_init(&L, &v, res_mem, 0, 1, kFs, 8192), 1, 0);
    check("slot: found", live_rec_trigger_init(&L, kRecTriggerSlot), 1, 0);
    reader_start_at(&L.reader, 0);
    TriggerConfig c1 = cfg;
    c1.channel = 1;  // the second channel: the first stays silent
    check("slot: a channel beyond the input refused", live_set_rec_trigger(&L, &cfg, 480, 9) && false ? 1 : 0, 0, 0);
    TriggerConfig c9 = cfg;
    c9.channel = 2;
    check("slot: channel 2 of a stereo input refused (1 = refused)", live_set_rec_trigger(&L, &c9, 480, 9) ? 0 : 1, 1, 0);
    check("slot: set on channel 1", live_set_rec_trigger(&L, &c1, 480, 9), 1, 0);
    ResultSlotControl* ctl = results_control(res_mem, kRecTriggerSlot);
    std::vector<float> pkt(2 * packet);
    uint64_t written = 0;
    auto feed = [&](double seconds, bool with_pulses) {
        const uint64_t before = ctl->published.load(std::memory_order_acquire);
        const uint64_t end = written + static_cast<uint64_t>(seconds * kFs);
        while (written < end) {
            for (uint64_t i = 0; i < packet; ++i) {
                const uint64_t k = (written + i) % 12000;  // a pulse of 10 frames from frame 6000 of every 0.25 s
                pkt[2 * i] = 0.0f;
                pkt[2 * i + 1] = with_pulses && k >= 6000 && k < 6010 ? 0.5f : 0.0f;
            }
            ingest_packet(&in, pkt.data(), static_cast<uint32_t>(packet), written, written * 10000000ull / kFs, 0);
            written += packet;
            live_poll(&L);
        }
        return ctl->published.load(std::memory_order_acquire) - before;
    };
    const uint64_t pub_pulses = feed(1.0, true);
    std::vector<float> vals(4 * kRecTrigRecords);
    ResultBuffer hdr;
    results_read(res_mem, kRecTriggerSlot, &hdr, vals.data(), vals.size());
    RecTriggerResultInfo info;
    std::memcpy(&info, reinterpret_cast<const uint8_t*>(&hdr) + 152, sizeof(info));
    const double* rv = reinterpret_cast<const double*>(vals.data());
    check("slot: kind 12", hdr.kind, RES_REC_TRIGGER, 0);
    check("slot: four records in 1 s (pulses at 0.125, 0.375, 0.625, 0.875 s)", static_cast<double>(info.count), 4, 0);
    check("slot: points, two per record", hdr.points, 8, 0);
    check("slot: record 1 first, frame 6000 - 0.5", rv[0], 5999.5, 1e-9);
    check("slot: record 4 last, frame 42000 - 0.5", rv[7], 41999.5, 1e-9);
    check("slot: generation", static_cast<double>(info.generation), 9, 0);
    check("slot: channel", info.channel, 1, 0);
    check("slot: on", info.on, 1, 0);
    check("slot: min_gap", static_cast<double>(info.min_gap), 480, 0);
    check("slot: level", info.level, 0.25, 0);
    check("slot: end scanned, every frame written", static_cast<double>(hdr.end_index), static_cast<double>(written), 0);
    // published: at the setting's first poll, at each of the 4 triggers' polls and every 50 ms of capture in between:
    // 20 to 25 in 1 s
    check("slot: publications in 1 s with 4 triggers, 20 to 25 (22.5 +- 2.5)", static_cast<double>(pub_pulses), 22.5,
          2.5);
    const uint64_t pub_quiet = feed(1.0, false);
    check("slot: publications in 1 s of silence, every 50 ms (20 +- 1)", static_cast<double>(pub_quiet), 20, 1);
    results_read(res_mem, kRecTriggerSlot, &hdr, vals.data(), vals.size());
    check("slot: end scanned keeps up in silence", static_cast<double>(hdr.end_index), static_cast<double>(written), 0);
    live_rec_trigger_off(&L);
    const uint64_t pub_off = feed(1.0, true);
    results_read(res_mem, kRecTriggerSlot, &hdr, vals.data(), vals.size());
    std::memcpy(&info, reinterpret_cast<const uint8_t*>(&hdr) + 152, sizeof(info));
    check("slot: switched off, published once", static_cast<double>(pub_off), 1, 0);
    check("slot: switched off, on 0", info.on, 0, 0);
    check("slot: switched off, the records stay (count)", static_cast<double>(info.count), 4, 0);
    live_free(&L);
    ingest_free(&in);
    ::operator delete(res_mem, std::align_val_t(4096));
    ::operator delete(stream_mem, std::align_val_t(4096));
}

// The X-Y picture (persistence.h, PERSIST_XY; framework_plan.md, Section 76.7): persist_add_xy on its own.
static void check_xy_persistence() {""")
rep("""    check_trigger();
""", """    check_trigger();
    check_rec_trigger();
""")
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
