r"""Checks of the engine's X-Y picture (framework_plan.md, Section 76.7). engine/diagnostics/dsp_checks.cpp:
check_xy_persistence, persist_add_xy on its own (a circle on its pixels, the hits of every interval, runs joined across
pieces as one run, a break, the weights in seconds, refusals). engine/diagnostics/core_checks.cpp:
check_live_xy_persist, through the live processor and the results mapping (the ellipse of the test tone's two
channels, the metadata, off). engine/diagnostics/command_checks.cpp: eleven slots, slot 10 after slot 9. Each anchor
must occur exactly once. Argument: the repository root.

    python edit_engine_xy_persist_checks.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])


def patch(rel, edits):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in edits:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: anchor found {n} times: {old[:90]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"patched {rel}")


DSP = r"""// The X-Y picture (persistence.h, PERSIST_XY; framework_plan.md, Section 76.7): persist_add_xy on its own.
static void check_xy_persistence() {
    std::printf("X-Y picture: two channels against each other, every frame\n");
    // A circle of radius 0.5 FS, x = 0.5 cos and y = 0.5 sin of a 100 Hz phase at 48 kHz (480 frames a turn, 10 turns
    // in 4800 frames), on 64 x 64 pixels over -1 .. 1 FS on both axes, 32 pixels per FS: centre (32, 32), radius 16.
    const uint32_t n = 4800, W = 64, H = 64;
    std::vector<float> fr(2 * n), far_right(2 * n);
    for (uint32_t i = 0; i < n; ++i) {
        const double t = 2.0 * kPiD * 100.0 * i / kFs;
        fr[2 * i] = static_cast<float>(0.5 * std::cos(t));
        fr[2 * i + 1] = static_cast<float>(0.5 * std::sin(t));
        far_right[2 * i] = static_cast<float>(1.5 + 0.25 * std::cos(t));  // wholly right of the picture
        far_right[2 * i + 1] = fr[2 * i + 1];
    }
    PersistConfig pc;
    std::memset(&pc, 0, sizeof(pc));
    pc.width = W;
    pc.height = H;
    pc.flags = PERSIST_ON | PERSIST_PER_SAMPLE | PERSIST_SECONDS | PERSIST_XY;
    pc.length = 0.0;  // infinite: every interval adds 1 in all
    pc.x_channel = 0;
    pc.y_channel = 1;
    pc.x_min = -1.0f;
    pc.x_max = 1.0f;
    pc.y_min[0] = -1.0f;
    pc.y_max[0] = 1.0f;
    Persist p;
    std::memset(&p, 0, sizeof(p));
    check("X-Y picture set (1 = yes)", persist_set(&p, &pc, 2), 1, 0);
    check("X-Y picture: one picture of two channels", p.channels, 1, 0);
    const auto sum = [&]() {
        double s = 0.0;
        for (uint32_t i = 0; i < W * H; ++i) s += p.hits[i];
        return s;
    };
    persist_add_xy(&p, fr.data(), 2, 0, n, n / static_cast<double>(kFs), true);
    check("one run: the hits add up to its 4799 intervals", sum(), 4799.0, 1e-9);
    check("one run: frames counted", static_cast<double>(p.records), 4800.0, 0);
    // Every pixel the circle crosses has its centre within half a diagonal (0.7071 pixels) of the circle.
    double worst = 0.0;
    uint32_t lit = 0;
    for (uint32_t r = 0; r < H; ++r)
        for (uint32_t c = 0; c < W; ++c)
            if (p.hits[r * W + c] > 0.0) {
                ++lit;
                const double d = std::fabs(std::hypot(c + 0.5 - 32.0, r + 0.5 - 32.0) - 16.0);
                worst = std::max(worst, d);
            }
    check("one run: each lit pixel's centre from the circle (pixels, at most half a diagonal)", worst, 0.0, 0.7072);
    check("one run: the centre pixel dark (hits)", p.hits[32 * W + 32], 0.0, 0);
    std::printf("    (%u pixels lit)\n", lit);
    std::vector<double> whole(p.hits, p.hits + W * H);
    std::vector<uint8_t> bytes(W * H);
    persist_encode(&p, 0, 1.0, bytes.data());
    check("one run: the brightest byte", *std::max_element(bytes.begin(), bytes.end()), 255, 0);
    // The same frames in ten pieces of 480, each joined to the one before: the same picture as the one run.
    persist_clear(&p);
    for (uint32_t k = 0; k < 10; ++k)
        persist_add_xy(&p, fr.data() + 2 * 480 * k, 2, 480 * k, 480, (480.0 * (k + 1)) / kFs, true);
    double diff = 0.0;
    for (uint32_t i = 0; i < W * H; ++i) diff = std::max(diff, std::fabs(p.hits[i] - whole[i]));
    check("ten joined pieces: the picture of the one run (largest difference in hits)", diff, 0.0, 0);
    // A break before the sixth piece: the line from piece five's last frame to piece six's first is not drawn.
    persist_clear(&p);
    for (uint32_t k = 0; k < 10; ++k)
        persist_add_xy(&p, fr.data() + 2 * 480 * k, 2, 480 * k, 480, (480.0 * (k + 1)) / kFs, k != 5);
    check("a break between two pieces: one interval fewer", sum(), 4798.0, 1e-9);
    // A piece that does not follow on (another first index) is not joined either.
    persist_clear(&p);
    persist_add_xy(&p, fr.data(), 2, 0, 480, 0.01, true);
    persist_add_xy(&p, fr.data() + 2 * 480, 2, 481, 480, 0.02, true);
    check("a piece that does not follow on: not joined (intervals)", sum(), 2.0 * 479.0, 1e-9);
    // A run wholly outside the levels adds nothing.
    persist_clear(&p);
    persist_add_xy(&p, far_right.data(), 2, 0, n, 0.1, true);
    check("a run right of the picture: no hits", sum(), 0.0, 0);
    // In seconds, a length of 2 s: a run at 1 s, then one at 3 s, weighs 255 times as much: the hits add up to
    // 4799 (1 + 255).
    pc.length = 2.0;
    check("length 2 s set (1 = yes)", persist_set(&p, &pc, 2), 1, 0);
    persist_add_xy(&p, fr.data(), 2, 0, n, 1.0, true);
    persist_add_xy(&p, fr.data(), 2, 10 * n, n, 3.0, true);
    check("2 s later a run weighs 255 times as much (all hits over 4799 x 256)", sum() / (4799.0 * 256.0), 1.0, 1e-12);
    check("the fade 2 s after the latest run, 1/255", persist_fade(&p, 5.0) * 255.0, 1.0, 1e-12);
    // Refused: a channel the stream does not have, an empty range on either axis.
    PersistConfig bad = pc;
    bad.y_channel = 2;
    check("refused: channel 3 of a stream of 2 (1 = refused)", persist_set(&p, &bad, 2) ? 0 : 1, 1, 0);
    bad = pc;
    bad.x_min = bad.x_max;
    check("refused: an empty range along x (1 = refused)", persist_set(&p, &bad, 2) ? 0 : 1, 1, 0);
    bad = pc;
    bad.y_max[0] = -2.0f;
    check("refused: a range along y the wrong way round (1 = refused)", persist_set(&p, &bad, 2) ? 0 : 1, 1, 0);
    persist_free(&p);
}

static void check_persistence() {"""

CORE = r"""static void check_live_xy_persist() {
    std::printf("live processing: the X-Y picture in the results mapping\n");
    // 1 s of the 1 kHz tone of 0.25 FS on two channels, channel 1 pi/4 ahead, as in check_live_persist: channel 1
    // against channel 0 is the ellipse x^2 - 2 x y cos(pi/4) + y^2 = (0.25 sin(pi/4))^2. The picture: 100 x 100 pixels
    // over -0.5 .. 0.5 FS on both axes (100 pixels per FS), infinite length; no scope, so that only it is published.
    TestSourceConfig cfg;
    std::memset(static_cast<void*>(&cfg), 0, sizeof(cfg));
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
    check("X-Y slot found", live_xy_persist_init(&L, kXyPersistSlot), 1, 0);
    reader_start_at(&L.reader, 0);
    PersistConfig pc;
    std::memset(&pc, 0, sizeof(pc));
    pc.width = 100;
    pc.height = 100;
    pc.flags = PERSIST_ON | PERSIST_XY;
    pc.length = 0.0;
    pc.x_channel = 0;
    pc.y_channel = 1;
    pc.x_min = -0.5f;
    pc.x_max = 0.5f;
    pc.y_min[0] = -0.5f;
    pc.y_max[0] = 0.5f;
    check("X-Y picture set", live_set_xy_persist(&L, &pc, 10.0, 7.0), 1, 0);
    check("one poll publishes the X-Y picture", live_poll(&L), 1, 0);

    std::vector<float> vals(100 * 100 / 4);
    ResultBuffer hdr;
    const uint64_t num = results_read(mem.p, kXyPersistSlot, &hdr, vals.data(), vals.size());
    PersistResultInfo info;
    std::memcpy(&info, reinterpret_cast<const uint8_t*>(&hdr) + 152, sizeof(info));
    check("X-Y picture: result number", static_cast<double>(num), 1, 0);
    check("X-Y picture: kind", hdr.kind, RES_XY_PERSIST, 0);
    check("X-Y picture: one picture", hdr.channels, 1, 0);
    check("X-Y picture: 32-bit units (100 x 100 / 4)", hdr.points, 2500, 0);
    check("X-Y picture: frames counted, the whole second", static_cast<double>(info.records), 48000, 0);
    check("X-Y picture: the client's tag", info.tag, 7.0, 0.0);
    check("X-Y picture: flags on, per sample, seconds and X-Y",
          info.flags, PERSIST_ON | PERSIST_PER_SAMPLE | PERSIST_SECONDS | PERSIST_XY, 0);
    check("X-Y picture: x0, the left of X's range (FS)", hdr.x0, -0.5, 1e-7);
    check("X-Y picture: dx, one column (FS)", hdr.dx, 0.01, 1e-9);
    double total = 0.0;
    for (uint32_t i = 0; i < 100 * 100; ++i) total += L.xy.hits[i];
    check("X-Y picture: the hits add up to the second's 47 999 intervals, joined across the pieces", total, 47999.0,
          1e-6);
    // Every lit byte lies on the ellipse: its centre within half a diagonal of it, and a little for the noise
    // (1e-4 FS rms, 0.01 pixels).
    std::vector<double> ex(4096), ey(4096);
    for (int k = 0; k < 4096; ++k) {
        const double th = 2.0 * 3.141592653589793 * k / 4096.0;
        ex[k] = 0.25 * std::sin(th) * 100.0;
        ey[k] = 0.25 * std::sin(th + 3.141592653589793 / 4.0) * 100.0;
    }
    const uint8_t* px = reinterpret_cast<const uint8_t*>(vals.data());
    double worst = 0.0;
    for (uint32_t r = 0; r < 100; ++r)
        for (uint32_t c = 0; c < 100; ++c)
            if (px[r * 100 + c] != 0) {
                const double x = c + 0.5 - 50.0, y = 50.0 - (r + 0.5);
                double d = 1e9;
                for (int k = 0; k < 4096; ++k) d = std::min(d, std::hypot(x - ex[k], y - ey[k]));
                worst = std::max(worst, d);
            }
    check("X-Y picture: each lit pixel's centre from the ellipse (pixels)", worst, 0.0, 0.75);
    check("X-Y picture: the centre dark (byte)", px[50 * 100 + 50], 0, 0);
    pc.flags = 0;
    check("X-Y picture off", live_set_xy_persist(&L, &pc, 10.0, 8.0), 1, 0);
    check("X-Y picture off: buffer freed", L.xy.hits == nullptr ? 1 : 0, 1, 0);
    live_free(&L);
    ingest_free(&in);
    block_free(&mem);
    block_free(&t.mem);
}

static void check_oscillator() {"""

patch("engine/diagnostics/dsp_checks.cpp", [
    ("static void check_persistence() {", DSP),
    ("    check_persistence();\n", "    check_persistence();\n    check_xy_persistence();\n"),
])
patch("engine/diagnostics/core_checks.cpp", [
    ("static void check_oscillator() {", CORE),
    ("    check_live_persist();\n", "    check_live_persist();\n    check_live_xy_persist();\n"),
])
patch("engine/diagnostics/command_checks.cpp", [
    ('''    check("results mapping of ten slots laid out (1 = yes)", results_init(res.p, res.bytes, req, kLiveSlots, 1), 1, 0);
    const ResultsHeader* rh = static_cast<const ResultsHeader*>(res.p);
    check("slots in the mapping", rh->slot_count, 10, 0);''',
     '''    check("results mapping of eleven slots laid out (1 = yes)", results_init(res.p, res.bytes, req, kLiveSlots, 1), 1, 0);
    const ResultsHeader* rh = static_cast<const ResultsHeader*>(res.p);
    check("slots in the mapping", rh->slot_count, 11, 0);'''),
    ('''          static_cast<double>(rh->slots[kHarmonicsSlot].offset + 64 + 2 * rh->slots[kHarmonicsSlot].buffer_bytes), 0);
''',
     '''          static_cast<double>(rh->slots[kHarmonicsSlot].offset + 64 + 2 * rh->slots[kHarmonicsSlot].buffer_bytes), 0);
    // slot 10, the X-Y picture (plan Section 76.7), after the others
    check("slot 10: kind 11, the X-Y picture", rh->slots[kXyPersistSlot].kind, RES_XY_PERSIST, 0);
    check("slot 10: one picture", rh->slots[kXyPersistSlot].max_channels, 1, 0);
    check("slot 10: 1600 x 800 bytes in 32-bit units", rh->slots[kXyPersistSlot].max_points, 320000, 0);
    check("slot 10 starts where slot 9 ends, so that no other slot moved (offset)",
          static_cast<double>(rh->slots[kXyPersistSlot].offset),
          static_cast<double>(rh->slots[kScopeAvgSlot].offset + 64 + 2 * rh->slots[kScopeAvgSlot].buffer_bytes), 0);
'''),
])
