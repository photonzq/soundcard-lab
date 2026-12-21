// The modulation of the Generator page's rows (genmod.h; framework_plan.md, Sections 100.11 and 105; interfaces.md,
// Section 42). Per row the gateway keeps the setting the page sent, the output (mapping, generation, rate) and the
// carrier frequency it was sent for, whether it was sent as off for a sweep, and the band rule's warning; and the last
// reply per row. The engine starts every row unmodulated with each new output stream (code 88's rows are emptied with
// it), so a setting is sent again whenever the output, the row's carrier or the sweep's hold changes.
#include "genmod.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <limits>

#include "command_ring.h"
#include "engine_link.h"
#include "fft.h"
#include "generator.h"
#include "genfilter_design.h"
#include "gw.h"
#include "modules.h"
#include "reply.h"

static const double kPi = 3.14159265358979323846;
// The band rule's floor (the user's choice, framework_plan.md Table 235): lines below 1e-7 of the carrier, -140 dBc,
// are let fold.
static const double kFloor = 1e-7;
static const int kRows = 12;  // tone0 .. tone3, source0 .. source7: the engine's rows 0 to 11

struct GmKey {
    bool valid;
    std::string mapping;
    uint32_t generation, rate;
};

static bool same_key(const GmKey& a, const GmKey& b) {
    if (a.valid != b.valid) return false;
    return !a.valid || (a.mapping == b.mapping && a.generation == b.generation && a.rate == b.rate);
}

struct GmEntry {
    std::string slot;
    GmSetting set;
    GmKey key;            // the output it was last sent for (none: not in the engine)
    GmKey tried;          // the output for which the engine refused it
    double fc_sent;       // the carrier frequency its bands were computed for
    std::string kind_sent;  // and the row's kind then
    bool held_sent;       // sent as off while a sweep borrows the row
    std::string warning;  // the band rule's, or why a part does nothing
    double top_hz;        // the highest line above the floor (NaN: not checked)
};

static std::vector<GmEntry> g_rows;
static std::vector<std::pair<std::string, GwReply>> g_messages;
static bool g_busy = false, g_sending = false;
static int g_tasks = 0;

// ---- the rows -------------------------------------------------------------------------------------------------------

static int row_index(const std::string& slot) {
    const int f = gfd_slot_index(slot);
    return f >= 0 && f < kRows ? f : -1;
}

static GmEntry* find_row(const std::string& slot) {
    for (GmEntry& e : g_rows)
        if (e.slot == slot) return &e;
    return nullptr;
}

static GmKey output_key() {
    GmKey k{false, "", 0, 0};
    const int o = gw_output_slot();
    if (o < 0) return k;
    const StreamStatus& s = G->state.streams[o];
    if (s.sample_rate <= 0) return k;
    k.valid = true;
    k.mapping = field_text(s.stream_mapping, sizeof(s.stream_mapping));
    k.generation = s.generation;
    k.rate = s.sample_rate;
    return k;
}

static double output_rate() {
    const GmKey k = output_key();
    return k.valid ? static_cast<double>(k.rate) : 48000.0;
}

// The row's carrier frequency (0: none) and its kind ("tone" or a source's kind, "" for none).
static double row_carrier(const std::string& slot, std::string* kind) {
    const int f = row_index(slot);
    *kind = "";
    if (f < 0) return 0.0;
    if (f < 4) {
        const GenTone* t = gen_tone_data(f);
        *kind = "tone";
        return t != nullptr && std::isfinite(t->freq_hz) ? t->freq_hz : 0.0;
    }
    const GenSource* s = gen_source_data(f - 4);
    if (s == nullptr) return 0.0;
    *kind = s->kind;
    if (s->kind == "wave" || (s->kind == "table" && s->sub == 0)) return std::isfinite(s->freq) ? s->freq : 0.0;
    return 0.0;
}

static bool carrier_kind(const std::string& kind, int64_t sub) {
    return kind == "tone" || kind == "wave" || (kind == "table" && sub == 0);
}

// A carrier the engine plays from its harmonics under amplitude modulation, leaving room for the sidebands: a wave, or a
// table played as one cycle (gen_mod.h; plan Section 129).
static bool harmonic_kind(const std::string& kind, int64_t sub) {
    return kind == "wave" || (kind == "table" && sub == 0);
}

static bool harmonic_row(const std::string& slot) {
    const int f = row_index(slot);
    if (f < 4) return false;
    const GenSource* s = gen_source_data(f - 4);
    return s != nullptr && harmonic_kind(s->kind, s->sub);
}

static std::string say(const std::string& slot, const std::string& text) {
    bool found = false;
    for (auto& e : g_messages)
        if (e.first == slot) {
            e.second = text;
            found = true;
        }
    if (!found) {
        g_messages.push_back({slot, GwReply()});
        g_messages.back().second = text;
    }
    G->state_dirty = true;
    gw_log("generator modulation %s: %s", slot.c_str(), text.c_str());
    return text;
}

// ---- pure functions -------------------------------------------------------------------------------------------------

static bool part_on(const GmPart& p) { return !p.type.empty() && p.type != "off"; }

static std::string text_of(yyjson_val* o, const char* key, const char* def) {
    yyjson_val* v = o != nullptr ? yyjson_obj_get(o, key) : nullptr;
    return v != nullptr && yyjson_is_str(v) ? std::string(yyjson_get_str(v), yyjson_get_len(v)) : def;
}

static double num_of(yyjson_val* o, const char* key, double def) {
    yyjson_val* v = o != nullptr ? yyjson_obj_get(o, key) : nullptr;
    return v != nullptr && yyjson_is_num(v) ? yyjson_get_num(v) : def;
}

bool gm_read_part(yyjson_val* v, bool angle, GmPart* out, std::string* why) {
    GmPart p;
    p.type = "off";
    p.source = "own";
    p.shape = "sine";
    p.depth = p.freq = p.phase_deg = 0.0;
    p.input = 1;
    p.ring = "filtered";
    p.band_hz = 0.0;
    if (v == nullptr || yyjson_is_null(v)) {
        *out = p;
        return true;
    }
    if (!yyjson_is_obj(v)) {
        *why = angle ? "the angle part is not an object" : "the AM part is not an object";
        return false;
    }
    p.type = text_of(v, "type", "off");
    p.source = text_of(v, "source", "own");
    p.shape = text_of(v, "shape", "sine");
    p.depth = num_of(v, "depth", 0.0);
    p.freq = num_of(v, "freq", 0.0);
    p.phase_deg = num_of(v, "phase_deg", 0.0);
    p.row = text_of(v, "row", "");
    p.input = static_cast<int64_t>(num_of(v, "input", 1.0));
    p.ring = text_of(v, "ring", "filtered");
    p.band_hz = num_of(v, "band_hz", 0.0);
    static const char* const am_types[] = {"off", "am", "dsb"};
    static const char* const angle_types[] = {"off", "pm", "fm"};
    const char* const* types = angle ? angle_types : am_types;
    if (p.type != types[0] && p.type != types[1] && p.type != types[2]) {
        *why = std::string(angle ? "the angle part's type" : "the AM part's type") + " is not " + types[0] + ", " +
               types[1] + " or " + types[2];
        return false;
    }
    if (p.source != "own" && p.source != "row" && p.source != "input") {
        *why = "the modulating signal is not own, row or input";
        return false;
    }
    if (p.shape != "sine" && p.shape != "triangle" && p.shape != "square" && p.shape != "sawtooth") {
        *why = "the shape is not sine, triangle, square or sawtooth";
        return false;
    }
    if (p.ring != "filtered" && p.ring != "raw") {
        *why = "the input's ring is not filtered or raw";
        return false;
    }
    *out = p;
    return true;
}

static std::string fmt(double v) {
    char b[32];
    std::snprintf(b, sizeof(b), "%.6g", v);
    return b;
}

static std::string check_part(const std::string& slot, const GmPart& p, bool angle, double fs) {
    if (!part_on(p)) return "";
    const std::string what = angle ? (p.type == "pm" ? "PM" : "FM") : "AM";
    if (!(std::isfinite(p.depth) && p.depth >= 0.0)) return what + ": the depth is not a number 0 or more";
    if (!angle && p.depth > 1000.0) return "AM: the depth is above 1000 (100 000 %)";
    if (angle && p.type == "pm" && p.depth > 1e6) return "PM: the deviation is above 1e6 rad";
    if (angle && p.type == "fm" && p.depth > 0.5 * fs) return "FM: the deviation is above half the rate, " + fmt(0.5 * fs) + " Hz";
    if (p.source == "own") {
        if (!(p.freq > 0.0 && p.freq < 0.5 * fs))
            return what + ": the modulating frequency must lie above 0 and below " + fmt(0.5 * fs) + " Hz";
        if (!std::isfinite(p.phase_deg)) return what + ": the phase is not a number";
    } else if (!angle && !(std::isfinite(p.band_hz) && p.band_hz >= 0.0)) {
        return "AM: the modulating signal's band is not a number 0 or more";
    } else if (p.source == "row") {
        const int r = row_index(p.row);
        if (r < 0) return what + ": no row " + p.row + " to modulate with";
        if (p.row == slot) return what + ": a row cannot modulate itself";
    } else {
        if (p.input < 1 || p.input > 64) return what + ": the input channel must lie from 1 to 64";
        const int i = gw_input_slot();
        if (i >= 0 && G->state.streams[i].channels > 0 && p.input > static_cast<int64_t>(G->state.streams[i].channels))
            return what + ": the input stream has " + std::to_string(G->state.streams[i].channels) + " channels";
    }
    return "";
}

std::string gm_check(const std::string& slot, const GmSetting& s, double fs, double fc, const std::string& kind) {
    if (row_index(slot) < 0) return "no row " + slot + " to modulate (the FRA's excitation is never modulated)";
    (void)fc;
    if (kind == "dc" && (part_on(s.am) || part_on(s.angle))) return "a DC row is not modulated";
    if (part_on(s.angle) && !(kind == "tone" || kind == "wave" || kind == "table" || kind.empty()))
        return "PM and FM need a carrier: a tone, a wave or a table played as one cycle";
    std::string why = check_part(slot, s.am, false, fs);
    if (why.empty()) why = check_part(slot, s.angle, true, fs);
    return why;
}

bool gm_loop(const std::vector<std::pair<std::string, GmSetting>>& rows) {
    // a walk from each row along the rows its parts take: meeting a row on the walk again closes a loop
    auto takes = [&](const std::string& slot, std::vector<std::string>* out) {
        out->clear();
        for (const auto& r : rows) {
            if (r.first != slot) continue;
            for (const GmPart* p : {&r.second.am, &r.second.angle})
                if (part_on(*p) && p->source == "row") out->push_back(p->row);
        }
    };
    for (const auto& start : rows) {
        std::vector<std::string> path{start.first}, next;
        std::vector<std::vector<std::string>> todo;
        takes(start.first, &next);
        todo.push_back(next);
        while (!todo.empty()) {
            if (todo.back().empty()) {
                todo.pop_back();
                path.pop_back();
                continue;
            }
            const std::string q = todo.back().back();
            todo.back().pop_back();
            if (std::find(path.begin(), path.end(), q) != path.end()) return true;
            path.push_back(q);
            takes(q, &next);
            todo.push_back(next);
        }
    }
    return false;
}

static int64_t shape_code(const std::string& s) {
    return s == "triangle" ? 1 : s == "square" ? 2 : s == "sawtooth" ? 3 : 0;
}

static int64_t pack(const GmPart& p, bool angle) {
    if (!part_on(p)) return 0;
    const int64_t kind = angle ? (p.type == "pm" ? 1 : 2) : (p.type == "am" ? 1 : 2);
    const int64_t from = p.source == "own" ? 0 : p.source == "row" ? 1 : 2;
    int64_t src = 0;
    if (p.source == "row") src = row_index(p.row);
    if (p.source == "input") src = p.input - 1;
    const int64_t ring = p.ring == "raw" ? 1 : 0;
    return kind + 16 * from + 256 * shape_code(p.shape) + 65536 * src + (int64_t{1} << 24) * ring;
}

// The band of an own oscillator's lines: 0.45 fs - fc, so that the products stay below 0.45 fs (plan Section 100.10),
// at least 1 Hz (a band below the fundamental keeps the fundamental, gen_mod.h), or 0.45 fs without a carrier. A
// triangle, square or sawtooth in the amplitude part of a row played from its harmonics shares 0.45 fs with them, half
// each (the user's choice, plan Section 129), and takes no more than the band its carrier's fundamental leaves.
static double own_band(const GmPart& p, bool am, double fs, double fc, bool harmonic) {
    const double rule = fc > 0.0 ? std::max(0.45 * fs - fc, 1.0) : 0.45 * fs;
    return am && harmonic && p.shape != "sine" ? std::min(0.225 * fs, rule) : rule;
}

// The band sent for another row or an input in the amplitude part: as the user states it, at most 0.45 fs; half of
// 0.45 fs when none is stated (plan Section 129).
static double stated_band(const GmPart& p, double fs) {
    return p.band_hz > 0.0 ? std::min(p.band_hz, 0.45 * fs) : 0.225 * fs;
}

void gm_command(const GmSetting& s, double fs, double fc, bool harmonic, std::vector<double>* args,
                std::vector<int64_t>* iargs) {
    const GmPart* parts[2] = {&s.am, &s.angle};
    args->assign(8, 0.0);
    for (int i = 0; i < 2; ++i) {
        const GmPart& p = *parts[i];
        if (!part_on(p)) continue;
        const bool own = p.source == "own";
        (*args)[4 * i + 0] = p.depth;
        (*args)[4 * i + 1] = own ? p.freq : 0.0;
        (*args)[4 * i + 2] = own ? p.phase_deg * kPi / 180.0 : 0.0;
        (*args)[4 * i + 3] = own ? own_band(p, i == 0, fs, fc, harmonic) : i == 0 ? stated_band(p, fs) : 0.0;
    }
    *iargs = {pack(s.am, false), pack(s.angle, true), 0, 0};
}

// The series coefficients of a shape, as gen_mod.cpp's series_coef: s(x) = sum b_k sin(2 pi k x).
static double series_coef(const std::string& shape, int k) {
    if (shape == "triangle") return k % 2 == 0 ? 0.0 : (((k - 1) / 2) % 2 == 0 ? 8.0 : -8.0) / (kPi * kPi * k * k);
    if (shape == "square") return k % 2 == 0 ? 0.0 : 4.0 / (kPi * k);
    if (shape == "sawtooth") return (k % 2 == 1 ? 2.0 : -2.0) / (kPi * k);
    return k == 1 ? 1.0 : 0.0;
}

static int harmonics_in(const GmPart& p, double band) {
    if (p.shape == "sine") return 1;
    const double k = std::floor(band / p.freq);
    return k < 1.0 ? 1 : static_cast<int>(std::min(k, 8192.0));
}

// The highest k >= 0 of the angle part's complex envelope exp(i Phi(x)) whose line is at least the floor, over one
// period of the modulator sampled at M points (M doubled until the lines near M/2 are below the floor); -1 if it cannot
// be resolved. Phi = beta s(x) (PM) or 2 pi (delta f / f_m) S(x) (FM), s and S the series cut after K harmonics.
static int envelope_top(const GmPart& p, double band) {
    const int K = harmonics_in(p, band);
    const bool fm = p.type == "fm";
    const double scale = fm ? 2.0 * kPi * p.depth / p.freq : p.depth;
    for (uint32_t M = 4096; M <= (1u << 18); M *= 2) {
        if (static_cast<uint32_t>(2 * K) >= M) continue;
        FftRealD* plan = fft_reald_create(M);
        if (plan == nullptr) return -1;
        std::vector<double> half(M + 2, 0.0), x(M), re(M), im(M), R(M + 2), I(M + 2), work(M);
        // the modulating signal on the grid from its half spectrum: x_n = (1/M) sum X_k e^{+i 2 pi k n / M}
        for (int k = 1; k <= K; ++k) {
            const double b = series_coef(p.shape, k);
            if (b == 0.0) continue;
            if (fm) {
                half[2 * k] = -b * M / (4.0 * kPi * k);  // -b cos(2 pi k x) / (2 pi k)
            } else {
                half[2 * k + 1] = -b * M / 2.0;  // b sin(2 pi k x)
            }
        }
        fft_reald_inverse(plan, half.data(), x.data());
        for (uint32_t j = 0; j < M; ++j) {
            re[j] = std::cos(scale * x[j]);
            im[j] = std::sin(scale * x[j]);
        }
        fft_reald_forward(plan, re.data(), R.data(), work.data());
        fft_reald_forward(plan, im.data(), I.data(), work.data());
        fft_reald_destroy(plan);
        // c_k = (R_k + i I_k) / M for k >= 0; c_-k = (conj R_k + i conj I_k) / M
        int top = -1;
        double edge = 0.0;
        for (uint32_t k = 0; k <= M / 2; ++k) {
            const double rr = R[2 * k], ri = R[2 * k + 1], ir = I[2 * k], ii = I[2 * k + 1];
            const double up = std::hypot(rr - ii, ri + ir) / M, down = std::hypot(rr + ii, ir - ri) / M;
            const double c = std::max(up, down);
            if (c >= kFloor) top = static_cast<int>(k);
            if (k >= M / 2 - M / 16) edge = std::max(edge, c);
        }
        if (edge < kFloor) return top;
    }
    return -1;
}

double gm_top_line(const GmSetting& s, double fs, double fc, bool harmonic) {
    const double nan = std::numeric_limits<double>::quiet_NaN();
    if (!(fc > 0.0)) return nan;
    const bool am = part_on(s.am), an = part_on(s.angle);
    if ((am && s.am.source != "own" && !(s.am.band_hz > 0.0)) || (an && s.angle.source != "own")) return nan;
    double top = fc;
    if (an) {
        const int k = envelope_top(s.angle, own_band(s.angle, false, fs, fc, harmonic));
        if (k < 0) return std::numeric_limits<double>::infinity();
        top += k * s.angle.freq;
    }
    if (am && s.am.source != "own") {
        top += stated_band(s.am, fs);  // the stated band: its top line
    } else if (am) {
        const int K = harmonics_in(s.am, own_band(s.am, true, fs, fc, harmonic));
        int top_k = 0;
        for (int k = 1; k <= K; ++k)
            if (std::fabs(series_coef(s.am.shape, k)) * s.am.depth / 2.0 >= kFloor) top_k = k;
        top += top_k * s.am.freq;
    }
    return top;
}

yyjson_mut_val* gm_part_json(yyjson_mut_doc* d, const GmPart& p) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "type", p.type);
    jset_str(d, o, "source", p.source);
    jset_str(d, o, "shape", p.shape);
    jset_num(d, o, "depth", p.depth);
    jset_num(d, o, "freq", p.freq);
    jset_num(d, o, "phase_deg", p.phase_deg);
    jset_str(d, o, "row", p.row);
    jset_int(d, o, "input", p.input);
    jset_str(d, o, "ring", p.ring);
    jset_num(d, o, "band_hz", p.band_hz);
    return o;
}

// ---- sending --------------------------------------------------------------------------------------------------------

static void gm_lock() {
    while (g_busy) gw_sleep(0.002);
    g_busy = true;
}

static void gm_unlock() { g_busy = false; }

// The warning of a row's setting for its carrier fc and kind (band rule at -140 dBc, or a part that does nothing).
static std::string warning_of(const GmSetting& s, double fs, double fc, const std::string& kind, int64_t sub,
                              double* top) {
    *top = std::numeric_limits<double>::quiet_NaN();
    if (kind == "dc") return "a DC row is not modulated: the setting does nothing while the row plays DC";
    if (part_on(s.angle) && !kind.empty() && !carrier_kind(kind, sub))
        return "PM and FM need a carrier (a tone, a wave or a table played as one cycle): the angle part does nothing "
               "while the row plays " + kind;
    *top = gm_top_line(s, fs, fc, harmonic_kind(kind, sub));
    if (std::isinf(*top)) return "the angle part's lines are too wide to check against 0.45 fs";
    if (std::isfinite(*top) && *top > 0.45 * fs)
        return "lines above -140 dBc reach " + fmt(*top) + " Hz, beyond 0.45 fs (" + fmt(0.45 * fs) +
               " Hz): they fold back";
    return "";
}

// Send a row's setting (or off, when `off`) for the output and carrier now; the lock is released while the engine
// answers. False with the reply when refused.
static bool send_row(const std::string& slot, const GmSetting& s, bool off, double fc, std::string* reply,
                     bool* transient) {
    std::vector<double> args;
    std::vector<int64_t> iargs;
    if (off) {
        args.assign(8, 0.0);
        iargs = {0, 0, 0, 0};
    } else {
        gm_command(s, output_rate(), fc, harmonic_row(slot), &args, &iargs);
    }
    CmdResult r = gw_cmd_v(CMD_GEN_MOD_SET, static_cast<uint32_t>(row_index(slot)), args, iargs, "", 2.0);
    if (!cmd_ok(&r)) {
        *reply = gw_said(r);
        *transient = r.status != CS_DONE || r.result_code == 1 || r.result_code == 4;
        return false;
    }
    *reply = r.reply;
    *transient = false;
    return true;
}

static bool held(const std::string& slot) { return gen_sweep_holds(slot); }

// Whether the engine needs a row's setting again: a new output, a carrier that moved, or the sweep's hold changed.
static bool stale(const GmEntry& e, const GmKey& key) {
    if (!key.valid || same_key(e.tried, key)) return false;
    if (!same_key(e.key, key)) return true;
    std::string kind;
    const double fc = row_carrier(e.slot, &kind);
    return held(e.slot) != e.held_sent || kind != e.kind_sent ||
           std::fabs(fc - e.fc_sent) > 1e-9 * std::max(1.0, std::fabs(fc));
}

static void send_stale() {
    gm_lock();
    bool sent_any = false;
    const GmKey key = output_key();
    std::vector<std::string> slots;
    for (const GmEntry& e : g_rows) slots.push_back(e.slot);
    for (const std::string& slot : slots) {
        GmEntry* e = find_row(slot);
        if (e == nullptr || !G->engine || !stale(*e, key)) continue;
        std::string kind;
        const double fc = row_carrier(slot, &kind);
        const bool h = held(slot);
        const GmSetting set = e->set;
        std::string reply;
        bool transient = false;
        const bool ok = send_row(slot, set, h, fc, &reply, &transient);
        e = find_row(slot);  // the lock was released while the engine answered
        if (e == nullptr) continue;
        if (ok) {
            e->key = key;
            e->tried = GmKey{false, "", 0, 0};
            e->fc_sent = fc;
            e->kind_sent = kind;
            e->held_sent = h;
            const GenSource* src = row_index(slot) >= 4 ? gen_source_data(row_index(slot) - 4) : nullptr;
            e->warning = warning_of(set, static_cast<double>(key.rate), fc, kind, src ? src->sub : 0, &e->top_hz);
            say(slot, h ? "off while the Sweeps page's sweep plays in this row" : "sent: " + reply);
            sent_any = true;
        } else {
            if (!transient) e->tried = key;
            say(slot, "not sent: " + reply);
        }
    }
    gm_unlock();
    g_sending = false;
    G->state_dirty = true;
    if (sent_any) gen_output_command_notify();  // a modulator's phase reference may have changed
}

// ---- the part -------------------------------------------------------------------------------------------------------

std::string genmod_set(const std::string& slot, const GmSetting* s) {
    if (row_index(slot) < 0) return say(slot, "refused: no row " + slot + " to modulate");
    gm_lock();
    std::string kind;
    const double fc = row_carrier(slot, &kind);
    const double fs = output_rate();
    if (s == nullptr || (!part_on(s->am) && !part_on(s->angle))) {  // off
        std::string out = "off";
        if (G->engine && output_key().valid) {
            std::string reply;
            bool transient;
            GmSetting none;
            gm_read_part(nullptr, false, &none.am, &reply);
            gm_read_part(nullptr, true, &none.angle, &reply);
            if (!send_row(slot, none, true, fc, &reply, &transient)) out = "not switched off: " + reply;
        }
        if (out == "off") {
            for (size_t i = 0; i < g_rows.size(); ++i)
                if (g_rows[i].slot == slot) {
                    g_rows.erase(g_rows.begin() + i);
                    break;
                }
        }
        gm_unlock();
        if (out == "off") gen_output_command_notify();
        return say(slot, out);
    }
    std::string why = gm_check(slot, *s, fs, fc, kind);
    if (why.empty()) {
        std::vector<std::pair<std::string, GmSetting>> rows;
        for (const GmEntry& e : g_rows)
            if (e.slot != slot) rows.push_back({e.slot, e.set});
        rows.push_back({slot, *s});
        if (gm_loop(rows)) why = "rows modulate each other in a loop";
    }
    if (!why.empty()) {
        const bool had = find_row(slot) != nullptr;
        gm_unlock();
        return say(slot, "refused: " + why + (had ? "; the previous setting stays" : ""));
    }
    GmEntry e;
    e.slot = slot;
    e.set = *s;
    e.key = e.tried = GmKey{false, "", 0, 0};
    e.fc_sent = fc;
    e.kind_sent = kind;
    e.held_sent = false;
    const GenSource* src = row_index(slot) >= 4 ? gen_source_data(row_index(slot) - 4) : nullptr;
    e.warning = warning_of(*s, fs, fc, kind, src ? src->sub : 0, &e.top_hz);
    std::string out;
    const GmKey key = output_key();
    if (!G->engine || !key.valid) {
        out = "kept; sent when the engine has an output stream";
    } else {
        const bool h = held(slot);
        std::string reply;
        bool transient;
        if (!send_row(slot, *s, h, fc, &reply, &transient)) {
            gm_unlock();
            return say(slot, "refused: " + reply + (find_row(slot) ? "; the previous setting stays" : ""));
        }
        e.key = key;
        e.held_sent = h;
        out = h ? "kept; off while the Sweeps page's sweep plays in this row" : "set";
    }
    GmEntry* old = find_row(slot);
    if (old != nullptr)
        *old = e;
    else
        g_rows.push_back(e);
    gm_unlock();
    if (e.key.valid) gen_output_command_notify();  // sent: a modulator's phase reference may have changed
    return say(slot, out);
}

bool genmod_get(const std::string& slot, GmSetting* out) {
    const GmEntry* e = find_row(slot);
    if (e == nullptr) return false;
    *out = e->set;
    return true;
}

int genmod_tasks() { return g_tasks; }

void genmod_init() {
    g_rows.clear();
    g_messages.clear();
    g_busy = g_sending = false;
}

bool genmod_handle(const char* kind, const Msg* m) {
    if (std::strcmp(kind, "genmod") != 0) return false;
    const std::string slot = mstr(m, "slot", "");
    if (mstr_is(m, "action", "off")) {
        genmod_set(slot, nullptr);
        return true;
    }
    GmSetting s;
    std::string why;
    if (!gm_read_part(mget(m, "am"), false, &s.am, &why) || !gm_read_part(mget(m, "angle"), true, &s.angle, &why)) {
        say(slot.empty() ? "?" : slot, "refused: " + why);
        return true;
    }
    genmod_set(slot, &s);
    return true;
}

void genmod_check() {
    if (g_sending || !G->engine) return;
    const GmKey key = output_key();
    if (!key.valid) return;
    bool any = false;
    for (const GmEntry& e : g_rows) any = any || stale(e, key);
    if (!any) return;
    g_sending = true;
    ++g_tasks;
    gw_spawn([]() {
        send_stale();
        --g_tasks;
    });
}

void genmod_engine_lost() {
    for (GmEntry& e : g_rows) {
        e.key = GmKey{false, "", 0, 0};
        e.tried = GmKey{false, "", 0, 0};
    }
}

void genmod_state(yyjson_mut_doc* d, yyjson_mut_val* generator) {
    yyjson_mut_val* rows = yyjson_mut_obj(d);
    const GmKey key = output_key();
    for (const GmEntry& e : g_rows) {
        yyjson_mut_val* o = yyjson_mut_obj(d);
        jset_val(d, o, "am", gm_part_json(d, e.set.am));
        jset_val(d, o, "angle", gm_part_json(d, e.set.angle));
        jset_bool(d, o, "in_engine", e.key.valid && same_key(e.key, key) && !e.held_sent);
        jset_bool(d, o, "held_by_sweep", e.held_sent);
        jset_str(d, o, "warning", e.warning);
        jset_num_or_null(d, o, "top_hz", e.top_hz);
        jset_val(d, rows, e.slot.c_str(), o);
    }
    jset_val(d, generator, "modulation", rows);
    yyjson_mut_val* msgs = yyjson_mut_obj(d);
    for (const auto& e : g_messages)
        jset_reply(d, msgs, e.first.c_str(), e.second, "generator.modulation_messages." + e.first);
    jset_val(d, generator, "modulation_messages", msgs);
}
