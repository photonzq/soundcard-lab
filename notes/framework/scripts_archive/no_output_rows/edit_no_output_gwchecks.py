"""framework_plan.md Section 119.4, the gateway's checks: gen_check gains its part 9 (a row's mask of 0 is no output,
the full mask every output, a mask above the stream's outputs cut to none) and preset_check a part for the generator
rows' outputs (an empty list loads as mask 0 and "all" as the full mask; a saved row of mask 0 writes an empty list and
one of the full mask "all"; an empty list elsewhere is still refused). Each anchor must occur once; each file keeps its
line endings.

Usage: python edit_no_output_gwchecks.py <repository root>"""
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


edit("gateway/checks/gen_check.cpp", [
    ("int main() {\n    std::string dir = std::string(GATEWAY_SOURCE_DIR) + \"/checks/data/\";\n",
     "// 9. A row's outputs (framework_plan.md, Section 119): a mask of 0 is no output, a row on and heard nowhere that can\n"
     "// modulate another; the full mask is every output of the stream, whatever its outputs.\n"
     "static void no_output_checks() {\n"
     "    std::printf(\"9. A row's outputs: a mask of 0 is no output\\n\");\n"
     "    gw_lock();\n"
     "    set_output(7);\n"
     "    check_num(\"every output of a stream of two (mask)\", gen_every_output(), 3, 0);\n"
     "    check_num(\"mask 0: no output\", gen_outputs_mask(0), 0, 0);\n"
     "    check_num(\"the full mask 0xFFFFFFFF: every output\", gen_outputs_mask(0xFFFFFFFFll), 3, 0);\n"
     "    check_num(\"output 2 alone\", gen_outputs_mask(2), 2, 0);\n"
     "    check_num(\"output 3, which the stream lacks: no output\", gen_outputs_mask(4), 0, 0);\n"
     "    gw_unlock();\n"
     "}\n"
     "\n"
     "int main() {\n    std::string dir = std::string(GATEWAY_SOURCE_DIR) + \"/checks/data/\";\n"),
    ("    late_answer_checks();\n    yyjson_doc_free(dd);\n",
     "    late_answer_checks();\n    no_output_checks();\n    yyjson_doc_free(dd);\n"),
])

edit("gateway/checks/preset_check.cpp", [
    ("void check_example() {\n",
     "// A generator row's outputs (framework_plan.md, Section 119): an empty list is no output, mask 0, and \"all\" the full\n"
     "// mask; saved, mask 0 is an empty list and the full mask \"all\". Elsewhere an empty list is still refused.\n"
     "void check_no_output_rows() {\n"
     "    std::printf(\"a generator row on no output, and on every output\\n\");\n"
     "    gw_set_command_hook(stand_in);\n"
     "    set_streams(48000);\n"
     "    std::vector<PresetLine> lines = load_text(R\"({\"format\":\"soundcard-preset\",\"version\":1,\"sections\":{\n"
     "        \"generator\":{\"signals\":{\"Tone 1\":{\"freq_hz\":1000,\"dbfs\":-20,\"outputs\":[],\"on\":false},\n"
     "                                \"Source 2\":{\"kind\":\"wave\",\"freq\":500,\"outputs\":\"all\",\"on\":false}}}}})\");\n"
     "    check_text(\"tone 1 with an empty list: mask 0, no output\", field(\"/tone/channels\"), \"0\");\n"
     "    check_text(\"source 2 with \\\"all\\\": the full mask\", field(\"/sources/1/channels\"), \"4294967295\");\n"
     "    report(count_kind(lines, \"skipped\") == 0, \"  nothing skipped (skipped lines)\",\n"
     "           std::to_string(count_kind(lines, \"skipped\")), \"0\");\n"
     "    const std::string text = preset_text(\"no output\", \"\");\n"
     "    yyjson_doc* d = yyjson_read(text.data(), text.size(), 0);\n"
     "    yyjson_val* r = d ? yyjson_doc_get_root(d) : nullptr;\n"
     "    check_text(\"saved: tone 1 on no output as an empty list\", jfield(r, \"/sections/generator/signals/Tone 1/outputs\"),\n"
     "               \"[]\");\n"
     "    check_text(\"saved: source 2 on every output as \\\"all\\\"\",\n"
     "               jfield(r, \"/sections/generator/signals/Source 2/outputs\"), \"\\\"all\\\"\");\n"
     "    if (d) yyjson_doc_free(d);\n"
     "    lines = load_text(R\"({\"format\":\"soundcard-preset\",\"version\":1,\"sections\":{\"fra\":{\"outputs\":[]}}})\");\n"
     "    report(count_kind(lines, \"skipped\") >= 1, \"an empty list for the FRA's outputs is still refused (skipped lines)\",\n"
     "           std::to_string(count_kind(lines, \"skipped\")), \"1 or more\");\n"
     "}\n"
     "\n"
     "void check_example() {\n"),
    ("    check_example();\n", "    check_example();\n    check_no_output_rows();\n"),
])
