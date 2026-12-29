"""The preset check's FRA outputs with none ticked (framework_plan.md, Section 176.11): an empty list, refused before,
is now no output ticked, the FRA's external mode; it sets the mask 0, skips nothing, and a preset saves it back as an
empty list, in the FRA's section and in the generator's fra_outputs. One-off edit of gateway/checks/preset_check.cpp,
run from the repository's root; the file keeps its own line endings."""
from pathlib import Path

p = Path("gateway/checks/preset_check.cpp")
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
t = raw.replace("\r\n", "\n")
edits = [
    ("""// A generator row's outputs (framework_plan.md, Section 119): an empty list is no output, mask 0, and "all" the full
// mask; saved, mask 0 is an empty list and the full mask "all". Elsewhere an empty list is still refused.""",
     """// A generator row's outputs (framework_plan.md, Section 119): an empty list is no output, mask 0, and "all" the full
// mask; saved, mask 0 is an empty list and the full mask "all". The FRA's outputs take an empty list as well since it
// became the FRA's external mode, no output ticked (Section 176.11), and save it back as one."""),
    ("""    lines = load_text(R"({"format":"soundcard-preset","version":1,"sections":{"fra":{"outputs":[]}}})");
    report(count_kind(lines, "skipped") >= 1, "an empty list for the FRA's outputs is still refused (skipped lines)",
           std::to_string(count_kind(lines, "skipped")), "1 or more");
}""",
     """    lines = load_text(R"({"format":"soundcard-preset","version":1,"sections":{"fra":{"outputs":[]}}})");
    report(count_kind(lines, "skipped") == 0,
           "an empty list for the FRA's outputs: taken, nothing skipped (skipped lines)",
           std::to_string(count_kind(lines, "skipped")), "0");
    check_text("  the FRA's outputs: none ticked, mask 0", field("/fra_out/outputs"), "0");
    const std::string fra_text = preset_text("no fra output", "");
    yyjson_doc* fd = yyjson_read(fra_text.data(), fra_text.size(), 0);
    yyjson_val* fr = fd ? yyjson_doc_get_root(fd) : nullptr;
    check_text("  saved as an empty list in the FRA's section", jfield(fr, "/sections/fra/outputs"), "[]");
    check_text("  and in the generator's fra_outputs", jfield(fr, "/sections/generator/fra_outputs"), "[]");
    if (fd) yyjson_doc_free(fd);
    send(R"({"type":"fra_outputs","mask":1})");
}"""),
]
for old, new in edits:
    n = t.count(old)
    assert n == 1, (n, old[:80])
    t = t.replace(old, new)
if crlf:
    t = t.replace("\n", "\r\n")
p.write_bytes(t.encode("utf-8"))
print("edited preset_check.cpp")
