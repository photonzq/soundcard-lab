// The rating of interfaces on this computer's own devices (framework_plan.md, Section 185.14): the engine's probe at
// start (device_list_refresh: every endpoint's exclusive-mode formats asked of the driver, no stream opened) into a
// list of the tool's own, then each record with what the rating reads, the interfaces in the order rank_interfaces
// (device_rank.h) gives, and each record's place in the Settings dialog's lists. ASIO drivers are not listed: the
// engine describes them through its ASIO control thread. An endpoint another program holds in exclusive mode answers
// nothing and shows no rate.
//
// Usage: device_rank_tool
#include <cstdio>
#include <cstring>
#include <vector>

#if defined(_WIN32)
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#include <objbase.h>
#endif

#include "device_list.h"
#include "device_rank.h"

static const char* format_text(uint32_t bits) {
    static char text[96];
    static const char* const names[] = {"unknown", "int16", "int24", "int24-in-32", "int32", "float32"};
    text[0] = 0;
    for (uint32_t f = 1; f < 6; ++f)
        if (bits & (1u << f)) {
            if (text[0] != 0) std::strncat(text, ", ", sizeof(text) - std::strlen(text) - 1);
            std::strncat(text, names[f], sizeof(text) - std::strlen(text) - 1);
        }
    return text[0] != 0 ? text : "none";
}

static const char* rates_text(uint32_t bits) {
    static char text[128];
    text[0] = 0;
    for (uint32_t b = 0; b < 8; ++b)
        if (bits & (1u << b)) {
            char one[16];
            std::snprintf(one, sizeof(one), "%s%g", text[0] != 0 ? ", " : "", kDeviceRates[b] / 1000.0);
            std::strncat(text, one, sizeof(text) - std::strlen(text) - 1);
        }
    return text[0] != 0 ? text : "none";
}

int main() {
#if defined(_WIN32)
    CoInitializeEx(nullptr, COINIT_MULTITHREADED);
#endif
    std::vector<uint64_t> mem((device_list_bytes() + 7) / 8, 0);  // zero-filled and aligned for the header's counter
    void* base = mem.data();
    device_list_init(base);
    char err[256] = "";
    const int n = device_list_refresh(base, nullptr, nullptr, err, sizeof(err));
    if (n < 0) {
        std::printf("the device list could not be made: %s\n", err);
        return 1;
    }
    const DeviceRecord* recs = device_list_records(base);
    const uint32_t count = static_cast<uint32_t>(n);
    std::printf("%u endpoints, as the engine's probe at start finds them\n", count);
    for (uint32_t i = 0; i < count; ++i) {
        const DeviceRecord& r = recs[i];
        std::printf("[%u] %s \"%s\"%s, interface %u\n", i, r.direction == DIR_CAPTURE ? "input " : "output", r.name,
                    r.is_default ? " (default)" : "", r.interface_id);
        std::printf("      exclusive: rates %s kHz; formats %s; up to %u channels (of those tried)\n",
                    rates_text(r.exclusive_rates), format_text(r.format_bits), r.max_channels);
        std::printf("      shared mix: %u Hz, %u channels\n", r.mix_rate, r.mix_channels);
    }
    const std::vector<RankedInterface> ranked = rank_interfaces(recs, count);
    std::printf("\nthe interfaces, best first (framework_plan.md, Section 185.11)\n");
    for (size_t k = 0; k < ranked.size(); ++k) {
        const RankedInterface& r = ranked[k];
        std::printf("%zu. interface %u: input \"%s\", output \"%s\"\n", k + 1, r.interface_id,
                    r.capture >= 0 ? recs[r.capture].name : "(none)", r.render >= 0 ? recs[r.render].name : "(none)");
        std::printf("   %s, %s, %u Hz, %u bits, %u in and %u out channels%s\n",
                    r.capture >= 0 && r.render >= 0 ? "both directions" : "one direction",
                    r.asio ? "ASIO" : r.exclusive ? "exclusive" : "shared mode only", r.rate, r.bits, r.in_channels,
                    r.out_channels, r.is_default ? ", the system's default" : "");
        const std::vector<uint32_t> rates = rank_rates(recs, r);
        if (!rates.empty()) std::printf("   rates to open at, highest first: %s kHz\n", rates_text([&] {
            uint32_t bits = 0xFFu;
            if (r.capture >= 0) bits &= recs[r.capture].exclusive_rates;
            if (r.render >= 0) bits &= recs[r.render].exclusive_rates;
            return bits;
        }()));
    }
    const std::vector<int> order = rank_order(recs, count, ranked);
    for (uint32_t dir = 0; dir < 2; ++dir) {
        std::printf("\nthe Settings dialog's %s list:\n", dir == DIR_CAPTURE ? "input" : "output");
        for (int place = 0; place < static_cast<int>(count); ++place)
            for (uint32_t i = 0; i < count; ++i)
                if (recs[i].direction == dir && order[i] == place) std::printf("  %d. %s\n", place + 1, recs[i].name);
    }
    return 0;
}
