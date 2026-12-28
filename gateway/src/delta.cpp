// The offset Delta between the output and input indices (framework_plan.md, Sections 24.3 to 24.5; interfaces.md,
// Section 8): a port of frontend/gateway.py's _stream_keys, _delta_state, _set_delta, _delta_message and _delta_measure,
// with the constants DELTA_*. The estimation itself is in delta_est.cpp (scm_client/delta.py).
// (The Python gateway was retired by commit 834632f5, which removed frontend/gateway.py from the tree; the version
// ported is 834632f5^:frontend/gateway.py, whose DELTA_* constants stand at its lines 70-79.)
//
// The record (Python's self.delta) and the measurement's settings (self.delta_cfg) are one object of the store,
// "delta": their fields do not overlap, and the state's field "delta" is the two together with "stale" and "rate".
#include <algorithm>
#include <chrono>
#include <cstdarg>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <string>

#include "delta_est.h"
#include "gen_commands.h"  // SRK_WHITE_NOISE, the source kind of code 40
#include "gw.h"
#include "lockin.h"
#include "modules.h"

// The source numbers (gateway.py, SOURCE_SLOTS and INPUT_ROWS): the last two play the inputs' rows of the Generator page
// (interfaces.md, Section 25.5), and neither Add nor the offset measurement takes them.
static const int kSourceSlots = 8;
static const int kInputRows = 2;
static const int kInputSlot0 = kSourceSlots - kInputRows;

// The offset's measurement (framework_plan.md, Table 44: the cases chosen for the first version)
// The search window: +-0.25 s round the coarse offset, widened to +-1 s when the peak lies at its edge, the case of
// Table 44 taken from the loopback probe (engine/diagnostics/loopback_probe.cpp, line 421: window = fs / 4) and
// confirmed in Section 24.5 ("starts at +-0.25 s and widens to +-1 s if needed"): design choices. The fine offset
// lay -0.7 to 10.2 ms beyond the coarse one through the room, and 26.0 to 98.6 ms in Table 27's runs, well inside
// 0.25 s (Section 24.5).
static const double kDeltaWindowsS[2] = {0.25, 1.0};  // search round the coarse offset, widened when the peak lies at the edge
// Lags within this of the peak belong to it: through the room the same sound arrives again 0.5 to 1 ms later (a
// loudspeaker's ringing, a reflection a few tens of centimetres longer), which a narrower guard would count as a
// competing peak; a cable gives one clean peak either way.
// (Measured, framework_plan.md, Section 24.5: the second arrivals came 0.54 or 0.98 ms after the main peak; with a
// guard of 0.5 ms the ratio to the next peak was only 2.5 to 3.3, and with 2 ms it was 7.0. The 2 ms is the guard
// that gave 7.0, and it covers both late arrivals.)
static const double kDeltaGuardS = 0.002;
// The peak over the next peak, at least. Lowered from 3 to 2 for a noisy room: through the room correct measurements
// (each 5 to 9 ms beyond the time stamps, repeatable within 0.1 frame in one session) had ratios 2.07, 2.15, 2.21 and
// 3.62, and the one wrong measurement (668 ms before the time stamps) 1.01. A loopback cable gives ratios far above
// either.
static const double kDeltaAcceptRatio = 2.0;
// A repeat within the widened window must not lock onto the previous burst.
// (The noise's seed goes up by one with every burst (burst_seed++ below), so that two bursts are different noises
// and the correlation of one with the other is no larger than with any noise; Section 24.5, item 2. The starting
// value 4321, the retired Python gateway's DELTA_SEED, is randomly picked.)
static uint32_t burst_seed = 4321;

static yyjson_mut_val* rec() { return store_obj(&G->store, "delta"); }

// The measurement's reply, tagged with the page that asked for it (reply.h; a measurement keeps its page as a task the
// request spawned).
static void set_message(const std::string& text) {
    jset_str(G->store.doc, rec(), "message", text);
    gw_reply_tag("delta.message", text);
}

void delta_init() {
    yyjson_mut_doc* d = G->store.doc;
    yyjson_mut_val* r = rec();
    jset_num(d, r, "frames", 0.0);
    jset_str(d, r, "source", "none");
    jset_null(d, r, "in_key");
    jset_null(d, r, "out_key");
    jset_null(d, r, "set_at");
    jset_null(d, r, "quality");
    jset_null(d, r, "ratio");
    jset_null(d, r, "coarse");
    jset_str(d, r, "message", "");
    gw_reply_tag("delta.message", "");
    jset_bool(d, r, "measuring", false);
    jset_null(d, r, "queue_ms");
    jset_null(d, r, "outside_ms");
    jset_null(d, r, "loop_ms");
    jset_null(d, r, "crossover_hz");
    // the measurement's settings: level (dB re full scale), burst length (s), outputs (mask, 0 all), input (channel)
    // (-20 dBFS and 0.5 s are design choices among Table 44's cases, a level of -30 or -20 dBFS and a length of 0.25,
    // 0.5 or 1 s.)
    jset_num(d, r, "level_db", -20.0);
    jset_num(d, r, "seconds", 0.5);
    jset_int(d, r, "outputs", 0);
    jset_int(d, r, "input", 0);
}

// (input key, output key): each the stream's mapping name, generation and session, or null. Delta belongs to one pair
// of sessions; a reopen of either stream changes its key.
static yyjson_mut_val* stream_key(yyjson_mut_doc* d, int slot) {
    const StreamStatus* s = slot >= 0 ? gw_slot(slot) : nullptr;
    if (s == nullptr) return yyjson_mut_null(d);
    yyjson_mut_val* a = yyjson_mut_arr(d);
    yyjson_mut_arr_append(a, yyjson_mut_strcpy(d, field_text(s->stream_mapping, sizeof(s->stream_mapping)).c_str()));
    yyjson_mut_arr_append(a, yyjson_mut_sint(d, static_cast<int64_t>(s->generation)));
    yyjson_mut_arr_append(a, yyjson_mut_sint(d, static_cast<int64_t>(s->session)));
    return a;
}

static bool key_equal(yyjson_mut_val* stored, yyjson_mut_val* now) {
    const bool sn = stored == nullptr || yyjson_mut_is_null(stored);
    const bool nn = now == nullptr || yyjson_mut_is_null(now);
    if (sn || nn) return sn && nn;
    return yyjson_mut_equals(stored, now);
}

void delta_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    yyjson_mut_val* r = rec();
    yyjson_mut_val* o = jcopy(d, r);
    yyjson_mut_val* k_in = stream_key(d, gw_input_slot());
    yyjson_mut_val* k_out = stream_key(d, gw_output_slot());
    const bool stale = jstr(r, "source", "none") != "none" &&
                       (!key_equal(jget(r, "in_key"), k_in) || !key_equal(jget(r, "out_key"), k_out));
    jset_bool(d, o, "stale", stale);
    jset_num(d, o, "rate", G->stream != nullptr ? static_cast<double>(G->stream->rate) : 0.0);
    jset_val(d, m, "delta", o);
}

double delta_frames() { return jnum(rec(), "frames", 0.0); }

bool delta_measured() {
    if (jstr(rec(), "source", "none") == "none") return false;
    auto* d = yyjson_mut_doc_new(nullptr);
    if (!d) return false;
    const bool fresh = key_equal(jget(rec(), "in_key"), stream_key(d, gw_input_slot())) &&
                       key_equal(jget(rec(), "out_key"), stream_key(d, gw_output_slot()));
    yyjson_mut_doc_free(d);
    return fresh;
}

// What a measurement adds to the record (Python's **extra of _set_delta, and the info dict of _delta_measure).
struct DeltaInfo {
    uint32_t in_generation, in_session, out_generation, out_session;
    bool have;  // quality, ratio, coarse, next_ms
    double quality, ratio, coarse, next_ms;
    bool have_loop;  // queue_ms, outside_ms, loop_ms, crossover_hz (Eqs. 41 and 42)
    double queue_ms, outside_ms, loop_ms, crossover_hz;
};

static void put_info(const DeltaInfo* info) {
    if (info == nullptr) return;
    yyjson_mut_doc* d = G->store.doc;
    yyjson_mut_val* r = rec();
    if (info->have) {
        jset_num_or_null(d, r, "quality", info->quality);
        jset_num(d, r, "ratio", info->ratio);  // infinity is written as null
        jset_num(d, r, "coarse", info->coarse);
        jset_num(d, r, "next_ms", info->next_ms);
    }
    if (info->have_loop) {
        jset_num(d, r, "queue_ms", info->queue_ms);
        jset_num(d, r, "outside_ms", info->outside_ms);
        jset_num(d, r, "loop_ms", info->loop_ms);
        jset_num(d, r, "crossover_hz", info->crossover_hz);
    }
}

static double wall_seconds() {
    using namespace std::chrono;
    return duration<double>(system_clock::now().time_since_epoch()).count();
}

// Sets Delta in the engine (code 35, for the generator trigger and the lock-in) and in the record.
static bool set_delta(double frames, const char* source, const DeltaInfo* info) {
    CmdResult r = info ? gw_cmd(CMD_DELTA_SET, 0, {frames}, {info->in_generation, info->in_session,
                                                            info->out_generation, info->out_session})
                       : gw_cmd(CMD_DELTA_SET, 0, {frames});
    if (!cmd_ok(&r)) {
        set_message(std::string("the engine refused the offset: ") + r.reply);
        return false;
    }
    main_set_delta_value(frames);  // the scope's copy (Section 8)
    yyjson_mut_doc* d = G->store.doc;
    yyjson_mut_val* o = rec();
    jset_num(d, o, "frames", frames);
    jset_str(d, o, "source", source);
    jset_val(d, o, "in_key", stream_key(d, gw_input_slot()));
    jset_val(d, o, "out_key", stream_key(d, gw_output_slot()));
    jset_num(d, o, "set_at", wall_seconds());
    jset_null(d, o, "quality");
    jset_null(d, o, "ratio");
    jset_null(d, o, "coarse");
    jset_null(d, o, "queue_ms");
    jset_null(d, o, "outside_ms");
    jset_null(d, o, "loop_ms");
    jset_null(d, o, "crossover_hz");
    put_info(info);
    G->state_dirty = true;
    return true;
}

bool delta_set(double frames, const char* source) { return set_delta(frames, source, nullptr); }

static std::string fmt(const char* f, ...) {
    char buf[512];
    va_list ap;
    va_start(ap, f);
    std::vsnprintf(buf, sizeof(buf), f, ap);
    va_end(ap);
    return buf;
}

static void delta_measure();

// Page message {type: "delta", action: "measure" | "set", ...}: measure from a noise burst with the settings level_db,
// seconds, outputs (mask, 0 all) and input (channel), or set `frames` by hand.
// The level is held between -60 and -6 dBFS and the burst between 0.1 and 2 s (interfaces.md, Section 8, the message
// delta): design choices.
bool delta_handle(const Msg* m) {
    yyjson_mut_doc* d = G->store.doc;
    yyjson_mut_val* c = rec();
    if (mhas(m, "level_db")) jset_num(d, c, "level_db", std::fmin(-6.0, std::fmax(-60.0, mnum(m, "level_db", jnum(c, "level_db", -20.0)))));
    if (mhas(m, "seconds")) jset_num(d, c, "seconds", std::fmin(2.0, std::fmax(0.1, mnum(m, "seconds", jnum(c, "seconds", 0.5)))));
    if (mhas(m, "outputs")) jset_int(d, c, "outputs", static_cast<int64_t>(mnum(m, "outputs", static_cast<double>(jint(c, "outputs", 0)))));
    if (mhas(m, "input")) {
        const int64_t in = static_cast<int64_t>(mnum(m, "input", static_cast<double>(jint(c, "input", 0))));
        jset_int(d, c, "input", in > 0 ? in : 0);
    }
    if (mstr_is(m, "action", "set")) {
        if (!G->engine) {
            set_message("no engine");
            return true;
        }
        const double f = mnum(m, "frames", NAN);
        if (!std::isfinite(f)) {
            set_message("the offset must be a number of frames");
            return true;
        }
        if (set_delta(f, "hand", nullptr)) set_message(fmt("offset set by hand: %.3f frames", f));
    } else if (mstr_is(m, "action", "measure") && !jbool(c, "measuring", false)) {
        jset_bool(d, c, "measuring", true);
        set_message("measuring: a noise burst plays");
        G->state_dirty = true;
        gw_spawn(delta_measure);
    }
    return true;
}

static uint64_t write_count(StreamMap* s) { return s->v.ring.counts->write_count.load(std::memory_order_acquire); }

// The steps of the measurement; the caller closes the streams and ends the measurement whatever happens.
static void measure_steps(StreamMap** in_p, StreamMap** out_p) {
    if (!G->engine || !G->have_state) {
        set_message("no engine");
        return;
    }
    const int i = gw_input_slot(), o = gw_output_slot();
    if (i < 0 || o < 0) {
        set_message("the offset needs an input and an output stream");
        return;
    }
    // No pointers into G->state or the store may be kept over gw_sleep or gw_cmd.
    const auto engine = G->engine;
    const StreamStatus input = *gw_slot(i), output = *gw_slot(o);
    const double seconds = jnum(rec(), "seconds", 0.5);
    const int64_t channel = jint(rec(), "input", 0);
    const double previous = jnum(rec(), "set_at", 0);
    const auto current = [&]() {
        const auto* si = gw_input_slot() == i ? gw_slot(i) : nullptr;
        const auto* so = gw_output_slot() == o ? gw_slot(o) : nullptr;
        if (G->engine == engine && si && so &&
            si->generation == input.generation && si->session == input.session &&
            so->generation == output.generation && so->session == output.session &&
            previous == jnum(rec(), "set_at", 0)) return true;
        set_message("streams or offset changed during measurement; measure again");
        return false;
    };
    const std::string in_name = field_text(gw_slot(i)->stream_mapping, sizeof(gw_slot(i)->stream_mapping));
    const std::string out_name = field_text(gw_slot(o)->stream_mapping, sizeof(gw_slot(o)->stream_mapping));
    StreamMap* in_s = *in_p = stream_open(in_name.c_str());
    if (in_s == nullptr) {
        set_message("measurement failed: the input stream " + in_name + " could not be opened");
        return;
    }
    StreamMap* out_s = *out_p = stream_open(out_name.c_str());
    if (out_s == nullptr) {
        set_message("measurement failed: the output stream " + out_name + " could not be opened");
        return;
    }
    const uint32_t rate_u = in_s->rate;
    const double rate = static_cast<double>(rate_u);
    if (out_s->rate != rate_u) {
        set_message(fmt("the output runs at %u Hz and the input at %u Hz", out_s->rate, rate_u));
        return;
    }
    if (channel >= static_cast<int64_t>(in_s->channels)) {
        set_message(fmt("the input has %u channels", in_s->channels));
        return;
    }
    // Every output as a mask: 2^channels - 1, or all bits set (-1) from 63 channels on, where the shift would leave
    // the signed 64-bit range.
    const int64_t all = out_s->channels >= 63 ? -1 : (static_cast<int64_t>(1) << out_s->channels) - 1;
    const int64_t mask = jint(rec(), "outputs", 0) & all;
    if (!mask && jint(rec(), "outputs", 0) != 0) {
        set_message("none of the selected outputs is available");
        return;
    }
    uint32_t out_ch = 0;
    if (mask) {
        while (!((mask >> out_ch) & 1)) ++out_ch;
    }
    int k = -1;
    for (int s = kInputSlot0 - 1; s >= 0; --s) {  // not the inputs' slots
        if (!gen_slot_plays(("source" + std::to_string(s)).c_str())) {
            k = s;
            break;
        }
    }
    if (k < 0) {
        set_message("every source number is in use; stop one to measure the offset");
        return;
    }
    // The noise's rms: a level L in dB re a full-scale sine, whose rms is 1/sqrt(2), is sigma = 10^(L/20) / sqrt(2)
    // (interfaces.md, Section 8, the generator's level_db for the noises).
    const double amp = std::pow(10.0, jnum(rec(), "level_db", -20.0) / 20.0) / std::sqrt(2.0);  // rms re a full-scale sine
    // The burst's ramps in and out, 5 ms, a design choice (the retired Python gateway's value).
    const double ramp = 0.005;
    // the measurement's outputs, 0 being every output in its own setting; the engine reads a mask of 0 as no output
    // (interfaces.md, Section 5), so every output is sent as the full mask
    // Code 40's arguments (interfaces.md, Section 12): args = frequency, amplitude (here the rms), duty, f2, length,
    // ramp (s), repeat period and phase, of which a white noise uses the rms and the ramp (the 0.5 in the duty's
    // place is the retired Python gateway's); iargs = kind, output mask, seed, number of tones. results[0] is the
    // output index where the source starts, results[3] the output's generation, which code 41 checks before it stops
    // the source.
    CmdResult r = gw_cmd(CMD_SOURCE_SET, static_cast<uint32_t>(k), {0.0, amp, 0.5, 0.0, 0.0, ramp, 0.0, 0.0},
                         {static_cast<int64_t>(SRK_WHITE_NOISE), mask ? mask : all, burst_seed++, 0});
    if (!cmd_ok(&r)) {
        set_message(std::string("the burst could not start: ") + r.reply);
        return;
    }
    // The burst at full level starts one ramp after the source's first frame.
    const int64_t ramp_frames = static_cast<int64_t>(ramp * rate);
    const int64_t start = static_cast<int64_t>(r.results[0]) + ramp_frames;
    gw_sleep(seconds);
    // A reopened output has a new generator. Leave any sources started there alone.
    if (G->engine == engine)
        gw_cmd(CMD_SOURCE_OFF, static_cast<uint32_t>(k), {}, {static_cast<int64_t>(r.results[3])});
    if (!current()) return;
    // The frames at full level: the burst less its two ramps, at least 50 ms (a design choice, the retired Python
    // gateway's floor).
    const int64_t frames = std::max<int64_t>(static_cast<int64_t>(seconds * rate) - 2 * ramp_frames,
                                             static_cast<int64_t>(0.05 * rate));
    double coarse = 0.0;
    if (!delta_coarse_offset(out_s, in_s, rate, &coarse)) {
        set_message("no time stamps in the rings yet");
        return;
    }
    // The guard in frames, at least 4 (a design choice, which matters only at rates below 2 kHz where 2 ms is
    // fewer frames).
    const int64_t guard = std::max<int64_t>(4, static_cast<int64_t>(kDeltaGuardS * rate));
    XcorrResult res = {};
    bool have = false;
    for (double window_s : kDeltaWindowsS) {
        const int64_t window = static_cast<int64_t>(window_s * rate);
        // The input frames the search needs: the end of the burst's middle half moved by the coarse offset, plus the
        // window. The wait for them polls every 50 ms and gives up after 5 s: design choices (the retired Python
        // gateway's values).
        const int64_t need = start + frames / 4 + frames / 2 + static_cast<int64_t>(std::nearbyint(coarse)) + window + 1;
        const double t0 = mono_seconds();
        while (static_cast<int64_t>(write_count(in_s)) < need && mono_seconds() - t0 < 5.0) {
            gw_sleep(0.05);
            if (!current()) return;
        }
        have = delta_fine_offset(out_s, in_s, out_ch, static_cast<uint32_t>(channel), start, frames,
                                 coarse, window, guard, &res);
        // widen when the peak is at the edge or not clear: a peak far outside the window leaves only noise inside it,
        // whose largest value need not lie at the edge
        if (have && !res.at_edge && res.ratio >= kDeltaAcceptRatio) break;
    }
    if (!have) {
        set_message("the burst's frames were not found in both rings");
        return;
    }
    if (!(res.quality > 0)) {
        set_message("no correlated signal on the selected channels; offset unchanged");
        return;
    }
    if (res.at_edge) {
        set_message("the peak lies more than 1 s from the coarse offset; is the output connected?");
        return;
    }
    DeltaInfo info = {};
    info.in_generation = input.generation;
    info.in_session = input.session;
    info.out_generation = output.generation;
    info.out_session = output.session;
    info.have = true;
    info.quality = res.quality;
    info.ratio = res.ratio;
    info.coarse = coarse;
    info.next_ms = 1e3 * static_cast<double>(res.next_from_peak) / rate;
    if (res.ratio < kDeltaAcceptRatio) {
        set_message(fmt("not accepted: the peak is %.2f times the next, below %g, at %.3f frames, %.1f ms beyond the "
                        "time stamps; the next peak lies %+.2f ms from it; offset unchanged",
                        res.ratio, kDeltaAcceptRatio, res.delta, (res.delta - coarse) / rate * 1e3, info.next_ms));
        return;
    }
    // T_x of Eq. 41, the latency outside the time stamps, is the fine offset less the coarse one, in seconds.
    double t_q = 0.0;
    if (delta_output_queue(out_s, rate, &t_q)) {  // the loop delay of Eq. (41) and the crossover of Eq. (42) (Section 24.1)
        double loop = 0.0, fc = 0.0;
        delta_loop_estimate(t_q, (res.delta - coarse) / rate, &loop, &fc);
        info.have_loop = true;
        info.queue_ms = 1e3 * t_q;
        info.outside_ms = 1e3 * (res.delta - coarse) / rate;
        info.loop_ms = 1e3 * loop;
        info.crossover_hz = fc;
    }
    if (set_delta(res.delta, "measured", &info))
        set_message(fmt("measured %.3f frames (%.3f ms); %.1f ms beyond the time stamps", res.delta,
                        1e3 * res.delta / rate, (res.delta - coarse) / rate * 1e3));
}

// The loopback probe's method (delta_est.h): a white-noise burst on the chosen outputs from a free source number, its
// output frames correlated with the input frames round the coarse offset from the time stamps.
static void delta_measure() {
    StreamMap* in_s = nullptr;
    StreamMap* out_s = nullptr;
    measure_steps(&in_s, &out_s);
    if (in_s != nullptr) stream_close(in_s);
    if (out_s != nullptr) stream_close(out_s);
    jset_bool(G->store.doc, rec(), "measuring", false);
    G->state_dirty = true;
}
