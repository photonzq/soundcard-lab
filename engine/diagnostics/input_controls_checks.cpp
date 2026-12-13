// Plain checks of the input's controls (interfaces.md, Section 28.8). Each check prints its value and its reference;
// the program returns 1 if any check fails. Nothing here needs an audio device.
//
//  - The codec description of the Linux test machine (data/codec_alc283.txt) read into nodes, controls and kinds, with
//    the headset's converter recording, and again with the front microphones' converter recording.
//  - That machine's pw-dump, cut down (data/pwdump_alc283.json), read into its source, card, routes and volumes, and
//    outputs that are not what the engine needs, each with its phrase.
//  - The sentences for each status of an outside tool.
//  - When the slow sources are read (input_controls_refresh.h, Section 28.3): a minute of once-a-second updates with
//    and without the card's control events, code 67, another card, a capture not yet prepared, and PipeWire's
//    statuses, counting the codec reads and pw-dump runs.
//  - On POSIX: a tool that is missing, one that ends with an error, one ended by a signal, one that does not answer,
//    one that answers, and pw-dump on a PATH without PipeWire's tools.
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>

#include "codec_parse.h"
#include "input_controls.h"
#include "input_controls_refresh.h"
#include "ingest.h"
#include "pw_parse.h"
#include "tool_run.h"

#ifndef SCM_DIAG_DATA
#define SCM_DIAG_DATA "data"
#endif

static int g_failures = 0;

static void check(const char* name, double value, double reference, double tolerance) {
    const double error = std::fabs(value - reference);
    const bool ok = error <= tolerance;
    if (!ok) ++g_failures;
    std::printf("  %s %s: value %.9g, reference %.9g, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL", name, value,
                reference, error, tolerance);
}

static void check_text(const char* name, const char* value, const char* reference) {
    const bool ok = std::strcmp(value, reference) == 0;
    if (!ok) ++g_failures;
    std::printf("  %s %s: value \"%s\", reference \"%s\"\n", ok ? "ok  " : "FAIL", name, value, reference);
}

static void check_has(const char* name, const char* value, const char* part) {
    const bool ok = std::strstr(value, part) != nullptr;
    if (!ok) ++g_failures;
    std::printf("  %s %s: \"%s\" %s \"%s\"\n", ok ? "ok  " : "FAIL", name, value, ok ? "contains" : "lacks", part);
}

static bool read_all(const char* path, std::string* out) {
    FILE* f = std::fopen(path, "rb");
    if (f == nullptr) return false;
    char buf[8192];
    size_t n;
    out->clear();
    while ((n = std::fread(buf, 1, sizeof(buf), f)) > 0) out->append(buf, n);
    std::fclose(f);
    return true;
}

static void kind_check(const CodecInfo* c, const char* element, int kind, int node, const char* where) {
    int got_node = -1;
    char got_where[64];
    const ControlKind k = codec_kind(c, element, &got_node, got_where, sizeof(got_where));
    char name[96];
    std::snprintf(name, sizeof(name), "%s: kind (0 unknown, 1 analog, 2 digital)", element);
    check(name, k, kind, 0);
    std::snprintf(name, sizeof(name), "%s: node", element);
    check(name, got_node, node, 0);
    std::snprintf(name, sizeof(name), "%s: where", element);
    check_text(name, got_where, where);
}

static void codec_checks() {
    std::printf("codec description (ALC283 of the Linux test machine, after model=alc283-headset)\n");
    std::string text;
    if (!read_all(SCM_DIAG_DATA "/codec_alc283.txt", &text)) {
        std::printf("  FAIL cannot read %s\n", SCM_DIAG_DATA "/codec_alc283.txt");
        ++g_failures;
        return;
    }
    static CodecInfo c;
    check("read", codec_parse(text.data(), text.size(), &c) ? 1 : 0, 1, 0);
    check_text("codec", c.codec, "Realtek ALC283");
    check("nodes read", c.nnodes, 34, 0);  // grep -c "^Node 0x" data/codec_alc283.txt
    const CodecNode* n12 = codec_node(&c, 0x12);
    check("pin 0x12 digital", n12 != nullptr && n12->digital ? 1 : 0, 1, 0);
    const CodecNode* n08 = codec_node(&c, 0x08);
    check("converter 0x08 records (stream tag 1)", n08 != nullptr && n08->streaming ? 1 : 0, 1, 0);
    check("converter 0x08 connections", n08 != nullptr ? n08->nconn : -1, 1, 0);
    check("pin of the label Mic", codec_pin_of_label(&c, "Mic"), 0x19, 0);
    check("pin of the label Internal Mic", codec_pin_of_label(&c, "Internal Mic"), 0x12, 0);
    check("pin of the label Headset Mic (none)", codec_pin_of_label(&c, "Headset Mic"), -1, 0);
    // The headset's converter 0x08 records: Capture, listed on 0x11, takes its kind, and 0x08 has an analog input.
    kind_check(&c, "Internal Mic Boost", KIND_DIGITAL, 0x12, "pin 0x12, digital connection");
    kind_check(&c, "Mic Boost", KIND_ANALOG, 0x19, "pin 0x19, analog connection (1/8)");
    kind_check(&c, "Capture", KIND_UNKNOWN, 0x11, "converter 0x08 (records for 0x11), analog input");
    kind_check(&c, "Master", KIND_UNKNOWN, -1, "not in the codec's description");
    check("Mic Boost on the path of the headset (pin 0x19 in use)", codec_in_path(&c, "Mic Boost", 0x19) ? 1 : 0, 1, 0);
    check("Internal Mic Boost off that path", codec_in_path(&c, "Internal Mic Boost", 0x19) ? 1 : 0, 0, 0);
    check("Capture on every path", codec_in_path(&c, "Capture", 0x19) ? 1 : 0, 1, 0);
    check("Mic Boost reached from the recording converter (pin not known)", codec_in_path(&c, "Mic Boost", -1) ? 1 : 0,
          1, 0);
    check("Internal Mic Boost not reached from 0x08 (pin not known)", codec_in_path(&c, "Internal Mic Boost", -1) ? 1 : 0,
          0, 0);

    // The front microphones in use: the stream tag moved to converter 0x11.
    std::printf("codec description, the front microphones' converter 0x11 recording\n");
    std::string moved = text;
    const size_t a = moved.find("Converter: stream=1");
    const size_t b = moved.find("Node 0x11 [Audio Input]");
    const size_t c11 = b == std::string::npos ? std::string::npos : moved.find("Converter: stream=0", b);
    if (a == std::string::npos || c11 == std::string::npos) {
        std::printf("  FAIL the stream tags are not where expected\n");
        ++g_failures;
        return;
    }
    moved[a + std::strlen("Converter: stream=")] = '0';
    moved[c11 + std::strlen("Converter: stream=")] = '1';
    static CodecInfo d;
    codec_parse(moved.data(), moved.size(), &d);
    kind_check(&d, "Capture", KIND_DIGITAL, 0x11, "converter 0x11, digital input");
    check("Internal Mic Boost on the path (pin 0x12 in use)", codec_in_path(&d, "Internal Mic Boost", 0x12) ? 1 : 0, 1,
          0);
    check("Mic Boost off that path", codec_in_path(&d, "Mic Boost", 0x12) ? 1 : 0, 0, 0);

    std::printf("codec description, text with no node\n");
    static CodecInfo e;
    const char* none = "Codec: nothing\nAddress: 0\n";
    check("read fails", codec_parse(none, std::strlen(none), &e) ? 1 : 0, 0, 0);
}

static void pw_checks() {
    std::printf("pw-dump of the Linux test machine (cut down)\n");
    std::string text;
    if (!read_all(SCM_DIAG_DATA "/pwdump_alc283.json", &text)) {
        std::printf("  FAIL cannot read %s\n", SCM_DIAG_DATA "/pwdump_alc283.json");
        ++g_failures;
        return;
    }
    PwInfo p;
    char problem[200];
    check("read", pw_parse(text.data(), text.size(), &p, problem, sizeof(problem)) ? 1 : 0, 1, 0);
    check_text("problem", problem, "");
    check_text("node name", p.node_name, "alsa_input.pci-0000_00_1f.3.analog-stereo");
    check("node id", p.node_id, 48, 0);
    check("card", p.card, 0, 0);
    check("device id", p.device_id, 42, 0);
    check("profile device", p.profile_device, 0, 0);
    check("volume channels", p.channels, 2, 0);
    check("routes", p.nroutes, 2, 0);
    check_text("route 0", p.nroutes > 0 ? p.routes[0].name : "", "analog-input-internal-mic");
    check("route 0 available (0 no)", p.nroutes > 0 ? p.routes[0].available : -1, 0, 0);
    check_text("route 1", p.nroutes > 1 ? p.routes[1].name : "", "analog-input-mic");
    check("route 1 available (1 yes)", p.nroutes > 1 ? p.routes[1].available : -1, 1, 0);
    check("route in use", p.active, 1, 0);
    check("base volume", p.base_volume, 0.000501, 1e-9);
    check("base volume in dB", 20.0 * std::log10(p.base_volume), -66.0, 0.01);
    check("route volume", p.route_volume, 1.0, 1e-12);

    std::string linked = text;
    linked.replace(linked.find("default.audio.source"), std::strlen("default.audio.source"), "unused.desktop.source");
    linked.insert(linked.rfind(']'), R"json(,
      {"id":80,"type":"PipeWire:Interface:Client","info":{"props":{"application.process.id":"4321"}}},
      {"id":81,"type":"PipeWire:Interface:Node","info":{"props":{"media.class":"Stream/Input/Audio","client.id":80}}},
      {"type":"PipeWire:Interface:Link","info":{"state":"active","output-node-id":48,"input-node-id":81}},
      {"type":"PipeWire:Interface:Link","info":{"state":"active","output-node-id":48,"input-node-id":81}}
    )json");
    check("the actual source is found with no default-source metadata",
          pw_parse(linked.data(), linked.size(), &p, problem, sizeof(problem), 4321), 1, 0);
    check("linked source ID", p.node_id, 48, 0);
    check("software volume at unity", p.soft_unity, 1, 0);
    linked.insert(linked.rfind(']'),
                  R"json(,{"type":"PipeWire:Interface:Link","info":{"state":"active","output-node-id":49,"input-node-id":81}})json");
    check("a capture graph with multiple different sources is refused",
          pw_parse(linked.data(), linked.size(), &p, problem, sizeof(problem), 4321), 0, 0);

    // PipeWire moved the engine's capture stream to an output's monitor (the Linux test machine, after the microphone's
    // route became unavailable): told as that, not as a dump without input routes.
    std::printf("pw-dump: the engine's input linked to something that is not a source\n");
    {
        std::string base = text;
        base.replace(base.find("default.audio.source"), std::strlen("default.audio.source"), "unused.desktop.source");
        const std::string ends = R"json(,
          {"id":80,"type":"PipeWire:Interface:Client","info":{"props":{"application.process.id":"4321"}}},
          {"id":81,"type":"PipeWire:Interface:Node","info":{"props":{"media.class":"Stream/Input/Audio","client.id":80}}})json";
        struct Linked {
            const char* node;
            int from;
            const char* klass;
            const char* phrase;
        };
        const Linked cases[] = {
            {R"json(,{"id":47,"type":"PipeWire:Interface:Node","info":{"props":{"node.name":"alsa_output.pci-0000_00_1f.3.analog-stereo","node.description":"Built-in Audio Analog Stereo","media.class":"Audio/Sink","device.id":42,"card.profile.device":6}}})json",
             47, "Audio/Sink", "links the engine's capture stream to the monitor of the output Built-in Audio Analog Stereo"},
            {R"json(,{"id":90,"type":"PipeWire:Interface:Node","info":{"props":{"node.name":"player.stream","node.description":"A player","media.class":"Stream/Output/Audio"}}})json",
             90, "Stream/Output/Audio", "links the engine's capture stream to A player (Stream/Output/Audio), not to a source"},
        };
        for (const Linked& k : cases) {
            std::string g = base;
            char link[160];
            std::snprintf(link, sizeof(link),
                          R"json(,{"type":"PipeWire:Interface:Link","info":{"state":"active","output-node-id":%d,"input-node-id":81}})json",
                          k.from);
            g.insert(g.rfind(']'), std::string(k.node) + ends + link);
            PwInfo q;
            char why[200];
            check("refused", pw_parse(g.data(), g.size(), &q, why, sizeof(why), 4321) ? 1 : 0, 0, 0);
            check("told as not a source", q.wrong_source ? 1 : 0, 1, 0);
            check_text("the linked node's class", q.linked_class, k.klass);
            check_has("its phrase", why, k.phrase);
        }
        // A linked source without a device: the message names it as linked, not as the desktop's default.
        std::string g = base;
        g.insert(g.rfind(']'),
                 std::string(R"json(,{"id":91,"type":"PipeWire:Interface:Node","info":{"props":{"node.name":"virtual.mic","media.class":"Audio/Source/Virtual"}}})json") +
                     ends + R"json(,{"type":"PipeWire:Interface:Link","info":{"state":"active","output-node-id":91,"input-node-id":81}})json");
        PwInfo q;
        char why[200];
        check("a linked source without a device: refused", pw_parse(g.data(), g.size(), &q, why, sizeof(why), 4321) ? 1 : 0,
              0, 0);
        check("a virtual source is a source", q.wrong_source ? 1 : 0, 0, 0);
        check_has("named as the linked source", why,
                  "gives the source virtual.mic linked to the engine's capture stream no device");
    }

    std::printf("pw-dump outputs the engine cannot use\n");
    struct Bad {
        const char* text;
        const char* phrase;
    };
    const Bad bad[] = {
        {"pw-dump: not json", "is not JSON"},
        {"{\"a\": 1}", "is not a list of PipeWire's objects"},
        {"[]", "names no default audio source"},
        {"[{\"id\":1,\"type\":\"PipeWire:Interface:Metadata\",\"props\":{\"metadata.name\":\"default\"},"
         "\"metadata\":[{\"key\":\"default.audio.source\",\"value\":{\"name\":\"x\"}}]}]",
         "names the default source x, which is not among its nodes"},
        {"[{\"id\":1,\"type\":\"PipeWire:Interface:Metadata\",\"props\":{\"metadata.name\":\"default\"},"
         "\"metadata\":[{\"key\":\"default.audio.source\",\"value\":{\"name\":\"x\"}}]},"
         "{\"id\":5,\"type\":\"PipeWire:Interface:Node\",\"info\":{\"props\":{\"node.name\":\"x\",\"device.id\":9}}}]",
         "does not list the device 9 of the default source x"},
    };
    for (const Bad& b : bad) {
        PwInfo q;
        char why[200];
        const bool ok = pw_parse(b.text, std::strlen(b.text), &q, why, sizeof(why));
        check("refused", ok ? 1 : 0, 0, 0);
        check_has("its phrase", why, b.phrase);
    }
}

static void channel_map_checks() {
    std::printf("capture channel mapping before publication\n");
    RingCounts counts{};
    float data[16]{};
    Ring ring{};
    ring_view(&ring, &counts, data, 8, 2);
    ring_reset(&ring, 0);
    std::atomic<uint64_t> block_count{0};
    BlockRecord records[8]{};
    BlockRing blocks{};
    blocks_view(&blocks, records, &block_count, 8);
    Ingest in;
    if (!ingest_init(&in, &ring, &blocks, nullptr, FMT_F32, 2, 48000, 2, 0)) {
        ++g_failures;
        return;
    }
    const float pair[] = {0.125f, 0.5f};
    const float expected[][2] = {{0.125f, 0.5f}, {0.125f, 0.125f}, {0.5f, 0.5f}, {0.5f, 0.125f}};
    for (uint32_t map = CHMAP_LR; map < CHMAP_COUNT; ++map) {
        in.channel_map.store(map, std::memory_order_relaxed);
        check("packet accepted", ingest_packet(&in, pair, 1, map, 0, 0), INGEST_WRITTEN, 0);
        const float* frame = ring_frame(&ring, map);
        check("left in the public ring", frame[0], expected[map][0], 0);
        check("right in the public ring", frame[1], expected[map][1], 0);
        check("the block record carries the map used for these samples", block_channel_map(records[map].flags), map, 0);
        check("first packet after changing the mapping marks a break",
              (records[map].flags & BLK_DISCONTINUITY) != 0, map != CHMAP_LR, 0);
    }
    ingest_free(&in);
}

static void message_checks() {
    std::printf("messages for each outside status\n");
    const char* consequence = "the program shows the gains of the only card, hw:0, but cannot set PipeWire's volume";
    const char* fix = "Check that PipeWire runs for this user: systemctl --user status pipewire.";
    InputSourceStatus st;
    ToolOutcome o;
    std::memset(&o, 0, sizeof(o));
    o.status = SRC_MISSING;
    tool_message(&st, "PipeWire's tool", "pw-dump", &o, consequence, fix);
    check("missing: code", st.code, SRC_MISSING, 0);
    check_text("missing: tool", st.tool, "pw-dump");
    check_text("missing: message", st.message,
               "PipeWire's tool pw-dump was not found on this computer's PATH, so the program shows the gains of the "
               "only card, hw:0, but cannot set PipeWire's volume. Install it: the package pipewire-bin on Ubuntu and "
               "Debian, pipewire-utils on Fedora, pipewire on Arch, pipewire-tools on openSUSE.");
    std::memset(&o, 0, sizeof(o));
    o.status = SRC_TIMEOUT;
    o.timeout_ms = 3000;
    tool_message(&st, "PipeWire's tool", "pw-dump", &o, consequence, fix);
    check_has("timeout: message", st.message, "pw-dump gave no answer within 3 s and was stopped, so the program");
    check_has("timeout: the fix", st.message, "systemctl --user status pipewire");
    std::memset(&o, 0, sizeof(o));
    o.status = SRC_FAILED;
    o.exit_code = 1;
    std::snprintf(o.err_line, sizeof(o.err_line), "can't connect: Host is down");
    tool_message(&st, "PipeWire's tool", "pw-dump", &o, consequence, fix);
    check_has("exit code: message", st.message, "pw-dump ended with exit code 1 (\"can't connect: Host is down\"), so");
    o.err_line[0] = 0;
    tool_message(&st, "PipeWire's tool", "pw-dump", &o, consequence, fix);
    check_has("exit code, no error output", st.message, "ended with exit code 1 without saying why, so");
    o.exit_code = 0;
    o.signal = 9;
    tool_message(&st, "PipeWire's tool", "pw-cli", &o, consequence, fix);
    check_has("signal: message", st.message, "pw-cli was ended by signal 9, so");
    std::memset(&o, 0, sizeof(o));
    o.status = SRC_BAD_OUTPUT;
    std::snprintf(o.detail, sizeof(o.detail), "names no default audio source");
    tool_message(&st, "PipeWire's tool", "pw-dump", &o, consequence, fix);
    check_has("bad output: message", st.message, "pw-dump ran, but its output names no default audio source, so");
    std::memset(&o, 0, sizeof(o));
    o.status = SRC_OK;
    tool_message(&st, "PipeWire's tool", "pw-dump", &o, consequence, fix);
    check_text("ok: no message", st.message, "");
    check_has("wpctl's package", tool_packages("wpctl"), "wireplumber");
}

// ---- when the slow sources are read (input_controls_refresh.h; interfaces.md, Section 28.3) -------------------------

// The Linux layer's input controls as far as the refresh rules go: the events the card's control handle counted since
// the slow sources were last read, PipeWire's status, and what the next read of the codec's description will find. One
// update runs as input_controls_update in alsa_input_controls.cpp does: pw-dump when due (shared input), then the
// codec's description when due, which answers the events counted so far.
struct RefreshSim {
    ControlsRefresh r;
    bool shared;
    uint32_t events;
    int32_t pw_status;
    bool found;       // the card has a codec description (an HD-Audio card; a USB card has none)
    bool records;     // a converter in it records (the capture has been prepared)
    bool pw_changes;  // pw-dump reports another source, route or usability than before
};

static RefreshSim refresh_sim(bool shared) {
    RefreshSim s = {};
    s.shared = shared;
    s.pw_status = shared ? SRC_OK : SRC_NOT_USED;
    s.found = true;
    s.records = true;
    return s;
}

static void refresh_update(RefreshSim* s, uint64_t now_ms, bool full, bool card_changed = false) {
    bool pw_changed = false;
    if (s->shared && controls_pw_due(&s->r, full, s->events, s->pw_status, now_ms)) {
        controls_pw_ran(&s->r, now_ms);
        pw_changed = s->pw_changes;
    }
    const CodecRead why = controls_codec_due(&s->r, full, s->events, card_changed, pw_changed);
    if (why == CODEC_KEEP) return;
    s->events = 0;
    controls_codec_read(&s->r, why, s->found, s->records);
}

// Updates once a second at t = first_s .. last_s (seconds), none of them full; returns the codec reads they made.
static double refresh_seconds(RefreshSim* s, uint64_t first_s, uint64_t last_s) {
    const uint64_t before = s->r.codec_reads;
    for (uint64_t t = first_s; t <= last_s; ++t) refresh_update(s, t * 1000, false);
    return static_cast<double>(s->r.codec_reads - before);
}

static void refresh_checks() {
    std::printf("when the slow sources are read: a card opened directly (Section 28.3)\n");
    {
        RefreshSim s = refresh_sim(false);
        refresh_update(&s, 0, true);
        check("the open reads the codec's description (reads)", static_cast<double>(s.r.codec_reads), 1, 0);
        check("60 s of updates without an event: codec reads", refresh_seconds(&s, 1, 60), 0, 0);
        s.events = 2;  // a jack plugged: its control and the driver's switch of the capture source
        check("the update after an event: codec reads", refresh_seconds(&s, 61, 61), 1, 0);
        check("the following 10 s without an event: codec reads", refresh_seconds(&s, 62, 71), 0, 0);
        const uint64_t before = s.r.codec_reads;
        refresh_update(&s, 72000, true);  // code 67
        check("code 67 reads it (reads)", static_cast<double>(s.r.codec_reads - before), 1, 0);
        refresh_update(&s, 73000, false, true);
        check("an update for another card reads it (reads)", static_cast<double>(s.r.codec_reads - before), 2, 0);
        check("no pw-dump with a card opened directly (runs)", static_cast<double>(s.r.pw_runs), 0, 0);
    }
    std::printf("when the slow sources are read: a capture not yet prepared at the open\n");
    {
        RefreshSim s = refresh_sim(false);
        s.records = false;  // no converter has a stream tag yet
        refresh_update(&s, 0, true);
        check("10 s after the open with no converter recording: codec reads after the open's",
              refresh_seconds(&s, 1, 10), kCodecSettleReads, 0);
        RefreshSim u = refresh_sim(false);
        u.records = false;
        refresh_update(&u, 0, true);
        const double first = refresh_seconds(&u, 1, 1);
        u.records = true;  // the capture has been prepared by the second read after the open
        const double rest = refresh_seconds(&u, 2, 10);
        check("a converter records at the second read after the open: reads in 10 s after the open", first + rest, 2,
              0);
        RefreshSim w = refresh_sim(false);
        w.found = false;  // a USB card: no codec description to wait for
        refresh_update(&w, 0, true);
        check("a card without a codec description: reads in 10 s after the open", refresh_seconds(&w, 1, 10), 0, 0);
    }
    std::printf("when the slow sources are read: PipeWire's shared input\n");
    {
        RefreshSim s = refresh_sim(true);
        refresh_update(&s, 0, true);
        check("the open runs pw-dump (runs)", static_cast<double>(s.r.pw_runs), 1, 0);
        check("60 s of updates without an event: codec reads", refresh_seconds(&s, 1, 60), 0, 0);
        check("60 s of updates without an event: pw-dump runs, one per 30 s",
              static_cast<double>(s.r.pw_runs - 1), 60.0 / (kPipeWireRecheckMs / 1000.0), 0);
        const uint64_t runs = s.r.pw_runs;
        s.events = 1;  // PipeWire set a mixer control of the card (a route chosen on the desktop)
        check("the update after an event: codec reads", refresh_seconds(&s, 61, 61), 1, 0);
        check("the update after an event: pw-dump runs", static_cast<double>(s.r.pw_runs - runs), 1, 0);
        s.pw_changes = true;  // a periodic pw-dump that finds another route reads the codec's description
        check("a pw-dump that reports a change: codec reads in the next 30 s", refresh_seconds(&s, 62, 91), 1, 0);
        s.pw_changes = false;

        RefreshSim m = refresh_sim(true);
        refresh_update(&m, 0, true);
        m.pw_status = SRC_WRONG_SOURCE;  // the engine's input linked to an output's monitor: followed every 5 s
        refresh_seconds(&m, 1, 30);
        check("30 s showing a source that is not a microphone: pw-dump runs",
              static_cast<double>(m.r.pw_runs - 1), 30.0 / (kPipeWireRetryMs / 1000.0), 0);
        RefreshSim x = refresh_sim(true);
        refresh_update(&x, 0, true);
        x.pw_status = SRC_TIMEOUT;  // a tool that hung: run again only at an open or on code 67
        x.events = 3;
        refresh_seconds(&x, 1, 60);
        check("60 s after pw-dump timed out, with events: pw-dump runs", static_cast<double>(x.r.pw_runs - 1), 0, 0);
        refresh_update(&x, 61000, true);
        check("code 67 after the time-out runs it (runs)", static_cast<double>(x.r.pw_runs - 1), 1, 0);
        controls_refresh_forget(&x.r);  // another input: the first update runs it whatever the status
        refresh_update(&x, 62000, false);
        check("the first update of another input runs it despite the time-out (runs)",
              static_cast<double>(x.r.pw_runs - 1), 2, 0);
    }
    std::printf("PipeWire's statuses after which its tools run without the user's asking\n");
    {
        // As before the rule moved here from the engine's main loop: ok, not used, not applied, output not readable
        // and a source that is not a microphone; not after a missing tool, a time-out or an error exit.
        const int32_t codes[] = {SRC_NOT_USED, SRC_OK, SRC_MISSING, SRC_TIMEOUT, SRC_FAILED, SRC_BAD_OUTPUT,
                                 SRC_NOT_APPLIED, SRC_WRONG_SOURCE};
        const int fine[] = {1, 1, 0, 0, 0, 1, 1, 1};
        int wrong = 0;
        for (int k = 0; k < 8; ++k)
            if (controls_tools_fine(codes[k]) != (fine[k] != 0)) ++wrong;
        check("statuses classified otherwise than the rule (count)", wrong, 0, 0);
    }
}

#ifdef SCM_HAVE_TOOL_RUN
#include <stdlib.h>

static void run_checks() {
    std::printf("running outside tools (POSIX)\n");
    std::string out;
    ToolOutcome o;
    tool_run("scm-no-such-tool-anywhere", nullptr, 1000, 1 << 20, &out, &o);
    check("a tool that is not there: SRC_MISSING", o.status, SRC_MISSING, 0);
    {
        const char* args[] = {"-c", "echo boom >&2; echo; exit 3", nullptr};
        tool_run("sh", args, 2000, 1 << 20, &out, &o);
        check("an error exit: SRC_FAILED", o.status, SRC_FAILED, 0);
        check("its exit code", o.exit_code, 3, 0);
        check_text("its first error line", o.err_line, "boom");
    }
    {
        const char* args[] = {"-c", "kill -TERM $$", nullptr};
        tool_run("sh", args, 2000, 1 << 20, &out, &o);
        check("ended by a signal: SRC_FAILED", o.status, SRC_FAILED, 0);
        check("the signal", o.signal, 15, 0);
    }
    {
        const char* args[] = {"-c", "sleep 5", nullptr};
        const auto t0 = std::chrono::steady_clock::now();
        tool_run("sh", args, 300, 1 << 20, &out, &o);
        const double s = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        check("no answer: SRC_TIMEOUT", o.status, SRC_TIMEOUT, 0);
        check("stopped after its time (s)", s, 0.3, 0.5);
    }
    {
        const char* args[] = {"-c", "printf 'hello'", nullptr};
        tool_run("sh", args, 2000, 1 << 20, &out, &o);
        check("an answer: SRC_OK", o.status, SRC_OK, 0);
        check_text("its output", out.c_str(), "hello");
    }
    {
        const char* args[] = {"-c", "head -c 3000 /dev/zero", nullptr};
        tool_run("sh", args, 2000, 1000, &out, &o);
        check("too much output: SRC_BAD_OUTPUT", o.status, SRC_BAD_OUTPUT, 0);
        check_has("its detail", o.detail, "was longer than 1000 bytes");
    }
    {
        // A computer without PipeWire's tools: the same lookup with a PATH that holds none of them.
        const char* old = std::getenv("PATH");
        const std::string saved = old != nullptr ? old : "";
        setenv("PATH", "/nonexistent-scm-path", 1);
        tool_run("pw-dump", nullptr, 1000, 1 << 20, &out, &o);
        setenv("PATH", saved.c_str(), 1);
        check("pw-dump on a PATH without it: SRC_MISSING", o.status, SRC_MISSING, 0);
        InputSourceStatus st;
        tool_message(&st, "PipeWire's tool", "pw-dump", &o, "the program shows no gains",
                     "Check that PipeWire runs for this user: systemctl --user status pipewire.");
        check_has("its message", st.message, "PipeWire's tool pw-dump was not found on this computer's PATH");
    }
}
#endif

int main() {
    codec_checks();
    pw_checks();
    channel_map_checks();
    message_checks();
    refresh_checks();
#ifdef SCM_HAVE_TOOL_RUN
    run_checks();
#else
    std::printf("running outside tools: not checked here (POSIX only)\n");
#endif
    std::printf(g_failures == 0 ? "all checks passed\n" : "%d checks FAILED\n", g_failures);
    return g_failures == 0 ? 0 : 1;
}
