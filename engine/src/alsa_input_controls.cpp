// The input's controls on Linux (interfaces.md, Section 28; plan Section 37.9): the capture controls of the card's
// ALSA mixer, their kinds from the codec's description, the microphone in use from the card's jacks, and, for
// PipeWire's shared input, the linked source, routes and volume through pw-dump, pw-cli and wpctl.
//
// Every outside source has a status entry whose message tells the user what failed, what the program did instead and
// how to fix it (tool_run.h); nothing here stops the input.
//
// The mixer's values are read at every update (once a second), from ALSA's copy in the engine's memory, which the
// card's events keep current; the codec's description and pw-dump only when input_controls_refresh.h says so: at an
// open, on code 67, after an event of the card's controls, and for PipeWire's shared input now and then (Section 28.3).
#include <alsa/asoundlib.h>
#include <poll.h>
#include <unistd.h>

#include <cerrno>

#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <string>
#include <thread>

#include "codec_parse.h"
#include "input_controls_platform.h"
#include "input_controls_refresh.h"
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
    snd_hctl_t* hctl = nullptr;    // the mixer's control handle: its events count every control of the card, jacks too
    uint32_t events = 0;           // the card's control events since the slow sources were last read
    CodecInfo codecs[kMaxCodecs];
    int ncodecs = 0;
    int codec_card = -1;           // the card whose codec description `codecs` holds, -1 when none was read
    PwInfo pw;
    bool pw_ok = false;
    ControlsRefresh refresh = {};  // when the slow sources are read (input_controls_refresh.h)
    InputSourceStatus status[kInputControlSources];
    InputControlRecord recs[kMaxInputControls];
    int n = 0;
    uint32_t mode = CTL_MODE_NONE;
    char card_text[64] = "";
    char mic_text[96] = "";
    char jack_text[96] = "";       // the microphone in use as the jacks told it at the last read of the slow sources
    int pin_in_use = -1;
};

Ctx g;

uint64_t now_ms() {
    return static_cast<uint64_t>(std::chrono::duration_cast<std::chrono::milliseconds>(
                                     std::chrono::steady_clock::now().time_since_epoch())
                                     .count());
}

void set_status(int which, int code, const char* tool, const char* message) {
    InputSourceStatus* s = &g.status[which];
    s->code = code;
    if (tool != s->tool)
        std::snprintf(s->tool, sizeof(s->tool), "%.55s", tool != nullptr ? tool : "");
    std::snprintf(s->message, sizeof(s->message), "%s", message != nullptr ? message : "");
}

// src cut to at most cap - 1 bytes at a character's start, with "..." when it is cut, so that a long PipeWire description
// leaves the rest of a sentence its room.
void cut_text(char* dst, size_t cap, const char* src) {
    const size_t len = std::strlen(src);
    if (len < cap) {
        std::memcpy(dst, src, len + 1);
        return;
    }
    size_t keep = cap - 4;
    while (keep > 0 && (static_cast<unsigned char>(src[keep]) & 0xC0) == 0x80) --keep;  // not inside a character
    std::memcpy(dst, src, keep);
    std::memcpy(dst + keep, "...", 4);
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
    controls_pw_ran(&g.refresh, now_ms());
    g.pw_ok = false;
    std::string out;
    ToolOutcome o;
    tool_run("pw-dump", nullptr, kToolTimeoutMs, kDumpMax, &out, &o);
    char problem[200] = "";
    if (o.status == SRC_OK && !pw_parse(out.data(), out.size(), &g.pw, problem, sizeof(problem), static_cast<int>(getpid()))) {
        o.status = SRC_BAD_OUTPUT;
        std::snprintf(o.detail, sizeof(o.detail), "%s", problem);
    }
    if (o.status == SRC_OK) {
        g.pw_ok = true;
        set_status(kSourcePipeWire, SRC_OK, "pw-dump", "");
        return g.pw.card;
    }
    if (g.pw.wrong_source) {
        // Not a fault of the tool: PipeWire records something other than a microphone for the engine. The card's
        // gains do not act on that, so none are shown as the input's.
        char msg[448];
        char desc[85];  // the description in the room the sentence leaves in the status's 448 bytes
        cut_text(desc, sizeof(desc), g.pw.linked_description);
        if (std::strcmp(g.pw.linked_class, "Audio/Sink") == 0)
            std::snprintf(msg, sizeof(msg),
                          "PipeWire has connected the engine's input to the monitor of the output %s, so the program "
                          "records that output's playback, not a microphone, and shows no input gains. This happens when "
                          "the microphone's source has no available route, or when the monitor is chosen as the input. "
                          "Choose an available microphone or plug one in; the program follows when one is connected.",
                          desc);
        else
            std::snprintf(msg, sizeof(msg),
                          "PipeWire has connected the engine's input to %s (%s), which is not a microphone's source, so "
                          "the program records that and shows no input gains. Connect the input to a microphone in the "
                          "desktop's sound settings, or reopen the input.",
                          desc, g.pw.linked_class);
        set_status(kSourcePipeWire, SRC_WRONG_SOURCE, "pw-dump", msg);
        return -1;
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

// A zero exit status only says that the tool accepted the request. Verify the result from a fresh dump.
bool run_pw_tool(const char* tool, const char* const* args, const char* what) {
    std::string out;
    ToolOutcome o;
    tool_run(tool, args, kToolTimeoutMs, 1u << 20, &out, &o);
    if (o.status == SRC_OK) return true;
    char consequence[200];
    std::snprintf(consequence, sizeof(consequence), "%s was not done", what);
    tool_message(&g.status[kSourcePipeWire], kPwOwner, tool, &o, consequence, kPwFix);
    return false;
}

bool pw_set_volume(double linear, const char* what) {
    char id[16], value[32];
    std::snprintf(id, sizeof(id), "%d", g.pw.node_id);
    // wpctl uses a cubic user scale. The route's channelVolumes and volumeBase are linear amplitude ratios.
    std::snprintf(value, sizeof(value), "%.9g", std::cbrt(linear));
    const char* args[] = {"set-volume", id, value, nullptr};
    return run_pw_tool("wpctl", args, what);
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
    if (g.mixer != nullptr) snd_mixer_close(g.mixer);  // closes its control handle too
    g.mixer = nullptr;
    g.hctl = nullptr;
    g.events = 0;  // events of a card no longer read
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
    // The control handle the mixer attached for the card, whose event count take_events reads; without it the mixer's
    // own count serves, which leaves out the jacks.
    snd_hctl_t* h = nullptr;
    g.hctl = snd_mixer_get_hctl(m, name, &h) == 0 ? h : nullptr;
    g.events = 0;
    set_status(kSourceMixer, SRC_OK, tool, "");
    return true;
}

// No codec description held: the next read of a card reads its description and jacks.
void forget_codecs() {
    g.ncodecs = 0;
    g.codec_card = -1;
    g.pin_in_use = -1;
    g.jack_text[0] = 0;
    g.refresh.settle_left = 0;
}

// The card's codec descriptions, read when input_controls_refresh.h says why (an open, code 67, an event of the
// card's controls such as a jack plugged, after which the driver may record through another converter).
void read_codecs(int card, CodecRead why) {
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
    g.codec_card = card;
    bool records = false;  // a converter with a stream tag: the capture has been prepared
    for (int k = 0; k < g.ncodecs && !records; ++k)
        for (int i = 0; i < g.codecs[k].nnodes && !records; ++i)
            records = g.codecs[k].nodes[i].type == CODEC_INPUT && g.codecs[k].nodes[i].streaming;
    controls_codec_read(&g.refresh, why, g.ncodecs > 0, records);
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
    return true;  // a capture control the codec does not describe may still act on the input
}

// The microphone in use from the card's jack controls: a jack that is plugged in, otherwise the internal microphone
// (a "Phantom Jack"). Sets g.pin_in_use and the words for it, g.jack_text. A jack plugged or pulled sends an event of
// the card's controls, after which the next update reads them again.
void read_jacks(int card) {
    g.pin_in_use = -1;
    g.jack_text[0] = 0;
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
        std::snprintf(g.jack_text, sizeof(g.jack_text), "%s, in its jack", plugged);
    else
        std::snprintf(g.jack_text, sizeof(g.jack_text), "%s", phantom);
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

// The card's control events that came since the last call: the mixer's values in the engine's memory follow them, and
// their count in g.events tells the next update to read the slow sources again (input_controls_refresh.h). They are
// taken through the mixer's control handle, which does what snd_mixer_handle_events does and counts every event of
// the card, a jack's included, where the mixer's own count leaves out what is no mixer element.
void take_events() {
    if (g.mixer == nullptr) return;
    struct pollfd fds[8];
    const int nfd = snd_mixer_poll_descriptors(g.mixer, fds, 8);
    if (nfd <= 0 || poll(fds, static_cast<nfds_t>(nfd), 0) <= 0) return;
    const int n = g.hctl != nullptr ? snd_hctl_handle_events(g.hctl) : snd_mixer_handle_events(g.mixer);
    // An error while taking them counts as an event, so that the sources are read again rather than a change missed.
    if (n > 0) g.events += static_cast<uint32_t>(n);
    else if (n < 0) g.events += 1;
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
    int node = -1;
    r->kind = kind_of(r->name, &node, r->where, sizeof(r->where));
    r->writable = writable && r->db_known && r->kind != KIND_DIGITAL;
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

double nearest_db(const InputControlRecord& r, double db) {
    if (r.step_count <= 0) return std::fmax(r.min_db, std::fmin(r.max_db, db));
    int best = 0;
    for (int i = 1; i < r.step_count; ++i)
        if (std::fabs(r.step_db[i] - db) < std::fabs(r.step_db[best] - db)) best = i;
    return r.step_db[best];
}

// The level column shows the left channel. Enforcing a digital setting requires checking all capture channels.
bool element_at_db(const char* name, double db) {
    snd_mixer_elem_t* el = find_elem(name);
    bool common;
    if (el == nullptr || !capture_like(el, &common)) return false;
    bool any = false;
    for (int i = 0; i <= SND_MIXER_SCHN_LAST; ++i) {
        const auto ch = static_cast<snd_mixer_selem_channel_id_t>(i);
        if (!snd_mixer_selem_has_capture_channel(el, ch)) continue;
        any = true;
        long cdb = 0;
        const int rc = common ? snd_mixer_selem_get_playback_dB(el, ch, &cdb)
                              : snd_mixer_selem_get_capture_dB(el, ch, &cdb);
        if (rc < 0 || std::fabs(cdb / 100.0 - db) > 0.01) return false;
    }
    return any;
}

const char* check_digital(bool shared) {
    const char* off = shared && g.pw_ok && !g.pw.soft_unity ? "PipeWire software volume" : nullptr;
    for (int i = 0; i < g.n; ++i) {
        InputControlRecord& r = g.recs[i];
        if (r.place != PLACE_CARD || r.kind != KIND_DIGITAL) continue;
        const double target = nearest_db(r, 0.0);
        r.set_by_engine = r.db_known && element_at_db(r.name, target);
        if ((!shared || r.in_path) && (!r.set_by_engine || std::fabs(target) > 0.01) && off == nullptr)
            off = r.name;
    }
    return off;
}

void zero_card_digital() {
    for (int i = 0; i < g.n; ++i) {
        const InputControlRecord& r = g.recs[i];
        if (r.kind != KIND_DIGITAL || !r.db_known) continue;
        const double target = nearest_db(r, 0.0);
        if (!element_at_db(r.name, target)) set_elem_db(r.name, target);
    }
    list_card_controls(true);
}

// The record of PipeWire's volume, after the card's controls.
void add_pipewire_record() {
    if (g.n >= static_cast<int>(kMaxInputControls)) return;
    InputControlRecord& r = g.recs[g.n++];
    std::memset(&r, 0, sizeof(r));
    std::snprintf(r.name, sizeof(r.name), "PipeWire volume");
    r.place = PLACE_PIPEWIRE;
    r.in_path = g.pw_ok && g.pw.active >= 0;
    r.kind = KIND_UNKNOWN;
    r.node = -1;
    r.value_step = -1;
    std::snprintf(r.where, sizeof(r.where), "PipeWire's route volume over its base volume");
    const double base = g.pw.base_volume, vol = g.pw.route_volume;
    const bool base_ok = g.pw_ok && std::isfinite(base) && base > 0.0;
    r.writable = base_ok && g.pw.active >= 0 && g.pw.node_id >= 0 && g.mixer != nullptr;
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

// The card's controls: the codec's description and the jacks when `why` asks for them or the card is another than
// the one they were read for, otherwise as read before; the mixer's values every time.
void read_card(int card, bool shared, CodecRead why) {
    g.card_text[0] = g.mic_text[0] = 0;
    g.n = 0;
    if (card < 0) {
        close_mixer();
        forget_codecs();
        if (shared) set_status(kSourceMixer, SRC_NOT_USED, "", "");
        set_status(kSourceCodec, SRC_NOT_USED, "", "");
    } else {
        std::snprintf(g.card_text, sizeof(g.card_text), "hw:%d", card);
        if (why != CODEC_KEEP || card != g.codec_card) {
            read_codecs(card, why == CODEC_KEEP ? CODEC_READ : why);
            // An inserted jack can differ from the route PipeWire chose. Use the active converter for shared capture.
            g.pin_in_use = -1;
            g.jack_text[0] = 0;
            if (!shared || !g.pw_ok) read_jacks(card);
        }
        if (!shared || !g.pw_ok) std::snprintf(g.mic_text, sizeof(g.mic_text), "%s", g.jack_text);
        if (open_mixer(card)) list_card_controls(!shared);
    }
    if (shared) {
        if (g.pw_ok && g.pw.active >= 0)
            std::snprintf(g.mic_text, sizeof(g.mic_text), "%s", g.pw.routes[g.pw.active].description);
        else if (!g.pw_ok && g.pw.wrong_source) {
            char desc[63];  // the description in the room the text leaves in its 96 bytes
            cut_text(desc, sizeof(desc), g.pw.linked_description);
            std::snprintf(g.mic_text, sizeof(g.mic_text), "%s%s, not a microphone",
                          std::strcmp(g.pw.linked_class, "Audio/Sink") == 0 ? "the monitor of " : "", desc);
        }
        add_pipewire_record();
    }
}

// pw-dump again to read back a setting of PipeWire's, and the card's controls with it; the codec's description again
// only when PipeWire's answer became usable or unusable or names another card (read_card).
void reread_pipewire() {
    const bool was_ok = g.pw_ok;
    const int card = run_pw_dump();
    read_card(card, true, g.pw_ok != was_ok ? CODEC_READ : CODEC_KEEP);
}

bool pw_volume_matches(double target) {
    const double vol = g.pw.route_volume;
    return g.pw_ok && std::isfinite(vol) && vol > 0.0 && std::fabs(20.0 * std::log10(vol / target)) < 0.5;
}

// Set the neutral route gain plus the existing non-digital gain. PipeWire chooses how to distribute it.
void zero_pipewire_digital() {
    if (!g.pw_ok || g.pw.active < 0 || !std::isfinite(g.pw.base_volume) || g.pw.base_volume <= 0.0 ||
        g.pw.node_id < 0) return;
    const double target = std::fmin(1.0, g.pw.base_volume * std::pow(10.0, analog_kept() / 20.0));
    if (pw_volume_matches(target) && check_digital(true) == nullptr) return;
    if (!pw_set_volume(target, "putting PipeWire's input gains at unity")) return;
    std::this_thread::sleep_for(std::chrono::milliseconds(150));
    reread_pipewire();
    if (g.pw_ok && !pw_volume_matches(target))
        set_status(kSourcePipeWire, SRC_NOT_APPLIED, "wpctl",
                   "PipeWire did not read back the requested input volume. Refresh to retry or use exclusive mode.");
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
        controls_refresh_forget(&g.refresh);
        forget_codecs();
        for (uint32_t k = 0; k < kInputControlSources; ++k) set_status(static_cast<int>(k), SRC_NOT_USED, "", "");
        publish(base, channel_map);
        return;
    }
    const bool shared = std::strcmp(in->mixer_name, "default") == 0;
    const int previous_card = g.card;
    const int previous_pin = g.pin_in_use;
    const uint32_t previous_mode = g.mode;
    g.mode = shared ? CTL_MODE_PIPEWIRE : CTL_MODE_CARD;
    if (g.mode != previous_mode) controls_refresh_forget(&g.refresh);  // the other mode's sources are read afresh
    // The card's control events since the last update decide, with `full` and the time, which slow sources this
    // update reads (input_controls_refresh.h).
    take_events();
    int card = -1;
    bool pw_changed = false;
    if (shared) {
        if (controls_pw_due(&g.refresh, full, g.events, g.status[kSourcePipeWire].code, now_ms())) {
            const bool old_ok = g.pw_ok;
            const int old_node = g.pw_ok ? g.pw.node_id : -1;
            const int old_route = g.pw_ok && g.pw.active >= 0 ? g.pw.routes[g.pw.active].index : -1;
            card = run_pw_dump();
            const int new_node = g.pw_ok ? g.pw.node_id : -1;
            const int new_route = g.pw_ok && g.pw.active >= 0 ? g.pw.routes[g.pw.active].index : -1;
            if (g.pw_ok && g.pw.active >= 0 && (new_node != old_node || new_route != old_route)) zero_digital = true;
            pw_changed = g.pw_ok != old_ok || new_node != old_node || new_route != old_route;
        } else card = g.pw_ok ? g.pw.card : g.card;
    } else {
        set_status(kSourcePipeWire, SRC_NOT_USED, "", "");
        g.pw_ok = false;
        card = card_of_mixer_name(in->mixer_name);
        if (card < 0) {
            char msg[448];
            std::snprintf(msg, sizeof(msg),
                          "The input's card %s is not among ALSA's cards, so its gains are neither shown nor set.",
                          in->mixer_name);
            set_status(kSourceMixer, SRC_FAILED, in->mixer_name, msg);
        }
    }
    const CodecRead why = controls_codec_due(&g.refresh, full, g.events, card != g.codec_card, pw_changed);
    if (why != CODEC_KEEP) g.events = 0;  // answered by this read; events from here on count for the next update
    read_card(card, shared, why);
    // In exclusive mode the driver handles jack selection even while the stream is open.
    if (!shared && (g.card != previous_card || g.pin_in_use != previous_pin)) zero_digital = true;
    if (zero_digital) {
        if (shared) zero_pipewire_digital();
        else if (g.mixer != nullptr) zero_card_digital();
    }
    const char* off = check_digital(shared);
    if (off != nullptr) {
        char msg[448];
        std::snprintf(msg, sizeof(msg),
                      "%s could not be confirmed at 0 dB on all capture channels. "
                      "Refresh to retry%s.", off, shared ? ", or open the card directly in exclusive mode" : "");
        set_status(kSourceMixer, SRC_NOT_APPLIED, g.status[kSourceMixer].tool, msg);
    } else if (g.status[kSourceMixer].code == SRC_NOT_APPLIED) {
        set_status(kSourceMixer, SRC_OK, g.status[kSourceMixer].tool, "");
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
    if (!r.writable || r.kind == KIND_DIGITAL) {
        std::snprintf(reply, n, "not writable in this mode");
        return 3;
    }
    if (r.place == PLACE_PIPEWIRE) {
        // The UI displays rounded dB values, so accept the rounded endpoints of the displayed range.
        if (db < r.min_db - 0.05 || db > r.max_db + 0.05) {
            std::snprintf(reply, n, "gain outside the range");
            return 2;
        }
        const double previous = g.pw.route_volume;
        const int node = g.pw.node_id;
        const int route = g.pw.routes[g.pw.active].index;
        const double target = std::fmin(1.0, g.pw.base_volume * std::pow(10.0, db / 20.0));
        if (!pw_set_volume(target, "setting PipeWire's volume")) {
            input_controls_update(base, in, channel_map, false, false);
            std::snprintf(reply, n, "not set; see the status");
            return 4;
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(150));
        // Keep the tentative gain out of shared memory until it has passed readback or been rolled back.
        reread_pipewire();
        const bool same_route = g.pw_ok && g.pw.node_id == node && g.pw.active >= 0 &&
                                g.pw.routes[g.pw.active].index == route;
        const char* off = check_digital(true);
        if (!same_route || !pw_volume_matches(target) || off != nullptr || g.mixer == nullptr) {
            const std::string problem = off != nullptr ? std::string(off) + " was away from 0 dB." :
                                                        "The requested route gain could not be confirmed.";
            const bool restored = same_route && std::isfinite(previous) && previous > 0.0 &&
                                  pw_set_volume(previous, "restoring the previous input gain");
            if (restored) {
                std::this_thread::sleep_for(std::chrono::milliseconds(150));
                reread_pipewire();
                check_digital(true);
            }
            char msg[448];
            std::snprintf(msg, sizeof(msg),
                          "%s %s Open the card in exclusive mode to adjust its hardware gains independently.",
                          problem.c_str(), restored && pw_volume_matches(previous) ? "The previous gain was restored."
                                                                                   : "Check the current gain.");
            set_status(kSourcePipeWire, SRC_NOT_APPLIED, "wpctl", msg);
            publish(base, channel_map);
            std::snprintf(reply, n, "not set; see the status");
            return 4;
        }
        for (int i = 0; i < g.n; ++i)
            if (g.recs[i].place == PLACE_PIPEWIRE && g.recs[i].db_known) *readback = g.recs[i].value_db;
        publish(base, channel_map);
        std::snprintf(reply, n, "control set");
        return 0;
    }
    const double target = nearest_db(r, db);
    const int rc = set_elem_db(r.name, target);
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
    if (!std::isfinite(*readback) || !element_at_db(r.name, target)) {
        set_status(kSourceMixer, SRC_NOT_APPLIED, g.status[kSourceMixer].tool,
                   "The mixer did not read back the requested gain on all capture channels. Refresh to check it.");
        publish(base, channel_map);
        std::snprintf(reply, n, "not set; see the status");
        return 4;
    }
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
    if (route == nullptr || route->available == 0 || route->index < 0 || route->device < 0) {
        std::snprintf(reply, n, "%s", route == nullptr ? "no such microphone" : "microphone unavailable");
        return 2;
    }
    char dev[16], value[96];
    std::snprintf(dev, sizeof(dev), "%d", g.pw.device_id);
    std::snprintf(value, sizeof(value), "{ index: %d, device: %d, save: true }", route->index, route->device);
    const char* args[] = {"set-param", dev, "Route", value, nullptr};
    char what[160];
    std::snprintf(what, sizeof(what), "choosing the microphone %s", route->description);
    if (!run_pw_tool("pw-cli", args, what)) {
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
