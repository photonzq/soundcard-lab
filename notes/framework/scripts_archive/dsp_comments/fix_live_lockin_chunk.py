"""The lock-in stream's copy buffer made small and fixed, on the user's choice: 1b43e2e8 sized it like lockin_out, for
the worst case of one output per input frame over the whole input ring (lockin_out_cap = the ring's capacity + 16
outputs of 96 bytes: 50 MB at 48 kHz, 201 MB at 192 kHz, reserved though barely touched). It now holds
kLockinWriteChunk = 4096 outputs (384 KiB), and lockin_run copies and writes a batch in parts of at most that many
outputs, each with its own block record, which also stays within the stream's largest write K as before.
core_checks gains a check of a batch of 48000 outputs (the input's rate, one output per frame) through that buffer.
Keeps each file's line ends; refuses unless each passage occurs once. Run from the repository root.
"""
import sys

EDITS = {
    "engine/src/live.h": [
        ("""    // lockin_out_cap frames of kLockinChannels floats: a batch's outputs laid out as the lock-in stream's frames,
    // allocated once with lockin_out so that lockin_run allocates nothing in the processing thread
    float* lockin_frames;
""",
         """    // kLockinWriteChunk frames of kLockinChannels floats: a part of a batch's outputs laid out as the lock-in
    // stream's frames, allocated once with lockin_out so that lockin_run allocates nothing in the processing thread
    float* lockin_frames;
"""),
        ("""struct Live {
""",
         """// The lock-in outputs that lockin_run copies and writes at once (live.cpp): the frame buffer it copies them through
// holds this many, 4096 x kLockinChannels floats = 4096 x 96 bytes = 384 KiB, and a longer batch goes out in parts,
// each with its own block record. 4096 is a design choice: a power of two well above a normal poll's batch (the
// processing thread polls every few milliseconds, and even at the highest output rate, the input's own with one
// output per frame, 5 ms at 192 kHz bring 960 outputs), so that a longer batch, after a stall, is the only one split,
// while the buffer stays small whatever the rate. A buffer for the worst case, one output per frame over the whole
// input ring as lockin_out is sized, would take the ring's capacity times 96 bytes: 50 MB at 48 kHz, 201 MB at
// 192 kHz.
constexpr uint32_t kLockinWriteChunk = 4096;

struct Live {
"""),
    ],
    "engine/src/live.cpp": [
        ("""    L->lockin_frames = static_cast<float*>(
        std::malloc(static_cast<size_t>(L->lockin_out_cap) * kLockinChannels * sizeof(float)));
""",
         """    L->lockin_frames = static_cast<float*>(std::malloc(static_cast<size_t>(kLockinWriteChunk) * kLockinChannels *
                                                       sizeof(float)));
"""),
        ("""    // A batch is continuous at intervals of D capture frames. Publish at most K outputs with each block record
    // so the lossy reader's overwrite bound still holds after the processor has fallen behind.
    const uint64_t K = s->hdr->largest_write_frames;
    // the frames in the buffer allocated with lockin_out (n <= lockin_out_cap, lockin_feed's bound): no allocation here
    float* frames = L->lockin_frames;
    for (uint32_t i = 0; i < n; ++i)
        std::memcpy(&frames[static_cast<size_t>(i) * ch], L->lockin_out[i].xy, ch * sizeof(float));
    for (uint32_t done = 0; done < n;) {
        const uint32_t m = static_cast<uint32_t>(std::min<uint64_t>(n - done, K));
        BlockRecord rec = {ring_write_count(&s->ring), L->lockin_out[done].index, 0, m,
                           L->lockin_break_pending ? static_cast<uint32_t>(BLK_SESSION_START) : 0u};
        blocks_append(&s->blocks, &rec);
        ring_write(&s->ring, frames + static_cast<size_t>(done) * ch, m);
        L->lockin_break_pending = false;
        done += m;
    }""",
         """    // A batch is continuous at intervals of D capture frames. Publish at most K outputs with each block record
    // so the lossy reader's overwrite bound still holds after the processor has fallen behind. Each part, of at most
    // K and at most kLockinWriteChunk outputs (live.h), is copied into the frame buffer allocated with the bank, so
    // that nothing is allocated here, and written with its own record; m >= 1 while outputs remain, since K >= 1.
    const uint64_t K = s->hdr->largest_write_frames;
    const uint64_t part = std::min<uint64_t>(K, kLockinWriteChunk);
    float* frames = L->lockin_frames;
    for (uint32_t done = 0; done < n;) {
        const uint32_t m = static_cast<uint32_t>(std::min<uint64_t>(n - done, part));
        for (uint32_t i = 0; i < m; ++i)
            std::memcpy(&frames[static_cast<size_t>(i) * ch], L->lockin_out[done + i].xy, ch * sizeof(float));
        BlockRecord rec = {ring_write_count(&s->ring), L->lockin_out[done].index, 0, m,
                           L->lockin_break_pending ? static_cast<uint32_t>(BLK_SESSION_START) : 0u};
        blocks_append(&s->blocks, &rec);
        ring_write(&s->ring, frames, m);
        L->lockin_break_pending = false;
        done += m;
    }"""),
    ],
    "engine/diagnostics/core_checks.cpp": [
        ("""        check("lock-in batch too large for a lossless hold: all outputs counted as refused",
              static_cast<double>(L.lockin_refused), 100, 0);
        block_free(&held.mem);
    }
""",
         """        check("lock-in batch too large for a lossless hold: all outputs counted as refused",
              static_cast<double>(L.lockin_refused), 100, 0);
        block_free(&held.mem);

        // A batch longer than the frame buffer the outputs are copied through (kLockinWriteChunk, live.h): at the
        // input's own rate (D = 1, one output per frame) the 48000 frames give 48000 outputs, written into a stream
        // whose K = 2^15 exceeds the buffer, so in ceil(48000 / kLockinWriteChunk) records of at most
        // kLockinWriteChunk frames, continuous, only the first starting a session.
        check("lock-in output rate at the input's rate (Hz)", lockin_set_rate(live_lockin(&L), 48000.0), 48000.0, 0.0);
        TestStream big;
        test_stream(&big, 1 << 16, kLockinChannels, 1 << 15, 256);
        live_lockin_stream(&L, &big.v, "test-lockin-big", 4);
        reader_start_at(&L.reader, 0);
        live_poll(&L);
        check("lock-in batch over the copy buffer: outputs written (frames)",
              static_cast<double>(ring_write_count(&big.v.ring)), 48000, 0);
        BlockRecord gb[64];
        bool gall = false;
        const uint64_t ng = blocks_copy_since(&big.v.blocks, 0, gb, 64, &gall);
        uint64_t glargest = 0, gsum = 0;
        bool gcontinuous = true, gone_start = true;
        for (uint64_t j = 0; j < ng; ++j) {
            glargest = std::max<uint64_t>(glargest, gb[j].frames);
            gsum += gb[j].frames;
            if (j > 0 && gb[j].first_index != gb[j - 1].first_index + gb[j - 1].frames) gcontinuous = false;
            if (((gb[j].flags & BLK_SESSION_START) != 0) != (j == 0)) gone_start = false;
        }
        check("lock-in batch over the copy buffer: block records",
              static_cast<double>(gall ? ng : 0), (48000 + kLockinWriteChunk - 1) / kLockinWriteChunk, 0);
        check("lock-in batch over the copy buffer: the largest record (frames), the buffer's size",
              static_cast<double>(glargest), kLockinWriteChunk, 0);
        check("lock-in batch over the copy buffer: the records' frames add up (frames)", static_cast<double>(gsum),
              48000, 0);
        check("lock-in batch over the copy buffer: records continuous, only the first starting a session (1 = yes)",
              gcontinuous && gone_start ? 1.0 : 0.0, 1.0, 0.0);
        block_free(&big.mem);
    }
"""),
    ],
}

for path, edits in EDITS.items():
    raw = open(path, "rb").read().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    for old, new in edits:
        if text.count(old) != 1:
            sys.exit(f"refused: {path}: a passage found {text.count(old)} times: {old[:70]!r}")
    for old, new in edits:
        text = text.replace(old, new)
    open(path, "wb").write((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print("edited", path)
