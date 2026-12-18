"""crash_report_check.cpp: the dump's absence tested by the report's own lines ("crash: dump", "crash: no dump"), not
the word "dump", which the Linux shell prints for every crashed copy ("Segmentation fault (core dumped)"). Argument:
the folder of the sources."""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "gateway/checks/crash_report_check.cpp"
s = p.read_text(encoding="utf-8")
pairs = [
    ("""static void set_dump_folder(const std::string& dir) {""",
     """// Whether a copy's output holds the report's dump line, written or not (the shell's "(core dumped)" is not one).
static bool dump_line(const std::string& out) { return has(out, "crash: dump ") || has(out, "crash: no dump"); }

static void set_dump_folder(const std::string& dir) {"""),
    ("""    check("dump: none without SCM_CRASH_DUMP (the default)", !has(crash.out, "dump") && !has(crash_plain.out, "dump"), "");""",
     """    check("dump: none without SCM_CRASH_DUMP (the default)", !dump_line(crash.out) && !dump_line(crash_plain.out), "");"""),
    ("""          !has(crash_dumped.out, "dump") && dump_files == 0, "");""",
     """          !dump_line(crash_dumped.out) && dump_files == 0, "");"""),
]
for a, b in pairs:
    assert s.count(a) == 1, a[:60]
    s = s.replace(a, b)
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
