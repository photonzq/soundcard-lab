#include "test_source.h"

#include <chrono>
#include <cmath>
#include <thread>
#include <vector>

static const double kPi = 3.14159265358979323846;

// xorshift64* generator and a Box-Muller pair for Gaussian noise.
struct Rng {
    uint64_t s;
    bool have_spare;
    double spare;
};

static double rng_uniform(Rng* r) {  // (0, 1]
    r->s ^= r->s >> 12;
    r->s ^= r->s << 25;
    r->s ^= r->s >> 27;
    uint64_t v = r->s * 2685821657736338717ull;
    return (static_cast<double>(v >> 11) + 1.0) * (1.0 / 9007199254740992.0);
}

static double rng_gauss(Rng* r) {
    if (r->have_spare) {
        r->have_spare = false;
        return r->spare;
    }
    double u1 = rng_uniform(r), u2 = rng_uniform(r);
    double m = std::sqrt(-2.0 * std::log(u1));
    r->spare = m * std::sin(2.0 * kPi * u2);
    r->have_spare = true;
    return m * std::cos(2.0 * kPi * u2);
}

int test_source_run(const TestSourceConfig* cfg, Ingest* in, std::atomic<int>* stop) {
    if (cfg->sample_rate == 0 || cfg->channels == 0 || cfg->packet_frames == 0 ||
        cfg->packet_jitter >= cfg->packet_frames || in->format != FMT_F32 || in->channels != cfg->channels)
        return -1;
    const uint32_t ch = cfg->channels, largest = test_source_largest_packet(cfg);
    uint32_t stale_max = 0;
    for (uint32_t i = 0; i < cfg->n_faults; ++i)
        if (cfg->faults[i].kind == FAULT_STALE_BUFFER && cfg->faults[i].frames > stale_max) stale_max = cfg->faults[i].frames;
    std::vector<float> packet(size_t{largest > stale_max ? largest : stale_max} * ch);  // allocated before the loop
    uint64_t clock = 0;        // frames of real time: the device position runs ahead of it after a stale buffer
    uint64_t stale_total = 0;  // stale frames the device position has counted
    Rng rng = {cfg->seed ? cfg->seed : 0x9E3779B97F4A7C15ull, false, 0.0};
    uint64_t position = 0;    // device position of the next packet
    uint64_t produced = 0;    // device frames produced
    uint32_t next_fault = 0;  // faults are applied in order of position
    const auto t0 = std::chrono::steady_clock::now();

    while ((cfg->total_frames == 0 || produced < cfg->total_frames) &&
           (stop == nullptr || stop->load(std::memory_order_relaxed) == 0)) {
        uint32_t frames = cfg->packet_frames;
        if (cfg->packet_jitter > 0) {
            uint32_t span = 2 * cfg->packet_jitter + 1;
            frames = cfg->packet_frames - cfg->packet_jitter + static_cast<uint32_t>(rng_uniform(&rng) * span) % span;
        }
        uint32_t flags = 0;
        bool repeat = false;
        uint32_t stale = 0, lost = 0;
        int64_t stamp_offset = 0;  // frames
        while (next_fault < cfg->n_faults && cfg->faults[next_fault].at_position <= position) {
            const TestFault* f = &cfg->faults[next_fault++];
            if (f->kind == FAULT_GAP) position += f->frames;
            if (f->kind == FAULT_POSITION_BACK) position = position > f->frames ? position - f->frames : 0;
            if (f->kind == FAULT_DISCONTINUITY) flags |= BLK_DISCONTINUITY;
            if (f->kind == FAULT_SILENT) flags |= BLK_SILENT;
            if (f->kind == FAULT_REPEAT) repeat = true;
            if (f->kind == FAULT_STALE_BUFFER) {
                stale = f->frames;
                lost = f->lost;
            }
            if (f->kind == FAULT_STAMP_OFFSET)
                stamp_offset = f->lost == 1 ? -static_cast<int64_t>(f->frames) : static_cast<int64_t>(f->frames);
        }
        // The signal is a function of the device position without the stale frames, so it stays phase-continuous
        // across injected gaps and lost frames.
        for (uint32_t i = 0; i < frames; ++i) {
            double t = static_cast<double>(position - stale_total + i) / cfg->sample_rate;
            for (uint32_t c = 0; c < ch; ++c) {
                double v = 0.0;
                for (uint32_t k = 0; k < cfg->n_tones; ++k)
                    v += cfg->tones[k].amplitude * std::sin(2.0 * kPi * cfg->tones[k].freq_hz * t + c * kPi / 4);
                if (cfg->noise_rms > 0) v += cfg->noise_rms * rng_gauss(&rng);
                packet[size_t{i} * ch + c] = static_cast<float>(v);
            }
        }
        uint64_t qpc = cfg->qpc_base_100ns + static_cast<uint64_t>(static_cast<double>(clock) * 1e7 / cfg->sample_rate);
        if (stamp_offset != 0)
            qpc = static_cast<uint64_t>(static_cast<int64_t>(qpc) +
                                        static_cast<int64_t>(static_cast<double>(stamp_offset) * 1e7 / cfg->sample_rate));
        uint64_t reported = position;
        if (cfg->position_jitter > 0) {
            uint32_t span = 2 * cfg->position_jitter + 1;
            int64_t j = static_cast<int64_t>(static_cast<uint32_t>(rng_uniform(&rng) * span) % span) -
                        static_cast<int64_t>(cfg->position_jitter);
            reported = (j < 0 && position < static_cast<uint64_t>(-j)) ? 0 : position + j;
        }
        ingest_packet(in, packet.data(), frames, reported, qpc, flags);
        if (repeat) ingest_packet(in, packet.data(), frames, reported + frames, qpc + 2000, flags);
        if (stale > 0) {  // stale frames after the lost ones, a time stamp 0.12 ms later; the position counts both
            ingest_packet(in, packet.data(), stale, reported + frames + lost, qpc + 1200, flags);
            position += stale + lost;
            clock += lost;
            stale_total += stale;
        }
        position += frames;
        clock += frames;
        produced += frames;
        if (cfg->real_time) {
            auto due = t0 + std::chrono::duration<double>(static_cast<double>(produced) / cfg->sample_rate);
            std::this_thread::sleep_until(due);
        }
    }
    return 0;
}
