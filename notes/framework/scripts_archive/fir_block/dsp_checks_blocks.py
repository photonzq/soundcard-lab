"""dsp_checks: the streaming filter over blocks (plan Section 71) against frame by frame, and gf_stream_block against
the per-frame formula of plan Section 31 written out as the reference. Run once from the repository's root."""
from pathlib import Path

p = Path("engine/diagnostics/dsp_checks.cpp")
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")

NEW = r'''
// The streaming filter over blocks (plan Section 71). A stream run a block at a time gives exactly the values it gives
// one frame at a time, however the frames are cut and across its history's move to the buffer's start (every output
// adds its terms in tap order); and gf_stream_block gives, frame for frame, what the per-frame formula of plan Section 31
// gives: the new filter, the cross-fade from the old one over its frames, and after the source's end the free response,
// exact for d frames and faded over r, d counting the old filter's taps on the frames inside the cross-fade. The
// formula is written out here again, on streams run one frame at a time, as the reference.
static void ref_tail(const GfSource& f, uint64_t* exact, uint64_t* fade) {
    uint64_t d = 0;
    bool iir = false;
    const GfStream* run[2] = {f.stream, f.fade_frames != 0 ? f.fading : nullptr};
    for (const GfStream* st : run) {
        if (st == nullptr) continue;
        if (st->taps > 0 && st->taps - 1u > d) d = st->taps - 1u;
        iir = iir || st->sections > 0;
    }
    *exact = d + (iir ? f.hold : 0);
    *fade = iir ? f.ramp : 0;
}

static double ref_stream_value(GfSource& f, uint64_t end, uint64_t n, double x) {
    double y = f.stream != nullptr ? gf_stream_run(f.stream, x) : x;
    if (f.fade_frames != 0) {
        const uint64_t u = n - f.fade_start;
        if (u < f.fade_frames) {
            const double y0 = f.fading != nullptr ? gf_stream_run(f.fading, x) : x;
            const double w = 0.5 - 0.5 * std::cos(kPiD * static_cast<double>(u) / f.fade_frames);
            y = y0 + w * (y - y0);
        } else {
            f.fade_frames = 0;
        }
    }
    if (n >= end) {
        if (f.cut) return 0.0;
        uint64_t d, r;
        ref_tail(f, &d, &r);
        const uint64_t after = n - end;
        if (after >= d) {
            if (after - d >= r) return 0.0;
            y *= 0.5 + 0.5 * std::cos(kPiD * static_cast<double>(after - d) / static_cast<double>(r));
        }
    }
    return y;
}

static void check_gen_filter_blocks() {
    std::printf("generator filter: the streaming filter over blocks against frame by frame (plan Section 71)\n");
    const std::vector<double> asym = gf_asym_fir();
    GenFilter* Fa = gf_new(kGfSos, 3, kGfPar, 2, asym.data(), 256);  // the new filter: sections, parallel group, FIR
    std::vector<double> long_fir(600);
    for (size_t m = 0; m < long_fir.size(); ++m) long_fir[m] = std::cos(0.37 * static_cast<double>(m)) / 600.0;
    GenFilter* Fb = gf_new(kGfSos, 2, nullptr, 0, long_fir.data(), 600);  // the old one, a longer FIR
    const uint32_t N = 30000;  // past the history's room (kGfHistoryRoom) more than once
    std::vector<double> x(N);
    uint64_t r = 7;
    for (uint32_t n = 0; n < N; ++n) {
        r = r * 6364136223846793005ULL + 1442695040888963407ULL;
        x[n] = static_cast<double>(r >> 11) / 9007199254740992.0 - 0.5;
    }
    const uint32_t cuts[] = {1, 7, 31, 32, 33, 255, 256, 257, 1000, 8192, 8193};
    {
        GfStream* one = gf_stream_new(Fa);
        GfStream* blk = gf_stream_new(Fa);
        std::vector<double> y1(N), y2(N);
        for (uint32_t n = 0; n < N; ++n) y1[n] = gf_stream_run(one, x[n]);
        for (uint32_t done = 0, c = 0; done < N; ++c) {
            const uint32_t m = std::min(cuts[c % 11], N - done);
            gf_stream_run_block(blk, x.data() + done, y2.data() + done, m);
            done += m;
        }
        uint32_t differ = 0;
        for (uint32_t n = 0; n < N; ++n) differ += y1[n] != y2[n];
        check("a stream run a block at a time (1 to 8193 frames) against one frame at a time: frames that differ",
              differ, 0, 0);
        std::free(one);
        std::free(blk);
    }
    // The cross-fade from the old filter over 4800 frames from frame 0, and the source's end after it (frame 20480)
    // or inside it (frame 2000, where the old filter's 599 taps count in the tail's exact part).
    for (const uint64_t end : {uint64_t(20480), uint64_t(2000)}) {
        GfSource fr{}, fb{};
        for (GfSource* f : {&fr, &fb}) {
            f->stream = gf_stream_new(Fa);
            f->fading = gf_stream_new(Fb);
            f->fade_start = 0;
            f->fade_frames = 4800;
            f->ramp = 4800;
        }
        Source src{};
        src.kind = SRC_NOISE;
        src.start_index = 0;
        src.stop_index = end;  // input_end: the stop index plus the ramp, 0 frames here
        src.ramp_frames = 0;
        std::vector<double> yr(N), yb(N);
        for (uint32_t n = 0; n < N; ++n) yr[n] = ref_stream_value(fr, end, n, x[n]);
        for (uint32_t done = 0, c = 0; done < N; ++c) {
            const uint32_t m = std::min(cuts[c % 11], N - done);
            gf_stream_block(&fb, &src, done, m, x.data() + done, yb.data() + done);
            done += m;
        }
        uint32_t differ = 0, zeros = 0;
        for (uint32_t n = 0; n < N; ++n) {
            differ += yr[n] != yb[n];
            zeros += yb[n] == 0.0;
        }
        char what[200];
        std::snprintf(what, sizeof(what), "gf_stream_block (cut into 1 to 8193 frames), end at frame %u, against the "
                      "per-frame formula: frames that differ", static_cast<unsigned>(end));
        check(what, differ, 0, 0);
        std::snprintf(what, sizeof(what), "  the same: the cross-fade over in both (fade_frames 0)");
        check(what, fr.fade_frames + fb.fade_frames, 0, 0);
        std::snprintf(what, sizeof(what), "  the same: frames silent after the tail (at least the last 1000, 1 = yes)");
        check(what, zeros >= 1000 && yb[N - 1] == 0.0, 1, 0);
        gf_source_free(&fr);
        gf_source_free(&fb);
    }
    std::free(Fa);
    std::free(Fb);
}
'''

a = "static void check_gen_filter_streaming() {"
assert s.count(a) == 1
s = s.replace(a, NEW.lstrip("\n") + "\n" + a)
a = "    check_gen_filter_streaming();\n"
assert s.count(a) == 1
s = s.replace(a, a + "    check_gen_filter_blocks();\n")
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("ok")
