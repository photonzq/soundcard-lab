// Plain checks of the input's controls (interfaces.md, Section 28.8). Each check prints its value and its reference;
// the program returns 1 if any check fails. Nothing here needs an audio device.
//
//  - The codec description of the Linux test machine (data/codec_alc283.txt) read into nodes, controls and kinds, with
//    the headset's converter recording, and again with the front microphones' converter recording.
//  - That machine's pw-dump, cut down (data/pwdump_alc283.json), read into its source, card, routes and volumes, and
//    outputs that are not what the engine needs, each with its phrase.
//  - The sentences for each status of an outside tool.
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
#ifdef SCM_HAVE_TOOL_RUN
    run_checks();
#else
    std::printf("running outside tools: not checked here (POSIX only)\n");
#endif
    std::printf(g_failures == 0 ? "all checks passed\n" : "%d checks FAILED\n", g_failures);
    return g_failures == 0 ? 0 : 1;
}
