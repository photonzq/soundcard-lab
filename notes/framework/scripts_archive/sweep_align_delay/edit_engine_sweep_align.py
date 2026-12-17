"""The engine's side of the sweeper sharing the FRA's delay (framework_plan.md, Section 89.7): code 97's iargs[2] bit 21
takes the delay kept (code 79) as Delta for the reference tone's phase, refused when none is kept for the streams open
now; code 77's iargs[0] = 2 reads the output index of the generator's last applied change. Run from the repository's
root."""
import pathlib


def edit(path, pairs):
    p = pathlib.Path(path)
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{path}: expected one {old[:70]!r}, found {n}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(path, len(pairs), "edits")


edit("engine/src/harmonics_command.h", [
    ('''    double delta;                 // the offset Delta of code 35 (frames): n_in = n_out + delta
};''', '''    double delta;                 // the offset Delta of code 35 (frames): n_in = n_out + delta
    // The FRA's delay kept for the streams open now (code 79; framework_plan.md, Section 89.7), the same n_in - n_out;
    // NaN when none is kept. A request with bit 21 of iargs[2] takes it in place of delta.
    double kept_delta = std::numeric_limits<double>::quiet_NaN();
};'''),
    ('''// the window (0 whole periods, 1 Hann) times 65536, the input (0 raw, 1 filtered) times 1048576.''',
     '''// the window (0 whole periods, 1 Hann) times 65536, the input (0 raw, 1 filtered) times 1048576, and bit 21 (2097152)
// to place the reference tone by the FRA's delay kept rather than by Delta (refused when none is kept).'''),
    ('''#include <cstdint>
''', '''#include <cstdint>
#include <limits>
'''),
])
edit("engine/src/harmonics_command.cpp", [
    ('''    // iargs[2]: the channel mask in bits 0 to 15, the window in bits 16 to 19, the input from bit 20 on.
    if (packed < 0) return refuse("unknown input");''',
     '''    // iargs[2]: the channel mask in bits 0 to 15, the window in bits 16 to 19, the input in bit 20, and in bit 21 the
    // FRA's delay kept in place of Delta (framework_plan.md, Section 89.7).
    if (packed < 0 || (packed >> 22) != 0) return refuse("unknown input");'''),
    ('''    const int64_t input = packed >> 20;''', '''    const int64_t input = (packed >> 20) & 1;
    const bool kept = ((packed >> 21) & 1) != 0;
    if (kept && tone >= 0 && !std::isfinite(s->kept_delta)) return refuse("no delay kept: align first");
    const double delta = kept ? s->kept_delta : s->delta;'''),
    ('''        ref = harmonics_tone_reference(g0, p0, st, s->delta, &change);''',
     '''        ref = harmonics_tone_reference(g0, p0, st, delta, &change);'''),
    ('''    info.delta = tone >= 0 ? s->delta : 0.0;''', '''    info.delta = tone >= 0 ? delta : 0.0;'''),
])
edit("engine/apps/engine_main.cpp", [
    ('''                const HarmonicsSources hs = {&sl.views, sl.has_filter ? &sl.fviews : nullptr, filter_any(),
                                             host.results, queue, rslot >= 0 ? fs_out : 0.0, delta};''',
     '''                HarmonicsSources hs = {&sl.views, sl.has_filter ? &sl.fviews : nullptr, filter_any(),
                                       host.results, queue, rslot >= 0 ? fs_out : 0.0, delta};
                // the FRA's delay kept for these streams, for a request that asks for it (bit 21; plan Section 89.7)
                if (rslot >= 0)
                    if (const FraAlignment* a = fra_alignment_now(fra, fra_keys())) hs.kept_delta = a->offset_frames;'''),
    ('''                if (!((kind == 0 && which >= 0 && which < kMaxTones) ||
                      (kind == 1 && which >= 0 && which < kMaxSourceSlots))) {''',
     '''                if (kind == 2) {  // the output index of the generator's last applied change (plan Section 89.7)
                    r->results[0] = static_cast<double>(queue->applied_index.load(std::memory_order_acquire));
                    reply(r, 0, "applied index");
                    break;
                }
                if (!((kind == 0 && which >= 0 && which < kMaxTones) ||
                      (kind == 1 && which >= 0 && which < kMaxSourceSlots))) {'''),
])
edit("engine/src/command_ring.h", [
    ('''    // A tone's or source's phase reference (interfaces.md, Section 8.10): iargs[0] 0 a tone, 1 a source slot;
    // iargs[1] its number. results: [0] the output index at which the phase holds, [1] and [2] the phase's high and
    // low 32 bits (2^64 = one cycle), [3] the phase step per frame (as a double).''',
     '''    // A tone's or source's phase reference (interfaces.md, Section 8.10): iargs[0] 0 a tone, 1 a source slot;
    // iargs[1] its number. results: [0] the output index at which the phase holds, [1] and [2] the phase's high and
    // low 32 bits (2^64 = one cycle), [3] the phase step per frame (as a double). iargs[0] 2: results[0] the output
    // index at which the generator last applied a change (any tone or source; framework_plan.md, Section 89.7).'''),
])
