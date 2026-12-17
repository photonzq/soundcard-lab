# After edit_preset_bom.py: the two reads of a preset file in gateway/src/preset.cpp (the list and a load by file) call
# one function, preset_parse (declared in preset.h), which passes a UTF-8 byte-order mark over, so that
# gateway/checks/preset_check.cpp can check it. Run in gateway/src.
p = "preset.cpp"
t = open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in t else "\n"
reps = [
    ("        // a file written by hand may begin with a UTF-8 byte-order mark, as some Windows editors write it" + nl +
     "        yyjson_doc* fd = yyjson_read(text.data(), text.size(), YYJSON_READ_ALLOW_BOM);",
     "        yyjson_doc* fd = preset_parse(text);"),
    ("            doc = yyjson_read(text.data(), text.size(), YYJSON_READ_ALLOW_BOM);  // a byte-order mark is passed over",
     "            doc = preset_parse(text);"),
    ("std::string preset_file_name(const std::string& name) {",
     "// A file written by hand may begin with a UTF-8 byte-order mark, as some Windows editors write it." + nl +
     "yyjson_doc* preset_parse(const std::string& text) { return yyjson_read(text.data(), text.size(), "
     "YYJSON_READ_ALLOW_BOM); }" + nl + nl + "std::string preset_file_name(const std::string& name) {"),
]
for a, b in reps:
    assert t.count(a) == 1, a[:60]
    t = t.replace(a, b)
open(p, "w", encoding="utf-8", newline="").write(t)
print("ok")
