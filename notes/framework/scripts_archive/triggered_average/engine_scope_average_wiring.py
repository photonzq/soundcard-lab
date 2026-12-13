"""The scope's triggered average in the engine's results layout, live processor and host (framework_plan.md,
Section 52; interfaces.md, Section 31).

- results_layout.h: layout version 5 with a tenth slot, `scope_average` (kind RES_SCOPE_AVG, 10), which holds the
  average at full rate for the gateway's measurements; ScopeResultInfo at byte 152 of the scope's and that slot's
  results; flag RESF_AVERAGED (bit 9) on a scope result that holds the average.
- live.h: the average's state in Live, live_savg_init, live_scope_average, live_scope_average_hold and _restart, and
  the slot in live_slot_requests (its points the longest trace, given by the host).
- engine_host.cpp: the slot sized for the longest trace, one second of the input.

Each edit replaces text that must occur exactly once, unless its new text is there already: a second run changes
nothing. The files keep their line ends.

Usage: python engine_scope_average_wiring.py <repository root>
"""
import sys
from pathlib import Path

EDITS = {
    "engine/src/results_layout.h": [
        ("// Version 4 gave the FRA slot an eleventh row (the SNR) and the impulse slot a second channel (the noise impulse), plan\n"
         "// Section 45.\n"
         "constexpr uint32_t kResultsLayoutVersion = 4;\n"
         "constexpr uint32_t kMaxResultSlots = 9;\n",
         "// Version 4 gave the FRA slot an eleventh row (the SNR) and the impulse slot a second channel (the noise impulse), plan\n"
         "// Section 45. Version 5 added slot 9 (the scope's triggered average at full rate) after the others, plan Section 52.\n"
         "constexpr uint32_t kResultsLayoutVersion = 5;\n"
         "constexpr uint32_t kMaxResultSlots = 10;\n"),
        ("                             RES_IMPULSE = 5, RES_METERS = 6, RES_FILTER = 7, RES_PERSIST = 8, RES_HARMONICS = 9 };\n",
         "                             RES_IMPULSE = 5, RES_METERS = 6, RES_FILTER = 7, RES_PERSIST = 8, RES_HARMONICS = 9,\n"
         "                             RES_SCOPE_AVG = 10 };\n"),
        ("constexpr uint32_t kHarmonicsSlot = 8;\n",
         "constexpr uint32_t kHarmonicsSlot = 8;\n"
         "// RES_SCOPE_AVG (slot 9): the scope's triggered average at full rate (scope_average.h; plan Section 52), one row of\n"
         "// `points` = the span's frames per input channel, sample 0 at x0 = -pre / fs from the trigger, written while the\n"
         "// average runs, at most ten times a second. ScopeResultInfo sits at byte 152 of its buffer header, as of the\n"
         "// scope's results (slot 0).\n"
         "constexpr uint32_t kScopeAvgSlot = 9;\n"),
        ("static_assert(sizeof(SpectrumResultInfo) == 8);\n",
         "static_assert(sizeof(SpectrumResultInfo) == 8);\n\n"
         "// RES_SCOPE (slot 0) and RES_SCOPE_AVG (slot 9) metadata at byte 152 of ResultBuffer: the scope's triggered average\n"
         "// (plan Section 52). mode 0 when the average is off.\n"
         "struct ScopeResultInfo {\n"
         "    uint64_t records;     // records in the average\n"
         "    uint64_t skipped;     // triggered records not added: a break in their frames, or their frames overwritten\n"
         "    uint64_t generation;  // incremented at every setting and restart of the average\n"
         "    uint32_t mode;        // 0 off, 1 linear, 2 exponential (ScopeAverageMode)\n"
         "    uint32_t count;       // linear: records in a complete average (0: until stopped); exponential: time constant\n"
         "    uint32_t held;        // 1 while stopped by the user\n"
         "    uint32_t complete;    // 1 when a linear average of `count` records is complete\n"
         "};\n"
         "static_assert(sizeof(ScopeResultInfo) == 40);\n"),
        ("                                // the stepped points measured so far, or the impulse of the periods averaged so far\n};\n",
         "                                // the stepped points measured so far, or the impulse of the periods averaged so far\n"
         "    RESF_AVERAGED = 1u << 9,    // scope: the values are the triggered average (ScopeResultInfo at byte 152)\n};\n"),
    ],
    "engine/src/live.h": [
        ('#include "results_layout.h"\n', '#include "results_layout.h"\n#include "scope_average.h"\n'),
        ("    uint64_t persist_lost;       // traces not counted because their frames were overwritten or contain a break\n",
         "    uint64_t persist_lost;       // traces not counted because their frames were overwritten or contain a break\n"
         "    // The scope's triggered average (scope_average.h; plan Section 52): the triggers wait in a queue until the frames\n"
         "    // their record needs (kAvgHalf beyond the trace's end) have arrived.\n"
         "    bool savg_ready;             // the slot and the buffers exist (live_savg_init)\n"
         "    uint32_t savg_slot;\n"
         "    ScopeAverage savg;\n"
         "    float* savg_rec;             // a record: (max_trace_frames + 2 kAvgHalf) * channels\n"
         "    float* savg_out;             // the average as interleaved frames: max_trace_frames * channels\n"
         "    double savg_queue[64];       // trigger times waiting for their frames, oldest first\n"
         "    uint32_t savg_q_head, savg_q_count;\n"
         "    bool savg_dirty;             // records added since the average was last published\n"
         "    bool savg_force;             // publish at the next poll (a setting, a stop or a restart)\n"
         "    double savg_last_trigger;    // the newest record's trigger time\n"
         "    uint64_t savg_next_view;     // capture index from which the averaged trace may be published again\n"
         "    uint64_t savg_next_full;     // and the full-rate average\n"),
        ("bool live_persist_init(Live* L, uint32_t persist_slot);\n",
         "bool live_persist_init(Live* L, uint32_t persist_slot);\n"
         "// The scope's triggered average (scope_average.h; plan Section 52): live_savg_init checks the slot (kind RES_SCOPE_AVG,\n"
         "// max_points of at least max_trace_frames) and allocates the buffers; live_scope_average sets the mode and count and\n"
         "// starts the average again (it starts again too at every change of the scope's trigger, span or position). While\n"
         "// it is on, every triggered trace that does not overlap the one before is taken (as for the persistence), resampled\n"
         "// to its trigger time and added; the scope's slot then holds the average, reduced as a trace is, once it has a record.\n"
         "bool live_savg_init(Live* L, uint32_t slot);\n"
         "bool live_scope_average(Live* L, ScopeAverageMode mode, uint32_t count);\n"
         "void live_scope_average_hold(Live* L, bool held);\n"
         "void live_scope_average_restart(Live* L);\n"),
        ("constexpr uint32_t kLiveSlots = 9;\n", "constexpr uint32_t kLiveSlots = 10;\n"),
        ("inline void live_slot_requests(uint32_t stream_slot, uint32_t channels, uint32_t max_scope_points, uint32_t max_nfft,\n"
         "                               ResultSlotRequest out[kLiveSlots]) {\n",
         "inline void live_slot_requests(uint32_t stream_slot, uint32_t channels, uint32_t max_scope_points, uint32_t max_nfft,\n"
         "                               ResultSlotRequest out[kLiveSlots], uint32_t max_trace_frames = 0) {\n"),
        ('    out[kHarmonicsSlot] = {RES_HARMONICS, stream_slot, channels, 2 * kHarmonicsColumns, "harmonics"};\n}',
         '    out[kHarmonicsSlot] = {RES_HARMONICS, stream_slot, channels, 2 * kHarmonicsColumns, "harmonics"};\n'
         '    out[kScopeAvgSlot] = {RES_SCOPE_AVG, stream_slot, channels, max_trace_frames > 0 ? max_trace_frames : max_scope_points,\n'
         '                          "scope_average"};\n}'),
    ],
    "engine/src/engine_host.cpp": [
        ("    live_slot_requests(static_cast<uint32_t>(capture_slot), h->slots[capture_slot].views.ring.channels,\n"
         "                       max_scope_points, max_nfft, req);\n",
         "    // the scope's average at full rate (slot 9): the longest trace, one second of the input\n"
         "    live_slot_requests(static_cast<uint32_t>(capture_slot), h->slots[capture_slot].views.ring.channels,\n"
         "                       max_scope_points, max_nfft, req, h->slots[capture_slot].views.ring.capacity > 0 ?\n"
         "                       static_cast<uint32_t>(h->slots[capture_slot].views.hdr->sample_rate) : 0);\n"),
    ],
}


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    root = Path(sys.argv[1])
    for rel, edits in EDITS.items():
        p = root / rel
        raw = p.read_text(encoding="utf-8")
        crlf = "\r\n" in raw
        s = raw.replace("\r\n", "\n")
        done = 0
        for old, new in edits:
            if new in s:
                continue
            if s.count(old) != 1:
                sys.exit(f"{rel}: {s.count(old)} places for {old[:60]!r}; stopped")
            s = s.replace(old, new)
            done += 1
        if done:
            p.write_text(s.replace("\n", "\r\n") if crlf else s, encoding="utf-8", newline="")
        print(f"{rel}: {done} edits")


if __name__ == "__main__":
    main()
