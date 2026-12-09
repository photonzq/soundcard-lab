import pathlib, sys
p = pathlib.Path(sys.argv[1])
s = p.read_text(encoding="utf-8")
old = """                             RES_IMPULSE = 5, RES_METERS = 6, RES_FILTER = 7 };"""
new = """                             RES_IMPULSE = 5, RES_METERS = 6, RES_FILTER = 7, RES_PERSIST = 8 };"""
assert s.count(old) == 1; s = s.replace(old, new)
old = """constexpr uint32_t kFilterSlot = 6;
"""
new = """constexpr uint32_t kFilterSlot = 6;
// RES_PERSIST (slot 7): the scope's persistence picture (persistence.h, interfaces.md, Section 23). Its values are
// bytes, width * height per channel, row by row from the top; points counts 32-bit units, width * height / 4 per
// channel. PersistResultInfo sits at byte 152 of its buffer header; x0 and dx give the time of the first column's left
// edge from the trigger and the time of one column, and trace_frames the span of the traces.
constexpr uint32_t kPersistSlot = 7;
"""
assert s.count(old) == 1; s = s.replace(old, new)
old = """static_assert(sizeof(ImpulseResultInfo) == 80);
"""
new = """static_assert(sizeof(ImpulseResultInfo) == 80);

// RES_PERSIST metadata at byte 152 of ResultBuffer.
struct PersistResultInfo {
    uint32_t width, height;  // pixels of each channel's picture
    uint32_t flags;          // PersistFlags (persistence.h)
    uint32_t generation;     // incremented by every setting and every clear
    uint64_t records;        // traces counted since the last clear
    uint64_t skipped;        // traces not counted: they overlapped the trace before, or their frames were lost
    double length;           // records or seconds (PERSIST_SECONDS) after which a hit has faded to 1/255; 0: infinite
    double fade;             // seconds: how far the whole picture has faded since the latest trace (1 in records)
    double tag;              // the number the client gave with its latest setting, to match pictures to settings
    uint64_t dropped;        // triggers the scope accepted but lost because its queue was full
};
static_assert(sizeof(PersistResultInfo) == 64);
"""
assert s.count(old) == 1; s = s.replace(old, new)
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
