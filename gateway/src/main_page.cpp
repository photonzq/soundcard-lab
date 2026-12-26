// The main page: the scope, its persistence, the spectrum, the spectrogram, the measurements and the readout. A port
// of frontend/gateway.py: _scope_args, _scope_set, _persist_set, _persist_message, _send_persist, _forget,
// _spectrum_count, _spectrum_set, _configure_spectrogram, _send_engine_traces, the spectrogram's part of _send_traces
// and _read, _spectrum_power, _trace_frames, _readout, _scope_message, _spectrum_message, the "spectrogram", "persist"
// and "measure" branches of handle(), the first part of _engine_setup, and the main page's fields of _state_message.
//
// The engine computes the scope, its persistence and the spectrum (interfaces.md, Sections 10, 11 and 24) and this part
// forwards them; the gateway computes the spectrogram rows (processing.h) and the measurements (measure.h, Section 15).
// The Python gateway's reference path, which computed the scope and the spectrum itself when the engine published no
// results mapping, is not ported: with no results mapping no scope and no spectrum are sent. Only the reference
// objects' settings are kept where the pages see them (the spectrum's settings as the reference spectrum accepted
// them, its hold, and the scope's run state).
#include "main_page.h"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <limits>

#include "defaults.h"
#include "gw.h"
#include "measure.h"
#include "modules.h"
#include "persistence.h"
#include "picture_deflate.h"
#include "processing.h"
#include "server.h"
#include "spectrum.h"
#include "trigger.h"
#include "zero_runs.h"

static const double kNaN = std::numeric_limits<double>::quiet_NaN();

// Binary messages (interfaces.md, Section 8): kinds and flags of the header.
enum { KIND_SCOPE = 1, KIND_SPECTRUM = 2, KIND_SPECTROGRAM = 3, KIND_PERSIST = 7, KIND_XY_PERSIST = 9 };
enum { FLAG_MINMAX = 1, FLAG_CROSS = 2, FLAG_CROSS_LINEAR = 4 };  // FLAG_CROSS, spectrum: the last row is the
// cross-spectrum of the pair; FLAG_CROSS_LINEAR: that row is the signed real part in linear values (cross form 5,
// framework_plan.md Section 96), not dB
// A persistence picture whose bytes are zero-run coded (zero_runs.h; interfaces.md, Section 24.5). The gateway's own
// flags start at bit 16 (Section 8): bits 0 to 15 are left to the engine's result flags, which the picture's message
// carries as they are and which grow upward (RESF_PARTIAL took bit 8).
constexpr uint32_t FLAG_ZERO_RUNS = 1u << 16;
// A persistence picture whose bytes (after the zero-run coding, when bit 16 is set) are deflated in the zlib format:
// the page inflates them first (picture_deflate.h; interfaces.md, Section 24.5).
constexpr uint32_t FLAG_DEFLATE = 1u << 18;
// A scope trace whose values hold m frames before and after the span, m in bits 24 to 31 (the engine's RESF_MARGIN;
// interfaces.md, Section 8; framework_plan.md, Section 155.11): x0 is the span's first frame's, value m + i its frame i.
constexpr uint32_t FLAG_MARGIN = 1u << 20;
static const int kScopePoints = 131072;         // the engine's scope slot holds this many values per channel
static const double kAutoTimeoutS = 0.25;
static const double kSpectrumPublishS = 1.0 / 30.0;  // the shortest time between two spectra the engine publishes
static double g_persist_rate = 10.0;  // persistence pictures per second of capture, at most (--persist-rate)

// The trigger's names by the engine's codes (trigger.h: TriggerType, TriggerSlope, TriggerMode, PulseCondition) and the
// window, average and cross-spectrum names by theirs (spectrum.h: WindowKind, AverageMode, CrossForm; processing.h).
static const char* const kTrigTypes[] = {"edge", "window", "pulse", "generator"};
static const char* const kTrigSlopes[] = {"rising", "falling", "either"};
static const char* const kTrigModes[] = {"auto", "normal", "single", "free"};
static const char* const kPulseConds[] = {"shorter", "longer", "inside", "outside"};
static_assert(TRIG_GENERATOR == 3 && SLOPE_EITHER == 2 && TRIG_FREE == 3 && PULSE_OUTSIDE == 3, "trigger codes");
static_assert(WIN_HFT144D == 7 && kWindowKinds == static_cast<uint32_t>(kProcWindows) && AVG_NONE == 3 &&
                  CROSS_REAL == 2 && CROSS_REAL_SIGNED == 5,
              "spectrum codes");
// The spectrum's window when a message or the state names none: Heinzel's HFT144D (framework_plan.md, Section 63).
static const char* const kSpectrumDefaultWindow = "hft144d";

// ---- the part's state ---------------------------------------------------------------------------------------------------

static uint64_t g_res_scope_n = 0, g_res_spec_n = 0, g_res_persist_n = 0;  // numbers of the results last read
// the scope's triggered average at full rate (slot 9, plan Section 52), for the measurements and the CSV
static uint64_t g_res_avg_n = 0;
static Result g_avg_res;
static bool g_have_avg_res = false;
static Result g_scope_res, g_spec_res, g_scratch;
static std::string g_coded;  // the latest persistence picture's zero-run coding, its buffer kept between pictures
static std::string g_deflated;  // and its deflated form, when this gateway deflates (picture_deflate.h)
static bool g_have_scope_res = false, g_have_spec_res = false;
// The Meters trend's log reads the engine's newest scope, scope average and spectrum for its readout whenever the
// pages' copies above are not taken in the gateway's pass: with no page open (send_engine_traces runs only for a page
// or the remote page) and under Hold plots, which the log ignores by the user's choice (framework_plan.md, Section 131).
// It keeps copies of its own, so that it changes neither what the pages show nor their kept measurements, and reads
// them without the take's effects on the pages (Single's stop, the spectrum's hold in the state, the frames sent).
static uint64_t g_log_scope_n = 0, g_log_avg_n = 0, g_log_spec_n = 0;  // numbers of the results the log read last
static Result g_log_scope, g_log_avg, g_log_spec;
static bool g_log_have_scope = false, g_log_have_avg = false, g_log_have_spec = false;
static uint64_t g_log_spec_takes = 0;  // the spectra the log took, counted across engines, for its kept measurements
static uint64_t g_log_scope_takes = 0;  // and its scope traces (with their averages), for its kept waveform readings
// The persistence (Section 24.4): the picture's size and each channel's level range follow the page's plot; the tag
// numbers the settings, so that a picture of older settings is not sent.
static int64_t g_persist_tag = 0;
static std::vector<PersistRange> g_persist_ranges;
// The X-Y picture (slot 10; interfaces.md, Section 33.5): the number of the picture last read, and the tag of the
// settings sent last.
static uint64_t g_res_xy_n = 0;
static int64_t g_xy_tag = 0;
static void xy_persist_set();  // below, with the page's message; main_engine_setup sends it too
static std::string g_scope_state = "running";  // running, armed (single: waiting), stopped
static std::string g_scope_persist_key;  // the scope settings the persistence picture was started under (Section 81.4)
// The spectrogram of the input stream (while there is one).
static Spectrogram g_sgram;
static bool g_have_sgram = false;
// The Python reference's spectrum and scope while there is an input stream: only their settings are used.
static Spectrum g_ref_spec;
static bool g_have_ref_spec = false;
static bool g_have_ref_scope = false;
static int g_ref_run = SCOPE_RUNNING;

static yyjson_mut_val* S(const char* name) { return store_obj(&G->store, name); }
static yyjson_mut_doc* SD() { return G->store.doc; }

static int index_of(const char* const* names, int n, const std::string& s) { return name_index(names, n, s.c_str()); }

static bool has_slot(const char* slot) { return G->results != nullptr && results_slot(G->results, slot) != nullptr; }

// A Result holds an atomic in its header, so a copy goes field by field (as engine_link.cpp copies it).
static void result_take(Result* dst, Result* src) {
    std::memcpy(dst->raw_header, src->raw_header, sizeof(dst->raw_header));
    std::memcpy(reinterpret_cast<unsigned char*>(&dst->h) + 8, reinterpret_cast<unsigned char*>(&src->h) + 8,
                sizeof(ResultBuffer) - 8);
    dst->values.swap(src->values);
    dst->number = src->number;
}

const Result* main_scope_result() { return G->results != nullptr && g_have_scope_res ? &g_scope_res : nullptr; }
const Result* main_scope_average_result() {
    // the full-rate average while the scope's newest result is the average (plan Section 52)
    return G->results != nullptr && g_have_scope_res && (g_scope_res.h.flags & RESF_AVERAGED) && g_have_avg_res
               ? &g_avg_res : nullptr;
}
const Result* main_spectrum_result() { return G->results != nullptr && g_have_spec_res ? &g_spec_res : nullptr; }

// The spectrum results taken from the engine, counted across engines (a result's own number starts again with each
// engine), and the readout's spectral measurements kept for the take and the settings they were made for
// (framework_plan.md, Section 104; performance_review.md, C7 and C8).
static uint64_t g_spec_takes = 0;
// The scope traces taken (with the average beside them), counted the same way, for the waveform readings kept
// (Section 137).
static uint64_t g_scope_takes = 0;
struct SpecMeasKept {
    uint64_t take = 0;  // 0: none
    double f_lo = 0.0, f_hi = 0.0, jt_margin = 0.0;
    int harm = 0, jt_bits = 0;
    std::vector<MeasSpectrum> ms;  // per row, with the J-test's and the crosstalk filled in
    // The waveform readings of the scope take wave_take (0: none) with the frequency hints, rate and channels they were
    // made with: a stopped, held or single trace is measured once instead of at every readout (framework_plan.md,
    // Section 137).
    uint64_t wave_take = 0;
    std::vector<double> wave_hints;
    double wave_rate = 0.0;
    uint32_t wave_channels = 0;
    std::vector<MeasWaveform> wave;
};
static SpecMeasKept g_spec_kept;
static SpecMeasKept g_log_spec_kept;  // the log's own (Section 131), so that the two readouts never undo each other's
static uint64_t g_spec_meas_runs = 0;
static uint64_t g_wave_meas_runs = 0;  // the waveform readings made, for the checks

uint64_t main_spectral_measurement_runs() { return g_spec_meas_runs; }
uint64_t main_waveform_measurement_runs() { return g_wave_meas_runs; }
const std::vector<PersistRange>& main_persist_ranges() { return g_persist_ranges; }
const std::string& main_scope_state() { return g_scope_state; }
int64_t main_persist_tag() { return g_persist_tag; }

// ---- command arguments (pure) -------------------------------------------------------------------------------------------

MainCmd main_scope_command(yyjson_mut_val* c, const char* mode) {
    MainCmd cmd;
    cmd.code = CMD_SCOPE_SET;
    const std::string typ = jstr(c, "type", "edge");
    int64_t sub = 0;
    if (typ == "window")
        sub = jstr(c, "window_when", "exit") == "enter" ? 1 : 0;
    else if (typ == "pulse")
        sub = std::max(0, index_of(kPulseConds, 4, jstr(c, "pulse_condition", "shorter")));
    const int64_t neg = typ == "pulse" && jbool(c, "pulse_negative", false) ? 1 : 0;
    const int64_t t = std::max(0, index_of(kTrigTypes, 4, typ));
    const int64_t sl = std::max(0, index_of(kTrigSlopes, 3, jstr(c, "slope", "rising")));
    const int64_t md = std::max(0, name_index(kTrigModes, 4, mode));
    const int64_t code = t + 256 * sl + 65536 * md + (sub << 24) + (neg << 32);
    const bool win = typ == "window";
    const double a6 = win ? jnum(c, "low", -0.5) : jnum(c, "width_min", 0.001);
    const double a7 = win ? jnum(c, "high", 0.5) : jnum(c, "width_max", 0.002);
    cmd.args = {jnum(c, "span", 0.01), jnum(c, "position", 0.1), jnum(c, "level", 0.0), jnum(c, "hysteresis", 0.0),
                jnum(c, "holdoff", 0.0), kAutoTimeoutS, a6, a7};
    // the generator trigger's phase in 1/65536 of a turn (Python's % keeps the sign of the divisor)
    double ph = std::fmod(jnum(c, "gen_phase_deg", 0.0), 360.0);
    if (ph < 0) ph += 360.0;
    const int64_t phase16 = (static_cast<int64_t>(round_half_even(ph / 360.0 * 65536.0)) % 65536 + 65536) % 65536;
    const int64_t pixels = jint(c, "pixels", 1200);
    cmd.iargs = {code, jint(c, "channel", 0), std::min<int64_t>(kScopePoints, std::max<int64_t>(2, 2 * pixels)),
                 jint(c, "gen_tone", 0) + 256 * phase16};
    return cmd;
}

MainCmd main_record_trigger_command(yyjson_mut_val* c) {
    MainCmd cmd = main_scope_command(c, "auto");  // auto is mode 0: the code carries no mode
    cmd.code = CMD_REC_TRIGGER_SET;
    cmd.args[0] = 0.0;  // the engine's own 10 ms between records
    cmd.args[1] = cmd.args[4] = cmd.args[5] = 0.0;  // the scope's position, holdoff and auto timeout: not used
    cmd.iargs[2] = 0;  // the scope's points: not used
    return cmd;
}

std::string main_scope_mode(yyjson_mut_val* c, const std::string& scope_state) {
    // Single: the engine's single mode takes one triggered trace. Free-running has no trigger, so Single there runs
    // the free mode and stops after the first trace (in send_engine_traces), as an oscilloscope does.
    const std::string mode = jstr(c, "mode", "auto");
    if (scope_state == "armed") return mode == "free" ? "free" : "single";
    return mode;
}

std::string main_scope_settings_key(yyjson_mut_val* c) {
    MainCmd cmd = main_scope_command(c, jstr(c, "mode", "auto").c_str());
    if (cmd.iargs.size() > 2) cmd.iargs[2] = 0;  // the points asked for: they do not change the picture
    std::string key;
    for (int64_t v : cmd.iargs) key += std::to_string(v) + ",";
    for (double v : cmd.args) {  // each number by its bits, so that any change counts
        uint64_t bits;
        std::memcpy(&bits, &v, sizeof(bits));
        key += std::to_string(bits) + ",";
    }
    return key;
}

int64_t main_spectrum_count(yyjson_mut_val* c, double fs) {
    const std::string avg = jstr(c, "average", "none"), by = jstr(c, "length_by", "unbounded");
    if (avg == "peak" || avg == "none") return 0;
    const int64_t nfft = jint(c, "nfft", 8192);
    if (by == "seconds")  // at most the engine's 32-bit count
        return std::min<int64_t>(4294967295,
                                 segments_for_seconds(jnum(c, "seconds", 1.0), fs, nfft,
                                                      hop_from_overlap(nfft, jnum(c, "overlap", 0.5))));
    if (by == "unbounded" && avg == "linear") return 0;
    return std::min<int64_t>(4294967295, jint(c, "count", 100));
}

MainCmd main_spectrum_command(yyjson_mut_val* c, double fs) {
    MainCmd cmd;
    cmd.code = CMD_SPECTRUM_SET;
    const int64_t avg = std::max(0, index_of(kAverageModes, 4, jstr(c, "average", "none"))) |
                        (jbool(c, "triggered", false) ? (1 << 16) : 0) |
                        (jbool(c, "reject_overload", false) ? (1 << 17) : 0) |  // Section 51
        // the vector average (Section 52): only of triggered frames, and not with peak hold
        (jbool(c, "vector", false) && jbool(c, "triggered", false) && jstr(c, "average", "none") != "peak" ?
             (1 << 18) : 0);
    cmd.args = {jnum(c, "overlap", 0.5), kSpectrumPublishS};
    cmd.iargs = {jint(c, "nfft", 8192), std::max(0, window_code(jstr(c, "window", kSpectrumDefaultWindow).c_str())),
                 avg,
                 main_spectrum_count(c, fs)};
    return cmd;
}

bool main_spectrum_cross_command(yyjson_mut_val* c, MainCmd* out) {
    const int form = cross_form_of(jstr(c, "cross", "off"));
    if (form <= 0) return false;
    yyjson_mut_val* pair = jget(c, "pair");
    int64_t a = 0, b = 1;
    if (pair != nullptr && yyjson_mut_is_arr(pair) && yyjson_mut_arr_size(pair) >= 2) {
        a = yyjson_mut_get_sint(yyjson_mut_arr_get(pair, 0));
        b = yyjson_mut_get_sint(yyjson_mut_arr_get(pair, 1));
    }
    out->code = CMD_SPECTRUM_CROSS;
    out->args.clear();
    out->iargs = {form, a, b, jbool(c, "invert", false) ? 1 : 0};  // iargs[3]: channel b inverted (Section 85.6)
    return true;
}

// The scope's triggered average (code 48; plan Section 52): action 0 sets the mode and count and starts it again.
MainCmd main_scope_average_command(yyjson_mut_val* c, int64_t action) {
    static const char* const kSavgModes[] = {"off", "linear", "exponential"};
    const int64_t mode = std::max(0, index_of(kSavgModes, 3, jstr(c, "mode", "off")));
    const int64_t count = mode == 1 && jstr(c, "length_by", "count") == "unbounded" ? 0 : jint(c, "count", 64);
    MainCmd cmd;
    cmd.code = CMD_SCOPE_AVERAGE;
    cmd.iargs = {action, mode, count};
    return cmd;
}

void main_set_persist_rate(double rate) { g_persist_rate = rate; }

std::vector<MainCmd> main_persist_commands(yyjson_mut_val* c, const std::vector<PersistRange>& ranges, double tag) {
    std::vector<MainCmd> out;
    const int64_t width = jint(c, "width", 0), height = jint(c, "height", 0);
    const bool on = jbool(c, "on", false) && width >= kPersistMinSize && height >= kPersistMinSize && !ranges.empty();
    if (!on) {
        out.push_back({CMD_PERSIST_SET, {0.0, g_persist_rate, 0.0, 0.0, tag}, {0, 0, 0, 0}});
        return out;
    }
    const int64_t flags = PERSIST_ON | (jstr(c, "count", "record") == "sample" ? static_cast<int64_t>(PERSIST_PER_SAMPLE) : 0) |
                          (jstr(c, "length_by", "records") == "seconds" ? static_cast<int64_t>(PERSIST_SECONDS) : 0);
    const double length = jstr(c, "length_by", "records") == "infinite" ? 0.0 : jnum(c, "length", 32.0);
    // One command per distinct level range, in the order the channels first use it, with the channels' mask.
    std::vector<PersistRange> keys;
    std::vector<int64_t> masks;
    for (size_t ch = 0; ch < ranges.size() && ch < kPersistMaxChannels; ++ch) {
        size_t i = 0;
        while (i < keys.size() && !(keys[i].lo == ranges[ch].lo && keys[i].hi == ranges[ch].hi)) ++i;
        if (i == keys.size()) {
            keys.push_back(ranges[ch]);
            masks.push_back(0);
        }
        masks[i] |= int64_t{1} << ch;
    }
    for (size_t i = 0; i < keys.size(); ++i) {
        const bool last = i + 1 == keys.size();
        out.push_back({CMD_PERSIST_SET, {length, g_persist_rate, keys[i].lo, keys[i].hi, last ? tag : 0.0},
                       {width, height, flags, masks[i]}});
    }
    return out;
}

MainCmd main_xy_persist_command(yyjson_mut_val* c, double tag) {
    MainCmd cmd;
    cmd.code = CMD_XY_PERSIST_SET;
    const int64_t width = jint(c, "width", 0), height = jint(c, "height", 0);
    if (!(jbool(c, "on", false) && width >= kPersistMinSize && height >= kPersistMinSize)) {
        cmd.args = {0.0, g_persist_rate, 0.0, 0.0, tag, 0.0, 0.0};
        cmd.iargs = {0, 0, 0, 0};
        return cmd;
    }
    const double length = jstr(c, "length_by", "seconds") == "infinite" ? 0.0 : jnum(c, "length", 2.0);
    cmd.args = {length, g_persist_rate, jnum(c, "x_lo", -1.0), jnum(c, "x_hi", 1.0), tag, jnum(c, "y_lo", -1.0),
                jnum(c, "y_hi", 1.0)};
    cmd.iargs = {width, height, 1, jint(c, "x", 0) + 256 * jint(c, "y", 1)};
    return cmd;
}

// ---- commands to the engine ---------------------------------------------------------------------------------------------

// Drop the results published before a command that changed the settings, so that the page and the readout never show
// a trace or an average of the old settings.
static void forget(const char* slot) {
    if (G->results == nullptr) return;
    const uint64_t n = results_published(G->results, slot);
    if (std::strcmp(slot, "scope") == 0) {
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
}

static CmdResult send_cmd(const MainCmd& c) { return gw_cmd_v(c.code, 0, c.args, c.iargs, "", 2.0); }

// The engine's reply to the settings of the scope, the persistence or the spectrum, kept in their settings' field
// "message" and tagged with the page whose request it answers (reply.h; interfaces.md, Section 8.3).
static void say(const char* name, const std::string& text) {
    jset_str(SD(), S(name), "message", text);
    gw_reply_tag(std::string(name) + ".message", text);
}

// Send the persistence settings to the engine (code 39), which clears the picture: one command per distinct level
// range among the channels, the last one carrying the new tag, so that only a picture of the complete settings goes to
// the pages.
static void persist_set() {
    if (G->results == nullptr || !has_slot("persist")) {
        say("persist", jbool(S("persist"), "on", false) ? "persistence needs the engine" : "");
        G->state_dirty = true;
        return;
    }
    g_persist_tag += 1;
    const double tag = static_cast<double>(g_persist_tag);
    std::vector<MainCmd> cmds = main_persist_commands(S("persist"), g_persist_ranges, tag);
    if (cmds[0].iargs[2] == 0) {  // off
        CmdResult r = send_cmd(cmds[0]);
        say("persist", jbool(S("persist"), "on", false) ? gw_said(r) : "");
        G->state_dirty = true;
        return;
    }
    CmdResult r;
    for (size_t i = 0; i < cmds.size(); ++i) {
        if (i > 0) {  // the picture's size as it is now (the Python code reads it again after each await)
            yyjson_mut_val* c = S("persist");
            cmds[i].iargs[0] = jint(c, "width", 0);
            cmds[i].iargs[1] = jint(c, "height", 0);
        }
        r = send_cmd(cmds[i]);
        if (!cmd_ok(&r)) break;
    }
    say("persist", gw_said(r));
    yyjson_mut_val* c = S("persist");
    jset_int(SD(), c, "records", 0);
    jset_int(SD(), c, "skipped", 0);
    jset_int(SD(), c, "dropped", 0);
    G->state_dirty = true;
}

static void scope_set() {
    const std::string mode = main_scope_mode(S("scope"), g_scope_state);
    const bool armed = g_scope_state == "armed";
    // In Single mode, snapshot the published count BEFORE sending CMD_SCOPE_SET: otherwise the engine can fire the
    // single trigger and publish the RESF_STOPPED trace before send_cmd returns, and forget("scope") afterwards would
    // discard that one trace and leave the page stuck in "single: waiting for a trigger".
    if (armed) forget("scope");
    CmdResult r = send_cmd(main_scope_command(S("scope"), mode.c_str()));
    if (!armed) forget("scope");
    else if (!cmd_ok(&r)) g_scope_state = "stopped";
    say("scope", gw_said(r));
    G->state_dirty = true;
    // New scope settings start the picture again: a new trigger, span, position or mode (Section 24.5). Single trace,
    // Run and Stop alone leave it, so that single traces build up one by one (plan Section 81.4).
    const std::string key = main_scope_settings_key(S("scope"));
    const bool changed = key != g_scope_persist_key;
    g_scope_persist_key = key;
    if (changed && jbool(S("persist"), "on", false)) persist_set();
}

static void spectrum_set() {
    if (G->stream == nullptr) return;
    CmdResult r = send_cmd(main_spectrum_command(S("spectrum"), static_cast<double>(G->stream->rate)));
    std::string msg = gw_said(r);
    MainCmd x;
    if (cmd_ok(&r) && main_spectrum_cross_command(S("spectrum"), &x)) {
        CmdResult r2 = send_cmd(x);
        msg += "; " + (cmd_ok(&r2) ? std::string(r2.reply) : "cross-spectrum " + gw_said(r2));
    }
    forget("spectrum");
    jset_bool(SD(), S("spectrum"), "hold", false);
    say("spectrum", msg);
    G->state_dirty = true;
}

static void scope_average_set() {
    if (G->results == nullptr || !has_slot("scope_average")) {
        say("scope_average", jstr(S("scope_average"), "mode", "off") != "off" ? "averaging needs the engine" : "");
        return;
    }
    CmdResult r = send_cmd(main_scope_average_command(S("scope_average"), 0));
    if (cmd_ok(&r) && jbool(S("scope_average"), "hold", false)) gw_cmd(CMD_SCOPE_AVERAGE, 0, {}, {1, 0, 0});
    forget("scope");
    say("scope_average", gw_said(r));
    G->state_dirty = true;
}

void main_engine_setup() {
    // Every setting to an engine just found (gateway.py, _engine_setup, its first part).
    gw_cmd(CMD_DELTA_SET, 0, {jnum(S("scope"), "delta", 0.0)});
    g_scope_persist_key.clear();  // an engine just found takes the persistence's settings with the scope's
    if (g_scope_state == "stopped") {
        gw_cmd(CMD_SCOPE_OFF);
        g_scope_persist_key = main_scope_settings_key(S("scope"));  // the picture starts with persist_set below
    } else {
        scope_set();  // with the persistence, when it is on
    }
    scope_average_set();  // off as well: an engine may keep an average from an earlier gateway (Section 52)
    if (g_scope_state == "stopped" || !jbool(S("persist"), "on", false))
        persist_set();  // off as well: an engine may keep it on from an earlier gateway
    xy_persist_set();  // the X-Y picture, off as well (Section 33.5)
    spectrum_set();
}

// ---- the reference objects' settings ------------------------------------------------------------------------------------

// The spectrum's settings as a spectrum of the stream's channels accepts them (gateway.py, _configure_spectrum): a
// cross-spectrum needs two channels, and the pair must be two of the stream's channels.
static void configure_spectrum() {
    yyjson_mut_val* c = S("spectrum");
    yyjson_mut_val* pair = jget(c, "pair");
    double pa = 0, pb = 1;
    bool has_pair = pair != nullptr && yyjson_mut_is_arr(pair) && yyjson_mut_arr_size(pair) >= 2;
    if (has_pair) {
        pa = static_cast<double>(yyjson_mut_get_sint(yyjson_mut_arr_get(pair, 0)));
        pb = static_cast<double>(yyjson_mut_get_sint(yyjson_mut_arr_get(pair, 1)));
    }
    Spectrum* sp = &g_ref_spec;
    spectrum_configure(sp, jnum(c, "nfft", 8192), window_code(jstr(c, "window", kSpectrumDefaultWindow).c_str()),
                       index_of(kAverageModes, 4, jstr(c, "average", "none")),
                       index_of(kLengths, 3, jstr(c, "length_by", "unbounded")), jnum(c, "count", 100),
                       jnum(c, "seconds", 1.0), std::min(cross_form_of(jstr(c, "cross", "off")), 2), has_pair, pa, pb,
                       jnum(c, "overlap", 0.5));
    spectrum_set_invert(sp, jbool(c, "invert", false));  // channel b with the opposite sign (Section 85.6)
    yyjson_mut_doc* d = SD();
    jset_int(d, c, "nfft", sp->nfft);
    jset_str(d, c, "window", kWindowNames[sp->window_kind]);
    jset_str(d, c, "average", kAverageModes[sp->mode]);
    jset_str(d, c, "length_by", kLengths[sp->length_by]);
    jset_int(d, c, "count", sp->count);
    jset_num(d, c, "seconds", sp->seconds);
    // the engine's signed real part stays as set; the gateway's own spectrum takes it as the real part in dB
    // (Section 96)
    if (cross_form_of(jstr(c, "cross", "off")) < 3) jset_str(d, c, "cross", cross_name_of(sp->cross));
    yyjson_mut_val* a = yyjson_mut_arr(d);
    yyjson_mut_arr_append(a, yyjson_mut_sint(d, sp->pair[0]));
    yyjson_mut_arr_append(a, yyjson_mut_sint(d, sp->pair[1]));
    jset_val(d, c, "pair", a);
    jset_num(d, c, "overlap", sp->overlap);
}

static void configure_spectrogram() {
    yyjson_mut_val* c = S("spectrogram");
    const std::string win = jstr(c, "window", "hann"), combine = jstr(c, "combine", "mean");
    spectrogram_configure(&g_sgram, jnum(c, "nfft", 2048), win.c_str(), jnum(c, "overlap", 0.75), jnum(c, "channel", 0),
                          jnum(c, "max_rows", kSgramMaxRowsPerS), combine.c_str());
    yyjson_mut_doc* d = SD();
    jset_int(d, c, "nfft", g_sgram.nfft);
    jset_str(d, c, "window", kWindowNames[g_sgram.window_kind]);
    jset_num(d, c, "overlap", g_sgram.overlap);
    jset_int(d, c, "channel", g_sgram.channel);
    jset_int(d, c, "max_rows", g_sgram.max_rows);
    jset_str(d, c, "combine", g_sgram.peak ? "peak" : "mean");
}

// ---- the stream and the results -----------------------------------------------------------------------------------------

void main_init() {
    // The settings from the Python gateway's default state, and every other piece of the part's state as a fresh
    // gateway has it (so that a check can start again from the beginning).
    yyjson_mut_val* sc = store_default("scope", "scope");
    yyjson_mut_obj_remove_key(sc, "run_state");  // the state message adds it
    store_default("spectrum", "spectrum");
    store_default("spectrogram", "spectrogram");
    store_default("measure", "measure");
    store_default("persist", "persist");
    store_default("scope_average", "scope_average");
    store_default("xy_persist", "xy_persist");
    store_default("spectrum_view", "spectrum_view");  // null until a page sends its own (spectrum_view_message)
    g_xy_tag = 0;
    g_res_xy_n = 0;
    g_scope_state = "running";
    g_persist_tag = 0;
    g_persist_ranges.clear();
    g_res_scope_n = g_res_spec_n = g_res_persist_n = 0;
    g_have_scope_res = g_have_spec_res = false;
}

void main_stream_attached() {
    const double rate = static_cast<double>(G->stream->rate);
    const uint32_t channels = G->stream->channels;
    g_have_ref_scope = true;
    g_ref_run = SCOPE_RUNNING;
    if (g_have_ref_spec) spectrum_free(&g_ref_spec);
    spectrum_init(&g_ref_spec, rate, channels);
    g_have_ref_spec = true;
    configure_spectrum();
    gen_resolve_tone_freq();
    if (g_have_sgram) spectrogram_free(&g_sgram);
    spectrogram_init(&g_sgram, rate, channels);
    g_have_sgram = true;
    configure_spectrogram();
}

void main_stream_closed() {
    if (g_have_sgram) spectrogram_free(&g_sgram);
    g_have_sgram = false;
    if (g_have_ref_spec) spectrum_free(&g_ref_spec);
    g_have_ref_spec = false;
    g_have_ref_scope = false;
}

void main_results_closed() {
    g_res_scope_n = g_res_spec_n = g_res_persist_n = 0;
    g_res_xy_n = 0;
    g_have_scope_res = g_have_spec_res = false;
    // the log's copies too (Section 131): a new engine numbers its results from 1, and the log reads them from there
    g_log_scope_n = g_log_avg_n = g_log_spec_n = 0;
    g_log_have_scope = g_log_have_avg = g_log_have_spec = false;
}

// ---- reading and sending ------------------------------------------------------------------------------------------------

void main_read() {
    if (G->stream == nullptr || !G->reader_on || !g_have_sgram) return;
    // The spectrogram's rows are computed only while a page shows them and the plots run: with no page, or after
    // "Hold plots", its FFTs and their logarithms were most of an idle gateway's time (performance_review.md, The
    // server on a small board). The reader is still read, so that it stays at the newest input; the spectrogram takes
    // the gap when it is fed again.
    const bool wanted = G->running && view_wanted(V_SPECTROGRAM);
    for (int i = 0; i < 4; ++i) {  // catch up if more than a second is waiting
        ReadResult r = reader_poll(&G->reader);
        if (wanted && r.frames > 0) spectrogram_feed(&g_sgram, r.first_index, G->reader.buf, r.pieces, r.n_pieces);
        if (r.frames < G->reader.buf_frames) break;
    }
}

// The engine's newest persistence picture of the settings in force, to the pages that show the scope. The engine
// publishes a picture only when traces were counted (or after a setting or a clear), its bytes without the fade of a
// length in seconds; the message carries that fade, its rate of decay and the rows touched, so that the page fades the
// picture itself and redraws only those rows (interfaces.md, Sections 24.4 and 24.5).
// The binary message of a picture in g_scratch (kind 7, the scope's persistence, or 9, the X-Y picture; interfaces.md,
// Sections 24.5 and 33.5), with the page's number `seq` for its settings.
static std::string picture_frame(uint32_t kind, const PersistResultInfo& info, double seq) {
    // The message's layout with these fields: bit 17 of the header's flags, the second of the gateway's own (Section
    // 8: bits 0 to 15 are the engine's result flags, bit 16 the zero-run coding, bit 18 deflate); bit 19, which
    // carries what the picture holds: the X-Y picture's frames, the scope's traces (results layout 9, plan Section 81).
    constexpr uint32_t kFlagFadeRows = 1u << 17, kFlagFramesHeld = 1u << 19;
    const uint32_t held_flag = kFlagFramesHeld;
    const uint32_t w = info.width, h = info.height;
    // The bytes zero-run coded, unless the coding would be longer (a picture lit almost everywhere), then deflated
    // when this gateway has zlib-ng and that is shorter: once per picture for every page.
    const size_t n = std::min(g_scratch.values.size(), static_cast<size_t>(g_scratch.h.channels) * w * h);
    g_coded.clear();
    zero_runs_append(&g_coded, g_scratch.values.data(), n);
    const bool coded = g_coded.size() < n;
    const uint8_t* body = coded ? reinterpret_cast<const uint8_t*>(g_coded.data()) : g_scratch.values.data();
    const size_t body_n = coded ? g_coded.size() : n;
    const bool deflated = picture_deflate(body, body_n, &g_deflated);
    std::string data = bin_header(kind, g_scratch.h.channels, w * h,
                                  g_scratch.h.flags | (coded ? FLAG_ZERO_RUNS : 0u) | (deflated ? FLAG_DEFLATE : 0u) |
                                      kFlagFadeRows | held_flag,
                                  g_scratch.h.x0, g_scratch.h.dx);
    // after the header: width, height, generation, flags, traces counted, the page's number for the settings
    bin_append_u32(&data, w);
    bin_append_u32(&data, h);
    bin_append_u32(&data, info.generation);
    bin_append_u32(&data, info.flags);
    bin_append_f64(&data, static_cast<double>(info.records));
    bin_append_f64(&data, seq);
    // then (bit 17) the fade F at publication, its rate lambda = ln 255 / L per second of a length L in seconds (0 when
    // the picture does not fade with time), and the rows touched, first and end: the page shows the bytes b as
    // round(b sqrt(F exp(-lambda t))), t the time since the picture came, and clears and uploads only those rows.
    const bool seconds = (info.flags & PERSIST_SECONDS) && info.length > 0.0;
    bin_append_f64(&data, seconds ? info.fade : 1.0);
    bin_append_f64(&data, seconds ? std::log(255.0) / info.length : 0.0);
    bin_append_u32(&data, std::min(info.first_row, h));
    bin_append_u32(&data, std::min(info.end_row, h));
    // then (bit 19) what the picture holds: the X-Y picture's frames of the last length seconds, the scope's traces of
    // the last length (in traces or seconds), or every frame or trace since the last clear with an infinite length
    // (PersistResultInfo's frames_held; interfaces.md, Sections 24.5 and 33.5)
    if (held_flag) bin_append_f64(&data, static_cast<double>(info.frames_held));
    if (deflated)
        data.append(g_deflated);
    else
        data.append(reinterpret_cast<const char*>(body), body_n);
    return data;
}

static void send_persist() {
    if (!jbool(S("persist"), "on", false) || !has_slot("persist")) return;
    if (!results_read_slot(G->results, "persist", g_res_persist_n, &g_scratch)) return;
    g_res_persist_n = g_scratch.number;
    PersistResultInfo info;
    std::memcpy(&info, g_scratch.raw_header + 152, sizeof(info));
    if (static_cast<int64_t>(round_half_even(info.tag)) != g_persist_tag) return;  // a picture of settings since replaced
    yyjson_mut_val* c = S("persist");
    jset_int(SD(), c, "records", static_cast<int64_t>(info.records));
    jset_int(SD(), c, "skipped", static_cast<int64_t>(info.skipped));
    jset_int(SD(), c, "dropped", static_cast<int64_t>(info.dropped));
    gw_send_frame(V_PERSIST, picture_frame(KIND_PERSIST, info, jnum(c, "seq", 0.0)));
}

// The engine's newest X-Y picture of the settings in force (slot 10), to the pages that ask for the view `xy_persist`
// (the main page, which passes it on to the X-Y window): kind 9, the layout of kind 7 with one picture, x0 the left of
// X's range and dx one column in FS (interfaces.md, Section 33.5).
static void send_xy_persist() {
    if (!jbool(S("xy_persist"), "on", false) || !has_slot("xy_persist")) return;
    if (!results_read_slot(G->results, "xy_persist", g_res_xy_n, &g_scratch)) return;
    g_res_xy_n = g_scratch.number;
    PersistResultInfo info;
    std::memcpy(&info, g_scratch.raw_header + 152, sizeof(info));
    if (static_cast<int64_t>(round_half_even(info.tag)) != g_xy_tag) return;  // a picture of settings since replaced
    yyjson_mut_val* c = S("xy_persist");
    jset_int(SD(), c, "records", static_cast<int64_t>(info.records));
    gw_send_frame(V_XY_PERSIST, picture_frame(KIND_XY_PERSIST, info, jnum(c, "seq", 0.0)));
}

static void send_engine_traces() {
    if (results_read_slot(G->results, "scope", g_res_scope_n, &g_scratch)) {
        result_take(&g_scope_res, &g_scratch);
        ++g_scope_takes;  // the waveform readings kept are of an older trace now
        g_have_scope_res = true;
        g_res_scope_n = g_scope_res.number;
        const ResultBuffer& h = g_scope_res.h;
        if (g_scope_state == "armed" && ((h.flags & RESF_STOPPED) || jstr(S("scope"), "mode", "auto") == "free")) {
            g_scope_state = "stopped";
            G->state_dirty = true;
            if (!(h.flags & RESF_STOPPED))  // free-running Single: the first trace, then the scope stops
                gw_spawn([]() { gw_cmd(CMD_SCOPE_OFF); });
        }
        if ((h.flags & RESF_AVERAGED) && results_read_slot(G->results, "scope_average", g_res_avg_n, &g_scratch)) {
            result_take(&g_avg_res, &g_scratch);  // the full-rate average beside it (Section 52)
            g_have_avg_res = true;
            g_res_avg_n = g_avg_res.number;
        }
        uint32_t flags = (h.flags & RESF_MINMAX) ? FLAG_MINMAX : 0;
        // the frames beyond each end of the span (RESF_MARGIN), their count in bits 24 to 31, from which the page
        // reconstructs the span near its ends (Section 155.11); a count that does not fit (never at the engine's 20)
        // sends the span alone
        uint64_t margin = (h.flags & RESF_MARGIN) && h.points > h.trace_frames ? (h.points - h.trace_frames) / 2 : 0;
        uint32_t skip = 0, points = h.points;
        if (margin > 255) {
            skip = static_cast<uint32_t>(margin);
            points = h.points - 2 * skip;
            margin = 0;
        }
        if (margin > 0) flags |= FLAG_MARGIN | static_cast<uint32_t>(margin) << 24;
        std::string data = bin_header(KIND_SCOPE, h.channels, points, flags, h.x0, h.dx);
        for (uint32_t c = 0; c < h.channels; ++c)
            bin_append_f32s(&data, g_scope_res.f32() + static_cast<size_t>(c) * h.points + skip, points);
        gw_send_frame(V_SCOPE, data, static_cast<int64_t>(h.first_index), static_cast<int64_t>(h.end_index));
    }
    send_persist();
    send_xy_persist();
    if (results_read_slot(G->results, "spectrum", g_res_spec_n, &g_scratch)) {
        result_take(&g_spec_res, &g_scratch);
        ++g_spec_takes;  // the readout's measurements kept are of an older result now
        g_have_spec_res = true;
        g_res_spec_n = g_spec_res.number;
        const ResultBuffer& h = g_spec_res.h;
        const bool held = (h.flags & RESF_HELD) != 0;
        yyjson_mut_val* c = S("spectrum");
        if (held != jbool(c, "hold", false)) {
            jset_bool(SD(), c, "hold", held);
            G->state_dirty = true;
        }
        const int cross_flags = (h.flags & RESF_CROSS) ? FLAG_CROSS | (h.cross_form == CROSS_REAL_SIGNED ? FLAG_CROSS_LINEAR : 0)
                                                       : 0;
        std::string data = bin_header(KIND_SPECTRUM, h.channels, h.points, cross_flags, h.x0, h.dx);
        bin_append_f32s(&data, g_spec_res.f32(), static_cast<size_t>(h.channels) * h.points);
        gw_send_frame(V_SPECTRUM, data, static_cast<int64_t>(h.first_index), static_cast<int64_t>(h.end_index));
    }
}

void main_send_traces() {
    if (G->results != nullptr) send_engine_traces();
    if (!g_have_sgram) return;
    std::vector<float> rows;
    std::vector<uint8_t> flags;
    double t0 = 0.0;
    // taken even without a viewer, so that rows do not pile up
    if (!spectrogram_take(&g_sgram, &rows, &flags, &t0) || !view_wanted(V_SPECTROGRAM)) return;
    const Spectrogram& sg = g_sgram;
    const uint32_t bins = spectrogram_bins(&sg);
    // the levels as 16-bit integers of 0.01 dB (flag kBinSgramCentiDb): half the bytes of 32-bit floats, within
    // 0.005 dB, under a sixth of the finest colour step (framework_plan.md, Section 162; the user's choice)
    std::string data = bin_header(KIND_SPECTROGRAM, 1, bins, kBinSgramCentiDb, 0.0, sg.rate / sg.nfft);
    // the spectrogram's extension: rows, channel, row interval, time of the first row; the rows' flags padded to 4
    bin_append_u32(&data, static_cast<uint32_t>(flags.size()));
    bin_append_u32(&data, sg.channel);
    bin_append_f64(&data, spectrogram_row_interval(&sg));
    bin_append_f64(&data, t0);
    data.append(reinterpret_cast<const char*>(flags.data()), flags.size());
    data.append((4 - flags.size() % 4) % 4, '\0');
    bin_append_centi_db(&data, rows.data(), rows.size());
    // a time series: gathered for a page's rate into one message, its oldest dropped beyond the page's budget, the
    // next rows after a drop marked as a break (interfaces.md, Section 8.11)
    send_view_series(V_SPECTROGRAM, SERIES_SPECTROGRAM, std::move(data), true);
}

void main_page_opened(int page) {
    // the latest traces, so that a new page does not wait for the next ones
    const int views[2] = {V_SCOPE, V_SPECTRUM};
    for (int v : views)
        if (gw_cached(v) != nullptr) send_page(page, *gw_cached(v), true);
}

void main_views_added(int page, unsigned added) {
    (void)page;  // the core sends the cached traces of the views just asked for
    (void)added;
}

// ---- the readout --------------------------------------------------------------------------------------------------------

// The power rows of the spectrum shown (channels x bins, FS^2 per bin) and what the readout tells of it (gateway.py,
// _spectrum_power); false if there is none.
struct SpecPower {
    std::vector<double> p;
    uint32_t rows, bins;
    double nfft, enbw, fs;
    int lobe;
};

static bool spectrum_power_rows(SpecPower* sp, const Result* spec) {
    if (spec == nullptr) return false;
    const ResultBuffer& h = spec->h;
    if (h.scaling != 0) return false;
    sp->rows = (h.flags & RESF_CROSS) ? h.channels - 1 : h.channels;
    sp->bins = h.points;
    sp->p.clear();  // the powers themselves only when the measurements need them (spectrum_power_values)
    sp->fs = h.sample_rate;
    sp->nfft = static_cast<double>(h.nfft);
    sp->enbw = h.enbw_bins;
    sp->lobe = meas_lobe_by_code(static_cast<int>(h.window), 5);
    return true;
}

static void spectrum_power_values(SpecPower* sp, const Result* spec) {
    const float* v = spec->f32();
    sp->p.resize(static_cast<size_t>(sp->rows) * sp->bins);
    for (size_t i = 0; i < sp->p.size(); ++i) {
        const double db = static_cast<double>(v[i]);
        sp->p[i] = db <= -299.0 ? 0.0 : std::pow(10.0, db / 10.0) / 2.0;
    }
}

// The results a readout is made of: the scope's newest trace, its full-rate average while the trace is the average,
// and the spectrum (each null when there is none), with the count of the spectra taken and the measurements kept for
// them (framework_plan.md, Sections 104 and 131), and the count of the scope traces taken (Section 137).
struct ReadFrom {
    const Result* scope;
    const Result* avg;
    const Result* spec;
    uint64_t takes;
    SpecMeasKept* kept;
    uint64_t scope_takes;
};

static std::string readout_of(const ReadFrom& r) {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    const bool live = G->results != nullptr;
    jset_str(d, o, "type", "readout");
    yyjson_mut_val* peaks = yyjson_mut_arr(d);
    jset_val(d, o, "peaks", peaks);
    jset_bool(d, o, "triggered", false);
    jset_int(d, o, "missed_frames", 0);
    // the input frames the engine's analysis lost, from the results mapping's header (framework_plan.md, Section 134.4)
    jset_int(d, o, "engine_missed_frames", live ? static_cast<int64_t>(results_analysis_missed(G->results)) : 0);
    jset_int(d, o, "segments", 0);
    jset_str(d, o, "run_state", g_scope_state);
    yyjson_mut_val* meas = yyjson_mut_obj(d);
    yyjson_mut_val* wav = yyjson_mut_arr(d);
    yyjson_mut_val* spe = yyjson_mut_arr(d);
    jset_val(d, meas, "waveform", wav);
    jset_val(d, meas, "spectrum", spe);
    jset_val(d, o, "measurements", meas);
    jset_str(d, o, "source", live ? "engine" : "gateway");
    std::vector<double> hints;
    SpecPower sp;
    double rate = kNaN;  // the input's sample rate of the measurements, for the Meters page's periodicity (Section 93.9)
    if (spectrum_power_rows(&sp, r.spec)) {
        const ResultBuffer& h = r.spec->h;
        rate = sp.fs;
        jset_int(d, o, "segments", static_cast<int64_t>(h.segments));
        jset_int(d, o, "target", h.average_count);
        jset_bool(d, o, "complete", (h.flags & RESF_COMPLETE) != 0);
        jset_num(d, o, "data_seconds", sp.fs > 0 ? static_cast<double>(h.end_index - h.first_index) / sp.fs : 0.0);
        jset_num(d, o, "equivalent_segments", h.equivalent_segments);
        SpectrumResultInfo sinfo;  // the spectrum's own info at byte 152: the clipped segments left out (Section 51)
        std::memcpy(&sinfo, r.spec->raw_header + 152, sizeof(sinfo));
        jset_int(d, o, "rejected", static_cast<int64_t>(sinfo.rejected_segments));
        // the hold as the page set it: the engine publishes a held average only if it has segments
        jset_bool(d, o, "hold", jbool(S("spectrum"), "hold", false));
        yyjson_mut_val* mc = S("measure");
        const double f_lo = jnum(mc, "f_lo", 20.0), f_hi = jnum(mc, "f_hi", 20000.0);
        const int harm = static_cast<int>(jint(mc, "harmonics", 9));
        // the J-test reading, only while the user has it on (Section 18.1): the J-test's word length and the margin
        const int jt_bits = static_cast<int>(jint(mc, "jtest", 0));
        const bool jt_on = jt_bits == 16 || jt_bits == 24;
        const double margin = jt_on ? jnum(mc, "jtest_margin_db", 10.0) : 0.0;
        // The rows' measurements are kept while neither the spectrum (the take) nor their settings change: at 524 288
        // points they cost tens of milliseconds a readout, under the gateway's lock (framework_plan.md, Section 104).
        const SpecMeasKept& was = *r.kept;
        const bool kept = was.take != 0 && was.take == r.takes && was.ms.size() == sp.rows && was.f_lo == f_lo &&
                          was.f_hi == f_hi && was.harm == harm && was.jt_bits == (jt_on ? jt_bits : 0) &&
                          was.jt_margin == margin;
        std::vector<MeasSpectrum> ms;
        if (kept) {
            ms = was.ms;
        } else {
            spectrum_power_values(&sp, r.spec);
            ms.resize(sp.rows);
            for (uint32_t c = 0; c < sp.rows; ++c)
                ms[c] = meas_spectrum(sp.p.data() + static_cast<size_t>(c) * sp.bins, sp.bins, sp.fs, sp.nfft, sp.enbw,
                                      sp.lobe, f_lo, f_hi, harm);
            if (jt_on)
                for (uint32_t c = 0; c < sp.rows; ++c)
                    if (ms[c].valid) {
                        ms[c].has_jtest = true;
                        ms[c].jtest = meas_jtest(sp.p.data() + static_cast<size_t>(c) * sp.bins, sp.bins, sp.fs,
                                                 sp.nfft, sp.enbw, sp.lobe, jt_bits, margin);
                    }
            if (sp.rows >= 2) {
                std::vector<MeasCrosstalk> xt =
                    meas_crosstalk(sp.p.data(), sp.rows, sp.bins, sp.fs, sp.nfft, sp.enbw, sp.lobe, f_lo, f_hi);
                for (uint32_t c = 0; c < sp.rows; ++c)
                    if (ms[c].valid) {
                        ms[c].has_crosstalk = true;
                        ms[c].crosstalk = xt[c];
                    }
            }
            ++g_spec_meas_runs;
            r.kept->take = r.takes;
            r.kept->f_lo = f_lo;
            r.kept->f_hi = f_hi;
            r.kept->harm = harm;
            r.kept->jt_bits = jt_on ? jt_bits : 0;
            r.kept->jt_margin = margin;
            r.kept->ms = ms;
        }
        for (uint32_t c = 0; c < sp.rows; ++c)
            if (ms[c].valid) {
                yyjson_mut_val* pk = yyjson_mut_obj(d);
                jset_int(d, pk, "channel", c);
                jset_num_or_null(d, pk, "freq_hz", ms[c].f1_hz);
                jset_num_or_null(d, pk, "level_dbfs", ms[c].level_dbfs);
                yyjson_mut_arr_append(peaks, pk);
            }
        for (uint32_t c = 0; c < sp.rows; ++c) {
            yyjson_mut_arr_append(spe, meas_spectrum_json(d, &ms[c]));
            // The spectrum's fundamental, averaged and above f_lo, tells the waveform's frequency which line to follow.
            hints.push_back(ms[c].valid ? ms[c].f1_hz : kNaN);
        }
    }
    // The raw frames of the trace shown, for the waveform measurements (gateway.py, _trace_frames); while the scope
    // shows the triggered average, its full-rate frames (slot 9, Section 52). They are measured once per trace taken
    // and frequency hints, rate and channels, and kept for the readouts that follow while the trace stays, as a
    // stopped, single or held one does (Section 137).
    const SpecMeasKept& wk = *r.kept;
    const bool wave_kept = live && r.scope != nullptr && G->stream != nullptr && r.scope_takes != 0 &&
                           wk.wave_take == r.scope_takes && wk.wave_rate == static_cast<double>(G->stream->rate) &&
                           wk.wave_channels == G->stream->channels && wk.wave_hints.size() == hints.size() &&
                           (hints.empty() ||
                            std::memcmp(wk.wave_hints.data(), hints.data(), hints.size() * sizeof(double)) == 0);
    if (wave_kept) {
        rate = wk.wave_rate;
        for (const MeasWaveform& m : wk.wave) yyjson_mut_arr_append(wav, meas_waveform_json(d, &m));
    } else if (live && r.scope != nullptr && G->stream != nullptr) {
        std::vector<float> x;
        const Result* avg = r.avg;
        bool have = false;
        if (avg != nullptr) {
            const uint32_t ch = avg->h.channels, n = avg->h.points;
            x.resize(static_cast<size_t>(ch) * n);
            for (uint32_t c = 0; c < ch; ++c)
                for (uint32_t i = 0; i < n; ++i) x[static_cast<size_t>(i) * ch + c] = avg->f32()[static_cast<size_t>(c) * n + i];
            have = ch == G->stream->channels;
        }
        if (have || (avg == nullptr && stream_copy_range(G->stream, r.scope->h.first_index, r.scope->h.end_index, &x))) {
            const uint32_t ch = G->stream->channels;
            const uint64_t frames = ch ? x.size() / ch : 0;
            if (frames >= 2) {
                rate = static_cast<double>(G->stream->rate);
                std::vector<MeasWaveform> w = meas_waveform(x.data(), frames, ch, static_cast<double>(G->stream->rate),
                                                            hints.data(), static_cast<uint32_t>(hints.size()));
                for (const MeasWaveform& m : w) yyjson_mut_arr_append(wav, meas_waveform_json(d, &m));
                ++g_wave_meas_runs;
                r.kept->wave_take = r.scope_takes;
                r.kept->wave_hints = hints;
                r.kept->wave_rate = rate;
                r.kept->wave_channels = ch;
                r.kept->wave = std::move(w);
            }
        }
    }
    if (live && r.scope != nullptr) {  // the scope's triggered average, while it is on (Section 52)
        ScopeResultInfo si;
        std::memcpy(&si, r.scope->raw_header + 152, sizeof(si));
        if (si.mode != 0) {
            yyjson_mut_val* sa = yyjson_mut_obj(d);
            jset_str(d, sa, "mode", si.mode == 2 ? "exponential" : "linear");
            jset_int(d, sa, "records", static_cast<int64_t>(si.records));
            jset_int(d, sa, "target", si.count);
            jset_bool(d, sa, "complete", si.complete != 0);
            jset_bool(d, sa, "held", si.held != 0);
            jset_int(d, sa, "skipped", static_cast<int64_t>(si.skipped));
            jset_bool(d, sa, "showing", (r.scope->h.flags & RESF_AVERAGED) != 0);
            jset_val(d, o, "scope_average", sa);
        }
    }
    if (live) {
        if (r.scope != nullptr) jset_bool(d, o, "triggered", (r.scope->h.flags & RESF_TRIGGERED) != 0);
    } else if (g_have_ref_scope) {
        jset_bool(d, o, "triggered", false);  // the reference scope, not ported, finds no trigger
        jset_str(d, o, "run_state", kScopeRuns[g_ref_run]);
    }
    if (G->reader_on) jset_int(d, o, "missed_frames", static_cast<int64_t>(G->reader.missed_total));
    jset_num_or_null(d, o, "rate", rate);
    std::string text = json_text(d, o);
    yyjson_mut_doc_free(d);
    return text;
}

std::string main_readout() {
    return readout_of({main_scope_result(), main_scope_average_result(), main_spectrum_result(), g_spec_takes,
                       &g_spec_kept, g_scope_takes});
}

// The engine's newest results into the log's own copies (Section 131): one atomic load a slot when nothing is new.
// The trace CSVs read them too while no page keeps the pages' copies current (Section 135.3).
static void log_copies_take() {
    if (G->results != nullptr) {
        if (results_read_slot(G->results, "scope", g_log_scope_n, &g_scratch)) {
            result_take(&g_log_scope, &g_scratch);
            ++g_log_scope_takes;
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
}

std::string main_log_readout() {
    log_copies_take();
    const bool live = G->results != nullptr;
    const Result* scope = live && g_log_have_scope ? &g_log_scope : nullptr;
    const Result* avg =
        scope != nullptr && (g_log_scope.h.flags & RESF_AVERAGED) && g_log_have_avg ? &g_log_avg : nullptr;
    return readout_of({scope, avg, live && g_log_have_spec ? &g_log_spec : nullptr, g_log_spec_takes,
                       &g_log_spec_kept, g_log_scope_takes});
}

// The pages' copies are current while the gateway's pass takes them (plots running and a page or the REST page open,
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

// ---- page messages ------------------------------------------------------------------------------------------------------

// A message's value as Python's int(): the number truncated; false if it is not a number.
static bool m_int(const Msg* m, const char* key, int64_t* out) {
    const double v = mnum(m, key, kNaN);
    if (std::isnan(v)) return false;
    *out = static_cast<int64_t>(std::trunc(v));
    return true;
}

static double clampd(double v, double lo, double hi) { return std::min(std::max(v, lo), hi); }

static void scope_message(const Msg* m) {
    yyjson_mut_doc* d = SD();
    yyjson_mut_val* c = S("scope");
    static const char* const kNums[] = {"span", "level", "position", "holdoff", "hysteresis", "low", "high",
                                        "width_min", "width_max", "gen_phase_deg"};
    for (const char* k : kNums)
        if (mhas(m, k)) jset_num(d, c, k, mnum(m, k, jnum(c, k, 0.0)));
    jset_num(d, c, "span", clampd(jnum(c, "span", 0.01), 1e-4, 10.0));  // 10 s (plan Section 57)
    jset_num(d, c, "position", clampd(jnum(c, "position", 0.1), 0.0, 1.0));
    jset_num(d, c, "holdoff", clampd(jnum(c, "holdoff", 0.0), 0.0, 1e9));  // any (plan Section 57)
    jset_num(d, c, "hysteresis", std::max(jnum(c, "hysteresis", 0.0), 0.0));
    static const char* const kModes[] = {"auto", "normal", "free"};
    static const char* const kWhen[] = {"exit", "enter"};
    if (mstr_in(m, "mode", kModes, 3)) jset_str(d, c, "mode", mstr(m, "mode", ""));
    if (mstr_in(m, "slope", kTrigSlopes, 3)) jset_str(d, c, "slope", mstr(m, "slope", ""));
    if (mstr_in(m, "trigger", kTrigTypes, 4)) jset_str(d, c, "type", mstr(m, "trigger", ""));
    if (mstr_in(m, "window_when", kWhen, 2)) jset_str(d, c, "window_when", mstr(m, "window_when", ""));
    if (mstr_in(m, "pulse_condition", kPulseConds, 4)) jset_str(d, c, "pulse_condition", mstr(m, "pulse_condition", ""));
    if (mhas(m, "pulse_negative")) jset_bool(d, c, "pulse_negative", mbool(m, "pulse_negative", false));
    int64_t v;
    if (m_int(m, "channel", &v)) jset_int(d, c, "channel", v);
    if (m_int(m, "gen_tone", &v)) jset_int(d, c, "gen_tone", std::min<int64_t>(std::max<int64_t>(v, 0), 3));
    // 2 points a pixel fill the engine's 131072 (plan Section 57)
    if (m_int(m, "pixels", &v)) jset_int(d, c, "pixels", std::min<int64_t>(std::max<int64_t>(v, 100), kScopePoints / 2));
    // the action: a string, or None when absent or null; any other value is neither
    yyjson_val* av = mget(m, "action");
    const bool none = av == nullptr || yyjson_is_null(av);
    const std::string action = av != nullptr && yyjson_is_str(av) ? yyjson_get_str(av) : "";
    if (G->results != nullptr) {
        if (mhas(m, "delta")) {
            const double old = jnum(c, "delta", 0.0);
            const double dv = mnum(m, "delta", old);
            if (dv != old) lockin_set_delta(dv, "hand");  // the one offset (Section 8)
        }
        if (action == "stop") {
            g_scope_state = "stopped";
            gw_cmd(CMD_SCOPE_OFF);
        } else if (action == "run" || action == "single" || (none && g_scope_state != "stopped")) {
            if (action == "run")
                g_scope_state = "running";
            else if (action == "single")
                g_scope_state = "armed";
            scope_set();
        }
        return;
    }
    if (mhas(m, "delta")) jset_num(d, c, "delta", mnum(m, "delta", jnum(c, "delta", 0.0)));
    if (g_have_ref_scope) {  // the reference scope's run state (its traces are not ported)
        if (action == "run")
            g_ref_run = SCOPE_RUNNING;
        else if (action == "stop")
            g_ref_run = SCOPE_STOPPED;
        else if (action == "single")
            g_ref_run = SCOPE_ARMED;
    }
}

// The level ranges the gateway holds, one [lo, hi] per channel in full scale, as the state's persist.ranges
// (interfaces.md, Sections 24.5 and 24.7): neither the picture nor any other field carries them, and a program that
// only reads the persistence a page has set takes them from there (framework_plan.md, Section 50.13, the user's first
// way). Written as reals whether the message gave integers or reals; an empty list while no message has given any
// (store_default).
static void persist_ranges_state() {
    yyjson_mut_doc* d = SD();
    yyjson_mut_val* a = yyjson_mut_arr(d);
    for (const PersistRange& r : g_persist_ranges) {
        yyjson_mut_val* pair = yyjson_mut_arr(d);
        yyjson_mut_arr_append(pair, yyjson_mut_real(d, r.lo));
        yyjson_mut_arr_append(pair, yyjson_mut_real(d, r.hi));
        yyjson_mut_arr_append(a, pair);
    }
    jset_val(d, S("persist"), "ranges", a);
}

// The main page's persistence settings: on or off, what a pixel counts, how long a trace stays, the picture's size
// (its plot's, in CSS pixels) and each channel's level range in full scale.
static void persist_message(const Msg* m) {
    yyjson_mut_doc* d = SD();
    yyjson_mut_val* c = S("persist");
    if (mhas(m, "on")) jset_bool(d, c, "on", mbool(m, "on", false));
    static const char* const kCount[] = {"record", "sample"};
    static const char* const kBy[] = {"records", "seconds", "infinite"};
    if (mstr_in(m, "count", kCount, 2)) jset_str(d, c, "count", mstr(m, "count", ""));
    if (mstr_in(m, "length_by", kBy, 3)) jset_str(d, c, "length_by", mstr(m, "length_by", ""));
    if (mhas(m, "length")) jset_num(d, c, "length", clampd(mnum(m, "length", jnum(c, "length", 32.0)), 0.01, 1e6));
    if (mhas(m, "width")) {
        int64_t w = static_cast<int64_t>(clampd(mnum(m, "width", 0), kPersistMinSize, kPersistMaxWidth));
        jset_int(d, c, "width", w - w % 4);
    }
    if (mhas(m, "height"))
        jset_int(d, c, "height", static_cast<int64_t>(clampd(mnum(m, "height", 0), kPersistMinSize, kPersistMaxHeight)));
    if (mhas(m, "seq")) {
        const double s = mnum(m, "seq", kNaN);
        if (std::isnan(s))
            jset_int(d, c, "seq", 0);  // Python's default, an integer
        else
            jset_num(d, c, "seq", s);
    }
    yyjson_val* rv = mget(m, "ranges");
    if (rv != nullptr && yyjson_is_arr(rv)) {
        std::vector<PersistRange> ranges;
        size_t n = std::min<size_t>(yyjson_arr_size(rv), kPersistMaxChannels);
        for (size_t i = 0; i < n; ++i) {
            yyjson_val* pair = yyjson_arr_get(rv, i);
            if (!yyjson_is_arr(pair) || yyjson_arr_size(pair) < 2) continue;
            const double lo = vnum(yyjson_arr_get(pair, 0), kNaN), hi = vnum(yyjson_arr_get(pair, 1), kNaN);
            if (std::isfinite(lo) && std::isfinite(hi) && lo < hi) ranges.push_back({lo, hi});
        }
        g_persist_ranges = ranges;
        persist_ranges_state();
    }
    persist_set();
}

// The X-Y picture's settings from the main page (interfaces.md, Section 33.5), which passes on the X-Y window's: on or
// off, the length in seconds or infinite, the size (the window's plot area in CSS pixels), the two inputs and the
// ranges along x and y in FS, the window's number for the settings.
static void xy_persist_set() {
    yyjson_mut_val* c = S("xy_persist");
    if (G->results == nullptr || !has_slot("xy_persist")) {
        say("xy_persist", jbool(c, "on", false) ? "the X-Y picture needs the engine" : "");
        G->state_dirty = true;
        return;
    }
    g_xy_tag += 1;
    CmdResult r = send_cmd(main_xy_persist_command(c, static_cast<double>(g_xy_tag)));
    say("xy_persist", jbool(c, "on", false) || !cmd_ok(&r) ? gw_said(r) : "");
    jset_int(SD(), c, "records", 0);
    G->state_dirty = true;
}

static void xy_persist_message(const Msg* m) {
    yyjson_mut_doc* d = SD();
    yyjson_mut_val* c = S("xy_persist");
    if (mhas(m, "on")) jset_bool(d, c, "on", mbool(m, "on", false));
    static const char* const kBy[] = {"seconds", "infinite"};
    if (mstr_in(m, "length_by", kBy, 2)) jset_str(d, c, "length_by", mstr(m, "length_by", ""));
    if (mhas(m, "length")) jset_num(d, c, "length", clampd(mnum(m, "length", jnum(c, "length", 2.0)), 0.01, 1e6));
    if (mhas(m, "width")) {
        int64_t w = static_cast<int64_t>(clampd(mnum(m, "width", 0), kPersistMinSize, kPersistMaxWidth));
        jset_int(d, c, "width", w - w % 4);
    }
    if (mhas(m, "height"))
        jset_int(d, c, "height", static_cast<int64_t>(clampd(mnum(m, "height", 0), kPersistMinSize, kPersistMaxHeight)));
    if (mhas(m, "x")) jset_int(d, c, "x", static_cast<int64_t>(clampd(mnum(m, "x", 0), 0, 255)));
    if (mhas(m, "y")) jset_int(d, c, "y", static_cast<int64_t>(clampd(mnum(m, "y", 1), 0, 255)));
    for (const char* axis : {"x", "y"}) {  // each range [lo, hi] when both are numbers and lo < hi
        yyjson_val* rv = mget(m, axis[0] == 'x' ? "x_range" : "y_range");
        if (rv == nullptr || !yyjson_is_arr(rv) || yyjson_arr_size(rv) < 2) continue;
        const double lo = vnum(yyjson_arr_get(rv, 0), kNaN), hi = vnum(yyjson_arr_get(rv, 1), kNaN);
        if (!(std::isfinite(lo) && std::isfinite(hi) && lo < hi)) continue;
        jset_num(d, c, axis[0] == 'x' ? "x_lo" : "y_lo", lo);
        jset_num(d, c, axis[0] == 'x' ? "x_hi" : "y_hi", hi);
    }
    if (mhas(m, "seq")) {
        const double s = mnum(m, "seq", kNaN);
        jset_num(d, c, "seq", std::isnan(s) ? 0.0 : s);
    }
    xy_persist_set();
}

static void spectrogram_message(const Msg* m) {
    yyjson_mut_doc* d = SD();
    yyjson_mut_val* c = S("spectrogram");
    int64_t v;
    if (m_int(m, "nfft", &v)) jset_int(d, c, "nfft", v);
    if (m_int(m, "channel", &v)) jset_int(d, c, "channel", v);
    if (mstr_in(m, "window", kWindowNames, kProcWindows)) jset_str(d, c, "window", mstr(m, "window", ""));
    if (mhas(m, "overlap")) {
        const double o = mnum(m, "overlap", kNaN);
        if (!std::isnan(o)) jset_num(d, c, "overlap", o);
    }
    // the row limit and how a row combines its segments (framework_plan.md, Section 156.7): only the values offered
    if (m_int(m, "max_rows", &v))
        for (uint32_t r : kSgramMaxRows)
            if (v == r) jset_int(d, c, "max_rows", v);
    static const char* const kCombine[] = {"mean", "peak"};
    if (mstr_in(m, "combine", kCombine, 2)) jset_str(d, c, "combine", mstr(m, "combine", ""));
    if (g_have_sgram) configure_spectrogram();
}

static void measure_message(const Msg* m) {
    yyjson_mut_doc* d = SD();
    yyjson_mut_val* c = S("measure");
    const double f_lo = std::max(0.0, mnum(m, "f_lo", jnum(c, "f_lo", 20.0)));
    jset_num(d, c, "f_lo", f_lo);
    jset_num(d, c, "f_hi", std::max(f_lo + 1.0, mnum(m, "f_hi", jnum(c, "f_hi", 20000.0))));
    // any number: the measurement stops at the band's top and at Nyquist (plan Section 57); the bound keeps an int
    const double h = clampd(mnum(m, "harmonics", static_cast<double>(jint(c, "harmonics", 9))), 1.0, 2147483645.0);
    jset_int(d, c, "harmonics", static_cast<int64_t>(h));
    // the J-test reading (Section 18.1): off (0) or the J-test's word length, 16 or 24; any other value keeps the
    // setting; the margin any finite number of dB
    const double jt = mnum(m, "jtest", static_cast<double>(jint(c, "jtest", 0)));
    if (jt == 0.0 || jt == 16.0 || jt == 24.0) jset_int(d, c, "jtest", static_cast<int64_t>(jt));
    const double mg = mnum(m, "jtest_margin_db", jnum(c, "jtest_margin_db", 10.0));
    if (std::isfinite(mg)) jset_num(d, c, "jtest_margin_db", mg);
}

// The main page's views of the spectrum that a preset carries (framework_plan.md, Section 86.14; interfaces.md,
// Section 18): the store's "spectrum_view", null until the first page sends the one it keeps in its browser, then
// {units: "power" | "density", octave_bands: {on, bands}, band_power: {on, lo_hz, hi_hz}, level_axis and
// sg_level_axis: "db" | "linear"} (the spectrum's and the spectrogram's level axes, framework_plan.md Section 96). The
// page computes all of them from the spectrum as before; the gateway only keeps the choice, and nothing goes to the
// engine. {type: "spectrum_view", units, octave_bands, band_power, level_axis, sg_level_axis}: the fields given replace
// the kept ones whole.
static void spectrum_view_message(const Msg* m) {
    static const char* const kKeys[] = {"units", "octave_bands", "band_power", "level_axis", "sg_level_axis"};
    yyjson_mut_doc* d = SD();
    yyjson_mut_val* c = jget(G->store.root, "spectrum_view");
    if (c == nullptr || !yyjson_mut_is_obj(c)) {
        c = yyjson_mut_obj(d);
        yyjson_mut_obj_put(G->store.root, yyjson_mut_str(d, "spectrum_view"), c);
    }
    std::vector<std::string> refused;
    jmerge_keys(d, c, m->root, kKeys, 5, &refused);
}

struct SpecKeys {
    int64_t nfft, count, pair_a, pair_b;
    std::string window, average, length_by, cross;
    double overlap, seconds;
    bool triggered;
    bool reject_overload;
    bool vector;
    bool invert;
};

static SpecKeys spec_keys(yyjson_mut_val* c) {
    SpecKeys k;
    k.nfft = jint(c, "nfft", 8192);
    k.window = jstr(c, "window", kSpectrumDefaultWindow);
    k.overlap = jnum(c, "overlap", 0.5);
    k.average = jstr(c, "average", "none");
    k.length_by = jstr(c, "length_by", "unbounded");
    k.count = jint(c, "count", 100);
    k.seconds = jnum(c, "seconds", 1.0);
    k.cross = jstr(c, "cross", "off");
    yyjson_mut_val* pair = jget(c, "pair");
    const bool two = pair != nullptr && yyjson_mut_is_arr(pair) && yyjson_mut_arr_size(pair) >= 2;
    k.pair_a = two ? yyjson_mut_get_sint(yyjson_mut_arr_get(pair, 0)) : 0;
    k.pair_b = two ? yyjson_mut_get_sint(yyjson_mut_arr_get(pair, 1)) : 1;
    k.triggered = jbool(c, "triggered", false);
    k.reject_overload = jbool(c, "reject_overload", false);
    k.vector = jbool(c, "vector", false);
    k.invert = jbool(c, "invert", false);
    return k;
}

static void spectrum_message(const Msg* m) {
    yyjson_mut_doc* d = SD();
    yyjson_mut_val* c = S("spectrum");
    // An overlap above 31/32, beyond the pages' choices, refuses the whole message with the reason, so that nothing
    // changes: the hop stays at least nfft/32 frames, which bounds the engine's analysis on its command thread
    // (framework_plan.md, Section 132; the rule is the engine's, welch_overlap_ok).
    if (mhas(m, "overlap")) {
        const double o = mnum(m, "overlap", kNaN);
        if (!welch_overlap_ok(o)) {
            char given[48];
            if (std::isfinite(o))
                std::snprintf(given, sizeof(given), "%.6g %%", o * 100.0);
            else
                std::snprintf(given, sizeof(given), "not a number");
            say("spectrum", std::string("refused: overlap ") + given +
                                "; the spectrum takes 0 to 96.875 %, a hop of at least 1/32 of the FFT length");
            G->state_dirty = true;
            return;
        }
    }
    const SpecKeys before = spec_keys(c);
    int64_t v;
    if (m_int(m, "nfft", &v) && (v & (v - 1)) == 0 && v >= 256 && v <= (1 << 19)) jset_int(d, c, "nfft", v);
    if (mstr_in(m, "window", kWindowNames, kProcWindows)) jset_str(d, c, "window", mstr(m, "window", ""));
    if (mhas(m, "overlap")) jset_num(d, c, "overlap", mnum(m, "overlap", before.overlap));  // taken above
    if (mstr_in(m, "average", kAverageModes, 4)) jset_str(d, c, "average", mstr(m, "average", ""));
    if (mstr_in(m, "length_by", kLengths, 3)) jset_str(d, c, "length_by", mstr(m, "length_by", ""));
    if (mhas(m, "count"))
        jset_int(d, c, "count",
                 static_cast<int64_t>(clampd(mnum(m, "count", static_cast<double>(before.count)), 1.0, 4294967295.0)));
    // the count and the time only above 0; the engine's count is 32 bits (plan Section 57)
    if (mhas(m, "seconds")) jset_num(d, c, "seconds", clampd(mnum(m, "seconds", before.seconds), 1e-9, 1e12));
    if (mstr_in(m, "cross", kCrossKinds, 4)) jset_str(d, c, "cross", mstr(m, "cross", ""));
    yyjson_val* pv = mget(m, "pair");
    if (pv != nullptr && yyjson_is_arr(pv) && yyjson_arr_size(pv) >= 2) {
        const double a = vnum(yyjson_arr_get(pv, 0), kNaN), b = vnum(yyjson_arr_get(pv, 1), kNaN);
        if (!std::isnan(a) && !std::isnan(b)) {
            const int64_t ia = static_cast<int64_t>(std::trunc(a)), ib = static_cast<int64_t>(std::trunc(b));
            if (ia != ib) {  // one channel twice is its own spectrum
                yyjson_mut_val* arr = yyjson_mut_arr(d);
                yyjson_mut_arr_append(arr, yyjson_mut_sint(d, ia));
                yyjson_mut_arr_append(arr, yyjson_mut_sint(d, ib));
                jset_val(d, c, "pair", arr);
            }
        }
    }
    if (mhas(m, "triggered")) jset_bool(d, c, "triggered", mbool(m, "triggered", false));
    if (mhas(m, "reject_overload")) jset_bool(d, c, "reject_overload", mbool(m, "reject_overload", false));
    if (mhas(m, "vector")) jset_bool(d, c, "vector", mbool(m, "vector", false));
    if (mhas(m, "invert")) jset_bool(d, c, "invert", mbool(m, "invert", false));  // Section 85.6
    const SpecKeys now = spec_keys(c);
    const bool nfft_changed = now.nfft != before.nfft;
    const bool changed = nfft_changed || now.window != before.window || now.overlap != before.overlap ||
                         now.average != before.average || now.length_by != before.length_by ||
                         now.count != before.count || now.seconds != before.seconds || now.cross != before.cross ||
                         now.pair_a != before.pair_a || now.pair_b != before.pair_b || now.triggered != before.triggered ||
                         now.reject_overload != before.reject_overload || now.vector != before.vector ||
                         now.invert != before.invert;
    const std::string action = mstr(m, "action", "");
    if (G->results != nullptr) {
        if (changed) spectrum_set();
        if (action == "restart") {
            gw_cmd(CMD_SPECTRUM_CLEAR);
            forget("spectrum");
            jset_bool(SD(), S("spectrum"), "hold", false);
        } else if (action == "stop" || action == "continue") {
            gw_cmd(CMD_SPECTRUM_HOLD, 0, {}, {action == "stop" ? 1 : 0});
            jset_bool(SD(), S("spectrum"), "hold", action == "stop");
        }
    } else if (g_have_ref_spec) {
        configure_spectrum();
        if (action == "restart")
            spectrum_clear(&g_ref_spec);
        else if (action == "stop")
            g_ref_spec.hold = true;
        else if (action == "continue")
            g_ref_spec.hold = false;
    }
    if (nfft_changed) gen_tone_nfft_changed();  // a tone locked to an FFT bin moves with the FFT length
}

// The scope's triggered average (Section 52): its settings, and `action` restart, stop or continue.
static void scope_average_message(const Msg* m) {
    yyjson_mut_doc* d = SD();
    yyjson_mut_val* c = S("scope_average");
    static const char* const kSavgModes[] = {"off", "linear", "exponential"};
    static const char* const kSavgBy[] = {"count", "unbounded"};
    const std::string mode0 = jstr(c, "mode", "off"), by0 = jstr(c, "length_by", "count");
    const int64_t count0 = jint(c, "count", 64);
    if (mstr_in(m, "mode", kSavgModes, 3)) jset_str(d, c, "mode", mstr(m, "mode", ""));
    if (mstr_in(m, "length_by", kSavgBy, 2)) jset_str(d, c, "length_by", mstr(m, "length_by", ""));
    if (mhas(m, "count"))
        jset_int(d, c, "count",  // the engine's 32-bit count (plan Section 57)
                 static_cast<int64_t>(clampd(mnum(m, "count", static_cast<double>(count0)), 1.0, 4294967295.0)));
    const bool changed = jstr(c, "mode", "off") != mode0 || jstr(c, "length_by", "count") != by0 ||
                         jint(c, "count", 64) != count0;
    const std::string action = mstr(m, "action", "");
    if (changed) {
        jset_bool(d, c, "hold", false);
        scope_average_set();
    }
    if (G->results == nullptr) return;
    if (action == "restart") {
        CmdResult r = send_cmd(main_scope_average_command(c, 3));
        jset_bool(d, c, "hold", false);
        forget("scope");
        say("scope_average", gw_said(r));
    } else if (action == "stop" || action == "continue") {
        CmdResult r = send_cmd(main_scope_average_command(c, action == "stop" ? 1 : 2));
        jset_bool(d, c, "hold", action == "stop");
        say("scope_average", gw_said(r));
    }
    G->state_dirty = true;
}

bool main_handle(const char* kind, const Msg* m) {
    if (std::strcmp(kind, "scope") == 0)
        scope_message(m);
    else if (std::strcmp(kind, "scope_average") == 0)
        scope_average_message(m);
    else if (std::strcmp(kind, "persist") == 0)
        persist_message(m);
    else if (std::strcmp(kind, "xy_persist") == 0)
        xy_persist_message(m);
    else if (std::strcmp(kind, "spectrogram") == 0)
        spectrogram_message(m);
    else if (std::strcmp(kind, "spectrum") == 0)
        spectrum_message(m);
    else if (std::strcmp(kind, "measure") == 0)
        measure_message(m);
    else if (std::strcmp(kind, "spectrum_view") == 0)
        spectrum_view_message(m);
    else
        return false;
    return true;
}

// ---- the state message --------------------------------------------------------------------------------------------------

void main_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    yyjson_mut_val* scope = jcopy(d, S("scope"));
    const char* run = G->results != nullptr ? g_scope_state.c_str() : (g_have_ref_scope ? kScopeRuns[g_ref_run] : "running");
    jset_str(d, scope, "run_state", run);
    jset_val(d, m, "scope", scope);

    yyjson_mut_val* sc = S("spectrum");
    yyjson_mut_val* spec = jcopy(d, sc);
    if (G->stream != nullptr) {
        const double fs = static_cast<double>(G->stream->rate);
        const int64_t nfft = jint(sc, "nfft", 8192);
        jset_num(d, spec, "bin_hz", fs / static_cast<double>(nfft));
        jset_int(d, spec, "target", main_spectrum_count(sc, fs));
        jset_int(d, spec, "hop", hop_from_overlap(nfft, jnum(sc, "overlap", 0.5)));
        jset_num(d, spec, "enbw_bins",
                 window_enbw_bins(window_code(jstr(sc, "window", kSpectrumDefaultWindow).c_str())));
        if (G->results == nullptr && g_have_ref_spec) {
            jset_bool(d, spec, "hold", g_ref_spec.hold);
            jset_bool(d, spec, "complete", spectrum_complete(&g_ref_spec));
        }
    }
    jset_val(d, m, "spectrum", spec);

    yyjson_mut_val* sg = jcopy(d, S("spectrogram"));
    if (g_have_sgram) {
        jset_num(d, sg, "bin_hz", g_sgram.rate / g_sgram.nfft);
        jset_int(d, sg, "bins", spectrogram_bins(&g_sgram));
        jset_num(d, sg, "row_interval_s", spectrogram_row_interval(&g_sgram));
        jset_int(d, sg, "rows_averaged", g_sgram.average);
    }
    jset_val(d, m, "spectrogram", sg);
    jset_val(d, m, "measure", jcopy(d, S("measure")));
    jset_val(d, m, "persist", jcopy(d, S("persist")));
    jset_val(d, m, "scope_average", jcopy(d, S("scope_average")));
    jset_val(d, m, "xy_persist", jcopy(d, S("xy_persist")));
    jset_val(d, m, "spectrum_view", jcopy(d, jget(G->store.root, "spectrum_view")));
}

// ---- hooks for other parts ----------------------------------------------------------------------------------------------

double main_spectrum_nfft() { return jnum(S("spectrum"), "nfft", 8192); }

void main_set_delta_value(double frames) { jset_num(SD(), S("scope"), "delta", frames); }
