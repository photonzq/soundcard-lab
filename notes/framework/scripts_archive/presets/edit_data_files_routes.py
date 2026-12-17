# The routes of the user's files of the data folder registered in files_init, and the Files page's message action
# delete_file, in gateway/src/files.cpp (framework_plan.md, Section 86.18); the route handlers themselves were written
# in the editor. Run in gateway/src.
p = "files.cpp"
t = open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in t else "\n"
reps = [
    ("    server_route(\"/api/download/snapshots\", files_download_route);" + nl + "}",
     "    server_route(\"/api/download/snapshots\", files_download_route);" + nl +
     "    // the user's files of the data folder (framework_plan.md, Section 86.18)" + nl +
     "    server_route(\"/api/data/files$\", data_files_route);" + nl +
     "    server_route(\"/api/data/file/\", data_file_route);" + nl +
     "    server_route(\"/api/data/upload$\", data_upload_route);" + nl + "}"),
    ("        else record_web_folder_say(\"Deleted snapshot \" + py_str(name) + \".\", false);" + nl + "    }",
     "        else record_web_folder_say(\"Deleted snapshot \" + py_str(name) + \".\", false);" + nl +
     "    } else if (action == \"delete_file\") {  // one of the user's files (plan Section 86.18), by its relative name" + nl +
     "        yyjson_val* name = mget(m, \"name\");" + nl +
     "        const std::string rel = name && yyjson_is_str(name) ? std::string(yyjson_get_str(name)) : \"\";" + nl +
     "        if (!delete_data_file(folder(), rel, &error)) record_web_folder_say(error, true);" + nl +
     "        else record_web_folder_say(\"Deleted \" + rel + \".\", false);" + nl + "    }"),
]
for a, b in reps:
    assert t.count(a) == 1, a[:60]
    t = t.replace(a, b)
open(p, "w", encoding="utf-8", newline="").write(t)
print("ok")
