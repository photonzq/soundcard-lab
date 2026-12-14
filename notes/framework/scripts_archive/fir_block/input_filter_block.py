"""The input filter's FIR over blocks (plan Section 71): a linear history per channel, and write_range runs each
channel over pieces of up to kFilterBlock frames, the sections frame by frame and the FIR over the piece with
vk_fir_block. Run once from the repository's root."""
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


edit("engine/src/input_filter.h", [
    ("""constexpr uint32_t kFilterMaxChannels = 32;""",
     """constexpr uint32_t kFilterMaxChannels = 32;
// The capture thread filters each channel over pieces of at most this many frames (plan Section 71), and a channel's FIR
// history has this much room after it before the newest taps - 1 inputs move to its start.
constexpr uint32_t kFilterBlock = 256;
constexpr uint32_t kFilterHistoryRoom = 4096;"""),
    ("""    uint32_t pos;     // FIR history position
    double sos[kFilterMaxSections][5];
    double s[kFilterMaxSections][2];
    double taps[kFilterMaxTaps];
    double hist[2 * kFilterMaxTaps];  // each value twice, so that the newest n_taps are contiguous from pos
};""",
     """    uint32_t wpos;    // where the FIR's next input goes in lin; the n_taps - 1 inputs before it are its history
    double sos[kFilterMaxSections][5];
    double s[kFilterMaxSections][2];
    double taps[kFilterMaxTaps];
    double lin[kFilterMaxTaps - 1 + kFilterHistoryRoom];  // the FIR's inputs, oldest first (plan Section 71)
};"""),
])

edit("engine/src/input_filter.cpp", [
    ("""        s->needs_init = true;
        s->pos = 0;
    }""",
     """        s->needs_init = true;
        s->wpos = 0;
    }"""),
    ("""    for (uint32_t i = 0; i < 2 * s->n_taps; ++i) s->hist[i] = x;
    s->pos = 0;
    s->needs_init = false;""",
     """    const uint32_t keep = s->n_taps > 0 ? s->n_taps - 1 : 0;
    for (uint32_t i = 0; i < keep; ++i) s->lin[i] = x;
    s->wpos = keep;
    s->needs_init = false;"""),
])

p = Path("engine/src/input_filter.cpp")
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
a = s.index("static inline double run_channel(FilterChannelState* s, double x) {")
b = s.index("void filter_feed(InputFilter* f, const Ring* raw, const BlockRing* rb, uint64_t rec_from, uint64_t rec_to) {")
new = """static inline double run_sections(FilterChannelState* s, double x) {
    const uint32_t nc = s->n_sections - s->n_parallel;
    for (uint32_t k = 0; k < nc; ++k) x = run_section(s->sos[k], s->s[k], x);
    if (s->n_parallel > 0) {
        double sum = 0.0;
        for (uint32_t k = nc; k < s->n_sections; ++k) sum += run_section(s->sos[k], s->s[k], x);
        x = sum;
    }
    return x;
}

// One channel over m <= kFilterBlock frames: the sections frame by frame, then the FIR over the piece at once with the
// processor's vector instructions (plan Section 71). Every output adds its terms in tap order, so how the frames are
// cut into pieces does not change them.
static void run_channel_block(FilterChannelState* s, const double* x, double* y, uint32_t m) {
    const uint32_t n = s->n_taps;
    if (n == 0) {
        for (uint32_t i = 0; i < m; ++i) y[i] = run_sections(s, x[i]);
        return;
    }
    const uint32_t keep = n - 1;
    if (s->wpos + m > keep + kFilterHistoryRoom) {  // the newest n - 1 inputs to the buffer's start
        std::memmove(s->lin, s->lin + (s->wpos - keep), static_cast<size_t>(keep) * sizeof(double));
        s->wpos = keep;
    }
    double* in = s->lin + s->wpos;
    for (uint32_t i = 0; i < m; ++i) in[i] = run_sections(s, x[i]);
    vk_fir_block(s->taps, n, in, y, m);
    s->wpos += m;
}

static void write_range(InputFilter* f, const Ring* raw, uint64_t first, uint64_t n, bool zeros) {
    Ring* out = &f->out->ring;
    const uint32_t C = f->channels;
    uint64_t idx = first;
    const uint64_t end = first + n;
    double x[kFilterBlock], y[kFilterBlock];
    while (idx < end) {
        uint64_t piece = end - idx;
        if (piece > f->largest_write) piece = f->largest_write;
        const uint64_t stop = idx + piece;
        if (zeros) {
            for (uint64_t t = idx; t < stop; ++t) std::memset(ring_frame(out, t), 0, C * sizeof(sample_t));
        } else {
            for (uint64_t t0 = idx; t0 < stop; t0 += kFilterBlock) {
                const uint32_t m = static_cast<uint32_t>(stop - t0 < kFilterBlock ? stop - t0 : kFilterBlock);
                for (uint32_t c = 0; c < C; ++c) {
                    FilterChannelState* s = &f->ch[c];
                    if (!s->active) {
                        for (uint32_t i = 0; i < m; ++i) ring_frame(out, t0 + i)[c] = ring_frame(raw, t0 + i)[c];
                        continue;
                    }
                    for (uint32_t i = 0; i < m; ++i) x[i] = ring_frame(raw, t0 + i)[c];
                    if (s->needs_init) init_steady(s, x[0]);
                    run_channel_block(s, x, y, m);
                    for (uint32_t i = 0; i < m; ++i) ring_frame(out, t0 + i)[c] = static_cast<sample_t>(y[i]);
                }
            }
        }
        idx = stop;
        ring_publish(out, stop);
    }
    f->fed_frames.fetch_add(n, std::memory_order_relaxed);
}

"""
s = s[:a] + new + s[b:]
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("rewrote run_channel and write_range")
