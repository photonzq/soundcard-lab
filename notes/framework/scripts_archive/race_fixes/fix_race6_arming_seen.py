"""RACE-6 of race_audit.md: at arming, the armed recorder takes as seen only the slot's records whose first trigger
lies before the arming index, so that a trigger the engine found after the arming but published before the recorder's
first reading still starts an event. Edits trigger_events.h/.cpp (trig_seen_at_arming), recorder_main.cpp (the first
reading), rec_trigger_check.cpp (offline checks) and the design bullet of race_audit.md.
Usage: python fix_race6_arming_seen.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: {n} matches for {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(rel, len(pairs), "edits")


edit("gateway/recorder/trigger_events.h", [
    ("// The progress bar's value (Eq. 10)",
     "// The records to take as seen at the arming, from the first reading of the slot (as trig_join's arguments): those\n"
     "// whose first trigger comes before arm_index. The engine may have found a trigger after the arming index and\n"
     "// published it before this reading; taking the slot's whole count as seen would let it start no event (race_audit.md,\n"
     "// RACE-6). Records come in the order of their first triggers, so this is the number of the last record before\n"
     "// arm_index, or the one before the slot's oldest record when none is (records that left the slot before the first\n"
     "// reading are then counted lost by trig_join, as they may have come after the arming).\n"
     "uint64_t trig_seen_at_arming(uint64_t count, const double* pairs, uint32_t n, int64_t arm_index);\n"
     "// The progress bar's value (Eq. 10)"),
])

edit("gateway/recorder/trigger_events.cpp", [
    ("double trig_progress(const TrigJoin* j, int64_t now) {",
     "uint64_t trig_seen_at_arming(uint64_t count, const double* pairs, uint32_t n, int64_t arm_index) {\n"
     "    const uint64_t oldest = count >= n ? count - n + 1 : 1;\n"
     "    uint64_t seen = oldest - 1;\n"
     "    for (uint64_t k = oldest; k <= count && pairs[2 * (k - oldest)] < static_cast<double>(arm_index); ++k) seen = k;\n"
     "    return seen;\n"
     "}\n\n"
     "double trig_progress(const TrigJoin* j, int64_t now) {"),
])

edit("gateway/recorder/recorder_main.cpp", [
    ("        // the records already written are taken as seen: only triggers from the arming on count\n"
     "        a->have_info = true;\n"
     "        a->j.have = true;\n"
     "        a->j.generation = a->info.generation;\n"
     "        a->j.seen = a->info.count;\n",
     "        // the records whose first trigger came before the arming are taken as seen; one the engine found after the\n"
     "        // arming index, published before this reading, is left for the join, which starts its event at the slot's\n"
     "        // next publication, within 50 ms (race_audit.md, RACE-6)\n"
     "        a->have_info = true;\n"
     "        a->j.have = true;\n"
     "        a->j.generation = a->info.generation;\n"
     "        a->j.seen = trig_seen_at_arming(a->info.count, first.f64(), first.h.points / 2, a->j.arm_index);\n"),
])

CHECK = r'''
// The records taken as seen at the arming (race_audit.md, RACE-6): the slot as the recorder's first reading finds it.
uint64_t seen_at_arming(const std::vector<double>& all, int64_t arm_index, uint32_t ring = 64) {
    const uint64_t count = all.size() / 2;
    const uint32_t n = static_cast<uint32_t>(std::min<uint64_t>(count, ring));
    return trig_seen_at_arming(count, all.data() + 2 * (count - n), n, arm_index);
}

void check_arming() {
    std::printf("the records taken as seen at the arming (race_audit.md, RACE-6; armed from frame 100)\n");
    check("an empty slot: none", static_cast<double>(seen_at_arming({}, 100)), 0, 0);
    check("two records, both before the arming: both", static_cast<double>(seen_at_arming({10.5, 10.5, 20.5, 30.5}, 100)),
          2, 0);
    const std::vector<double> r = {50.5, 60.5, 120.5, 130.5, 400.5, 400.5};
    check("one record before the arming, two after it already in the slot: only the first",
          static_cast<double>(seen_at_arming(r, 100)), 1, 0);
    TrigJoin j;
    j.n_post = 100;
    j.arm_index = 100;
    j.have = true;
    j.generation = 1;
    j.seen = seen_at_arming(r, 100);
    auto acts = read(&j, 1, r, 600);
    check("  the join then starts an event at the record after the arming (first trigger 120.5)",
          !acts.empty() && acts[0].kind == TRIG_START ? acts[0].t_first : -1.0, 120.5, 0);
    check("  and a second at the next one (two events, none lost)",
          static_cast<double>(j.events * 10 + j.lost), 20, 0);
    std::vector<double> many;  // record m (1 to 70) at 100 (m - 1) + 0.5; the slot holds records 7 to 70
    for (int k = 0; k < 70; ++k) many.insert(many.end(), {100.0 * k + 0.5, 100.0 * k + 0.5});
    check("70 records through a ring of 64, armed from frame 6650: records up to 67 (first 6600.5)",
          static_cast<double>(seen_at_arming(many, 6650)), 67, 0);
    check("70 records, armed from frame 0: none before it, so the one before the oldest in the slot (6)",
          static_cast<double>(seen_at_arming(many, 0)), 6, 0);
    TrigJoin late;
    late.n_post = 10;
    late.arm_index = 6650;
    late.have = true;
    late.generation = 1;
    late.seen = seen_at_arming(many, 6650);
    read(&late, 1, many, 7000);
    check("  armed from 6650: the join starts the three events after it, none lost",
          static_cast<double>(late.events * 10 + late.lost), 30, 0);
}
'''

edit("gateway/checks/rec_trigger_check.cpp", [
    ("\n// ---- the stand-in engine ----", CHECK + "\n// ---- the stand-in engine ----"),
    ("    check_join();\n\n    const auto nonce", "    check_join();\n    check_arming();\n\n    const auto nonce"),
])

edit("notes/framework/race_audit.md", [
    ("- **RACE-6, triggers at arming.** The armed recorder takes as seen only the records older than the oldest one in the\n"
     "  slot, and lets the join examine every record in it. The join already starts events only for triggers at or after the\n"
     "  arming index (`trigger_events.cpp`, line 49).\n",
     "- **RACE-6, triggers at arming.** The armed recorder takes as seen only the records whose first trigger lies before\n"
     "  the arming index (`trig_seen_at_arming`, `trigger_events.cpp`), and lets the join examine the rest of the slot.\n"
     "  The join already starts events only for triggers at or after the arming index (`trigger_events.cpp`, line 49).\n"
     "  The first design took as seen only the records older than the oldest one in the slot; with a full slot, the\n"
     "  records before the arming that left the slot by the next reading would then have been counted lost.\n"),
])
