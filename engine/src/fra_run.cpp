#include "fra_run.h"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <limits>
#include <memory>
#include <new>
#include <stdexcept>
#include <vector>

#include "fra.h"
#include "harmonics.h"
#include "xcorr.h"

namespace {
using Clock = std::chrono::steady_clock;
using namespace std::chrono_literals;

constexpr double kAnchorHz = 1000.0;
constexpr double kPi = 3.14159265358979323846;
constexpr float kMissing = std::numeric_limits<float>::quiet_NaN();
constexpr uint64_t kMaxSweepRecord = 1u << 20;

struct StepPlan {
    StepSchedule steps;
    int anchor = -1;
    bool hide_anchor = false;
};

struct SweepPlan {
    uint64_t frames, tail, before, record;
    uint32_t fft_length;
};

bool stopped(const FraRun& run) {
    return run.stop.load(std::memory_order_relaxed) ||
           (run.urgent_stop && run.urgent_stop->load(std::memory_order_acquire) != run.stop_generation);
}

// The FRA's texts reach the gateway as a command's reply (the refusals of fra_start and fra_start_external, and
// run.message with the status), which holds at most 31 characters (CommandRecord.reply, 32 bytes; interfaces.md,
// Section 8.3): each is a literal passed through fit(), which refuses a longer one when the engine is compiled, and
// each names one cause. The engine's console prints the request under a refused start (engine_main.cpp).
template <size_t N>
constexpr const char* fit(const char (&text)[N]) {
    static_assert(N <= 32, "an FRA reply holds at most 31 characters");
    return text;
}

void finish_with(FraRun& run, FraRunState state, const char* message) {
    if (stopped(run)) {
        state = FRA_CANCELLED;
        message = fit("Measurement cancelled.");
    }
    run.message = message;
    run.state.store(state, std::memory_order_release);
}

template <size_t N>
void finish(FraRun& run, FraRunState state, const char (&message)[N]) {
    finish_with(run, state, fit(message));
}

// Copy an exact interval and check the overlapping block metadata. The rings need only retain the pilot search
// and an individual step, even when the complete sweep is longer than either ring.
bool read_window(const FraRun& run, const StreamViews& stream, uint64_t first, uint64_t frames,
                 std::vector<float>& samples, std::vector<BlockRecord>& blocks) {
    const uint64_t end = first + frames;
    const uint64_t largest = stream.hdr->largest_write_frames;
    if (frames > stream.ring.capacity - largest) return false;
    const uint64_t written = ring_write_count(&stream.ring);
    const double remaining = end > written ? static_cast<double>(end - written) / stream.hdr->sample_rate : 0;
    const auto deadline = Clock::now() + std::chrono::duration<double>(remaining + 3.0);
    while (ring_write_count(&stream.ring) < end) {
        if (stopped(run) || Clock::now() >= deadline) return false;
        std::this_thread::sleep_for(4ms);
    }
    if (stopped(run)) return false;
    samples.resize(frames * stream.ring.channels);
    const LossyCopy copy = ring_copy_lossy(&stream.ring, first, frames, largest, samples.data());
    if (copy.first_index != first || copy.frames != frames) return false;
    blocks.resize(stream.blocks.capacity);
    bool complete = false;
    const uint64_t n = blocks_copy_since(&stream.blocks, first, blocks.data(), blocks.size(), &complete);
    if (!complete) return false;
    for (uint64_t j = 0; j < n; ++j) {
        const BlockRecord& b = blocks[j];
        if (b.first_index >= end) break;
        if (b.first_index + b.frames <= first) continue;
        if (b.flags & (BLK_GAP | BLK_DISCONTINUITY | BLK_SESSION_START)) return false;
    }
    blocks.resize(n);
    return true;
}

// The outputs the excitation plays on: the mask, or the one output channel when no mask is given.
uint32_t fra_output_mask(const FraSettings& cfg) {
    return cfg.output_mask ? cfg.output_mask : (cfg.output >= 0 && cfg.output < 32 ? 1u << cfg.output : 0u);
}

bool clipped(const std::vector<float>& data, uint32_t stride, uint32_t channel) {
    for (size_t i = channel; i < data.size(); i += stride)
        if (!(std::abs(data[i]) < 0.99999f)) return true;
    return false;
}

uint64_t await_output(FraRun& run, const GenCommandQueue& queue) {
    const auto deadline = Clock::now() + 3s;
    while (queue.fra_ticket.load(std::memory_order_acquire) != run.id) {
        if (stopped(run) || Clock::now() >= deadline) {
            finish(run, FRA_FAILED, "The output did not start.");
            return UINT64_MAX;
        }
        std::this_thread::sleep_for(4ms);
    }
    const uint64_t start = queue.fra_start.load(std::memory_order_relaxed);
    if (start == UINT64_MAX) {
        finish(run, FRA_FAILED, "The generator could not start.");
    }
    return start;
}

void run_steps(FraRun& run, const StepPlan& plan, const GenCommandQueue& queue,
               const StreamViews& input, const StreamViews& output, const OutputCounters& counters,
               uint64_t capture_start, uint64_t search, uint64_t underruns, uint64_t limited, double amplitude) {
    const uint64_t start = await_output(run, queue);
    if (start == UINT64_MAX) return;

    const StepSchedule& s = plan.steps;
    std::vector<float> captured, rendered;
    std::vector<BlockRecord> blocks;
    if (!read_window(run, output, start, s.pilot, rendered, blocks) ||
        !read_window(run, input, capture_start, s.pilot + search, captured, blocks)) {
        finish(run, FRA_FAILED, "Alignment recording incomplete.");
        return;
    }

    const uint32_t in_ch = input.ring.channels, out_ch = output.ring.channels;
    const auto& info = run.info;
    const uint32_t alignment_channel = info.reference_channel >= 0
        ? static_cast<uint32_t>(info.reference_channel) : info.response_channel;
    std::vector<float> pilot(s.pilot), received(s.pilot + search);
    for (size_t i = 0; i < pilot.size(); ++i) pilot[i] = rendered[i * out_ch + info.output_channel];
    for (size_t i = 0; i < received.size(); ++i) received[i] = captured[i * in_ch + alignment_channel];
    const auto delay = estimate_delay(pilot.data(), pilot.size(), received.data(), received.size(), 0, search);
    if (!delay.ok || !(delay.quality >= 0.02) || delay.lag <= 0 || delay.lag >= static_cast<double>(search)) {
        finish(run, FRA_FAILED, "No alignment signal found.");
        return;
    }
    const double pilot_position = static_cast<double>(capture_start) + delay.lag;
    const uint64_t pilot_index = capture_start + static_cast<uint64_t>(std::llround(delay.lag));
    const double residual = pilot_position - static_cast<double>(pilot_index);
    run.info.offset_frames = pilot_position - static_cast<double>(start);
    run.state.store(FRA_MEASURING, std::memory_order_release);

    std::array<std::complex<double>, kFraMaxPoints + 1> h1{}, h2{};
    std::array<double, kFraMaxPoints + 1> coherence{};
    std::array<double, kFraMaxPoints + 1> thd_dbc{}, h2_dbc{}, h3_dbc{}, h4_dbc{};
    thd_dbc.fill(kMissing);
    h2_dbc.fill(kMissing);
    h3_dbc.fill(kMissing);
    h4_dbc.fill(kMissing);
    std::array<bool, kFraMaxPoints + 1> valid{};
    run.first = pilot_index + s.prelude + s.settle;
    for (uint32_t k = 0; k < s.n; ++k) {
        if (stopped(run)) {
            finish(run, FRA_CANCELLED, "Measurement cancelled.");
            return;
        }
        const uint64_t step = s.prelude + k * s.length;
        const uint64_t window = pilot_index + step + s.settle;
        if (counters.underruns.load(std::memory_order_relaxed) != underruns) {
            finish(run, FRA_FAILED, "Output stream interrupted.");
            return;
        }
        if (output_clipped_on(counters, run.output_mask) != limited) {
            finish(run, FRA_FAILED, "Output reached its level limit.");
            return;
        }
        if (!read_window(run, input, window, s.dwell, captured, blocks)) {
            finish(run, FRA_FAILED, "Input stream interrupted.");
            return;
        }
        if (clipped(captured, in_ch, info.response_channel) ||
            (info.reference_channel >= 0 && clipped(captured, in_ch, alignment_channel))) {
            finish(run, FRA_FAILED, "Input clipped: lower the level.");
            return;
        }
        const float* y = captured.data() + info.response_channel;
        // Harmonics 2 to 10, those below 0.49 fs (the shared demodulator, harmonics.h, decides which): THD counts all
        // of them, and rows 7 to 9 keep harmonics 2 to 4, missing where a harmonic was not read.
        const uint32_t n_harm = kHarmonicsMax;
        const auto to_dbc = [](double r) { return 20.0 * std::log10(std::max(r, 1e-10)); };
        const auto keep_harmonics = [&](const SteppedPoint& p) {
            if (p.harmonics < 2) return;
            thd_dbc[k] = to_dbc(p.thd);
            h2_dbc[k] = to_dbc(p.harmonic[0]);
            if (p.harmonics >= 3) h3_dbc[k] = to_dbc(p.harmonic[1]);
            if (p.harmonics >= 4) h4_dbc[k] = to_dbc(p.harmonic[2]);
        };
        if (info.reference_channel >= 0) {
            SteppedPair point;
            valid[k] = fra_stepped_pair(captured.data() + alignment_channel, y, in_ch, s.dwell, s.step[k], &point);
            if (valid[k]) {
                h1[k] = point.h1;
                h2[k] = point.h2;
                coherence[k] = point.coherence;
                SteppedPoint dist;
                if (fra_stepped_point(nullptr, 0, y, in_ch, 0, s.dwell, 0, 0, s.step[k], amplitude, 0, s.dwell, n_harm,
                                      &dist) && dist.y_amplitude > 1e-6)
                    keep_harmonics(dist);
            }
        } else {
            SteppedPoint point;
            // The copied window starts s.settle frames after this tone's phase reset.
            valid[k] = fra_stepped_point(nullptr, 0, y, in_ch, s.settle, s.dwell, 0, 0, s.step[k], amplitude,
                                         s.settle, s.dwell, n_harm, &point) && point.y_amplitude > 1e-6;
            if (valid[k]) {
                h1[k] = std::complex<double>(point.h_re, point.h_im) *
                        std::polar(1.0, 2.0 * kPi * s.freq[k] * residual / run.rate);
                keep_harmonics(point);
            }
        }
        run.end = window + s.dwell;
        run.done.store(k + 1, std::memory_order_relaxed);
    }

    if (counters.underruns.load(std::memory_order_relaxed) != underruns) {
        finish(run, FRA_FAILED, "Output stream interrupted.");
        return;
    }
    if (output_clipped_on(counters, run.output_mask) != limited) {
        finish(run, FRA_FAILED, "Output reached its level limit.");
        return;
    }
    if (plan.anchor >= 0 && !valid[plan.anchor]) {
        finish(run, FRA_FAILED, "The 1 kHz point was too weak.");
        return;
    }
    const auto norm = plan.anchor >= 0 ? h1[plan.anchor] : std::complex<double>(1.0, 0.0);
    const auto db = [](std::complex<double> h) { return static_cast<float>(20.0 * std::log10(std::abs(h))); };
    const auto deg = [](std::complex<double> h) { return static_cast<float>(std::arg(h) * 180.0 / kPi); };
    uint32_t usable = 0;
    for (uint32_t k = 0; k < s.n; ++k) {
        if (plan.hide_anchor && static_cast<int>(k) == plan.anchor) continue;
        const size_t col = run.points++;
        const bool pair = info.reference_channel >= 0 && valid[k];
        const auto h = valid[k] ? h1[k] / norm : std::complex<double>{};
        run.rows[0][col] = static_cast<float>(s.freq[k]);
        run.rows[1][col] = valid[k] ? db(h) : kMissing;
        run.rows[2][col] = valid[k] ? deg(h) : kMissing;
        run.rows[3][col] = pair ? db(h2[k]) : kMissing;
        run.rows[4][col] = pair ? deg(h2[k]) : kMissing;
        run.rows[5][col] = pair ? static_cast<float>(coherence[k]) : kMissing;
        run.rows[6][col] = valid[k] ? static_cast<float>(thd_dbc[k]) : kMissing;
        run.rows[7][col] = valid[k] ? static_cast<float>(h2_dbc[k]) : kMissing;
        run.rows[8][col] = valid[k] ? static_cast<float>(h3_dbc[k]) : kMissing;
        run.rows[9][col] = valid[k] ? static_cast<float>(h4_dbc[k]) : kMissing;
        usable += valid[k] ? 1u : 0u;
    }
    if (usable == 0) {
        finish(run, FRA_FAILED, "No usable response detected.");
        return;
    }
    finish(run, FRA_COMPLETE, "Measurement complete.");
}

// Map a rendered frame to the capture time line by comparing the clocks at their nearest valid timestamps.
int64_t capture_origin(const std::vector<BlockRecord>& input, const BlockRecord& output, uint64_t out_frame,
                       uint32_t rate) {
    const BlockRecord* nearest = nullptr;
    uint64_t distance = UINT64_MAX;
    for (const auto& block : input) {
        if (!block.qpc_100ns || !block.frames || (block.flags & (BLK_TIMESTAMP_ERROR | BLK_GAP))) continue;
        const uint64_t difference = block.qpc_100ns < output.qpc_100ns
            ? output.qpc_100ns - block.qpc_100ns : block.qpc_100ns - output.qpc_100ns;
        if (difference < distance) {
            nearest = &block;
            distance = difference;
        }
    }
    if (nearest == nullptr) return -1;
    const double elapsed = output.qpc_100ns >= nearest->qpc_100ns
        ? static_cast<double>(distance) : -static_cast<double>(distance);
    return static_cast<int64_t>(nearest->first_index) + std::llround(elapsed * (rate / 1e7)) +
           static_cast<int64_t>(out_frame) - static_cast<int64_t>(output.device_position);
}

bool has_signal(const std::vector<float>& data) {
    return std::any_of(data.begin(), data.end(), [](float value) { return std::abs(value) > 1e-6f; });
}

void run_sweep(FraRun& run, const SweepPlan& plan, const GenCommandQueue& queue,
               const StreamViews& input, const StreamViews& output, const OutputCounters& counters,
               uint64_t capture_start, uint64_t search, uint64_t underruns, uint64_t limited) {
    const uint64_t start = await_output(run, queue);
    if (start == UINT64_MAX) return;
    run.state.store(FRA_MEASURING, std::memory_order_release);

    std::vector<float> rendered, captured;
    std::vector<BlockRecord> blocks;
    if (!read_window(run, output, start, plan.frames, rendered, blocks)) {
        finish(run, FRA_FAILED, "Rendered sweep incomplete.");
        return;
    }
    BlockRecord render_clock = {};
    for (const auto& block : blocks) {
        if (block.qpc_100ns && block.frames && !(block.flags & (BLK_TIMESTAMP_ERROR | BLK_GAP))) {
            render_clock = block;
            break;
        }
    }
    run.done.store(1, std::memory_order_relaxed);
    if (!read_window(run, input, capture_start, plan.record, captured, blocks)) {
        finish(run, FRA_FAILED, "Sweep recording incomplete.");
        return;
    }
    if (counters.underruns.load(std::memory_order_relaxed) != underruns) {
        finish(run, FRA_FAILED, "Output stream interrupted.");
        return;
    }
    if (output_clipped_on(counters, run.output_mask) != limited) {
        finish(run, FRA_FAILED, "Output reached its level limit.");
        return;
    }

    const auto& info = run.impulse_info;
    const uint32_t in_ch = input.ring.channels, out_ch = output.ring.channels;
    const bool recorded = info.reference_channel >= 0;
    if (clipped(captured, in_ch, info.response_channel) ||
        (recorded && clipped(captured, in_ch, static_cast<uint32_t>(info.reference_channel)))) {
        finish(run, FRA_FAILED, "Input clipped: lower the level.");
        return;
    }
    std::vector<float> reference(plan.record, 0.0f), response(plan.record);
    for (size_t i = 0; i < plan.record; ++i) response[i] = captured[i * in_ch + info.response_channel];
    if (recorded) {
        for (size_t i = 0; i < plan.record; ++i) reference[i] = captured[i * in_ch + info.reference_channel];
    } else {
        const int64_t origin = render_clock.qpc_100ns ? capture_origin(blocks, render_clock, start, run.rate) : -1;
        const int64_t insertion = origin - static_cast<int64_t>(capture_start);
        if (insertion < 0 || static_cast<uint64_t>(insertion) + plan.frames > plan.record) {
            finish(run, FRA_FAILED, "Could not align the sweep.");
            return;
        }
        // With a filter on the FRA's slot the reference is the excitation without it (fra_start), so that the run
        // measures the filter times the device; otherwise the rendered output, as it was.
        const bool unfiltered = run.excitation.size() >= plan.frames;
        for (size_t i = 0; i < plan.frames; ++i)
            reference[insertion + i] = unfiltered ? run.excitation[i] : rendered[i * out_ch + info.output_channel];
    }
    std::vector<float>().swap(run.excitation);  // not needed any more
    if (!has_signal(reference)) {
        finish(run, FRA_FAILED, "The reference was too weak.");
        return;
    }
    if (!has_signal(response)) {
        finish(run, FRA_FAILED, "The response was too weak.");
        return;
    }
    run.done.store(2, std::memory_order_relaxed);
    run.state.store(FRA_ANALYZING, std::memory_order_release);

    std::vector<double> circular(plan.fft_length);
    if (!fra_sweep_deconvolve(reference.data(), response.data(), static_cast<uint32_t>(plan.record), run.rate,
                               info.low_hz, info.high_hz, plan.fft_length, circular.data(),
                               [](void* context) { return stopped(*static_cast<FraRun*>(context)); }, &run)) {
        finish(run, FRA_FAILED, "Could not deconvolve the sweep.");
        return;
    }
    const auto before = static_cast<int64_t>(plan.before);
    const auto after = static_cast<int64_t>(search + plan.tail);
    run.impulse.resize(static_cast<size_t>(before + after));
    double peak = 0.0;
    for (int64_t frame = -before; frame < after; ++frame) {
        const double sample = circular[(frame + plan.fft_length) % plan.fft_length];
        run.impulse[frame + before] = static_cast<float>(sample);
        if (std::abs(sample) > peak) {
            run.impulse_info.peak_frame = frame;
            peak = std::abs(sample);
        }
    }
    if (!(peak > 0.0)) {
        finish(run, FRA_FAILED, "No finite impulse response.");
        return;
    }
    run.impulse_info.first_frame = -before;
    run.first = capture_start;
    run.end = capture_start + plan.record;
    run.done.store(3, std::memory_order_relaxed);
    finish(run, FRA_COMPLETE, "Measurement complete.");
}

void silence(GenCommandQueue* queue) {
    if (queue == nullptr) return;
    GenCommand stop = {};
    stop.kind = GC_FRA_STOP;
    gen_commands_post(queue, &stop);
}

void run_external(FraRun& run, const StreamViews& input, double level, double wait_s, uint64_t before,
                   uint64_t tail) {
    const auto deadline = Clock::now() + std::chrono::duration<double>(wait_s);
    const auto& info = run.impulse_info;
    const uint32_t channels = input.ring.channels;
    const uint32_t trigger = info.reference_channel >= 0 ? info.reference_channel : info.response_channel;
    uint64_t cursor = ring_write_count(&input.ring);
    const uint64_t chunk = std::max(1u, run.rate / 100);
    bool armed = false;
    std::vector<float> data;
    std::vector<BlockRecord> blocks;
    while (!stopped(run) && Clock::now() < deadline) {
        if (ring_write_count(&input.ring) < cursor + chunk) {
            std::this_thread::sleep_for(4ms);
            continue;
        }
        if (!read_window(run, input, cursor, chunk, data, blocks)) {
            finish(run, FRA_FAILED, "Trigger input interrupted.");
            return;
        }
        for (uint64_t i = 0; i < chunk; ++i) {
            const float value = data[i * channels + trigger];
            const bool crossed = level > 0 ? value >= level : value <= level;
            if (!crossed) { armed = true; continue; }
            if (!armed || cursor + i < before) continue;
            const uint64_t first = cursor + i - before;
            const uint64_t n = before + tail;
            run.done.store(1, std::memory_order_relaxed);
            run.state.store(FRA_MEASURING, std::memory_order_release);
            if (!read_window(run, input, first, n, data, blocks)) {
                finish(run, FRA_FAILED, "Recording interrupted.");
                return;
            }
            if (clipped(data, channels, info.response_channel) ||
                (info.reference_channel >= 0 && clipped(data, channels, trigger))) {
                finish(run, FRA_FAILED, "Input clipped: lower the level.");
                return;
            }
            std::vector<float> y(n);
            for (uint64_t j = 0; j < n; ++j) y[j] = data[j * channels + info.response_channel];
            if (!has_signal(y)) {
                finish(run, FRA_FAILED, "The response was too weak.");
                return;
            }
            run.done.store(2, std::memory_order_relaxed);
            run.state.store(FRA_ANALYZING, std::memory_order_release);
            if (info.reference_channel >= 0) {
                std::vector<float> x(n);
                for (uint64_t j = 0; j < n; ++j) x[j] = data[j * channels + trigger];
                uint32_t fft = 4;
                while (fft < 2 * n) fft *= 2;
                std::vector<double> ir(fft);
                if (!fra_sweep_deconvolve(x.data(), y.data(), static_cast<uint32_t>(n), run.rate, info.low_hz,
                                          info.high_hz, fft, ir.data(),
                                          [](void* context) { return stopped(*static_cast<FraRun*>(context)); }, &run)) {
                    finish(run, FRA_FAILED, "Reference deconvolution failed.");
                    return;
                }
                for (uint64_t j = 0; j < n; ++j) y[j] = static_cast<float>(ir[(fft + j - before) % fft]);
            }
            const auto peak = std::max_element(y.begin(), y.end(), [](float a, float b) {
                return std::abs(a) < std::abs(b);
            });
            run.impulse_info.first_frame = -static_cast<int64_t>(before);
            run.impulse_info.peak_frame = peak - y.begin() - static_cast<int64_t>(before);
            run.impulse = std::move(y);
            run.first = first;
            run.end = first + n;
            run.done.store(3, std::memory_order_relaxed);
            finish(run, FRA_COMPLETE, "Measurement complete.");
            return;
        }
        cursor += chunk;
    }
    finish(run, FRA_FAILED, "External trigger timed out.");
}
}

bool fra_excitation_reference(const Source& unfiltered, uint32_t rate, uint64_t frames, std::vector<float>& out) {
    std::unique_ptr<Generator> g(new (std::nothrow) Generator);
    if (!g) return false;
    gen_init(g.get(), 1, rate);
    g->src[0] = unfiltered;  // a copy that only reads the source's table
    g->src[0].channel_mask = 1;
    g->src[0].gf = GfSource{};
    g->n_sources = 1;
    bool ok = true;
    try {
        out.assign(static_cast<size_t>(frames), 0.0f);
    } catch (const std::exception&) {
        ok = false;
    }
    for (uint64_t first = 0; ok && first < frames;) {
        const uint32_t n = static_cast<uint32_t>(std::min<uint64_t>(4096, frames - first));
        gen_render(g.get(), first, n, out.data() + first);
        first += n;
    }
    g->n_sources = 0;  // the table belongs to the caller's source: gen_free must not free it, and nothing else is owned
    return ok;
}

static const char* prepare_steps(const FraSettings& cfg, Generator& staging, const StreamViews& input,
                                 const StreamViews& output, uint64_t search, double amplitude, StepPlan& plan) {
    const uint32_t fs = staging.sample_rate;
    if (cfg.points < 2 || cfg.points >= kFraMaxPoints) return fit("Points: 2 to 127.");
    if (!(cfg.settle_s >= 0.01 && cfg.settle_s <= 2.0)) return fit("Settle: 10 to 2000 ms.");
    if (!(cfg.dwell_s >= 0.05 && cfg.dwell_s <= 2.0)) return fit("Minimum dwell: 50 to 2000 ms.");
    const bool normalize = cfg.reference < 0 && cfg.normalize;
    if (normalize && kAnchorHz >= 0.5 * fs) return fit("Rate too low to normalize.");
    const auto frames = [fs](double seconds) { return static_cast<uint64_t>(std::llround(seconds * fs)); };
    const uint64_t pilot = frames(0.35), prelude = pilot + frames(0.10), ramp = frames(0.005);
    const uint64_t settle = frames(cfg.settle_s), gap = frames(0.02);
    const double min_frequency = normalize ? std::min(cfg.low_hz, kAnchorHz) : cfg.low_hz;
    const uint64_t dwell = frames(std::max(cfg.dwell_s, 16.0 / min_frequency));
    if (pilot + search > input.ring.capacity - input.hdr->largest_write_frames ||
        pilot > output.ring.capacity - output.hdr->largest_write_frames)
        return fit("Buffers too short to align.");
    if (dwell > input.ring.capacity - input.hdr->largest_write_frames) return fit("Dwell too long for the buffers.");
    std::vector<double> freqs;
    for (int64_t k = 0; k < cfg.points; ++k)
        freqs.push_back(cfg.low_hz * std::pow(cfg.high_hz / cfg.low_hz, static_cast<double>(k) / (cfg.points - 1)));
    freqs.back() = cfg.high_hz;
    if (normalize) {
        plan.hide_anchor = kAnchorHz < cfg.low_hz || kAnchorHz > cfg.high_hz;
        if (!plan.hide_anchor) {
            auto pos = std::lower_bound(freqs.begin(), freqs.end(), static_cast<float>(kAnchorHz),
                                        [](double freq, float anchor) { return static_cast<float>(freq) < anchor; });
            plan.anchor = static_cast<int>(pos - freqs.begin());
            if (pos == freqs.end() || static_cast<float>(*pos) != kAnchorHz) freqs.insert(pos, kAnchorHz);
            else *pos = kAnchorHz;
        }
    }
    if (std::adjacent_find(freqs.begin(), freqs.end(), [](double a, double b) {
            return static_cast<float>(a) >= static_cast<float>(b);
        }) != freqs.end()) return fit("Too many points for the range.");
    if (plan.hide_anchor) {
        plan.anchor = static_cast<int>(freqs.size());
        freqs.push_back(kAnchorHz);
    }
    const int n = gen_add_stepped_sine(&staging, fra_output_mask(cfg), freqs.data(),
                                      static_cast<uint32_t>(freqs.size()), amplitude, settle, dwell, ramp, gap, 0);
    if (n < 0) return fit("No memory for the steps.");
    Source& source = staging.src[n];
    source.seed = 0x3eda12u;
    source.ramp_frames = static_cast<uint32_t>(ramp);
    source.steps->pilot = pilot;
    source.steps->prelude = prelude;
    plan.steps = *source.steps;
    return nullptr;
}

static const char* prepare_sweep(const FraSettings& cfg, Generator& staging, const StreamViews& input,
                                 const StreamViews& output, uint64_t search, double amplitude, SweepPlan& plan) {
    const uint32_t fs = staging.sample_rate;
    if (!(cfg.tail_s >= 0.05 && cfg.tail_s <= 5.0)) return fit("Decay tail: 0.05 to 5 s.");
    if (cfg.high_hz - cfg.low_hz < 10.0) return fit("Stop must be 10 Hz above start.");
    const auto frames = [fs](double seconds) { return static_cast<uint64_t>(std::llround(seconds * fs)); };
    const bool periodic = cfg.excitation >= 2;
    if (cfg.excitation > 5) return fit("Unknown excitation.");
    if (periodic && (cfg.order < 10 || cfg.order > 17)) return fit("Sequence order: 10 to 17.");
    if (periodic && (cfg.points < 1 || cfg.points > 8)) return fit("Periods played: 1 to 8.");
    if (!periodic && !(cfg.sweep_s >= 0.25 && cfg.sweep_s <= 8.0)) return fit("Sweep: 0.25 to 8 s.");
    const SweepKind kind = cfg.excitation == 1 ? SWEEP_LINEAR : SWEEP_SYNCHRONIZED;
    const uint32_t period = periodic ? (1u << cfg.order) - (cfg.excitation == 4 ? 1u : 0u) : 0;
    double log_rate;
    const uint64_t length = periodic ? period * cfg.points : gen_sweep_frames(kind, cfg.low_hz, cfg.high_hz, frames(cfg.sweep_s),
                                              fs, &log_rate);
    const uint64_t tail = frames(cfg.tail_s), before = frames(0.1);
    const uint64_t record = before + search + length + tail;
    if (record > kMaxSweepRecord) return fit("Sweep too long at this rate.");
    if (before + search + tail > kImpulseMaxFrames) return fit("Tail too long at this rate.");
    if (record > input.ring.capacity - input.hdr->largest_write_frames ||
        length > output.ring.capacity - output.hdr->largest_write_frames)
        return fit("Sweep too long for the buffers.");
    const uint32_t mask = fra_output_mask(cfg);
    const auto ramp = static_cast<uint32_t>(std::min(frames(0.005), length / 4));
    int n;
    if (!periodic)
        n = gen_add_sweep(&staging, mask, kind, cfg.low_hz, cfg.high_hz,
                          frames(cfg.sweep_s), amplitude, frames(0.02), 0, 0);
    else if (cfg.excitation == 4)
        n = gen_add_mls(&staging, mask, cfg.order, amplitude, 0, length - ramp, ramp);
    else
        n = gen_add_periodic_noise(&staging, mask, period, cfg.excitation == 3, cfg.low_hz, cfg.high_hz,
                                   1.0, 1, 0, length - ramp, ramp, cfg.excitation == 5);
    if (n < 0) return fit("Could not build the excitation.");
    Source& source = staging.src[n];
    source.ramp_frames = ramp;
    if (periodic && cfg.excitation != 4) {
        double peak = 0;
        for (uint32_t i = 0; i < period; ++i) peak = std::max(peak, std::abs(double(source.table[i])));
        source.amplitude = amplitude / peak;
    }
    uint32_t fft_length = 4;
    while (fft_length < 2 * record) fft_length *= 2;
    plan = {length, tail, before, record, fft_length};
    return nullptr;
}

const char* fra_start(FraRun& run, const FraSettings& cfg, Generator& staging, GenCommandQueue& queue,
                      StreamViews& input, StreamViews& output, const OutputCounters& counters, double limit,
                      uint64_t search, const GfBank* filters) {
    const uint32_t fs = output.hdr->sample_rate;
    if (input.hdr->sample_rate != fs) return fit("Input and output rates differ.");
    if (!(cfg.low_hz >= 10)) return fit("Start: 10 Hz or more.");
    if (!(cfg.high_hz > cfg.low_hz)) return fit("Stop must be above start.");
    if (!(cfg.high_hz < 0.5 * fs)) return fit("Stop must be below Nyquist.");
    if (!(cfg.level_dbfs >= -75.0)) return fit("Stimulus: -75 dBFS or more.");
    if (!(cfg.level_dbfs <= 20.0 * std::log10(limit))) return fit("Stimulus above the level limit.");
    const uint32_t out_mask = fra_output_mask(cfg);
    const uint32_t out_ch = output.ring.channels;
    // the output channel in range before it is used as a shift
    if (out_mask == 0 || (out_ch < 32 && (out_mask >> out_ch) != 0) ||
        cfg.output < 0 || cfg.output >= output.ring.channels || cfg.output >= 32 ||
        !(out_mask >> cfg.output & 1u) || (out_mask & ((1u << cfg.output) - 1u)) != 0)
        return fit("Invalid stimulus outputs.");
    if (cfg.response < 0 || cfg.response >= input.ring.channels) return fit("No such response input.");
    if (cfg.reference < -1 || cfg.reference >= input.ring.channels) return fit("No such reference input.");
    if (cfg.reference == cfg.response) return fit("Choose two different inputs.");

    const double amplitude = std::pow(10.0, cfg.level_dbfs / 20.0);
    const bool swept = cfg.swept;
    StepPlan steps = {};
    SweepPlan sweep = {};
    const char* why = swept ? prepare_sweep(cfg, staging, input, output, search, amplitude, sweep)
                             : prepare_steps(cfg, staging, input, output, search, amplitude, steps);
    if (why) return why;
    // A swept or periodic run without a recorded reference input divides the response by a reference. The output ring
    // holds the excitation after the FRA slot's filter, which would divide the filter out; with a filter the reference
    // is the excitation rendered here, before the filter is attached, from the source the generator will play, so that
    // the run measures the filter times the device (interfaces.md, Section 25.3). Without a filter it stays the output.
    run.excitation.clear();
    const bool filtered = filters != nullptr && filters->filter[kGfFraSlot] != nullptr;
    const char* refused = nullptr;
    if (swept && cfg.reference < 0 && filtered &&
        !fra_excitation_reference(staging.src[0], fs, sweep.frames, run.excitation))
        refused = fit("No memory for the reference.");
    // The filter of the FRA's slot (interfaces.md, Section 25.1), after the level is set: the level means the level
    // before the filter. A swept or periodic run deconvolves its whole record, which holds only if what plays is the
    // excitation filtered linearly from zero state, its start transient and its tail included: so its periodic
    // excitations take the streaming filter as its sweep does (the exact, circular filtering starts in steady state and
    // leaves no tail, which the deconvolution would read as an error between the period's lines). Either refuses a
    // longer FIR than the render thread runs. The stepped sine is filtered exactly, step by step.
    if (refused == nullptr && filters != nullptr)
        refused = swept ? gf_bank_prepare_stream(filters, kGfFraSlot, &staging.src[0])
                        : gf_bank_prepare(filters, kGfFraSlot, &staging.src[0]);
    if (refused != nullptr) {
        gen_source_release(&staging.src[0]);
        staging.src[0] = {};
        staging.n_sources = 0;
        std::vector<float>().swap(run.excitation);
        return refused;
    }
    // The filter's free response plays on exactly for as long as the run records after the excitation (its tail and the
    // search for the device's delay), so that the record holds the excitation filtered linearly; only then does it fade.
    if (swept) staging.src[0].gf.hold = sweep.tail + search;
    GenCommand start = {};
    start.kind = GC_FRA_SET;
    start.tone = kFraSourceSlot;
    start.ticket = run.id + 1;
    start.source = staging.src[0];
    staging.src[0] = {};
    staging.n_sources = 0;

    const uint64_t written = ring_write_count(&input.ring);
    const uint64_t capture_start = written > sweep.before ? written - sweep.before : written;
    const auto underruns = counters.underruns.load(std::memory_order_relaxed);
    const auto limited = output_clipped_on(counters, out_mask);
    run.output_mask = out_mask;
    if (!gen_commands_post(&queue, &start)) {
        gen_source_release(&start.source);
        return fit("Generator busy: try again.");
    }
    run.id = start.ticket;
    run.info = {run.id, cfg.level_dbfs, static_cast<double>(steps.steps.settle) / fs,
                static_cast<double>(steps.steps.dwell) / fs, 0.0,
                static_cast<uint32_t>(cfg.output), static_cast<uint32_t>(cfg.response),
                static_cast<int32_t>(cfg.reference), steps.anchor >= 0 ? 1u : 0u};
    run.impulse_info = {run.id, cfg.level_dbfs, cfg.low_hz, cfg.high_hz, static_cast<double>(sweep.frames) / fs,
                        static_cast<double>(sweep.tail) / fs, 0, 0, static_cast<uint32_t>(cfg.output),
                        static_cast<uint32_t>(cfg.response), static_cast<int32_t>(cfg.reference), cfg.excitation};
    run.impulse.clear();
    run.first = run.end = 0;
    run.points = 0;
    run.rate = fs;
    run.total = swept ? 3 : steps.steps.n;
    run.done.store(0, std::memory_order_relaxed);
    run.stop.store(false, std::memory_order_relaxed);
    run.state.store(FRA_ALIGNING, std::memory_order_release);
    try {
        run.worker = std::thread([&, swept, steps, sweep, capture_start, search, underruns, limited, amplitude] {
            try {
                if (swept) run_sweep(run, sweep, queue, input, output, counters, capture_start, search, underruns, limited);
                else run_steps(run, steps, queue, input, output, counters, capture_start, search, underruns, limited,
                               amplitude);
            } catch (const std::exception&) {
                finish(run, FRA_FAILED, "Could not process the data.");
            }
        });
    } catch (const std::exception&) {
        silence(&queue);
        finish(run, FRA_FAILED, "Could not start the run.");
        return run.message;
    }
    return nullptr;
}

void fra_cancel(FraRun& run, GenCommandQueue* queue) {
    if (!fra_active(run)) return;
    if (!run.stop.exchange(true, std::memory_order_relaxed)) silence(queue);
}

const char* fra_start_external(FraRun& run, const FraSettings& cfg, StreamViews& input) {
    const uint32_t fs = input.hdr->sample_rate;
    if (!(cfg.sweep_s >= 0.25 && cfg.sweep_s <= 60)) return fit("Trigger timeout: 0.25 to 60 s.");
    if (!(cfg.tail_s >= 0.05 && cfg.tail_s <= 5)) return fit("Decay tail: 0.05 to 5 s.");
    if (!(std::abs(cfg.trigger_level) >= 0.00001 && std::abs(cfg.trigger_level) < 1))
        return fit("Trigger level: 1e-5 to 1 FS.");
    if (!(cfg.low_hz >= 10)) return fit("Start: 10 Hz or more.");
    if (!(cfg.high_hz - cfg.low_hz >= 10)) return fit("Stop must be 10 Hz above start.");
    if (!(cfg.high_hz < 0.5 * fs)) return fit("Stop must be below Nyquist.");
    if (cfg.response < 0 || cfg.response >= input.ring.channels) return fit("No such response input.");
    if (cfg.reference < -1 || cfg.reference >= input.ring.channels) return fit("No such reference input.");
    if (cfg.reference == cfg.response) return fit("Choose two different inputs.");
    const uint64_t before = fs / 10, tail = static_cast<uint64_t>(std::llround(cfg.tail_s * fs));
    if (before + tail > kImpulseMaxFrames || before + tail > input.ring.capacity - input.hdr->largest_write_frames)
        return fit("Tail too long for the buffers.");
    ++run.id;
    run.impulse_info = {run.id, 0.0, cfg.low_hz, cfg.high_hz, 0.0, cfg.tail_s, 0, 0, 0,
                        static_cast<uint32_t>(cfg.response), static_cast<int32_t>(cfg.reference), 6};
    run.impulse.clear();
    run.rate = fs;
    run.total = 3;
    run.done.store(0, std::memory_order_relaxed);
    run.stop.store(false, std::memory_order_relaxed);
    run.state.store(FRA_ALIGNING, std::memory_order_release);
    try {
        run.worker = std::thread([&run, &input, level = cfg.trigger_level, wait = cfg.sweep_s, before, tail] {
            try {
                run_external(run, input, level, wait, before, tail);
            } catch (const std::exception&) {
                finish(run, FRA_FAILED, "Could not process the data.");
            }
        });
    } catch (const std::exception&) {
        finish(run, FRA_FAILED, "Could not start the run.");
        return run.message;
    }
    return nullptr;
}

void fra_poll(FraRun& run, GenCommandQueue* queue, void* results) {
    if (!run.worker.joinable() || fra_active(run)) return;
    run.worker.join();
    if (stopped(run)) finish(run, FRA_CANCELLED, "Measurement cancelled.");
    if (run.state.load(std::memory_order_acquire) != FRA_COMPLETE) {
        silence(queue);
        return;
    }
    if (!results) return;
    const bool swept = !run.impulse.empty();
    const uint32_t slot = swept ? kImpulseSlot : kFraResultSlot;
    ResultBuffer* b = results_begin(results, slot);
    b->kind = swept ? RES_IMPULSE : RES_RESPONSE;
    b->channels = swept ? 1u : kFraRows;
    b->points = swept ? static_cast<uint32_t>(run.impulse.size()) : run.points;
    b->flags = RESF_COMPLETE | (run.filtered_input ? static_cast<uint32_t>(RESF_FILTERED) : 0u);
    b->first_index = run.first;
    b->end_index = run.end;
    b->sample_rate = run.rate;
    if (swept) {
        std::memcpy(b->pad, &run.impulse_info, sizeof(run.impulse_info));
        std::memcpy(results_values(b), run.impulse.data(), sizeof(float) * run.impulse.size());
    } else {
        std::memcpy(b->pad, &run.info, sizeof(run.info));
        for (uint32_t row = 0; row < kFraRows; ++row)
            std::memcpy(results_values(b) + row * run.points, run.rows[row].data(), sizeof(float) * run.points);
    }
    results_publish(results, slot, b);
}
