# A played file and a table read from the data folder named relative to it, subfolders included (framework_plan.md,
# Section 86.18): stream_resolve and the table route's folder mode in gateway/src/generator.cpp call rec_data_file
# (record_files.cpp) in place of their own rule of a bare name. Run in gateway/src.
p = "generator.cpp"
t = open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in t else "\n"
reps = [
    ("// The file a row names, resolved: a data-folder file (no folder in its name) or an upload. Empty with a reason if not.",
     "// The file a row names, resolved: a file of the data folder, its name relative to it (\"speech.wav\", \"sounds/speech.wav\";"
     + nl + "// rec_data_file), or an upload. Empty with a reason if not."),
    ("    if (file.find('/') != std::string::npos || file.find('\\\\') != std::string::npos || file == \".\" || file == \"..\") {"
     + nl + "        *why = \"a file of the data folder is named without a folder\";" + nl + "        return \"\";" + nl
     + "    }" + nl + "    const std::string path = path_join(record_folder(), file);" + nl + "    if (!path_is_file(path)) {",
     "    const std::string path = rec_data_file(record_folder(), file);" + nl + "    if (path.empty()) {" + nl
     + "        *why = file + \" is not a name inside the data folder\";" + nl + "        return \"\";" + nl + "    }" + nl
     + "    if (!path_is_file(path)) {"),
    ("        const std::string full = rec_local_file(folder, file_param);",
     "        const std::string full = rec_data_file(folder, file_param);  // a subfolder's file too (plan Section 86.18)"),
]
for a, b in reps:
    assert t.count(a) == 1, a[:70]
    t = t.replace(a, b)
open(p, "w", encoding="utf-8", newline="").write(t)
print("ok")
