// Plain check runner for the rating of audio interfaces (engine/src/device_rank.h; framework_plan.md, Sections 185.4,
// 185.10 and 185.11): made-up device lists, among them the devices the plan's Table 424 records on the project's two
// computers, ranked, and the interface first, its endpoints, its rate and the lists' order compared with what the
// rules give. Each check prints its value, reference, error and tolerance; the program returns 1 if any check fails.
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>

#include "device_rank.h"

static int g_failures = 0;

static void check(const char* name, double value, double reference, double tolerance = 0.0) {
    const double error = std::fabs(value - reference);
    const bool ok = error <= tolerance;
    if (!ok) ++g_failures;
    std::printf("  %s %s: value %.9g, reference %.9g, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL", name, value,
                reference, error, tolerance);
}

// The bits of kDeviceRates for the rates given in Hz.
static uint32_t rates(std::initializer_list<uint32_t> hz) {
    uint32_t bits = 0;
    for (uint32_t r : hz)
        for (uint32_t b = 0; b < 8; ++b)
            if (kDeviceRates[b] == r) bits |= 1u << b;
    return bits;
}

static uint32_t formats(std::initializer_list<SampleFormat> fs) {
    uint32_t bits = 0;
    for (SampleFormat f : fs) bits |= 1u << f;
    return bits;
}

struct Spec {
    uint32_t direction;
    const char* id;
    uint32_t interface_id;
    uint32_t rate_bits;
    uint32_t format_bits;
    uint32_t max_channels;
    bool is_default = false;
    bool asio = false;
    uint32_t mix_rate = 48000, mix_channels = 2;
    SampleFormat mix_format = FMT_F32;
};

static std::vector<DeviceRecord> make(std::initializer_list<Spec> specs) {
    std::vector<DeviceRecord> out;
    for (const Spec& s : specs) {
        DeviceRecord r;
        std::memset(&r, 0, sizeof(r));
        r.direction = s.direction;
        std::snprintf(r.id, sizeof(r.id), "%s", s.id);
        std::snprintf(r.name, sizeof(r.name), "%s", s.id);
        r.interface_id = s.interface_id;
        r.exclusive_rates = s.rate_bits;
        r.exclusive_formats = s.rate_bits != 0 ? 1u : 0u;
        r.format_bits = s.format_bits;
        r.max_channels = s.max_channels;
        r.is_default = s.is_default ? 1u : 0u;
        r.backend = s.asio ? DEVICE_BACKEND_ASIO : DEVICE_BACKEND_SYSTEM;
        r.mix_rate = s.mix_rate;
        r.mix_channels = s.mix_channels;
        r.mix_format = s.mix_format;
        out.push_back(r);
    }
    return out;
}

// The record index of an identifier in one direction (-1 if none).
static int at(const std::vector<DeviceRecord>& v, uint32_t direction, const char* id) {
    for (size_t i = 0; i < v.size(); ++i)
        if (v[i].direction == direction && std::strcmp(v[i].id, id) == 0) return static_cast<int>(i);
    return -1;
}

static void check_formats_and_rates() {
    std::printf("the bits of the formats and the rates\n");
    check("int16 counts 16 bits", rank_bits(formats({FMT_I16})), 16);
    check("int24-in-32 counts 24 bits", rank_bits(formats({FMT_I24_IN_32})), 24);
    check("float32 counts 24 bits, its significand", rank_bits(formats({FMT_F32})), 24);
    check("int32 counts 32 bits", rank_bits(formats({FMT_I32})), 32);
    check("the most of several", rank_bits(formats({FMT_I16, FMT_I24, FMT_I32})), 32);
    check("no format, no bits", rank_bits(0), 0);
    check("the highest rate of 44.1 to 192 kHz", rank_top_rate(rates({44100, 48000, 96000, 192000})), 192000);
    check("no rate", rank_top_rate(0), 0);
}

// Table 424, Windows: the laptop's own speakers (44.1 to 192 kHz) and microphone (48 kHz only), one container; the
// E2x2 through Topping's driver as recorded (its render endpoint accepted no format); its ASIO driver (44.1 to 192 kHz,
// six channels each way, int32).
static void check_windows() {
    std::printf("Table 424 on Windows\n");
    const uint32_t laptop = 1, e2x2 = 2, asio = 3;
    const std::vector<DeviceRecord> v = make({
        {DIR_CAPTURE, "Microphone", laptop, rates({48000}), formats({FMT_I16, FMT_I24_IN_32}), 2, true},
        {DIR_CAPTURE, "Analog 1/2", e2x2, rates({44100}), formats({FMT_I32}), 2},
        {DIR_CAPTURE, "Loopback 1/2", e2x2, 0, 0, 0},
        {DIR_RENDER, "Speakers", laptop, rates({44100, 48000, 88200, 96000, 176400, 192000}),
         formats({FMT_I16, FMT_I24, FMT_I24_IN_32}), 2, true},
        {DIR_RENDER, "Playback 1/2", e2x2, 0, 0, 0},
        {DIR_CAPTURE, "asio:E2x2", asio, rates({44100, 48000, 88200, 96000, 176400, 192000}), formats({FMT_I32}), 6,
         false, true, 48000, 6, FMT_I32},
        {DIR_RENDER, "asio:E2x2", asio, rates({44100, 48000, 88200, 96000, 176400, 192000}), formats({FMT_I32}), 6,
         false, true, 48000, 6, FMT_I32},
    });
    const std::vector<RankedInterface> r = rank_interfaces(v.data(), static_cast<uint32_t>(v.size()));
    check("three interfaces", static_cast<double>(r.size()), 3);
    check("the ASIO driver first, by its rate", r.size() > 0 ? r[0].interface_id : 0, asio);
    check("  at 192 kHz", r.size() > 0 ? r[0].rate : 0, 192000);
    check("  with 32 bits", r.size() > 0 ? r[0].bits : 0, 32);
    check("the laptop's own devices second", r.size() > 1 ? r[1].interface_id : 0, laptop);
    check("  at 48 kHz, the microphone's only rate", r.size() > 1 ? r[1].rate : 0, 48000);
    check("  its input the microphone", r.size() > 1 ? r[1].capture : -2, at(v, DIR_CAPTURE, "Microphone"));
    check("  its output the speakers", r.size() > 1 ? r[1].render : -2, at(v, DIR_RENDER, "Speakers"));
    check("  one rate to fall back on", r.size() > 1 ? static_cast<double>(rank_rates(v.data(), r[1]).size()) : -1, 1);
    check("the E2x2's WASAPI endpoints last, shared mode only",
          r.size() > 2 ? (r[2].interface_id == e2x2 && !r[2].exclusive ? 1 : 0) : 0, 1);
    check("  its input the one with a rate, Analog 1/2", r.size() > 2 ? r[2].capture : -2,
          at(v, DIR_CAPTURE, "Analog 1/2"));
    // without the ASIO driver: the laptop's own devices, at 48 kHz (what the engine opens today)
    const std::vector<RankedInterface> w = rank_interfaces(v.data(), 5);
    check("without the driver, the laptop's own devices first", w.size() > 0 ? w[0].interface_id : 0, laptop);
    // the lists' order: the driver first in both, then the laptop's, then the E2x2's chosen endpoint before the rest
    const std::vector<int> order = rank_order(v.data(), static_cast<uint32_t>(v.size()), r);
    check("input list: the driver first", order[at(v, DIR_CAPTURE, "asio:E2x2")], 0);
    check("input list: the microphone second", order[at(v, DIR_CAPTURE, "Microphone")], 1);
    check("input list: Analog 1/2 third", order[at(v, DIR_CAPTURE, "Analog 1/2")], 2);
    check("input list: Loopback 1/2 fourth", order[at(v, DIR_CAPTURE, "Loopback 1/2")], 3);
    check("output list: the speakers second", order[at(v, DIR_RENDER, "Speakers")], 1);
}

// Table 424, Linux: the sound server's "default" (shared mode only), the built-in codec and the E2x2 (both 44.1 to
// 192 kHz, 24 bits on the input; the E2x2 opens only with its six channels, the probe tries the codec's up to two).
static void check_linux() {
    std::printf("Table 424 on Linux\n");
    const uint32_t server = 1, codec = 2, e2x2 = 3;
    const uint32_t codec_rates = rates({44100, 48000, 96000, 192000});
    const uint32_t e2x2_rates = rates({44100, 48000, 88200, 96000, 176400, 192000});
    std::vector<DeviceRecord> v = make({
        {DIR_CAPTURE, "default", server, 0, 0, 0, true},
        {DIR_CAPTURE, "hw:CARD=PCH,DEV=0", codec, codec_rates, formats({FMT_I16, FMT_I24_IN_32}), 2},
        {DIR_CAPTURE, "hw:CARD=E2x2,DEV=0", e2x2, e2x2_rates, formats({FMT_I24_IN_32}), 6},
        {DIR_RENDER, "default", server, 0, 0, 0, true},
        {DIR_RENDER, "hw:CARD=PCH,DEV=0", codec, codec_rates, formats({FMT_I16, FMT_I24_IN_32}), 2},
        {DIR_RENDER, "hw:CARD=E2x2,DEV=0", e2x2, e2x2_rates, formats({FMT_I32}), 6},
    });
    std::vector<RankedInterface> r = rank_interfaces(v.data(), static_cast<uint32_t>(v.size()));
    check("the E2x2 first", r.size() > 0 ? r[0].interface_id : 0, e2x2);
    check("  at 192 kHz", r.size() > 0 ? r[0].rate : 0, 192000);
    check("  with the input's 24 bits", r.size() > 0 ? r[0].bits : 0, 24);
    check("  six input channels", r.size() > 0 ? r[0].in_channels : 0, 6);
    check("  six rates to fall back on", r.size() > 0 ? static_cast<double>(rank_rates(v.data(), r[0]).size()) : -1, 6);
    check("the codec second", r.size() > 1 ? r[1].interface_id : 0, codec);
    check("the sound server's default last, shared mode only",
          r.size() > 2 ? (r[2].interface_id == server && !r[2].exclusive ? 1 : 0) : 0, 1);
    check("  rated at its mixer's 48 kHz", r.size() > 2 ? r[2].rate : 0, 48000);
    // the channels left out (both probed at two): a tie, and the first card listed, the codec, stays (Section 185.4)
    v[2].max_channels = v[5].max_channels = 2;
    r = rank_interfaces(v.data(), static_cast<uint32_t>(v.size()));
    check("channels alike: the codec first, listed first", r.size() > 0 ? r[0].interface_id : 0, codec);
}

// The rules one at a time.
static void check_rules() {
    std::printf("the rules one at a time\n");
    const uint32_t all = rates({44100, 48000, 88200, 96000, 176400, 192000, 352800, 384000});
    {   // rule 1: an output alone at 384 kHz below an input and an output at 44.1 kHz
        const std::vector<DeviceRecord> v = make({
            {DIR_RENDER, "hdmi", 1, all, formats({FMT_I32}), 8},
            {DIR_CAPTURE, "usb in", 2, rates({44100}), formats({FMT_I16}), 1},
            {DIR_RENDER, "usb out", 2, rates({44100}), formats({FMT_I16}), 2},
        });
        const std::vector<RankedInterface> r = rank_interfaces(v.data(), 3);
        check("rule 1: both directions before one", r[0].interface_id, 2);
    }
    {   // rule 2: shared mode only below exclusive, whatever its rate
        const std::vector<DeviceRecord> v = make({
            {DIR_CAPTURE, "shared in", 1, 0, 0, 0, false, false, 192000, 8, FMT_F32},
            {DIR_RENDER, "shared out", 1, 0, 0, 0, false, false, 192000, 8, FMT_F32},
            {DIR_CAPTURE, "excl in", 2, rates({44100}), formats({FMT_I16}), 1},
            {DIR_RENDER, "excl out", 2, rates({44100}), formats({FMT_I16}), 1},
        });
        const std::vector<RankedInterface> r = rank_interfaces(v.data(), 4);
        check("rule 2: exclusive before shared mode only", r[0].interface_id, 2);
    }
    {   // a pair with rates but none in common runs in shared mode only
        const std::vector<DeviceRecord> v = make({
            {DIR_CAPTURE, "in", 1, rates({48000}), formats({FMT_I24}), 2},
            {DIR_RENDER, "out", 1, rates({44100}), formats({FMT_I24}), 2},
        });
        const std::vector<RankedInterface> r = rank_interfaces(v.data(), 2);
        check("no common rate: shared mode only", r[0].exclusive ? 1 : 0, 0);
        check("  and no rate to fall back on", static_cast<double>(rank_rates(v.data(), r[0]).size()), 0);
    }
    {   // rules 3 to 5 in order: the rate before the bits, the bits before the channels, inputs before outputs
        const std::vector<DeviceRecord> v = make({
            {DIR_CAPTURE, "a in", 1, rates({96000}), formats({FMT_I16}), 2},
            {DIR_RENDER, "a out", 1, rates({96000}), formats({FMT_I16}), 2},
            {DIR_CAPTURE, "b in", 2, rates({48000}), formats({FMT_I32}), 8},
            {DIR_RENDER, "b out", 2, rates({48000}), formats({FMT_I32}), 8},
            {DIR_CAPTURE, "c in", 3, rates({96000}), formats({FMT_I24}), 2},
            {DIR_RENDER, "c out", 3, rates({96000}), formats({FMT_I24}), 2},
            {DIR_CAPTURE, "d in", 4, rates({96000}), formats({FMT_I24}), 4},
            {DIR_RENDER, "d out", 4, rates({96000}), formats({FMT_I24}), 2},
        });
        const std::vector<RankedInterface> r = rank_interfaces(v.data(), 8);
        check("rules 3 to 5: 96 kHz, 24 bits, four inputs first", r[0].interface_id, 4);
        check("  then 96 kHz, 24 bits, two inputs", r[1].interface_id, 3);
        check("  then 96 kHz, 16 bits", r[2].interface_id, 1);
        check("  then 48 kHz, whatever its bits and channels", r[3].interface_id, 2);
    }
    {   // rule 6: at a tie the ASIO driver, even against the system's default (rule 7 comes after)
        const std::vector<DeviceRecord> v = make({
            {DIR_CAPTURE, "sys in", 1, rates({48000}), formats({FMT_I32}), 2, true},
            {DIR_RENDER, "sys out", 1, rates({48000}), formats({FMT_I32}), 2, true},
            {DIR_CAPTURE, "asio:x", 2, rates({48000}), formats({FMT_I32}), 2, false, true},
            {DIR_RENDER, "asio:x", 2, rates({48000}), formats({FMT_I32}), 2, false, true},
        });
        const std::vector<RankedInterface> r = rank_interfaces(v.data(), 4);
        check("rule 6: at a tie the ASIO driver first", r[0].interface_id, 2);
    }
    {   // rule 6 decides ties only: a better system interface stays first
        const std::vector<DeviceRecord> v = make({
            {DIR_CAPTURE, "sys in", 1, rates({96000}), formats({FMT_I32}), 2},
            {DIR_RENDER, "sys out", 1, rates({96000}), formats({FMT_I32}), 2},
            {DIR_CAPTURE, "asio:x", 2, rates({48000}), formats({FMT_I32}), 2, false, true},
            {DIR_RENDER, "asio:x", 2, rates({48000}), formats({FMT_I32}), 2, false, true},
        });
        const std::vector<RankedInterface> r = rank_interfaces(v.data(), 4);
        check("rule 6 only at a tie: the faster system interface first", r[0].interface_id, 1);
    }
    {   // rule 7: the default, then the list's order
        const std::vector<DeviceRecord> v = make({
            {DIR_CAPTURE, "first in", 1, rates({48000}), formats({FMT_I24}), 2},
            {DIR_RENDER, "first out", 1, rates({48000}), formats({FMT_I24}), 2},
            {DIR_CAPTURE, "default in", 2, rates({48000}), formats({FMT_I24}), 2, true},
            {DIR_RENDER, "default out", 2, rates({48000}), formats({FMT_I24}), 2},
        });
        const std::vector<RankedInterface> r = rank_interfaces(v.data(), 4);
        check("rule 7: the default first at a tie", r[0].interface_id, 2);
    }
    {   // within an interface: its default endpoint, else the one with the highest rate
        const std::vector<DeviceRecord> v = make({
            {DIR_CAPTURE, "fast", 1, rates({192000}), formats({FMT_I24}), 2},
            {DIR_CAPTURE, "default", 1, rates({48000}), formats({FMT_I24}), 2, true},
            {DIR_RENDER, "slow", 1, rates({44100}), formats({FMT_I24}), 2},
            {DIR_RENDER, "fast out", 1, rates({48000, 96000}), formats({FMT_I24}), 2},
        });
        const std::vector<RankedInterface> r = rank_interfaces(v.data(), 4);
        check("within an interface: the default input", r[0].capture, 1);
        check("within an interface: else the output with the highest rate", r[0].render, 3);
        check("  at the rate both accept", r[0].rate, 48000);
    }
}

int main() {
    std::printf("device_rank_check: the rating of audio interfaces (framework_plan.md, Section 185)\n");
    check_formats_and_rates();
    check_windows();
    check_linux();
    check_rules();
    std::printf("%s: %d failed\n", g_failures == 0 ? "all passed" : "FAILED", g_failures);
    return g_failures == 0 ? 0 : 1;
}
