"""The generator filter's streaming FIR over blocks (plan Section 71): a linear history buffer, gf_stream_run_block and
gf_stream_block; the per-frame functions through the block form. Run once from the repository's root."""
from pathlib import Path


def edit(rel, pairs):
    p = Path(rel)
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        assert s.count(a) == 1, (rel, s.count(a), a[:70])
        s = s.replace(a, b)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)


edit("engine/src/gen_filter.h", [
    ("""constexpr uint32_t kGfMaxStreamTaps = 1023;  // the streaming kinds (plan, Eq. 92)""",
     """constexpr uint32_t kGfMaxStreamTaps = 1023;  // the streaming kinds (plan, Eq. 92)
// The streaming filter works on blocks of at most this many frames (gf_stream_block; the render loop's own pieces).
constexpr uint32_t kGfBlock = 256;
// Frames of room after a stream's FIR history: the newest taps - 1 inputs move to the buffer's start only when a block
// would pass its end, once in at least this many frames.
constexpr uint32_t kGfHistoryRoom = 8192;"""),
    ("""struct GfStream {
    uint32_t sections;
    uint32_t parallel;
    uint32_t taps;
    uint32_t pos;   // the FIR history's position
    double* sos;    // sections x 5
    double* state;  // sections x 2, transposed direct form II
    double* fir;    // taps
    double* hist;   // 2 x taps: each value twice, so that the newest `taps` values are contiguous from pos
};""",
     """struct GfStream {
    uint32_t sections;
    uint32_t parallel;
    uint32_t taps;
    uint32_t wpos;  // where the FIR's next input goes in `lin`; the taps - 1 inputs before it are its history
    double* sos;    // sections x 5
    double* state;  // sections x 2, transposed direct form II
    double* fir;    // taps
    double* lin;    // taps - 1 + kGfHistoryRoom inputs of the FIR, oldest first (plan Section 71)
};"""),
    ("""// A streaming source's value x at index n through its filter (and the cross-fade, and the fade after its end).
double gf_stream_value(GfSource* f, const Source* s, uint64_t n, double x);
// Run a stream on one value (also for checks).
double gf_stream_run(GfStream* s, double x);""",
     """// A streaming source's values x[i] at indices n0 + i, i < count, through its filter (and the cross-fade, and the fade
// after its end), into y[i] (not x): the same as gf_stream_value frame by frame, the FIR over the whole block at once.
void gf_stream_block(GfSource* f, const Source* s, uint64_t n0, uint32_t count, const double* x, double* y);
// The same for one frame.
double gf_stream_value(GfSource* f, const Source* s, uint64_t n, double x);
// Run a stream on one value, or on n values x into y (not x); the same values either way (also for checks).
double gf_stream_run(GfStream* s, double x);
void gf_stream_run_block(GfStream* s, const double* x, double* y, uint32_t n);"""),
])

edit("engine/src/gen_filter.cpp", [
    ("""double gf_stream_run(GfStream* s, double x) {
    const uint32_t nc = s->sections - s->parallel;
    for (uint32_t j = 0; j < nc; ++j) x = run_section(s->sos + 5 * j, s->state + 2 * j, x);
    if (s->parallel > 0) {  // every parallel section takes the cascade's output; their outputs add
        double sum = 0.0;
        for (uint32_t j = nc; j < s->sections; ++j) sum += run_section(s->sos + 5 * j, s->state + 2 * j, x);
        x = sum;
    }
    const uint32_t L = s->taps;
    if (L > 0) {
        s->pos = s->pos == 0 ? L - 1 : s->pos - 1;
        s->hist[s->pos] = x;
        s->hist[s->pos + L] = x;
        const double* h = s->hist + s->pos;  // h[m] = x[n - m]
        x = vk_dot(s->fir, h, L);  // with the processor's vector instructions (plan Section 64)
    }
    return x;
}""",
     """static inline double run_sections(GfStream* s, double x) {
    const uint32_t nc = s->sections - s->parallel;
    for (uint32_t j = 0; j < nc; ++j) x = run_section(s->sos + 5 * j, s->state + 2 * j, x);
    if (s->parallel > 0) {  // every parallel section takes the cascade's output; their outputs add
        double sum = 0.0;
        for (uint32_t j = nc; j < s->sections; ++j) sum += run_section(s->sos + 5 * j, s->state + 2 * j, x);
        x = sum;
    }
    return x;
}

// Room for m more FIR inputs (m <= kGfHistoryRoom): when they would pass the buffer's end, the newest taps - 1 inputs
// move to its start.
static inline void history_room(GfStream* s, uint32_t m) {
    const uint32_t keep = s->taps - 1;
    if (s->wpos + m <= keep + kGfHistoryRoom) return;
    std::memmove(s->lin, s->lin + (s->wpos - keep), static_cast<size_t>(keep) * sizeof(double));
    s->wpos = keep;
}

// The sections frame by frame, then the FIR over the block at once with the processor's vector instructions (plan
// Section 71): every output adds its terms in tap order, so one frame at a time gives the same values.
void gf_stream_run_block(GfStream* s, const double* x, double* y, uint32_t n) {
    const uint32_t L = s->taps;
    for (uint32_t done = 0; done < n;) {
        uint32_t m = n - done;
        if (L > 0) {
            if (m > kGfHistoryRoom) m = kGfHistoryRoom;
            history_room(s, m);
            double* in = s->lin + s->wpos;
            for (uint32_t i = 0; i < m; ++i) in[i] = run_sections(s, x[done + i]);
            vk_fir_block(s->fir, L, in, y + done, m);
            s->wpos += m;
        } else {
            for (uint32_t i = 0; i < m; ++i) y[done + i] = run_sections(s, x[done + i]);
        }
        done += m;
    }
}

double gf_stream_run(GfStream* s, double x) {
    double y;
    gf_stream_run_block(s, &x, &y, 1);
    return y;
}"""),
    ("""double gf_stream_value(GfSource* f, const Source* s, uint64_t n, double x) {
    double y = f->stream != nullptr ? gf_stream_run(f->stream, x) : x;
    if (f->fade_frames != 0) {
        const uint64_t u = n - f->fade_start;
        if (u < f->fade_frames) {  // the old filter (or the unfiltered value) side by side with the new one
            const double y0 = f->fading != nullptr ? gf_stream_run(f->fading, x) : x;
            const double w = 0.5 - 0.5 * std::cos(kPi * static_cast<double>(u) / f->fade_frames);
            y = y0 + w * (y - y0);
        } else {
            f->fade_frames = 0;  // the old filter goes back to the command thread at the next block
        }
    }
    const uint64_t end = input_end(s);
    if (n >= end) {
        if (f->cut) return 0.0;
        uint64_t d, r;
        tail_parts(f, &d, &r);
        const uint64_t after = n - end;
        if (after >= d) {
            if (after - d >= r) return 0.0;
            y *= 0.5 + 0.5 * std::cos(kPi * static_cast<double>(after - d) / static_cast<double>(r));
        }
    }
    return y;
}""",
     """// Frame by frame as it was (plan Section 31), the filters over the block at once (plan Section 71): the new filter on
// every frame; the old one (or the unfiltered value) on the frames inside the cross-fade, which ends at the first frame
// past it; and after the source's end the free response, exact for d frames, then faded over r. A frame inside the
// cross-fade counts the old filter's taps in d, as frame by frame it did; a frame after the cross-fade does not.
void gf_stream_block(GfSource* f, const Source* s, uint64_t n0, uint32_t count, const double* x, double* y) {
    double y0[kGfBlock];
    for (uint32_t done = 0; done < count;) {
        const uint32_t m = count - done < kGfBlock ? count - done : kGfBlock;
        const uint64_t n = n0 + done;
        const double* xb = x + done;
        double* yb = y + done;
        if (f->stream != nullptr)
            gf_stream_run_block(f->stream, xb, yb, m);
        else
            std::memcpy(yb, xb, static_cast<size_t>(m) * sizeof(double));
        const bool fading = f->fade_frames != 0;
        uint64_t d_in = 0, r_in = 0;  // the tail's lengths for the frames inside the cross-fade
        uint32_t inside = 0;          // frames of this block inside the cross-fade
        if (fading) {
            tail_parts(f, &d_in, &r_in);
            const uint64_t u0 = n - f->fade_start;
            if (u0 < f->fade_frames) inside = static_cast<uint32_t>(std::min<uint64_t>(m, f->fade_frames - u0));
            if (inside > 0) {
                if (f->fading != nullptr)
                    gf_stream_run_block(f->fading, xb, y0, inside);
                else
                    std::memcpy(y0, xb, static_cast<size_t>(inside) * sizeof(double));
                for (uint32_t i = 0; i < inside; ++i) {
                    const double w = 0.5 - 0.5 * std::cos(kPi * static_cast<double>(u0 + i) / f->fade_frames);
                    yb[i] = y0[i] + w * (yb[i] - y0[i]);
                }
            }
            if (inside < m) f->fade_frames = 0;  // the old filter goes back to the command thread at the next block
        }
        const uint64_t end = input_end(s);
        if (n + m > end) {
            uint64_t d_out, r_out;
            tail_parts(f, &d_out, &r_out);
            for (uint32_t i = 0; i < m; ++i) {
                if (n + i < end) continue;
                if (f->cut) {
                    yb[i] = 0.0;
                    continue;
                }
                const uint64_t d = i < inside ? d_in : d_out, r = i < inside ? r_in : r_out;
                const uint64_t after = n + i - end;
                if (after >= d) {
                    if (after - d >= r)
                        yb[i] = 0.0;
                    else
                        yb[i] *= 0.5 + 0.5 * std::cos(kPi * static_cast<double>(after - d) / static_cast<double>(r));
                }
            }
        }
        done += m;
    }
}

double gf_stream_value(GfSource* f, const Source* s, uint64_t n, double x) {
    double y;
    gf_stream_block(f, s, n, 1, &x, &y);
    return y;
}"""),
    ("""    const size_t bytes = sizeof(GfStream) + sizeof(double) * (7 * static_cast<size_t>(S) + 3 * static_cast<size_t>(L));""",
     """    const size_t history = L > 0 ? static_cast<size_t>(L) - 1 + kGfHistoryRoom : 0;
    const size_t bytes = sizeof(GfStream) + sizeof(double) * (7 * static_cast<size_t>(S) + L + history);"""),
    ("""    s->hist = s->fir + L;""",
     """    s->lin = s->fir + L;
    s->wpos = L > 0 ? L - 1 : 0;  // the history before the first input: zeros"""),
])
