"""While the Meters trend's log is being saved, the meters go on without a page (the user's request; framework_plan.md,
Section 56.4): the meter bank stays on, the readout is built for the log's spectrum traces, and the traces of the
last page that closes stay in the log until a page sends its traces again or saving stops.

  gateway/src/meters_log.h, .cpp  kMlogHeldPage: the traces of the last page with trend traces, held when it closes while
                                  saving; a page's own list takes over from them; Stop saving drops them; mlog_wants:
                                  whether saving needs meters messages or readouts (a trace fed by them, saving on);
  gateway/src/meters.cpp, modules.h  meters_wanted: a page shows the meters, or the log needs them; meters_log_wants;
  gateway/src/gw_core.cpp         the readout built while a page asks for it or the log needs it;
  gateway/src/files.cpp           the comment on the meters trace;
  frontend/web/meters.html, .js   the Start saving button's hover text; the harmonics' comment.

Each anchor must occur exactly once; the files' line endings are kept. Argument: the repository root.

    python edit_meters_keep_bank.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()


def edit(rel, pairs):
    path = ROOT / rel
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = t.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: anchor found {n} times: {old[:80]!r}")
        t = t.replace(old, new)
    path.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print(f"{rel}: {len(pairs)} edits")


LOG_H = [
    ("""// sqrt 2 for an rms), the crest factor in dB as 20 log10 of it, NaN where there is none. The bank runs only while a
// page shows the meters (interfaces.md, Section 19.3), so the log has values only then.""",
     """// sqrt 2 for an rms), the crest factor in dB as 20 log10 of it, NaN where there is none. The bank runs while a page
// shows the meters (interfaces.md, Section 19.3), and while saving needs it: the traces of the last page that closes
// while saving stay, held under kMlogHeldPage, until a page sends its traces again or saving stops, and the gateway
// keeps the bank and the readout going for them (framework_plan.md, Section 56.4)."""),
    ("""void mlog_set_page_traces(MetersLog* h, int page, const std::vector<MlogTrace>& traces);
void mlog_page_closed(MetersLog* h, int page);""",
     """void mlog_set_page_traces(MetersLog* h, int page, const std::vector<MlogTrace>& traces);
// A page closed: its traces leave the union, except those of the last page with trend traces while saving, which stay
// under kMlogHeldPage (Section 56.4).
void mlog_page_closed(MetersLog* h, int page);
constexpr int kMlogHeldPage = -1;  // the page number of the traces held for a closed page; no page has it
// Whether saving needs the messages of `source` ("meters": the meters messages; "readout": the readouts): saving is on
// and a trace logged now (a page's, or held) takes its values from them (Section 56.4).
bool mlog_wants(const MetersLog* h, const char* source);"""),
]

LOG_CPP = [
    ("""void mlog_set_page_traces(MetersLog* h, int page, const std::vector<MlogTrace>& traces) {
    std::vector<std::string> keys;""", """void mlog_set_page_traces(MetersLog* h, int page, const std::vector<MlogTrace>& traces) {
    if (page == kMlogHeldPage) return;
    h->page_keys.erase(kMlogHeldPage);  // a page's own list takes over from the traces held for a closed one
    std::vector<std::string> keys;"""),
    ("""void mlog_page_closed(MetersLog* h, int page) { h->page_keys.erase(page); }""",
     """void mlog_page_closed(MetersLog* h, int page) {
    const auto it = h->page_keys.find(page);
    if (it == h->page_keys.end()) return;
    // the last page with trend traces, while saving: its traces stay, held, and are logged on (Section 56.4)
    if (h->recording && h->page_keys.size() == 1) h->page_keys[kMlogHeldPage] = it->second;
    h->page_keys.erase(page);
}

bool mlog_wants(const MetersLog* h, const char* source) {
    if (!h->enabled || !h->recording) return false;
    for (const auto& [page, keys] : h->page_keys)
        for (const std::string& key : keys)
            for (const MlogTrace& tr : h->traces) {
                if (tr.key != key) continue;
                const Reading* r = reading_of(tr.reading);
                if (r != nullptr && feeds(r, source)) return true;
                break;
            }
    return false;
}"""),
    ("""    h->recording = on;
}""", """    h->recording = on;
    if (!on) h->page_keys.erase(kMlogHeldPage);  // nothing more to keep logging for a closed page
}"""),
]

METERS_CPP = [
    ("""static bool meters_wanted() { return g_wanted_hook != nullptr ? g_wanted_hook() : view_wanted(V_METERS); }""",
     """static bool log_keeps_meters();  // with the log, below
// The meters are wanted while a page shows them, or while the trend's log is being saved with a trace they feed, with
// or without a page (framework_plan.md, Section 56.4).
static bool meters_wanted() {
    return (g_wanted_hook != nullptr ? g_wanted_hook() : view_wanted(V_METERS)) || log_keeps_meters();
}"""),
    ("""// The engine runs the weighting filters and time weightings of every sample of every channel while its bank is on,
// whether or not anyone reads them. The gateway switches it off (code 80 with 0) while no page shows the meters view,""",
     """// The engine runs the weighting filters and time weightings of every sample of every channel while its bank is on,
// whether or not anyone reads them. The gateway switches it off (code 80 with 0) while no page shows the meters view
// and the trend's log is not being saved with a trace it feeds (Section 56.4),"""),
    ("""void meters_log_enable(bool on) { g_mlog.enabled = on; }""",
     """void meters_log_enable(bool on) { g_mlog.enabled = on; }
static bool log_keeps_meters() { return mlog_wants(&g_mlog, "meters"); }
bool meters_log_wants(const char* source) { return mlog_wants(&g_mlog, source); }"""),
]

GW_CORE = [
    ("""                    if (view_wanted(V_READOUT) && t >= t_readout) {""",
     """                    // and while the Meters trend's log is being saved with a spectrum or waveform trace, with or
                    // without a page (framework_plan.md, Section 56.4)
                    if ((view_wanted(V_READOUT) || meters_log_wants("readout")) && t >= t_readout) {"""),
]

FILES = [
    ("""    // the meters only while the bank runs: while no page shows them the gateway switches it off, and the slot then""",
     """    // the meters only while the bank runs: while no page shows them and the trend's log is not being saved the gateway
    // switches it off (plan Section 56.4), and the slot then"""),
]

HTML = [
    ("""Stop saving keeps what was written for Save CSV, and Start saving again continues it, with a gap. While nothing is recorded, Save CSV writes the last hour this page holds.\"""",
     """Stop saving keeps what was written for Save CSV, and Start saving again continues it, with a gap. Saving goes on with every page closed: the gateway keeps the meters running for it. While nothing is recorded, Save CSV writes the last hour this page holds.\""""),
]

JS = [
    ("""// The setting goes to the gateway, which has the engine compute them only while a Meters page is open with it on.""",
     """// The setting goes to the gateway, which has the engine compute them only while a Meters page is open with it on, or
// while the trend's log is being saved (plan Section 56.4)."""),
]


def main():
    edit("gateway/src/meters_log.h", LOG_H)
    edit("gateway/src/meters_log.cpp", LOG_CPP)
    edit("gateway/src/meters.cpp", METERS_CPP)
    edit("gateway/src/modules.h", [("// by each readout built for the pages; a closed page's traces leave it; the log itself for the Files part's CSV.", "// by each readout built for the pages; a closed page's traces leave it, except the last page's while saving (Section\n// 56.4); the log itself for the Files part's CSV."),
                                   ("void meters_log_page_closed(int page);",
                                    "void meters_log_page_closed(int page);\n"
                                    "// Whether saving the Meters trend's log needs the messages of `source` (\"meters\" or "
                                    "\"readout\"), with or without a\n// page (framework_plan.md, Section 56.4; "
                                    "meters_log.h, mlog_wants).\n"
                                    "bool meters_log_wants(const char* source);")])
    edit("gateway/src/gw_core.cpp", GW_CORE)
    edit("gateway/src/files.cpp", FILES)
    edit("frontend/web/meters.html", HTML)
    edit("frontend/web/meters.js", JS)


if __name__ == "__main__":
    main()
