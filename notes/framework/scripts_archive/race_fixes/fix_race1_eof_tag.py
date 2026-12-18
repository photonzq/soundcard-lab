"""RACE-1 of race_audit.md, option C: the playback ring's end of file carries the number of the flush it was written
after, and the render thread takes it only for the last flush it has done. Edits playback.h (helpers, version 2),
generator.cpp (stream_render), stream_play.cpp (the feeder), the engine's and the gateway's checks, interfaces.md and
the plan's Table 97 and its paragraph on the end of a stream.
Usage: python fix_race1_eof_tag.py <repository root>"""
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


edit("engine/src/playback.h", [
    ("constexpr uint32_t kPlaybackVersion = 1;",
     "// 2: `eof` carries the number of the flush it was written after (playback_eof_mark; race_audit.md, RACE-1)\n"
     "constexpr uint32_t kPlaybackVersion = 2;"),
    ("    std::atomic<uint32_t> eof;                  // 1: no frame follows the ones written (the file has been read)\n",
     "    std::atomic<uint32_t> eof;                  // 0, or playback_eof_mark(flush_request) once the file has been\n"
     "                                                // read: no frame follows the ones written since that flush\n"),
    ("inline uint32_t playback_data_offset() {",
     "// The end of file, tagged with the flush it belongs to (race_audit.md, RACE-1). The client stores\n"
     "// playback_eof_mark(its flush_request) once it has written the file's last frame, so a file played without a seek\n"
     "// stores 1 and an end of file written before a seek carries the old flush's number. The render thread takes the end\n"
     "// of file only for the last flush it has done: a seek's flush empties the ring, and before the client has seen the\n"
     "// flush done and cleared `eof`, an untagged flag would read as \"end of file, ring empty\" and end the playback.\n"
     "// Zero is no end of file, so an end of file written after the (2^32 - 1)-th seek of one playback would not count.\n"
     "inline uint32_t playback_eof_mark(uint64_t flush_request) { return 1u + static_cast<uint32_t>(flush_request); }\n"
     "inline bool playback_eof_holds(uint32_t eof, uint64_t flush_done) {\n"
     "    return eof != 0 && eof == playback_eof_mark(flush_done);\n"
     "}\n\n"
     "inline uint32_t playback_data_offset() {"),
])

edit("engine/src/generator.cpp", [
    ("    const bool eof = h->eof.load(std::memory_order_acquire) != 0;\n"
     "    const uint64_t request = h->flush_request.load(std::memory_order_acquire);\n",
     "    // The end of file counts only if it was written after the last flush this source has done, the flush whose frames\n"
     "    // the ring holds: one written before a seek would otherwise end the playback as soon as the seek's flush has\n"
     "    // emptied the ring (playback.h, playback_eof_mark; race_audit.md, RACE-1).\n"
     "    const bool eof = playback_eof_holds(h->eof.load(std::memory_order_acquire), s->play_flush_seen);\n"
     "    const uint64_t request = h->flush_request.load(std::memory_order_acquire);\n"),
])

edit("gateway/src/stream_play.cpp", [
    ("                p->h->eof.store(1, std::memory_order_release);\n",
     "                // tagged with the flush these frames follow (playback.h; race_audit.md, RACE-1); this thread alone\n"
     "                // raises flush_request\n"
     "                p->h->eof.store(playback_eof_mark(p->h->flush_request.load(std::memory_order_relaxed)),\n"
     "                                std::memory_order_release);\n"),
    ("            p->error = \"the engine did not empty the ring for the seek; is the output running?\";\n"
     "            p->seeking = false;\n"
     "            return;\n",
     "            p->error = \"the engine did not empty the ring for the seek; is the output running?\";\n"
     "            p->seeking = false;\n"
     "            // nothing more is written after the end of file: should the engine empty the ring later, the playback\n"
     "            // ends then, as the end of file of the flush asked for\n"
     "            if (p->eof_set) p->h->eof.store(playback_eof_mark(req), std::memory_order_release);\n"
     "            return;\n"),
    ("    if (p->eof_set) p->h->eof.store(0, std::memory_order_release);\n",
     "    // the old end of file carries the old flush and no longer counts; cleared all the same until the new one is set\n"
     "    if (p->eof_set) p->h->eof.store(0, std::memory_order_release);\n"),
])

RACE1_CHECK = r'''    // A seek while the file's end is in the ring (race_audit.md, RACE-1): the end of file was written before the seek,
    // and the client clears it only once it sees the flush done, which can be several blocks later (it polls every
    // 2 ms, about 15.6 ms on Windows). The playback must not end in between; the new position's frames then play, and
    // the end of file written after the seek's flush ends it.
    {
        Generator staging, g;
        gen_init(&staging, 1, fs);
        gen_init(&g, 1, fs);
        GenCommandQueue* q = new GenCommandQueue;
        gen_commands_init(q, R);
        StreamRig rig;
        stream_rig(&rig, 1u << 13, 1, fs);
        rig.src.assign(2000, 0.5f);  // a short file: all of it in the ring
        stream_feed(&rig);
        rig.view.hdr->eof.store(playback_eof_mark(0));
        const char* why = "";
        check("RACE-1: a short file's stream starts (1 = yes)", stream_start(q, &staging, &rig, 1, 1.0, -1.0, &why), 1,
              0);
        uint64_t n = 0;
        std::vector<float> y;
        stream_blocks(q, &g, &n, 2, &y);  // 960 of its 2000 frames
        check("RACE-1: state: playing", rig.view.hdr->state.load(), PLAY_PLAYING, 0);
        rig.view.hdr->flush_request.store(1);  // the seek; eof stays as it was until the client sees the flush done
        stream_blocks(q, &g, &n, 6, &y);       // the ramp out and the flush, then 5 blocks
        check("RACE-1: the flush is done", static_cast<double>(rig.view.hdr->flush_done.load()), 1, 0);
        check("RACE-1: the ring is empty after it",
              static_cast<double>(rig.view.ring.counts->write_count.load() - rig.view.ring.counts->read_count.load()),
              0, 0);
        check("RACE-1: 5 blocks with the old end of file still set: waiting for frames (starved), not ended",
              rig.view.hdr->state.load(), PLAY_STARVED, 0);
        check("RACE-1: the source still plays (1 = yes)", (q->slot_playing.load() & 1u) != 0, 1, 0);
        rig.view.hdr->eof.store(0);  // the client: the old end of file cleared, the new position's frames, the new end
        std::vector<float> fresh(2000, -0.25f);
        ring_write(&rig.view.ring, fresh.data(), fresh.size());
        rig.view.hdr->eof.store(playback_eof_mark(1));
        std::vector<float> after;
        stream_blocks(q, &g, &n, 10, &after);
        check("RACE-1: the new position's frames play after their ramp in (value at the 3rd block)", after[2 * R],
              -0.25, 0.0);
        check("RACE-1: the end of file written after the seek's flush ends it", rig.view.hdr->state.load(), PLAY_ENDED,
              0);
        check("RACE-1: its slot no longer plays (1 = yes)", (q->slot_playing.load() & 1u) == 0, 1, 0);
        check("RACE-1: its view has no user left", rig.view.users.load(), 0, 0);
        check("RACE-1: no underrun and no frame played as a gap",
              static_cast<double>(rig.view.hdr->underruns.load() + rig.view.hdr->starved_frames.load()), 0, 0);
        gen_commands_free(q);
        delete q;
        gen_free(&g);
        gen_free(&staging);
        block_free(&rig.mem);
    }
'''

edit("engine/diagnostics/command_checks.cpp", [
    ("        rig.view.hdr->eof.store(1);\n        std::vector<float> end;\n",
     "        rig.view.hdr->eof.store(playback_eof_mark(1));  // written after the flush above\n"
     "        std::vector<float> end;\n"),
    ("        stream_feed(&rig);\n        rig.view.hdr->eof.store(1);\n        playback_set_mask(rig.view.hdr, 0, 0b010);\n",
     "        stream_feed(&rig);\n        rig.view.hdr->eof.store(playback_eof_mark(0));\n"
     "        playback_set_mask(rig.view.hdr, 0, 0b010);\n"),
    ("    // two channels, each on the outputs its header entry gives (outputs 2 and 3), then channel 1 moved to output 1 while\n",
     RACE1_CHECK +
     "    // two channels, each on the outputs its header entry gives (outputs 2 and 3), then channel 1 moved to output 1 while\n"),
])

GW_CHECK = r'''    {  // a seek while the file's end is in the ring (race_audit.md, RACE-1): the end of file is written again with the
       // seek's flush number, and the frames after the seek play to the file's end
        StreamRequest req;
        req.out_rate = fs;
        req.channels = {{text(dir / "b.wav"), "b.wav", 0, 1.0, 1u}};
        std::string name, err;
        int64_t id = 0;
        StreamPlayerPtr p = sp_prepare(req, &name, &id, &err);
        check("a 2 s file, all of it in the ring: prepared (1 = yes)", p ? 1 : 0, 1, 0);
        if (!p) return;
        FakeRender fr;
        fr.open(name);
        sp_run(p.get());
        for (int i = 0; i < 500 && fr.h->eof.load() == 0; ++i) std::this_thread::sleep_for(std::chrono::milliseconds(2));
        check("  the end of file before any seek (playback_eof_mark(0))", fr.h->eof.load(), 1, 0);
        std::string serr;
        check("  a seek to 1 s is taken (1 = yes)", sp_seek(p.get(), 1.0, &serr) ? 1 : 0, 1, 0);
        for (int i = 0; i < 500 && !fr.flush_if_asked(); ++i) std::this_thread::sleep_for(std::chrono::milliseconds(2));
        for (int i = 0; i < 500 && fr.h->eof.load() != playback_eof_mark(1); ++i)
            std::this_thread::sleep_for(std::chrono::milliseconds(2));
        check("  after the seek the end of file carries the seek's flush (playback_eof_mark(1))", fr.h->eof.load(), 2, 0);
        std::vector<float> z;
        fr.drain(&z);
        check("  the frames after the seek: the file from 1 s to its end", static_cast<double>(z.size()), fs, 0);
        double wz = 0.0;
        for (size_t k = 0; k < z.size() && fs + k < b.size(); ++k) wz = std::max(wz, std::fabs(double{z[k]} - b[fs + k]));
        check("  ... frame for frame (largest difference)", wz, 0.0, 0.0);
    }
'''

edit("gateway/checks/arb_stream_check.cpp", [
    ("                if (h->eof.load() && ring.counts->read_count.load() == ring.counts->write_count.load()) break;\n",
     "                if (playback_eof_holds(h->eof.load(), h->flush_done.load()) &&\n"
     "                    ring.counts->read_count.load() == ring.counts->write_count.load())\n"
     "                    break;\n"),
    ("    {  // refusals\n        StreamRequest req;\n        req.out_rate = 44100;\n",
     GW_CHECK + "    {  // refusals\n        StreamRequest req;\n        req.out_rate = 44100;\n"),
])

edit("notes/framework/interfaces.md", [
    ('(`PlaybackHeader`: magic `"SCMPLY01"`, version 1, `channels` 1 to',
     '(`PlaybackHeader`: magic `"SCMPLY01"`, version 2, `channels` 1 to'),
    ("play, raises `flush_request` for a seek and writes again only once `flush_done` equals it, and sets `eof` once every\n"
     "frame has been written. The render thread fades a pause, a flush and a ring that runs low (fewer than a block and a ramp\n"
     "of frames while `eof` is 0) with a raised cosine of the ramp's length (10 ms when the ramp is 0), resumes when the ring\n"
     "holds a block, a ramp and 50 ms more, fades a changed gain or routing over one block, and ends the source once `eof` is\n"
     "set and the ring is empty. A one-channel ring passes through the slot's streaming filter (Section 25); a ring of more\n"
     "channels plays unfiltered.\n",
     "play, raises `flush_request` for a seek and writes again only once `flush_done` equals it, and sets `eof` once every\n"
     "frame has been written, to 1 plus the low 32 bits of `flush_request` (`playback_eof_mark`; 1 when there was no seek).\n"
     "The render thread fades a pause, a flush and a ring that runs low (fewer than a block and a ramp of frames while no end\n"
     "of file holds) with a raised cosine of the ramp's length (10 ms when the ramp is 0), resumes when the ring holds a\n"
     "block, a ramp and 50 ms more, fades a changed gain or routing over one block, and ends the source once the ring is\n"
     "empty and `eof` holds, that is, equals 1 plus the number of the last flush the render thread has done\n"
     "(`playback_eof_holds`). An end of file written before a seek therefore no longer counts once the seek's flush is done,\n"
     "even before the client clears it (race_audit.md, RACE-1; header version 2). A one-channel ring passes through the\n"
     "slot's streaming filter (Section 25); a ring of more channels plays unfiltered.\n"),
])

edit("notes/framework/framework_plan.md", [
    ('| `magic`, `version` | gateway, once | `"SCMPLY01"`, 1 |',
     '| `magic`, `version` | gateway, once | `"SCMPLY01"`, 2 |'),
    ("| `eof` | gateway | 1 once every frame of every file has been written (no loop) |",
     "| `eof` | gateway | 0 while frames may follow; once every frame of every file has been written (no loop), 1 plus the "
     "low 32 bits of `flush_request` (1 when there was no seek), so that an end of file written before a seek no longer "
     "counts after its flush (race_audit.md, RACE-1) |"),
    ("Eq. (181) lets it. Once `eof` is set and the ring is empty, the source sets its own stop index and the generator\n"
     "removes it, so the row reports \"ended\". A ring of one channel passes through the slot's streaming filter\n"
     "(Section 31); a ring of more channels plays unfiltered.\n",
     "Eq. (181) lets it. Once the ring is empty and `eof` holds for the last flush the source has done (the gateway writes 1\n"
     "plus that flush's number, so an end of file written before a seek no longer counts after it; race_audit.md, RACE-1),\n"
     "the source sets its own stop index and the generator removes it, so the row reports \"ended\". A ring of one channel\n"
     "passes through the slot's streaming filter (Section 31); a ring of more channels plays unfiltered.\n"),
])
