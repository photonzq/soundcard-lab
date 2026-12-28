// Command 97, HARMONICS_MEASURE (harmonics_command.h).
#include "harmonics_command.h"

#include <cmath>
#include <cstring>
#include <new>
#include <vector>

#include "harmonics.h"
#include "nco.h"
#include "results_layout.h"

namespace {

// Whether the block records of [first, end) show a break: zeros written for a gap or a silent packet, or a
// discontinuity, a new session or a change of the input filter after the range's first frame. Records that were
// overwritten before they could be read count as a break, since nothing then says there was none.
bool range_has_break(const StreamViews* v, uint64_t first, uint64_t end) {
    std::vector<BlockRecord> recs;
    try {
        recs.resize(static_cast<size_t>(v->blocks.capacity));
    } catch (const std::bad_alloc&) {
        return true;
    }
    bool complete = false;
    const uint64_t n = blocks_copy_since(&v->blocks, first, recs.data(), recs.size(), &complete);
    if (!complete) return true;
    for (uint64_t j = 0; j < n; ++j) {
        const BlockRecord& b = recs[j];
        if ((b.flags & kBreakFlags) == 0 || b.first_index >= end || b.first_index + b.frames <= first) continue;
        const bool zeros = (b.flags & (BLK_GAP | BLK_SILENT)) != 0;
        if (zeros || b.first_index > first) return true;
    }
    return false;
}

}  // namespace

int32_t harmonics_command(const HarmonicsSources* s, CommandRecord* r, uint64_t* requests, const char** why) {
    *why = "";
    if (s->raw == nullptr || s->results == nullptr) {
        *why = "no input stream";
        return 1;
    }
    const ResultsHeader* h = static_cast<const ResultsHeader*>(s->results);
    if (h->slot_count <= kHarmonicsSlot || h->slots[kHarmonicsSlot].kind != RES_HARMONICS) {
        *why = "no harmonics slot";
        return 1;
    }
    const uint32_t C = s->raw->ring.channels;
    const double fs = static_cast<double>(s->raw->hdr->sample_rate);
    const double f = r->args[0];
    const int64_t first_arg = r->iargs[0], n_arg = r->iargs[1], packed = r->iargs[2], tone = r->iargs[3];
    auto refuse = [&](const char* text) {
        *why = text;
        return 3;
    };

    // iargs[2]: the channel mask in bits 0 to 15, the window in bits 16 to 19, the input in bit 20, and in bit 21 the
    // FRA's delay kept in place of Delta (framework_plan.md, Section 89.7).
    // The layout is interfaces.md, Section 26.2's: 0xFFFF keeps the 16 mask bits (inputs 0 to 15), 0xF the 4 window
    // bits; any bit at 22 or above, or a negative value, is a field this engine does not know and is refused.
    if (packed < 0 || (packed >> 22) != 0) return refuse("unknown input");
    const uint32_t mask = static_cast<uint32_t>(packed & 0xFFFF);
    const uint32_t window = static_cast<uint32_t>((packed >> 16) & 0xF);
    const int64_t input = (packed >> 20) & 1;
    const bool kept = ((packed >> 21) & 1) != 0;
    if (kept && tone >= 0 && !std::isfinite(s->kept_delta)) return refuse("no delay kept: align first");
    const double delta = kept ? s->kept_delta : s->delta;
    if (mask == 0) return refuse("empty channel mask");
    if (C < 16 && (mask >> C) != 0) return refuse("channel not in the input");
    if (window > HARM_HANN) return refuse("unknown window");
    if (input > 1) return refuse("unknown input");
    if (input == 1 && s->filtered == nullptr) return refuse("no filtered input stream");
    const double k_arg = r->args[1];
    if (!(k_arg >= 0.0 && k_arg <= kHarmonicsMax) || std::floor(k_arg) != k_arg)
        return refuse("harmonics: 1 to 10, 0 for 10");
    const uint32_t K = k_arg == 0.0 ? kHarmonicsMax : static_cast<uint32_t>(k_arg);
    if (tone < -1 || tone > 3) return refuse("reference tone: 0 to 3 or -1");
    if (!(f > 0.0 && f < kHarmonicsLimit * fs)) return refuse("f not in (0, 0.49 fs)");
    if (n_arg < 1 || first_arg < 0) return refuse(n_arg < 1 ? "fewer than two periods" : "frames not in the ring");
    const uint64_t first = static_cast<uint64_t>(first_arg), n = static_cast<uint64_t>(n_arg);

    // The reference: a generator tone's 64-bit phase at output index n_in - Delta, demodulated at the tone's own step
    // so that theta_k is exact against k times its phase; or none, phase 0 at the range's first frame at f.
    DemodRef ref;
    if (tone >= 0) {
        uint64_t g0 = 0, p0 = 0, st = 0;
        if (s->queue == nullptr || !(s->fs_out > 0.0) ||
            !gen_commands_tone_reference(s->queue, static_cast<uint32_t>(tone), &g0, &p0, &st) || st == 0)
            return refuse("reference tone does not play");
        // The tone's step counts output frames; read on the input's frames it is the same frequency only at the same rate.
        // Sample rates are whole numbers of hertz, so two rates more than 0.5 Hz apart are different rates.
        if (std::fabs(s->fs_out - fs) > 0.5) return refuse("output and input rates differ");
        // The tone's frequency from its 64-bit step: f = step fs / 2^64, the step being the phase advance per frame
        // in units of 2^-64 turn. The tolerance 1e-6 f (interfaces.md, Section 26.2: "more than 10^-6 f apart") is a
        // design choice: it only has to absorb the difference between the f the request carries and the frequency
        // the step represents, whose own resolution is fs / 2^64 = 2.6e-15 Hz at 48 kHz.
        const double f_tone = static_cast<double>(st) / kTwoTo64 * fs;
        if (std::fabs(f_tone - f) > 1e-6 * f) return refuse("f is not the tone's frequency");
        uint64_t change = 0;
        ref = harmonics_tone_reference(g0, p0, st, delta, &change);
        // The tone's reference holds from its latest change on; before it the tone had another frequency or level.
        // The indices are unsigned 64-bit counters, so "first < change" is tested as the sign of their difference
        // read as a signed number, which stays right across a wrap of the counters.
        if (static_cast<int64_t>(first - change) < 0) return refuse("tone changed in or after range");
    } else {
        // No tone: the step round(2^64 f / fs) (nco_step; interfaces.md, Section 26.2) and phase 0 at the first frame.
        ref = {first, 0, nco_step(f, fs), 0.0};
    }
    uint32_t harmonics = 0;
    uint64_t used = 0, periods = 0;
    if (const char* reason = harmonics_plan(ref.step, n, K, static_cast<HarmonicsWindow>(window), &harmonics, &used,
                                            &periods))
        return refuse(reason);

    // The range must be written already and still be held by the ring.
    const StreamViews* v = input == 1 ? s->filtered : s->raw;
    const uint64_t largest = v->hdr->largest_write_frames;
    const uint64_t written = v->ring.counts->write_count.load(std::memory_order_acquire);
    if (n > v->ring.capacity - largest || first + n > written || first < ring_oldest_intact(&v->ring, written, largest))
        return refuse("frames not in the ring");
    std::vector<float> buf;
    try {
        buf.resize(static_cast<size_t>(n * C));
    } catch (const std::bad_alloc&) {
        return refuse("out of memory");
    }
    const LossyCopy copy = ring_copy_lossy(&v->ring, first, n, largest, buf.data());
    if (copy.first_index != first || copy.frames != n) return refuse("frames not in the ring");
    const bool broken = range_has_break(v, first, first + used);

    HarmonicsResult res[16];
    if (const char* reason = harmonics_measure(buf.data(), C, mask, first, n, &ref, K,
                                               static_cast<HarmonicsWindow>(window), res))
        return refuse(reason);

    // Publish: one row per input channel, zeros outside the mask.
    const uint64_t number = ++*requests;
    const uint32_t rows = C < h->slots[kHarmonicsSlot].max_channels ? C : h->slots[kHarmonicsSlot].max_channels;
    ResultBuffer* b = results_begin(s->results, kHarmonicsSlot);
    double* vals = reinterpret_cast<double*>(results_values(b));
    std::memset(vals, 0, sizeof(double) * rows * kHarmonicsColumns);
    const double f_used = static_cast<double>(ref.step) / kTwoTo64 * fs;
    // 32 stands for "no channel yet": the mask has at most 32 bits, so no channel index reaches it.
    uint32_t lowest = 32;
    for (uint32_t c = 0; c < rows && c < 16; ++c) {
        if (!(mask >> c & 1u)) continue;
        if (lowest == 32) lowest = c;
        double* row = vals + static_cast<size_t>(c) * kHarmonicsColumns;
        row[HC_VALID] = 1.0;
        row[HC_FREQ] = f_used;
        row[HC_FRAMES] = static_cast<double>(res[c].frames);
        row[HC_PERIODS] = static_cast<double>(res[c].periods);
        row[HC_THD] = res[c].thd;
        for (uint32_t k = 1; k <= res[c].harmonics; ++k) {
            row[HC_HARMONIC + 2 * (k - 1)] = res[c].amplitude[k - 1];
            row[HC_HARMONIC + 2 * (k - 1) + 1] = res[c].phase[k - 1];
        }
    }
    b->kind = RES_HARMONICS;
    b->channels = rows;
    b->points = kHarmonicsColumns;
    b->flags = (broken ? static_cast<uint32_t>(RESF_BREAK) : 0u) |
               (input == 1 && s->filter_set ? static_cast<uint32_t>(RESF_FILTERED) : 0u);
    b->first_index = first;
    b->end_index = first + used;
    b->sample_rate = fs;
    b->x0 = 0.0;
    b->dx = 0.0;
    HarmonicsResultInfo info = {};
    info.request = number;
    info.first_index = first;
    info.frames = n;
    info.window = window;
    info.input = static_cast<uint32_t>(input);
    info.reference = static_cast<int32_t>(tone);
    info.mask = mask;
    info.harmonics = K;
    info.frequency = f;
    info.delta = tone >= 0 ? delta : 0.0;
    // Byte 152 of the buffer header is where HarmonicsResultInfo sits (results_layout.h: "HarmonicsResultInfo sits
    // at byte 152 of its buffer header", and static_assert(offsetof(ResultBuffer, pad) == 152)); the info is 64
    // bytes (static_assert(sizeof(HarmonicsResultInfo) == 64)).
    std::memcpy(reinterpret_cast<uint8_t*>(b) + 152, &info, sizeof(info));
    results_publish(s->results, kHarmonicsSlot, b);

    r->results[0] = static_cast<double>(number);
    r->results[1] = static_cast<double>(used);
    r->results[2] = lowest < 32 ? res[lowest].amplitude[0] : 0.0;
    r->results[3] = lowest < 32 ? res[lowest].thd : 0.0;
    return 0;
}
