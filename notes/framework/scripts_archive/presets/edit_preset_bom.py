# The preset files of the data folder read with a UTF-8 byte-order mark passed over (YYJSON_READ_ALLOW_BOM), in the
# list (list_json) and in a load by file (preset_handle) of gateway/src/preset.cpp, so that a file written by hand in
# an editor that writes the mark is listed and loaded (preset_file_format.md). Run in gateway/src.
p = "preset.cpp"
t = open(p, encoding="utf-8", newline="").read()
reps = [
("        yyjson_doc* fd = yyjson_read(text.data(), text.size(), 0);",
 "        // a file written by hand may begin with a UTF-8 byte-order mark, as some Windows editors write it\n"
 "        yyjson_doc* fd = yyjson_read(text.data(), text.size(), YYJSON_READ_ALLOW_BOM);"),
("            doc = yyjson_read(text.data(), text.size(), 0);",
 "            doc = yyjson_read(text.data(), text.size(), YYJSON_READ_ALLOW_BOM);  // a byte-order mark is passed over"),
]
nl = "\r\n" if "\r\n" in t else "\n"
for a, b in reps:
    a2, b2 = a.replace("\n", nl), b.replace("\n", nl)
    assert t.count(a2) == 1, a
    t = t.replace(a2, b2)
open(p, "w", encoding="utf-8", newline="").write(t)
print("ok")
