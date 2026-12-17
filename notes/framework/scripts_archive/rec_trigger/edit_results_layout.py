"""The recording trigger's results slot (recording.md, Section 7) in engine/src/results_layout.h: layout version 9 to 10, kMaxResultSlots 12, kind RES_REC_TRIGGER = 12 in slot 11, RecTriggerResultInfo at byte 152, and the kind among the 64-bit kinds of results_read. Argument: the repository root."""
import sys
from pathlib import Path
p = Path(sys.argv[1]) / "engine/src/results_layout.h"
s = p.read_text(encoding="utf-8")
def rep(a, b):
    global s
    assert s.count(a) == 1, a[:60]
    s = s.replace(a, b)
rep("""// gateway that reads it there must not run with an engine that leaves it 0.
constexpr uint32_t kResultsLayoutVersion = 9;
constexpr uint32_t kMaxResultSlots = 11;""",
"""// gateway that reads it there must not run with an engine that leaves it 0. Version 10 added slot 11 (the recording
// trigger, kind 12) after the others, recording.md Section 7.
constexpr uint32_t kResultsLayoutVersion = 10;
constexpr uint32_t kMaxResultSlots = 12;""")
rep("""                             RES_SCOPE_AVG = 10, RES_XY_PERSIST = 11 };""",
"""                             RES_SCOPE_AVG = 10, RES_XY_PERSIST = 11, RES_REC_TRIGGER = 12 };""")
rep("""constexpr uint32_t kXyPersistSlot = 10;
""",
"""constexpr uint32_t kXyPersistSlot = 10;
// RES_REC_TRIGGER (slot 11): the recording trigger's newest records (rec_trigger.h; recording.md, Section 7), for an
// armed recorder. Like RES_LOCKIN, its values are 64-bit floats: one row of `points` = 2 n values, the newest n records
// (n at most kRecTrigRecords) oldest first, each its first and its last trigger time (fractional input indices);
// max_points counts 32-bit units. first_index is the first frame scanned since the setting and end_index the frame
// after the last one scanned: every trigger before end_index - 1 is in the records. RecTriggerResultInfo sits at byte
// 152 of its buffer header. The engine publishes it when triggers come and at least every 50 ms of capture.
constexpr uint32_t kRecTriggerSlot = 11;
""")
rep("""// RES_SPECTRUM metadata at byte 152 of ResultBuffer (framework_plan.md, Section 51).""",
"""// RES_REC_TRIGGER metadata at byte 152 of ResultBuffer: the setting the records come from.
struct RecTriggerResultInfo {
    uint64_t count;       // records written since the setting; the values hold the newest min(count, 64)
    uint64_t triggers;    // triggers found since the setting, those joined to a record included
    uint64_t generation;  // the setting's number, counted from 1 since the engine started; 0: never set
    uint64_t min_gap;     // frames: a trigger sooner than this after a record's first is joined to that record
    uint32_t on;          // 1 while the trigger is set, 0 after code 84 (the records stay)
    uint32_t type;        // TriggerType (trigger.h)
    uint32_t channel;     // the trigger channel of the input
    uint32_t slope;       // TriggerSlope (edge)
    double level;         // FS (edge, pulse width)
    double hysteresis;    // FS
    double low, high;     // FS (window)
    double width_min_s, width_max_s;  // s (pulse width)
    uint32_t sub;         // window: 0 exit, 1 enter; pulse width: PulseCondition
    uint32_t negative;    // pulse width: 1 for a pulse below the level
};
static_assert(sizeof(RecTriggerResultInfo) == 104);  // the 104 bytes from byte 152 of the buffer header

// RES_SPECTRUM metadata at byte 152 of ResultBuffer (framework_plan.md, Section 51).""")
rep("""        const bool wide = hdr->kind == RES_LOCKIN || hdr->kind == RES_FILTER || hdr->kind == RES_HARMONICS;""",
"""        const bool wide = hdr->kind == RES_LOCKIN || hdr->kind == RES_FILTER || hdr->kind == RES_HARMONICS ||
                          hdr->kind == RES_REC_TRIGGER;""")
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
