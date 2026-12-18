"""Disarm for a recorder armed on a trigger (recording.md, Section 7.6): rec_disarm in record_files.h/.cpp writes the
file NAME.disarm in the recorder's folder, both read from its status file in the status folder. Argument: the
repository root."""
import sys
from pathlib import Path
root = Path(sys.argv[1])
def edit(rel, pairs):
    p = root / rel
    s = p.read_text(encoding="utf-8")
    for a, b in pairs:
        assert s.count(a) == 1, (rel, a[:70])
        s = s.replace(a, b)
    p.write_text(s, encoding="utf-8", newline="\n")
edit("gateway/src/record_files.h", [
("""void* rec_stop_event_create(uint32_t pid);
bool rec_stop_event_signalled(void* h);
bool rec_stop_event_set(int64_t pid);""",
"""void* rec_stop_event_create(uint32_t pid);
bool rec_stop_event_signalled(void* h);
bool rec_stop_event_set(int64_t pid);
// Disarm a recorder armed on a trigger (recording.md, Section 7.6): the file NAME.disarm in its folder, both read from
// its status file in the status folder, which the recorder looks for at every poll (on Windows and on Linux alike).
// False, with the reason in *err, when no recorder of that process is registered or the file cannot be written.
bool rec_disarm(int64_t pid, std::string* err);"""),
])
edit("gateway/src/record_files.cpp", [
("""std::string recorder_default_dir() { return path_join(home_dir(), "soundcard-recordings"); }
""",
"""std::string recorder_default_dir() { return path_join(home_dir(), "soundcard-recordings"); }

bool rec_disarm(int64_t pid, std::string* err) {
    const auto doc = pid > 0 ? rec_read_json(path_join(recorder_registry(), std::to_string(pid) + ".json"))
                             : RecordJson(nullptr, yyjson_doc_free);
    yyjson_val* root = yyjson_doc_get_root(doc.get());
    const char* dir = yyjson_get_str(yyjson_obj_get(root, "dir"));
    const char* name = yyjson_get_str(yyjson_obj_get(root, "name"));
    if (dir == nullptr || name == nullptr || !rec_valid_name(name)) {
        *err = "no recorder with process " + std::to_string(pid);
        return false;
    }
    return write_text(path_join(dir, std::string(name) + ".disarm"), "disarm\\n", err);
}
"""),
])
print("ok")
