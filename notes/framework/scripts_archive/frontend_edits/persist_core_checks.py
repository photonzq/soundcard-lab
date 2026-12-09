"""core_checks.cpp: the scope's persistence picture through live processing and the results mapping (Section 23)."""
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


new_fn = r'''static void check_live_persist() {
    std::printf("live processing: the scope's persistence picture in the results mapping\n");
    // 1 s of a 1 kHz tone of 0.25 FS on two channels (channel 1 pi/4 ahead), as in check_live. A rising trigger at 0 FS
    // with a span of 120 frames (2.5 periods), 30 of them before the trigger: traces do not overlap, so every third
    // crossing gives a trace, at 48 + 144 k frames; the last whose post-trigger frames lie within the second is
    // k = 332, so 333 traces are counted.
    TestSourceConfig cfg;
    std::memset(&cfg, 0, sizeof(cfg));
    cfg.sample_rate = 48000;
    cfg.channels = 2;
    cfg.packet_frames = 480;
    cfg.tones[0] = {1000.0, 0.25};
    cfg.n_tones = 1;
    cfg.noise_rms = 1e-4;
    cfg.seed = 3;
    cfg.total_frames = 48000;
    TestStream t;
    test_stream(&t, 1 << 17, 2, 480, 1024);
    Ingest in;
    ingest_init(&in, &t.v.ring, &t.v.blocks, nullptr, FMT_F32, 2, 48000, 480, 48000);
    test_source_run(&cfg, &in, nullptr);

    ResultSlotRequest req[kLiveSlots];
    live_slot_requests(0, 2, 1000, 8192, req);
    const uint64_t bytes = results_layout_bytes(req, kLiveSlots);
    Block mem = block_alloc(bytes);
    results_init(mem.p, bytes, req, kLiveSlots, 1234);
    Live L;
    check("live processor set up", live_init(&L, &t.v, mem.p, 0, 1, 48000, 8192), 1, 0);
    check("persistence slot found", live_persist_init(&L, kPersistSlot), 1, 0);
    reader_start_at(&L.reader, 0);

    LiveScopeSettings ss;
    std::memset(&ss, 0, sizeof(ss));
    ss.scope.trigger.type = TRIG_EDGE;
    ss.scope.trigger.slope = SLOPE_RISING;
    ss.scope.trigger.level = 0.0;
    ss.scope.trigger.hysteresis = 0.01;
    ss.scope.mode = TRIG_NORMAL;
    ss.scope.span = 120;
    ss.scope.pre_frames = 30;
    ss.scope.auto_timeout = 4800;
    ss.max_points = 1000;
    live_set_scope(&L, &ss);
    // The picture: 240 columns (2 per frame) by 100 rows over -0.5 .. 0.5 FS, a level v on row (0.5 - v) 100.
    PersistConfig pc;
    std::memset(&pc, 0, sizeof(pc));
    pc.width = 240;
    pc.height = 100;
    pc.flags = PERSIST_ON;
    pc.length = 0.0;
    for (uint32_t c = 0; c < kPersistMaxChannels; ++c) {
        pc.y_min[c] = -0.5f;
        pc.y_max[c] = 0.5f;
    }
    check("persistence set", live_set_persist(&L, &pc, 10.0, 42.0), 1, 0);
    const uint32_t n_pub = live_poll(&L);
    check("one poll publishes the newest trace and one picture", n_pub, 2, 0);

    std::vector<float> vals(2 * 240 * 100 / 4);
    ResultBuffer hdr;
    const uint64_t num = results_read(mem.p, kPersistSlot, &hdr, vals.data(), vals.size());
    PersistResultInfo info;
    std::memcpy(&info, reinterpret_cast<const uint8_t*>(&hdr) + 152, sizeof(info));
    check("picture: result number", static_cast<double>(num), 1, 0);
    check("picture: kind", hdr.kind, RES_PERSIST, 0);
    check("picture: channels", hdr.channels, 2, 0);
    check("picture: 32-bit units per channel (240 x 100 / 4)", hdr.points, 6000, 0);
    check("picture: traces counted (every third crossing)", static_cast<double>(info.records), 333, 0);
    check("picture: traces skipped", static_cast<double>(info.skipped), 0, 0);
    check("picture: triggers lost from a full queue", static_cast<double>(info.dropped), 0, 0);
    check("picture: the client's tag", info.tag, 42.0, 0.0);
    check("picture: size (columns, rows)", info.width * 1000.0 + info.height, 240100.0, 0.0);
    check("picture: x0, the left edge 30 frames before the trigger (s)", hdr.x0, -30.0 / 48000.0, 1e-15);
    check("picture: dx, one column (s)", hdr.dx, 120.0 / 240.0 / 48000.0, 1e-15);
    const uint8_t* px = reinterpret_cast<const uint8_t*>(vals.data());
    // Column 60 holds the trigger (30 frames of 120 into 240 columns) and the half frame after it: channel 0 rises
    // from 0 FS (row 50) to 0.0164 FS (row 48.4), channel 1 from 0.25 sin(pi/4) = 0.177 FS (row 32.3) to row 31.2.
    // Every trace passes through these pixels: they read 255.
    check("picture, channel 0: the trigger's column, row 49 (byte)", px[49 * 240 + 60], 255, 0);
    check("picture, channel 1: the trigger's column, row 32 (byte)", px[240 * 100 + 32 * 240 + 60], 255, 0);
    uint32_t above = 0;
    for (uint32_t i = 0; i < 20 * 240; ++i) above += px[i] != 0 ? 1u : 0u;
    check("picture, channel 0: nothing above 0.3 FS (rows 0 .. 19, lit pixels)", above, 0, 0);

    // A setting of the same span and trigger position keeps the picture; another span starts it again.
    check("no new frames: nothing published", live_poll(&L), 0, 0);
    ss.scope.trigger.level = 0.01;
    live_set_scope(&L, &ss);
    check("same span and position: the picture is kept (traces)", static_cast<double>(L.persist.records), 333, 0);
    ss.scope.span = 240;
    live_set_scope(&L, &ss);
    live_poll(&L);
    results_read(mem.p, kPersistSlot, &hdr, vals.data(), vals.size());
    PersistResultInfo info2;
    std::memcpy(&info2, reinterpret_cast<const uint8_t*>(&hdr) + 152, sizeof(info2));
    check("another span: the picture starts again (traces)", static_cast<double>(info2.records), 0, 0);
    check("another span: a new generation", info2.generation, info.generation + 1, 0);
    pc.flags = 0;
    check("persistence off", live_set_persist(&L, &pc, 10.0, 43.0), 1, 0);
    check("persistence off: buffers freed", L.persist.hits == nullptr ? 1 : 0, 1, 0);
    live_free(&L);
    ingest_free(&in);
    block_free(&mem);
    block_free(&t.mem);
}

'''

rep('''static void check_sysfx_journal() {''', new_fn + '''static void check_sysfx_journal() {''')
rep('''    check_live();
''', '''    check_live();
    check_live_persist();
''')
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("ok")
