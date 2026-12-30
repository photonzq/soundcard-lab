"""The gateway's six uses of C++'s file and string streams (<fstream>, <sstream>) written with C's stdio and strings
(gateway/src/file_io.h; plan Section 178.8): calibration.cpp, impedance.cpp, record.cpp, record_hdf5.cpp,
record_zip.cpp and ts_params.cpp. Each replacement must match exactly once.

    python edit_stdio.py <repository root>
"""
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1]) / "gateway" / "src"


def edit(name, reps):
    p = ROOT / name
    s = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in s
    s = s.replace("\r\n", "\n")
    for a, b in reps:
        if s.count(a) != 1:
            raise SystemExit(f"{name}: {s.count(a)} matches for {a[:70]!r}")
        s = s.replace(a, b)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    for i, line in enumerate(s.split("\n"), 1):
        if len(line) > 120:
            print(name, "long", i, len(line))


edit("calibration.cpp", [
    ("#include <filesystem>\n#include <fstream>\n#include <limits>\n#include <map>\n#include <sstream>\n#include <string>\n",
     "#include <filesystem>\n#include <limits>\n#include <map>\n#include <string>\n"),
    ("#include \"file_time.h\"\n", "#include \"file_io.h\"  // read_whole_file, write_whole_file\n#include \"file_time.h\"\n"),
    ("bool read_file_text(const fs::path& p, std::string* out) {\n"
     "    std::ifstream ifs(p, std::ios::binary);\n"
     "    if (!ifs) return false;\n"
     "    std::ostringstream ss;\n"
     "    ss << ifs.rdbuf();\n"
     "    *out = ss.str();\n"
     "    return true;\n"
     "}\n",
     "bool read_file_text(const fs::path& p, std::string* out) { return read_whole_file(p, out); }\n"),
    ("    fs::create_directories(p.parent_path(), ec);\n"
     "    std::ofstream ofs(p, std::ios::binary | std::ios::trunc);\n"
     "    if (!ofs) return false;\n"
     "    ofs.write(text.data(), static_cast<std::streamsize>(text.size()));\n"
     "    return ofs.good();\n",
     "    fs::create_directories(p.parent_path(), ec);\n"
     "    return write_whole_file(p, text);\n"),
])

edit("impedance.cpp", [
    ("#include <filesystem>\n#include <fstream>\n#include <limits>\n#include <sstream>\n",
     "#include <filesystem>\n#include <limits>\n"),
    ("#include \"file_time.h\"\n", "#include \"file_io.h\"  // read_whole_file, write_whole_file\n#include \"file_time.h\"\n"),
    ("static bool read_file(const std::string& path, std::string* out) {\n"
     "    std::ifstream in(fs_path(path), std::ios::binary);\n"
     "    if (!in) return fail(\"the file \" + path_name(path) + \" could not be read\");\n"
     "    std::ostringstream ss;\n"
     "    ss << in.rdbuf();\n"
     "    *out = ss.str();\n"
     "    return true;\n"
     "}\n",
     "static bool read_file(const std::string& path, std::string* out) {\n"
     "    if (!read_whole_file(fs_path(path), out)) return fail(\"the file \" + path_name(path) + \" could not be read\");\n"
     "    return true;\n"
     "}\n"),
    ("    std::ofstream out(fs_path(path), std::ios::binary | std::ios::trunc);\n"
     "    if (!out) return fail(\"the file \" + path_name(path) + \" could not be written in the data folder\");\n"
     "    out << text;\n"
     "    out.close();\n"
     "    if (!out) return fail(\"the file \" + path_name(path) + \" could not be written in full\");\n"
     "    return true;\n",
     "    bool opened = false;\n"
     "    if (write_whole_file(fs_path(path), text, &opened)) return true;\n"
     "    if (!opened) return fail(\"the file \" + path_name(path) + \" could not be written in the data folder\");\n"
     "    return fail(\"the file \" + path_name(path) + \" could not be written in full\");\n"),
    ("        std::ifstream in(p, std::ios::binary);\n"
     "        if (!in) continue;\n"
     "        std::ostringstream ss;\n"
     "        ss << in.rdbuf();\n"
     "        std::string text = ss.str();\n",
     "        std::string text;\n"
     "        if (!read_whole_file(p, &text)) continue;\n"),
    ("        std::ifstream in(f.path, std::ios::binary);\n"
     "        if (!in) continue;\n"
     "        std::ostringstream ss;\n"
     "        ss << in.rdbuf();\n"
     "        const std::string text = ss.str();\n",
     "        std::string text;\n"
     "        if (!read_whole_file(f.path, &text)) continue;\n"),
])

edit("record.cpp", [
    ("#include <cstring>\n#include <fstream>\n#include <iterator>\n#include <map>\n",
     "#include <cstring>\n#include <map>\n"),
    ("#include \"app_recorder.h\"\n", "#include \"app_recorder.h\"\n#include \"file_io.h\"  // fopen_path\n"),
    ("    std::ifstream in(fs_path(path_join(job.folder, job.log)), std::ios::binary | std::ios::ate);\n"
     "    if (!in) return \"\";\n"
     "    const auto end = static_cast<std::streamoff>(in.tellg());\n"
     "    in.seekg(std::max<std::streamoff>(0, end - 16384));\n"
     "    std::string text((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());\n"
     "    return rec_log_reason(text);\n",
     "    FilePtr in(fopen_path(fs_path(path_join(job.folder, job.log)), \"rb\"));\n"
     "    if (!in) return \"\";\n"
     "    // from 16 KiB before the end; a shorter log cannot be sought there, and is read from its start\n"
     "    if (std::fseek(in.get(), -16384, SEEK_END) != 0) std::rewind(in.get());\n"
     "    std::string text(16384, '\\0');\n"
     "    text.resize(std::fread(text.data(), 1, text.size(), in.get()));\n"
     "    return rec_log_reason(text);\n"),
])

edit("record_hdf5.cpp", [
    ("#include <cstddef>\n#include <fstream>\n#include <mutex>\n",
     "#include <cstddef>\n#include <mutex>\n"),
    ("#include \"block_log.h\"\n", "#include \"block_log.h\"\n#include \"file_io.h\"  // fopen_path\n"),
    ("    std::ifstream in(fs_path(source), std::ios::binary);\n"
     "    if (!in) return false;\n",
     "    FilePtr in(fopen_path(fs_path(source), \"rb\"));\n"
     "    if (!in) return false;\n"),
    ("        if (!in.read(buffer.data(), static_cast<std::streamsize>(n * frame_bytes)) ||\n",
     "        if (std::fread(buffer.data(), 1, static_cast<size_t>(n) * frame_bytes, in.get()) !=\n"
     "                static_cast<size_t>(n) * frame_bytes ||\n"),
])

edit("record_zip.cpp", [
    ("#include <array>\n#include <fstream>\n", "#include <array>\n"),
    ("#include \"civetweb.h\"\n", "#include \"civetweb.h\"\n#include \"file_io.h\"  // fopen_path\n"),
    ("        std::ifstream in(f.path, std::ios::binary);\n",
     "        FilePtr in(fopen_path(f.path, \"rb\"));\n"),
    ("            if (!in.read(buffer.data(), static_cast<std::streamsize>(n)) ||\n",
     "            if (std::fread(buffer.data(), 1, n, in.get()) != n ||\n"),
])

edit("ts_params.cpp", [
    ("#include <limits>\n#include <sstream>\n", "#include <limits>\n#include <string>\n"),
    ("    std::ostringstream ss;\n"
     "    const char* nl = \"\\r\\n\";\n"
     "    ss << \"# Thiele-Small loudspeaker parameters\" << nl;\n"
     "    if (!header_note.empty()) ss << \"# \" << header_note << nl;\n"
     "    ss << \"# method: \" << res.method_used\n"
     "       << \"; fit: \" << (res.free_fit.fit_used.empty() ? cfg.fit_mode : res.free_fit.fit_used)\n"
     "       << \"; R_e source: \" << res.free_fit.re_source\n"
     "       << \"; rho_0: \" << fmt_num(pos_finite(cfg.air_density) ? cfg.air_density : kTsAirDensity) << \" kg/m^3\"\n"
     "       << \"; c_0: \" << fmt_num(pos_finite(cfg.sound_speed) ? cfg.sound_speed : kTsSoundSpeed) << \" m/s\" << nl;\n"
     "    for (const std::string& w : res.warnings) ss << \"# warning: \" << w << nl;\n"
     "    ss << \"parameter,value,unit,notes\" << nl;\n",
     "    std::string ss;  // the CSV's text, built as a string (file_io.h: no C++ streams)\n"
     "    const char* nl = \"\\r\\n\";\n"
     "    ss += std::string(\"# Thiele-Small loudspeaker parameters\") + nl;\n"
     "    if (!header_note.empty()) ss += \"# \" + header_note + nl;\n"
     "    ss += \"# method: \" + res.method_used +\n"
     "          \"; fit: \" + (res.free_fit.fit_used.empty() ? cfg.fit_mode : res.free_fit.fit_used) +\n"
     "          \"; R_e source: \" + res.free_fit.re_source +\n"
     "          \"; rho_0: \" + fmt_num(pos_finite(cfg.air_density) ? cfg.air_density : kTsAirDensity) + \" kg/m^3\" +\n"
     "          \"; c_0: \" + fmt_num(pos_finite(cfg.sound_speed) ? cfg.sound_speed : kTsSoundSpeed) + \" m/s\" + nl;\n"
     "    for (const std::string& w : res.warnings) ss += \"# warning: \" + w + nl;\n"
     "    ss += std::string(\"parameter,value,unit,notes\") + nl;\n"),
    ("        ss << name << \",\" << fmt_num(val, \"%.6g\") << \",\" << unit << \",\" << note << nl;\n",
     "        ss += std::string(name) + \",\" + fmt_num(val, \"%.6g\") + \",\" + unit + \",\" + note + nl;\n"),
    ("    return ss.str();\n}\n", "    return ss;\n}\n"),
])
print("ok")
