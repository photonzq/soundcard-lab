"""One-off edit after edit_files_upload.py: three lines of gateway/src/files.cpp over 120 characters wrapped, the code
unchanged. Argument: the repository root.
"""
import os
import sys

p = os.path.join(sys.argv[1], "gateway", "src", "files.cpp")
t = open(p, encoding="utf-8", newline="").read()
crlf = "\r\n" in t
t = t.replace("\r\n", "\n")
pairs = [
    ('''        const std::string too_large = "Not uploaded: the file is too large for a preset, a calibration file or a fixture "
                                      "calibration set (16 MB at most).";''',
     '''        const std::string too_large =
            "Not uploaded: the file is too large for a preset, a calibration file or a fixture calibration set (16 MB "
            "at most).";'''),
    ('''            json_reply(conn, 409, false, rel + " exists in the data folder; upload again to replace it.", rel, -1, true);''',
     '''            json_reply(conn, 409, false, rel + " exists in the data folder; upload again to replace it.", rel, -1,
                       true);'''),
    ('''        gw_log("uploaded to the data folder: %s (%llu bytes)", rel.c_str(), static_cast<unsigned long long>(text.size()));''',
     '''        gw_log("uploaded to the data folder: %s (%llu bytes)", rel.c_str(),
               static_cast<unsigned long long>(text.size()));'''),
]
for a, b in pairs:
    if t.count(a) != 1:
        sys.exit(f"expected one of {a[:60]!r}")
    t = t.replace(a, b)
if crlf:
    t = t.replace("\n", "\r\n")
open(p, "w", encoding="utf-8", newline="").write(t)
print("wrapped")
