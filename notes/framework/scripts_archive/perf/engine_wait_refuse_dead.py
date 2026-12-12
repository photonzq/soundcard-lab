"""gateway/src/engine_link.cpp: engine_connect refuses an engine whose process does not run (on Linux a killed engine
leaves its mappings and the directory behind, and the gateway attached to them every second, sent its settings into
nothing and let them go again); one process test, process_runs, for that and for engine_same_runs.

    python engine_wait_refuse_dead.py REPOSITORY_ROOT"""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "gateway/src/engine_link.cpp"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
pairs = [
("""// The directory entry under its sequence count (interfaces.md, Section 3); false while a writer keeps it busy.""",
 """// Whether a process of this number runs (on Linux one that belongs to another user counts too).
static bool process_runs(uint32_t pid) {
#ifdef _WIN32
    HANDLE h = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, static_cast<DWORD>(pid));
    if (h == nullptr) return false;
    DWORD code = 0;
    const BOOL ok = GetExitCodeProcess(h, &code);
    CloseHandle(h);
    return ok && code == STILL_ACTIVE;
#else
    return kill(static_cast<pid_t>(pid), 0) == 0 || errno == EPERM;
#endif
}

// The directory entry under its sequence count (interfaces.md, Section 3); false while a writer keeps it busy."""),
("""    e->pid = copy.engine_pid;
    std::string ctl_name = field_text(copy.control_mapping, sizeof(copy.control_mapping));
    e->control_name = ctl_name;""",
 """    e->pid = copy.engine_pid;
    // On Linux a killed engine leaves its mappings and the directory behind (interfaces.md, Section 27.1): they are
    // not an engine to attach to.
    if (!process_runs(e->pid)) {
        std::snprintf(err, errlen, "the engine named in the directory has stopped");
        engine_close(e);
        return nullptr;
    }
    std::string ctl_name = field_text(copy.control_mapping, sizeof(copy.control_mapping));
    e->control_name = ctl_name;"""),
("""#else
    if (kill(static_cast<pid_t>(e->pid), 0) != 0 && errno != EPERM) return false;
#endif""",
 """#else
    if (!process_runs(e->pid)) return false;
#endif"""),
]
for old, new in pairs:
    if new in s:
        continue
    assert s.count(old) == 1, old[:70]
    s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("edited")
