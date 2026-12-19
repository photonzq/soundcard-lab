"""C3 (performance_review.md, "Suggested optimizations"): a finite linear average that completes less than the
publication interval after the last publication was never published, since once complete welch_feed no longer moves
acc_end_index, the throttle's only gate (live.cpp). The throttle now lets a completed average through; the duplicate
guard (published_segments, last_spectrum_end) still stops it being published twice. core_checks gains
check_complete_average_published: packets pushed in two steps, a hop of 2048 under a publication interval of 3200
frames, a linear average of two. Argument: the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        if s.count(a) != 1:
            sys.exit(f"{rel}: not found once: {a[:80]!r}")
        s = s.replace(a, b)
    p.write_bytes(s.replace("\n", eol).encode("utf-8"))
    print("edited", rel)


edit("engine/src/live.cpp", [
    ("""    if (L->spectrum_on && L->welch_ready && !L->spectrum_triggered && L->welch.segments > 0 &&
        (L->welch.segments != L->published_segments || L->welch.cfg.average == AVG_NONE) &&
        L->welch.acc_end_index != L->last_spectrum_end &&
        (L->min_publish_frames == 0 || L->welch.acc_end_index >= L->last_spectrum_end + L->min_publish_frames)) {""",
     """    // A completed linear average goes out at once: it adds no more segments, so its end would never pass the
    // publication interval again (performance_review.md, "Suggested optimizations", C3).
    if (L->spectrum_on && L->welch_ready && !L->spectrum_triggered && L->welch.segments > 0 &&
        (L->welch.segments != L->published_segments || L->welch.cfg.average == AVG_NONE) &&
        L->welch.acc_end_index != L->last_spectrum_end &&
        (L->min_publish_frames == 0 || welch_complete(&L->welch) ||
         L->welch.acc_end_index >= L->last_spectrum_end + L->min_publish_frames)) {"""),
])

CHECK = r"""
// A finite linear average that completes less than the publication interval after the last publication is published
// all the same (performance_review.md, "Suggested optimizations", C3): one channel at 48 kHz, 4096-point segments every
// 2048 frames, a linear average of two, published at most every 3200 frames. The first segment goes out at the first
// poll; the second completes the average 2048 frames later, short of 3200, at the second poll.
static void check_complete_average_published() {
    std::printf("live spectrum: a completed average published within the publication interval\n");
    TestStream t;
    test_stream(&t, 1 << 16, 1, 512, 256);
    Ingest in;
    ingest_init(&in, &t.v.ring, &t.v.blocks, nullptr, FMT_F32, 1, 48000, 512, 48000);
    ResultSlotRequest req[kLiveSlots];
    live_slot_requests(0, 1, 1000, 4096, req);
    const uint64_t bytes = results_layout_bytes(req, kLiveSlots);
    Block mem = block_alloc(bytes);
    results_init(mem.p, bytes, req, kLiveSlots, 99);
    Live L;
    live_init(&L, &t.v, mem.p, 0, 1, 48000, 4096);
    reader_start_at(&L.reader, 0);
    WelchConfig wc = {4096, 2048, 1, WIN_HANN, 48000.0, true, AVG_LINEAR, 2};
    live_set_spectrum(&L, &wc, SCALE_POWER_DBFS, 3200);
    std::vector<float> packet(512);
    uint64_t pos = 0;
    auto push = [&](uint64_t frames) {
        for (uint64_t end = pos + frames; pos < end; pos += 512) {
            for (uint32_t i = 0; i < 512; ++i)
                packet[i] = static_cast<float>(0.25 * std::sin(2.0 * 3.14159265358979323846 * 1000.0 * (pos + i) / 48000.0));
            ingest_packet(&in, packet.data(), 512, pos, 0, 0);
        }
    };
    std::vector<float> vals(4096);
    ResultBuffer hdr;
    push(4096);
    live_poll(&L);
    uint64_t num = results_read(mem.p, 1, &hdr, vals.data(), vals.size());
    check("first segment published (result number, segments)", static_cast<double>(num) * 10 + hdr.segments, 11, 0);
    push(2048);
    live_poll(&L);
    num = results_read(mem.p, 1, &hdr, vals.data(), vals.size());
    check("the average of two completed 2048 frames later is published (result number, segments)",
          static_cast<double>(num) * 10 + hdr.segments, 22, 0);
    check("  flagged complete (1 = yes)", (hdr.flags & RESF_COMPLETE) != 0, 1, 0);
    push(8192);
    live_poll(&L);
    num = results_read(mem.p, 1, &hdr, vals.data(), vals.size());
    check("  and not published again while it stays complete (result number)", static_cast<double>(num), 2, 0);
    live_free(&L);
    ingest_free(&in);
    block_free(&mem);
    block_free(&t.mem);
}
"""

edit("engine/diagnostics/core_checks.cpp", [
    ("""// ---- oscillator --------------------------------------------------------------------------------------------------
""",
     CHECK.lstrip("\n") + """
// ---- oscillator --------------------------------------------------------------------------------------------------
"""),
    ("""    check_live();
    check_live_persist();""",
     """    check_live();
    check_complete_average_published();
    check_live_persist();"""),
])
