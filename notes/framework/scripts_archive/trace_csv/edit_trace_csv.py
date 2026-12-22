"""The trace CSVs' fix as the user chose it (framework_plan.md, Section 135.3, case A), in two groups of edits:

  check  the regression in gateway/checks/files_check.cpp, applied first so that it can be run against the code before
         the fix: a spectrum published after the pages' copies were taken is in spectrum.csv at once while no page is
         open, and under Hold plots the copy taken before it is
  fix    the four trace CSVs (scope, spectrum, correlation, measurements) read the pages' copies while plots run and a
         page or the REST page keeps them current, or under Hold plots, and otherwise the engine's newest results read
         into the Meters log's copies (gateway/src/main_page.cpp, main_page.h, modules.h, files.cpp)

Each edit replaces a text found exactly once; the files keep their line ends. Arguments: the groups to apply, in order.
Run from the repository's root.
"""
import pathlib
import sys

CHECK = {
    "gateway/checks/files_check.cpp": [
        ("""// ---- 2. snapshots --------------------------------------------------------------------------------------------------""",
         """// The trace CSVs while no page is open read the engine's newest results, and under Hold plots the pages' copies as
// the pages show them (framework_plan.md, Section 135.3). The pages' copy is the correlation result taken by the check
// above (segments 4); a plain spectrum of two channels at -40 dBFS (segments 7) is then published and not taken.
static void check_trace_csv_newest(int port, Mappings* mp) {
    const double fs = 48000.0;
    const uint32_t nfft = 64, n = nfft / 2 + 1;
    ResultBuffer* b = results_begin(mp->results.base, 1);
    b->kind = RES_SPECTRUM;
    b->channels = 2;
    b->points = n;
    b->flags = 0;
    b->cross_form = 0;
    b->x0 = 0.0;
    b->dx = fs / nfft;
    b->nfft = nfft;
    b->window = 1;
    b->segments = 7;
    b->enbw_bins = 1.5;
    b->sample_rate = fs;
    float* v = results_values(b);
    for (uint32_t i = 0; i < 2 * n; ++i) v[i] = -40.0f;
    results_publish(mp->results.base, 1, b);
    const Reply r = http(port, "GET", "/api/trace/spectrum.csv");
    check_int("no page open: spectrum.csv, HTTP status", r.status, 200);
    const CsvText c = csv_parse(r.body);
    check_num("  the engine's newest spectrum (segments 7; the pages' copy has 4)", info_num(c, "segments"), 7.0, 0.0);
    check_num("  its first value (dBFS)", c.rows.empty() || c.rows[0].size() < 2 ? NAN : c.rows[0][1], -40.0, 1e-6);
    check_int("  correlation.csv of that spectrum, which has no correlation row: HTTP status",
              http(port, "GET", "/api/trace/correlation.csv").status, 404);
    check_int("  measurements.csv: HTTP status", http(port, "GET", "/api/trace/measurements.csv").status, 200);
    gw_lock();
    G->running = false;  // Hold plots
    gw_unlock();
    const Reply h = http(port, "GET", "/api/trace/spectrum.csv");
    check_int("Hold plots: spectrum.csv, HTTP status", h.status, 200);
    check_num("  the pages' held copy (segments 4)", info_num(csv_parse(h.body), "segments"), 4.0, 0.0);
    check_int("  correlation.csv of the held copy: HTTP status", http(port, "GET", "/api/trace/correlation.csv").status,
              200);
    gw_lock();
    G->running = true;
    gw_unlock();
}

// ---- 2. snapshots --------------------------------------------------------------------------------------------------"""),
        ("""        check_correlation_trace(port, &mp);
        close_parts(&mp);
""",
         """        check_correlation_trace(port, &mp);
        check_trace_csv_newest(port, &mp);
        close_parts(&mp);
"""),
    ],
}

FIX = {
    "gateway/src/main_page.cpp": [
        ("""#include "processing.h"
""",
         """#include "processing.h"
#include "server.h"
"""),
        ("""std::string main_log_readout() {
    // The engine's newest results into the log's own copies (Section 131): one atomic load a slot when nothing is new.
    if (G->results != nullptr) {
""",
         """// The engine's newest results into the log's own copies (Section 131): one atomic load a slot when nothing is new.
// The trace CSVs read them too while no page keeps the pages' copies current (Section 135.3).
static void log_copies_take() {
    if (G->results != nullptr) {
"""),
        ("""            g_log_spec_n = g_log_spec.number;
        }
    }
    const bool live = G->results != nullptr;
    const Result* scope = live && g_log_have_scope ? &g_log_scope : nullptr;
""",
         """            g_log_spec_n = g_log_spec.number;
        }
    }
}

std::string main_log_readout() {
    log_copies_take();
    const bool live = G->results != nullptr;
    const Result* scope = live && g_log_have_scope ? &g_log_scope : nullptr;
"""),
        ("""std::string main_readout_due(bool traces_taken) {
""",
         """// The pages' copies are current while the gateway's pass takes them (plots running and a page or the REST page open,
// gw_core.cpp), and under Hold plots they are what the pages show; otherwise the trace CSVs read the engine's newest
// results into the log's copies (framework_plan.md, Section 135.3).
static bool pages_copies_in_force() { return !G->running || page_count() > 0 || remote_page_id() > 0; }

const Result* main_files_scope_result() {
    if (pages_copies_in_force()) return main_scope_result();
    log_copies_take();
    return G->results != nullptr && g_log_have_scope ? &g_log_scope : nullptr;
}

const Result* main_files_scope_average_result() {
    if (pages_copies_in_force()) return main_scope_average_result();
    log_copies_take();
    return G->results != nullptr && g_log_have_scope && (g_log_scope.h.flags & RESF_AVERAGED) && g_log_have_avg
               ? &g_log_avg
               : nullptr;
}

const Result* main_files_spectrum_result() {
    if (pages_copies_in_force()) return main_spectrum_result();
    log_copies_take();
    return G->results != nullptr && g_log_have_spec ? &g_log_spec : nullptr;
}

std::string main_files_readout() { return pages_copies_in_force() ? main_readout() : main_log_readout(); }

std::string main_readout_due(bool traces_taken) {
"""),
    ],
    "gateway/src/main_page.h": [
        ("""const Result* main_spectrum_result();
""",
         """const Result* main_spectrum_result();
// The same for the trace CSVs (framework_plan.md, Section 135.3): the pages' copies while plots run and a page or the
// REST page keeps them current, and under Hold plots; otherwise the engine's newest, read into the Meters log's copies.
const Result* main_files_scope_result();
const Result* main_files_scope_average_result();
const Result* main_files_spectrum_result();
"""),
    ],
    "gateway/src/modules.h": [
        ("""std::string main_readout_due(bool traces_taken);
""",
         """std::string main_readout_due(bool traces_taken);
// The readout of the copies the trace CSVs read (main_files_spectrum_result; framework_plan.md, Section 135.3).
std::string main_files_readout();
"""),
    ],
    "gateway/src/files.cpp": [
        ("""    const Result* r = main_scope_result();
    if (r == nullptr || G->stream == nullptr) return false;
""",
         """    // the copies the trace CSVs read: the pages' while a page keeps them current or under Hold plots, else the
    // engine's newest (framework_plan.md, Section 135.3)
    const Result* r = main_files_scope_result();
    if (r == nullptr || G->stream == nullptr) return false;
"""),
        ("""    const Result* avg = main_scope_average_result();
""",
         """    const Result* avg = main_files_scope_average_result();
"""),
        ("""bool trace_spectrum(Trace* t, bool density, bool linear) {
    const Result* r = main_spectrum_result();
""",
         """bool trace_spectrum(Trace* t, bool density, bool linear) {
    const Result* r = main_files_spectrum_result();
"""),
        ("""bool trace_correlation(Trace* t) {
    const Result* r = main_spectrum_result();
""",
         """bool trace_correlation(Trace* t) {
    const Result* r = main_files_spectrum_result();
"""),
        ("""    const std::string text = g_check.readout != nullptr ? *g_check.readout : main_readout();
""",
         """    const std::string text = g_check.readout != nullptr ? *g_check.readout : main_files_readout();
"""),
    ],
}

GROUPS = {"check": CHECK, "fix": FIX}


def apply_group(name):
    for path, edits in GROUPS[name].items():
        p = pathlib.Path(path)
        raw = p.read_bytes()
        if b"\0" in raw:
            raise SystemExit(f"{path}: a NUL byte, the file was read stale")
        crlf = b"\r\n" in raw
        text = raw.decode("utf-8").replace("\r\n", "\n")
        for old, new in edits:
            if text.count(old) != 1:
                raise SystemExit(f"{path}: not found once: {old[:80]!r}")
            text = text.replace(old, new)
        if crlf:
            text = text.replace("\n", "\r\n")
        p.write_bytes(text.encode("utf-8"))
        print(name, "edited", path, len(edits))


if __name__ == "__main__":
    if len(sys.argv) < 2 or any(a not in GROUPS for a in sys.argv[1:]):
        raise SystemExit(__doc__)
    for group in sys.argv[1:]:
        apply_group(group)
