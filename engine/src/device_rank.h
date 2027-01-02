// The rating of audio interfaces (framework_plan.md, Sections 185.10 to 185.13; interfaces.md, Section 17.6): the
// device list's records (device_list.h) grouped into interfaces by their interface_id and ranked from what the
// engine's probe at start already found, nothing measured. The engine opens the first at start when nothing names a
// device (apps/engine_main.cpp); the gateway orders the Settings dialog's lists by it (gateway/src/gw_core.cpp).
// Header-only, so that both take the same rules.
//
// Two interfaces are compared in this order (Section 185.11):
//   1. one with an input and an output above one with a single direction;
//   2. one that opens in exclusive mode or through an ASIO driver above one that can only run in shared mode (the
//      sound server's PCM "default" on Linux, a Windows endpoint that accepts no exclusive format, a pair of
//      endpoints with no exclusive rate in common);
//   3. the highest rate both directions accept in exclusive mode (shared only: the lower of the mixers' rates);
//   4. the most bits per sample both directions accept (int32 32; int24, int24-in-32 and float32 24; int16 16);
//   5. the most input channels, then the most output channels, as far as the probe tried them;
//   6. an ASIO driver above the system's interface, only when 1 to 5 tie (the user's "slightly higher score");
//   7. the system's default, and last the order of the list.
// Within an interface, each direction takes the system's default endpoint where it is among them, else the one that
// accepts the highest rate in exclusive mode, else the first listed (Section 185.3).
#pragma once

#include <algorithm>
#include <cstdint>
#include <vector>

#include "device_list.h"
#include "sample.h"
#include "shm_layout.h"  // DIR_CAPTURE, DIR_RENDER

struct RankedInterface {
    uint32_t interface_id = 0;
    int capture = -1;        // the record of the input endpoint it opens, or -1 (none in the interface)
    int render = -1;         // the record of the output endpoint, or -1
    bool asio = false;       // an ASIO driver, which serves both directions
    bool exclusive = false;  // opens in exclusive mode or on its driver; false: in shared mode only
    uint32_t rate = 0;       // rule 3's rate (Hz; 0: none known)
    uint32_t bits = 0;       // rule 4's bits (0: none known)
    uint32_t in_channels = 0, out_channels = 0;
    bool is_default = false;
    int first = 0;           // the interface's first record in the list
};

// The bits of one SampleFormat, as rule 4 counts them.
inline uint32_t rank_bits_of_format(uint32_t f) {
    switch (f) {
    case FMT_I32: return 32;
    case FMT_I24:
    case FMT_I24_IN_32:
    case FMT_F32: return 24;
    case FMT_I16: return 16;
    default: return 0;
    }
}

// The most bits among the formats of a record's format_bits.
inline uint32_t rank_bits(uint32_t format_bits) {
    uint32_t most = 0;
    for (uint32_t f = 0; f < 32; ++f)
        if (format_bits & (1u << f)) most = std::max(most, rank_bits_of_format(f));
    return most;
}

// The highest rate among the bits of kDeviceRates (0: none).
inline uint32_t rank_top_rate(uint32_t rate_bits) {
    for (int b = 7; b >= 0; --b)
        if (rate_bits & (1u << b)) return kDeviceRates[b];
    return 0;
}

// The rates of the bits, highest first.
inline std::vector<uint32_t> rank_rates_of(uint32_t rate_bits) {
    std::vector<uint32_t> rates;
    for (int b = 7; b >= 0; --b)
        if (rate_bits & (1u << b)) rates.push_back(kDeviceRates[b]);
    return rates;
}

// The rates an interface can open at in exclusive mode or on its driver, highest first: those both directions
// accept (the driver's own for an ASIO driver); none for one that runs in shared mode only.
inline std::vector<uint32_t> rank_rates(const DeviceRecord* recs, const RankedInterface& r) {
    if (!r.exclusive) return {};
    uint32_t bits = 0xFFu;
    if (r.capture >= 0) bits &= recs[r.capture].exclusive_rates;
    if (r.render >= 0) bits &= recs[r.render].exclusive_rates;
    return rank_rates_of(bits);
}

// The endpoint of a direction that an interface opens: its default, else the one with the highest exclusive rate,
// else the first listed; -1 when it has none of that direction.
inline int rank_endpoint(const DeviceRecord* recs, uint32_t n, uint32_t interface_id, uint32_t direction) {
    int best = -1;
    for (uint32_t i = 0; i < n; ++i) {
        const DeviceRecord& r = recs[i];
        if (r.interface_id != interface_id || r.direction != direction) continue;
        if (best < 0) {
            best = static_cast<int>(i);
            continue;
        }
        const DeviceRecord& b = recs[best];
        if (r.is_default != b.is_default) {
            if (r.is_default) best = static_cast<int>(i);
            continue;
        }
        if (rank_top_rate(r.exclusive_rates) > rank_top_rate(b.exclusive_rates)) best = static_cast<int>(i);
    }
    return best;
}

// Whether a ranks before b by rules 1 to 7.
inline bool rank_before(const RankedInterface& a, const RankedInterface& b) {
    const bool a_both = a.capture >= 0 && a.render >= 0, b_both = b.capture >= 0 && b.render >= 0;
    if (a_both != b_both) return a_both;
    if (a.exclusive != b.exclusive) return a.exclusive;
    if (a.rate != b.rate) return a.rate > b.rate;
    if (a.bits != b.bits) return a.bits > b.bits;
    if (a.in_channels != b.in_channels) return a.in_channels > b.in_channels;
    if (a.out_channels != b.out_channels) return a.out_channels > b.out_channels;
    if (a.asio != b.asio) return a.asio;
    if (a.is_default != b.is_default) return a.is_default;
    return a.first < b.first;
}

// The interfaces of the list, best first.
inline std::vector<RankedInterface> rank_interfaces(const DeviceRecord* recs, uint32_t n) {
    std::vector<RankedInterface> out;
    for (uint32_t i = 0; i < n; ++i) {
        const uint32_t id = recs[i].interface_id;
        if (id == 0) continue;
        bool seen = false;
        for (const RankedInterface& r : out) seen = seen || r.interface_id == id;
        if (seen) continue;
        RankedInterface r;
        r.interface_id = id;
        r.first = static_cast<int>(i);
        r.capture = rank_endpoint(recs, n, id, DIR_CAPTURE);
        r.render = rank_endpoint(recs, n, id, DIR_RENDER);
        r.asio = recs[i].backend == DEVICE_BACKEND_ASIO;
        const DeviceRecord* c = r.capture >= 0 ? &recs[r.capture] : nullptr;
        const DeviceRecord* o = r.render >= 0 ? &recs[r.render] : nullptr;
        uint32_t rate_bits = 0xFFu;
        if (c) rate_bits &= c->exclusive_rates;
        if (o) rate_bits &= o->exclusive_rates;
        r.exclusive = r.asio || ((c || o) && rate_bits != 0);
        if (r.exclusive) {
            r.rate = rank_top_rate(rate_bits);
            if (r.rate == 0 && r.asio) r.rate = recs[i].mix_rate;  // a driver that lists no rate: the one it runs at
            r.bits = 0xFFFFFFFFu;
            if (c) r.bits = std::min(r.bits, rank_bits(c->format_bits));
            if (o) r.bits = std::min(r.bits, rank_bits(o->format_bits));
            r.in_channels = c ? c->max_channels : 0;
            r.out_channels = o ? o->max_channels : 0;
        } else {  // shared mode only: the mixers' formats
            r.rate = 0xFFFFFFFFu;
            if (c) r.rate = std::min(r.rate, c->mix_rate);
            if (o) r.rate = std::min(r.rate, o->mix_rate);
            r.bits = 0xFFFFFFFFu;
            if (c) r.bits = std::min(r.bits, rank_bits_of_format(c->mix_format));
            if (o) r.bits = std::min(r.bits, rank_bits_of_format(o->mix_format));
            r.in_channels = c ? c->mix_channels : 0;
            r.out_channels = o ? o->mix_channels : 0;
        }
        if (r.rate == 0xFFFFFFFFu) r.rate = 0;
        if (r.bits == 0xFFFFFFFFu) r.bits = 0;
        r.is_default = (c && c->is_default) || (o && o->is_default);
        out.push_back(r);
    }
    std::stable_sort(out.begin(), out.end(), rank_before);
    return out;
}

// Each record's place in its direction's list when the lists are ordered by the rating (from 0): the interfaces best
// first, within one its chosen endpoint first, then the rest in the order of the list.
inline std::vector<int> rank_order(const DeviceRecord* recs, uint32_t n, const std::vector<RankedInterface>& ranked) {
    struct Key {
        size_t rank;
        int chosen;
        uint32_t index;
    };
    std::vector<Key> keys(n);
    for (uint32_t i = 0; i < n; ++i) {
        size_t k = ranked.size();
        for (size_t j = 0; j < ranked.size(); ++j)
            if (ranked[j].interface_id == recs[i].interface_id && recs[i].interface_id != 0) k = j;
        const bool chosen = k < ranked.size() && (ranked[k].capture == static_cast<int>(i) ||
                                                  ranked[k].render == static_cast<int>(i));
        keys[i] = Key{k, chosen ? 0 : 1, i};
    }
    std::vector<int> place(n, 0);
    for (uint32_t dir = 0; dir < 2; ++dir) {
        std::vector<uint32_t> idx;
        for (uint32_t i = 0; i < n; ++i)
            if (recs[i].direction == dir) idx.push_back(i);
        std::stable_sort(idx.begin(), idx.end(), [&](uint32_t a, uint32_t b) {
            if (keys[a].rank != keys[b].rank) return keys[a].rank < keys[b].rank;
            if (keys[a].chosen != keys[b].chosen) return keys[a].chosen < keys[b].chosen;
            return keys[a].index < keys[b].index;
        });
        for (size_t p = 0; p < idx.size(); ++p) place[idx[p]] = static_cast<int>(p);
    }
    return place;
}
