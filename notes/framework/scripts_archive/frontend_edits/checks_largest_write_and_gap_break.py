"""The C++ checks for the two fixes of fix_largest_write_and_gap_break.py (core_checks.cpp): a lock-in batch longer than
the stream's largest write goes in chunks of at most K with a block record each and the same outputs; and a gap or
silent record that ends a poll makes the next poll's first data start after a break. Run once; it stops at the first
anchor that is not found exactly once.

    python checks_largest_write_and_gap_break.py <repository root>
"""
import sys
from pathlib import Path

P = Path(sys.argv[1]) / "notes" / "framework" / "scripts_archive" / "engine_diagnostics" / "core_checks.cpp"
s = P.read_text(encoding="utf-8").replace("\r\n", "\n")


def sub(a, b):
    global s
    assert s.count(a) == 1, (a[:70], s.count(a))
    s = s.replace(a, b)


sub('''    check("lock-in snapshot: the stream's name", std::strcmp(reinterpret_cast<const char*>(&hdr) + 160, "test-lockin") == 0, 1, 0);
    block_free(&ls.mem);
    live_free(&L);''', '''    check("lock-in snapshot: the stream's name", std::strcmp(reinterpret_cast<const char*>(&hdr) + 160, "test-lockin") == 0, 1, 0);
    // A batch longer than the stream's largest write K: the same 100 outputs again (the bank starts again at index 0)
    // into a stream that advertises K = 32 go in chunks of at most 32 frames, each with its own block record, the
    // chunks continuous and only the first starting a session (ring.h: no writer publishes more than K at once).
    {
        TestStream l2;
        test_stream(&l2, 1 << 12, 2 * kMaxDemods, 32, 256);
        live_lockin_stream(&L, &l2.v, "test-lockin-2", 2);
        reader_start_at(&L.reader, 0);
        live_poll(&L);
        check("lock-in batch over K: outputs written (frames)", static_cast<double>(ring_write_count(&l2.v.ring)), 100, 0);
        BlockRecord cb[16];
        bool all = false;
        const uint64_t nc = blocks_copy_since(&l2.v.blocks, 0, cb, 16, &all);
        bool chunks_ok = nc == 4, continuous = true, one_start = true;
        uint64_t largest = 0;
        for (uint64_t j = 0; j < nc; ++j) {
            largest = std::max<uint64_t>(largest, cb[j].frames);
            if (j > 0 && (cb[j].first_index != cb[j - 1].first_index + cb[j - 1].frames ||
                          cb[j].device_position != cb[j - 1].device_position + cb[j - 1].frames * live_lockin(&L)->D))
                continuous = false;
            if (((cb[j].flags & BLK_SESSION_START) != 0) != (j == 0)) one_start = false;
        }
        check("lock-in batch over K: block records (32, 32, 32 and 4 frames)", chunks_ok ? 1.0 : 0.0, 1.0, 0.0);
        check("lock-in batch over K: the largest record (frames), at most K", static_cast<double>(largest), 32, 0);
        check("lock-in batch over K: records continuous in the ring and in capture indices (1 = yes)",
              continuous ? 1.0 : 0.0, 1.0, 0.0);
        check("lock-in batch over K: only the first record starts a session (1 = yes)", one_start ? 1.0 : 0.0, 1.0, 0.0);
        double diff = 0.0;
        for (uint64_t i = 0; i < 100; ++i)
            for (uint32_t c = 0; c < 2 * kMaxDemods; ++c)
                diff = std::max(diff, std::fabs(static_cast<double>(ring_frame(&l2.v.ring, i)[c]) - ring_frame(&ls.v.ring, i)[c]));
        check("lock-in batch over K: the same outputs as in one write (largest difference)", diff, 0.0, 0.0);
        block_free(&l2.mem);
    }
    block_free(&ls.mem);
    live_free(&L);''')

sub('''// ---- jittering positions and repeated packets --------------------------------------------------------------------''',
    '''// A gap or silent record that ends a poll: the reader carries its break over, so that the first data of the next poll
// start after a break, and the poll after that follows on.
static void check_gap_at_poll_end() {
    std::printf("reader: a gap or a silent packet at the end of a poll\\n");
    for (uint32_t flag : {static_cast<uint32_t>(BLK_GAP), static_cast<uint32_t>(BLK_SILENT)}) {
        TestStream t;
        test_stream(&t, 1024, 1, 128, 64);
        StreamReader rd;
        reader_init(&rd, &t.v, 1024);
        reader_start_at(&rd, 0);
        std::vector<sample_t> ones(100, 1.0f), zeros(100, 0.0f);
        const auto put = [&](const std::vector<sample_t>& x, uint32_t n, uint32_t f) {
            BlockRecord rec = {ring_write_count(&t.v.ring), 0, 0, n, f};
            blocks_append(&t.v.blocks, &rec);
            ring_write(&t.v.ring, x.data(), n);
        };
        put(ones, 100, BLK_SESSION_START);
        put(zeros, 50, flag);
        const ReadResult a = reader_poll(&rd);
        put(ones, 100, 0);
        const ReadResult b = reader_poll(&rd);
        put(ones, 100, 0);
        const ReadResult c = reader_poll(&rd);
        const bool gap = flag == BLK_GAP;
        check(gap ? "gap at the end of a poll: one piece of 100 frames before it"
                  : "silent packet at the end of a poll: one piece of 100 frames before it",
              a.n_pieces == 1 && a.pieces[0].frames == 100 ? 1.0 : 0.0, 1.0, 0.0);
        check(gap ? "gap at the end of a poll: the next poll's piece starts at 150 after a break (1 = yes)"
                  : "silent packet at the end of a poll: the next poll's piece starts at 150 after a break (1 = yes)",
              b.n_pieces == 1 && b.pieces[0].first_index == 150 && b.pieces[0].after_break ? 1.0 : 0.0, 1.0, 0.0);
        check(gap ? "gap at the end of a poll: the poll after that follows on (1 = yes)"
                  : "silent packet at the end of a poll: the poll after that follows on (1 = yes)",
              c.n_pieces == 1 && !c.pieces[0].after_break ? 1.0 : 0.0, 1.0, 0.0);
        reader_free(&rd);
        block_free(&t.mem);
    }
}

// ---- jittering positions and repeated packets --------------------------------------------------------------------''')
sub('''    check_end_to_end();
    check_jitter_and_repeats();''', '''    check_end_to_end();
    check_gap_at_poll_end();
    check_jitter_and_repeats();''')
P.write_text(s, encoding="utf-8", newline="\n")
print("done")
