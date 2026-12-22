"""The Meters trend's log reads the engine's newest scope and spectrum for its readout (framework_plan.md, Section 131):
gateway/src/main_page.cpp gains the log's own copies of the results, a readout built from either set of copies, the
log's readout and the readout due every 0.2 s; modules.h declares the two new functions; gw_core.cpp's loop calls the
readout due with whether the pages' copies were taken in that pass. Each edit replaces a text found exactly once; the
files keep their line ends. Run from the repository's root.
"""
import pathlib

MAIN = "gateway/src/main_page.cpp"
CORE = "gateway/src/gw_core.cpp"
MODS = "gateway/src/modules.h"

EDITS = {
    MAIN: [
        # the log's copies beside the pages'
        ("""static bool g_have_scope_res = false, g_have_spec_res = false;
""",
         """static bool g_have_scope_res = false, g_have_spec_res = false;
// The Meters trend's log reads the engine's newest scope, scope average and spectrum for its readout whenever the
// pages' copies above are not taken in the gateway's pass: with no page open (send_engine_traces runs only for a page
// or the remote page) and under Hold plots, which the log ignores by the user's choice (framework_plan.md, Section 131).
// It keeps copies of its own, so that it changes neither what the pages show nor their kept measurements, and reads
// them without the take's effects on the pages (Single's stop, the spectrum's hold in the state, the frames sent).
static uint64_t g_log_scope_n = 0, g_log_avg_n = 0, g_log_spec_n = 0;  // numbers of the results the log read last
static Result g_log_scope, g_log_avg, g_log_spec;
static bool g_log_have_scope = false, g_log_have_avg = false, g_log_have_spec = false;
static uint64_t g_log_spec_takes = 0;  // the spectra the log took, counted across engines, for its kept measurements
"""),
        ("""static SpecMeasKept g_spec_kept;
""",
         """static SpecMeasKept g_spec_kept;
static SpecMeasKept g_log_spec_kept;  // the log's own (Section 131), so that the two readouts never undo each other's
"""),
        # a settings change drops the log's copies with the pages'
        ("""    if (std::strcmp(slot, "scope") == 0) {
        g_res_scope_n = n;
        g_have_scope_res = false;
        g_res_avg_n = results_published(G->results, "scope_average");
        g_have_avg_res = false;
    } else {
        g_res_spec_n = n;
        g_have_spec_res = false;
    }
""",
         """    if (std::strcmp(slot, "scope") == 0) {
        g_res_scope_n = n;
        g_have_scope_res = false;
        g_res_avg_n = results_published(G->results, "scope_average");
        g_have_avg_res = false;
        g_log_scope_n = n;  // and the log's (Section 131): it logs nothing of the old settings either
        g_log_have_scope = false;
        g_log_avg_n = g_res_avg_n;
        g_log_have_avg = false;
    } else {
        g_res_spec_n = n;
        g_have_spec_res = false;
        g_log_spec_n = n;
        g_log_have_spec = false;
    }
"""),
        ("""void main_results_closed() {
    g_res_scope_n = g_res_spec_n = g_res_persist_n = 0;
    g_res_xy_n = 0;
    g_have_scope_res = g_have_spec_res = false;
}
""",
         """void main_results_closed() {
    g_res_scope_n = g_res_spec_n = g_res_persist_n = 0;
    g_res_xy_n = 0;
    g_have_scope_res = g_have_spec_res = false;
    // the log's copies too (Section 131): a new engine numbers its results from 1, and the log reads them from there
    g_log_scope_n = g_log_avg_n = g_log_spec_n = 0;
    g_log_have_scope = g_log_have_avg = g_log_have_spec = false;
}
"""),
        # the spectrum's power rows of a given result
        ("""static bool spectrum_power_rows(SpecPower* sp) {
    if (G->results == nullptr || !g_have_spec_res) return false;
    const ResultBuffer& h = g_spec_res.h;
""",
         """static bool spectrum_power_rows(SpecPower* sp, const Result* spec) {
    if (spec == nullptr) return false;
    const ResultBuffer& h = spec->h;
"""),
        ("""static void spectrum_power_values(SpecPower* sp) {
    const float* v = g_spec_res.f32();
""",
         """static void spectrum_power_values(SpecPower* sp, const Result* spec) {
    const float* v = spec->f32();
"""),
        # the readout of a set of copies
        ("""std::string main_readout() {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
""",
         """// The results a readout is made of: the scope's newest trace, its full-rate average while the trace is the average,
// and the spectrum (each null when there is none), with the count of the spectra taken and the measurements kept for
// them (framework_plan.md, Sections 104 and 131).
struct ReadFrom {
    const Result* scope;
    const Result* avg;
    const Result* spec;
    uint64_t takes;
    SpecMeasKept* kept;
};

static std::string readout_of(const ReadFrom& r) {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
"""),
        ("""    if (spectrum_power_rows(&sp)) {
        const ResultBuffer& h = g_spec_res.h;
""",
         """    if (spectrum_power_rows(&sp, r.spec)) {
        const ResultBuffer& h = r.spec->h;
"""),
        ("""        std::memcpy(&sinfo, g_spec_res.raw_header + 152, sizeof(sinfo));
""",
         """        std::memcpy(&sinfo, r.spec->raw_header + 152, sizeof(sinfo));
"""),
        ("""            const MeasCorrelation mc = meas_correlation_peak(g_spec_res.f32() + static_cast<size_t>(h.channels - 1) * h.points,
""",
         """            const MeasCorrelation mc = meas_correlation_peak(r.spec->f32() + static_cast<size_t>(h.channels - 1) * h.points,
"""),
        ("""        const SpecMeasKept& was = g_spec_kept;
        const bool kept = was.take != 0 && was.take == g_spec_takes && was.ms.size() == sp.rows && was.f_lo == f_lo &&
""",
         """        const SpecMeasKept& was = *r.kept;
        const bool kept = was.take != 0 && was.take == r.takes && was.ms.size() == sp.rows && was.f_lo == f_lo &&
"""),
        ("""            spectrum_power_values(&sp);
""",
         """            spectrum_power_values(&sp, r.spec);
"""),
        ("""            ++g_spec_meas_runs;
            g_spec_kept.take = g_spec_takes;
            g_spec_kept.f_lo = f_lo;
            g_spec_kept.f_hi = f_hi;
            g_spec_kept.harm = harm;
            g_spec_kept.jt_bits = jt_on ? jt_bits : 0;
            g_spec_kept.jt_margin = margin;
            g_spec_kept.ms = ms;
""",
         """            ++g_spec_meas_runs;
            r.kept->take = r.takes;
            r.kept->f_lo = f_lo;
            r.kept->f_hi = f_hi;
            r.kept->harm = harm;
            r.kept->jt_bits = jt_on ? jt_bits : 0;
            r.kept->jt_margin = margin;
            r.kept->ms = ms;
"""),
        ("""    if (live && g_have_scope_res && G->stream != nullptr) {
        std::vector<float> x;
        const Result* avg = main_scope_average_result();
""",
         """    if (live && r.scope != nullptr && G->stream != nullptr) {
        std::vector<float> x;
        const Result* avg = r.avg;
"""),
        ("""        if (have || (avg == nullptr && stream_copy_range(G->stream, g_scope_res.h.first_index, g_scope_res.h.end_index, &x))) {
""",
         """        if (have || (avg == nullptr && stream_copy_range(G->stream, r.scope->h.first_index, r.scope->h.end_index, &x))) {
"""),
        ("""    if (live && g_have_scope_res) {  // the scope's triggered average, while it is on (Section 52)
        ScopeResultInfo si;
        std::memcpy(&si, g_scope_res.raw_header + 152, sizeof(si));
""",
         """    if (live && r.scope != nullptr) {  // the scope's triggered average, while it is on (Section 52)
        ScopeResultInfo si;
        std::memcpy(&si, r.scope->raw_header + 152, sizeof(si));
"""),
        ("""            jset_bool(d, sa, "showing", (g_scope_res.h.flags & RESF_AVERAGED) != 0);
""",
         """            jset_bool(d, sa, "showing", (r.scope->h.flags & RESF_AVERAGED) != 0);
"""),
        ("""        if (g_have_scope_res) jset_bool(d, o, "triggered", (g_scope_res.h.flags & RESF_TRIGGERED) != 0);
""",
         """        if (r.scope != nullptr) jset_bool(d, o, "triggered", (r.scope->h.flags & RESF_TRIGGERED) != 0);
"""),
        # the pages' readout, the log's, and the readout due
        ("""    jset_num_or_null(d, o, "rate", rate);
    std::string text = json_text(d, o);
    yyjson_mut_doc_free(d);
    return text;
}
""",
         """    jset_num_or_null(d, o, "rate", rate);
    std::string text = json_text(d, o);
    yyjson_mut_doc_free(d);
    return text;
}

std::string main_readout() {
    return readout_of({main_scope_result(), main_scope_average_result(), main_spectrum_result(), g_spec_takes,
                       &g_spec_kept});
}

std::string main_log_readout() {
    // The engine's newest results into the log's own copies (Section 131): one atomic load a slot when nothing is new.
    if (G->results != nullptr) {
        if (results_read_slot(G->results, "scope", g_log_scope_n, &g_scratch)) {
            result_take(&g_log_scope, &g_scratch);
            g_log_have_scope = true;
            g_log_scope_n = g_log_scope.number;
            if ((g_log_scope.h.flags & RESF_AVERAGED) &&
                results_read_slot(G->results, "scope_average", g_log_avg_n, &g_scratch)) {
                result_take(&g_log_avg, &g_scratch);
                g_log_have_avg = true;
                g_log_avg_n = g_log_avg.number;
            }
        }
        if (results_read_slot(G->results, "spectrum", g_log_spec_n, &g_scratch)) {
            result_take(&g_log_spec, &g_scratch);
            ++g_log_spec_takes;
            g_log_have_spec = true;
            g_log_spec_n = g_log_spec.number;
        }
    }
    const bool live = G->results != nullptr;
    const Result* scope = live && g_log_have_scope ? &g_log_scope : nullptr;
    const Result* avg =
        scope != nullptr && (g_log_scope.h.flags & RESF_AVERAGED) && g_log_have_avg ? &g_log_avg : nullptr;
    return readout_of({scope, avg, live && g_log_have_spec ? &g_log_spec : nullptr, g_log_spec_takes,
                       &g_log_spec_kept});
}

std::string main_readout_due(bool traces_taken) {
    // The pages' readout from the traces they are sent; the log's from the same copies when they were taken in this
    // pass, and otherwise from the engine's newest (no page open, or Hold plots on: Section 131).
    const bool show = view_wanted(V_READOUT), log = meters_log_wants("readout");
    std::string shown = show || (log && traces_taken) ? main_readout() : std::string();
    std::string logged;
    if (log) {
        logged = traces_taken ? shown : main_log_readout();
        meters_log_readout(logged);  // the Meters trend's traces from the readout (plan Section 55)
    }
    if (show) send_view_newest(V_READOUT, KEY_READOUT, std::move(shown));
    return logged;
}
"""),
    ],
    MODS: [
        ("""std::string main_readout();
""",
         """std::string main_readout();
// The Meters trend's log's readout, from the engine's newest results read into the log's own copies, and the readout
// due every 0.2 s: the pages', and the log's from the pages' copies when traces_taken (send_engine_traces ran in this
// pass) or else from its own; it returns the readout given to the log, empty for none (framework_plan.md, Section 131).
std::string main_log_readout();
std::string main_readout_due(bool traces_taken);
"""),
    ],
    CORE: [
        ("""                    // for the pages, and for a program through the remote page once it is made (Section 50.9)
                    if (G->running && (page_count() > 0 || remote_page_id() > 0)) main_send_traces();
""",
         """                    // for the pages, and for a program through the remote page once it is made (Section 50.9)
                    const bool traces = G->running && (page_count() > 0 || remote_page_id() > 0);
                    if (traces) main_send_traces();
"""),
        ("""                    // and while the Meters trend's log is being saved with a spectrum or waveform trace, with or
                    // without a page (framework_plan.md, Section 56.4)
                    if ((view_wanted(V_READOUT) || meters_log_wants("readout")) && t >= t_readout) {
                        t_readout = t + 0.2;
                        std::string readout = main_readout();
                        meters_log_readout(readout);  // the Meters trend's traces from the readout (plan Section 55)
                        send_view_newest(V_READOUT, KEY_READOUT, std::move(readout));
                    }
""",
         """                    // and while the Meters trend's log is being saved with a spectrum or waveform trace, with or
                    // without a page (framework_plan.md, Section 56.4), from the engine's newest results also when
                    // the pages' copies were not taken in this pass (Section 131)
                    if ((view_wanted(V_READOUT) || meters_log_wants("readout")) && t >= t_readout) {
                        t_readout = t + 0.2;
                        main_readout_due(traces);
                    }
"""),
    ],
}


def main():
    for path, edits in EDITS.items():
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
        print("edited", path, len(edits))


if __name__ == "__main__":
    main()
