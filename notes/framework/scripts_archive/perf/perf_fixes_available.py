"""The state goes out when the traces the Files page offers change (files.available), looked at five times a second.
Before the performance fixes the folder scan sent the state twice a second for nothing, which kept files.available
fresh by chance; once it went only on a real change, files_live_check found the list stale: a spectrum restarted by
new settings went "offered, withdrawn, offered" between two states, so a snapshot taken on the old list missed the
spectrum, and a trace the state did not list was served. Adds files_available_changed() to files.cpp, after its unnamed namespace (declared in
modules.h) and calls it from the gateway's loop. Exact text replacements in each file's own line endings.
Run from the repository root:

    python notes/framework/scripts_archive/perf/perf_fixes_available.py
"""
import sys

EDITS = {
    "gateway/src/files.cpp": [
        ("bool files_handle(const char* kind, const Msg* m) {\n",
         "// Whether the traces offered (files.available) changed since the last call: the state then goes out at once, so\n"
         "// that the Files page offers what the gateway has (performance_review.md, After the first five fixes).\n"
         "bool files_available_changed() {\n"
         "    static std::vector<std::string> last;\n"
         "    std::vector<std::string> now = traces_available();\n"
         "    if (now == last) return false;\n"
         "    last = std::move(now);\n"
         "    return true;\n"
         "}\n"
         "\n"
         "bool files_handle(const char* kind, const Msg* m) {\n"),
    ],
    "gateway/src/modules.h": [
        ("void files_state(yyjson_mut_doc* d, yyjson_mut_val* m);\n",
         "void files_state(yyjson_mut_doc* d, yyjson_mut_val* m);\n"
         "// whether the traces offered (files.available) changed since the last call; the loop then sends the state\n"
         "bool files_available_changed();\n"),
    ],
    "gateway/src/gw_core.cpp": [
        ("    double t_retry = 0, t_state = 0, t_readout = 0, t_check = 0, t_sources = 0;\n",
         "    double t_retry = 0, t_state = 0, t_readout = 0, t_check = 0, t_sources = 0, t_avail = 0;\n"),
        ("        record_tick(t);\n"
         "        if (page_count() > 0 && (G->state_dirty || t >= t_state)) {\n",
         "        record_tick(t);\n"
         "        // the traces offered changed (a result arrived, or a restart withdrew one): the state at once\n"
         "        if (page_count() > 0 && t >= t_avail) {\n"
         "            t_avail = t + 0.2;\n"
         "            if (files_available_changed()) G->state_dirty = true;\n"
         "        }\n"
         "        if (page_count() > 0 && (G->state_dirty || t >= t_state)) {\n"),
    ],
}


def main():
    texts = {}
    for path, edits in EDITS.items():
        t = open(path, encoding="utf-8", newline="").read()
        eol = "\r\n" if "\r\n" in t else "\n"
        for old, new in edits:
            old, new = old.replace("\n", eol), new.replace("\n", eol)
            if t.count(old) != 1:
                sys.exit(f"{path}: {t.count(old)} matches of {old[:80]!r}; nothing written")
            t = t.replace(old, new)
        texts[path] = t
    for path, t in texts.items():
        open(path, "w", encoding="utf-8", newline="").write(t)
        print(f"{path}: {len(EDITS[path])} edits")


if __name__ == "__main__":
    main()
