// One frequency-response measurement. A worker reads the rings without blocking capture, render or live analysis.
#pragma once

#include <array>
#include <atomic>
#include <thread>
#include <vector>

#include "gen_commands.h"
#include "output.h"
#include "results_layout.h"
#include "shm_layout.h"

enum FraRunState : uint32_t {
    FRA_IDLE, FRA_ALIGNING, FRA_MEASURING, FRA_COMPLETE, FRA_CANCELLED, FRA_FAILED, FRA_ANALYZING
};

struct FraSettings {
    double low_hz, high_hz, level_dbfs, settle_s, dwell_s;
    int64_t points, output, response, reference;  // zero-based channels; reference -1 uses the generator
    bool normalize, swept;
    double sweep_s, tail_s;
    uint32_t excitation; // 0 log, 1 linear, 2 white, 3 pink, 4 MLS, 5 speech-shaped, 6 external
    uint32_t order;
    double trigger_level;
    uint32_t output_mask;  // the outputs the excitation plays on (0: `output` alone); `output` is its lowest channel,
                           // whose rendered samples are the reference (interfaces.md, Section 8.5)
};

struct FraRun {
    std::thread worker;
    std::atomic<bool> stop{false};
    const std::atomic<uint64_t>* urgent_stop = nullptr;
    uint64_t stop_generation = 0;
    std::atomic<FraRunState> state{FRA_IDLE};
    std::atomic<uint32_t> done{0};
    uint64_t id = 0;
    uint32_t total = 0;
    uint32_t output_mask = 0;  // the excitation's outputs: clipping is judged on these channels only
    bool filtered_input = false;  // measured on the filtered input stream (input_filter.h): the result is flagged
    const char* message = "";
    FraResultInfo info = {};
    ImpulseResultInfo impulse_info = {};
    std::vector<float> impulse;
    uint64_t first = 0, end = 0;
    uint32_t rate = 0, points = 0;
    std::array<std::array<float, kFraMaxPoints>, kFraRows> rows = {};
};

inline bool fra_active(const FraRun& run) {
    const FraRunState state = run.state.load(std::memory_order_acquire);
    return state == FRA_ALIGNING || state == FRA_MEASURING || state == FRA_ANALYZING;
}

// The command thread owns the worker's lifetime and publishes its results after joining. Stop and join before
// closing either stream. The staging generator must be empty. The excitation plays through the filter of the FRA's
// slot in `filters` (gen_filter.h; null: none), which nothing divides out (interfaces.md, Section 25).
const char* fra_start(FraRun& run, const FraSettings& cfg, Generator& staging, GenCommandQueue& queue,
                      StreamViews& input, StreamViews& output, const OutputCounters& counters, double limit,
                      uint64_t search_frames, const GfBank* filters = nullptr);
void fra_cancel(FraRun& run, GenCommandQueue* queue);
const char* fra_start_external(FraRun& run, const FraSettings& cfg, StreamViews& input);
void fra_poll(FraRun& run, GenCommandQueue* queue, void* results);
