"""The render loop hands the streaming filter whole blocks (plan Section 71): gen_render's sources and the stream
source collect their values for up to kGfBlock frames, filter them with gf_stream_block, and add them to the channels.
Also <algorithm> for gen_filter.cpp. Run once from the repository's root."""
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


edit("engine/src/gen_filter.cpp", [
    ("""#include <cmath>
#include <cstdlib>
#include <cstring>

#include "fft.h\"""",
     """#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <cstring>

#include "fft.h\""""),
])

edit("engine/src/generator.cpp", [
    # the stream source: values collected, filtered a block at a time, then added with their weights
    ("""    const bool filtered = C == 1 && (s->gf.stream != nullptr || s->gf.fade_frames != 0);
    uint64_t starved = 0, first_read = UINT64_MAX;
    for (uint32_t i = 0; i < frames; ++i) {
        const uint64_t n = first + i;
        if (n < s->start_index) continue;
        if (s->play_pos == 0 && !on) {  // silent: nothing read
            if (filtered) {  // the filter's own response still plays out
                const double v = gf_stream_value(&s->gf, s, n, 0.0);
                if (v != 0.0) add_to_channels(out + static_cast<size_t>(i) * ch, ch, both[0] | added[0], v);
            }
            continue;
        }""",
     """    const bool filtered = C == 1 && (s->gf.stream != nullptr || s->gf.fade_frames != 0);
    // With the streaming filter (one channel), the values wait in xb, with their frame's weight and whether it was silent,
    // for gf_stream_block over up to kGfBlock frames, and are then added (plan Section 71).
    double xb[kGfBlock], yb[kGfBlock], wb[kGfBlock];
    bool silent_b[kGfBlock];
    uint32_t nb = 0, ib = 0;
    auto flush = [&]() {
        gf_stream_block(&s->gf, s, first + ib, nb, xb, yb);
        for (uint32_t j = 0; j < nb; ++j) {
            const double v = yb[j];
            if (v == 0.0) continue;
            float* row = out + static_cast<size_t>(ib + j) * ch;
            if (silent_b[j]) {
                add_to_channels(row, ch, both[0] | added[0], v);
                continue;
            }
            const double w = wb[j];
            if (both[0]) add_to_channels(row, ch, both[0], v);
            if (gone[0]) add_to_channels(row, ch, gone[0], v * (1.0 - w));
            if (added[0]) add_to_channels(row, ch, added[0], v * w);
        }
        nb = 0;
    };
    auto push = [&](uint32_t i, double v, double w, bool silent) {
        if (nb == 0) ib = i;
        xb[nb] = v;
        wb[nb] = w;
        silent_b[nb] = silent;
        if (++nb == kGfBlock) flush();
    };
    uint64_t starved = 0, first_read = UINT64_MAX;
    for (uint32_t i = 0; i < frames; ++i) {
        const uint64_t n = first + i;
        if (n < s->start_index) continue;
        if (s->play_pos == 0 && !on) {  // silent: nothing read
            if (filtered) push(i, 0.0, 0.0, true);  // the filter's own response still plays out
            continue;
        }"""),
    ("""        for (uint32_t c = 0; c < C; ++c) {
            double v = f != nullptr ? a * (g0[c] + (g1[c] - g0[c]) * w) * f[c] : 0.0;
            if (filtered) v = gf_stream_value(&s->gf, s, n, v);
            if (v == 0.0) continue;
            if (both[c]) add_to_channels(row, ch, both[c], v);
            if (gone[c]) add_to_channels(row, ch, gone[c], v * (1.0 - w));
            if (added[c]) add_to_channels(row, ch, added[c], v * w);
        }
    }
    r->counts->read_count.store(rd, std::memory_order_release);""",
     """        for (uint32_t c = 0; c < C; ++c) {
            const double v = f != nullptr ? a * (g0[c] + (g1[c] - g0[c]) * w) * f[c] : 0.0;
            if (filtered) {  // C == 1
                push(i, v, w, false);
                continue;
            }
            if (v == 0.0) continue;
            if (both[c]) add_to_channels(row, ch, both[c], v);
            if (gone[c]) add_to_channels(row, ch, gone[c], v * (1.0 - w));
            if (added[c]) add_to_channels(row, ch, added[c], v * w);
        }
    }
    if (nb > 0) flush();
    r->counts->read_count.store(rd, std::memory_order_release);"""),
    # gen_render: the other sources
    ("""        if (s->kind == SRC_TONE || s->kind == SRC_WAVE || (s->kind == SRC_TABLE && s->table_play != TABLE_NATIVE))
            tone_fold(&s->tone, first);
        for (uint32_t i = 0; i < frames; ++i) {""",
     """        if (s->kind == SRC_TONE || s->kind == SRC_WAVE || (s->kind == SRC_TABLE && s->table_play != TABLE_NATIVE))
            tone_fold(&s->tone, first);
        // a kind without a period through its slot's streaming filter, its envelope included (gen_filter.h): its values
        // wait in xb for gf_stream_block over up to kGfBlock frames, then go to the channels (plan Section 71)
        const bool filtered = s->gf.stream != nullptr || s->gf.fade_frames != 0;
        double xb[kGfBlock], yb[kGfBlock];
        uint32_t nb = 0, ib = 0;
        auto flush = [&]() {
            gf_stream_block(&s->gf, s, first + ib, nb, xb, yb);
            for (uint32_t j = 0; j < nb; ++j)
                if (yb[j] != 0.0) add_to_channels(out + static_cast<size_t>(ib + j) * ch, ch, s->channel_mask, yb[j]);
            nb = 0;
        };
        for (uint32_t i = 0; i < frames; ++i) {"""),
    ("""            // a kind without a period through its slot's streaming filter, its envelope included (gen_filter.h)
            if (s->gf.stream != nullptr || s->gf.fade_frames != 0) v = gf_stream_value(&s->gf, s, n, v);
            if (v != 0.0) add_to_channels(out + static_cast<size_t>(i) * ch, ch, s->channel_mask, v);
        }
    }
}""",
     """            if (filtered) {
                if (nb == 0) ib = i;
                xb[nb] = v;
                if (++nb == kGfBlock) flush();
                continue;
            }
            if (v != 0.0) add_to_channels(out + static_cast<size_t>(i) * ch, ch, s->channel_mask, v);
        }
        if (nb > 0) flush();
    }
}"""),
])
