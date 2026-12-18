"""crash_report_check.cpp: each dump read back, its exception stream's code (the null write's 0xC0000005 and the
stack overflow's 0xC00000FD) and its thread and module lists present (the minidump layout of minidumpapiset.h:
header, stream directory, MINIDUMP_EXCEPTION_STREAM). Argument: the folder of the sources."""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "gateway/checks/crash_report_check.cpp"
s = p.read_text(encoding="utf-8")


def rep(a, b):
    global s
    assert s.count(a) == 1, a[:70]
    s = s.replace(a, b)


rep("""static void set_dump_folder(const std::string& dir) {""",
    """// A minidump read back (the layout of minidumpapiset.h): the exception stream's code (stream 6; 0 when absent), and
// whether the thread list (3) and the module list (4) are there.
struct DumpRead {
    unsigned code = 0;
    bool threads = false, modules = false;
};

static DumpRead read_dump(const std::filesystem::path& path) {
    DumpRead d;
    std::ifstream in(path, std::ios::binary);
    std::string b((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
    auto u32 = [&b](size_t at) {
        uint32_t v = 0;
        if (at + 4 <= b.size()) std::memcpy(&v, b.data() + at, 4);
        return v;
    };
    if (b.size() < 32 || b.compare(0, 4, "MDMP") != 0) return d;
    const uint32_t streams = u32(8), dir = u32(12);
    for (uint32_t i = 0; i < streams; ++i) {
        const uint32_t type = u32(dir + 12 * i), rva = u32(dir + 12 * i + 8);
        if (type == 6) d.code = u32(rva + 8);  // ThreadId, alignment, then the EXCEPTION record's code
        if (type == 3) d.threads = u32(rva) > 0;
        if (type == 4) d.modules = u32(rva) > 0;
    }
    return d;
}

static void set_dump_folder(const std::string& dir) {""")
rep("""    int dump_files = 0;
    bool dumps_valid = true;
    uintmax_t largest = 0;""", """    int dump_files = 0;
    bool dumps_valid = true, codes_null = false, codes_overflow = false, lists = true;
    uintmax_t largest = 0;""")
rep("""        largest = std::max<uintmax_t>(largest, fs::file_size(it->path(), ec));
    }""", """        largest = std::max<uintmax_t>(largest, fs::file_size(it->path(), ec));
        const DumpRead d = read_dump(it->path());
        codes_null = codes_null || d.code == 0xC0000005u;
        codes_overflow = codes_overflow || d.code == 0xC00000FDu;
        lists = lists && d.threads && d.modules;
    }""")
rep("""    std::snprintf(code, sizeof(code), "0x%X, 0x%X", static_cast<unsigned>(crash_dumped.status),""",
    """    check("dump: read back, one holds the null write (0xC0000005) and one the stack overflow (0xC00000FD), each with "
          "its threads and modules", codes_null && codes_overflow && lists, "");
    std::snprintf(code, sizeof(code), "0x%X, 0x%X", static_cast<unsigned>(crash_dumped.status),""")
rep("#include <fstream>\n", "#include <fstream>\n#include <iterator>\n")
rep("#include <cstdio>\n", "#include <cstdint>\n#include <cstdio>\n")
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
