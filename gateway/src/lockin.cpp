// The lock-in part (modules.h, lockin.h): the engine's lock-in on the Lock-in page (interfaces.md, Sections 16, 16.6 and
// 16.7; framework_plan.md, Sections 22 and 24). A port of frontend/scm_client/lockin.py (the snapshot in the results
// mapping, the lock-in stream, the commands that set the lock-in) and of frontend/gateway.py's _send_lockin,
// _lockin_message, the "lockin" branch of handle(), the "lockin" field of _state_message and the lock-in's part of
// _close_results. The offset Delta is in delta.cpp.
//
// The settings (Python's lockin_cfg) live in the store's object "lockin", started from the default state, so that the
// state message carries them as the Python gateway did; the Files part adds the history fields to the state's copy.
#include "lockin.h"

#include <algorithm>
#include <climits>
#include <cmath>
#include <complex>
#include <cstdio>
#include <cstring>
#include <vector>

#include "../../engine/src/lockin.h"  // the engine's demodulator bank (kMaxDemods, kMaxPlls); this folder has a lockin.h
#include "defaults.h"
#include "feedback.h"  // kFastDemods
#include "gw.h"
#include "modules.h"

static_assert(kLockinDemods == static_cast<int>(kMaxDemods), "the engine's demodulators");
static_assert(kLockinPlls == static_cast<int>(kMaxPlls), "the engine's PLLs");
static_assert(kLockinFast == static_cast<int>(kFastDemods), "the engine's fast demodulators");

static const double kPi = 3.14159265358979323846;

// ---- the part's state -------------------------------------------------------------------------------------------------

static double g_t_lockin = 0.0;  // the next snapshot read (at most ten a second)
static uint64_t g_n = 0;         // the number of the snapshot read last
static LockinSnapshot g_snap;
static bool g_have_snap = false;

// The lock-in stream (its name is in the snapshot) and a reader of it: each poll returns the frames written since the
// previous one (scm_client/reader.py, StreamReader, with the stream's capacity as the most frames per poll).
static StreamMap* g_stream = nullptr;
static std::string g_stream_name;
static bool g_reader_started = false;
static uint64_t g_reader_next = 0;
static std::vector<float> g_reader_buf;
static std::vector<BlockRecord> g_recs;  // the lock-in stream's block records of a poll

static LockinCalFactor g_cal_factor = nullptr;
static LockinCalName g_cal_name = nullptr;
static LockinHistoryAdd g_history_add = nullptr;
static LockinHistorySeconds g_history_seconds = nullptr;
static LockinHistoryClear g_history_clear = nullptr;
static LockinHistoryRecord g_history_record = nullptr;
static LockinSnapshotHook g_snapshot_hook = nullptr;

void lockin_set_calibration_hooks(LockinCalFactor factor, LockinCalName name) {
    g_cal_factor = factor;
    g_cal_name = name;
}

void lockin_set_history_hooks(LockinHistoryAdd add, LockinHistorySeconds set_seconds, LockinHistoryClear clear,
                              LockinHistoryRecord record) {
    g_history_record = record;
    g_history_add = add;
    g_history_seconds = set_seconds;
    g_history_clear = clear;
}

void lockin_set_snapshot_hook(LockinSnapshotHook hook) { g_snapshot_hook = hook; }

static yyjson_mut_val* cfg() { return store_obj(&G->store, "lockin"); }

static yyjson_mut_val* cfg_rec(const char* list, int j) {
    yyjson_mut_val* a = jget(cfg(), list);
    if (a == nullptr || !yyjson_mut_is_arr(a)) return nullptr;
    return yyjson_mut_arr_get(a, static_cast<size_t>(j));
}

static int64_t as_int(double v) {  // Python's int() of a float: toward zero
    if (!std::isfinite(v)) return 0;
    if (v >= 9.2e18) return LLONG_MAX;
    if (v <= -9.2e18) return LLONG_MIN;
    return static_cast<int64_t>(v);
}

// ---- the commands (scm_client/lockin.py) ------------------------------------------------------------------------------

static int64_t map_name(const std::string& v, const char* const* names, const int64_t* codes, int n, int64_t def) {
    for (int i = 0; i < n; ++i)
        if (v == names[i]) return codes[i];
    return def;
}

static const char* const kInputs[] = {"single", "difference"};
static const int64_t kInputCodes[] = {0, 1};
static const char* const kRefs[] = {"generator", "oscillator", "pll"};
static const int64_t kRefCodes[] = {0, 1, 2};
static const char* const kFastRefs[] = {"oscillator", "generator"};
static const int64_t kFastRefCodes[] = {0, 1};
static const char* const kQuantities[] = {"x", "y", "r", "phase"};
static const int64_t kQuantityCodes[] = {0, 1, 2, 3};
static const char* const kActuators[] = {"amplitude", "phase", "frequency"};
static const int64_t kActuatorCodes[] = {0, 1, 2};

LockinArgs lockin_demod_command(yyjson_mut_val* s) {
    LockinArgs a = {};
    a.iargs[0] = map_name(jstr(s, "input", "single"), kInputs, kInputCodes, 2, 0) + 256 * jint(s, "a", 0) +
                 65536 * jint(s, "b", 1);
    a.iargs[1] = map_name(jstr(s, "ref", "oscillator"), kRefs, kRefCodes, 3, 1) + 256 * jint(s, "ref_index", 0);
    const int64_t poles = jint(s, "poles", 4);
    a.iargs[2] = jint(s, "harmonic", 1) + 256 * poles + 65536 * jint(s, "periods", 1);
    a.iargs[3] = jint(s, "ratio_to", -1);
    a.niargs = 4;
    // args[5]: the bank's means before each output, 1 or 2 (0 keeps them; interfaces.md, Section 16.7)
    a.args[0] = jnum(s, "freq_hz", 1000.0);
    a.args[1] = jnum(s, "phase_deg", 0.0) * kPi / 180.0;
    a.args[2] = jnum(s, "tau", 0.1);
    a.args[3] = jnum(s, "rate", 100.0);
    a.args[4] = jnum(s, "window", 1.0);
    a.args[5] = jnum(s, "means", 0);
    a.nargs = 6;
    return a;
}

LockinArgs lockin_fast_command(yyjson_mut_val* s) {
    LockinArgs a = {};
    a.iargs[0] = jint(s, "input", 0) + 256 * map_name(jstr(s, "ref", "generator"), kFastRefs, kFastRefCodes, 2, 1) +
                 65536 * jint(s, "tone", 0);
    a.iargs[1] = jint(s, "harmonic", 1) + 256 * jint(s, "poles", 1);
    a.niargs = 2;
    a.args[0] = jnum(s, "freq_hz", 1000.0);
    a.args[1] = jnum(s, "phase_deg", 0.0) * kPi / 180.0;
    a.args[2] = jnum(s, "tau", 0.005);
    a.nargs = 3;
    return a;
}

LockinArgs lockin_ctl_command(yyjson_mut_val* s) {
    LockinArgs a = {};
    const int64_t q = map_name(jstr(s, "quantity", "r"), kQuantities, kQuantityCodes, 4, 2);
    const int64_t act = map_name(jstr(s, "actuator", "amplitude"), kActuators, kActuatorCodes, 3, 0);
    a.iargs[0] = jint(s, "demod", 0) + 256 * q + 65536 * act;
    a.iargs[1] = jint(s, "tone", 0);
    a.niargs = 2;
    double sp = jnum(s, "setpoint", 0.0);
    if (q == 3) sp = sp * kPi / 180.0;
    a.args[0] = sp;
    a.args[1] = jnum(s, "kp", 0.0);
    a.args[2] = jnum(s, "ki", 1.0);
    a.args[3] = jnum(s, "out_min", 0.0);
    a.args[4] = jnum(s, "out_max", 0.5);
    a.args[5] = jnum(s, "slew", 0.0);
    a.nargs = 6;
    return a;
}

LockinArgs lockin_pll_command(yyjson_mut_val* s) {
    LockinArgs a = {};
    a.args[0] = jnum(s, "f_start", 0.0);
    a.args[1] = jnum(s, "bandwidth", 0.0);
    a.args[2] = jnum(s, "lock_limit", 0.0);
    a.args[3] = jnum(s, "min_amplitude", 0.0);
    a.nargs = 4;
    a.iargs[0] = jint(s, "channel", 0);
    a.niargs = 1;
    return a;
}

LockinArgs lockin_stats_command(double window, bool reset) {
    LockinArgs a = {};
    a.args[0] = window;
    a.nargs = 1;
    a.iargs[0] = reset ? 1 : 0;
    a.niargs = 1;
    return a;
}

static CmdResult send(uint32_t code, int target, const LockinArgs* a) {
    std::vector<double> args;
    std::vector<int64_t> iargs;
    if (a != nullptr) {
        args.assign(a->args, a->args + a->nargs);
        iargs.assign(a->iargs, a->iargs + a->niargs);
    }
    return gw_cmd_v(code, static_cast<uint32_t>(target), args, iargs, "", 2.0);
}

// ---- the snapshot -----------------------------------------------------------------------------------------------------

bool lockin_decode_snapshot(const Result* r, LockinSnapshot* out) {
    const size_t nvals = r->values.size() / 8;
    const size_t rows = nvals / kLockinColumns;  // 10 rows, or 13 with feedback
    if (rows < static_cast<size_t>(kLockinDemods + kLockinPlls)) return false;
    const double* v = r->f64();
    for (int j = 0; j < kLockinDemods; ++j) {
        const double* w = v + j * kLockinColumns;
        LockinDemodRow& d = out->demods[j];
        const int64_t flags = as_int(w[0]);
        d.enabled = (flags & 1) != 0;
        d.settled = (flags & 2) != 0;
        d.overload = (flags & 4) != 0;
        d.ref_missing = (flags & 8) != 0;
        d.x = w[1];
        d.y = w[2];
        d.r = w[3];
        d.phase = w[4];
        d.mean_x = w[5];
        d.mean_y = w[6];
        d.std_x = w[7];
        d.std_y = w[8];
        d.ref_hz = w[9];
        d.tau = w[10];
        d.poles = as_int(w[11]);
        d.enbw = w[12];
        d.rate = w[13];
        d.index = as_int(w[14]);
        d.generation = as_int(w[15]);
        d.has_cal = false;
        d.cal_re = d.cal_im = 0.0;
    }
    for (int p = 0; p < kLockinPlls; ++p) {
        const double* w = v + (kLockinDemods + p) * kLockinColumns;
        LockinPllRow& q = out->plls[p];
        const int64_t flags = as_int(w[0]);
        q.enabled = (flags & 1) != 0;
        q.locked = (flags & 2) != 0;
        q.freq_hz = w[1];
        q.phase_err = w[2];
        q.amplitude = w[3];
        q.bandwidth = w[4];
        q.channel = as_int(w[5]);
        q.locked_s = w[7];
    }
    const size_t base = kLockinDemods + kLockinPlls;
    out->has_feedback = rows >= base + kLockinFast + 1;  // an engine with the feedback path (Section 16.6)
    if (out->has_feedback) {
        for (int j = 0; j < kLockinFast; ++j) {
            const double* w = v + (base + j) * kLockinColumns;
            LockinFastRow& f = out->fast[j];
            const int64_t flags = as_int(w[0]);
            f.enabled = (flags & 1) != 0;
            f.valid = (flags & 2) != 0;
            f.x = w[1];
            f.y = w[2];
            f.r = w[3];
            f.phase = w[4];
            f.input = as_int(w[5]);
            f.ref_generator = as_int(w[6]) == 1;
            f.tone = as_int(w[7]);
            f.harmonic = as_int(w[8]);
            f.ref_hz = w[9];
            f.tau = w[10];
            f.poles = as_int(w[11]);
            f.enbw = w[12];
            f.index = as_int(w[14]);
        }
        const double* w = v + (base + kLockinFast) * kLockinColumns;
        LockinCtlRow& c = out->ctl;
        const int64_t flags = as_int(w[0]);
        c.on = (flags & 1) != 0;
        c.acting = (flags & 2) != 0;
        c.held = (flags & 4) != 0;
        c.limited = (flags & 8) != 0;
        c.no_tone = (flags & 16) != 0;
        c.outside = (flags & 32) != 0;
        c.measured = w[1];
        c.error = w[2];
        c.output = w[3];
        c.setpoint = w[4];
        c.kp = w[5];
        c.ki = w[6];
        c.demod = as_int(w[7]);
        c.quantity = as_int(w[8]);
        c.actuator = as_int(w[9]);
        c.tone = as_int(w[10]);
        c.out_min = w[11];
        c.out_max = w[12];
        c.slew = w[13];
        c.index = as_int(w[14]);
    }
    // bytes 160 to 223 of the buffer header: the lock-in stream's mapping name, up to its first zero
    const char* name = reinterpret_cast<const char*>(r->raw_header + 160);
    size_t len = 0;
    while (len < 64 && name[len] != 0) ++len;
    out->stream.assign(name, len);
    out->rate = r->h.dx > 0 ? 1.0 / r->h.dx : 0.0;
    out->has_cal = false;
    out->calibration.clear();
    out->number = r->number;
    return true;
}

std::string lockin_snapshot_json(const LockinSnapshot* s) {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* m = yyjson_mut_obj(d);
    jset_str(d, m, "type", "lockin");
    yyjson_mut_val* demods = yyjson_mut_arr(d);
    for (int j = 0; j < kLockinDemods; ++j) {
        const LockinDemodRow& r = s->demods[j];
        yyjson_mut_val* o = yyjson_mut_obj(d);
        jset_bool(d, o, "enabled", r.enabled);
        jset_bool(d, o, "settled", r.settled);
        jset_bool(d, o, "overload", r.overload);
        jset_bool(d, o, "ref_missing", r.ref_missing);
        jset_num(d, o, "x", r.x);
        jset_num(d, o, "y", r.y);
        jset_num(d, o, "r", r.r);
        jset_num(d, o, "phase", r.phase);
        jset_num(d, o, "mean_x", r.mean_x);
        jset_num(d, o, "mean_y", r.mean_y);
        jset_num(d, o, "std_x", r.std_x);
        jset_num(d, o, "std_y", r.std_y);
        jset_num(d, o, "ref_hz", r.ref_hz);
        jset_num(d, o, "tau", r.tau);
        jset_int(d, o, "poles", r.poles);
        jset_num(d, o, "enbw", r.enbw);
        jset_num(d, o, "rate", r.rate);
        jset_int(d, o, "index", r.index);
        jset_int(d, o, "generation", r.generation);
        if (s->has_cal) {
            if (r.has_cal) {
                yyjson_mut_val* c = yyjson_mut_arr(d);
                yyjson_mut_arr_append(c, yyjson_mut_real(d, r.cal_re));
                yyjson_mut_arr_append(c, yyjson_mut_real(d, r.cal_im));
                jset_val(d, o, "cal", c);
            } else {
                jset_null(d, o, "cal");
            }
        }
        yyjson_mut_arr_append(demods, o);
    }
    jset_val(d, m, "demods", demods);
    yyjson_mut_val* plls = yyjson_mut_arr(d);
    for (int p = 0; p < kLockinPlls; ++p) {
        const LockinPllRow& r = s->plls[p];
        yyjson_mut_val* o = yyjson_mut_obj(d);
        jset_bool(d, o, "enabled", r.enabled);
        jset_bool(d, o, "locked", r.locked);
        jset_num(d, o, "freq_hz", r.freq_hz);
        jset_num(d, o, "phase_err", r.phase_err);
        jset_num(d, o, "amplitude", r.amplitude);
        jset_num(d, o, "bandwidth", r.bandwidth);
        jset_int(d, o, "channel", r.channel);
        jset_num(d, o, "locked_s", r.locked_s);
        yyjson_mut_arr_append(plls, o);
    }
    jset_val(d, m, "plls", plls);
    jset_str(d, m, "stream", s->stream);
    jset_num(d, m, "rate", s->rate);
    if (s->has_feedback) {
        yyjson_mut_val* fast = yyjson_mut_arr(d);
        for (int j = 0; j < kLockinFast; ++j) {
            const LockinFastRow& r = s->fast[j];
            yyjson_mut_val* o = yyjson_mut_obj(d);
            jset_bool(d, o, "enabled", r.enabled);
            jset_bool(d, o, "valid", r.valid);
            jset_num(d, o, "x", r.x);
            jset_num(d, o, "y", r.y);
            jset_num(d, o, "r", r.r);
            jset_num(d, o, "phase", r.phase);
            jset_int(d, o, "input", r.input);
            jset_str(d, o, "ref", r.ref_generator ? "generator" : "oscillator");
            jset_int(d, o, "tone", r.tone);
            jset_int(d, o, "harmonic", r.harmonic);
            jset_num(d, o, "ref_hz", r.ref_hz);
            jset_num(d, o, "tau", r.tau);
            jset_int(d, o, "poles", r.poles);
            jset_num(d, o, "enbw", r.enbw);
            jset_int(d, o, "index", r.index);
            yyjson_mut_arr_append(fast, o);
        }
        jset_val(d, m, "fast", fast);
        const LockinCtlRow& c = s->ctl;
        yyjson_mut_val* o = yyjson_mut_obj(d);
        jset_bool(d, o, "on", c.on);
        jset_bool(d, o, "acting", c.acting);
        jset_bool(d, o, "held", c.held);
        jset_bool(d, o, "limited", c.limited);
        jset_bool(d, o, "no_tone", c.no_tone);
        jset_bool(d, o, "outside", c.outside);
        jset_num(d, o, "measured", c.measured);
        jset_num(d, o, "error", c.error);
        jset_num(d, o, "output", c.output);
        jset_num(d, o, "setpoint", c.setpoint);
        jset_num(d, o, "kp", c.kp);
        jset_num(d, o, "ki", c.ki);
        jset_int(d, o, "demod", c.demod);
        jset_str(d, o, "quantity", c.quantity >= 0 && c.quantity < 4 ? kQuantities[c.quantity] : "r");
        jset_str(d, o, "actuator", c.actuator >= 0 && c.actuator < 3 ? kActuators[c.actuator] : "amplitude");
        jset_int(d, o, "tone", c.tone);
        jset_num(d, o, "out_min", c.out_min);
        jset_num(d, o, "out_max", c.out_max);
        jset_num(d, o, "slew", c.slew);
        jset_int(d, o, "index", c.index);
        jset_val(d, m, "ctl", o);
    }
    if (s->has_cal) jset_str(d, m, "calibration", s->calibration);
    std::string text = json_text(d, m);
    yyjson_mut_doc_free(d);
    return text;
}

const LockinSnapshot* lockin_snapshot() { return g_have_snap ? &g_snap : nullptr; }

// Per demodulator of the snapshot, the factor [re, im] that turns its X + iY in FS rms into V rms, K_in H_eq(h f_r) at
// its frequency ref_hz (Section 22.6), or null: for a demodulator the gateway has not set (one on since before the
// gateway started, whose input it does not know), for a ratio, for an input without K, and for the difference of two
// inputs whose factors differ by more than 1 % (their difference has no single scale). calibrationweb.py, lockin_cal.
void lockin_apply_calibration(LockinSnapshot* s) {
    s->has_cal = true;
    s->calibration = g_cal_name != nullptr ? g_cal_name() : std::string();
    for (int j = 0; j < kLockinDemods; ++j) {
        LockinDemodRow& d = s->demods[j];
        d.has_cal = false;
        yyjson_mut_val* c = cfg_rec("demods", j);
        if (c == nullptr || g_cal_factor == nullptr) continue;
        const double f = d.ref_hz;
        if (!jbool(c, "on", false) || jint(c, "ratio_to", -1) >= 0) continue;
        double are = 0, aim = 0;
        bool have_a = g_cal_factor(static_cast<int>(jint(c, "a", 0)), f, &are, &aim);
        if (jstr(c, "input", "") == "difference" && have_a) {
            double bre = 0, bim = 0;
            const bool have_b = g_cal_factor(static_cast<int>(jint(c, "b", 1)), f, &bre, &bim);
            const std::complex<double> ha(are, aim), hb(bre, bim);
            if (!have_b || std::abs(ha - hb) > 0.01 * std::abs(ha)) {
                have_a = false;
            } else {
                const std::complex<double> h = (ha + hb) / 2.0;
                are = h.real();
                aim = h.imag();
            }
        }
        if (have_a) {
            d.has_cal = true;
            d.cal_re = are;
            d.cal_im = aim;
        }
    }
}

// ---- the lock-in stream -------------------------------------------------------------------------------------------------

static void close_stream() {
    if (g_stream != nullptr) stream_close(g_stream);
    g_stream = nullptr;
    g_stream_name.clear();
    g_reader_started = false;
    g_reader_next = 0;
    g_reader_buf.clear();
    g_reader_buf.shrink_to_fit();
}

// New frames of the lock-in stream since the previous poll (scm_client/reader.py, StreamReader.poll): false if none.
// The first poll starts at the current write count and returns nothing.
static bool poll_stream(uint64_t* first, uint64_t* frames) {
    if (g_stream == nullptr) return false;
    Ring* ring = &g_stream->v.ring;
    if (!g_reader_started) {
        g_reader_started = true;
        g_reader_next = ring->counts->write_count.load(std::memory_order_acquire);
        return false;
    }
    const uint64_t cap = ring->capacity;
    if (g_reader_buf.size() != static_cast<size_t>(cap * ring->channels))
        g_reader_buf.assign(static_cast<size_t>(cap * ring->channels), 0.0f);
    LossyCopy c = ring_copy_lossy(ring, g_reader_next, cap, g_stream->v.hdr->largest_write_frames, g_reader_buf.data());
    if (c.frames > 0 || c.missed > 0) g_reader_next = c.first_index + c.frames;
    if (c.frames == 0) return false;
    *first = c.first_index;
    *frames = c.frames;
    return true;
}

// A run of lock-in frames whose capture indices go on D apart: frames first .. first + frames - 1 of the lock-in
// stream, the first at capture index `capture`.
struct LockinPiece {
    uint64_t first, frames;
    int64_t capture;
};

// The frames first .. first + frames - 1 in runs by capture index, from the lock-in stream's block records: a record's
// device_position is the capture index of its first output, its outputs D capture frames apart (interfaces.md, Section
// 16.2). Empty when the records do not reach back to `first` (overwritten) or D is not known; frames that no record
// covers are left out.
static void capture_pieces(uint64_t first, uint64_t frames, uint64_t D, std::vector<LockinPiece>* out) {
    out->clear();
    if (D == 0 || g_stream == nullptr) return;
    if (g_recs.size() < 1024) g_recs.resize(1024);
    bool complete = false;
    const uint64_t n = blocks_copy_since(&g_stream->v.blocks, first, g_recs.data(), g_recs.size(), &complete);
    if (!complete) return;
    const uint64_t end = first + frames;
    for (uint64_t r = 0; r < n; ++r) {
        const BlockRecord& b = g_recs[r];
        const uint64_t a = std::max<uint64_t>(b.first_index, first);
        const uint64_t e = std::min<uint64_t>(b.first_index + b.frames, end);
        if (a >= e) continue;
        const int64_t cap = static_cast<int64_t>(b.device_position + (a - b.first_index) * D);
        if (!out->empty()) {
            LockinPiece& p = out->back();
            if (p.first + p.frames == a && p.capture + static_cast<int64_t>(p.frames * D) == cap) {
                p.frames += e - a;
                continue;
            }
        }
        out->push_back({a, e - a, cap});
    }
}

// ---- the snapshot and the stream, every pass (gateway.py, _send_lockin) ------------------------------------------------

// Forwards new lock-in stream frames (binary kind 4, channel-major) at every pass and the snapshot (JSON type "lockin")
// at most ten times a second; also without a page, so that the lock-in history keeps filling.
// ---- Auto phase waiting in the engine (command 52; interfaces.md, Section 16.4) ---------------------------------------
//
// With too few settled outputs in hand the engine waits for the newest 10 time constants of them and applies Auto phase
// on its own. Meanwhile the gateway asks for its state every half second (iargs[0] 1), one demodulator at a time on a
// thread of its own, says the time left in the demodulator's reply line when the whole seconds change, and stores the
// new offset once it applies; each of these replies goes to the page that asked for Auto phase. A Set, Off or Restart
// of the demodulator, which cancel the wait in the engine, drop it here too and say their own reply.
struct ApWait {
    bool on;
    double next;  // the tick's time of the next question; below 0: at the first tick
    int page;     // the page connection that asked (reply.h)
    long said;    // the whole seconds last said
};
static ApWait g_ap[kLockinDemods] = {};
static bool g_ap_asking = false;

// The demodulators the zoom switched on (framework_plan.md, Section 99.20, the user's case F1): a `set` marked
// `by: "zoom"` that turns an off demodulator on makes it the zoom's, and any other message for it makes it the user's.
// lockin_zoom_release switches the zoom's off again, their settings kept as an Off keeps them, when the zoom leaves
// them. Not kept across a restart of the gateway.
static bool g_zoom_owned[kLockinDemods] = {};

static void say(const char* panel, const std::string& text);  // the page messages' part, below
static std::string reply_of(const CmdResult& r);
static std::string panel_text(const char* what, int j, const std::string& text);

static std::string ap_waiting_text(double left_s) {
    char buf[96];
    std::snprintf(buf, sizeof(buf), "Auto phase averaging the newest 10 time constants, %.0f s left",
                  std::ceil(std::max(0.0, left_s)));
    return buf;
}

static void ap_tick(double t) {
    if (g_ap_asking || G->engine == nullptr) return;
    for (int j = 0; j < kLockinDemods; ++j) {
        ApWait& w = g_ap[j];
        if (!w.on) continue;
        if (w.next < 0) w.next = t + 0.5;
        if (t < w.next) continue;
        w.next = t + 0.5;
        g_ap_asking = true;
        const int page = w.page;
        gw_spawn([j, page]() {
            const GwOrigin o(page);  // the answer goes to the page that asked
            LockinArgs q = {};
            q.iargs[0] = 1;
            q.niargs = 1;
            const CmdResult r = send(CMD_LOCKIN_AUTOPHASE, j, &q);
            g_ap_asking = false;
            ApWait& a = g_ap[j];
            if (!a.on) return;  // a Set, Off or Restart came while the question waited, and said its own reply
            const long state = cmd_ok(&r) ? std::lround(r.results[2]) : -1;
            if (state == LOCKIN_AP_WAITING) {
                const long s = std::lround(std::ceil(std::max(0.0, r.results[1])));
                if (s != a.said) {
                    a.said = s;
                    say("demod", panel_text("demodulator", j, ap_waiting_text(r.results[1])));
                }
                return;
            }
            a.on = false;
            if (state == LOCKIN_AP_APPLIED) {
                yyjson_mut_val* d = cfg_rec("demods", j);
                if (d != nullptr) jset_num(G->store.doc, d, "phase_deg", r.results[0] * (180.0 / kPi));
                say("demod", panel_text("demodulator", j, reply_of(r)));
            } else {
                say("demod", panel_text("demodulator", j, "Auto phase cancelled: " +
                                                              (cmd_ok(&r) ? std::string("the filter started again")
                                                                          : reply_of(r))));
            }
        });
        return;  // one question at a time
    }
}

void lockin_tick(double t) {
    ap_tick(t);
    if (G->results == nullptr || results_slot(G->results, "lockin") == nullptr) return;
    if (t >= g_t_lockin) {
        g_t_lockin = t + 0.1;
        Result r;
        if (results_read_slot(G->results, "lockin", g_n, &r)) {
            g_n = r.number;
            LockinSnapshot snap;
            if (lockin_decode_snapshot(&r, &snap)) {
                if (!snap.stream.empty() && snap.stream != g_stream_name) {
                    close_stream();
                    g_stream = stream_open(snap.stream.c_str());
                    if (g_stream != nullptr) g_stream_name = snap.stream;
                }
                // the calibration's factor per demodulator, null without one (Section 22.6)
                lockin_apply_calibration(&snap);
                g_snap = snap;
                g_have_snap = true;
                // newest-only: each snapshot holds every value as it is now, and a page shows the newest (a hidden
                // Lock-in page keeps only the newest), so a newer one takes the place of one still waiting
                // (interfaces.md, Section 8.11)
                if (view_wanted(V_LOCKIN)) send_view_newest(V_LOCKIN, KEY_LOCKIN, lockin_snapshot_json(&g_snap));
                // the impedance page's spot mode (interfaces.md, Section 13.1)
                if (g_snapshot_hook != nullptr) g_snapshot_hook(&g_snap);
            }
        }
    }
    uint64_t first = 0, frames = 0;
    if (!poll_stream(&first, &frames)) return;
    const uint32_t ch = g_stream->channels;
    const double rate = static_cast<double>(g_stream->rate);
    // The time of a frame is its capture index over the capture rate, the same time base whatever the output rate
    // (D = f_s / rate capture frames apart, a whole number: Section 16.1), so that a new rate keeps the page's plots
    // and the history; without the capture rate or the block records, the lock-in frame's index over the output rate,
    // which starts again with each stream (interfaces.md, Section 16.2).
    const double fs = G->stream != nullptr ? static_cast<double>(G->stream->rate) : 0.0;
    const double ratio = rate > 0.0 ? fs / rate : 0.0;
    const uint64_t D = ratio >= 1.0 && std::fabs(ratio - std::nearbyint(ratio)) < 1e-9 * ratio
                           ? static_cast<uint64_t>(std::nearbyint(ratio)) : 0;
    static std::vector<LockinPiece> pieces;
    capture_pieces(first, frames, D, &pieces);
    const bool by_capture = !pieces.empty();
    if (!by_capture) pieces.assign(1, {first, frames, static_cast<int64_t>(first)});
    for (const LockinPiece& p : pieces) {
        const float* data = g_reader_buf.data() + static_cast<size_t>((p.first - first) * ch);
        const uint64_t step = by_capture ? D : 1;
        const double per_s = by_capture ? fs : rate;
        // kept for /api/trace/lockin_stream.csv (the Files part)
        if (g_history_add != nullptr)
            g_history_add(static_cast<uint64_t>(p.capture), step, rate, by_capture ? fs : 0.0, data, p.frames, ch);
        if (!view_wanted(V_LOCKIN)) continue;
        std::string msg = bin_header(4, ch, static_cast<uint32_t>(p.frames), 0, static_cast<double>(p.capture) / per_s,
                                     1.0 / rate);
        std::vector<float> cm(static_cast<size_t>(p.frames * ch));
        for (uint64_t i = 0; i < p.frames; ++i)
            for (uint32_t k = 0; k < ch; ++k)
                cm[static_cast<size_t>(k * p.frames + i)] = data[static_cast<size_t>(i * ch + k)];
        bin_append_f32s(&msg, cm.data(), cm.size());
        // a time series: beyond the page's budget its oldest messages are dropped, and the page draws on across the
        // forward jump of x0 (interfaces.md, Sections 8 and 8.11)
        send_view_series(V_LOCKIN, SERIES_LOCKIN, std::move(msg), true);
    }
}

void lockin_results_closed() {
    close_stream();
    g_n = 0;
    for (ApWait& w : g_ap) w.on = false;  // the engine is gone, and its waits with it
}

// Nothing of the lock-in follows the input stream: its own stream is named in the snapshot, and the offset's record
// compares the streams' keys whenever the state is built.
void lockin_stream_attached() {}

// ---- the page's messages (gateway.py, _lockin_message) ------------------------------------------------------------------

// The last reply per panel, so that each panel shows only its own (usability review 2.2), and the last of all.
static void say(const char* panel, const std::string& text) {
    yyjson_mut_doc* d = G->store.doc;
    yyjson_mut_val* c = cfg();
    yyjson_mut_val* msgs = jget(c, "messages");
    if (msgs == nullptr || !yyjson_mut_is_obj(msgs)) {
        msgs = yyjson_mut_obj(d);
        jset_val(d, c, "messages", msgs);
    }
    jset_str(d, msgs, panel, text);
    jset_str(d, c, "message", text);
    // each tagged with the page whose request it answers (reply.h; interfaces.md, Section 8.3)
    gw_reply_tag(std::string("lockin.messages.") + panel, text);
    gw_reply_tag("lockin.message", text);
}

static std::string reply_of(const CmdResult& r) { return std::string(r.reply); }

static std::string refused(const CmdResult& r, bool was_on) {
    return "refused: " + reply_of(r) + (was_on ? "; the settings in force stay" : "");
}

// The stored settings with the page's, typed as stored ("on" is not the page's to set); applied only when accepted. A
// copy in a document of its own, so that it outlives the commands (the store may be compacted while a command waits).
static yyjson_mut_val* merged(yyjson_mut_doc* td, yyjson_mut_val* rec, yyjson_val* st) {
    yyjson_mut_val* out = rec != nullptr ? yyjson_mut_val_mut_copy(td, rec) : yyjson_mut_obj(td);
    if (st == nullptr || !yyjson_is_obj(st)) return out;
    size_t idx, max;
    yyjson_val *key, *val;
    yyjson_obj_foreach(st, idx, max, key, val) {
        const char* k = yyjson_get_str(key);
        if (std::strcmp(k, "on") == 0) continue;
        yyjson_mut_val* cur = yyjson_mut_obj_get(out, k);
        if (cur == nullptr) continue;
        yyjson_mut_val* nv;
        if (yyjson_mut_is_str(cur))
            nv = yyjson_val_mut_copy(td, val);
        else if (yyjson_mut_is_int(cur))
            nv = yyjson_mut_sint(td, as_int(vnum(val, static_cast<double>(yyjson_mut_get_sint(cur)))));
        else
            nv = yyjson_mut_real(td, vnum(val, yyjson_mut_get_num(cur)));
        yyjson_mut_obj_put(out, yyjson_mut_strcpy(td, k), nv);
    }
    return out;
}

// The store's record list[j] (the object "ctl" when list is null) replaced by a copy of v; the copy is returned.
static yyjson_mut_val* store_replace(const char* list, int j, yyjson_mut_val* v) {
    yyjson_mut_doc* d = G->store.doc;
    yyjson_mut_val* c = cfg();
    yyjson_mut_val* copy = yyjson_mut_val_mut_copy(d, v);
    if (list == nullptr) {
        jset_val(d, c, "ctl", copy);
    } else {
        yyjson_mut_val* a = jget(c, list);
        if (a == nullptr || !yyjson_mut_is_arr(a)) return copy;
        yyjson_mut_arr_replace(a, static_cast<size_t>(j), copy);
    }
    return copy;
}

// Settings given with an off action (off, pll_off, fast_off, ctl_off) are kept, merged as a Set merges them, for an
// item that is off, so that its next Set starts from them: a preset's load sets an off item's settings this way
// (framework_plan.md, Section 86.17; interfaces.md, Section 36.4). Nothing goes to the engine, which keeps no
// settings of an item that is off. list is "demods", "plls" or "fast", or null for the controller.
static void keep_off_settings(yyjson_mut_doc* td, const char* list, int j, yyjson_val* st) {
    if (st == nullptr || !yyjson_is_obj(st)) return;
    yyjson_mut_val* rec = list != nullptr ? cfg_rec(list, j) : jget(cfg(), "ctl");
    if (rec == nullptr || jbool(rec, "on", false)) return;  // still on: the off was refused, its settings stay
    yyjson_mut_val* nv = merged(td, rec, st);
    jset_bool(td, nv, "on", false);
    store_replace(list, j, nv);
}

// LOCKIN_SET's arguments from a demodulator's settings with the bank's rate and means: dict(nd, rate=..., means=...).
static LockinArgs demod_args(yyjson_mut_doc* td, yyjson_mut_val* rec, double rate, double means) {
    yyjson_mut_val* s = rec != nullptr ? yyjson_mut_val_mut_copy(td, rec) : yyjson_mut_obj(td);
    jset_num(td, s, "rate", rate);
    jset_num(td, s, "means", means);
    return lockin_demod_command(s);
}

static std::string panel_text(const char* what, int j, const std::string& text) {
    return std::string(what) + " " + std::to_string(j + 1) + ": " + text;
}

// Page message {type: "lockin", action, index, settings}: action set, off, autophase or reset for demodulator `index`,
// pll_set or pll_off for PLL `index` (commands 50 to 55), fast_set or fast_off for fast demodulator `index`, ctl_set or
// ctl_off for the controller (commands 56 to 59), stats with `window` (s) and `reset` for every demodulator's
// statistics (command 65), retune or fast_retune with `freq_hz` for a demodulator's or a fast demodulator's fixed
// oscillator, retuned live (command 76; interfaces.md, Section 16.8), phase or fast_phase with `phase_deg` for its
// phase offset, set live (command 78; Section 16.9).
void lockin_message(const Msg* m) {
    const std::string act = mstr(m, "action", "");
    const int64_t j64 = as_int(mnum(m, "index", 0));
    const int j = (j64 >= -1000000 && j64 <= 1000000) ? static_cast<int>(j64) : -1;
    yyjson_val* st = mget(m, "settings");
    // whom a demodulator is on for (Section 99.20): a message for it from elsewhere than the zoom makes it the user's
    const bool by_zoom = mstr_is(m, "by", "zoom");
    const bool for_demod = j >= 0 && j < kLockinDemods &&
                           (act == "set" || act == "off" || act == "autophase" || act == "reset" || act == "retune" ||
                            act == "phase");
    const bool was_on = for_demod && jbool(cfg_rec("demods", j), "on", false);
    if (for_demod && !by_zoom) g_zoom_owned[j] = false;
    if (mhas(m, "rate")) jset_num(G->store.doc, cfg(), "rate", std::fmax(1.0, mnum(m, "rate", jnum(cfg(), "rate", 100.0))));
    if (mhas(m, "means")) {
        const int64_t k = as_int(mnum(m, "means", static_cast<double>(jint(cfg(), "means", 2))));
        jset_int(G->store.doc, cfg(), "means", k == 1 ? 1 : 2);
    }
    // the length of the lock-in history kept for download (the Files part keeps it)
    if (mhas(m, "history_s") && g_history_seconds != nullptr) g_history_seconds(vnum(mget(m, "history_s"), NAN));
    // the page's Clear CSV, after its question (plan Section 54)
    if (mbool(m, "history_clear", false) && g_history_clear != nullptr) g_history_clear();
    // the page's Start saving / Stop saving (plan Section 56)
    if (mhas(m, "history_record") && g_history_record != nullptr) g_history_record(mbool(m, "history_record", false));
    yyjson_mut_doc* td = yyjson_mut_doc_new(nullptr);
    if (act == "stats") {  // the statistics window of all demodulators, and a new start of the statistics
        double window = mnum(m, "window", 0.0);
        window = window > 0 ? window : 0.0;
        const bool reset = mbool(m, "reset", false);
        LockinArgs a = lockin_stats_command(window, reset);
        CmdResult r = send(CMD_LOCKIN_STATS, 0, &a);
        // with no demodulator running ("no lock-in") the setting is kept for when one runs: taken, not refused
        const bool kept = cmd_ok(&r) || reply_of(r) == "no lock-in";
        if (kept) {
            if (window > 0) {
                jset_num(G->store.doc, cfg(), "stats_window", window);
                for (int i = 0; i < kLockinDemods; ++i) {
                    yyjson_mut_val* d = cfg_rec("demods", i);
                    if (d != nullptr) jset_num(G->store.doc, d, "window", window);
                }
            }
        }
        // a refusal marked "refused: " as the panels' are, so that the page tells it by that mark alone (interfaces.md,
        // Section 8.3; ui_audit.md, LCK-8)
        say("stats", "statistics: " + (kept ? reply_of(r) : "refused: " + reply_of(r)));
    } else if ((act == "set" || act == "off" || act == "autophase" || act == "reset") && j >= 0 && j < kLockinDemods) {
        if (act == "set") {
            yyjson_mut_val* nd = merged(td, cfg_rec("demods", j), st);
            // one window for all: the statistics setting, not the demodulator's
            jset_num(td, nd, "window", jnum(cfg(), "stats_window", 30.0));
            LockinArgs a = demod_args(td, nd, jnum(cfg(), "rate", 100.0), static_cast<double>(jint(cfg(), "means", 2)));
            CmdResult r = send(CMD_LOCKIN_SET, j, &a);
            if (cmd_ok(&r)) {
                g_ap[j].on = false;  // a Set cancels a wait for Auto phase
                yyjson_mut_val* d = store_replace("demods", j, nd);
                jset_bool(G->store.doc, d, "on", true);
                if (by_zoom && !was_on) g_zoom_owned[j] = true;  // switched on by the zoom: the zoom's
                jset_num(G->store.doc, d, "enbw", r.results[0]);
                jset_num(G->store.doc, d, "settle_s", r.results[1]);
                char buf[200];
                std::snprintf(buf, sizeof(buf), "ENBW %.4f Hz, settles in %.2f s, output rate %.1f Sa/s", r.results[0],
                              r.results[1], r.results[2]);
                say("demod", panel_text("demodulator", j, buf));
                if (jint(cfg(), "means", 2) != jint(cfg(), "means_applied", 2)) {
                    // a change of the means started every filter again and changed every demodulator's noise
                    // bandwidth and settling time: the others that are on are set again, as they were, for theirs
                    jset_int(G->store.doc, cfg(), "means_applied", jint(cfg(), "means", 2));
                    for (int i = 0; i < kLockinDemods; ++i) {
                        yyjson_mut_val* o = cfg_rec("demods", i);
                        if (i == j || o == nullptr || !jbool(o, "on", false)) continue;
                        LockinArgs a2 = demod_args(td, o, jnum(cfg(), "rate", 100.0), 0.0);
                        CmdResult r2 = send(CMD_LOCKIN_SET, i, &a2);
                        o = cfg_rec("demods", i);  // found again: the store may have changed while the command waited
                        if (cmd_ok(&r2) && o != nullptr) {
                            jset_num(G->store.doc, o, "enbw", r2.results[0]);
                            jset_num(G->store.doc, o, "settle_s", r2.results[1]);
                        }
                    }
                }
            } else {
                say("demod", panel_text("demodulator", j, refused(r, jbool(cfg_rec("demods", j), "on", false))));
            }
        } else {
            const uint32_t code = act == "off" ? CMD_LOCKIN_OFF : act == "autophase" ? CMD_LOCKIN_AUTOPHASE : CMD_LOCKIN_RESET;
            CmdResult r = send(code, j, nullptr);
            bool waiting = false;
            if (cmd_ok(&r)) {
                yyjson_mut_val* d = cfg_rec("demods", j);
                g_ap[j].on = false;  // Off and Restart cancel a wait; Auto phase asked again starts it afresh
                if (act == "off")
                    jset_bool(G->store.doc, d, "on", false);
                else if (act == "autophase" && std::lround(r.results[2]) == LOCKIN_AP_WAITING) {
                    // too few settled outputs yet: the engine waits for them, and the gateway follows it (ap_tick)
                    waiting = true;
                    g_ap[j] = {true, -1.0, gw_origin(), std::lround(std::ceil(std::max(0.0, r.results[1])))};
                    say("demod", panel_text("demodulator", j, ap_waiting_text(r.results[1])));
                } else if (act == "autophase")
                    jset_num(G->store.doc, d, "phase_deg", r.results[0] * (180.0 / kPi));  // math.degrees
            }
            if (!waiting) say("demod", panel_text("demodulator", j, gw_said(r)));
            if (act == "off") keep_off_settings(td, "demods", j, st);
        }
    } else if ((act == "pll_set" || act == "pll_off") && j >= 0 && j < kLockinPlls) {
        if (act == "pll_set") {
            yyjson_mut_val* np = merged(td, cfg_rec("plls", j), st);
            LockinArgs a = lockin_pll_command(np);
            CmdResult r = send(CMD_PLL_SET, j, &a);
            if (cmd_ok(&r)) jset_bool(G->store.doc, store_replace("plls", j, np), "on", true);
            say("pll", panel_text("PLL", j, cmd_ok(&r) ? reply_of(r) : refused(r, jbool(cfg_rec("plls", j), "on", false))));
        } else {
            CmdResult r = send(CMD_PLL_OFF, j, nullptr);
            if (cmd_ok(&r)) jset_bool(G->store.doc, cfg_rec("plls", j), "on", false);
            say("pll", panel_text("PLL", j, gw_said(r)));
            keep_off_settings(td, "plls", j, st);
        }
    } else if ((act == "fast_set" || act == "fast_off") && j >= 0 && j < kLockinFast) {  // feedback (Section 16.6)
        if (act == "fast_set") {
            yyjson_mut_val* nf = merged(td, cfg_rec("fast", j), st);
            LockinArgs a = lockin_fast_command(nf);
            CmdResult r = send(CMD_FAST_SET, j, &a);
            if (cmd_ok(&r)) {
                jset_bool(G->store.doc, store_replace("fast", j, nf), "on", true);
                char buf[160];
                std::snprintf(buf, sizeof(buf), "ENBW %.4f Hz, settles in %.2f s", r.results[0], r.results[1]);
                say("fast", panel_text("fast demodulator", j, buf));
            } else {
                say("fast", panel_text("fast demodulator", j, refused(r, jbool(cfg_rec("fast", j), "on", false))));
            }
        } else {
            CmdResult r = send(CMD_FAST_OFF, j, nullptr);
            if (cmd_ok(&r)) jset_bool(G->store.doc, cfg_rec("fast", j), "on", false);
            say("fast", panel_text("fast demodulator", j, gw_said(r)));
            keep_off_settings(td, "fast", j, st);
        }
    } else if ((act == "retune" && j >= 0 && j < kLockinDemods) || (act == "fast_retune" && j >= 0 && j < kLockinFast)) {
        // a fixed oscillator retuned live: the phase goes on and the filter keeps its state; the settings stored are
        // the frequency asked for, so that the state reports it and the page's field follows
        const bool fast = act == "fast_retune";
        const char* panel = fast ? "fast" : "demod";
        const char* what = fast ? "fast demodulator" : "demodulator";
        const double f = mnum(m, "freq_hz", NAN);
        if (!std::isfinite(f)) {
            say(panel, panel_text(what, j, "refused: no frequency given; the settings in force stay"));
        } else {
            LockinArgs a = {};
            a.args[0] = f;
            a.nargs = 1;
            a.iargs[0] = fast ? 1 : 0;
            a.niargs = 1;
            CmdResult r = send(CMD_LOCKIN_RETUNE, j, &a);
            if (cmd_ok(&r)) {
                yyjson_mut_val* d = cfg_rec(fast ? "fast" : "demods", j);
                if (d != nullptr) jset_num(G->store.doc, d, "freq_hz", f);
                char buf[160];
                std::snprintf(buf, sizeof(buf), "retuned to %.3f Hz%s", f,
                              r.results[1] > 0.5 ? ", the synchronous mean started again" : "");
                say(panel, panel_text(what, j, buf));
            } else {
                say(panel, panel_text(what, j, refused(r, true)));
            }
        }
    } else if ((act == "phase" && j >= 0 && j < kLockinDemods) || (act == "fast_phase" && j >= 0 && j < kLockinFast)) {
        // a phase offset set live (the phase knob; interfaces.md, Section 16.9): the filter's states turn with it and
        // nothing settles again; the settings stored are the phase asked for, taken to -180 to 180 degrees, so that the
        // state reports it and the page's field follows
        const bool fast = act == "fast_phase";
        const char* panel = fast ? "fast" : "demod";
        const char* what = fast ? "fast demodulator" : "demodulator";
        const double deg = mnum(m, "phase_deg", NAN);
        if (!std::isfinite(deg)) {
            say(panel, panel_text(what, j, "refused: no phase given; the settings in force stay"));
        } else {
            LockinArgs a = {};
            a.args[0] = deg * (kPi / 180.0);
            a.nargs = 1;
            a.iargs[0] = fast ? 1 : 0;
            a.niargs = 1;
            CmdResult r = send(CMD_LOCKIN_PHASE, j, &a);
            if (cmd_ok(&r)) {
                const double kept = std::remainder(deg, 360.0);
                yyjson_mut_val* d = cfg_rec(fast ? "fast" : "demods", j);
                if (d != nullptr) jset_num(G->store.doc, d, "phase_deg", kept);
                if (!fast) g_ap[j].on = false;  // a waiting Auto phase is cancelled: the offset is the user's now
                char buf[96];
                std::snprintf(buf, sizeof(buf), "phase offset set to %.3f°", kept);
                say(panel, panel_text(what, j, buf));
            } else {
                say(panel, panel_text(what, j, refused(r, true)));
            }
        }
    } else if (act == "ctl_set" || act == "ctl_off") {
        if (act == "ctl_set") {
            yyjson_mut_val* nc = merged(td, jget(cfg(), "ctl"), st);
            LockinArgs a = lockin_ctl_command(nc);
            CmdResult r = send(CMD_CTL_SET, 0, &a);
            if (cmd_ok(&r)) jset_bool(G->store.doc, store_replace(nullptr, 0, nc), "on", true);
            say("ctl", "controller: " + (cmd_ok(&r) ? reply_of(r) : refused(r, jbool(jget(cfg(), "ctl"), "on", false))));
        } else {
            CmdResult r = send(CMD_CTL_OFF, 0, nullptr);
            if (cmd_ok(&r)) jset_bool(G->store.doc, jget(cfg(), "ctl"), "on", false);
            say("ctl", "controller: " + gw_said(r));
            keep_off_settings(td, nullptr, 0, st);
        }
    }
    yyjson_mut_doc_free(td);
}

bool lockin_demod_on(int j) {
    yyjson_mut_val* d = j >= 0 && j < kLockinDemods ? cfg_rec("demods", j) : nullptr;
    return jbool(d, "on", false);
}

// The demodulators the zoom switched on and taps no more switched off, their settings kept as an Off keeps them
// (framework_plan.md, Section 99.20): every one of the zoom's but `keep` (-1 for all), as the zoom moves to another
// demodulator or goes off. One already off, or switched off meanwhile, is only forgotten.
void lockin_zoom_release(int keep) {
    for (int j = 0; j < kLockinDemods; ++j) {
        if (!g_zoom_owned[j] || j == keep) continue;
        g_zoom_owned[j] = false;
        if (!jbool(cfg_rec("demods", j), "on", false)) continue;
        if (G->engine != nullptr) {
            CmdResult r = send(CMD_LOCKIN_OFF, j, nullptr);
            if (!cmd_ok(&r)) {
                say("demod", panel_text("demodulator", j, gw_said(r)));
                continue;
            }
        }
        g_ap[j].on = false;  // as an Off cancels a wait for Auto phase
        yyjson_mut_val* d = cfg_rec("demods", j);  // found again: the store may have changed while the command waited
        if (d != nullptr) jset_bool(G->store.doc, d, "on", false);
        say("demod", panel_text("demodulator", j, "off: the zoom that switched it on has left it"));
    }
}

std::string lockin_last_message() { return jstr(cfg(), "message", ""); }

double lockin_stats_window() { return jnum(cfg(), "stats_window", 30.0); }

// ---- the part's functions (modules.h) -------------------------------------------------------------------------------------

void lockin_init() {
    store_default("lockin", "lockin");
    delta_init();
}

bool lockin_handle(const char* kind, const Msg* m) {
    if (std::strcmp(kind, "lockin") == 0) {
        lockin_message(m);
        return true;
    }
    if (std::strcmp(kind, "delta") == 0) return delta_handle(m);
    return false;
}

// The state's fields "lockin" (the settings, with the Files part's history fields) and "delta".
void lockin_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    yyjson_mut_val* lk = jcopy(d, cfg());
    files_lockin_history_state(d, lk);
    jset_val(d, m, "lockin", lk);
    delta_state(d, m);
}

void lockin_set_delta(double frames, const char* source) { delta_set(frames, source); }
