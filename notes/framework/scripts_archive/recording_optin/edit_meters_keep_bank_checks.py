"""The checks of the meters going on without a page while the trend's log is saved (framework_plan.md, Section 56.4):

  gateway/checks/meters_log_check.cpp  the last page's traces held when it closes while saving, and logged on (a meters
                                       message and a readout write values); mlog_wants for meters and readout; a
                                       page's own list taking over; Stop saving dropping them; a page closing while not
                                       saving, or while another page shows traces, taking its traces out as before;
  gateway/checks/files_check.cpp       the last page closed while saving: its traces held; a page's list
                                       taking over;
  gateway/checks/meters_check.cpp      in the bank checks: saving with the last page closed keeps the bank on (no code
                                       80) and its intervals read; Stop saving with no page switches the bank and the
                                       harmonics off.

Each anchor must occur exactly once; the files' line endings are kept. Argument: the repository root.

    python edit_meters_keep_bank_checks.py <repository root>"""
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


LOG_CHECK = [
    ("""    mlog_clear(&h);
    std::error_code ec;
    fs::remove_all(base, ec);""", """    std::printf("saving, the last page closes: its traces stay and are logged on (plan Section 56.4)\\n");
    MetersLog k;
    k.enabled = true;
    mlog_set_recording(&k, true);
    const fs::path held = base / "held";
    fs::create_directories(held);
    mlog_set_page_traces(&k, 3, {trace("rms", 0, "dBFS"), trace("peak_freq", 0, "Hz")});
    check("saving needs the meters messages (1 = yes)", mlog_wants(&k, "meters") ? 1 : 0, 1, 0);
    check("  and the readouts (1 = yes)", mlog_wants(&k, "readout") ? 1 : 0, 1, 0);
    mlog_page_closed(&k, 3);
    check("the last page closed while saving: traces logged now", static_cast<double>(mlog_traces_now(&k)), 2, 0);
    check("  still needs the meters messages (1 = yes)", mlog_wants(&k, "meters") ? 1 : 0, 1, 0);
    mlog_sample(&k, held.string(), "meters", mm, t0);
    mlog_sample(&k, held.string(), "readout", ro, t0 + 0.1);
    check("  a meters message and a readout still write a value each (records)", static_cast<double>(mlog_records(&k)),
          2, 0);
    mlog_set_page_traces(&k, 4, {trace("level", 0, "dBFS")});
    check("a page sends its traces: they take over from the held ones (traces)", static_cast<double>(mlog_traces_now(&k)),
          1, 0);
    check("  the readouts no longer needed (1 = yes)", mlog_wants(&k, "readout") ? 0 : 1, 1, 0);
    mlog_page_closed(&k, 4);
    check("that page closes while saving: its traces held (traces)", static_cast<double>(mlog_traces_now(&k)), 1, 0);
    mlog_set_recording(&k, false);
    check("Stop saving drops the held traces (traces)", static_cast<double>(mlog_traces_now(&k)), 0, 0);
    check("  and needs nothing (1 = yes)", mlog_wants(&k, "meters") || mlog_wants(&k, "readout") ? 0 : 1, 1, 0);
    mlog_set_page_traces(&k, 5, {trace("rms", 0, "dBFS")});
    mlog_page_closed(&k, 5);
    check("not saving, the last page closes: its traces leave as before (traces)",
          static_cast<double>(mlog_traces_now(&k)), 0, 0);
    mlog_set_recording(&k, true);
    mlog_set_page_traces(&k, 6, {trace("rms", 0, "dBFS")});
    mlog_set_page_traces(&k, 7, {trace("crest", 1, "dB")});
    mlog_page_closed(&k, 7);
    check("saving, a page closes while another shows traces: its traces leave as before (traces)",
          static_cast<double>(mlog_traces_now(&k)), 1, 0);
    mlog_clear(&k);

    mlog_clear(&h);
    std::error_code ec;
    fs::remove_all(base, ec);"""),
]

METERS_CHECK = [
    ('#include "modules.h"\n', '#include "meters_log.h"\n#include "modules.h"\n'),
    ("""    check_text("a new results mapping while a page shows the meters: commands", commands_since(n0),
               "80(0.5;) 82(;1,2,1)");
    gw_unlock();""", """    check_text("a new results mapping while a page shows the meters: commands", commands_since(n0),
               "80(0.5;) 82(;1,2,1)");

    // Saving the trend's log keeps the meters running without a page (framework_plan.md, Section 56.4).
    MetersLog* lg = meters_log();
    lg->enabled = true;
    mlog_set_recording(lg, true);
    MlogTrace tr;
    tr.key = "rms|0|dBFS";
    tr.reading = "rms";
    tr.ch = 0;
    tr.unit = "dBFS";
    tr.title = "Channel 1: rms";
    mlog_set_page_traces(lg, 7, {tr});
    mlog_page_closed(lg, 7);  // the last page with trend traces closes while saving
    n0 = sent_count();
    g_wanted = false;
    quarter_check();
    check_text("saving, the last Meters page closed: commands (none: the bank stays on)", commands_since(n0), "");
    check("the same: the bank running (1 = yes)", meters_bank_running() ? 1 : 0, 1, 0);
    g_pages.clear();
    publish_interval(24000);
    meters_tick(0.0);
    meters_tick(0.0);
    check("the same: its new interval read for the log (messages built, count)", static_cast<double>(g_pages.size()), 1,
          0);
    n0 = sent_count();
    mlog_set_recording(lg, false);
    quarter_check();
    check_text("saving stopped with no page: commands (the bank off, then the harmonics off)", commands_since(n0),
               "80(0;) 82(;0,2,1)");
    check("the same: the held traces dropped (traces logged now)", static_cast<double>(mlog_traces_now(lg)), 0, 0);
    lg->enabled = false;
    gw_unlock();"""),
]


# files_check: the last page closed while saving keeps its traces, held; a page's own list takes over
FILES_CHECK = [('    check_int("a closed page\'s traces leave the log", static_cast<int64_t>(now_traces), 0);\n',
                '    check_int("the last page closed while saving: its traces stay, held (plan Section 56.4)",\n              static_cast<int64_t>(now_traces), 1);\n    meters_from(5, R"({"type": "meters", "log_traces": []})");\n    gw_lock();\n    const size_t after_list = mlog_traces_now(meters_log());\n    gw_unlock();\n    check_int("  a page\'s own list (none) takes over from them", static_cast<int64_t>(after_list), 0);\n')]


def main():
    edit("gateway/checks/meters_log_check.cpp", LOG_CHECK)
    edit("gateway/checks/meters_check.cpp", METERS_CHECK)
    edit("gateway/checks/files_check.cpp", FILES_CHECK)


if __name__ == "__main__":
    main()
