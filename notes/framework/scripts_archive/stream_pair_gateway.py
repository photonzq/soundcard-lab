"""Second step of wiring file playback into the gateway (after stream_gateway.py): a two-channel file started on its
first channel with stream_pair gets a second row for its second channel (genfilter.cpp's free source slot and shown
row, generator.cpp's stream_pair). Run from the repository's root: python stream_pair_gateway.py <repository root>.
The replaced texts are those stream_gateway.py left; each must occur once."""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")


def edit(rel, pairs):
    p = ROOT / rel
    s = p.read_text(encoding="utf-8")
    for a, b in pairs:
        if s.count(a) != 1:
            raise SystemExit(f"{rel}: expected one occurrence of:\n{a}")
        s = s.replace(a, b)
    p.write_text(s, encoding="utf-8")


edit("gateway/src/genfilter.cpp", [(
    "static int slot_number(const std::string& slot) { return slot.back() - '0'; }",
    """static int slot_number(const std::string& slot) { return slot.back() - '0'; }

// File playback's second row (plan Section 48.2): a source slot that no row shows (-1: none), and a row shown for one.
int genfilter_free_source_slot() {
    const std::string s = gen_free(false);
    return s.empty() ? -1 : slot_number(s);
}
void genfilter_show_source_row(int k) {
    const std::string s = "source" + std::to_string(k);
    if (!contains(g_added, s)) g_added.push_back(s);
    G->state_dirty = true;
}""")])
edit("gateway/src/generator.h", [(
    "// The generator filters' state, for the rows (genfilter.cpp).",
    """// File playback's second row (genfilter.cpp): a source slot no row shows (-1: none), and a row shown for one.
int genfilter_free_source_slot();
void genfilter_show_source_row(int k);

// The generator filters' state, for the rows (genfilter.cpp).""")])
# generator.cpp: stream_pair() before stream_row_message(), which takes a `pair` argument and calls it before
# stream_start() when the leading row is switched on; gen_source_message() passes mbool(m, "stream_pair", false).
# (The C++ text is the one in generator.cpp at this commit; see the branch's diff for the exact lines.)
print("genfilter.cpp and generator.h edited; generator.cpp's part is described above")
