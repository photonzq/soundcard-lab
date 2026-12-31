// The frequency-response part (a port of frontend/gateway.py's _poll_fra, _fra_message, impulse_data route;
// notes/framework/interfaces.md, Sections 13 and 20.4).
#include "fra.h"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <limits>
#include <numeric>
#include <string>
#include <vector>

#include "civetweb.h"
#include "decay_views.h"
#include "defaults.h"
#include "fra_fit.h"
#include "generator.h"
#include "room_acoustics.h"
#include "sti.h"
#include "sti_levels.h"
#include "sweep_harmonics.h"
#include "gw.h"
#include "impedance.h"
#include "input_filter.h"
#include "modules.h"
#include "auto_level_msg.h"
#include "refine_msg.h"

namespace {

constexpr uint64_t kFraFilteredBit = 1ull << 16;  // layout.py, FRA_FILTERED_BIT: code 70/73 iargs[1]
constexpr const char* const kFraStates[7] = {
    "idle", "aligning", "measuring", "complete", "cancelled", "failed", "analyzing",
};
const double kNaN = std::numeric_limits<double>::quiet_NaN();

bool g_polling = false;
double g_next_poll = 0.0;
std::string g_phase = "idle";
std::string g_status_json;  // last fra_status sent (text, cached locally instead of binary gw_send_frame)
// The run the last status names, and the run (or alignment) a page's `fra` request started last, with that page: what
// fra_run_going answers from (framework_plan.md, Section 50.9).
int64_t g_status_run = -1;
int64_t g_started_run = 0;
int g_started_page = 0;

uint64_t g_result_number = 0;
std::string g_result_json;
// The stepped table assembled from the engine's windows (plan Section 57): its run, kFraRows rows, the columns held
// from the first on, the status command's request (1 + the first column lacking, 0 for none) and when a partial
// result was last sent.
uint64_t g_table_run = 0;
std::vector<std::vector<double>> g_table;
uint64_t g_table_have = 0;
int64_t g_table_want = 0;
double g_table_sent_s = -1e300;

void fra_table_clear() {
    g_table_run = 0;
    g_table.clear();
    g_table_have = 0;
    g_table_want = 0;
    g_table_sent_s = -1e300;
}

// The FRA's external mode (framework_plan.md, Sections 176.9 and 176.10; interfaces.md, Section 13.14), runs that play
// nothing: running free (code 70 with kFraFreeRunBit) or the External trigger averaged over hits (code 73 with a hit
// count). Their results come from the slot "xresponse" (slot 14), read at every poll (g_x_number: the number of the
// result read last). g_x_run is the newest external run this gateway started or whose result it read: a free run's
// status has `total` 0, as it has no end, which would otherwise read as an alignment's (Section 13.5).
constexpr uint64_t kFraFreeRunBit = 1ull << 17;  // layout.py, FRA_FREE_RUN_BIT: code 70 iargs[1]
uint64_t g_x_number = 0;
int64_t g_x_run = -1;
double g_x_sent_s = -1e300;  // when an external run's partial result was last sent (the throttle in x_result)

// The delay alignment the engine keeps for stepped runs without a reference input (framework_plan.md, Section 89;
// interfaces.md, Section 13.5): read with code 79 when the FRA's phase changes, after Align delay and forget, and
// when a stream reopens (g_align_streams), and sent to the FRA view as fra_align when it changed.
bool g_align_dirty = true;
std::string g_align_json;
std::string g_align_streams;  // the input and output streams' generation and session last seen
double g_align_frames = kNaN, g_align_quality = kNaN, g_align_packed = 0.0, g_align_at = 0.0;

uint64_t g_impulse_number = 0;
bool g_has_impulse = false;
FraImpulse g_impulse = {};
std::string g_gated_json;
// The impulse kept changes generation at every replacement or clearing, and never starts again (g_impulse_number
// does when the results mapping closes); each gate request takes a number. The gate cache keeps a result only for
// the impulse still kept and only from the newest request to finish (fra_impulse_review.md, finding 6).
uint64_t g_impulse_gen = 0, g_gate_requests = 0, g_gated_request = 0;
void (*g_gate_unlocked_hook)() = nullptr;  // checks only: called while a gate's FFT runs unlocked
std::string g_room_json;  // fra_room of the impulse kept (Section 13.4)
StiMtf g_sti_mtf;         // the impulse's transfer per octave for the STI (framework_plan.md, Section 106)
std::string g_sti_json;  // fra_sti of the impulse kept (Section 13.6)
std::string g_harmonics_json;  // fra_harmonics of the impulse kept, empty when it has none (Section 13.3)

// Hooks
bool (*g_sweep_running)() = nullptr;
const FraCalibrationHooks* g_cal = nullptr;
void (*g_send_hook)(int target, int page, const std::string& text) = nullptr;

// Optional synthetic results for checks (consumed once by poll_fra_body; caller owns memory).
bool g_test_mode = false;
const Result* g_test_fra = nullptr;
const Result* g_test_imp = nullptr;
const Result* g_test_x = nullptr;  // an external run's result (x_result)

void emit_view(const std::string& text) {
    if (g_send_hook) g_send_hook(1, 0, text);
    if (view_wanted(V_FRA)) send_view(V_FRA, text, false);
}

// The delay kept and an alignment's status: to the FRA view and to the sweep view, since the Sweeps page shares the
// delay (framework_plan.md, Section 89.7).
void emit_align_views(const std::string& text) {
    emit_view(text);
    if (g_send_hook) g_send_hook(3, 0, text);
    if (view_wanted(V_SWEEP)) send_view(V_SWEEP, text, false);
}

void emit_page(int page, const std::string& text) {
    if (g_send_hook) g_send_hook(2, page, text);
    if (page > 0) send_page(page, text, false);
}

// fra_sti for the transfer kept and the levels as they are now (sti_levels.cpp).
std::string sti_message_now() {
    StiLevels lv;
    std::string speech, noise, note;
    const bool ok = sti_levels_current(static_cast<int>(g_impulse.response), &lv, &speech, &noise, &note);
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    std::string text = json_text(d, sti_json(d, g_sti_mtf, ok ? &lv : nullptr, speech, noise, note));
    yyjson_mut_doc_free(d);
    return text;
}

bool fra_slot_available() { return G->results != nullptr && results_slot(G->results, "fra") != nullptr; }

std::string build_fra_reply(const char* action, bool ok, const std::string& message, const std::string& warning,
                            bool has_run, int64_t run, int64_t total) {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "type", "fra_reply");
    jset_str(d, o, "action", action);
    jset_bool(d, o, "ok", ok);
    jset_str(d, o, "message", message);
    jset_str(d, o, "warning", warning);
    if (has_run) {
        jset_int(d, o, "run", run);
        jset_int(d, o, "total", total);
    } else {
        jset_null(d, o, "run");
        jset_null(d, o, "total");
    }
    std::string out = json_text(d, o);
    yyjson_mut_doc_free(d);
    return out;
}

bool parse_int_arg(yyjson_val* v, int64_t* out) {
    if (v == nullptr) return false;
    std::string et, em;
    return gen_py_int(v, out, &et, &em);
}

// The input and output streams' generation and session, as text: a reopened stream changes it.
std::string align_streams() {
    std::string text;
    for (int slot : {gw_input_slot(), gw_output_slot()}) {
        const StreamStatus* s = slot >= 0 ? gw_slot(slot) : nullptr;
        text += s == nullptr ? "-;" : std::to_string(s->generation) + "/" + std::to_string(s->session) + ";";
    }
    return text;
}

// The alignment kept (code 79, read; interfaces.md, Section 13.5) as the message fra_align, sent to the FRA view when
// it changed: have, and with one the offset in frames and ms, its quality, when it was taken (wall-clock seconds), the
// output and response input (from 0), whether on the filtered input, whether a run's own pilot took it, and the
// pilot's length. An engine that does not know code 79 leaves the message unsent.
void query_align() {
    g_align_dirty = false;
    CmdResult r = gw_cmd(CMD_FRA_ALIGN, 0, {}, {0});
    if (!cmd_ok(&r)) return;
    const double frames = r.results[0];
    const bool have = std::isfinite(frames);
    const double now = std::chrono::duration<double>(std::chrono::system_clock::now().time_since_epoch()).count();
    // the same alignment as before keeps its time: the age read each time would move it by the poll's delays
    const bool same = have && frames == g_align_frames && r.results[1] == g_align_quality && r.results[3] == g_align_packed;
    if (have && !same) g_align_at = now - (std::isfinite(r.results[2]) ? r.results[2] : 0.0);
    g_align_frames = have ? frames : kNaN;
    g_align_quality = have ? r.results[1] : kNaN;
    g_align_packed = have ? r.results[3] : 0.0;
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "type", "fra_align");
    jset_bool(d, o, "have", have);
    if (have) {
        const auto packed = static_cast<uint64_t>(r.results[3]);
        const double rate = G->stream != nullptr ? static_cast<double>(G->stream->rate) : 0.0;
        jset_num(d, o, "frames", frames);
        if (rate > 0) jset_num(d, o, "ms", 1000.0 * frames / rate);
        jset_num(d, o, "quality", r.results[1]);
        jset_num(d, o, "at", g_align_at);
        jset_int(d, o, "output", static_cast<int64_t>(packed & 0xFFu));
        jset_int(d, o, "response", static_cast<int64_t>((packed >> 8) & 0xFFu));
        jset_bool(d, o, "filtered", ((packed >> 16) & 1u) != 0);
        jset_str(d, o, "by", ((packed >> 17) & 1u) != 0 ? "run" : "align");
        jset_num(d, o, "seconds", static_cast<double>(packed >> 18) / 1000.0);
    }
    const std::string text = json_text(d, o);
    yyjson_mut_doc_free(d);
    if (text != g_align_json) {
        g_align_json = text;
        emit_align_views(text);
    }
}

// A result of the external mode (slot "xresponse"; interfaces.md, Section 13.14) to the pages as a fra_result: the
// table of a two-input stepped run, one column per bin of the band, its seven rows in their places among the stepped
// table's fifteen (the frequency, H1's and H2's gain and phase, the coherence, and the SNR in row 10; the distortion,
// drive, mark and H_r rows empty), with what the run met under "external". The input filter's and the calibration's
// corrections are applied as to a stepped run's table. While the run goes, a result is sent at most every 2.5e-4 s per
// bin, as a large stepped table is (Table 405 of plan Section 176.9); the run's last result, `ended`, always. False
// when the throttle held it back: the caller reads the slot again at the next poll, so that a run's last result,
// published while its status still read as measuring, is not lost.
bool x_result(const Result& res, bool ended) {
    XResponseResultInfo info = {};
    std::memcpy(&info, res.raw_header + 152, sizeof(info));
    if (info.run_id > 0) g_x_run = std::max(g_x_run, static_cast<int64_t>(info.run_id));
    const uint32_t npts = res.h.points, nrows = res.h.channels;
    if (nrows < kXRows || res.values.size() < static_cast<size_t>(nrows) * npts * sizeof(float)) return true;
    const bool partial = (res.h.flags & RESF_PARTIAL) != 0;
    const double now_s = std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
    if (partial && !ended && now_s - g_x_sent_s < 2.5e-4 * static_cast<double>(npts)) return false;
    g_x_sent_s = now_s;
    // the slot's rows in the stepped table's places (results_layout.h, kFraRows and RES_XRESPONSE)
    static constexpr uint32_t kPlace[kXRows] = {0, 1, 2, 3, 4, 5, 10};
    std::vector<std::vector<double>> rows(kFraRows, std::vector<double>(npts, kNaN));
    const float* vals = res.f32();
    for (uint32_t r = 0; r < kXRows; ++r)
        for (uint32_t c = 0; c < npts; ++c) rows[kPlace[r]][c] = static_cast<double>(vals[size_t{r} * npts + c]);
    const bool filtered = (res.h.flags & RESF_FILTERED) != 0;
    const int response = static_cast<int>(info.response_channel);
    if (filtered) fra_unfilter(&rows, response, info.reference_channel, false);
    if (g_cal && g_cal->fra_correct) g_cal->fra_correct(&rows, response, info.reference_channel, filtered);
    const double fs = res.h.sample_rate, nfft = info.nfft > 0 ? info.nfft : 1.0;
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "type", "fra_result");
    jset_int(d, o, "run", static_cast<int64_t>(info.run_id));
    jset_str(d, o, "method", "stepped");
    jset_null(d, o, "level_dbfs");  // nothing was played
    jset_num(d, o, "settle_ms", 0.0);
    // a segment's or a record's length, in place of a step's dwell
    jset_num(d, o, "dwell_ms", 1000.0 * nfft / fs);
    jset_num(d, o, "dwell_max_ms", 1000.0 * nfft / fs);
    jset_num(d, o, "offset_frames", 0.0);
    jset_num(d, o, "sample_rate", fs);
    jset_int(d, o, "output", -1);  // no output
    jset_int(d, o, "response", response);
    jset_int(d, o, "reference", info.reference_channel);
    jset_bool(d, o, "normalized", false);
    yyjson_mut_val* x = yyjson_mut_obj(d);
    jset_int(d, x, "mode", info.mode);  // 1 running free, 2 a record per hit
    jset_int(d, x, "segments", static_cast<int64_t>(info.segments));
    jset_num(d, x, "equivalent", info.equivalent);
    jset_int(d, x, "rejected", static_cast<int64_t>(info.rejected));
    jset_int(d, x, "breaks", static_cast<int64_t>(info.breaks));
    jset_int(d, x, "missed", static_cast<int64_t>(info.missed));
    jset_int(d, x, "nfft", info.nfft);
    jset_int(d, x, "hop", info.hop);
    jset_num(d, x, "bin_hz", fs / nfft);
    jset_num(d, x, "delay_s", fs > 0.0 ? info.delay_frames / fs : 0.0);
    jset_num(d, x, "tau_w_s", info.tau_w_s);
    jset_int(d, x, "hits", info.hits);
    jset_num(d, x, "low_hz", info.low_hz);
    jset_num(d, x, "high_hz", info.high_hz);
    jset_val(d, o, "external", x);
    yyjson_mut_val* jrows = yyjson_mut_arr(d);
    for (const auto& row : rows) {
        yyjson_mut_val* jr = yyjson_mut_arr(d);
        for (double v : row) {
            if (std::isfinite(v)) yyjson_mut_arr_append(jr, yyjson_mut_real(d, v));
            else yyjson_mut_arr_append(jr, yyjson_mut_null(d));
        }
        yyjson_mut_arr_append(jrows, jr);
    }
    jset_val(d, o, "rows", jrows);
    jset_bool(d, o, "filtered", filtered);
    if (partial) jset_bool(d, o, "partial", true);
    g_result_json = json_text(d, o);
    yyjson_mut_doc_free(d);
    emit_view(g_result_json);
    return true;
}

// One poll pass (gateway.py, _poll_fra). Runs with G->mu held; releases G->mu across gw_cmd.
void poll_fra_body() {
    g_polling = true;
    ResultsMap* mapping = G->results;
    // with the first column of the stepped table this gateway lacks, + 1 (0: none; Section 13.2)
    CmdResult reply = gw_cmd(CMD_FRA_STATUS, 0, {}, {g_table_want});
    if ((!g_test_mode && mapping != G->results) || !cmd_ok(&reply)) {
        g_polling = false;
        return;
    }

    const int64_t run = static_cast<int64_t>(reply.results[0]);
    const int64_t phase_i = static_cast<int64_t>(reply.results[1]);
    const int64_t done = static_cast<int64_t>(reply.results[2]);
    const int64_t total = static_cast<int64_t>(reply.results[3]);
    const char* phase_s = (phase_i >= 0 && phase_i < 7) ? kFraStates[phase_i] : "idle";
    g_status_run = run;
    if (g_phase != phase_s) {
        g_phase = phase_s;
        G->state_dirty = true;
        g_align_dirty = true;  // a run's own pilot, or Align delay, may have changed the alignment kept (Section 13.5)
    }

    std::string status_json;
    {
        yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
        yyjson_mut_val* o = yyjson_mut_obj(d);
        jset_str(d, o, "type", "fra_status");
        jset_int(d, o, "run", run);
        if (impedance_started_run(run)) jset_str(d, o, "origin", "impedance");  // ui_audit.md, ACT-1
        // an external run (Section 13.14): running free, `done` counts the segments averaged and `total` is 0; per
        // hit, the hits averaged of `total`. Else code 79's alignment, which counts no steps (13.5).
        if (run > 0 && run == g_x_run) jset_str(d, o, "kind", "external");
        else if (run > 0 && total == 0) jset_str(d, o, "kind", "align");
        jset_str(d, o, "phase", phase_s);
        jset_int(d, o, "done", done);
        jset_int(d, o, "total", total);
        jset_str(d, o, "message", field_text(reply.reply, sizeof(reply.reply)));
        status_json = json_text(d, o);
        yyjson_mut_doc_free(d);
    }

    Result local_res = {};
    const Result* res = nullptr;
    if (g_test_mode) {
        if (g_test_fra != nullptr && g_test_fra->number > g_result_number) {
            res = g_test_fra;
            g_test_fra = nullptr;
        }
    } else if (mapping != nullptr && results_read_slot(mapping, "fra", g_result_number, &local_res)) {
        res = &local_res;
    }

    if (res != nullptr) {
        g_result_number = res->number;
        FraResultInfo info = {};
        std::memcpy(&info, res->raw_header + 152, sizeof(info));
        const uint32_t nrows = res->h.channels;
        const uint32_t npts = res->h.points;
        const float* vals = res->f32();
        // The window into this run's table (Section 13.2; plan Section 57): its columns first_column .. first_column +
        // points - 1 of the `columns` the engine has so far. A window beyond the columns held leaves a gap, which the
        // next status command asks for; a result with `columns` 0 is a whole table on its own.
        const bool whole = info.columns == 0;
        if (whole || info.run_id != g_table_run || g_table.size() != nrows) {
            g_table_run = info.run_id;
            g_table.assign(nrows, {});
            g_table_have = 0;
        }
        const uint64_t first = whole ? 0 : info.first_column;
        const uint64_t columns = std::max<uint64_t>(info.columns, first + npts);
        if (first <= g_table_have && res->values.size() >= static_cast<size_t>(nrows) * npts * sizeof(float)) {
            const uint64_t end = first + npts;
            for (uint32_t r = 0; r < nrows; ++r) {
                if (g_table[r].size() < end) g_table[r].resize(end, kNaN);
                for (uint32_t c = 0; c < npts; ++c) g_table[r][first + c] = static_cast<double>(vals[r * npts + c]);
            }
            g_table_have = std::max(g_table_have, end);
        }
        const bool behind = g_table_have < columns;
        g_table_want = behind ? static_cast<int64_t>(g_table_have) + 1 : 0;
        if (behind) g_next_poll = 0.0;  // the next window at the next tick
        const bool normalized = info.normalized != 0;
        std::vector<std::vector<double>> rows(nrows);
        for (uint32_t r = 0; r < nrows; ++r)
            rows[r].assign(g_table[r].begin(), g_table[r].begin() + static_cast<std::ptrdiff_t>(g_table_have));
        // in frequency order: the engine appends the automatic refinement's points after the grid's (framework_plan.md,
        // Section 108.10), and every reader of the rows takes them as a response along frequency
        if (nrows >= 1 && !std::is_sorted(rows[0].begin(), rows[0].end())) {
            std::vector<size_t> order(rows[0].size());
            std::iota(order.begin(), order.end(), size_t{0});
            std::stable_sort(order.begin(), order.end(), [&](size_t a, size_t b) { return rows[0][a] < rows[0][b]; });
            for (auto& row : rows) {
                std::vector<double> sorted(row.size());
                for (size_t c = 0; c < order.size() && c < row.size(); ++c) sorted[c] = row[order[c]];
                row.swap(sorted);
            }
        }
        // the table as measured, before the normalization, for the value it is divided by (norm_db and norm_deg below)
        const std::vector<std::vector<double>> plain = normalized ? rows : std::vector<std::vector<double>>();
        // H1 travels un-normalized: its gain divided here by the magnitude of the 1 kHz value in the result's info. The
        // phase stays as measured: dividing it by the phase at 1 kHz too would turn the response by one angle at every
        // frequency, which no response with real coefficients does (framework_plan.md, Sections 113.9 and 115).
        if (normalized && nrows >= 3) {
            for (size_t c = 0; c < rows[1].size(); ++c) rows[1][c] -= info.norm_db;
        }
        const std::vector<std::vector<double>> measured = rows;
        const bool filtered = (res->h.flags & RESF_FILTERED) != 0;
        // the points measured so far: while the run measures, after it was cancelled or failed, or while columns are
        // still missing (Section 13.2)
        const bool partial = (res->h.flags & RESF_PARTIAL) != 0 || behind;
        // A large table's partial results go out less often, about 4000 columns a second at most (a complete one
        // always): its message carries the whole table.
        const double now_s = std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
        const bool send = !partial || now_s - g_table_sent_s >= 2.5e-4 * static_cast<double>(g_table_have);
        if (send) {
        g_table_sent_s = now_s;
            if (filtered) fra_unfilter(&rows, static_cast<int>(info.response_channel), info.reference_channel, normalized);
            bool cal_changed = false;
            if (g_cal && g_cal->fra_correct) {
                cal_changed = g_cal->fra_correct(&rows, static_cast<int>(info.response_channel), info.reference_channel,
                                                 filtered);
            }
            if (normalized && cal_changed && g_cal && g_cal->eq_response) {
                std::complex<double> hr = g_cal->eq_response(static_cast<int>(info.response_channel), 1000.0);
                std::complex<double> hq =
                    info.reference_channel >= 0 ? g_cal->eq_response(info.reference_channel, 1000.0) : std::complex<double>(1.0, 0.0);
                fra_renormalize(&rows, hr / hq);
            }
            fra_thd_follows(measured, &rows);
            // The value at 1 kHz that the normalized H1 was divided by, after the filter's and the calibration's
            // corrections, so that a page adding it to H1's gain and phase gets the corrected H1 as measured (the FRA
            // history's 1k Norm switch; framework_plan.md, Section 88): the same corrections on the table before its
            // normalization, against the normalized rows at the first point both have. Every correction multiplies
            // each point by a factor of its own frequency and the normalization divides by one constant, so the
            // difference is the same at every point. The normalization divides by a magnitude (Section 115), so
            // norm_deg comes out 0; it stays in the message, as results kept from before carry the phase they were
            // divided by there.
            double norm_db = kNaN, norm_deg = kNaN;
            if (normalized && plain.size() >= 3 && rows.size() >= 3) {
                std::vector<std::vector<double>> un = plain;
                if (filtered) fra_unfilter(&un, static_cast<int>(info.response_channel), info.reference_channel, false);
                if (g_cal && g_cal->fra_correct)
                    g_cal->fra_correct(&un, static_cast<int>(info.response_channel), info.reference_channel, filtered);
                for (size_t c = 0; c < rows[1].size() && c < un[1].size(); ++c) {
                    if (std::isfinite(un[1][c]) && std::isfinite(rows[1][c]) && std::isfinite(un[2][c]) &&
                        std::isfinite(rows[2][c])) {
                        norm_db = un[1][c] - rows[1][c];
                        const double p = un[2][c] - rows[2][c];
                        norm_deg = p - 360.0 * std::floor((p + 180.0) / 360.0);
                        break;
                    }
                }
            }

            yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
            yyjson_mut_val* o = yyjson_mut_obj(d);
            jset_str(d, o, "type", "fra_result");
            jset_int(d, o, "run", static_cast<int64_t>(info.run_id));
            // a run the Impedance page started: the FRA page leaves it to that page (ui_audit.md, ACT-1)
            if (impedance_started_run(static_cast<int64_t>(info.run_id))) jset_str(d, o, "origin", "impedance");
            jset_num(d, o, "level_dbfs", info.level_dbfs);
            jset_num(d, o, "settle_ms", 1000.0 * info.settle_s);
            // the shortest and the longest step's dwell: each step dwells by its own frequency (plan Section 90)
            jset_num(d, o, "dwell_ms", 1000.0 * info.dwell_s);
            jset_num(d, o, "dwell_max_ms", 1000.0 * std::max(info.dwell_max_s, info.dwell_s));
            jset_num(d, o, "offset_frames", info.offset_frames);
            jset_num(d, o, "sample_rate", res->h.sample_rate);
            jset_int(d, o, "output", static_cast<int64_t>(info.output_channel));
            jset_int(d, o, "response", static_cast<int64_t>(info.response_channel));
            jset_int(d, o, "reference", static_cast<int64_t>(info.reference_channel));
            jset_bool(d, o, "normalized", normalized);
            if (std::isfinite(norm_db) && std::isfinite(norm_deg)) {
                jset_num(d, o, "norm_db", norm_db);
                jset_num(d, o, "norm_deg", norm_deg);
            }
            yyjson_mut_val* jrows = yyjson_mut_arr(d);
            for (const auto& row : rows) {
                yyjson_mut_val* jr = yyjson_mut_arr(d);
                for (double v : row) {
                    if (std::isfinite(v)) yyjson_mut_arr_append(jr, yyjson_mut_real(d, v));
                    else yyjson_mut_arr_append(jr, yyjson_mut_null(d));
                }
                yyjson_mut_arr_append(jrows, jr);
            }
            jset_val(d, o, "rows", jrows);
            jset_bool(d, o, "filtered", filtered);
            if (partial) jset_bool(d, o, "partial", true);  // left out of a complete result, which stays as it was
            g_result_json = json_text(d, o);
            yyjson_mut_doc_free(d);

            emit_view(g_result_json);
            // the Impedance page's step takes the run's complete result; its device sweep shows the points so far as
            // well (impedance_plan.md, Section 9.6), and its result bar the dwells as fra_result gives them (9.8)
            const double dwell_lo_ms = 1000.0 * info.dwell_s;
            const double dwell_hi_ms = 1000.0 * std::max(info.dwell_max_s, info.dwell_s);
            if (!partial)
                impedance_on_fra_result(static_cast<int64_t>(info.run_id), rows, info.reference_channel,
                                        static_cast<int64_t>(info.response_channel), dwell_lo_ms, dwell_hi_ms);
            else
                impedance_on_fra_partial(static_cast<int64_t>(info.run_id), rows, info.reference_channel,
                                         static_cast<int64_t>(info.response_channel), dwell_lo_ms, dwell_hi_ms);
        }
    }

    // the external mode's result (Section 13.14): every newer one, the last of an ended run sent whatever its age
    Result local_x = {};
    const Result* x_res = nullptr;
    if (g_test_mode) {
        if (g_test_x != nullptr && g_test_x->number > g_x_number) {
            x_res = g_test_x;
            g_test_x = nullptr;
        }
    } else if (mapping != nullptr && results_slot(mapping, "xresponse") != nullptr &&
               results_read_slot(mapping, "xresponse", g_x_number, &local_x)) {
        x_res = &local_x;
    }
    if (x_res != nullptr) {
        // idle, complete, cancelled or failed (kFraStates): the run has ended, and its last result goes out now
        const bool ended = phase_i == 0 || phase_i == 3 || phase_i == 4 || phase_i == 5;
        if (x_result(*x_res, ended)) g_x_number = x_res->number;
    }

    Result local_imp = {};
    const Result* imp_res = nullptr;
    if (g_test_mode) {
        if (g_test_imp != nullptr && g_test_imp->number > g_impulse_number) {
            imp_res = g_test_imp;
            g_test_imp = nullptr;
        }
    } else if (mapping != nullptr && results_slot(mapping, "impulse") != nullptr &&
               results_read_slot(mapping, "impulse", g_impulse_number, &local_imp)) {
        imp_res = &local_imp;
    }

    if (imp_res != nullptr) {
        FraImpulse imp = {};
        if (fra_impulse_from_result(*imp_res, &imp)) {
            g_impulse_number = imp_res->number;
            if (imp.filtered) {
                imp.unfilter = filter_ratio(static_cast<int>(imp.response), imp.reference);
                imp.has_unfilter = true;
            }
            g_impulse = std::move(imp);
            g_has_impulse = true;
            g_gated_json.clear();
            ++g_impulse_gen;  // the gate cache's check (finding 6)
            g_harmonics_json.clear();
            g_room_json.clear();
            g_sti_json.clear();
            g_sti_mtf = StiMtf{};
            yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
            std::string msg = json_text(d, fra_impulse_json(d, g_impulse));
            yyjson_mut_doc_free(d);
            emit_view(msg);
            // The harmonics of a synchronised sweep, once per run, after its impulse (interfaces.md, Section 13.3):
            // a few transforms of the windows, milliseconds.
            const SweepHarmonics harm = sweep_harmonics(g_impulse, g_impulse.has_unfilter ? &g_impulse.unfilter : nullptr);
            if (harm.ok) {
                yyjson_mut_doc* hd = yyjson_mut_doc_new(nullptr);
                g_harmonics_json = json_text(hd, sweep_harmonics_json(hd, harm));
                yyjson_mut_doc_free(hd);
                emit_view(g_harmonics_json);
            }
            // The room-acoustic parameters, once per run, after the impulse (interfaces.md, Section 13.4): eight
            // octave filters and the decay fits, milliseconds.
            const RoomResult room = room_acoustics(g_impulse);
            if (room.ok) {
                yyjson_mut_doc* rd = yyjson_mut_doc_new(nullptr);
                g_room_json = json_text(rd, room_acoustics_json(rd, room));
                yyjson_mut_doc_free(rd);
                emit_view(g_room_json);
            }
            // The speech transmission index (framework_plan.md, Section 106): the response's transfer per octave once
            // per run, seven filters and fourteen sums each; the levels are applied again when they change.
            g_sti_mtf = sti_mtf(g_impulse);
            if (room.ok) sti_attach_room(&g_sti_mtf, room);
            if (g_sti_mtf.ok || !g_sti_mtf.message.empty()) {
                g_sti_json = sti_message_now();
                emit_view(g_sti_json);
            }
        }
    }

    if (g_status_json != status_json) {
        g_status_json = status_json;
        // an alignment's status reaches the Sweeps page too, whose Align delay may have started it (Section 89.7)
        if (run > 0 && total == 0 && run != g_x_run) emit_align_views(g_status_json);
        else emit_view(g_status_json);
        impedance_on_fra_status(g_status_json);
    }
    if (g_align_dirty) query_align();
    g_polling = false;
}

void spawn_poll_fra() {
    if (g_polling) return;
    g_polling = true;
    gw_spawn([]() { poll_fra_body(); });
}

int r_impulse_data(mg_connection* c, void*) {
    const mg_request_info* ri = mg_get_request_info(c);
    if (ri == nullptr || std::strcmp(ri->request_method, "GET") != 0) {  // a GET route only, as aiohttp's add_get
        http_send(c, 405, "text/plain", "405: Method Not Allowed", "Allow: GET\r\n");
        return 405;
    }
    std::string uri = ri->local_uri ? ri->local_uri : "";
    const std::string prefix = "/fra/impulse/";
    if (uri.size() <= prefix.size() || uri.compare(0, prefix.size(), prefix) != 0) {
        http_not_found(c);
        return 404;
    }
    const std::string run_str = uri.substr(prefix.size());
    const bool wav = http_query(c, "wav") == "1";

    std::string body, ctype, filename;
    gw_lock();
    const bool ok = fra_impulse_http_body(run_str, wav, &body, &ctype, &filename);
    gw_unlock();
    if (!ok) {
        http_not_found(c);
        return 404;
    }
    std::string hdrs = "Cache-Control: no-store\r\n";
    if (!filename.empty()) hdrs = "Content-Disposition: attachment; filename=\"" + filename + "\"\r\n" + hdrs;
    http_send(c, 200, ctype.c_str(), body, hdrs.c_str());
    return 200;
}

}  // namespace

// ---- public API (fra.h) ------------------------------------------------------------------------------------------------

const char* fra_phase() { return g_phase.c_str(); }
bool fra_running() { return g_phase == "aligning" || g_phase == "measuring" || g_phase == "analyzing"; }
const std::string& fra_result_json() { return g_result_json; }
const FraImpulse* fra_impulse() { return g_has_impulse ? &g_impulse : nullptr; }
const std::string& fra_gated_json() { return g_gated_json; }
const std::string& fra_harmonics_json() { return g_harmonics_json; }
const std::string& fra_room_json() { return g_room_json; }
const std::string& fra_sti_json() { return g_sti_json; }

void fra_sti_refresh() {
    if (!g_has_impulse || (!g_sti_mtf.ok && g_sti_mtf.message.empty())) return;
    g_sti_json = sti_message_now();
    emit_view(g_sti_json);
}

void fra_set_sweep_running_hook(bool (*running)()) { g_sweep_running = running; }
void fra_set_calibration_hooks(const FraCalibrationHooks* hooks) { g_cal = hooks; }
void fra_set_send_hook(void (*hook)(int target, int page, const std::string& text)) { g_send_hook = hook; }

void fra_set_test_results(const Result* fra_res, const Result* impulse_res) {
    g_test_mode = true;
    g_test_fra = fra_res;
    g_test_imp = impulse_res;
}

void fra_set_test_xresult(const Result* x_res) {
    g_test_mode = true;
    g_test_x = x_res;
}

void fra_poll_once_for_check() { poll_fra_body(); }

void fra_set_gate_hook_for_check(void (*hook)()) { g_gate_unlocked_hook = hook; }

void fra_set_impulse_for_check(const FraImpulse* imp) {
    if (imp) {
        g_impulse = *imp;
        g_has_impulse = true;
        g_gated_json.clear();
        ++g_impulse_gen;  // the gate cache's check (finding 6)
        g_harmonics_json.clear();
        g_room_json.clear();
        g_sti_json.clear();
        g_sti_mtf = StiMtf{};
    } else {
        g_has_impulse = false;
        g_impulse = FraImpulse{};
        g_gated_json.clear();
        ++g_impulse_gen;  // the gate cache's check (finding 6)
        g_harmonics_json.clear();
        g_room_json.clear();
        g_sti_json.clear();
        g_sti_mtf = StiMtf{};
    }
}

bool fra_impulse_http_body(const std::string& run_str, bool wav, std::string* body, std::string* content_type,
                           std::string* filename) {
    if (!g_has_impulse || run_str != std::to_string(g_impulse.run)) return false;
    if (wav) {
        *body = fra_impulse_wav(g_impulse);
        *content_type = "audio/wav";
        *filename = "fra-run-" + std::to_string(g_impulse.run) + "-impulse.wav";
    } else {
        body->assign(reinterpret_cast<const char*>(g_impulse.samples.data()),
                     g_impulse.samples.size() * sizeof(float));
        *content_type = "application/octet-stream";
        filename->clear();
    }
    return true;
}

// ---- modules.h ---------------------------------------------------------------------------------------------------------

void fra_init() {
    g_polling = false;
    g_next_poll = 0.0;
    g_phase = "idle";
    g_status_json.clear();
    g_status_run = -1;
    g_started_run = 0;
    g_started_page = 0;
    g_result_number = 0;
    g_result_json.clear();
    fra_table_clear();
    g_impulse_number = 0;
    g_has_impulse = false;
    g_impulse = FraImpulse{};
    g_gated_json.clear();
    ++g_impulse_gen;  // the gate cache's check (finding 6)
    g_harmonics_json.clear();
    g_room_json.clear();
    g_sti_json.clear();
    g_sti_mtf = StiMtf{};
    g_test_mode = false;
    g_test_fra = nullptr;
    g_test_imp = nullptr;
    g_test_x = nullptr;
    g_x_number = 0;
    g_x_run = -1;
    g_x_sent_s = -1e300;
    g_align_dirty = true;
    g_align_json.clear();
    g_align_streams.clear();
    g_align_frames = g_align_quality = kNaN;
    g_align_packed = g_align_at = 0.0;
    store_default("fra_settings", "fra_settings");
}

// The FRA page's form, kept by the gateway so that every page and a preset find it (framework_plan.md, Section
// 86.14; interfaces.md, Section 13): the store's object "fra_settings", the defaults the page starts with.
static yyjson_mut_val* fra_settings() {
    yyjson_mut_val* c = jget(G->store.root, "fra_settings");
    if (c == nullptr || !yyjson_mut_is_obj(c)) c = store_default("fra_settings", "fra_settings");
    return c;
}

// {type: "fra", action: "settings", settings: {...}}: the form's fields merged into the kept settings, each only as
// the kind it has (jmerge_typed); the gate's taper may be null (the page's automatic taper). From any page, since a
// preset is loaded from whichever page's gear; nothing is sent to the engine and nothing is answered.
static void fra_settings_message(const Msg* m) {
    yyjson_val* st = mget(m, "settings");
    if (st == nullptr || !yyjson_is_obj(st)) return;
    yyjson_mut_val* c = fra_settings();
    std::vector<std::string> refused;
    jmerge_typed(G->store.doc, c, st, &refused);
    yyjson_val* gate = yyjson_obj_get(st, "gate");
    yyjson_val* taper = gate != nullptr && yyjson_is_obj(gate) ? yyjson_obj_get(gate, "taper_ms") : nullptr;
    yyjson_mut_val* cg = jget(c, "gate");
    if (taper != nullptr && yyjson_is_null(taper) && cg != nullptr && yyjson_mut_is_obj(cg))
        jset_null(G->store.doc, cg, "taper_ms");
    G->state_dirty = true;
}

bool fra_route_init() {
    server_route("/fra/impulse/", r_impulse_data);
    return true;
}

void fra_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    jset_bool(d, m, "fra_available", fra_slot_available());
    jset_str(d, m, "fra_phase", g_phase);
    jset_val(d, m, "fra_settings", jcopy(d, fra_settings()));
}

void fra_results_closed() {
    g_result_number = 0;
    g_x_number = 0;  // the external mode's slot went with the mapping (Section 13.14)
    g_x_run = -1;
    g_result_json.clear();
    fra_table_clear();
    g_impulse_number = 0;
    g_has_impulse = false;
    g_impulse = FraImpulse{};
    g_gated_json.clear();
    ++g_impulse_gen;  // the gate cache's check (finding 6)
    g_harmonics_json.clear();
    g_room_json.clear();
    g_sti_json.clear();
    g_sti_mtf = StiMtf{};
    g_status_json.clear();
    g_status_run = -1;
    g_started_run = 0;  // the run went with the engine's results: nothing to wait for
    g_align_json.clear();  // the alignment was the engine's: the next engine is asked (Section 13.5)
    g_align_dirty = true;
    // No FRA runs without the engine: the phase goes back to idle with the results, so that the pages' headers stop
    // showing a run and the sweeper and impedance are free again, and the pages hear of it (gateway.py,
    // _close_results).
    if (g_phase != "idle") G->state_dirty = true;
    g_phase = "idle";
}

void fra_views_added(int page, unsigned added) {
    // the Sweeps page shares the delay kept (Section 89.7)
    if ((added & (1u << V_SWEEP)) && !(added & (1u << V_FRA)) && !g_align_json.empty()) emit_page(page, g_align_json);
    if (!(added & (1u << V_FRA))) return;
    if (!g_status_json.empty()) emit_page(page, g_status_json);
    if (!g_result_json.empty()) emit_page(page, g_result_json);
    if (!g_align_json.empty()) emit_page(page, g_align_json);
    if (g_has_impulse) {
        yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
        std::string msg = json_text(d, fra_impulse_json(d, g_impulse));
        yyjson_mut_doc_free(d);
        emit_page(page, msg);
        if (!g_harmonics_json.empty()) emit_page(page, g_harmonics_json);
        if (!g_room_json.empty()) emit_page(page, g_room_json);
        if (!g_sti_json.empty()) emit_page(page, g_sti_json);
    }
}

// The status is read while a page shows the FRA or the impedance view, and while a run aligns, measures or analyzes
// whatever the pages show: the generator's playing flag, the output icon, the filter editor's lock, the impedance
// page and the sweeper follow the phase read here, which would otherwise stay at that of a run whose page was closed.
void fra_tick(double t) {
    // a reopened stream: the engine drops the alignment it kept (Section 13.5), which the next poll reads
    const std::string streams = align_streams();
    if (streams != g_align_streams) {
        g_align_streams = streams;
        g_align_dirty = true;
    }
    if (t < g_next_poll || g_polling) return;
    const bool running = g_phase == "aligning" || g_phase == "measuring" || g_phase == "analyzing";
    // a Sweeps page shows the delay kept, which the poll reads (Section 89.7)
    if (!(running || view_wanted(V_FRA) || view_wanted(V_IMPEDANCE) || view_wanted(V_SWEEP))) return;
    if (!fra_slot_available()) return;
    g_next_poll = t + 0.25;
    spawn_poll_fra();
}

void fra_stop_output() {
    const bool running = g_phase == "aligning" || g_phase == "measuring" || g_phase == "analyzing";
    if (!g_polling && (running || view_wanted(V_FRA) || view_wanted(V_IMPEDANCE)) && fra_slot_available()) spawn_poll_fra();
}

// The run the page started last is going until a status names it, or a later run, in an end state. Idle for that run
// counts as an end too, so that a wait never outlives a run the engine no longer knows; a run is never seen as going
// without the engine's FRA, whose loss ends every run (fra_results_closed).
bool fra_run_going(int page) {
    if (page <= 0 || g_started_page != page || g_started_run <= 0) return false;
    if (!G->engine || !fra_slot_available()) return false;
    if (g_status_run > g_started_run) return false;
    if (g_status_run == g_started_run && (g_phase == "complete" || g_phase == "cancelled" || g_phase == "failed" ||
                                          g_phase == "idle"))
        return false;
    return true;
}

bool fra_handle(const char* kind, const Msg* m) {
    if (std::strcmp(kind, "fra") != 0) return false;
    if (mstr_is(m, "action", "settings")) {  // from any page (Section 86.14), before the view check below
        fra_settings_message(m);
        return true;
    }
    // the curve fit of a measurement the page sends, from any page: it needs neither the view nor the engine
    // (interfaces.md, Section 13.8)
    if (mstr_is(m, "action", "fit")) {
        fra_fit_message(m);
        return true;
    }
    if (mstr_is(m, "action", "fit_cancel")) {
        fra_fit_cancel(m);
        return true;
    }
    // Python checks `ws not in self._wanted("fra")`: ignore when the sender page does not show V_FRA (unless page == 0
    // in a unit check without a live WebSocket).
    // The Sweeps page shares the delay kept: a page that shows the sweep view may align and forget (Section 89.7).
    const bool shared = (mstr_is(m, "action", "align") || mstr_is(m, "action", "forget")) && m->page > 0 &&
                        (page_views(m->page) & (1u << V_SWEEP));
    if (m->page > 0 && !(page_views(m->page) & (1u << V_FRA)) && !shared) return true;

    const std::string action = mstr(m, "action", "");
    if ((action == "start" || action == "align") && g_sweep_running && g_sweep_running()) {
        emit_page(m->page, build_fra_reply(action.c_str(), false,
                                           "A sweep is running on the Sweeps page: cancel it first.", "", false, 0, 0));
        return true;
    }

    if (action == "gate") {
        yyjson_val* rev = mget(m, "revision");
        int64_t req_run = -1;
        const bool have_run = parse_int_arg(mget(m, "run"), &req_run);
        if (!g_has_impulse || !have_run || static_cast<uint64_t>(req_run) != g_impulse.run) {
            yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
            yyjson_mut_val* o = yyjson_mut_obj(d);
            jset_str(d, o, "type", "fra_gate");
            jset_str(d, o, "error", "The impulse response is no longer available.");
            if (rev != nullptr) jset_val(d, o, "revision", jcopy_imm(d, rev));
            else jset_null(d, o, "revision");
            emit_page(m->page, json_text(d, o));
            yyjson_mut_doc_free(d);
            return true;
        }
        const double start_ms = mnum(m, "start_ms", kNaN);
        const double end_ms = mnum(m, "end_ms", kNaN);
        const double taper_ms = mnum(m, "taper_ms", kNaN);
        yyjson_val* apv = mget(m, "at_peak");
        const bool at_peak = apv != nullptr && yyjson_is_true(apv);

        // Copy impulse and release G->mu during the FFT, matching Python's asyncio.to_thread(impulse.gate, ...). The
        // impulse's generation and this request's number go with the copy, for the gate cache below (finding 6).
        const FraImpulse imp_copy = g_impulse;
        const uint64_t gen = g_impulse_gen, request = ++g_gate_requests;
        gw_unlock();
        FraGateResult gr = fra_impulse_gate(imp_copy, start_ms, end_ms, taper_ms, at_peak);
        if (g_gate_unlocked_hook != nullptr) g_gate_unlocked_hook();
        gw_lock();

        if (!gr.ok) {
            yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
            yyjson_mut_val* o = yyjson_mut_obj(d);
            jset_str(d, o, "type", "fra_gate");
            jset_str(d, o, "error", gr.error);
            if (rev != nullptr) jset_val(d, o, "revision", jcopy_imm(d, rev));
            else jset_null(d, o, "revision");
            emit_page(m->page, json_text(d, o));
            yyjson_mut_doc_free(d);
            return true;
        }
        if (imp_copy.has_unfilter) fra_gate_divide(&gr, imp_copy.unfilter);
        if (g_cal && g_cal->gate_correct) g_cal->gate_correct(&gr, imp_copy);

        // The gated response (without revision) for snapshots and the Files page: kept only for the impulse still kept
        // (the poller may have replaced it while the lock was released, a later partial average of the same run
        // included) and only from the newest request to finish, so that the cache never pairs the newest impulse with
        // another one's gate or an older gate (fra_impulse_review.md, finding 6). The page gets its reply in either
        // case; its revision decides whether it shows it.
        if (gen == g_impulse_gen && request > g_gated_request) {
            yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
            g_gated_json = json_text(d, fra_gate_json(d, imp_copy, gr, nullptr));
            yyjson_mut_doc_free(d);
            g_gated_request = request;
        }
        {
            yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
            yyjson_mut_val* o = fra_gate_json(d, imp_copy, gr, rev);
            if (rev == nullptr) jset_null(d, o, "revision");
            emit_page(m->page, json_text(d, o));
            yyjson_mut_doc_free(d);
        }
        return true;
    }

    // The decay views of the impulse kept (interfaces.md, Section 13.10): computed from a copy with the lock released,
    // as the gate is, and sent to the page that asked.
    if (action == "decay") {
        yyjson_val* rev = mget(m, "revision");
        int64_t req_run = -1;
        const bool have_run = parse_int_arg(mget(m, "run"), &req_run);
        DecayRequest rq;
        DecayResult res;
        bool whole = true;
        auto whole_of = [&](const char* key, int def) {
            const double v = mnum(m, key, def);
            if (!std::isfinite(v) || v != std::floor(v) || std::fabs(v) > 1e6) {
                whole = false;
                return def;
            }
            return static_cast<int>(v);
        };
        rq.low_hz = mnum(m, "low_hz", rq.low_hz);
        rq.high_hz = mnum(m, "high_hz", rq.high_hz);
        rq.rise_ms = mnum(m, "rise_ms", rq.rise_ms);
        rq.window_ms = mnum(m, "window_ms", rq.window_ms);
        rq.range_ms = mnum(m, "range_ms", rq.range_ms);
        rq.periods = mnum(m, "periods", rq.periods);
        rq.slices = whole_of("slices", rq.slices);
        rq.ppo = whole_of("ppo", rq.ppo);
        rq.smoothing = whole_of("smoothing", rq.smoothing);
        rq.bandwidth = whole_of("bandwidth", rq.bandwidth);
        if (!decay_view_of(mstr(m, "view", "window"), &rq.view)) res.error = "Choose the view: window, csd or burst.";
        else if (!whole)
            res.error = "Enter whole numbers for the slices, the points per octave, the smoothing and the band.";
        else if (!g_has_impulse || !have_run || static_cast<uint64_t>(req_run) != g_impulse.run)
            res.error = "The impulse response is no longer available.";
        if (res.error.empty()) {
            const FraImpulse imp_copy = g_impulse;
            gw_unlock();
            res = decay_compute(imp_copy, rq);
            gw_lock();
        }
        yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
        yyjson_mut_val* o = decay_json(d, res, rq, have_run && req_run >= 0 ? static_cast<uint64_t>(req_run) : 0, rev);
        emit_page(m->page, json_text(d, o));
        yyjson_mut_doc_free(d);
        return true;
    }

    // Time-domain impulse and step response from a stepped-sine/measured frequency response (direct IFFT) or a
    // pole-zero curve fit (analytical continuous-time model). Runs with G->mu released and replies only to m->page.
    if (action == "time_response") {
        yyjson_val* req_id = mget(m, "id");
        const std::string mode = mstr(m, "mode", "ifft");
        auto push_num_arr = [](yyjson_mut_doc* d, const std::vector<double>& v) {
            yyjson_mut_val* a = yyjson_mut_arr(d);
            for (double x : v) {
                if (std::isfinite(x)) yyjson_mut_arr_append(a, yyjson_mut_real(d, x));
                else yyjson_mut_arr_append(a, yyjson_mut_null(d));
            }
            return a;
        };
        if (mode == "pz") {
            const double gain = mnum(m, "gain", kNaN);
            const double delay = mnum(m, "delay", 0.0);
            const double t_start_ms = mnum(m, "t_start_ms", -5.0);
            const double t_end_ms = mnum(m, "t_end_ms", 50.0);
            const int n_points = static_cast<int>(std::clamp(std::llround(mnum(m, "n_points", 1000.0)), 2ll, 4096ll));
            auto read_roots = [&](const char* key, std::vector<std::complex<double>>* out) {
                yyjson_val* arr = mget(m, key);
                if (!arr || !yyjson_is_arr(arr)) return;
                size_t idx = 0, max = 0;
                yyjson_val* item = nullptr;
                yyjson_arr_foreach(arr, idx, max, item) {
                    if (!yyjson_is_arr(item) || yyjson_arr_size(item) < 2) continue;
                    yyjson_val* rv = yyjson_arr_get(item, 0);
                    yyjson_val* iv = yyjson_arr_get(item, 1);
                    if (!yyjson_is_num(rv) || !yyjson_is_num(iv)) continue;
                    out->emplace_back(yyjson_get_num(rv), yyjson_get_num(iv));
                }
            };
            std::vector<std::complex<double>> compact_z, compact_p;
            read_roots("zeros", &compact_z);
            read_roots("poles", &compact_p);
            const auto zeros = pz_expand(compact_z);
            const auto poles = pz_expand(compact_p);

            gw_unlock();
            PzTimeResult tr = pz_time_response(gain, delay, zeros, poles, t_start_ms * 1e-3, t_end_ms * 1e-3, n_points);
            gw_lock();

            yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
            yyjson_mut_val* o = yyjson_mut_obj(d);
            jset_str(d, o, "type", "fra_time");
            jset_str(d, o, "mode", "pz");
            if (req_id) jset_val(d, o, "id", jcopy_imm(d, req_id));
            else jset_null(d, o, "id");
            jset_bool(d, o, "ok", tr.ok);
            if (!tr.ok) {
                jset_str(d, o, "error", tr.error);
            } else {
                if (!tr.note.empty()) jset_str(d, o, "note", tr.note);
                jset_bool(d, o, "has_delta", tr.has_delta);
                jset_num(d, o, "delta_weight", tr.delta_weight);
                jset_num(d, o, "delay_s", tr.delay_s);
                std::vector<double> t_ms(tr.t_s.size());
                for (size_t i = 0; i < tr.t_s.size(); ++i) t_ms[i] = tr.t_s[i] * 1000.0;
                jset_val(d, o, "t_ms", push_num_arr(d, t_ms));
                jset_val(d, o, "impulse", push_num_arr(d, tr.impulse));
                jset_val(d, o, "step", push_num_arr(d, tr.step));
                if (std::isfinite(tr.steady_state)) jset_num(d, o, "steady_state", tr.steady_state);
                else jset_null(d, o, "steady_state");
                if (std::isfinite(tr.step_rise_ms)) jset_num(d, o, "step_rise_ms", tr.step_rise_ms);
                else jset_null(d, o, "step_rise_ms");
                if (std::isfinite(tr.step_overshoot_pct)) jset_num(d, o, "step_overshoot_pct", tr.step_overshoot_pct);
                else jset_null(d, o, "step_overshoot_pct");
            }
            emit_page(m->page, json_text(d, o));
            yyjson_mut_doc_free(d);
            return true;
        }

        // mode == "measured": the newest impulse's samples, padded four times as finely (framework_plan.md, Section
        // 180.3, way (a)), for the Time response panel; the run must be the one whose impulse the gateway keeps.
        if (mode == "measured") {
            int64_t req_run = -1;
            const bool have_run = parse_int_arg(mget(m, "run"), &req_run);
            FraTimeMeasuredRequest mq;
            yyjson_val* apv = mget(m, "at_peak");
            mq.at_peak = apv != nullptr && yyjson_is_true(apv);
            mq.pre_ms = mnum(m, "pre_ms", 5.0);
            mq.post_ms = mnum(m, "post_ms", 50.0);
            mq.ratio = mnum(m, "ratio", 1.0);
            FraTimeResult tr;
            if (!g_has_impulse || !have_run || static_cast<uint64_t>(req_run) != g_impulse.run) {
                tr.error = "The impulse response is no longer available.";
            } else {
                const FraImpulse imp_copy = g_impulse;  // copied under the lock, as for the gate
                gw_unlock();
                tr = fra_time_from_impulse(imp_copy, mq);
                gw_lock();
            }
            yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
            yyjson_mut_val* o = yyjson_mut_obj(d);
            jset_str(d, o, "type", "fra_time");
            jset_str(d, o, "mode", "measured");
            if (req_id) jset_val(d, o, "id", jcopy_imm(d, req_id));
            else jset_null(d, o, "id");
            jset_bool(d, o, "ok", tr.ok);
            if (!tr.ok) {
                jset_str(d, o, "error", tr.error);
            } else {
                jset_num(d, o, "sample_rate", tr.sample_rate);
                jset_int(d, o, "n_fft", tr.n_fft);
                jset_int(d, o, "oversample", tr.oversample);
                jset_num(d, o, "t0_ms", tr.t0_ms);
                jset_num(d, o, "dt_ms", tr.dt_ms);
                jset_val(d, o, "impulse", push_num_arr(d, tr.impulse));
                jset_val(d, o, "step", push_num_arr(d, tr.step));
                jset_num(d, o, "steady_state", tr.steady_state);
            }
            emit_page(m->page, json_text(d, o));
            yyjson_mut_doc_free(d);
            return true;
        }

        // Default: mode == "ifft" from a measured frequency response.
        FraTimeRequest rq;
        auto read_dbl_arr = [&](const char* key, std::vector<double>* out) {
            yyjson_val* arr = mget(m, key);
            if (!arr || !yyjson_is_arr(arr)) return;
            out->reserve(yyjson_arr_size(arr));
            size_t idx = 0, max = 0;
            yyjson_val* item = nullptr;
            yyjson_arr_foreach(arr, idx, max, item) {
                out->push_back(yyjson_is_num(item) ? yyjson_get_num(item) : kNaN);
            }
        };
        read_dbl_arr("f", &rq.freq_hz);
        read_dbl_arr("mag_db", &rq.mag_db);
        read_dbl_arr("phase_deg", &rq.phase_deg);
        rq.sample_rate = mnum(m, "sample_rate", 48000.0);
        yyjson_val* dcv = mget(m, "dc_hold");
        rq.dc_hold = (dcv == nullptr) || yyjson_is_true(dcv);
        rq.pre_ms = mnum(m, "pre_ms", 5.0);
        rq.post_ms = mnum(m, "post_ms", 50.0);

        gw_unlock();
        FraTimeResult tr = fra_time_from_response(rq);
        gw_lock();

        yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
        yyjson_mut_val* o = yyjson_mut_obj(d);
        jset_str(d, o, "type", "fra_time");
        jset_str(d, o, "mode", "ifft");
        if (req_id) jset_val(d, o, "id", jcopy_imm(d, req_id));
        else jset_null(d, o, "id");
        jset_bool(d, o, "ok", tr.ok);
        if (!tr.ok) {
            jset_str(d, o, "error", tr.error);
        } else {
            if (!tr.warning.empty()) jset_str(d, o, "warning", tr.warning);
            jset_num(d, o, "sample_rate", tr.sample_rate);
            jset_int(d, o, "n_fft", tr.n_fft);
            jset_int(d, o, "oversample", tr.oversample);
            jset_num(d, o, "t0_ms", tr.t0_ms);
            jset_num(d, o, "dt_ms", tr.dt_ms);
            jset_val(d, o, "impulse", push_num_arr(d, tr.impulse));
            jset_val(d, o, "step", push_num_arr(d, tr.step));
            jset_num(d, o, "steady_state", tr.steady_state);
            jset_num(d, o, "peak_impulse", tr.peak_impulse);
            jset_num(d, o, "peak_time_ms", tr.peak_time_ms);
            if (std::isfinite(tr.step_rise_ms)) jset_num(d, o, "step_rise_ms", tr.step_rise_ms);
            else jset_null(d, o, "step_rise_ms");
            if (std::isfinite(tr.step_overshoot_pct)) jset_num(d, o, "step_overshoot_pct", tr.step_overshoot_pct);
            else jset_null(d, o, "step_overshoot_pct");
        }
        emit_page(m->page, json_text(d, o));
        yyjson_mut_doc_free(d);
        return true;
    }

    // Minimum phase, excess phase, and minimum/excess group delay from a measured frequency response.
    // Runs with G->mu released and replies only to m->page.
    if (action == "min_phase") {
        yyjson_val* req_id = mget(m, "id");
        FraMinPhaseRequest rq;
        auto read_dbl_arr = [&](const char* key, std::vector<double>* out) {
            yyjson_val* arr = mget(m, key);
            if (!arr || !yyjson_is_arr(arr)) return;
            out->reserve(yyjson_arr_size(arr));
            size_t idx = 0, max = 0;
            yyjson_val* item = nullptr;
            yyjson_arr_foreach(arr, idx, max, item) {
                out->push_back(yyjson_is_num(item) ? yyjson_get_num(item) : kNaN);
            }
        };
        read_dbl_arr("f", &rq.freq_hz);
        read_dbl_arr("mag_db", &rq.mag_db);
        read_dbl_arr("phase_deg", &rq.phase_deg);
        yyjson_val* uv = mget(m, "phase_unwrapped");
        rq.phase_unwrapped = (uv != nullptr && yyjson_is_true(uv));

        gw_unlock();
        FraMinPhaseResult mp = fra_min_phase(rq);
        gw_lock();

        auto push_num_arr = [](yyjson_mut_doc* d, const std::vector<double>& v) {
            yyjson_mut_val* a = yyjson_mut_arr(d);
            for (double x : v) {
                if (std::isfinite(x)) yyjson_mut_arr_append(a, yyjson_mut_real(d, x));
                else yyjson_mut_arr_append(a, yyjson_mut_null(d));
            }
            return a;
        };
        yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
        yyjson_mut_val* o = yyjson_mut_obj(d);
        jset_str(d, o, "type", "fra_min_phase");
        if (req_id) jset_val(d, o, "id", jcopy_imm(d, req_id));
        else jset_null(d, o, "id");
        jset_bool(d, o, "ok", mp.ok);
        if (!mp.ok) {
            jset_str(d, o, "error", mp.error);
        } else {
            jset_val(d, o, "min_phase_deg", push_num_arr(d, mp.min_phase_deg));
            jset_val(d, o, "min_gd_s", push_num_arr(d, mp.min_gd_s));
            if (!mp.excess_phase_deg.empty()) {
                jset_val(d, o, "excess_phase_deg", push_num_arr(d, mp.excess_phase_deg));
                jset_val(d, o, "excess_gd_s", push_num_arr(d, mp.excess_gd_s));
            }
        }
        emit_page(m->page, json_text(d, o));
        yyjson_mut_doc_free(d);
        return true;
    }

    CmdResult reply = {};
    std::string warning;
    if (action == "cancel") {
        reply = gw_cmd(CMD_FRA_CANCEL);
        if (cmd_ok(&reply) && !g_polling && fra_slot_available()) spawn_poll_fra();
    } else if (action == "start") {
        const bool swept = mstr_is(m, "method", "impulse");
        std::vector<double> args = {mnum(m, "low_hz", 0.0), mnum(m, "high_hz", 0.0), mnum(m, "dbfs", 0.0)};
        if (swept) {
            args.push_back(mnum(m, "sweep_s", 0.0));
            args.push_back(mnum(m, "tail_s", 0.0));
            args.push_back(mnum(m, "trigger_level", 0.05));
            args.push_back(mnum(m, "excitation", 0.0));
            args.push_back(mnum(m, "order", 15.0));
        } else {
            args.push_back(mnum(m, "settle_ms", 0.0) / 1000.0);
            args.push_back(mnum(m, "dwell_ms", 0.0) / 1000.0);
            yyjson_val* nv = mget(m, "normalize");
            args.push_back((nv != nullptr && yyjson_is_true(nv)) ? 1.0 : 0.0);
        }

        int64_t a0 = 0, out_ch = 0, resp_ch = 0, ref_ch = 0;
        bool ok_args = true;
        // the stepped sine's automatic refinement (framework_plan.md, Section 108.10; interfaces.md, Section 13.7)
        RefineSettings refine;
        std::string refine_err;
        const bool refine_ok = swept || refine_settings_from_json(mget(m, "refine"), &refine, nullptr, &refine_err);
        // the stepped sine's automatic level (framework_plan.md, Section 143.7; interfaces.md, Section 13.11)
        AutoLevelSettings autolevel;
        std::string auto_err;
        const bool auto_ok = swept || auto_level_from_json(mget(m, "auto_level"), &autolevel, &auto_err);
        if (swept) {
            // iargs[0]: the periods averaged in bits 0 to 15, and bit 16 when `level` is "rms" (the level asked for is
            // the excitation's rms re a full-scale sine's, not its peak; interfaces.md, Section 13)
            yyjson_val* rv = mget(m, "repeats");
            if (rv == nullptr) a0 = 4;
            else ok_args = parse_int_arg(rv, &a0);
            ok_args = ok_args && a0 >= 0 && a0 <= 0xFFFF;
            yyjson_val* lv = mget(m, "level");
            if (lv != nullptr && !(yyjson_is_str(lv) && (mstr_is(m, "level", "rms") || mstr_is(m, "level", "peak"))))
                ok_args = false;
            if (ok_args && mstr_is(m, "level", "rms")) a0 |= int64_t{1} << 16;
            // bits 17 to 26 and 27 to 36: the excitation's margins below and above the analysis band in hundredths of
            // an octave (fra_impulse_review.md, finding 1, option B); absent, none. A margin outside 0 to 10.23
            // octaves goes as 10.23, which the engine refuses by name, as it does any margin above 4 octaves.
            const auto margin = [m](const char* key) -> int64_t {
                const double v = mnum(m, key, 0.0);
                return v >= 0.0 && v <= 10.23 ? static_cast<int64_t>(std::llround(v * 100.0)) : 1023;
            };
            a0 |= margin("excite_below_oct") << 17 | margin("excite_above_oct") << 27;
        } else {
            ok_args = parse_int_arg(mget(m, "points"), &a0);
        }
        // The External trigger (excitation 6) averaged over hits (framework_plan.md, Sections 176.3 and 176.9;
        // interfaces.md, Section 13.14): `hits`, how many hits to average, 1 (absent: the single hit and its impulse)
        // to 65535, in iargs[0] bits 37 to 52; and `tau_w_s`, the time constant in seconds of the exponential window
        // that weights the response of each hit from the trigger on (0: none), in args[7] in place of the sweep's
        // order, which the External trigger does not use.
        const bool external = swept && mnum(m, "excitation", 0.0) == 6.0;
        int64_t hits = 1;
        if (external) {
            if (yyjson_val* hv = mget(m, "hits")) ok_args = ok_args && parse_int_arg(hv, &hits);
            ok_args = ok_args && hits >= 1 && hits <= 0xFFFF;
            if (ok_args) a0 |= hits << 37;
            args[7] = mnum(m, "tau_w_s", 0.0);
        }
        ok_args = ok_args && parse_int_arg(mget(m, "output"), &out_ch) &&
                  parse_int_arg(mget(m, "response"), &resp_ch) &&
                  parse_int_arg(mget(m, "reference"), &ref_ch);
        auto in_i32 = [](int64_t v) { return v >= -2147483647LL && v <= 2147483647LL; };
        // command 73's iargs[0] is built here from checked parts, the margins above bit 31
        ok_args = ok_args && (swept || in_i32(a0)) && in_i32(out_ch) && in_i32(resp_ch) && in_i32(ref_ch);

        uint64_t mask = gen_fra_outputs_mask();
        if (ok_args && mhas(m, "outputs")) {
            int64_t mo = 0;
            if (!parse_int_arg(mget(m, "outputs"), &mo)) ok_args = false;
            else if (mo != 0) mask = static_cast<uint64_t>(mo) & 0xFFFFFFFFull;
        }
        mask &= 0xFFFFFFFFull;
        // No output ticked (framework_plan.md, Sections 176.8 to 176.10): the Stepped sine runs free, averaging the two
        // inputs, with `delay_s`, the response's lag behind the reference in seconds, in args[6]; the External trigger
        // plays nothing anyway; the other impulse methods would have nothing to play on.
        const bool no_output = mask == 0;
        const bool free_run = !swept && no_output;
        if (free_run) args.push_back(mnum(m, "delay_s", 0.0));
        // the runs whose results come from the slot "xresponse" (x_result)
        const bool x_start = free_run || (external && hits >= 2);

        if (!ok_args) {
            reply.status = -1;
            reply.result_code = -1;
            std::snprintf(reply.reply, sizeof(reply.reply), "Invalid measurement settings.");
        } else if (swept && no_output && !external) {
            reply.status = -1;
            reply.result_code = -1;
            std::snprintf(reply.reply, sizeof(reply.reply), "%s",
                          "No output is ticked: use the Stepped sine or External trigger.");
        } else if (!refine_ok) {
            reply.status = -1;
            reply.result_code = -1;
            std::snprintf(reply.reply, sizeof(reply.reply), "Invalid refinement settings.");
        } else if (!auto_ok) {
            reply.status = -1;
            reply.result_code = -1;
            std::snprintf(reply.reply, sizeof(reply.reply), "Invalid auto level settings.");
        } else {
            // the outputs in bits 32 to 63 and the lowest of them in bits 0 to 7; none for a run that plays nothing,
            // the free run marked by kFraFreeRunBit
            uint64_t packed = 0;
            if (mask != 0) {
                uint32_t lowest = 0;
                while ((mask >> lowest & 1ull) == 0) ++lowest;
                packed = (mask << 32) | static_cast<uint64_t>(lowest);
            }
            if (free_run) packed |= kFraFreeRunBit;
            yyjson_val* fv = mget(m, "filtered");
            const bool want_filtered = (fv != nullptr && yyjson_is_true(fv)) && filter_active();
            filter_set_fra_filtered(want_filtered);
            if (want_filtered) packed |= kFraFilteredBit;
            const int64_t packed_i64 = static_cast<int64_t>(packed);

            gen_set_fra_outputs_mask(static_cast<uint32_t>(mask));
            warning = gen_fra_warning(static_cast<uint32_t>(mask));

            const std::vector<int64_t> iargs = {a0, packed_i64, resp_ch, ref_ch};
            // code 22 right before the start, which takes it; the run's level is then the start's (the drive of its
            // first point), the level field showing Auto (framework_plan.md, Section 143.7)
            bool before_ok = true;  // codes 22 and 89, each sent only when asked for, accepted
            if (!swept && !free_run && autolevel.on) {
                args[2] = autolevel.start_dbfs;
                reply = gw_cmd_v(CMD_FRA_AUTO_LEVEL, 0,
                                 {autolevel.target_dbfs, autolevel.band_db, autolevel.ceiling_dbfs,
                                  autolevel.other_ceiling_dbfs, autolevel.start_dbfs},
                                 {1, static_cast<int64_t>(autolevel.hold), static_cast<int64_t>(autolevel.tries), 0},
                                 "", 2.0);
                before_ok = cmd_ok(&reply);
                if (!before_ok && reply.result_code == 5)
                    std::snprintf(reply.reply, sizeof(reply.reply), "This engine has no auto level.");
            }
            // code 89 right before the start, which takes it (an engine without it refuses a refining start)
            if (before_ok && !swept && !free_run && refine.on) {
                const int64_t flags = 1 | (refine.phase ? 2 : 0) | (refine.trend ? 4 : 0);
                reply = gw_cmd_v(CMD_FRA_REFINE, 0, {refine.threshold_db, refine.finest, refine.k, refine.phase_deg},
                                 {flags, refine.cap, 0, 0}, "", 2.0);
                before_ok = cmd_ok(&reply);
                if (!before_ok && reply.result_code == 5)
                    std::snprintf(reply.reply, sizeof(reply.reply), "This engine has no refinement.");
            }
            if (before_ok) reply = gw_cmd_v(swept ? CMD_FRA_SWEEP_START : CMD_FRA_START, 0, args, iargs, "", 2.0);
            // an external run's status and results are the slot "xresponse"'s (x_result), its status not an alignment's
            if (before_ok && x_start && cmd_ok(&reply)) g_x_run = static_cast<int64_t>(reply.results[0]);
            G->state_dirty = true;
        }
    } else if (action == "align") {
        // Align delay (framework_plan.md, Section 89; interfaces.md, Section 13.5): the pilot of `seconds` at `dbfs` on
        // the outputs Run would drive, found on the response input, kept by the engine for the stepped runs that
        // follow without a reference input.
        int64_t out_ch = 0, resp_ch = 0;
        bool ok_args = parse_int_arg(mget(m, "output"), &out_ch) && parse_int_arg(mget(m, "response"), &resp_ch) &&
                       out_ch >= 0 && out_ch < 256 && resp_ch >= 0 && resp_ch < 256;
        uint64_t mask = gen_fra_outputs_mask();
        if (ok_args && mhas(m, "outputs")) {
            int64_t mo = 0;
            if (!parse_int_arg(mget(m, "outputs"), &mo)) ok_args = false;
            else if (mo != 0) mask = static_cast<uint64_t>(mo) & 0xFFFFFFFFull;
        }
        mask &= 0xFFFFFFFFull;
        if (ok_args && mask == 0) ok_args = false;
        if (!ok_args) {
            reply.status = -1;
            reply.result_code = -1;
            std::snprintf(reply.reply, sizeof(reply.reply), "Invalid alignment settings.");
        } else {
            uint32_t lowest = 0;
            while ((mask >> lowest & 1ull) == 0) ++lowest;
            uint64_t packed = (mask << 32) | static_cast<uint64_t>(lowest);
            yyjson_val* fv = mget(m, "filtered");
            if (fv != nullptr && yyjson_is_true(fv) && filter_active()) packed |= kFraFilteredBit;
            gen_set_fra_outputs_mask(static_cast<uint32_t>(mask));
            warning = gen_fra_warning(static_cast<uint32_t>(mask));
            reply = gw_cmd_v(CMD_FRA_ALIGN, 0, {mnum(m, "dbfs", 0.0), mnum(m, "seconds", 0.0)},
                             {1, static_cast<int64_t>(packed), resp_ch, 0}, "", 2.0);
            G->state_dirty = true;
        }
    } else if (action == "forget") {
        reply = gw_cmd(CMD_FRA_ALIGN, 0, {}, {2});
        if (cmd_ok(&reply)) query_align();  // the page's line follows at once
    } else {
        return true;
    }

    const bool ok = cmd_ok(&reply);
    const bool has_run = ok && (action == "start" || action == "align");
    if (has_run) {  // what a REST request's wait follows (fra_run_going)
        g_started_run = static_cast<int64_t>(reply.results[0]);
        g_started_page = m->page;
    }
    emit_page(m->page, build_fra_reply(action.c_str(), ok, field_text(reply.reply, sizeof(reply.reply)),
                                       has_run ? warning : "", has_run,
                                       has_run ? static_cast<int64_t>(reply.results[0]) : 0,
                                       has_run ? static_cast<int64_t>(reply.results[1]) : 0));
    return true;
}
