"""The lock-in history on disk wired into the gateway (framework_plan.md, Section 54; interfaces.md, Section 8.2).

- files.cpp: g_lockin_disk beside the memory ring (which stays at 10 minutes, for snapshots and as the fallback);
  frames go to both; the length (10 s to 1000 h, 10 h by default) is the disk's; Clear empties both; the state's
  history fields from the disk; /api/trace/lockin_stream.csv written from the disk as it is read, with the header of
  the memory trace's kind; the trace offered while either holds frames.
- files.h: files_lockin_history_add with the demodulators' mask, files_lockin_history_clear, files_lockin_disk_enable.
- lockin.h / lockin.cpp: the hook passes the mask of the demodulators on (the engine's snapshot, else the settings),
  and the page message's history_clear clears.
- wiring.cpp: the clear hook; main.cpp: the disk history switched on (the check programs leave it off).

Each edit replaces text that must occur exactly once, unless its new text is there already: a second run changes
nothing. The files keep their line ends.

Usage: python gateway_lockin_disk.py <repository root>
"""
import sys
from pathlib import Path

DISK_CSV = r'''
// The lock-in history from disk (lockin_disk.h; plan Section 54), written as it is read: the header as the memory
// trace's (trace_lockin_stream), the columns the demodulators on anywhere in it, then the rows. False when the disk
// holds none (the memory trace is sent then).
static bool lockin_disk_csv(mg_connection* conn, bool head_only) {
    LockinDiskView view;
    Trace t;
    std::vector<int> cols;
    {
        std::lock_guard<std::mutex> lock(G->mu);
        if (!lkd_view(&g_lockin_disk, &view)) return false;
        LockinSnapshot snap;
        const bool have = lockin_snap(&snap);
        for (int j = 0; j < kLockinDemods; ++j)
            if (view.mask & (1u << j)) cols.push_back(j);
        t = trace_new(TRACE_TIME);
        yyjson_mut_doc* d = t.doc.get();
        t.title = "Lock-in history: X and Y of the demodulators that are on, in FS rms; the time is the lock-in frame's "
                  "index divided by the output rate";
        t.unit = "FS rms";
        t.has_x = true;
        for (int j : cols)
            for (int k = 0; k < 2; ++k) t.columns.push_back((k ? "Y" : "X") + std::to_string(j + 1));
        put(&t, "sample_rate", rate_val(d, view.rate));
        put_uint(&t, "frames", view.frames);
        put_real(&t, "history_s", g_lockin_disk.seconds);
        put_int(&t, "first_index", view.first);
        put_int(&t, "last_index", view.last);
        put_str(&t, "kept_in", "files in the data folder");
        if (have) {
            yyjson_mut_val* dm = yyjson_mut_obj(d);
            for (int j : cols) {
                const LockinDemodRow& r = snap.demods[j];
                yyjson_mut_val* o = yyjson_mut_obj(d);
                yyjson_mut_obj_add_real(d, o, "ref_hz", r.ref_hz);
                yyjson_mut_obj_add_real(d, o, "tau", r.tau);
                yyjson_mut_obj_add_sint(d, o, "poles", r.poles);
                yyjson_mut_obj_add_real(d, o, "enbw", r.enbw);
                yyjson_mut_obj_put(dm, yyjson_mut_strcpy(d, std::to_string(j + 1).c_str()), o);
            }
            put(&t, "demodulators", dm);
        } else {
            put_str(&t, "demodulators", "the snapshot was not available");
        }
    }
    std::string head, error;
    if (!trace_csv(t, &head, &error)) head.clear();
    const std::time_t now = std::time(nullptr);
    std::tm tm{};
#ifdef _WIN32
    localtime_s(&tm, &now);
#else
    localtime_r(&now, &tm);
#endif
    char date[20] = {};
    std::strftime(date, sizeof(date), "%Y%m%d-%H%M%S", &tm);
    mg_printf(conn, "HTTP/1.1 200 OK\r\nContent-Type: text/csv; charset=utf-8\r\n%sConnection: close\r\n\r\n",
              attachment(std::string("lockin_stream-") + date + ".csv").c_str());
    if (!head_only && mg_write(conn, head.data(), head.size()) == static_cast<int>(head.size()))
        lkd_write_rows(view, cols, [conn](const std::string& s) {
            return mg_write(conn, s.data(), s.size()) == static_cast<int>(s.size());
        });
    std::lock_guard<std::mutex> lock(G->mu);
    lkd_release(&g_lockin_disk);
    return true;
}

int files_trace_route(mg_connection* conn, void*) {'''

FILES = [
    ('#include "lockin.h"\n', '#include "lockin.h"\n#include "lockin_disk.h"\n'),
    ("StreamHistory g_lockin_history = make_lockin_history();\n",
     "StreamHistory g_lockin_history = make_lockin_history();\n"
     "// the history behind the Lock-in page's Save CSV, on disk (lockin_disk.h; plan Section 54); the memory ring above\n"
     "// keeps the last 10 minutes for the snapshots and for a data folder that cannot be written\n"
     "LockinDisk g_lockin_disk;\n"),
    ("    if (g_lockin_history.n) out.insert(\"lockin_stream\");\n",
     "    if (g_lockin_history.n || lkd_frames(&g_lockin_disk) > 0) out.insert(\"lockin_stream\");\n"),
    ("int files_trace_route(mg_connection* conn, void*) {", DISK_CSV.lstrip("\n")),
    ("    const std::string key(uri.substr(prefix.size(), uri.size() - prefix.size() - suffix.size()));\n",
     "    const std::string key(uri.substr(prefix.size(), uri.size() - prefix.size() - suffix.size()));\n"
     "    if (key == \"lockin_stream\" && lockin_disk_csv(conn, std::strcmp(request->request_method, \"HEAD\") == 0))\n"
     "        return 200;\n"),
    ("void files_lockin_history_add(uint64_t first, double rate, const float* data, uint64_t frames, uint32_t channels) {\n"
     "    stream_history_add(&g_lockin_history, static_cast<int64_t>(first), rate, data, frames, channels);\n}\n",
     "void files_lockin_history_add(uint64_t first, double rate, const float* data, uint64_t frames, uint32_t channels,\n"
     "                              uint32_t mask) {\n"
     "    stream_history_add(&g_lockin_history, static_cast<int64_t>(first), rate, data, frames, channels);\n"
     "    lkd_add(&g_lockin_disk, folder(), static_cast<int64_t>(first), rate, data, frames, channels, mask);\n}\n\n"
     "void files_lockin_history_clear() {\n"
     "    g_lockin_history = make_lockin_history();\n"
     "    lkd_clear(&g_lockin_disk);\n}\n\n"
     "void files_lockin_disk_enable(bool on) { g_lockin_disk.enabled = on; }\n"),
    ("void files_lockin_history_seconds(double seconds) {\n"
     "    if (std::isnan(seconds)) seconds = g_lockin_history.seconds;\n"
     "    stream_history_set_seconds(&g_lockin_history,\n"
     "                               std::min(std::max(seconds, kLockinHistoryMinSeconds), kLockinHistoryMaxSeconds));\n}\n",
     "void files_lockin_history_seconds(double seconds) {\n"
     "    if (!g_lockin_disk.enabled) {  // the memory ring only (the check programs): its length, 10 s to 1 h, as before\n"
     "        if (std::isnan(seconds)) seconds = g_lockin_history.seconds;\n"
     "        stream_history_set_seconds(&g_lockin_history,\n"
     "                                   std::min(std::max(seconds, kLockinHistoryMinSeconds), kLockinHistoryMaxSeconds));\n"
     "        return;\n"
     "    }\n"
     "    // the length of the history on disk, 10 s to 1000 h; the memory ring keeps its 10 minutes (plan Section 54)\n"
     "    if (std::isnan(seconds)) seconds = g_lockin_disk.seconds;\n"
     "    lkd_set_seconds(&g_lockin_disk, std::min(std::max(seconds, kLockinHistoryMinSeconds), kLockinDiskMaxSeconds));\n}\n"),
    ("void files_lockin_history_state(yyjson_mut_doc* d, yyjson_mut_val* lockin) {\n"
     "    const StreamHistory& h = g_lockin_history;\n"
     "    jset_num(d, lockin, \"history_s\", h.seconds);\n"
     "    jset_val(d, lockin, \"history_frames\", yyjson_mut_uint(d, h.capacity));\n"
     "    jset_val(d, lockin, \"history_kept\", yyjson_mut_uint(d, h.n));\n"
     "    jset_bool(d, lockin, \"history_capped\",\n"
     "              h.rate != 0.0 && static_cast<double>(h.capacity) < std::nearbyint(h.seconds * h.rate));\n}\n",
     "void files_lockin_history_state(yyjson_mut_doc* d, yyjson_mut_val* lockin) {\n"
     "    if (!g_lockin_disk.enabled) {  // the memory ring only (the check programs)\n"
     "        const StreamHistory& h = g_lockin_history;\n"
     "        jset_num(d, lockin, \"history_s\", h.seconds);\n"
     "        jset_val(d, lockin, \"history_frames\", yyjson_mut_uint(d, h.capacity));\n"
     "        jset_val(d, lockin, \"history_kept\", yyjson_mut_uint(d, h.n));\n"
     "        jset_bool(d, lockin, \"history_capped\",\n"
     "                  h.rate != 0.0 && static_cast<double>(h.capacity) < std::nearbyint(h.seconds * h.rate));\n"
     "        return;\n"
     "    }\n"
     "    // the history on disk (plan Section 54): the length, the frames it holds at the rate, those kept, the bytes, and\n"
     "    // why it is not being written; then Save CSV gives the memory ring's last 10 minutes\n"
     "    const LockinDisk& k = g_lockin_disk;\n"
     "    jset_num(d, lockin, \"history_s\", k.seconds);\n"
     "    const double room = k.rate > 0.0 ? std::nearbyint(k.seconds * k.rate) : 0.0;\n"
     "    jset_val(d, lockin, \"history_frames\", yyjson_mut_uint(d, static_cast<uint64_t>(room)));\n"
     "    const bool failed = !k.error.empty();\n"
     "    jset_val(d, lockin, \"history_kept\", yyjson_mut_uint(d, failed ? g_lockin_history.n : lkd_frames(&k)));\n"
     "    jset_bool(d, lockin, \"history_capped\", failed);\n"
     "    jset_val(d, lockin, \"history_bytes\", yyjson_mut_uint(d, lkd_bytes(&k)));\n"
     "    jset_str(d, lockin, \"history_error\", failed ? k.error + \"; Save CSV gives the last 10 minutes, kept in memory\" : \"\");\n}\n"),
]

FILES_H = [
    ("void files_lockin_history_add(uint64_t first, double rate, const float* data, uint64_t frames, uint32_t channels);\n",
     "void files_lockin_history_add(uint64_t first, double rate, const float* data, uint64_t frames, uint32_t channels,\n"
     "                              uint32_t mask);\n"
     "// Clear the history behind Save CSV, on disk and in memory (the Lock-in page's Clear CSV; plan Section 54).\n"
     "void files_lockin_history_clear();\n"
     "// The history on disk on or off (the gateway program switches it on; the check programs leave it off).\n"
     "void files_lockin_disk_enable(bool on);\n"),
]

DATA_H = [
    ("constexpr double kLockinHistoryMaxSeconds = 3600.0;\n",
     "constexpr double kLockinHistoryMaxSeconds = 3600.0;\n"
     "constexpr double kLockinDiskMaxSeconds = 3600000.0;  // the history on disk: 1000 h at most, 10 h by default\n"),
]

LOCKIN_H = [
    ("typedef void (*LockinHistoryAdd)(uint64_t first, double rate, const float* data, uint64_t frames, uint32_t channels);\n"
     "typedef void (*LockinHistorySeconds)(double seconds);\n"
     "void lockin_set_history_hooks(LockinHistoryAdd add, LockinHistorySeconds set_seconds);\n",
     "// mask: the demodulators on, bit j for demodulator j + 1; clear: the page's Clear CSV (plan Section 54).\n"
     "typedef void (*LockinHistoryAdd)(uint64_t first, double rate, const float* data, uint64_t frames, uint32_t channels,\n"
     "                                 uint32_t mask);\n"
     "typedef void (*LockinHistorySeconds)(double seconds);\n"
     "typedef void (*LockinHistoryClear)();\n"
     "void lockin_set_history_hooks(LockinHistoryAdd add, LockinHistorySeconds set_seconds,\n"
     "                              LockinHistoryClear clear = nullptr);\n"),
]

LOCKIN_CPP = [
    ("static LockinHistorySeconds g_history_seconds = nullptr;\n",
     "static LockinHistorySeconds g_history_seconds = nullptr;\nstatic LockinHistoryClear g_history_clear = nullptr;\n"),
    ("void lockin_set_history_hooks(LockinHistoryAdd add, LockinHistorySeconds set_seconds) {\n"
     "    g_history_add = add;\n    g_history_seconds = set_seconds;\n}\n",
     "void lockin_set_history_hooks(LockinHistoryAdd add, LockinHistorySeconds set_seconds, LockinHistoryClear clear) {\n"
     "    g_history_add = add;\n    g_history_seconds = set_seconds;\n    g_history_clear = clear;\n}\n"),
    ("    if (mhas(m, \"history_s\") && g_history_seconds != nullptr) g_history_seconds(vnum(mget(m, \"history_s\"), NAN));\n",
     "    if (mhas(m, \"history_s\") && g_history_seconds != nullptr) g_history_seconds(vnum(mget(m, \"history_s\"), NAN));\n"
     "    // the page's Clear CSV, after its question (plan Section 54)\n"
     "    if (mbool(m, \"history_clear\", false) && g_history_clear != nullptr) g_history_clear();\n"),
    ("    if (g_history_add != nullptr) g_history_add(first, rate, g_reader_buf.data(), frames, ch);\n",
     "    if (g_history_add != nullptr) {\n"
     "        // the demodulators on: the engine's snapshot, else the settings (plan Section 54)\n"
     "        uint32_t mask = 0;\n"
     "        for (int j = 0; j < kLockinDemods; ++j) {\n"
     "            yyjson_mut_val* c = cfg_rec(\"demods\", j);\n"
     "            if (g_have_snap ? g_snap.demods[j].enabled : (c != nullptr && jbool(c, \"on\", false))) mask |= 1u << j;\n"
     "        }\n"
     "        g_history_add(first, rate, g_reader_buf.data(), frames, ch, mask);\n"
     "    }\n"),
]

WIRING = [
    ("    lockin_set_history_hooks(files_lockin_history_add, files_lockin_history_seconds);\n",
     "    lockin_set_history_hooks(files_lockin_history_add, files_lockin_history_seconds, files_lockin_history_clear);\n"),
]

MAIN = [
    ("    gw_init(fps);\n",
     "    gw_init(fps);\n"
     "    files_lockin_disk_enable(true);  // the lock-in history behind Save CSV on disk (plan Section 54)\n"),
]


def edit(path, edits):
    raw = path.read_text(encoding="utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    done = 0
    for old, new in edits:
        if new in s:
            continue
        if s.count(old) != 1:
            sys.exit(f"{path.name}: {s.count(old)} places for {old[:70]!r}; stopped")
        s = s.replace(old, new)
        done += 1
    if done:
        path.write_text(s.replace("\n", "\r\n") if crlf else s, encoding="utf-8", newline="")
    print(f"{path.name}: {done} edits")


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    src = Path(sys.argv[1]) / "gateway/src"
    edit(src / "files.cpp", FILES)
    edit(src / "files.h", FILES_H)
    edit(src / "files_data.h", DATA_H)
    edit(src / "lockin.h", LOCKIN_H)
    edit(src / "lockin.cpp", LOCKIN_CPP)
    edit(src / "wiring.cpp", WIRING)
    edit(src / "main.cpp", MAIN)


if __name__ == "__main__":
    main()
