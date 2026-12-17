# Adds each listed preset's size in bytes to GET /api/presets (gateway/src/preset.cpp, list_json), for the Files page's
# Presets table (framework_plan.md, Section 86.13). Run from the repository's top folder.
p = "gateway/src/preset.cpp"
t = open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in t else "\n"
reps = [
    ("        std::string rel, name, note, saved, program, source;" + nl + "        std::vector<std::string> sections;",
     "        std::string rel, name, note, saved, program, source;" + nl + "        size_t bytes = 0;" + nl +
     "        std::vector<std::string> sections;"),
    ("            Item it{rel, str(get(r, \"name\")), str(get(r, \"note\")), str(get(r, \"saved_utc\")), "
     "str(get(r, \"program\")), source," + nl + "                    {}};",
     "            Item it{rel, str(get(r, \"name\")), str(get(r, \"note\")), str(get(r, \"saved_utc\")), "
     "str(get(r, \"program\")), source," + nl + "                    text.size(), {}};"),
    ("        jset_str(d, e, \"source\", it.source);" + nl,
     "        jset_str(d, e, \"source\", it.source);" + nl +
     "        jset_int(d, e, \"bytes\", static_cast<int64_t>(it.bytes));" + nl),
]
for a, b in reps:
    assert t.count(a) == 1, a[:50]
    t = t.replace(a, b)
open(p, "w", encoding="utf-8", newline="").write(t)
print("ok", nl == "\r\n")
