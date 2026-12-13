"""Saving to disk opt-in, off by default, for the lock-in history and the Meters trend's log (framework_plan.md,
Section 56).

lockin_disk: a `recording` switch, off at the start; lkd_add writes nothing while it is off; lkd_set_recording writes
the block being gathered when saving stops. files.cpp: files_lockin_history_record, and the state's history_recording
and history_recent (the frames of the memory ring, which Save CSV gives while nothing is recorded). lockin.cpp and
wiring.cpp: the page's history_record through a hook. meters_log and meters.cpp: the same for the Meters log
(log_record, meters_log.recording).

Run from the repository's root:  python notes/framework/scripts_archive/recording_optin/gateway_recording.py
"""
from pathlib import Path

SRC = Path(__file__).resolve().parents[4] / "gateway" / "src"


def edit(name, pairs):
    p = SRC / name
    s = p.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in pairs:
        old, new = old.replace("\n", nl), new.replace("\n", nl)
        assert s.count(old) == 1, (name, old[:80])
        s = s.replace(old, new)
    p.write_bytes(s.encode("utf-8"))
    print("edited", name)


edit("lockin_disk.h", [
    ("""    bool enabled = false;      // off in the check programs unless they switch it on (files_lockin_disk_enable)""",
     """    bool enabled = false;      // off in the check programs unless they switch it on (files_lockin_disk_enable)
    bool recording = false;    // the page's Start saving / Stop saving, off at the start (plan Section 56)"""),
    ("""void lkd_clear(LockinDisk* h);""",
     """void lkd_clear(LockinDisk* h);
// Start or stop saving (plan Section 56). Stopping writes the block being gathered and keeps the files for Save CSV;
// starting again appends to them, a gap in the indices where the stream ran unsaved, unless the rules above start the
// history again (a new capture, another index rate, another folder).
void lkd_set_recording(LockinDisk* h, bool on);"""),
])
edit("lockin_disk.cpp", [
    ("""    if (!h->enabled || frames == 0 || folder.empty() || step < 1 || !(rate > 0.0) || !(index_rate >= 0.0)) return;""",
     """    if (!h->enabled || !h->recording || frames == 0 || folder.empty() || step < 1 || !(rate > 0.0) ||
        !(index_rate >= 0.0))
        return;"""),
    ("""void lkd_clear(LockinDisk* h) {""",
     """void lkd_set_recording(LockinDisk* h, bool on) {
    if (h->recording && !on) {
        flush_pending(h);
        if (h->cur != nullptr) std::fflush(h->cur);
    }
    h->recording = on;
}

void lkd_clear(LockinDisk* h) {"""),
])
edit("files.h", [
    ("""void files_lockin_disk_enable(bool on);""",
     """void files_lockin_disk_enable(bool on);
// The Lock-in page's Start saving / Stop saving: the history written to disk or not (plan Section 56).
void files_lockin_history_record(bool on);"""),
])
edit("files.cpp", [
    ("""void files_lockin_disk_enable(bool on) { g_lockin_disk.enabled = on; }""",
     """void files_lockin_disk_enable(bool on) { g_lockin_disk.enabled = on; }

void files_lockin_history_record(bool on) { lkd_set_recording(&g_lockin_disk, on); }"""),
    ("""    jset_str(d, lockin, "history_error", failed ? k.error + "; Save CSV gives the last 10 minutes, kept in memory" : "");
}""",
     """    jset_str(d, lockin, "history_error", failed ? k.error + "; Save CSV gives the last 10 minutes, kept in memory" : "");
    // saving is the page's choice, off at the start; while nothing is recorded Save CSV gives the memory ring's frames
    jset_bool(d, lockin, "history_recording", k.recording);
    jset_val(d, lockin, "history_recent", yyjson_mut_uint(d, g_lockin_history.n));
}"""),
])
edit("lockin.h", [
    ("""// clear: the Lock-in page's Clear CSV, after its question (plan Section 54).
typedef void (*LockinHistoryClear)();
void lockin_set_history_hooks(LockinHistoryAdd add, LockinHistorySeconds set_seconds,
                              LockinHistoryClear clear = nullptr);""",
     """// clear: the Lock-in page's Clear CSV, after its question (plan Section 54); record: its Start saving / Stop saving
// (plan Section 56).
typedef void (*LockinHistoryClear)();
typedef void (*LockinHistoryRecord)(bool on);
void lockin_set_history_hooks(LockinHistoryAdd add, LockinHistorySeconds set_seconds,
                              LockinHistoryClear clear = nullptr, LockinHistoryRecord record = nullptr);"""),
])
edit("lockin.cpp", [
    ("""static LockinHistoryClear g_history_clear = nullptr;""",
     """static LockinHistoryClear g_history_clear = nullptr;
static LockinHistoryRecord g_history_record = nullptr;"""),
    ("""void lockin_set_history_hooks(LockinHistoryAdd add, LockinHistorySeconds set_seconds, LockinHistoryClear clear) {""",
     """void lockin_set_history_hooks(LockinHistoryAdd add, LockinHistorySeconds set_seconds, LockinHistoryClear clear,
                              LockinHistoryRecord record) {
    g_history_record = record;"""),
    ("""    if (mbool(m, "history_clear", false) && g_history_clear != nullptr) g_history_clear();""",
     """    if (mbool(m, "history_clear", false) && g_history_clear != nullptr) g_history_clear();
    // the page's Start saving / Stop saving (plan Section 56)
    if (mhas(m, "history_record") && g_history_record != nullptr) g_history_record(mbool(m, "history_record", false));"""),
])
edit("wiring.cpp", [
    ("""    lockin_set_history_hooks(files_lockin_history_add, files_lockin_history_seconds, files_lockin_history_clear);""",
     """    lockin_set_history_hooks(files_lockin_history_add, files_lockin_history_seconds, files_lockin_history_clear,
                             files_lockin_history_record);"""),
])
edit("meters_log.h", [
    ("""    bool enabled = false;      // off in the check programs unless they switch it on""",
     """    bool enabled = false;      // off in the check programs unless they switch it on
    bool recording = false;    // the page's Start saving / Stop saving, off at the start (plan Section 56)"""),
    ("""void mlog_clear(MetersLog* h);""",
     """void mlog_clear(MetersLog* h);
// Start or stop saving (plan Section 56): stopping writes the records gathered and keeps the files for Save CSV;
// starting again appends to them, a gap in the times where nothing was saved.
void mlog_set_recording(MetersLog* h, bool on);"""),
])
edit("meters_log.cpp", [
    ("""    if (!h->enabled || folder.empty() || h->page_keys.empty()) return;""",
     """    if (!h->enabled || !h->recording || folder.empty() || h->page_keys.empty()) return;"""),
    ("""void mlog_clear(MetersLog* h) {""",
     """void mlog_set_recording(MetersLog* h, bool on) {
    if (h->recording && !on) {
        flush_pending(h);
        if (h->cur != nullptr) std::fflush(h->cur);
    }
    h->recording = on;
}

void mlog_clear(MetersLog* h) {"""),
])
edit("meters.cpp", [
    ("""    if (mbool(m, "log_clear", false)) {
        mlog_clear(&g_mlog);
        any = true;
    }""",
     """    if (mbool(m, "log_clear", false)) {
        mlog_clear(&g_mlog);
        any = true;
    }
    if (mhas(m, "log_record")) {  // the page's Start saving / Stop saving (plan Section 56)
        mlog_set_recording(&g_mlog, mbool(m, "log_record", false));
        any = true;
    }"""),
    ("""        jset_str(d, lg, "error", g_mlog.error);""",
     """        jset_str(d, lg, "error", g_mlog.error);
        jset_bool(d, lg, "recording", g_mlog.recording);"""),
])
