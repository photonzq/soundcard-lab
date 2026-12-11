// The input's controls on Linux (interfaces.md, Section 28; plan Section 37.9): the capture controls of the card's
// ALSA mixer, their kinds from the codec's description, the microphone in use from the card's jacks, and, for
// PipeWire's shared input, PipeWire's source, routes and volume through its tools pw-dump and pw-cli.
//
// Every outside source has a status entry whose message tells the user what failed, what the program did instead and
// how to fix it (tool_run.h); nothing here stops the input.
#include <alsa/asoundlib.h>
#include <poll.h>

#include <cerrno>

#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <string>
#include <thread>

#include "codec_parse.h"
#include "input_controls_platform.h"
#include "pw_parse.h"
#include "seqlock.h"
#include "tool_run.h"

namespace {

constexpr int kToolTimeoutMs = 3000;
constexpr size_t kDumpMax = 16u << 20;
constexpr int kMaxCodecs = 4;
constexpr const char* kPwOwner = "PipeWire's tool";
constexpr const char* kPwFix = "Check that PipeWire runs for this user: systemctl --user status pipewire.";

struct Ctx {
    int card = -1;                 // the card whose mixer is open
    snd_mixer_t* mixer = nullptr;
    CodecInfo codecs[kMaxCodecs];
    int ncodecs = 0;
    PwInfo pw;
    bool pw_ok = false;
    bool pw_run = false;           // pw-dump has run for the present input
    InputSourceStatus status[kInputControlSources];
    InputControlRecord recs[kMaxInputControls];
    int n = 0;
    uint32_t mode = CTL_MODE_NONE;
    char card_text[64] = "";
    char mic_text[96] = "";
    int pin_in_use = -1;
};

Ctx g;

void set_status(int which, int code, const char* tool, const char* message) {
    InputSourceStatus* s = &g.status[which];
    s->code = code;
    std::snprintf(s->tool, sizeof(s->tool), "%s", tool != nullptr ? tool : "");
    std::snprintf(s->message, sizeof(s->message), "%s", message != nullptr ? message : "");
}

bool read_file(const char* path, std::string* out, int* err) {
    out->clear();
    FILE* f = std::fopen(path, "rb");
    if (f == nullptr) {
        *err = errno;
        return false;
    }
    char buf[8192];
    size_t got;
    while ((got = std::fread(buf, 1, sizeof(buf), f)) > 0) out->append(buf, got);
    const bool ok = std::ferror(f) == 0;
    *err = ok ? 0 : errno;
    std::fclose(f);
    return ok;
}

// ---- PipeWire ----------------------------------------------------------------------------------------------------

// How many cards ALSA knows, and the first one.
int count_cards(int* first) {
    int card = -1, count = 0;
    *first = -1;
    while (snd_card_next(&card) == 0 && card >= 0) {
        if (count == 0) *first = card;
        ++count;
    }
    return count;
}

// Run pw-dump and read PipeWire's source; on failure, the status says what the program does instead. Returns the card
// to show (-1: none).
int run_pw_dump() {
    g.pw_run = true;
    g.pw_ok = false;
    std::string out;
    ToolOutcome o;
    tool_run("pw-dump", nullptr, kToolTimeoutMs, kDumpMax, &out, &o);
    char problem[200] = "";
    if (o.status == SRC_OK && !pw_parse(out.data(), out.size(), &g.pw, problem, sizeof(problem))) {
        o.status = SRC_BAD_OUTPUT;
        std::snprintf(o.detail, sizeof(o.detail), "%s", problem);
    }
    if (o.status == SRC_OK) {
        g.pw_ok = true;
        set_status(kSourcePipeWire, SRC_OK, "pw-dump", "");
        return g.pw.card;
    }
    int first = -1;
    const int cards = count_cards(&first);
    char consequence[200];
    if (cards == 1)
        std::snprintf(consequence, sizeof(consequence),
                      "the program shows the gains of the only card, hw:%d, but cannot set PipeWire's volume or "
                      "choose the microphone",
                      first);
    else
        std::snprintf(consequence, sizeof(consequence),
                      "the program cannot tell which card PipeWire records from, shows no gains and cannot set "
                      "PipeWire's volume or choose the microphone");
    tool_message(&g.status[kSourcePipeWire], kPwOwner, "pw-dump", &o, consequence, kPwFix);
    return cards == 1 ? first : -1;
}

// Run pw-cli with arguments; true when it ran and ended well (its effect is checked by reading back).
bool run_pw_cli(const char* const* args, const char* what) {
    std::string out;
    ToolOutcome o;
    tool_run("pw-cli", args, kToolTimeoutMs, 1u << 20, &out, &o);
    if (o.status == SRC_OK) return true;
    char consequence[200];
    std::snprintf(consequence, sizeof(consequence), "%s was not done", what);
    tool_message(&g.status[kSourcePipeWire], kPwOwner, "pw-cli", &o, consequence, kPwFix);
    return false;
}

bool pw_set_volume(double linear, const char* what) {
    char id[16], value[160];
    std::snprintf(id, sizeof(id), "%d", g.pw.node_id);
    std::string v = "{ channelVolumes: [ ";
    for (int c = 0; c < g.pw.channels; ++c) {
        char one[32];
        std::snprintf(one, sizeof(one), "%s%.9g", c > 0 ? ", " : "", linear);
        v += one;
    }
    v += " ] }";
    std::snprintf(value, sizeof(value), "%s", v.c_str());
    const char* args[] = {"set-param", id, "Props", value, nullptr};
    return run_pw_cli(args, what);
}

// ---- the card ----------------------------------------------------------------------------------------------------

int card_of_mixer_name(const char* name) {
    // "hw:CARD=PCH" or "hw:0"
    const char* p = std::strncmp(name, "hw:CARD=", 8) == 0 ? name + 8 : (std::strncmp(name, "hw:", 3) == 0 ? name + 3 : name);
    char id[64];
    std::snprintf(id, sizeof(id), "%s", p);
    char* comma = std::strchr(id, ',');
    if (comma != nullptr) *comma = 0;
    return snd_card_get_index(id);
}

void close_mixer() {
    if (g.mixer != nullptr) snd_mixer_close(g.mixer);
    g.mixer = nullptr;
    g.card = -1;
}

bool open_mixer(int card) {
    if (g.mixer != nullptr && g.card == card) return true;
    close_mixer();
    char name[32], tool[56], msg[448];
    std::snprintf(name, sizeof(name), "hw:%d", card);
    std::snprintf(tool, sizeof(tool), "the mixer of card %s", name);
    snd_mixer_t* m = nullptr;
    int rc = snd_mixer_open(&m, 0);
    if (rc >= 0 && (rc = snd_mixer_attach(m, name)) >= 0 && (rc = snd_mixer_selem_register(m, nullptr, nullptr)) >= 0)
        rc = snd_mixer_load(m);
    if (rc < 0) {
        if (m != nullptr) snd_mixer_close(m);
        std::snprintf(msg, sizeof(msg),
                      "The mixer of card %s could not be opened (ALSA: %s), so its gains are neither shown nor set.",
                      name, snd_strerror(rc));
        set_status(kSourceMixer, SRC_FAILED, tool, msg);
        return false;
    }
    g.mixer = m;
    g.card = card;
    set_status(kSourceMixer, SRC_OK, tool, "");
    return true;
}

// The card's codec descriptions, read every time (the converter that records can change when a jack is plugged).
void read_codecs(int card) {
    g.ncodecs = 0;
    char dir[64], path[96], msg[448];
    std::snprintf(dir, sizeof(dir), "/proc/asound/card%d", card);
    std::string text;
    int found = 0, err = 0;
    char failed[96] = "";
    int failed_err = 0;
    for (int k = 0; k < 8 && g.ncodecs < kMaxCodecs; ++k) {
        std::snprintf(path, sizeof(path), "%s/codec#%d", dir, k);
        if (!read_file(path, &text, &err)) {
            if (err != ENOENT && failed[0] == 0) {
                std::snprintf(failed, sizeof(failed), "%s", path);
                failed_err = err;
            }
            continue;
        }
        ++found;
        if (codec_parse(text.data(), text.size(), &g.codecs[g.ncodecs])) ++g.ncodecs;
    }
    if (g.ncodecs > 0) {
        std::snprintf(path, sizeof(path), "%s/codec#*", dir);
        set_status(kSourceCodec, SRC_OK, path, "");
    } else if (failed[0] != 0) {
        std::snprintf(msg, sizeof(msg),
                      "The codec's description %s could not be read (%s), so the kinds of the card's controls are "
                      "unknown and the program puts none of them at 0 dB; it shows them as found.",
                      failed, std::strerror(failed_err));
        set_status(kSourceCodec, SRC_FAILED, failed, msg);
    } else if (found > 0) {
        std::snprintf(path, sizeof(path), "%s/codec#*", dir);
        std::snprintf(msg, sizeof(msg),
                      "The codec's description in %s held no node the program could read, so the kinds of the card's "
                      "controls are unknown and the program puts none of them at 0 dB; it shows them as found.",
                      dir);
        set_status(kSourceCodec, SRC_BAD_OUTPUT, path, msg);
    } else {
        set_status(kSourceCodec, SRC_NOT_USED, dir, "");  // not an HD-Audio card: its kinds are unknown by definition
    }
}

ControlKind kind_of(const char* element, int* node, char* where, size_t wn) {
    for (int k = 0; k < g.ncodecs; ++k) {
        const ControlKind kind = codec_kind(&g.codecs[k], element, node, where, wn);
        if (*node >= 0) return kind;
    }
    *node = -1;
    std::snprintf(where, wn, "%s", g.ncodecs > 0 ? "not in the codec's description" : "no codec description");
    return KIND_UNKNOWN;
}

bool in_path_of(const char* element) {
    for (int k = 0; k < g.ncodecs; ++k) {
        int node;
        char where[8];
        codec_kind(&g.codecs[k], element, &node, where, sizeof(where));
        if (node >= 0) return codec_in_path(&g.codecs[k], element, g.pin_in_use);
    }
    return g.ncodecs == 0;  // no description: every control is taken to act on the input
}

// The microphone in use from the card's jack controls: a jack that is plugged in, otherwise the internal microphone
// (a "Phantom Jack"). Sets g.pin_in_use and the words for it.
void read_jacks(int card) {
    g.pin_in_use = -1;
    g.mic_text[0] = 0;
    char name[32];
    std::snprintf(name, sizeof(name), "hw:%d", card);
    snd_ctl_t* ctl = nullptr;
    if (snd_ctl_open(&ctl, name, SND_CTL_NONBLOCK) < 0) return;
    snd_ctl_elem_list_t* list;
    snd_ctl_elem_list_alloca(&list);
    char plugged[64] = "", phantom[64] = "";
    if (snd_ctl_elem_list(ctl, list) == 0) {
        const unsigned count = snd_ctl_elem_list_get_count(list);
        if (snd_ctl_elem_list_alloc_space(list, count) == 0 && snd_ctl_elem_list(ctl, list) == 0) {
            for (unsigned i = 0; i < snd_ctl_elem_list_get_used(list); ++i) {
                if (snd_ctl_elem_list_get_interface(list, i) != SND_CTL_ELEM_IFACE_CARD) continue;
                const char* en = snd_ctl_elem_list_get_name(list, i);
                const size_t len = std::strlen(en);
                const bool is_phantom = len > 13 && std::strcmp(en + len - 13, " Phantom Jack") == 0;
                const bool is_jack = !is_phantom && len > 5 && std::strcmp(en + len - 5, " Jack") == 0;
                if (!is_phantom && !is_jack) continue;
                char label[64];
                std::snprintf(label, sizeof(label), "%.*s", static_cast<int>(len - (is_phantom ? 13 : 5)), en);
                bool has_pin = false;
                for (int k = 0; k < g.ncodecs && !has_pin; ++k) has_pin = codec_pin_of_label(&g.codecs[k], label) >= 0;
                if (!has_pin) continue;  // not an input's jack (headphones, HDMI)
                snd_ctl_elem_value_t* v;
                snd_ctl_elem_value_alloca(&v);
                snd_ctl_elem_value_set_numid(v, snd_ctl_elem_list_get_numid(list, i));
                if (snd_ctl_elem_read(ctl, v) < 0 || !snd_ctl_elem_value_get_boolean(v, 0)) continue;
                if (is_jack && plugged[0] == 0) std::snprintf(plugged, sizeof(plugged), "%s", label);
                if (is_phantom && phantom[0] == 0) std::snprintf(phantom, sizeof(phantom), "%s", label);
            }
        }
        snd_ctl_elem_list_free_space(list);
    }
    snd_ctl_close(ctl);
    const char* use = plugged[0] != 0 ? plugged : phantom;
    if (use[0] == 0) return;
    for (int k = 0; k < g.ncodecs && g.pin_in_use < 0; ++k) g.pin_in_use = codec_pin_of_label(&g.codecs[k], use);
    if (plugged[0] != 0)
        std::snprintf(g.mic_text, sizeof(g.mic_text), "%s, in its jack", plugged);
    else
        std::snprintf(g.mic_text, sizeof(g.mic_text), "%s", phantom);
}

bool capture_like(snd_mixer_elem_t* el, bool* common) {
    *common = false;
    if (snd_mixer_selem_has_capture_volume(el)) return true;
    if (snd_mixer_selem_has_common_volume(el) &&
        snd_mixer_selem_has_capture_channel(el, SND_MIXER_SCHN_FRONT_LEFT)) {
        *common = true;
        return true;
    }
    return false;
}

snd_mixer_elem_t* find_elem(const char* name) {
    if (g.mixer == nullptr) return nullptr;
    snd_mixer_selem_id_t* sid;
    snd_mixer_selem_id_alloca(&sid);
    snd_mixer_selem_id_set_index(sid, 0);
    snd_mixer_selem_id_set_name(sid, name);
    return snd_mixer_find_selem(g.mixer, sid);
}

void take_events() {
    if (g.mixer == nullptr) return;
    struct pollfd fds[8];
    const int nfd = snd_mixer_poll_descriptors(g.mixer, fds, 8);
    if (nfd > 0 && poll(fds, static_cast<nfds_t>(nfd), 0) > 0) snd_mixer_handle_events(g.mixer);
}

// One control's record from its element.
void read_elem(snd_mixer_elem_t* el, bool common, bool writable, InputControlRecord* r) {
    std::memset(r, 0, sizeof(*r));
    std::snprintf(r->name, sizeof(r->name), "%s", snd_mixer_selem_get_name(el));
    r->place = PLACE_CARD;
    long lo = 0, hi = 0, val = 0, cdb = 0;
    const snd_mixer_selem_channel_id_t ch = SND_MIXER_SCHN_FRONT_LEFT;
    if (common) {
        snd_mixer_selem_get_playback_volume_range(el, &lo, &hi);
        snd_mixer_selem_get_playback_volume(el, ch, &val);
    } else {
        snd_mixer_selem_get_capture_volume_range(el, &lo, &hi);
        snd_mixer_selem_get_capture_volume(el, ch, &val);
    }
    const long positions = hi - lo + 1;
    bool steps_ok = positions > 0 && positions <= static_cast<long>(kMaxControlSteps);
    for (long i = 0; steps_ok && i < positions; ++i) {
        long d = 0;
        const int rc = common ? snd_mixer_selem_ask_playback_vol_dB(el, lo + i, &d)
                              : snd_mixer_selem_ask_capture_vol_dB(el, lo + i, &d);
        if (rc < 0) steps_ok = false;
        else r->step_db[i] = static_cast<double>(d) / 100.0;
    }
    if (steps_ok) {
        r->step_count = static_cast<int32_t>(positions);
        r->value_step = static_cast<int32_t>(val - lo);
    } else {
        r->step_count = 0;
        r->value_step = -1;
    }
    long dmin = 0, dmax = 0;
    const bool range_ok = common ? snd_mixer_selem_get_playback_dB_range(el, &dmin, &dmax) == 0
                                 : snd_mixer_selem_get_capture_dB_range(el, &dmin, &dmax) == 0;
    const bool value_ok = common ? snd_mixer_selem_get_playback_dB(el, ch, &cdb) == 0
                                 : snd_mixer_selem_get_capture_dB(el, ch, &cdb) == 0;
    r->db_known = (range_ok && value_ok) ? 1u : 0u;
    r->min_db = static_cast<double>(dmin) / 100.0;
    r->max_db = static_cast<double>(dmax) / 100.0;
    r->value_db = static_cast<double>(cdb) / 100.0;
    r->writable = (writable && r->db_known) ? 1u : 0u;
    int node = -1;
    r->kind = kind_of(r->name, &node, r->where, sizeof(r->where));
    r->node = node;
    r->in_path = in_path_of(r->name) ? 1u : 0u;
}

void list_card_controls(bool writable) {
    g.n = 0;
    if (g.mixer == nullptr) return;
    take_events();
    for (snd_mixer_elem_t* el = snd_mixer_first_elem(g.mixer); el != nullptr && g.n < static_cast<int>(kMaxInputControls) - 1;
         el = snd_mixer_elem_next(el)) {
        bool common;
        if (!snd_mixer_selem_is_active(el) || !capture_like(el, &common)) continue;
        read_elem(el, common, writable, &g.recs[g.n++]);
    }
}

// Set a card element to the position nearest `db`; returns ALSA's result.
int set_elem_db(const char* name, double db) {
    snd_mixer_elem_t* el = find_elem(name);
    if (el == nullptr) return -ENOENT;
    bool common;
    if (!capture_like(el, &common)) return -EINVAL;
    InputControlRecord r;
    read_elem(el, common, true, &r);
    if (r.step_count > 0) {
        int best = 0;
        for (int i = 1; i < r.step_count; ++i)
            if (std::fabs(r.step_db[i] - db) < std::fabs(r.step_db[best] - db)) best = i;
        long lo = 0, hi = 0;
        if (common) snd_mixer_selem_get_playback_volume_range(el, &lo, &hi);
        else snd_mixer_selem_get_capture_volume_range(el, &lo, &hi);
        return common ? snd_mixer_selem_set_playback_volume_all(el, lo + best)
                      : snd_mixer_selem_set_capture_volume_all(el, lo + best);
    }
    const long cdb = std::lround(db * 100.0);
    return common ? snd_mixer_selem_set_playback_dB_all(el, cdb, 0) : snd_mixer_selem_set_capture_dB_all(el, cdb, 0);
}

double half_step(const InputControlRecord& r) {
    if (r.step_count < 2) return 0.25;
    double h = 1e9;
    for (int i = 1; i < r.step_count; ++i) h = std::fmin(h, std::fabs(r.step_db[i] - r.step_db[i - 1]));
    return h / 2.0 + 1e-6;
}

// The position nearest 0 dB of a record (its dB), or 0 without positions.
double nearest_zero(const InputControlRecord& r) {
    if (r.step_count <= 0) return 0.0;
    int best = 0;
    for (int i = 1; i < r.step_count; ++i)
        if (std::fabs(r.step_db[i]) < std::fabs(r.step_db[best])) best = i;
    return r.step_db[best];
}

void zero_card_digital() {
    char failed[200] = "";
    for (int i = 0; i < g.n; ++i) {
        InputControlRecord& r = g.recs[i];
        if (r.kind != KIND_DIGITAL || !r.writable) continue;
        const double target = nearest_zero(r);
        if (std::fabs(r.value_db - target) < 1e-6) {
            r.set_by_engine = 1;
            continue;
        }
        const int rc = set_elem_db(r.name, target);
        if (rc < 0 && failed[0] == 0) std::snprintf(failed, sizeof(failed), "%s (ALSA: %s)", r.name, snd_strerror(rc));
        if (rc >= 0) r.set_by_engine = 1;
    }
    if (failed[0] != 0) {
        char msg[448];
        std::snprintf(msg, sizeof(msg),
                      "The card's mixer refused to put the digital gain %s at 0 dB, so that gain stays as it was and "
                      "the input's level includes it.",
                      failed);
        set_status(kSourceMixer, SRC_NOT_APPLIED, g.status[kSourceMixer].tool, msg);
    }
}

// The record of PipeWire's volume, after the card's controls.
void add_pipewire_record() {
    if (g.n >= static_cast<int>(kMaxInputControls)) return;
    InputControlRecord& r = g.recs[g.n++];
    std::memset(&r, 0, sizeof(r));
    std::snprintf(r.name, sizeof(r.name), "PipeWire volume");
    r.place = PLACE_PIPEWIRE;
    r.kind = KIND_UNKNOWN;
    r.node = -1;
    r.value_step = -1;
    std::snprintf(r.where, sizeof(r.where), "PipeWire's route volume over its base volume");
    const double base = g.pw.base_volume, vol = g.pw.route_volume;
    const bool base_ok = g.pw_ok && std::isfinite(base) && base > 0.0;
    r.writable = base_ok ? 1u : 0u;
    if (base_ok) {
        r.max_db = 20.0 * std::log10(1.0 / base);
        r.min_db = r.max_db - 100.0 > -40.0 ? r.max_db - 100.0 : -40.0;
    }
    if (base_ok && std::isfinite(vol) && vol > 0.0) {
        r.db_known = 1;
        r.value_db = 20.0 * std::log10(vol / base);
    }
}

double analog_kept() {
    double sum = 0.0;
    for (int i = 0; i < g.n; ++i) {
        const InputControlRecord& r = g.recs[i];
        if (r.place == PLACE_CARD && r.in_path && r.db_known && r.kind != KIND_DIGITAL) sum += r.value_db;
    }
    return sum;
}

// PipeWire's shared input: its volume put at the card's 0 dB point for the digital gains, the analog and unknown gains
// on the path kept (interfaces.md, Section 28.2); then read back.
void zero_pipewire_digital(int card) {
    if (!g.pw_ok || !std::isfinite(g.pw.base_volume) || g.pw.base_volume <= 0.0) return;
    const double kept = analog_kept();
    double target = g.pw.base_volume * std::pow(10.0, kept / 20.0);
    if (target > 1.0) target = 1.0;
    const double now = g.pw.route_volume;
    if (std::isfinite(now) && now > 0.0 && std::fabs(20.0 * std::log10(now / target)) < 0.05) {
        for (int i = 0; i < g.n; ++i)
            if (g.recs[i].kind == KIND_DIGITAL && g.recs[i].in_path) g.recs[i].set_by_engine = 1;
        return;
    }
    if (!pw_set_volume(target, "putting PipeWire's volume at the card's 0 dB point")) return;
    std::this_thread::sleep_for(std::chrono::milliseconds(150));
    run_pw_dump();
    list_card_controls(false);
    add_pipewire_record();
    char off[200] = "";
    for (int i = 0; i < g.n; ++i) {
        InputControlRecord& r = g.recs[i];
        if (r.place != PLACE_CARD || r.kind != KIND_DIGITAL || !r.in_path || !r.db_known) continue;
        if (std::fabs(r.value_db - nearest_zero(r)) > half_step(r)) {
            if (off[0] == 0) std::snprintf(off, sizeof(off), "%s reads %+.2f dB", r.name, r.value_db);
        } else {
            r.set_by_engine = 1;
        }
    }
    if (off[0] != 0) {
        char msg[448];
        std::snprintf(msg, sizeof(msg),
                      "PipeWire's volume was set to %.6g, the card's 0 dB point with %+.1f dB of analog gain kept, but "
                      "%s: PipeWire split the gain among the card's controls otherwise. Set the PipeWire volume in this "
                      "dialog, or open the card directly (exclusive mode) to set each control.",
                      target, kept, off);
        set_status(kSourcePipeWire, SRC_NOT_APPLIED, "pw-cli", msg);
    }
    (void)card;
}

void publish(void* base, uint32_t channel_map) {
    InputControlsHeader* h = static_cast<InputControlsHeader*>(base);
    seq_write_begin(&h->seq);
    h->count = static_cast<uint32_t>(g.n);
    h->mode = g.mode;
    h->channel_map = channel_map;
    const bool pw = g.mode == CTL_MODE_PIPEWIRE && g.pw_ok;
    h->base_volume = pw ? g.pw.base_volume : std::numeric_limits<double>::quiet_NaN();
    h->route_volume = pw ? g.pw.route_volume : std::numeric_limits<double>::quiet_NaN();
    std::memcpy(input_statuses(base), g.status, sizeof(g.status));
    std::snprintf(input_card_text(base), 64, "%s", g.card_text);
    std::snprintf(input_microphone_text(base), 96, "%s", g.mic_text);
    std::memcpy(input_control_records(base), g.recs, sizeof(InputControlRecord) * static_cast<size_t>(g.n));
    InputRouteRecord* rr = input_route_records(base);
    uint32_t nr = 0;
    if (pw) {
        for (int k = 0; k < g.pw.nroutes; ++k, ++nr) {
            std::memset(&rr[nr], 0, sizeof(rr[nr]));
            std::snprintf(rr[nr].name, sizeof(rr[nr].name), "%s", g.pw.routes[k].name);
            std::snprintf(rr[nr].description, sizeof(rr[nr].description), "%s", g.pw.routes[k].description);
            rr[nr].available = static_cast<uint32_t>(g.pw.routes[k].available);
            rr[nr].active = g.pw.routes[k].active ? 1u : 0u;
            rr[nr].index = g.pw.routes[k].index;
            rr[nr].device = g.pw.routes[k].device;
        }
    }
    h->route_count = nr;
    h->updates += 1;
    seq_write_end(&h->seq);
}

}  // namespace

void input_controls_update(void* base, AudioStream* in, uint32_t channel_map, bool full, bool zero_digital) {
    if (base == nullptr) return;
    if (in == nullptr || in->pcm == nullptr) {
        g.mode = CTL_MODE_NONE;
        g.n = 0;
        g.card_text[0] = g.mic_text[0] = 0;
        g.pw_run = false;
        for (uint32_t k = 0; k < kInputControlSources; ++k) set_status(static_cast<int>(k), SRC_NOT_USED, "", "");
        publish(base, channel_map);
        return;
    }
    const bool shared = std::strcmp(in->mixer_name, "default") == 0;
    g.mode = shared ? CTL_MODE_PIPEWIRE : CTL_MODE_CARD;
    int card = -1;
    if (shared) {
        if (full || !g.pw_run) card = run_pw_dump();
        else card = g.pw_ok ? g.pw.card : g.card;
    } else {
        set_status(kSourcePipeWire, SRC_NOT_USED, "", "");
        g.pw_ok = false;
        g.pw_run = false;
        card = card_of_mixer_name(in->mixer_name);
        if (card < 0) {
            char msg[448];
            std::snprintf(msg, sizeof(msg),
                          "The input's card %s is not among ALSA's cards, so its gains are neither shown nor set.",
                          in->mixer_name);
            set_status(kSourceMixer, SRC_FAILED, in->mixer_name, msg);
        }
    }
    if (card < 0) {
        close_mixer();
        g.n = 0;
        g.card_text[0] = 0;
        if (shared) set_status(kSourceMixer, SRC_NOT_USED, "", "");
        set_status(kSourceCodec, SRC_NOT_USED, "", "");
        if (shared && g.pw_ok && g.pw.active >= 0)
            std::snprintf(g.mic_text, sizeof(g.mic_text), "%s", g.pw.routes[g.pw.active].description);
        if (shared) add_pipewire_record();
        publish(base, channel_map);
        return;
    }
    std::snprintf(g.card_text, sizeof(g.card_text), "hw:%d", card);
    read_codecs(card);
    read_jacks(card);
    if (shared && g.pw_ok && g.pw.active >= 0)
        std::snprintf(g.mic_text, sizeof(g.mic_text), "%s", g.pw.routes[g.pw.active].description);
    if (open_mixer(card)) {
        list_card_controls(!shared);
        if (shared) add_pipewire_record();
        if (zero_digital && !shared) {
            zero_card_digital();
            std::this_thread::sleep_for(std::chrono::milliseconds(20));
            list_card_controls(true);
            for (int i = 0; i < g.n; ++i)
                if (g.recs[i].kind == KIND_DIGITAL && std::fabs(g.recs[i].value_db - nearest_zero(g.recs[i])) < 1e-6)
                    g.recs[i].set_by_engine = 1;
        } else if (zero_digital && shared) {
            zero_pipewire_digital(card);
        }
    } else {
        g.n = 0;
        if (shared) add_pipewire_record();
    }
    publish(base, channel_map);
}

int input_control_set(void* base, AudioStream* in, uint32_t channel_map, int index, double db, double* readback,
                      char* reply, size_t n) {
    *readback = std::numeric_limits<double>::quiet_NaN();
    if (in == nullptr || in->pcm == nullptr) {
        std::snprintf(reply, n, "no input");
        return 1;
    }
    if (index < 0 || index >= g.n) {
        std::snprintf(reply, n, "no such control");
        return 2;
    }
    const InputControlRecord r = g.recs[index];
    if (!r.writable) {
        std::snprintf(reply, n, "not writable in this mode");
        return 3;
    }
    if (r.place == PLACE_PIPEWIRE) {
        double target = g.pw.base_volume * std::pow(10.0, db / 20.0);
        if (target > 1.0) target = 1.0;
        if (!pw_set_volume(target, "setting PipeWire's volume")) {
            input_controls_update(base, in, channel_map, false, false);
            std::snprintf(reply, n, "not set; see the status");
            return 4;
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(150));
        input_controls_update(base, in, channel_map, true, false);
        for (int i = 0; i < g.n; ++i)
            if (g.recs[i].place == PLACE_PIPEWIRE && g.recs[i].db_known) *readback = g.recs[i].value_db;
        if (!std::isfinite(*readback) || std::fabs(*readback - db) > 0.5) {
            char msg[448];
            std::snprintf(msg, sizeof(msg),
                          "PipeWire's volume was asked for %+.1f dB of the card's gain but reads %s afterwards; "
                          "PipeWire may hold the volume elsewhere (another program, or its saved settings).",
                          db, std::isfinite(*readback) ? "otherwise" : "nothing");
            set_status(kSourcePipeWire, SRC_NOT_APPLIED, "pw-cli", msg);
            publish(base, channel_map);
            std::snprintf(reply, n, "not set; see the status");
            return 4;
        }
        std::snprintf(reply, n, "control set");
        return 0;
    }
    const int rc = set_elem_db(r.name, db);
    if (rc < 0) {
        char msg[448];
        std::snprintf(msg, sizeof(msg), "The card's mixer refused the setting of %s to %+.1f dB (ALSA: %s).", r.name,
                      db, snd_strerror(rc));
        set_status(kSourceMixer, SRC_NOT_APPLIED, g.status[kSourceMixer].tool, msg);
        input_controls_update(base, in, channel_map, false, false);
        std::snprintf(reply, n, "not set; see the status");
        return 4;
    }
    std::this_thread::sleep_for(std::chrono::milliseconds(20));
    input_controls_update(base, in, channel_map, false, false);
    for (int i = 0; i < g.n; ++i)
        if (std::strcmp(g.recs[i].name, r.name) == 0 && g.recs[i].db_known) *readback = g.recs[i].value_db;
    std::snprintf(reply, n, "control set");
    return 0;
}

int input_route_set(void* base, AudioStream* in, uint32_t channel_map, const char* name, char* reply, size_t n) {
    if (in == nullptr || in->pcm == nullptr) {
        std::snprintf(reply, n, "no input");
        return 1;
    }
    if (g.mode != CTL_MODE_PIPEWIRE || !g.pw_ok) {
        std::snprintf(reply, n, "not PipeWire's input");
        return 3;
    }
    const PwRoute* route = nullptr;
    for (int k = 0; k < g.pw.nroutes; ++k)
        if (std::strcmp(g.pw.routes[k].name, name) == 0) route = &g.pw.routes[k];
    if (route == nullptr) {
        std::snprintf(reply, n, "no such microphone");
        return 2;
    }
    char dev[16], value[96];
    std::snprintf(dev, sizeof(dev), "%d", g.pw.device_id);
    std::snprintf(value, sizeof(value), "{ index: %d, device: %d, save: true }", route->index, route->device);
    const char* args[] = {"set-param", dev, "Route", value, nullptr};
    char what[160];
    std::snprintf(what, sizeof(what), "choosing the microphone %s", route->description);
    if (!run_pw_cli(args, what)) {
        publish(base, channel_map);
        std::snprintf(reply, n, "not set; see the status");
        return 4;
    }
    std::this_thread::sleep_for(std::chrono::milliseconds(200));
    const std::string wanted = name;
    input_controls_update(base, in, channel_map, true, true);
    if (!g.pw_ok || g.pw.active < 0 || wanted != g.pw.routes[g.pw.active].name) {
        char msg[448];
        std::snprintf(msg, sizeof(msg),
                      "PipeWire was asked for the microphone %s, but %s is in use afterwards; a microphone whose jack "
                      "is empty cannot be chosen.",
                      wanted.c_str(), g.pw_ok && g.pw.active >= 0 ? g.pw.routes[g.pw.active].description : "none");
        set_status(kSourcePipeWire, SRC_NOT_APPLIED, "pw-cli", msg);
        publish(base, channel_map);
        std::snprintf(reply, n, "not set; see the status");
        return 4;
    }
    std::snprintf(reply, n, "microphone chosen");
    return 0;
}

void input_controls_close() { close_mixer(); }
