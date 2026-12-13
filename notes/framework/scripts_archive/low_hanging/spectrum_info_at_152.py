"""Move the spectrum's count of clipped segments out of the shared result header (framework_plan.md, Section 51).

engine_correlation_overload.py had put rejected_segments into ResultBuffer at byte 152, moving `pad` to byte 160. But
bytes 152 on are each result kind's own info (interfaces.md, Section 10: FraResultInfo, ImpulseResultInfo,
PersistResultInfo, HarmonicsResultInfo at byte 152; the lock-in's mapping name at 160), and the FRA run copies its
info to `b->pad` while the gateway reads it at byte 152: a stepped sine then showed a garbled run, inputs and output.
This puts the shared header back as it was (pad at 152) and gives the spectrum its own info at byte 152,
SpectrumResultInfo {rejected_segments}, written by the engine for every spectrum result and read there by the gateway
and the Python client's layout.

Each edit replaces text that must occur exactly once, unless its new text is there already: a second run changes\nnothing.

Usage: python spectrum_info_at_152.py <repository root>
"""
import sys
from pathlib import Path

EDITS = {
    "engine/src/results_layout.h": [
        ("    double equivalent_segments; // spectrum: the equivalent count of averaged segments (2N - 1 for a settled exponential)\n"
         "    uint64_t rejected_segments; // spectrum: segments left out for a clipped sample since the average started\n"
         "    uint8_t pad[256 - 160];\n",
         "    double equivalent_segments; // spectrum: the equivalent count of averaged segments (2N - 1 for a settled exponential)\n"
         "    uint8_t pad[256 - 152];     // from byte 152: the kind's own info (FraResultInfo, SpectrumResultInfo, ...)\n"),
        ('static_assert(offsetof(ResultBuffer, rejected_segments) == 152, "result buffer layout");\n'
         "static_assert(offsetof(ResultBuffer, pad) == 160);\n",
         "static_assert(offsetof(ResultBuffer, pad) == 152);\n"),
        ("static_assert(sizeof(HarmonicsResultInfo) == 64);\n",
         "static_assert(sizeof(HarmonicsResultInfo) == 64);\n\n"
         "// RES_SPECTRUM metadata at byte 152 of ResultBuffer (framework_plan.md, Section 51).\n"
         "struct SpectrumResultInfo {\n"
         "    uint64_t rejected_segments;  // segments left out for a clipped sample since the average started\n"
         "};\n"
         "static_assert(sizeof(SpectrumResultInfo) == 8);\n"),
    ],
    "engine/src/live.cpp": [
        ("    b->rejected_segments = w->rejected;\n",
         "    SpectrumResultInfo sinfo = {};\n"
         "    sinfo.rejected_segments = w->rejected;\n"
         "    std::memcpy(b->pad, &sinfo, sizeof(sinfo));  // the spectrum's own info at byte 152 (Section 51)\n"),
    ],
    "gateway/src/main_page.cpp": [
        ('        jset_int(d, o, "rejected", static_cast<int64_t>(h.rejected_segments));  // clipped segments left out (Section 51)\n',
         "        SpectrumResultInfo sinfo;  // the spectrum's own info at byte 152: the clipped segments left out (Section 51)\n"
         "        std::memcpy(&sinfo, g_spec_res.raw_header + 152, sizeof(sinfo));\n"
         '        jset_int(d, o, "rejected", static_cast<int64_t>(sinfo.rejected_segments));\n'),
    ],
    "frontend/scm_client/layout.py": [
        ('    ("cross_a", "<u4", 132), ("cross_b", "<u4", 136), ("hop", "<u4", 140), ("equivalent_segments", "<f8", 144),\n'
         '    ("rejected_segments", "<u8", 152)], 256)\n',
         '    ("cross_a", "<u4", 132), ("cross_b", "<u4", 136), ("hop", "<u4", 140), ("equivalent_segments", "<f8", 144)], 256)\n'
         "# A spectrum result's own info at byte 152 of its buffer header (SpectrumResultInfo; framework_plan.md, Section 51).\n"
         "SPECTRUM_INFO_OFFSET = 152\n"
         'SPECTRUM_INFO = _struct([("rejected_segments", "<u8", 0)], 8)\n'),
        ('"PersistResultInfo": PERSIST_INFO, "HarmonicsResultInfo": HARMONICS_INFO,\n',
         '"PersistResultInfo": PERSIST_INFO, "HarmonicsResultInfo": HARMONICS_INFO,\n'
         '    "SpectrumResultInfo": SPECTRUM_INFO,\n'),
        # where every kind's own info starts, so that layout_check.py notices a field that moves it
        ('    ("ResultSlotControl", "published"): SLOT_PUBLISHED, ("DeviceListHeader", "seq"): DEVICE_LIST_SEQ,\n}',
         '    ("ResultSlotControl", "published"): SLOT_PUBLISHED, ("DeviceListHeader", "seq"): DEVICE_LIST_SEQ,\n'
         '    ("ResultBuffer", "pad"): SPECTRUM_INFO_OFFSET,  # byte 152: each kind\'s own info (FRA, persistence, ...)\n}'),
    ],
    "notes/framework/scripts_archive/engine_diagnostics/layout_dump.cpp": [
        ("F(ResultBuffer, equivalent_segments); F(ResultBuffer, rejected_segments);",
         "F(ResultBuffer, equivalent_segments); F(ResultBuffer, pad);"),
        ('    begin("HarmonicsResultInfo", sizeof(HarmonicsResultInfo));',
         '    begin("SpectrumResultInfo", sizeof(SpectrumResultInfo));\n'
         "    F(SpectrumResultInfo, rejected_segments);\n"
         "    end();\n"
         '    begin("HarmonicsResultInfo", sizeof(HarmonicsResultInfo));'),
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
                continue  # applied before
            if s.count(old) != 1:
                sys.exit(f"{rel}: {s.count(old)} places for {old[:60]!r}; stopped")
            s = s.replace(old, new)
            done += 1
        if done:
            p.write_text(s.replace("\n", "\r\n") if crlf else s, encoding="utf-8", newline="")
        print(f"{rel}: {done} edits")


if __name__ == "__main__":
    main()
