"""Follow-ups to the recording trigger's engine edits (recording.md, Section 7), as applied after the first build:
the engine's source list (rec_trigger.cpp), the check of twelve result slots in command_checks (slot 11's kind, size and
place), the Python client's comment on the 64-bit kinds, and three corrections of dsp_checks' check_rec_trigger (the
last packet of the burst feed cut to the vector's end, the generator's first trigger one period before Delta - 2 x 48,
the stereo stream's arguments to stream_init, and the slot's scanned end within the 50 ms between publications).
Argument: the repository root."""
import sys
from pathlib import Path

root = Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    s = p.read_text(encoding="utf-8")
    for a, b in pairs:
        assert s.count(a) == 1, (rel, a[:70])
        s = s.replace(a, b)
    p.write_text(s, encoding="utf-8", newline="\n")


edit("engine/CMakeLists.txt", [("    src/trigger.cpp\n", "    src/trigger.cpp\n    src/rec_trigger.cpp\n")])
edit("engine/diagnostics/command_checks.cpp", [
    ('check("results mapping of eleven slots laid out (1 = yes)"', 'check("results mapping of twelve slots laid out (1 = yes)"'),
    ('    check("slots in the mapping", rh->slot_count, 11, 0);', '    check("slots in the mapping", rh->slot_count, 12, 0);'),
    ("""          static_cast<double>(rh->slots[kScopeAvgSlot].offset + 64 + 2 * rh->slots[kScopeAvgSlot].buffer_bytes), 0);
""",
     """          static_cast<double>(rh->slots[kScopeAvgSlot].offset + 64 + 2 * rh->slots[kScopeAvgSlot].buffer_bytes), 0);
    // slot 11, the recording trigger (recording.md, Section 7), after the others
    check("slot 11: kind 12, the recording trigger", rh->slots[kRecTriggerSlot].kind, RES_REC_TRIGGER, 0);
    check("slot 11: one row", rh->slots[kRecTriggerSlot].max_channels, 1, 0);
    check("slot 11: 64 records of two 64-bit values in 32-bit units", rh->slots[kRecTriggerSlot].max_points, 256, 0);
    check("slot 11 starts where slot 10 ends, so that no other slot moved (offset)",
          static_cast<double>(rh->slots[kRecTriggerSlot].offset),
          static_cast<double>(rh->slots[kXyPersistSlot].offset + 64 + 2 * rh->slots[kXyPersistSlot].buffer_bytes), 0);
"""),
])
edit("frontend/scm_client/results.py", [
    ("""            # A lock-in result (kind 4), a filter result (kind 7) and a harmonics result (kind 9) hold 64-bit values;
            # max_points counts 32-bit units (Sections 16.3, 20.3 and 26.2).""",
     """            # A lock-in result (kind 4), a filter result (kind 7), a harmonics result (kind 9) and the recording
            # trigger (kind 12) hold 64-bit values; max_points counts 32-bit units (Sections 16.3, 20.3, 26.2 and 15.6)."""),
    ("            wide = kind in (4, 7, 9, 12)  # lock-in, filter, harmonics, recording trigger", "            wide = kind in (4, 7, 9, 12)"),
])
edit("engine/diagnostics/dsp_checks.cpp", [
    ("""    check("slot: a channel beyond the input refused", live_set_rec_trigger(&L, &cfg, 480, 9) && false ? 1 : 0, 0, 0);
""", ""),
    ("""        found += rec_trig_feed(&t, x.data() + at, 1, at, 96, true);""",
     """        found += rec_trig_feed(&t, x.data() + at, 1, at, std::min<uint64_t>(96, x.size() - at), true);"""),
    ("""    // 100.25 + 48 k, records of ten.""",
     """    // 100.25 + 48 k for every whole k, the tone's phase being periodic, so the first at or after frame 0 is
    // 100.25 - 2 x 48 = 4.25; records of ten."""),
    ("""    check("generator: record 1 first, Delta", rec_trig_record(&t, 1).first, 100.25, 1e-6);
    check("generator: record 1 last, Delta + 9 x 48", rec_trig_record(&t, 1).last, 532.25, 1e-6);""",
     """    check("generator: record 1 first, Delta - 2 x 48", rec_trig_record(&t, 1).first, 4.25, 1e-6);
    check("generator: record 1 last, 4.25 + 9 x 48", rec_trig_record(&t, 1).last, 436.25, 1e-6);"""),
    ("stream_init(stream_mem, layout.total_bytes, 2, kFs, 1, capacity, packet, blocks, &v)",
     "stream_init(stream_mem, layout.total_bytes, 1, kFs, 2, capacity, packet, blocks, &v)"),
    ("""    check("slot: end scanned, every frame written", static_cast<double>(hdr.end_index), static_cast<double>(written), 0);""",
     """    // the latest publication is at most 50 ms (2400 frames) old: its scanned end lies within that of the newest frame
    check("slot: end scanned, within the 50 ms between publications (written - 1200 +- 1200)",
          static_cast<double>(hdr.end_index), static_cast<double>(written) - 1200.0, 1200.0);"""),
    ("""    check("slot: end scanned keeps up in silence", static_cast<double>(hdr.end_index), static_cast<double>(written), 0);""",
     """    check("slot: end scanned keeps up in silence (written - 1200 +- 1200)", static_cast<double>(hdr.end_index),
          static_cast<double>(written) - 1200.0, 1200.0);"""),
])
print("ok")
