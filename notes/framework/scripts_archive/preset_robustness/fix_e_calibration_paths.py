"""Plan Section 147.5, fix E, in gateway/src/calibration.cpp: the calibration folder and the names in it through the
gateway's UTF-8 helpers fs_path and fs_text, and the folder's walk with an error code, so that a name outside the
system's code page (path::string() threw std::system_error on Windows) or a folder that fails while it is read cannot
end the gateway. Each anchor must be found exactly once. Run from the repository's root."""
import sys
from pathlib import Path

P = Path("gateway/src/calibration.cpp")

EDITS = [
    ('#include "modules.h"\n#include "server.h"\n',
     '#include "modules.h"\n#include "record_files.h"  // fs_path, fs_text\n#include "server.h"\n'),
    ('    if (!g_check_folder.empty()) return fs::path(g_check_folder);\n'
     '    return fs::path(record_folder()) / "calibration";\n',
     "    // the folder's text is UTF-8: fs_path takes it whatever the system's code page (framework_plan.md, Section\n"
     "    // 147.5, fix E), where fs::path of the narrow text read it in the code page\n"
     '    if (!g_check_folder.empty()) return fs_path(g_check_folder);\n'
     '    return fs_path(record_folder()) / "calibration";\n'),
    ('    std::string key = dir.string();\n'
     '    for (const auto& ent : fs::directory_iterator(dir, ec)) {\n'
     '        std::string ext = ent.path().extension().string();\n',
     '    std::string key = fs_text(dir);\n'
     "    // names as UTF-8 (fs_text), and the walk with an error code: path::string() threw for a name outside the\n"
     "    // system's code page, and the walk without one for a folder that fails while it is read (fix E)\n"
     '    for (fs::directory_iterator it(dir, ec), end; !ec && it != end; it.increment(ec)) {\n'
     '        const fs::directory_entry& ent = *it;\n'
     '        std::string ext = fs_text(ent.path().extension());\n'),
    ('            key += "\\n" + ent.path().filename().string() + "|"',
     '            key += "\\n" + fs_text(ent.path().filename()) + "|"'),
    ('        std::string a = x.string(), b = y.string();',
     '        std::string a = fs_text(x), b = fs_text(y);'),
    ('            out.push_back(p.stem().string());',
     '            out.push_back(fs_text(p.stem()));'),
    ('filename=\\"" + p.filename().string() + "\\"\\r\\n";',
     'filename=\\"" + fs_text(p.filename()) + "\\"\\r\\n";'),
    ('        std::string ext = it->path().extension().string();',
     '        std::string ext = fs_text(it->path().extension());'),
    ('        e.stem = it->path().stem().string();',
     '        e.stem = fs_text(it->path().stem());'),
    ('    std::string key = dir.string();\n    for (const auto& f : found)',
     '    std::string key = fs_text(dir);\n    for (const auto& f : found)'),
]


def main():
    raw = P.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in EDITS:
        n = s.count(old)
        if n != 1:
            sys.exit(f"anchor found {n} times: {old.splitlines()[0].strip()[:70]}")
        s = s.replace(old, new)
    P.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{P}: {len(EDITS)} edits")


if __name__ == "__main__":
    main()
