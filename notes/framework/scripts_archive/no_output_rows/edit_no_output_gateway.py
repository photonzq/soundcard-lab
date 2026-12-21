"""framework_plan.md Section 119.4, the gateway: a row's mask of 0 is no output. generator.cpp/.h: gen_outputs_mask
reads 0 as no output and gen_every_output gives every output (used by the second channel of a file played as two
rows); delta.cpp sends its burst on every output as the full mask when its own setting says 0; sweeper.cpp takes the
default outputs 1 and 2 for a saved tone whose record lacks its mask; preset.cpp writes a generator row of no output
as an empty list and reads it so, "all" being the full mask for a row. Each anchor must occur once; each file keeps its
line endings.

Usage: python edit_no_output_gateway.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])


def edit(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: anchor found {n} times: {old[:80]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{rel} written ({'CRLF' if crlf else 'LF'})")


edit("gateway/src/generator.h", [
    ("// A block's channel mask as the outputs it plays on: 0 means every output (Section 5).\n"
     "uint32_t gen_outputs_mask(int64_t channels);\n",
     "// A block's channel mask as the outputs it plays on, cut to the outputs the stream has: 0 is no output (a row that\n"
     "// only modulates another, framework_plan.md Section 119), and a mask with bits above the stream's outputs, as\n"
     "// 0xFFFFFFFF, every output there is (interfaces.md, Section 5).\n"
     "uint32_t gen_outputs_mask(int64_t channels);\n"
     "// Every output of the stream as a mask (all 32 bits without an output stream).\n"
     "uint32_t gen_every_output();\n"),
])

edit("gateway/src/generator.cpp", [
    ("// A tone's or a source's outputs when its record names none: outputs 1 and 2 (a mask; 0 would be every output), as in\n",
     "// A tone's or a source's outputs when its record names none: outputs 1 and 2 (a mask; 0 would be no output), as in\n"),
    ("uint32_t gen_outputs_mask(int64_t channels) {\n"
     "    const StreamStatus* st = output_status();\n"
     "    uint32_t n = st ? st->channels : 0;\n"
     "    uint64_t every = n ? ((uint64_t(1) << (n < 32 ? n : 32)) - 1) : 0xFFFFFFFFull;\n"
     "    return static_cast<uint32_t>(channels ? (static_cast<uint64_t>(channels) & every) : every);\n"
     "}\n",
     "uint32_t gen_every_output() {\n"
     "    const StreamStatus* st = output_status();\n"
     "    uint32_t n = st ? st->channels : 0;\n"
     "    return static_cast<uint32_t>(n ? ((uint64_t(1) << (n < 32 ? n : 32)) - 1) : 0xFFFFFFFFull);\n"
     "}\n"
     "\n"
     "uint32_t gen_outputs_mask(int64_t channels) {\n"
     "    return static_cast<uint32_t>(static_cast<uint64_t>(channels) & gen_every_output());  // 0: no output\n"
     "}\n"),
    ("    const uint32_t mask = gen_outputs_mask(l.channels), every = gen_outputs_mask(0);\n",
     "    const uint32_t mask = gen_outputs_mask(l.channels), every = gen_every_output();\n"),
])

edit("gateway/src/delta.cpp", [
    ("    CmdResult r = gw_cmd(CMD_SOURCE_SET, static_cast<uint32_t>(k), {0.0, amp, 0.5, 0.0, 0.0, ramp, 0.0, 0.0},\n"
     "                         {static_cast<int64_t>(SRK_WHITE_NOISE), mask, burst_seed++, 0});\n",
     "    // the measurement's outputs, 0 being every output in its own setting; the engine reads a mask of 0 as no output\n"
     "    // (interfaces.md, Section 5), so every output is sent as the full mask\n"
     "    CmdResult r = gw_cmd(CMD_SOURCE_SET, static_cast<uint32_t>(k), {0.0, amp, 0.5, 0.0, 0.0, ramp, 0.0, 0.0},\n"
     "                         {static_cast<int64_t>(SRK_WHITE_NOISE), mask ? mask : all, burst_seed++, 0});\n"),
])

edit("gateway/src/sweeper.cpp", [
    ("            s.tone.channels = t ? jint(t, \"channels\", 0) : 0;\n",
     "            s.tone.channels = t ? jint(t, \"channels\", 3) : 3;  // outputs 1 and 2 where the record names none\n"),
])

edit("gateway/src/preset.cpp", [
    ("V outputs_list(D d, int64_t mask) {\n"
     "    if (mask == 0) return yyjson_mut_strcpy(d, \"all\");\n",
     "// A generator row's outputs (framework_plan.md, Section 119): an empty list for a row on no output (mask 0), \"all\"\n"
     "// for the full mask, which is every output of any device; otherwise the list.\n"
     "V row_outputs_list(D d, int64_t mask) {\n"
     "    if ((mask & 0xFFFFFFFFll) == 0xFFFFFFFFll) return yyjson_mut_strcpy(d, \"all\");\n"
     "    V a = yyjson_mut_arr(d);\n"
     "    for (int b = 0; b < 63; ++b)\n"
     "        if ((mask >> b) & 1) yyjson_mut_arr_append(a, yyjson_mut_sint(d, b + 1));\n"
     "    return a;\n"
     "}\n"
     "V outputs_list(D d, int64_t mask) {\n"
     "    if (mask == 0) return yyjson_mut_strcpy(d, \"all\");\n"),
    ("    jset_val(d, o, \"outputs\", outputs_list(d, inum(get(t, \"channels\"), 0)));\n"
     "    keys(d, o, t, {\"phase_deg\", \"on\"});\n",
     "    jset_val(d, o, \"outputs\", row_outputs_list(d, inum(get(t, \"channels\"), 3)));\n"
     "    keys(d, o, t, {\"phase_deg\", \"on\"});\n"),
    ("    jset_val(d, o, \"outputs\", outputs_list(d, inum(get(s, \"channels\"), 0)));\n"
     "    keys(d, o, s, {\"on\"});\n",
     "    jset_val(d, o, \"outputs\", row_outputs_list(d, inum(get(s, \"channels\"), 3)));\n"
     "    keys(d, o, s, {\"on\"});\n"),
    ("    // A list of outputs from 1 (or \"all\") as a mask; false (and why) for an output the device lacks.\n"
     "    bool outputs_mask(yyjson_val* v, int64_t* mask, std::string* why) {\n"
     "        if (v && yyjson_is_str(v) && str(v) == \"all\") {\n"
     "            *mask = 0;\n"
     "            return true;\n"
     "        }\n"
     "        if (!v || !yyjson_is_arr(v) || yyjson_arr_size(v) == 0) {\n",
     "    // A list of outputs from 1 (or \"all\") as a mask; false (and why) for an output the device lacks. For a generator\n"
     "    // row (`row`), \"all\" is the full mask and an empty list no output (framework_plan.md, Section 119); elsewhere\n"
     "    // \"all\" is 0 and an empty list is refused.\n"
     "    bool outputs_mask(yyjson_val* v, int64_t* mask, std::string* why, bool row = false) {\n"
     "        if (v && yyjson_is_str(v) && str(v) == \"all\") {\n"
     "            *mask = row ? 0xFFFFFFFFll : 0;\n"
     "            return true;\n"
     "        }\n"
     "        if (row && v && yyjson_is_arr(v) && yyjson_arr_size(v) == 0) {\n"
     "            *mask = 0;\n"
     "            return true;\n"
     "        }\n"
     "        if (!v || !yyjson_is_arr(v) || yyjson_arr_size(v) == 0) {\n"),
    ("        if (outputs_mask(get(g.rec, \"outputs\"), &mask, &why)) jset_int(d, o, \"channels\", mask);\n",
     "        if (outputs_mask(get(g.rec, \"outputs\"), &mask, &why, true)) jset_int(d, o, \"channels\", mask);\n"),
    ("        if (get(g.rec, \"outputs\") && !outputs_mask(get(g.rec, \"outputs\"), &mask, why)) return false;\n",
     "        if (get(g.rec, \"outputs\") && !outputs_mask(get(g.rec, \"outputs\"), &mask, why, true)) return false;\n"),
])
