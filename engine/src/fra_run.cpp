#include "fra_run.h"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <limits>
#include <memory>
#include <new>
#include <stdexcept>
#include <vector>

#include "fra.h"
#include "harmonics.h"
#include "stream_reader.h"
#include "xcorr.h"
#include "xspectrum.h"

namespace {
using Clock = std::chrono::steady_clock;
using namespace std::chrono_literals;

// The frequency a stepped result is normalised at (the result's info carries H1 there, and the reader divides by it;
// interfaces.md, Section 13): 1 kHz is a design choice. A run that asks for normalisation and whose grid misses
// 1 kHz gets the point added, hidden when it lies outside the run's range (prepare_steps).
constexpr double kAnchorHz = 1000.0;
constexpr double kPi = 3.14159265358979323846;
constexpr float kMissing = std::numeric_limits<float>::quiet_NaN();
constexpr double kNaND = std::numeric_limits<double>::quiet_NaN();

struct StepPlan {
    StepSchedule steps;  // its freq and step pointers are not used: the run's own copies below
    std::vector<double> freq;
    std::vector<uint64_t> step;
    std::vector<uint64_t> dwell;  // each step's measuring window, frames (framework_plan.md, Section 90)
    std::vector<uint64_t> begin;  // each step's first frame after the prelude, and the end of the last step
    int anchor = -1;
    bool hide_anchor = false;
    // With the automatic level (framework_plan.md, Section 143.7): the whole grid in the order measured, the anchor's
    // index in it; the schedule above (freq, step, dwell, begin) holds its first step alone, after the pilot.
    std::vector<double> all_freq;
    // The alignment kept for these streams (framework_plan.md, Section 89): the schedule has no pilot, and the steps
    // are placed by this offset between the input and output indices.
    bool kept = false;
    double kept_offset = 0.0;
};

struct SweepPlan {
    uint64_t frames, tail, before, record;
    uint32_t fft_length;
    // The frames of the impulse result ahead of the reference origin: `before`, or for the synchronised sweep enough
    // to hold its harmonics' responses (sweep_harmonics_before; interfaces.md, Section 13.3).
    uint64_t ir_before = 0;
    // Periodic excitations (periodic noise, MLS): the period N and the periods averaged P, after one lead-in period;
    // 0 for the sweeps.
    uint32_t period = 0, periods = 0;
    double peak_dbfs = 0.0, rms_dbfs = 0.0;  // the excitation as played: its peak, and its rms re a full-scale sine's
};

bool stopped(const FraRun& run) {
    return run.stop.load(std::memory_order_relaxed) ||
           (run.urgent_stop && run.urgent_stop->load(std::memory_order_acquire) != run.stop_generation);
}

// The FRA's texts reach the gateway as a command's reply (the refusals of fra_start and fra_start_external, and
// run.message with the status), which holds at most 63 characters (CommandRecord.reply, 64 bytes; interfaces.md,
// Section 8.3): each is a literal passed through fit(), which refuses a longer one when the engine is compiled, and
// each names one cause. The engine's console prints the request under a refused start (engine_main.cpp).
template <size_t N>
constexpr const char* fit(const char (&text)[N]) {
    static_assert(N <= 64, "an FRA reply holds at most 63 characters");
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
    // The frames still to come are due in `remaining` seconds; 3 s more is the grace after which a writer that has
    // delivered nothing counts as stalled. The 3 s, like the 4 ms poll below, is a design choice: long against any
    // buffering a device adds, short enough that a lost device ends the run soon.
    const auto deadline = Clock::now() + std::chrono::duration<double>(remaining + 3.0);
    while (ring_write_count(&stream.ring) < end) {
        if (stopped(run)) return false;
        if (Clock::now() >= deadline) {  // the thread that writes the stream may be stalled: on the console
            std::printf("FRA: a stream had written %llu of the %llu frames a step needs, 3 s after they were due; "
                        "the render or capture thread that writes it may be stalled, or the device lost\n",
                        static_cast<unsigned long long>(ring_write_count(&stream.ring)),
                        static_cast<unsigned long long>(end));
            std::fflush(stdout);
            return false;
        }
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

// A window is clipped when any sample of the channel stands at full scale by the input's format
// (sample_at_full_scale, sample.h): for a 16-bit input its two rail codes, +32767 / 32768 and -1, and for the other
// formats |x| >= 0.99999, 1 - 1e-5 of full scale (-0.000087 dBFS), so that a sample at either rail of a 24- or 32-bit
// stream counts. The format is the run's input_format, which the caller sets; until it took the format, this test
// used 0.99999 for every format and so missed the positive rail of a 16-bit input, 32767 / 32768 = 0.999969.
// auto_level.h's auto_level_share counts its share with the same rule.
bool clipped(const std::vector<float>& data, uint32_t stride, uint32_t channel, uint32_t format) {
    for (size_t i = channel; i < data.size(); i += stride)
        if (sample_at_full_scale(data[i], format)) return true;
    return false;
}

// The output index at which the source posted with `ticket` (the run's, or a refinement pass's) started playing, once
// the render thread has placed it; UINT64_MAX (the run finished with its cause) if it did not start.
uint64_t await_output(FraRun& run, const GenCommandQueue& queue, uint64_t ticket) {
    // 3 s for the render thread to take the posted source, polled every 4 ms: design choices, as in read_window.
    const auto deadline = Clock::now() + 3s;
    while (queue.fra_ticket.load(std::memory_order_acquire) != ticket) {
        if (stopped(run) || Clock::now() >= deadline) {
            if (!stopped(run)) {  // a render thread that takes no change for 3 s may be stalled: on the console
                std::printf("FRA: the render thread took no start of the excitation within 3 s; it may be stalled, "
                            "or the output stopped\n");
                std::fflush(stdout);
            }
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

// The run's result into its slot (interfaces.md, Section 13.2): a window of the stepped table (run.table, with
// `info`) or the impulse (run.impulse, with run.impulse_info), flagged RESF_COMPLETE by the command thread after the
// run, or RESF_PARTIAL by the worker while it measures. The window is the newest kFraWindowColumns columns, or those
// from `want`, the first column a gateway lacks, when that lies before them (plan Section 57).
void publish_result(FraRun& run, bool impulse, uint32_t flags, FraResultInfo info, int64_t want = -1) {
    if (!run.results) return;
    const auto columns = static_cast<uint32_t>(run.table.size());
    uint32_t first = columns > kFraWindowColumns ? columns - kFraWindowColumns : 0u;
    if (want >= 0 && want < static_cast<int64_t>(first)) first = static_cast<uint32_t>(want);
    const uint32_t width = std::min(kFraWindowColumns, columns - first);
    info.first_column = first;
    info.columns = columns;
    const uint32_t slot = impulse ? kImpulseSlot : kFraResultSlot;
    ResultBuffer* b = results_begin(run.results, slot);
    b->kind = impulse ? RES_IMPULSE : RES_RESPONSE;
    // the impulse slot's channels: the impulse, the noise impulse when the run has one (plan Section 45), and the unity
    // path's impulse when the run has one, flagged (fra_impulse_review.md, finding 1)
    const bool noise = impulse && !run.noise.empty() && run.noise.size() == run.impulse.size();
    const bool unity = impulse && !run.unity.empty() && run.unity.size() == run.impulse.size();
    b->channels = impulse ? 1u + (noise ? 1u : 0u) + (unity ? 1u : 0u) : kFraRows;
    b->points = impulse ? static_cast<uint32_t>(run.impulse.size()) : width;
    b->flags = flags | (run.filtered_input ? static_cast<uint32_t>(RESF_FILTERED) : 0u) |
               (unity ? static_cast<uint32_t>(RESF_UNITY) : 0u);
    b->first_index = run.first;
    b->end_index = run.end;
    b->sample_rate = run.rate;
    if (impulse) {
        std::memcpy(b->pad, &run.impulse_info, sizeof(run.impulse_info));
        std::memcpy(results_values(b), run.impulse.data(), sizeof(float) * run.impulse.size());
        if (noise)
            std::memcpy(results_values(b) + run.impulse.size(), run.noise.data(), sizeof(float) * run.noise.size());
        if (unity)
            std::memcpy(results_values(b) + (noise ? 2 : 1) * run.impulse.size(), run.unity.data(),
                        sizeof(float) * run.unity.size());
    } else {
        std::memcpy(b->pad, &info, sizeof(info));
        float* v = results_values(b);
        for (uint32_t row = 0; row < kFraRows; ++row)
            for (uint32_t c = 0; c < width; ++c) v[row * width + c] = run.table[first + c][row];
    }
    results_publish(run.results, slot, b);
}

// The pilot found (framework_plan.md, Section 89): its correlation peak inside the search and at least kFraPilotSigmas
// standard deviations of the correlation of unrelated noise, 1 / sqrt(N) for a pilot of N frames, above zero.
bool pilot_found(const DelayEstimate& delay, uint64_t frames, uint64_t search) {
    const double need = kFraPilotSigmas / std::sqrt(static_cast<double>(frames));
    return delay.ok && delay.quality >= need && delay.lag > 0 && delay.lag < static_cast<double>(search);
}

// A pilot found on the response input, as the alignment to keep (Section 89): written for the command thread, which
// takes it into run.kept (fra_alignment_now). The run's info holds its output and response input.
void keep_found(FraRun& run, double offset, double quality, uint64_t pilot, bool by_run) {
    FraAlignment& a = run.found;
    a.have = true;
    a.offset_frames = offset;
    a.quality = quality;
    a.seconds = run.rate ? static_cast<double>(pilot) / run.rate : 0.0;
    a.output = run.info.output_channel;
    a.response = run.info.response_channel;
    a.filtered = run.filtered_input;
    a.by_run = by_run;
    a.keys = run.keys;
    a.at = Clock::now();
    run.found_ready.store(true, std::memory_order_release);
}

// The pilot of `pilot` frames that the output played from `start`, found in the input from capture_start on, on the
// input `channel`; false (the run finished with its cause) if the recording is incomplete or the pilot not found.
bool find_pilot(FraRun& run, const StreamViews& input, const StreamViews& output, uint64_t start, uint64_t pilot,
                uint64_t capture_start, uint64_t search, uint32_t channel, DelayEstimate* delay) {
    std::vector<float> captured, rendered;
    std::vector<BlockRecord> blocks;
    if (!read_window(run, output, start, pilot, rendered, blocks) ||
        !read_window(run, input, capture_start, pilot + search, captured, blocks)) {
        finish(run, FRA_FAILED, "Alignment recording incomplete.");
        return false;
    }
    const uint32_t in_ch = input.ring.channels, out_ch = output.ring.channels;
    std::vector<float> x(pilot), received(pilot + search);
    for (size_t i = 0; i < x.size(); ++i) x[i] = rendered[i * out_ch + run.info.output_channel];
    for (size_t i = 0; i < received.size(); ++i) received[i] = captured[i * in_ch + channel];
    *delay = estimate_pilot_delay(x.data(), static_cast<uint32_t>(x.size()), received.data(), received.size());
    if (!pilot_found(*delay, pilot, search)) {
        finish(run, FRA_FAILED, "No alignment signal found.");
        return false;
    }
    return true;
}

// The frequencies of a refinement pass from the rule's positions on ln f (framework_plan.md, Section 108.10): each
// position's frequency, left out where the table's single precision would not tell it from a point measured (`have`,
// rising) or from the position before it, which only a finest spacing below 1e-7 of the frequency can do.
// The 1e-7: a float carries a 24-bit significand, so neighbouring floats lie 2^-23 = 1.19e-7 of the value apart at
// most (2^-24 = 6e-8 at least); two frequencies closer than that can round to the same float.
std::vector<double> pass_frequencies(const std::vector<double>& positions, const std::vector<double>& have) {
    std::vector<double> out;
    for (const double u : positions) {
        const double f = std::exp(u);
        const float ff = static_cast<float>(f);
        const auto above = std::lower_bound(have.begin(), have.end(), f);
        const bool same_above = above != have.end() && static_cast<float>(*above) == ff;
        const bool same_below = above != have.begin() && static_cast<float>(*(above - 1)) == ff;
        const bool same_last = !out.empty() && static_cast<float>(out.back()) == ff;
        if (!same_above && !same_below && !same_last) out.push_back(f);
    }
    return out;
}

void run_steps(FraRun& run, const StepPlan& plan, const GenCommandQueue& queue,
               const StreamViews& input, const StreamViews& output, const OutputCounters& counters,
               uint64_t capture_start, uint64_t search, uint64_t underruns, uint64_t limited, double amplitude) {
    const uint64_t start = await_output(run, queue, run.id);
    if (start == UINT64_MAX) return;

    const StepSchedule& s = plan.steps;
    const std::vector<double>& freq = plan.freq;
    const std::vector<uint64_t>& step_of = plan.step;
    std::vector<float> captured;
    std::vector<BlockRecord> blocks;
    const uint32_t in_ch = input.ring.channels;
    const auto& info = run.info;
    const uint32_t alignment_channel = info.reference_channel >= 0
        ? static_cast<uint32_t>(info.reference_channel) : info.response_channel;
    // The input index of the excitation's first frame: from the kept alignment (no pilot played), or from the pilot,
    // which a run without a reference input keeps for the next (framework_plan.md, Section 89).
    uint64_t pilot_index;
    double residual;
    if (plan.kept) {
        const int64_t whole = std::llround(plan.kept_offset);
        pilot_index = static_cast<uint64_t>(static_cast<int64_t>(start) + whole);
        residual = plan.kept_offset - static_cast<double>(whole);
        run.info.offset_frames = plan.kept_offset;
    } else {
        DelayEstimate delay;
        if (!find_pilot(run, input, output, start, s.pilot, capture_start, search, alignment_channel, &delay)) return;
        const double pilot_position = static_cast<double>(capture_start) + delay.lag;
        pilot_index = capture_start + static_cast<uint64_t>(std::llround(delay.lag));
        residual = pilot_position - static_cast<double>(pilot_index);
        run.info.offset_frames = pilot_position - static_cast<double>(start);
        if (info.reference_channel < 0) keep_found(run, run.info.offset_frames, delay.quality, s.pilot, true);
    }
    run.state.store(FRA_MEASURING, std::memory_order_release);

    // One step's values: H1 (and for two inputs H2, the coherence and H_r), the distortion and the SNR; and what the
    // automatic level reads (framework_plan.md, Section 143.7): the fundamental's amplitude (FS) on the response and
    // the reference input and of the reference less the response, NaN where not measured, and for a window in which an
    // input overflowed, the share of that input's samples at full scale (its values then not measured).
    struct StepValue {
        bool valid = false;
        std::complex<double> h1, h2;
        // H_r, the ratio of the two inputs' whole-window fits (fra_stepped_ratio; framework_plan.md, Section 175.7):
        // have_hr false where it could not be fitted
        std::complex<double> hr;
        bool have_hr = false;
        double coherence = 0.0;
        double thd_dbc = kMissing, h2_dbc = kMissing, h3_dbc = kMissing, h4_dbc = kMissing, snr_db = kMissing;
        double resp_amp = kNaND, ref_amp = kNaND, diff_amp = kNaND;
        double resp_share = 0.0, ref_share = 0.0;
        bool overflow = false;
    };
    run.first = pilot_index + s.prelude + s.settle;
    // The step at f (phase step `step`): its window `dwell` frames long from input index `window`, `settle` frames
    // after its tone's phase reset, measured into *v; false when the run finished with its cause.
    // `amp` is the step's amplitude (FS), the reference of a run without a reference input.
    const auto measure = [&](double f, uint64_t step, uint64_t window, uint64_t dwell, uint64_t settle, double amp,
                             StepValue* v) {
        if (counters.underruns.load(std::memory_order_relaxed) != underruns) {
            finish(run, FRA_FAILED, "Output stream interrupted.");
            return false;
        }
        if (output_clipped_on(counters, run.output_mask) != limited) {
            finish(run, FRA_FAILED, "Output reached its level limit.");
            return false;
        }
        if (!read_window(run, input, window, dwell, captured, blocks)) {
            finish(run, FRA_FAILED, "Input stream interrupted.");
            return false;
        }
        const bool response_clipped = clipped(captured, in_ch, info.response_channel, run.input_format);
        const bool reference_clipped =
            info.reference_channel >= 0 && clipped(captured, in_ch, alignment_channel, run.input_format);
        if (response_clipped || reference_clipped) {
            if (!run.auto_level.on) {
                finish(run, FRA_FAILED, "Input clipped: lower the level.");
                return false;
            }
            // under the automatic level a window that overflowed is never accepted: the rule lowers the drive by the
            // level the share of samples at full scale implies (auto_level.h, Eq. 525)
            v->overflow = true;
            if (response_clipped)
                v->resp_share =
                    auto_level_share(captured.data() + info.response_channel, in_ch, dwell, run.input_format);
            if (reference_clipped)
                v->ref_share = auto_level_share(captured.data() + alignment_channel, in_ch, dwell, run.input_format);
            return true;
        }
        const float* y = captured.data() + info.response_channel;
        // Harmonics 2 to 10, those below 0.49 fs (the shared demodulator, harmonics.h, decides which): THD counts all
        // of them, and rows 7 to 9 keep harmonics 2 to 4, missing where a harmonic was not read.
        const uint32_t n_harm = kHarmonicsMax;
        // The floor 1e-10 keeps the logarithm finite for a harmonic of 0: -200 dBc, far below any converter's
        // distortion; a design choice.
        const auto to_dbc = [](double r) { return 20.0 * std::log10(std::max(r, 1e-10)); };
        const auto keep_harmonics = [&](const SteppedPoint& p) {
            if (p.harmonics < 2) return;
            v->thd_dbc = to_dbc(p.thd);
            v->h2_dbc = to_dbc(p.harmonic[0]);
            if (p.harmonics >= 3) v->h3_dbc = to_dbc(p.harmonic[1]);
            if (p.harmonics >= 4) v->h4_dbc = to_dbc(p.harmonic[2]);
        };
        // The point's SNR from the scatter of its window's segments (plan Section 45.2, Eq. 157), in dB; a point with
        // no response above the noise (an estimate at or below 0.001) is stored as -30 dB, a noiseless one as 200 dB.
        // 10 log10(1e-3) = -30 dB is the floor plan Section 45.2 names "no response above the noise" (a choice listed
        // in Section 45.9); 10 log10(1e20) = 200 dB is a design choice that keeps an infinite estimate (no scatter at
        // all) finite in the float table.
        const auto keep_snr = [&](double snr) {
            if (std::isnan(snr)) return;
            v->snr_db = 10.0 * std::log10(std::clamp(snr, 1e-3, 1e20));
        };
        if (info.reference_channel >= 0) {
            SteppedPair point;
            v->valid = fra_stepped_pair(captured.data() + alignment_channel, y, in_ch, dwell, step, &point);
            if (v->valid) {
                v->h1 = point.h1;
                v->h2 = point.h2;
                v->coherence = point.coherence;
                keep_snr(fra_stepped_snr(captured.data() + alignment_channel, in_ch, y, in_ch, 0, dwell, 0, 0, step,
                                         amp, 0, dwell, nullptr));
                // H_r from one joint fit of both inputs over the whole window (framework_plan.md, Section 175.7)
                v->have_hr = fra_stepped_ratio(captured.data(), in_ch, alignment_channel, info.response_channel, dwell,
                                               step, &v->hr);
            }
            SteppedPoint dist;
            const bool have_dist =
                fra_stepped_point(nullptr, 0, y, in_ch, 0, dwell, 0, 0, step, amp, 0, dwell, n_harm, &dist);
            // 1e-6 FS (-120 dBFS) is the engine's floor for "no signal" (also has_signal and fra_stepped_pair): below
            // it the harmonics relative to the fundamental mean nothing. A design choice.
            if (v->valid && have_dist && dist.y_amplitude > 1e-6) keep_harmonics(dist);
            if (run.auto_level.on) {
                // the reference's fundamental against the same phase reference as the response's, so that the
                // difference of the two is their complex difference
                SteppedPoint rp;
                if (have_dist) v->resp_amp = dist.y_amplitude;
                if (fra_stepped_point(nullptr, 0, captured.data() + alignment_channel, in_ch, 0, dwell, 0, 0, step, amp,
                                      0, dwell, 1, &rp)) {
                    v->ref_amp = rp.y_amplitude;
                    if (have_dist)
                        v->diff_amp = amp * std::abs(std::complex<double>(rp.h_re, rp.h_im) -
                                                     std::complex<double>(dist.h_re, dist.h_im));
                }
            }
        } else {
            SteppedPoint point;
            // The copied window starts `settle` frames after this tone's phase reset.
            const bool fitted = fra_stepped_point(nullptr, 0, y, in_ch, settle, dwell, 0, 0, step, amp, settle,
                                                  dwell, n_harm, &point);
            if (fitted) v->resp_amp = point.y_amplitude;
            // the same 1e-6 FS (-120 dBFS) floor of a point without signal as above
            v->valid = fitted && point.y_amplitude > 1e-6;
            if (v->valid) {
                // The window was placed by the pilot's whole frames; the remaining fraction `residual` (frames) of the
                // path's delay delays the response's phase by 2 pi f residual / fs, which the factor
                // exp(+i 2 pi f residual / fs) takes out, so that H1 holds the path's response without the delay.
                v->h1 = std::complex<double>(point.h_re, point.h_im) * std::polar(1.0, 2.0 * kPi * f * residual / run.rate);
                keep_harmonics(point);
                keep_snr(fra_stepped_snr(nullptr, 0, y, in_ch, settle, dwell, 0, 0, step, amp, settle, dwell,
                                         nullptr));
            }
        }
        return true;
    };
    // A step's column appended to run.table, H1 un-normalized (the reader divides by the 1 kHz value of the result's
    // info), so that a column never changes once published; with the drive it was measured at (dBFS) and the automatic
    // level's mark (auto_level.h's AutoLevelMark; NaN without the automatic level).
    const auto db = [](std::complex<double> h) { return static_cast<float>(20.0 * std::log10(std::abs(h))); };
    const auto deg = [](std::complex<double> h) { return static_cast<float>(std::arg(h) * 180.0 / kPi); };
    const double level_db = 20.0 * std::log10(amplitude);  // the drive of a run without the automatic level
    uint32_t usable = 0;
    // the columns' exact frequencies, for the refinement's rule (the table holds them in single precision)
    std::vector<double> column_freq;
    const auto add_column = [&](double f, const StepValue& v, double drive_dbfs, float mark) {
        const bool ok = v.valid;
        const bool pair = info.reference_channel >= 0 && ok;
        std::array<float, kFraRows> c;
        c[0] = static_cast<float>(f);
        c[1] = ok ? db(v.h1) : kMissing;
        c[2] = ok ? deg(v.h1) : kMissing;
        c[3] = pair ? db(v.h2) : kMissing;
        c[4] = pair ? deg(v.h2) : kMissing;
        c[5] = pair ? static_cast<float>(v.coherence) : kMissing;
        c[6] = ok ? static_cast<float>(v.thd_dbc) : kMissing;
        c[7] = ok ? static_cast<float>(v.h2_dbc) : kMissing;
        c[8] = ok ? static_cast<float>(v.h3_dbc) : kMissing;
        c[9] = ok ? static_cast<float>(v.h4_dbc) : kMissing;
        c[10] = ok ? static_cast<float>(v.snr_db) : kMissing;
        c[11] = static_cast<float>(drive_dbfs);
        c[12] = mark;
        c[13] = pair && v.have_hr ? db(v.hr) : kMissing;
        c[14] = pair && v.have_hr ? deg(v.hr) : kMissing;
        run.table.push_back(c);
        column_freq.push_back(f);
        usable += ok ? 1u : 0u;
    };
    // the 1 kHz value the reader normalizes H1 by, in the result's info
    std::vector<StepValue> values(s.n);
    const auto with_norm = [&](FraResultInfo out, bool have) {
        out.normalized = have ? 1u : 0u;
        out.norm_db = have ? 20.0 * std::log10(std::abs(values[plan.anchor].h1)) : 0.0;
        out.norm_deg = have ? std::arg(values[plan.anchor].h1) * 180.0 / kPi : 0.0;
        return out;
    };
    // The automatic level (auto_level.h; framework_plan.md, Section 143.7; interfaces.md, Section 13.11): one step at
    // a time, each measured before the next is posted, as HP's analysers do. The first point's first step is the
    // schedule's, after the pilot; every other step is a pass of one step at its own drive, posted by the command
    // thread (fra_refine_poll) and placed by the run's offset between input and output. Each try goes to the rule,
    // which accepts the point or gives the drive for the next try; an accepted point's last try gives the next point's
    // first drive. The automatic refinement, when on, adds its points afterwards, each measured the same way from the
    // drive of the point nearest it.
    if (run.auto_level.on) {
        const AutoLevelSettings& al = run.auto_level;
        const double offset = run.info.offset_frames;
        const std::vector<double>& grid = plan.all_freq;
        std::vector<StepValue> avals(grid.size());
        uint32_t steps_done = 0;
        bool first_step = true;  // the schedule's own step, already playing
        // A step of frequency f at amplitude amp (FS), measured into *v: the schedule's first, or a pass of one step;
        // false when the run finished with its cause.
        const auto step_at = [&](double f, double amp, bool second_try, StepValue* v) {
            if (stopped(run)) {
                finish(run, FRA_CANCELLED, "Measurement cancelled.");
                return false;
            }
            uint64_t window, dwell, phase_step, settle;
            if (first_step) {
                first_step = false;
                window = pilot_index + s.prelude + plan.begin[0] + s.settle;
                dwell = plan.dwell[0];
                phase_step = step_of[0];
                settle = s.settle;
            } else {
                run.pass.freq.assign(1, f);
                run.pass.auto_step = true;
                run.pass.amplitude = amp;
                run.pass.counts = second_try ? 1u : 0u;
                run.pass.why = nullptr;
                run.pass_state.store(1, std::memory_order_release);
                // pass_state: 0 idle, 1 asked by the worker, 4 taken by the command thread (fra_refine_poll), 2 posted,
                // 3 refused. The worker waits up to 3 s for the command thread, polling every 1 ms (a step of the
                // automatic level waits on this hand-over at every try, hence the short poll); both are design choices.
                const auto deadline = Clock::now() + 3s;
                uint32_t got = 1;
                for (;;) {
                    got = run.pass_state.load(std::memory_order_acquire);
                    if (got == 2 || got == 3) break;
                    if (got == 1 && (stopped(run) || Clock::now() >= deadline)) {
                        uint32_t asked = 1;  // withdrawn, unless the command thread has taken it meanwhile
                        if (run.pass_state.compare_exchange_strong(asked, 0, std::memory_order_acq_rel)) {
                            if (stopped(run)) finish(run, FRA_CANCELLED, "Measurement cancelled.");
                            else finish(run, FRA_FAILED, "The next step did not start.");
                            return false;
                        }
                        continue;
                    }
                    std::this_thread::sleep_for(1ms);
                }
                run.pass_state.store(0, std::memory_order_relaxed);
                if (got == 3) {
                    finish_with(run, FRA_FAILED, run.pass.why ? run.pass.why : fit("The next step did not start."));
                    return false;
                }
                const FraPass& p = run.pass;
                const uint64_t pass_start = await_output(run, queue, p.ticket);
                if (pass_start == UINT64_MAX) return false;
                const uint64_t pass_index =
                    static_cast<uint64_t>(static_cast<int64_t>(pass_start) + std::llround(offset));
                window = pass_index + p.prelude + p.begin[0] + p.settle;
                dwell = p.dwell[0];
                phase_step = p.step[0];
                settle = p.settle;
            }
            if (!measure(f, phase_step, window, dwell, settle, amp, v)) return false;
            run.end = window + dwell;
            run.done.store(++steps_done, std::memory_order_relaxed);
            return true;
        };
        // what the rule reads of a try: the level held and the largest other (dBFS), from the share at full scale for
        // an input that overflowed (Eq. 525); a level not measured counts as none (-400 dBFS)
        // (-400 dBFS, 1e-20 FS, is the sentinel of auto_level.h's AutoLevelReading for "no level")
        const auto level_db_of = [](double a) { return a > 0.0 && std::isfinite(a) ? 20.0 * std::log10(a) : -400.0; };
        const bool two = info.reference_channel >= 0;
        const auto reading_of = [&](const StepValue& v) {
            AutoLevelReading r;
            const double resp = v.overflow && v.resp_share > 0.0 ? auto_level_from_share(v.resp_share)
                                                                  : level_db_of(v.resp_amp);
            const double ref = !two ? kNaND
                                    : (v.overflow && v.ref_share > 0.0 ? auto_level_from_share(v.ref_share)
                                                                         : level_db_of(v.ref_amp));
            if (al.hold == AL_HOLD_REFERENCE) {
                r.held_dbfs = ref;
                r.other_dbfs = resp;
            } else if (al.hold == AL_HOLD_DIFFERENCE) {
                r.held_dbfs = v.overflow ? -400.0 : level_db_of(v.diff_amp);
                r.other_dbfs = std::max(resp, ref);
            } else {
                r.held_dbfs = resp;
                r.other_dbfs = ref;
            }
            r.overflow = v.overflow;
            return r;
        };
        // A point measured until the rule ends it, from the drive `first` (dBFS): its values, the drive of its last
        // try, its mark and the next point's first drive; false when the run finished with its cause.
        const auto level_point = [&](double f, double first, StepValue* out, double* drive, uint32_t* mark,
                                     double* next) {
            AutoLevelPoint pt;
            pt.drive_dbfs = std::min(first, al.ceiling_dbfs);
            for (bool second = false;; second = true) {
                StepValue v;
                const double at = pt.drive_dbfs;
                if (!step_at(f, std::pow(10.0, at / 20.0), second, &v)) return false;
                const AutoLevelDecision d = auto_level_rule(al, pt, reading_of(v));
                if (d.done) {
                    if (d.mark == AL_CLIPPED) v.valid = false;  // still overflowing at its last try: left out
                    *out = v;
                    *drive = at;
                    *mark = d.mark;
                    *next = d.next_dbfs;
                    return true;
                }
            }
        };
        const auto with_norm_auto = [&](FraResultInfo out, bool have) {
            out.normalized = have ? 1u : 0u;
            out.norm_db = have ? 20.0 * std::log10(std::abs(avals[plan.anchor].h1)) : 0.0;
            out.norm_deg = have ? std::arg(avals[plan.anchor].h1) * 180.0 / kPi : 0.0;
            return out;
        };
        double next = al.start_dbfs;
        for (size_t k = 0; k < grid.size(); ++k) {
            double drive = 0.0;
            uint32_t mark = AL_IN_BAND;
            if (!level_point(grid[k], next, &avals[k], &drive, &mark, &next)) return;
            if (!(plan.hide_anchor && static_cast<int>(k) == plan.anchor))
                add_column(grid[k], avals[k], drive, static_cast<float>(mark));
            if (run.results) {
                const bool have_anchor =
                    plan.anchor >= 0 && static_cast<size_t>(plan.anchor) <= k && avals[plan.anchor].valid;
                publish_result(run, false, RESF_PARTIAL, with_norm_auto(run.info, have_anchor),
                               run.want_from.exchange(-1, std::memory_order_relaxed));
            }
        }
        if (counters.underruns.load(std::memory_order_relaxed) != underruns) {
            finish(run, FRA_FAILED, "Output stream interrupted.");
            return;
        }
        if (output_clipped_on(counters, run.output_mask) != limited) {
            finish(run, FRA_FAILED, "Output reached its level limit.");
            return;
        }
        if (plan.anchor >= 0 && !avals[plan.anchor].valid) {
            finish(run, FRA_FAILED, "The 1 kHz point was too weak.");
            return;
        }
        run.info = with_norm_auto(run.info, plan.anchor >= 0);
        if (usable == 0) {
            finish(run, FRA_FAILED, "No usable response detected.");
            return;
        }
        if (run.refine.on && run.cfg.points >= 2) {
            // the grid's own spacing on u = ln f: points log-spaced from low to high, so neighbours differ by
            // ln(high / low) / (points - 1) (prepare_steps builds them so)
            const double grid_step = std::log(run.cfg.high_hz / run.cfg.low_hz) / static_cast<double>(run.cfg.points - 1);
            int64_t added = 0;
            for (;;) {
                std::vector<size_t> order(run.table.size());
                for (size_t i = 0; i < order.size(); ++i) order[i] = i;
                std::stable_sort(order.begin(), order.end(),
                                 [&](size_t a, size_t b) { return column_freq[a] < column_freq[b]; });
                std::vector<RefinePoint> pts;
                std::vector<double> have;
                for (const size_t i : order) {
                    const auto& c = run.table[i];
                    pts.push_back({std::log(column_freq[i]), c[1], c[2], refine_sigma_db(c[10])});
                    have.push_back(column_freq[i]);
                }
                const int64_t room = run.refine.cap > 0 ? run.refine.cap - added : -1;
                if (room == 0) break;
                const std::vector<double> more =
                    pass_frequencies(refine_positions(pts, grid_step, run.refine, room), have);
                if (more.empty()) break;
                for (const double f : more) {
                    // the first drive: that of the column nearest in ln f
                    size_t near = 0;
                    for (size_t i = 1; i < column_freq.size(); ++i)
                        if (std::abs(std::log(column_freq[i] / f)) < std::abs(std::log(column_freq[near] / f))) near = i;
                    StepValue v;
                    double drive = 0.0, after = 0.0;
                    uint32_t mark = AL_IN_BAND;
                    run.total += 1;  // a point added counts one step more
                    if (!level_point(f, static_cast<double>(run.table[near][11]), &v, &drive, &mark, &after)) return;
                    add_column(f, v, drive, static_cast<float>(mark));
                    if (run.results)
                        publish_result(run, false, RESF_PARTIAL, run.info,
                                       run.want_from.exchange(-1, std::memory_order_relaxed));
                }
                added += static_cast<int64_t>(more.size());
            }
            if (counters.underruns.load(std::memory_order_relaxed) != underruns) {
                finish(run, FRA_FAILED, "Output stream interrupted.");
                return;
            }
            if (output_clipped_on(counters, run.output_mask) != limited) {
                finish(run, FRA_FAILED, "Output reached its level limit.");
                return;
            }
        }
        finish(run, FRA_COMPLETE, "Measurement complete.");
        return;
    }

    for (uint32_t k = 0; k < s.n; ++k) {
        if (stopped(run)) {
            finish(run, FRA_CANCELLED, "Measurement cancelled.");
            return;
        }
        const uint64_t window = pilot_index + s.prelude + plan.begin[k] + s.settle;
        const uint64_t dwell = plan.dwell[k];  // this step's own (plan Section 90, Eq. 335)
        if (!measure(freq[k], step_of[k], window, dwell, s.settle, amplitude, &values[k])) return;
        run.end = window + dwell;
        // a hidden 1 kHz point (outside the range) is not a column
        if (!(plan.hide_anchor && static_cast<int>(k) == plan.anchor))
            add_column(freq[k], values[k], level_db, kMissing);
        run.done.store(k + 1, std::memory_order_relaxed);
        // The points so far as a partial result (the user's choice: not normalized until the 1 kHz point is measured;
        // the result's `normalized` says which).
        if (run.results) {
            const bool have_anchor =
                plan.anchor >= 0 && static_cast<uint32_t>(plan.anchor) <= k && values[plan.anchor].valid;
            // from the column a gateway asked for, if any (the request is served once)
            publish_result(run, false, RESF_PARTIAL, with_norm(run.info, have_anchor),
                           run.want_from.exchange(-1, std::memory_order_relaxed));
        }
    }

    if (counters.underruns.load(std::memory_order_relaxed) != underruns) {
        finish(run, FRA_FAILED, "Output stream interrupted.");
        return;
    }
    if (output_clipped_on(counters, run.output_mask) != limited) {
        finish(run, FRA_FAILED, "Output reached its level limit.");
        return;
    }
    if (plan.anchor >= 0 && !values[plan.anchor].valid) {
        finish(run, FRA_FAILED, "The 1 kHz point was too weak.");
        return;
    }
    run.info = with_norm(run.info, plan.anchor >= 0);
    if (usable == 0) {
        finish(run, FRA_FAILED, "No usable response detected.");
        return;
    }

    // The automatic refinement (framework_plan.md, Section 108.10): passes inside the run, each the rule (refine.h)
    // applied to the table in frequency order, H1's level and phase and the SNR as the table holds them, on ln f with
    // the grid's own spacing; the points it adds measured as a stepped sine of their own that the command thread posts
    // (fra_refine_poll), placed by the run's offset between input and output, without a pilot. The passes end when no
    // interval qualifies or the cap is reached.
    if (run.refine.on && run.cfg.points >= 2) {
        const double grid_step = std::log(run.cfg.high_hz / run.cfg.low_hz) / static_cast<double>(run.cfg.points - 1);
        const double offset = run.info.offset_frames;
        uint32_t measured = s.n;
        int64_t added = 0;
        for (;;) {
            std::vector<size_t> order(run.table.size());
            for (size_t i = 0; i < order.size(); ++i) order[i] = i;
            std::stable_sort(order.begin(), order.end(),
                             [&](size_t a, size_t b) { return column_freq[a] < column_freq[b]; });
            std::vector<RefinePoint> pts;
            std::vector<double> have;
            for (const size_t i : order) {
                const auto& c = run.table[i];
                pts.push_back({std::log(column_freq[i]), c[1], c[2], refine_sigma_db(c[10])});
                have.push_back(column_freq[i]);
            }
            const int64_t room = run.refine.cap > 0 ? run.refine.cap - added : -1;
            if (room == 0) break;
            const std::vector<double> next =
                pass_frequencies(refine_positions(pts, grid_step, run.refine, room), have);
            if (next.empty()) break;
            // the pass handed to the command thread, which posts its stepped sine (fra_refine_poll)
            run.pass.freq = next;
            run.pass.auto_step = false;
            run.pass.why = nullptr;
            run.pass_state.store(1, std::memory_order_release);
            // the same hand-over as a step of the automatic level (pass_state 0, 1, 4, 2 or 3), waiting up to 3 s and
            // polling every 2 ms: design choices
            const auto deadline = Clock::now() + 3s;
            uint32_t got = 1;
            for (;;) {
                got = run.pass_state.load(std::memory_order_acquire);
                if (got == 2 || got == 3) break;
                if (got == 1 && (stopped(run) || Clock::now() >= deadline)) {
                    uint32_t asked = 1;  // withdrawn, unless the command thread has taken it meanwhile
                    if (run.pass_state.compare_exchange_strong(asked, 0, std::memory_order_acq_rel)) {
                        finish(run, FRA_FAILED, "The refinement did not start.");
                        return;
                    }
                    continue;
                }
                std::this_thread::sleep_for(2ms);
            }
            run.pass_state.store(0, std::memory_order_relaxed);
            if (got == 3) {
                finish_with(run, FRA_FAILED, run.pass.why ? run.pass.why : fit("The refinement did not start."));
                return;
            }
            const FraPass& p = run.pass;
            const uint64_t pass_start = await_output(run, queue, p.ticket);
            if (pass_start == UINT64_MAX) return;
            const uint64_t pass_index = static_cast<uint64_t>(static_cast<int64_t>(pass_start) + std::llround(offset));
            for (size_t j = 0; j < p.freq.size(); ++j) {
                if (stopped(run)) {
                    finish(run, FRA_CANCELLED, "Measurement cancelled.");
                    return;
                }
                const uint64_t window = pass_index + p.prelude + p.begin[j] + p.settle;
                StepValue v;
                if (!measure(p.freq[j], p.step[j], window, p.dwell[j], p.settle, amplitude, &v)) return;
                run.end = window + p.dwell[j];
                add_column(p.freq[j], v, level_db, kMissing);
                run.done.store(++measured, std::memory_order_relaxed);
                if (run.results)
                    publish_result(run, false, RESF_PARTIAL, run.info,
                                   run.want_from.exchange(-1, std::memory_order_relaxed));
            }
            added += static_cast<int64_t>(p.freq.size());
        }
        if (counters.underruns.load(std::memory_order_relaxed) != underruns) {
            finish(run, FRA_FAILED, "Output stream interrupted.");
            return;
        }
        if (output_clipped_on(counters, run.output_mask) != limited) {
            finish(run, FRA_FAILED, "Output reached its level limit.");
            return;
        }
    }
    finish(run, FRA_COMPLETE, "Measurement complete.");
}

// The delay alignment alone (code 79; framework_plan.md, Section 89): the pilot of `pilot` frames found on the
// response input and kept for the stepped runs that follow without a reference input.
void run_align(FraRun& run, uint64_t pilot, const GenCommandQueue& queue, const StreamViews& input,
               const StreamViews& output, const OutputCounters& counters, uint64_t capture_start, uint64_t search,
               uint64_t underruns, uint64_t limited) {
    const uint64_t start = await_output(run, queue, run.id);
    if (start == UINT64_MAX) return;
    DelayEstimate delay;
    if (!find_pilot(run, input, output, start, pilot, capture_start, search, run.info.response_channel, &delay)) return;
    if (counters.underruns.load(std::memory_order_relaxed) != underruns) {
        finish(run, FRA_FAILED, "Output stream interrupted.");
        return;
    }
    if (output_clipped_on(counters, run.output_mask) != limited) {
        finish(run, FRA_FAILED, "Output reached its level limit.");
        return;
    }
    run.info.offset_frames = static_cast<double>(capture_start) + delay.lag - static_cast<double>(start);
    keep_found(run, run.info.offset_frames, delay.quality, pilot, false);
    run.done.store(1, std::memory_order_relaxed);
    finish(run, FRA_COMPLETE, "Delay aligned.");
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
    // The time stamps count 100 ns units (qpc_100ns), so a time difference of t units is t * 1e-7 s and
    // t * rate / 1e7 frames. The output frame's capture index is the nearest input block's first index, plus the
    // frames that elapsed between the two stamps, plus the output frame's offset from its own block's device position.
    const double elapsed = output.qpc_100ns >= nearest->qpc_100ns
        ? static_cast<double>(distance) : -static_cast<double>(distance);
    return static_cast<int64_t>(nearest->first_index) + std::llround(elapsed * (rate / 1e7)) +
           static_cast<int64_t>(out_frame) - static_cast<int64_t>(output.device_position);
}

// Any sample above 1e-6 FS (-120 dBFS), the engine's floor of "no signal" (a design choice; a 24-bit converter's LSB
// is 2^-23 = 1.2e-7 FS, so a digitally silent input stays below it).
bool has_signal(const std::vector<float>& data) {
    return std::any_of(data.begin(), data.end(), [](float value) { return std::abs(value) > 1e-6f; });
}

void run_sweep(FraRun& run, const SweepPlan& plan, const GenCommandQueue& queue,
               const StreamViews& input, const StreamViews& output, const OutputCounters& counters,
               uint64_t capture_start, uint64_t search, uint64_t underruns, uint64_t limited) {
    const uint64_t start = await_output(run, queue, run.id);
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
    if (clipped(captured, in_ch, info.response_channel, run.input_format) ||
        (recorded && clipped(captured, in_ch, static_cast<uint32_t>(info.reference_channel), run.input_format))) {
        finish(run, FRA_FAILED, "Input clipped: lower the level.");
        return;
    }
    std::vector<float> reference(plan.record, 0.0f), response(plan.record);
    for (size_t i = 0; i < plan.record; ++i) response[i] = captured[i * in_ch + info.response_channel];
    // The record frame at which the sweep arrives: on ASIO from the tied rings, otherwise from the streams' time stamps;
    // -1 where they give none.
    const int64_t origin = run.tied ? static_cast<int64_t>(start) + run.tied_offset
                           : render_clock.qpc_100ns ? capture_origin(blocks, render_clock, start, run.rate) : -1;
    const int64_t insertion = origin < 0 ? -1 : origin - static_cast<int64_t>(capture_start);
    if (recorded) {
        for (size_t i = 0; i < plan.record; ++i) reference[i] = captured[i * in_ch + info.reference_channel];
    } else {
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
    // b' frames kept ahead of the origin: 0.1 s, or for the synchronised sweep enough for its harmonics' responses
    // (plan, Section 46, Eq. 171)
    // (the 0.1 s lead, b of plan Section 45.4, is a design choice: room for the band limit's ringing ahead of the
    // peak and for the part of a gate that lies before it)
    const auto before = static_cast<int64_t>(plan.ir_before);
    const auto after = static_cast<int64_t>(search + plan.tail);
    const int64_t length = before + after;
    // The noise (plan Section 45.4): the frames [after, after + length) of the impulse response hold the noise of every
    // frequency, and no response, when the record reaches E = after + u0 frames past its end (Eq. 162, with u0 the
    // sweep's arrival, or the latest arrival the record allows, R - T_s, where the time stamps give none). The run
    // records them while the output is silent and divides the longer record as a whole; a record that would pass
    // the ring, an interrupted or clipped stretch, gives no noise estimate rather than a failure.
    const uint64_t arrival = insertion >= 0 && static_cast<uint64_t>(insertion) + plan.frames <= plan.record
        ? static_cast<uint64_t>(insertion) : plan.record - plan.frames;
    // Eq. 162 cancels the record's lead b against the frames kept ahead only when the two are equal; with b' kept
    // the noise frames [a, a + L) need b' - b frames more (Section 46).
    const uint64_t extra = static_cast<uint64_t>(after) + arrival + (plan.ir_before - plan.before);
    uint64_t record = plan.record;
    if (extra <= input.ring.capacity - input.hdr->largest_write_frames &&
        read_window(run, input, capture_start + plan.record, extra, captured, blocks) &&
        !clipped(captured, in_ch, info.response_channel, run.input_format) &&
        !(recorded && clipped(captured, in_ch, static_cast<uint32_t>(info.reference_channel), run.input_format))) {
        record = plan.record + extra;
        response.resize(record);
        reference.resize(record, 0.0f);
        for (size_t i = 0; i < extra; ++i) response[plan.record + i] = captured[i * in_ch + info.response_channel];
        if (recorded)
            for (size_t i = 0; i < extra; ++i)
                reference[plan.record + i] = captured[i * in_ch + info.reference_channel];
    }
    if (stopped(run)) {
        finish(run, FRA_CANCELLED, "Measurement cancelled.");
        return;
    }
    if (counters.underruns.load(std::memory_order_relaxed) != underruns) {
        finish(run, FRA_FAILED, "Output stream interrupted.");
        return;
    }
    const bool with_noise = record > plan.record;
    // A power of two of at least twice the record, so that the circular division acts as a linear one: the causal
    // response stays at the start and the responses ahead of the origin (the synchronised sweep's harmonics, Farina
    // 2000, Section 2, printed p. 5, cited in fra.h) wrap to the end instead of onto it.
    uint32_t fft_length = plan.fft_length;
    while (fft_length < 2 * record) fft_length *= 2;
    run.done.store(2, std::memory_order_relaxed);
    run.state.store(FRA_ANALYZING, std::memory_order_release);

    std::vector<double> circular(fft_length);
    double f1 = 0.0, f2 = 0.0;  // the band played, over which the division regularises (fra_excitation_band)
    fra_excitation_band(run.cfg, run.rate, &f1, &f2);
    if (!fra_sweep_deconvolve(reference.data(), response.data(), static_cast<uint32_t>(record), run.rate,
                               f1, f2, fft_length, circular.data(),
                               [](void* context) { return stopped(*static_cast<FraRun*>(context)); }, &run)) {
        finish(run, FRA_FAILED, "Could not deconvolve the sweep.");
        return;
    }
    run.impulse.resize(static_cast<size_t>(length));
    if (with_noise) {
        run.noise.resize(static_cast<size_t>(length));
        // Adding length maps [-before, after) onto [after, after + length). This puts the noise
        // at the same array offsets as the impulse so that a later gate cuts both identically.
        for (int64_t frame = -before; frame < after; ++frame)
            run.noise[frame + before] = static_cast<float>(circular[(frame + length + fft_length) % fft_length]);
    }
    // Negative lags live at the end of the inverse FFT. Keep their signed frame numbers for the gate.
    // The strongest sample anywhere in this interval sets the peak. A dominant harmonic can therefore
    // be labelled H1 on a synchronised sweep (known limitation in notes/framework/fra_impulse_review.md).
    double peak = 0.0;
    for (int64_t frame = -before; frame < after; ++frame) {
        const double sample = circular[(frame + fft_length) % fft_length];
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
    // The unity path's impulse on the same frames (fra_impulse_review.md, finding 1, option D), computed in the buffer
    // the impulse has left, so that a long sweep needs no second one; without it the result has no unity channel.
    if (fra_sweep_unity(reference.data(), static_cast<uint32_t>(record), run.rate, f1, f2, fft_length,
                        circular.data(), [](void* context) { return stopped(*static_cast<FraRun*>(context)); }, &run)) {
        run.unity.resize(static_cast<size_t>(length));
        for (int64_t frame = -before; frame < after; ++frame)
            run.unity[frame + before] = static_cast<float>(circular[(frame + fft_length) % fft_length]);
    }
    run.impulse_info.first_frame = -before;
    run.first = capture_start;
    run.end = capture_start + record;
    run.done.store(3, std::memory_order_relaxed);
    finish(run, FRA_COMPLETE, "Measurement complete.");
}

// A periodic excitation (periodic noise or an MLS of period N) plays P + 1 periods. The first, the lead-in, lets the
// device, and a filter on the FRA's slot, reach their steady state and is not used. Periods 1 to P of the response,
// and of the reference, are read one at a time as they arrive and summed frame by frame; the means over the P periods
// are then divided on the period's own bins (fra_periodic_deconvolve), which gives the circular impulse response.
// Averaging P periods lowers noise that is not synchronous with the excitation by 10 log10 P dB in power, while the
// periodic response stays as it is; a response longer than N - (the device's delay) folds onto the start of the
// period. The reference is the recorded second input, or the rendered output (without a filter on the FRA's slot,
// the excitation as the generator plays it before the filter) placed on the capture time line by the streams' time
// stamps, as for the sweeps.
void run_periodic(FraRun& run, const SweepPlan& plan, const GenCommandQueue& queue, const StreamViews& input,
                  const StreamViews& output, const OutputCounters& counters, uint64_t capture_start, uint64_t search,
                  uint64_t underruns, uint64_t limited) {
    const uint64_t start = await_output(run, queue, run.id);
    if (start == UINT64_MAX) return;
    const auto& info = run.impulse_info;
    const uint32_t in_ch = input.ring.channels, out_ch = output.ring.channels;
    const uint64_t N = plan.period;
    const uint32_t P = plan.periods;
    const bool recorded = info.reference_channel >= 0;
    const bool unfiltered = !recorded && run.excitation.size() >= 2 * N;  // a filter on the FRA's slot (fra_start)

    // The capture time line: the input index at which output frame `start` arrives, from the time stamps of the
    // render of the lead-in period and of the capture since the start.
    std::vector<float> rendered, captured;
    std::vector<BlockRecord> blocks;
    if (!read_window(run, output, start, N, rendered, blocks)) {
        finish(run, FRA_FAILED, "Rendered excitation incomplete.");
        return;
    }
    BlockRecord render_clock = {};
    for (const auto& block : blocks) {
        if (block.qpc_100ns && block.frames && !(block.flags & (BLK_TIMESTAMP_ERROR | BLK_GAP))) {
            render_clock = block;
            break;
        }
    }
    if (!read_window(run, input, capture_start, plan.before + search, captured, blocks)) {
        finish(run, FRA_FAILED, "Recording incomplete.");
        return;
    }
    const int64_t origin_signed = run.tied ? static_cast<int64_t>(start) + run.tied_offset  // ASIO: the tied rings
                                  : render_clock.qpc_100ns ? capture_origin(blocks, render_clock, start, run.rate) : -1;
    if (origin_signed < static_cast<int64_t>(capture_start)) {
        finish(run, FRA_FAILED, "Could not align the excitation.");
        return;
    }
    const auto origin = static_cast<uint64_t>(origin_signed);
    run.state.store(FRA_MEASURING, std::memory_order_release);

    // The impulse of one period from the mean reference xm and response ym into run.impulse, peak_frame and first_frame
    // set; null, or why it could not be had. The partial results and the complete one use it alike.
    const auto before = static_cast<int64_t>(plan.before);
    const auto n = static_cast<int64_t>(N);
    std::vector<double> circular(N);
    double f1 = 0.0, f2 = 0.0;  // the band played (the MLS plays its whole band) and regularised over
    fra_excitation_band(run.cfg, run.rate, &f1, &f2);
    const auto impulse_of = [&](const std::vector<double>& xm, const std::vector<double>& ym) -> const char* {
        if (!fra_periodic_deconvolve(xm.data(), ym.data(), static_cast<uint32_t>(N), run.rate, f1, f2,
                                     circular.data(),
                                     [](void* context) { return stopped(*static_cast<FraRun*>(context)); }, &run))
            return fit("Could not deconvolve a period.");
        // The whole period, from `before` frames ahead of the origin: delay j (modulo N) is shown at frame j, or at
        // j - N for the last `before` frames of the period.
        run.impulse.resize(static_cast<size_t>(N));
        double peak = 0.0;
        for (int64_t frame = -before; frame < n - before; ++frame) {
            const double sample = circular[static_cast<size_t>((frame + n) % n)];
            run.impulse[static_cast<size_t>(frame + before)] = static_cast<float>(sample);
            if (std::abs(sample) > peak) {
                run.impulse_info.peak_frame = frame;
                peak = std::abs(sample);
            }
        }
        if (!(peak > 0.0)) return fit("No finite impulse response.");
        run.impulse_info.first_frame = -before;
        // the unity path's impulse on the same frames (fra_impulse_review.md, finding 1, option D); none if it fails
        run.unity.clear();
        if (fra_periodic_unity(xm.data(), static_cast<uint32_t>(N), run.rate, f1, f2, circular.data(),
                               [](void* context) { return stopped(*static_cast<FraRun*>(context)); }, &run)) {
            run.unity.resize(static_cast<size_t>(N));
            for (int64_t frame = -before; frame < n - before; ++frame)
                run.unity[static_cast<size_t>(frame + before)] =
                    static_cast<float>(circular[static_cast<size_t>((frame + n) % n)]);
        }
        return nullptr;
    };
    // the engine's 1e-6 FS floor of "no signal", as has_signal
    const auto silent = [](const std::vector<double>& v) {
        return std::none_of(v.begin(), v.end(), [](double value) { return std::abs(value) > 1e-6; });
    };
    // The noise (plan Section 45.3): the alternating sums of the periods, sy and sx, after each period, and their values
    // ey and ex after the latest even count of periods. For the mean of `count` periods, d = e / sqrt(P' count) with
    // P' = 2 floor(count / 2) holds noise of the mean's variance and no response (Eq. 159); its division (Eq. 160) goes
    // to run.noise on the frames of run.impulse. A reference taken from the output is periodic and has no noise (dx
    // null). Returns false, and leaves run.noise empty, for one period or a failed division.
    // Why e / sqrt(P' count): over an even number P' of periods the alternating sum sum_p (-1)^p y_p cancels the
    // periodic response exactly (as many + as - copies), and adds P' independent noises of variance sigma^2 each, a
    // variance P' sigma^2. The mean of `count` periods carries noise of variance sigma^2 / count. Dividing the
    // alternating sum by sqrt(P' count) gives P' sigma^2 / (P' count) = sigma^2 / count, the same variance, with no
    // response in it (plan Eq. 159 writes the same factor as sqrt(P' / P) / P').
    std::vector<double> sy(N, 0.0), sx(recorded ? N : 0, 0.0), ey(N, 0.0), ex(recorded ? N : 0, 0.0), dy(N), dx;
    std::vector<double> circular_noise(N);
    const auto noise_of = [&](const std::vector<double>& xm, const std::vector<double>& ym, uint32_t count) {
        run.noise.clear();
        const uint32_t even = count & ~1u;
        if (even == 0) return false;
        const double scale = 1.0 / std::sqrt(static_cast<double>(even) * count);
        for (uint64_t i = 0; i < N; ++i) dy[i] = ey[i] * scale;
        if (recorded) {
            dx.resize(N);
            for (uint64_t i = 0; i < N; ++i) dx[i] = ex[i] * scale;
        }
        if (!fra_periodic_noise(xm.data(), ym.data(), recorded ? dx.data() : nullptr, dy.data(),
                                static_cast<uint32_t>(N), run.rate, f1, f2, circular_noise.data(),
                                [](void* context) { return stopped(*static_cast<FraRun*>(context)); }, &run))
            return false;
        run.noise.resize(static_cast<size_t>(N));
        for (int64_t frame = -before; frame < n - before; ++frame)
            run.noise[static_cast<size_t>(frame + before)] =
                static_cast<float>(circular_noise[static_cast<size_t>((frame + n) % n)]);
        return true;
    };

    std::vector<double> x(N, 0.0), y(N, 0.0), xm, ym;
    for (uint32_t p = 1; p <= P; ++p) {
        if (stopped(run)) {
            finish(run, FRA_CANCELLED, "Measurement cancelled.");
            return;
        }
        if (!recorded && !unfiltered) {  // the output renders ahead of the capture: read its period p first
            if (!read_window(run, output, start + p * N, N, rendered, blocks)) {
                finish(run, FRA_FAILED, "Rendered excitation incomplete.");
                return;
            }
            for (uint64_t i = 0; i < N; ++i) x[i] += rendered[i * out_ch + info.output_channel];
        }
        if (!read_window(run, input, origin + p * N, N, captured, blocks)) {
            finish(run, FRA_FAILED, "Input stream interrupted.");
            return;
        }
        if (clipped(captured, in_ch, info.response_channel, run.input_format) ||
            (recorded && clipped(captured, in_ch, static_cast<uint32_t>(info.reference_channel), run.input_format))) {
            finish(run, FRA_FAILED, "Input clipped: lower the level.");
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
        for (uint64_t i = 0; i < N; ++i) y[i] += captured[i * in_ch + info.response_channel];
        if (recorded)
            for (uint64_t i = 0; i < N; ++i) x[i] += captured[i * in_ch + info.reference_channel];
        const double sign = (p & 1u) ? -1.0 : 1.0;  // (-1)^p of Eq. (159)
        for (uint64_t i = 0; i < N; ++i) sy[i] += sign * captured[i * in_ch + info.response_channel];
        if (recorded)
            for (uint64_t i = 0; i < N; ++i) sx[i] += sign * captured[i * in_ch + info.reference_channel];
        if ((p & 1u) == 0) {
            ey = sy;
            if (recorded) ex = sx;
        }
        run.done.store(p, std::memory_order_relaxed);
        // The impulse of the average so far as a partial result, after every period but the last (whose result is the
        // complete one below); a period whose average cannot be deconvolved yet is skipped.
        if (run.results && p < P) {
            xm.resize(N);
            ym.resize(N);
            for (uint64_t i = 0; i < N; ++i) {
                xm[i] = unfiltered ? run.excitation[N + i] : x[i] / p;
                ym[i] = y[i] / p;
            }
            if (!silent(xm) && !silent(ym) && impulse_of(xm, ym) == nullptr) {
                noise_of(xm, ym, p);
                const uint32_t periods = run.impulse_info.periods;
                run.impulse_info.periods = p;
                run.first = origin + N;
                run.end = origin + (static_cast<uint64_t>(p) + 1) * N;
                publish_result(run, true, RESF_PARTIAL, run.info);
                run.impulse_info.periods = periods;
            }
        }
    }
    // the means over the P periods; with a filter, one period of the excitation as played before it (any period after
    // the lead-in is the same)
    for (uint64_t i = 0; i < N; ++i) {
        x[i] = unfiltered ? run.excitation[N + i] : x[i] / P;
        y[i] /= P;
    }
    std::vector<float>().swap(run.excitation);  // not needed any more
    if (silent(x)) {
        finish(run, FRA_FAILED, "The reference was too weak.");
        return;
    }
    if (silent(y)) {
        finish(run, FRA_FAILED, "The response was too weak.");
        return;
    }
    run.state.store(FRA_ANALYZING, std::memory_order_release);

    if (const char* why = impulse_of(x, y)) {
        finish_with(run, FRA_FAILED, why);
        return;
    }
    noise_of(x, y, P);
    run.first = origin + N;
    run.end = origin + (static_cast<uint64_t>(P) + 1) * N;
    run.done.store(P + 1, std::memory_order_relaxed);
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
    // the trigger input is scanned in chunks of rate / 100 frames, 10 ms (a design choice), at least one frame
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
            // The sign selects the crossing direction. First see a sample on the other side of the
            // threshold so that starting the run above a positive threshold cannot trigger it immediately.
            const bool crossed = level > 0 ? value >= level : value <= level;
            if (!crossed) { armed = true; continue; }
            if (!armed || cursor + i < before) continue;
            const uint64_t first = cursor + i - before;
            const uint64_t n = before + tail;
            run.done.store(1, std::memory_order_relaxed);
            run.state.store(FRA_MEASURING, std::memory_order_release);
            // The noise (plan Section 45.5): the n frames before the recorded ones, read now while the ring still holds
            // them; none if it does not, or if they clipped.
            std::vector<float> pre;
            bool have_pre = first >= n && read_window(run, input, first - n, n, data, blocks) &&
                            !clipped(data, channels, info.response_channel, run.input_format);
            if (have_pre) {
                pre.resize(n);
                for (uint64_t j = 0; j < n; ++j) pre[j] = data[j * channels + info.response_channel];
            }
            if (!read_window(run, input, first, n, data, blocks)) {
                finish(run, FRA_FAILED, "Recording interrupted.");
                return;
            }
            if (clipped(data, channels, info.response_channel, run.input_format) ||
                (info.reference_channel >= 0 && clipped(data, channels, trigger, run.input_format))) {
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
            // With one input, y already holds the recorded pulse, with the trigger at index before.
            // With two, the same index must hold lag zero after division by the recorded reference.
            // The modulo below unwraps the negative lags into the preceding samples.
            if (info.reference_channel >= 0) {
                std::vector<float> x(n);
                for (uint64_t j = 0; j < n; ++j) x[j] = data[j * channels + trigger];
                // the smallest power of two of at least 2 n (fra_sweep_deconvolve asks for n <= n_fft / 2 and
                // n_fft >= 4), so that the division is linear, not circular, as for the sweeps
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
                // the frames before divided by the triggered reference's spectrum, as the impulse is
                if (have_pre && fra_sweep_deconvolve(x.data(), pre.data(), static_cast<uint32_t>(n), run.rate,
                                                     info.low_hz, info.high_hz, fft, ir.data(),
                                                     [](void* context) { return stopped(*static_cast<FraRun*>(context)); },
                                                     &run)) {
                    for (uint64_t j = 0; j < n; ++j) pre[j] = static_cast<float>(ir[(fft + j - before) % fft]);
                } else {
                    have_pre = false;
                }
                // the unity path's impulse on the same frames (fra_impulse_review.md, finding 1, option D)
                if (fra_sweep_unity(x.data(), static_cast<uint32_t>(n), run.rate, info.low_hz, info.high_hz, fft,
                                    ir.data(), [](void* context) { return stopped(*static_cast<FraRun*>(context)); },
                                    &run)) {
                    run.unity.resize(n);
                    for (uint64_t j = 0; j < n; ++j) run.unity[j] = static_cast<float>(ir[(fft + j - before) % fft]);
                }
            }
            if (have_pre) run.noise = std::move(pre);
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

// The external mode (framework_plan.md, Sections 176.9 and 176.10): what fra_start_free, or fra_start_external for
// more than one hit, prepares and the worker owns while it runs. Not copied: it holds the cross-spectrum's memory and,
// running free, the reader's.
struct XPlan {
    XSpectrum xs = {};
    bool xs_ready = false;
    StreamReader reader = {};  // running free only: the FRA's own reader of the input ring (stream_reader.h)
    bool reader_ready = false;
    uint32_t mode = 1;  // which form: 1 running free (fra_start_free), 2 a record per hit (XResponseResultInfo::mode)
    uint32_t channels = 0;              // the input stream's channels, interleaved in each frame
    uint32_t response = 0, reference = 0;  // the response and reference inputs, zero-based
    // Running free, the response's lag behind the reference (FraSettings::delay_s) in frames, split in two: `delay`,
    // its whole frames, by which `line` holds the reference back, and `fraction`, the part of a frame left over, which
    // xspec_response removes as a phase, multiplying each bin's H by e^(2 pi i f fraction / fs).
    uint64_t delay = 0;
    double fraction = 0.0;
    std::vector<float> line;  // the reference's last `delay` frames, a ring: the delay line
    // Running free: a piece's pairs of a delayed reference frame and a response frame, for xspec_feed. Per hit: a
    // record's force and response, their offsets removed, before the windows.
    std::vector<float> x, y;
    std::vector<double> h1, h2, coherence;  // xspec_response's estimates for every bin, filled when publishing
    uint32_t first_bin = 0, points = 0;     // the published bins: from first_bin, `points` of them, Start to Stop
    // Per hit (fra_start_external with more than one hit):
    uint32_t hits = 0;        // the hits to average before the run completes (FraSettings::hits)
    // the time constant tau_w in seconds of the exponential window e^(-t / tau_w) that weights the response from the
    // trigger on, so that a ringing response dies away within the record; it adds 1 / tau_w to every mode's decay rate
    // (plan Eq. 577). 0: no window. FraSettings::tau_w_s explains it in full.
    double tau_w_s = 0.0;
    // a record's frames: `before` ahead of the trigger's crossing (0.1 s, as the single hit's), `tail` after it (the
    // Decay tail); the crossing is frame `before` of the record
    uint64_t before = 0, tail = 0;
    // the two windows of a record, one weight per frame: wx on the force (force_window: 1 over the pulse, 0 away from
    // it, to keep the noise before and after the hit out), wy on the response (the exponential window above)
    std::vector<double> wx, wy;
    XPlan() = default;
    XPlan(const XPlan&) = delete;
    XPlan& operator=(const XPlan&) = delete;
    ~XPlan() {
        if (xs_ready) xspec_free(&xs);
        if (reader_ready) reader_free(&reader);
    }
};

// The external mode's estimate into its slot (results_layout.h, RES_XRESPONSE; interfaces.md, Section 13.14): the
// band's bins, with H1, H2, the coherence and the SNR of Eq. 575, and the counts of what the run met. No values until
// a segment has been averaged; the coherence and the SNR from the second segment on, since one segment's coherence is 1
// whatever the signals (xspectrum.h).
void publish_x(const FraRun& run, XPlan& p, uint64_t breaks, uint32_t flags) {
    if (!run.results) return;
    const XSpectrum& s = p.xs;
    const uint64_t m = s.segments;
    const uint32_t points = m > 0 ? p.points : 0u;
    if (points > 0) xspec_response(&s, p.fraction, p.h1.data(), p.h2.data(), p.coherence.data(), nullptr, nullptr);
    const double equivalent = xspec_equivalent(&s);
    const double fs = run.rate, nfft = s.cfg.nfft;
    ResultBuffer* b = results_begin(run.results, kXResponseSlot);
    b->kind = RES_XRESPONSE;
    b->channels = kXRows;
    b->points = points;
    b->flags = flags | (run.filtered_input ? static_cast<uint32_t>(RESF_FILTERED) : 0u);
    // the response's frames averaged: from the first segment's first frame to the newest segment's end
    b->first_index = m > 0 ? s.first_start : 0;
    b->end_index = m > 0 ? s.last_start + s.cfg.nfft : 0;
    b->trigger_time = 0.0;
    b->x0 = p.first_bin * fs / nfft;
    b->dx = fs / nfft;
    b->sample_rate = fs;
    b->segments = m;
    b->window = s.cfg.window;
    b->average = s.cfg.average;
    b->average_count = p.mode == 2 ? p.hits : 0u;
    b->scaling = 0;
    // running free, the Hann window's normalized equivalent noise bandwidth, N S2 / S1^2 = 1.5000 bins (Heinzel's
    // report, [H] in spectrum.cpp, p. 31, Eq. 71; the definition is its Eq. 21, p. 14); per hit the two inputs have
    // windows of their own and the field has no single value
    b->enbw_bins = p.mode == 2 ? kNaND : 1.5;
    b->nfft = s.cfg.nfft;
    b->hop = s.cfg.hop;
    b->equivalent_segments = equivalent;
    XResponseResultInfo info = {};
    info.run_id = run.id;
    info.segments = m;
    info.rejected = s.rejected;
    info.breaks = breaks;
    info.missed = p.reader.missed_total;
    info.equivalent = equivalent;
    info.delay_frames = static_cast<double>(p.delay) + p.fraction;
    info.tau_w_s = p.mode == 2 ? p.tau_w_s : 0.0;
    info.nfft = s.cfg.nfft;
    info.hop = s.cfg.hop;
    info.mode = p.mode;
    info.response_channel = p.response;
    info.reference_channel = static_cast<int32_t>(p.reference);
    info.first_bin = p.first_bin;
    info.hits = p.mode == 2 ? p.hits : 0u;
    info.low_hz = static_cast<float>(run.cfg.low_hz);
    info.high_hz = static_cast<float>(run.cfg.high_hz);
    std::memcpy(b->pad, &info, sizeof(info));
    float* v = results_values(b);
    // a gain in dB and a phase in degrees, NaN where the estimate is 0 or not finite (an input without power)
    const auto gain = [](double re, double im) {
        const double a = std::hypot(re, im);
        return a > 0.0 && std::isfinite(a) ? static_cast<float>(20.0 * std::log10(a)) : kMissing;
    };
    const auto phase = [](double re, double im) {
        const double a = std::hypot(re, im);
        return a > 0.0 && std::isfinite(a) ? static_cast<float>(std::atan2(im, re) * 180.0 / kPi) : kMissing;
    };
    for (uint32_t c = 0; c < points; ++c) {
        const uint32_t k = p.first_bin + c;
        const double h1r = p.h1[2 * size_t{k}], h1i = p.h1[2 * size_t{k} + 1];
        const double h2r = p.h2[2 * size_t{k}], h2i = p.h2[2 * size_t{k} + 1];
        v[c] = static_cast<float>(k * fs / nfft);
        v[points + c] = gain(h1r, h1i);
        v[2 * size_t{points} + c] = phase(h1r, h1i);
        v[3 * size_t{points} + c] = gain(h2r, h2i);
        v[4 * size_t{points} + c] = phase(h2r, h2i);
        float coherence = kMissing, snr_db = kMissing;
        if (m >= 2 && std::isfinite(p.coherence[k])) {
            // The SNR of the averaged estimate, framework_plan.md Eq. 575's right side, M gamma^2 / (1 - gamma^2) with
            // M the equivalent count of segments (xspec_equivalent, plan Eq. 578): the user's choice of Section 176.8.
            // A coherence of 1 (no noise at all; rounding may also give a hair above 1) is stored as 200 dB and an
            // estimate at or below 0.001 as -30 dB, the stepped sine's bounds (run_steps, keep_snr).
            const double g = std::clamp(p.coherence[k], 0.0, 1.0);
            const double snr = g >= 1.0 ? 1e20 : equivalent * g / (1.0 - g);
            coherence = static_cast<float>(g);
            snr_db = static_cast<float>(10.0 * std::log10(std::clamp(snr, 1e-3, 1e20)));
        }
        v[5 * size_t{points} + c] = coherence;
        v[6 * size_t{points} + c] = snr_db;
    }
    results_publish(run.results, kXResponseSlot, b);
}

// The external mode's worker (framework_plan.md, Sections 176.9 and 176.10; Figure 514): a reader of its own takes the
// input's pieces of continuous data; the reference passes through a line of the delay's whole frames; each pair of a
// delayed reference frame and a response frame goes to the cross-spectrum, a piece after a break starting a new
// segment. The estimate goes into the slot about every 0.25 s while anything changed. A stop ends the run complete with
// the average so far; an input that delivers nothing for 3 s ends it failed, the average kept.
void run_free(FraRun& run, XPlan& p) {
    XSpectrum& s = p.xs;
    // 0.25 s between results: the gateway's own poll of a running FRA (gateway/src/fra.cpp), so that each poll finds a
    // fresh one; the 4 ms poll of the reader and the 3 s after which an input that delivers nothing is taken as lost
    // are read_window's design choices
    constexpr auto kPublishEvery = 250ms;
    constexpr auto kStalledAfter = 3s;
    const uint32_t ch = p.channels;
    uint64_t breaks = 0;
    bool started = false;
    uint64_t filled = 0, pos = 0;  // the delay line's frames since the last break (up to `delay`) and its oldest slot
    auto last_data = Clock::now();
    auto next_publish = last_data + kPublishEvery;
    // what the last result showed: a new one goes out when any of it changed
    uint64_t shown_segments = 0, shown_rejected = 0, shown_breaks = 0, shown_missed = 0;
    bool lost = false;
    while (!stopped(run)) {
        const ReadResult r = reader_poll(&p.reader);
        const auto now = Clock::now();
        if (r.missed > 0) {
            std::printf("FRA: the external mode's reader missed %llu frames, overwritten in the input ring before it "
                        "read them; the segment being filled was dropped\n",
                        static_cast<unsigned long long>(r.missed));
            std::fflush(stdout);
        }
        if (r.frames > 0) last_data = now;
        for (uint32_t k = 0; k < r.n_pieces; ++k) {
            const DataPiece& pc = r.pieces[k];
            if (pc.after_break) {
                if (started) ++breaks;
                xspec_break(&s);
                filled = 0;
                pos = 0;
            }
            started = true;
            const float* data = p.reader.buf + (pc.first_index - r.first_index) * ch;
            uint64_t n = 0, pair_first = 0;
            for (uint64_t i = 0; i < pc.frames; ++i) {
                float xv = data[i * ch + p.reference];
                const float yv = data[i * ch + p.response];
                if (p.delay > 0) {  // the reference `delay` frames back, once the line holds that many since the break
                    const float back = p.line[pos];
                    p.line[pos] = xv;
                    if (++pos == p.delay) pos = 0;
                    if (filled < p.delay) {
                        ++filled;
                        continue;
                    }
                    xv = back;
                }
                if (n == 0) pair_first = pc.first_index + i;
                p.x[n] = xv;
                p.y[n] = yv;
                ++n;
            }
            if (n > 0) xspec_feed(&s, p.x.data(), 1, p.y.data(), 1, n, pair_first);
        }
        const uint64_t m = s.segments;
        run.done.store(static_cast<uint32_t>(std::min<uint64_t>(m, UINT32_MAX)), std::memory_order_relaxed);
        if (now >= next_publish) {
            next_publish = now + kPublishEvery;
            if (m != shown_segments || s.rejected != shown_rejected || breaks != shown_breaks ||
                p.reader.missed_total != shown_missed) {
                publish_x(run, p, breaks, RESF_PARTIAL);
                shown_segments = m;
                shown_rejected = s.rejected;
                shown_breaks = breaks;
                shown_missed = p.reader.missed_total;
            }
        }
        if (now - last_data >= kStalledAfter) {  // the thread that writes the input may be stalled: on the console
            std::printf("FRA: the input delivered no frames for 3 s while the external mode averaged; the capture "
                        "thread may be stalled, or the device lost; %llu segments averaged are kept\n",
                        static_cast<unsigned long long>(m));
            std::fflush(stdout);
            lost = true;
            break;
        }
        // read again at once while the reader is behind (it returned a full buffer), else after 4 ms
        if (r.frames < p.reader.buf_frames) std::this_thread::sleep_for(4ms);
    }
    // the average so far is the run's result, in the slot before the state changes, so that a gateway that sees the
    // run end finds it there; a stop completes the run (the user's choice of Section 176.9: it runs until stopped)
    publish_x(run, p, breaks, lost ? RESF_PARTIAL : RESF_COMPLETE);
    run.message = lost ? fit("The input stopped: the average so far is kept.") : fit("Averaging stopped.");
    run.state.store(lost ? FRA_FAILED : FRA_COMPLETE, std::memory_order_release);
}

// The force window of a hit's record and the test for a second hit (framework_plan.md, Section 176.3; the rule written
// down at the build, Section 176.11). f[i] = s x[i] is the force in the trigger's direction s, its offset removed,
// and c the crossing's frame, where f first reached `at`, the trigger level less the offset. The pulse's peak is the
// largest f from c until f falls below `at` again, and its end e the first frame after the peak at which f is at most
// a tenth of the peak; m = e - c, at least one frame. The window w is 1 from c - m to e + m, a half cosine over m
// frames on either side and 0 beyond: m covers the pulse's rise before the crossing, which is shorter than its fall
// after it whenever the crossing lies above a tenth of the peak, and once more beyond its end. A second hit is a frame
// after the window, from e + 2 m on, at which f reaches `at` again; the function then returns false. A pulse that does
// not fall to a tenth of its peak within the record leaves the window open, 1 at every frame, and no second hit is
// looked for.
bool force_window(const float* x, uint64_t n, uint64_t c, double s, double at, double* w) {
    uint64_t i = c, top = c;
    double peak = s * x[c];
    while (i < n && s * x[i] >= at) {
        if (s * x[i] > peak) {
            peak = s * x[i];
            top = i;
        }
        ++i;
    }
    uint64_t e = top;
    while (e < n && s * x[e] > 0.1 * peak) ++e;
    if (e >= n) {
        std::fill(w, w + n, 1.0);
        return true;
    }
    const double m = static_cast<double>(std::max<uint64_t>(1, e - c));
    const double rise = static_cast<double>(c) - 2.0 * m, flat = static_cast<double>(c) - m;
    const double fall = static_cast<double>(e) + m, end = static_cast<double>(e) + 2.0 * m;
    for (i = 0; i < n; ++i) {
        const double t = static_cast<double>(i);
        if (t <= rise || t >= end) w[i] = 0.0;
        else if (t < flat) w[i] = 0.5 - 0.5 * std::cos(kPi * (t - rise) / m);
        else if (t <= fall) w[i] = 1.0;
        else w[i] = 0.5 + 0.5 * std::cos(kPi * (t - fall) / m);
    }
    for (i = e + 2 * static_cast<uint64_t>(m); i < n; ++i)
        if (s * x[i] >= at) return false;
    return true;
}

// A hit's record of n frames, the crossing `before` frames in, into the cross-spectrum (run_hits); false, nothing
// averaged, if an input reaches 0.999 FS in it or the force holds a second hit. Each input's offset is the mean of the
// first half of the lead, where the pulse has not begun; the reference (the force) takes the force window, and the
// response the exponential window e^(-(i - before) / tau) from the crossing on (none for tau 0), which scales nothing
// at the hit (plan Section 176.6) and adds the decay rate 1 / tau_w to every mode (Eq. 577).
bool take_record(XPlan& p, const std::vector<float>& rec, uint32_t channels, uint64_t n, double level, double tau,
                 uint64_t first) {
    const uint64_t before = p.before;
    // 0.999 FS: the overload level of the free run, the spectrum and the correlation averager (plan Section 51.2)
    for (uint64_t i = 0; i < n; ++i)
        if (std::fabs(rec[i * channels + p.reference]) >= 0.999f || std::fabs(rec[i * channels + p.response]) >= 0.999f)
            return false;
    const uint64_t lead = std::max<uint64_t>(1, before / 2);
    double mx = 0.0, my = 0.0;
    for (uint64_t i = 0; i < lead; ++i) {
        mx += rec[i * channels + p.reference];
        my += rec[i * channels + p.response];
    }
    mx /= static_cast<double>(lead);
    my /= static_cast<double>(lead);
    for (uint64_t i = 0; i < n; ++i) {
        p.x[i] = static_cast<float>(rec[i * channels + p.reference] - mx);
        p.y[i] = static_cast<float>(rec[i * channels + p.response] - my);
    }
    // the trigger level on the force without its offset: s (raw) >= |level| is s (raw - mx) >= |level| - s mx; a level
    // below the offset (the trigger meant for another offset) keeps a hair above 0
    const double s = level > 0 ? 1.0 : -1.0;
    const double at = std::max(std::fabs(level) - s * mx, 1e-9);
    if (!force_window(p.x.data(), n, before, s, at, p.wx.data())) return false;
    if (tau > 0.0)
        for (uint64_t i = 0; i < n; ++i)
            p.wy[i] = i < before ? 1.0 : std::exp(-static_cast<double>(i - before) / tau);
    return xspec_add_record(&p.xs, p.x.data(), 1, p.y.data(), 1, static_cast<uint32_t>(n), p.wx.data(),
                            tau > 0.0 ? p.wy.data() : nullptr, first);
}

// The External trigger averaged over hits (framework_plan.md, Sections 176.3 and 176.9; the user's choice a2 of Section
// 176.8): the reference input, the force, is scanned for the Trigger level as run_external scans its trigger input,
// armed by a frame on the other side first. Each hit's record, from `before` frames ahead of the crossing to the Decay
// tail after it, goes into the cross-spectrum (take_record); a record that cannot be read, that overloads or that holds
// a second hit is left out and counted, and the trigger is armed again after the record. A gap in the trigger input is
// stepped over. The estimate goes into the slot after every hit. The run completes at the hits asked for; a stop keeps
// the hits so far (none: cancelled); no hit within the Trigger timeout, which counts from the start and from each hit,
// ends it, the hits so far kept.
void run_hits(FraRun& run, const StreamViews& input, XPlan& p, double level, double wait_s) {
    XSpectrum& s = p.xs;
    const uint32_t channels = input.ring.channels;
    const uint64_t before = p.before, n = p.before + p.tail;
    // the trigger input scanned in chunks of rate / 100 frames, 10 ms, as run_external scans it
    const uint64_t chunk = std::max(1u, run.rate / 100);
    // the exponential window's time constant tau_w in frames, for take_record (0: no window on the response)
    const double tau = p.tau_w_s * run.rate;
    const auto wait = std::chrono::duration<double>(wait_s);
    uint64_t cursor = ring_write_count(&input.ring);
    bool armed = false;
    std::vector<float> data, rec;
    std::vector<BlockRecord> blocks;
    auto deadline = Clock::now() + wait;
    while (!stopped(run) && s.segments < p.hits) {
        if (Clock::now() >= deadline) break;  // no hit within the Trigger timeout
        if (ring_write_count(&input.ring) < cursor + chunk) {
            std::this_thread::sleep_for(4ms);
            continue;
        }
        if (!read_window(run, input, cursor, chunk, data, blocks)) {
            // a gap, or frames overwritten, in the trigger input: stepped over to the newest frame and the trigger
            // armed again; an input that delivers nothing ends the run at the timeout
            cursor = std::max(cursor + chunk, ring_write_count(&input.ring));
            armed = false;
            continue;
        }
        uint64_t hit = UINT64_MAX;
        for (uint64_t i = 0; i < chunk; ++i) {
            const float value = data[i * channels + p.reference];
            const bool crossed = level > 0 ? value >= level : value <= level;
            if (!crossed) {
                armed = true;
                continue;
            }
            if (armed && cursor + i >= before) {
                hit = cursor + i;
                break;
            }
        }
        if (hit == UINT64_MAX) {
            cursor += chunk;
            continue;
        }
        const uint64_t first = hit - before;
        run.state.store(FRA_MEASURING, std::memory_order_release);
        bool kept = read_window(run, input, first, n, rec, blocks);
        if (stopped(run)) break;
        if (kept) kept = take_record(p, rec, channels, n, level, tau, first);
        if (!kept) ++s.rejected;
        run.done.store(static_cast<uint32_t>(std::min<uint64_t>(s.segments, UINT32_MAX)), std::memory_order_relaxed);
        publish_x(run, p, 0, RESF_PARTIAL);
        run.state.store(FRA_ALIGNING, std::memory_order_release);
        cursor = first + n;
        armed = false;
        deadline = Clock::now() + wait;
    }
    // the last result, in the slot before the state changes (run_free)
    const uint64_t m = s.segments;
    const bool all = m >= p.hits, halted = !all && stopped(run);
    publish_x(run, p, 0, all || (halted && m > 0) ? RESF_COMPLETE : RESF_PARTIAL);
    if (all) {
        run.message = fit("Measurement complete.");
        run.state.store(FRA_COMPLETE, std::memory_order_release);
    } else if (halted) {
        run.message = m > 0 ? fit("Averaging stopped.") : fit("Measurement cancelled.");
        run.state.store(m > 0 ? FRA_COMPLETE : FRA_CANCELLED, std::memory_order_release);
    } else {  // the Trigger timeout
        run.message = m > 0 ? fit("Trigger timed out: the hits so far are kept.") : fit("External trigger timed out.");
        run.state.store(FRA_FAILED, std::memory_order_release);
    }
}
}

uint64_t fra_pilot_search(uint64_t search, uint64_t pilot, const StreamViews& input, double extra_s) {
    const uint64_t room = input.ring.capacity - input.hdr->largest_write_frames;
    // at most 10^6 s (the engine's option refuses more), 7.7e11 frames at 768 kHz: inside 64 bits
    const uint64_t extra = extra_s > 0.0 ? static_cast<uint64_t>(std::llround(extra_s * input.hdr->sample_rate)) : 0;
    const uint64_t fits = room > pilot ? room - pilot : 0;
    return std::max(search, std::min(search + extra, fits));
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
    // rendered in blocks of at most 4096 frames, a design choice of block size (gen_render takes a 32-bit count)
    for (uint64_t first = 0; ok && first < frames;) {
        const uint32_t n = static_cast<uint32_t>(std::min<uint64_t>(4096, frames - first));
        gen_render(g.get(), first, n, out.data() + first);
        first += n;
    }
    g->n_sources = 0;  // the table belongs to the caller's source: gen_free must not free it, and nothing else is owned
    return ok;
}

// The stepped sine of `freqs` (distinct, in the order played) for the run's settings into `staging`, which must be
// empty: each step's settle, its dwell (the longer of the minimum dwell and 16 of its periods, plan Eq. 335), its 5 ms
// ramps and its 20 ms gap, after `pilot` frames of noise and `prelude_s` of silence; the schedule's own copies into
// `plan`, the source keeping its memory. The caller has checked the longest dwell against the input ring. A run's grid
// uses it (prepare_steps) and so does each pass of the automatic refinement, without a pilot, and each step of the
// automatic level, without a pilot or silence, since the step before has ramped out (fra_refine_poll).
// The times (plan Section 90.2, Eq. 336, and Section 24.6): 0.10 s of silence after the 0.35 s pilot, raised-cosine
// ramps of 5 ms, which lie inside each step's settle (the settle is refused below 5 ms, prepare_steps), and a gap of
// 20 ms after each step's ramp-down. Each is a design choice: the silence separates the pilot from the first step, the
// ramp keeps the step's start and end free of clicks, and the gap leaves the device a moment of silence between
// steps. A step thus lasts settle + dwell + 5 ms + 20 ms (generator.h, gen_add_stepped_sine).
static const char* stage_stepped(const FraSettings& cfg, Generator& staging, const std::vector<double>& freqs,
                                 double amplitude, uint64_t pilot, StepPlan& plan, double prelude_s = 0.10) {
    const uint32_t fs = staging.sample_rate;
    const auto frames = [fs](double seconds) { return static_cast<uint64_t>(std::llround(seconds * fs)); };
    const uint64_t prelude = pilot + frames(prelude_s), ramp = frames(0.005);
    const uint64_t settle = frames(cfg.settle_s), gap = frames(0.02);
    std::vector<uint64_t> dwells;
    try {
        dwells.reserve(freqs.size());
    } catch (const std::exception&) {
        return fit("No memory for that many points.");
    }
    for (const double f : freqs) dwells.push_back(frames(fra_step_dwell_s(cfg.dwell_s, f)));
    const int n = gen_add_stepped_sine_dwells(&staging, fra_output_mask(cfg), freqs.data(), dwells.data(),
                                              static_cast<uint32_t>(freqs.size()), amplitude, settle, ramp, gap, 0);
    if (n < 0) return fit("No memory for the steps.");
    Source& source = staging.src[n];
    // The pilot noise's seed: a fixed value, so that every run plays the same pilot (plan Section 24.6 notes that "the
    // FRA uses a fixed seed"); the value itself was picked at random.
    source.seed = 0x3eda12u;
    source.ramp_frames = static_cast<uint32_t>(ramp);
    source.steps->pilot = pilot;
    source.steps->prelude = prelude;
    plan.steps = *source.steps;
    plan.steps.freq = nullptr;  // the schedule belongs to the source: the run keeps its own copies
    plan.steps.step = nullptr;
    plan.steps.dwell = nullptr;
    plan.steps.begin = nullptr;
    try {
        plan.freq.assign(source.steps->freq, source.steps->freq + source.steps->n);
        plan.step.assign(source.steps->step, source.steps->step + source.steps->n);
        plan.dwell.assign(source.steps->dwell, source.steps->dwell + source.steps->n);
        plan.begin.assign(source.steps->begin, source.steps->begin + source.steps->n + 1);
    } catch (const std::exception&) {
        return fit("No memory for that many points.");
    }
    return nullptr;
}

// With `skip_pilot` (an alignment kept for these streams; framework_plan.md, Section 89) the schedule has no pilot:
// 0.10 s of silence, then the first step. Otherwise `search` becomes the pilot's search, widened by `pilot_extra_s`
// (fra_pilot_search, Sections 89.8 and 89.9).
// With `one_step` (the automatic level; framework_plan.md, Section 143.7) the whole grid goes into plan.all_freq and
// the schedule holds its first step alone, the others being posted one at a time as the run measures.
static const char* prepare_steps(const FraSettings& cfg, Generator& staging, const StreamViews& input,
                                 const StreamViews& output, uint64_t& search, double amplitude, bool skip_pilot,
                                 double pilot_extra_s, StepPlan& plan, bool one_step = false) {
    const uint32_t fs = staging.sample_rate;
    // any number of points (plan Section 57); refused only if the frequencies stop being distinct or memory runs out
    if (cfg.points < 2) return fit("Points: at least 2.");
    // UINT32_MAX - 1: the schedule counts its steps in 32 bits (gen_add_stepped_sine_dwells' n), and a normalised run
    // may add one more, the 1 kHz point
    if (cfg.points > static_cast<int64_t>(UINT32_MAX) - 1) return fit("Too many points for the range.");
    // settle at least the 5 ms ramp it holds; the dwell above 0 and inside the input ring (checked below); no other
    // bound (plan Section 57), the 10^9 s only keeping the frame counts inside 64 bits
    if (!(cfg.settle_s >= 0.005 && cfg.settle_s <= 1e9)) return fit("Settle: at least 5 ms.");
    if (!(cfg.dwell_s > 0.0 && cfg.dwell_s <= 1e9)) return fit("Minimum dwell: above 0 ms.");
    const bool normalize = cfg.reference < 0 && cfg.normalize;
    if (normalize && kAnchorHz >= 0.5 * fs) return fit("Rate too low to normalize.");
    const auto frames = [fs](double seconds) { return static_cast<uint64_t>(std::llround(seconds * fs)); };
    // The pilot of 0.35 s (plan Section 24.6): its delay estimate's scatter halves only at 1.4 s, at 1.05 s more per
    // run (Section 24.6's table: 0.000263 against 0.000133 frame for a pure delay at 192 kHz), and the plan kept
    // 350 ms as the default, a design choice; at 48 kHz it is N = 16 800 frames, so the pilot's acceptance limit
    // kFraPilotSigmas / sqrt(N) is 0.046 (plan Table 211).
    const uint64_t pilot = skip_pilot ? 0 : frames(0.35);
    const double min_frequency = normalize ? std::min(cfg.low_hz, kAnchorHz) : cfg.low_hz;
    // Each step dwells the longer of the minimum dwell and 16 periods of its own frequency (plan Section 90, Eq. 335),
    // so the longest is the lowest frequency's; it must fit in the input ring. One longer than any ring becomes
    // UINT64_MAX before it becomes a frame count, which the ring's check refuses.
    const auto dwell_of = [&cfg](double f) { return fra_step_dwell_s(cfg.dwell_s, f); };
    const double longest_s = dwell_of(min_frequency);
    const uint64_t longest = longest_s * fs < static_cast<double>(input.ring.capacity) ? frames(longest_s) : UINT64_MAX;
    if (!skip_pilot) search = fra_pilot_search(search, pilot, input, pilot_extra_s);
    if (pilot + search > input.ring.capacity - input.hdr->largest_write_frames ||
        pilot > output.ring.capacity - output.hdr->largest_write_frames)
        return fit("Buffers too short to align.");
    if (longest > input.ring.capacity - input.hdr->largest_write_frames) return fit("Dwell too long for the buffers.");
    std::vector<double> freqs;
    try {
        freqs.reserve(static_cast<size_t>(cfg.points) + 1);
    } catch (const std::exception&) {
        return fit("No memory for that many points.");
    }
    // The grid, log-spaced: f_k = f_lo (f_hi / f_lo)^(k / (points - 1)), k = 0 .. points - 1, equal steps of
    // ln(f_hi / f_lo) / (points - 1) on ln f; the last is set to f_hi exactly, since pow may round it a unit off.
    for (int64_t k = 0; k < cfg.points; ++k)
        freqs.push_back(cfg.low_hz * std::pow(cfg.high_hz / cfg.low_hz, static_cast<double>(k) / (cfg.points - 1)));
    freqs.back() = cfg.high_hz;
    // The 1 kHz point: located and compared in single precision, the table's (a float column), so that a grid point
    // that the table would show as 1000 is made exactly 1 kHz rather than a second, indistinguishable column.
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
    // no step dwells longer than `longest`, checked above
    if (one_step) {
        try {
            plan.all_freq = freqs;
        } catch (const std::exception&) {
            return fit("No memory for that many points.");
        }
        return stage_stepped(cfg, staging, std::vector<double>{freqs.front()}, amplitude, pilot, plan);
    }
    return stage_stepped(cfg, staging, freqs, amplitude, pilot, plan);
}

// The level of an impulse method's excitation (interfaces.md, Section 13). `level` is 10^(L/20) for the level L asked
// for (dBFS): the peak, or with cfg.level_rms the rms in dB re a full-scale sine's rms (AES17), so that a sine's rms
// level and its peak level are the same number. For a periodic noise of table peak t_p and table rms t_r the crest
// factor C = t_p / t_r sets the other; an MLS's peak equals its rms (1 / sqrt 2 below a sine of that peak); a sweep is
// a sine. Returns the amplitude to give the source (the table's or the MLS's multiplier, the sweep's peak) and the
// peak and rms as played; the caller refuses a peak above the level limit.
// The arithmetic: a full-scale sine's rms is 1 / sqrt(2) FS, so an rms level L re that rms is an rms of
// 10^(L/20) / sqrt(2) FS, and an rms of r FS reads r sqrt(2) on that scale (rms_aes17). Periodic noise: the table's
// peak t_p and rms t_r give the crest factor t_p / t_r; scaling the table by a gives peak a t_p and rms a t_r, so a
// peak level asks for a = level / t_p (rms = level t_r / t_p) and an rms level for a = (level / sqrt(2)) / t_r. An MLS
// is +-a (gen_add_mls), whose rms is a, its peak; a sweep is a sine of peak `level`.
double fra_excitation_amplitude(const FraSettings& cfg, const Source* noise, uint32_t period, double level,
                                double* peak, double* rms_aes17) {
    const double r2 = std::sqrt(2.0);
    if (noise != nullptr) {  // periodic noise: the table's own peak and rms
        double tp = 0.0, ss = 0.0;
        for (uint32_t i = 0; i < period; ++i) {
            const double v = noise->table[i];
            tp = std::max(tp, std::abs(v));
            ss += v * v;
        }
        const double tr = std::sqrt(ss / period);
        const double rms = cfg.level_rms ? level / r2 : level * tr / tp;  // FS rms
        *peak = rms * tp / tr;
        *rms_aes17 = rms * r2;
        return rms / tr;
    }
    if (cfg.excitation == 4) {  // MLS: +-a
        const double a = cfg.level_rms ? level / r2 : level;
        *peak = a;
        *rms_aes17 = a * r2;
        return a;
    }
    *peak = *rms_aes17 = level;  // a sweep: a sine of this peak
    return level;
}

// The frames of a synchronised sweep's impulse result ahead of the reference origin (framework_plan.md, Section 46,
// Eq. 171): b = max(0.1 s, L ln(K + 1)) with K = min(5, floor(f2/f1)) the highest harmonic read, so that the K-th
// harmonic's response, L ln K ahead of the linear one, and its window are kept; at least `before`, and at most what
// fits in the impulse result (kImpulseMaxFrames) and ahead of the causal part of the circular response.
// K at most 5: plan Section 46 reads harmonics 2 to K = min(5, floor(f2 / f1)), "as many as the band allows up to the
// 5th, the harmonics that the Sweeps page and the Meters page read"; the test ratio >= 6 ? 5 : floor(ratio) is that
// min (for 5 <= ratio < 6 the floor is 5 as well). Keeping L ln(K + 1) ahead of the origin keeps the K-th harmonic's
// response (L ln K ahead, fra.h) and its window up to the place of the next one.
static uint64_t sweep_harmonics_before(double L, double f1, double f2, uint32_t fs, uint64_t before, uint64_t after,
                                       uint32_t fft_length) {
    const double ratio = f2 / f1;
    const int K = ratio >= 6.0 ? 5 : static_cast<int>(std::floor(ratio));
    if (K < 2 || !(L > 0.0)) return before;
    const auto want = static_cast<uint64_t>(std::ceil(L * std::log(static_cast<double>(K + 1)) * fs));
    uint64_t most = kImpulseMaxFrames > after ? kImpulseMaxFrames - after : 0;
    if (fft_length > after) most = std::min<uint64_t>(most, fft_length - after);
    return std::max(before, std::min(want, most));
}

void fra_excitation_band(const FraSettings& cfg, double fs, double* f1, double* f2) {
    if (cfg.excitation == 6) {  // the external trigger: the device plays its own excitation
        *f1 = cfg.low_hz;
        *f2 = cfg.high_hz;
        return;
    }
    // m octaves below f1 is f1 2^-m, m above f2 is f2 2^m (interfaces.md, Section 13.12). The top stays at or under
    // 0.45 fs, a design choice: the plan takes about 0.45 fs as the edge of the passband that a converter's decimation
    // filter leaves (plan Section 21), and the engine's other generators stop there too.
    *f1 = cfg.low_hz * std::exp2(-cfg.excite_below_oct);
    *f2 = std::max(cfg.high_hz, std::min(cfg.high_hz * std::exp2(cfg.excite_above_oct), 0.45 * fs));
}

static const char* prepare_sweep(const FraSettings& cfg, Generator& staging, const StreamViews& input,
                                 const StreamViews& output, uint64_t search, double level, double limit,
                                 SweepPlan& plan) {
    const uint32_t fs = staging.sample_rate;
    const bool periodic = cfg.excitation >= 2;
    // the tail above 0 s, bounded by the impulse result and the ring below (plan Section 57)
    if (!periodic && !(cfg.tail_s > 0.0 && cfg.tail_s <= 1e9)) return fit("Decay tail: above 0 s.");
    if (!(cfg.high_hz > cfg.low_hz)) return fit("Stop must be above start.");
    const auto frames = [fs](double seconds) { return static_cast<uint64_t>(std::llround(seconds * fs)); };
    if (cfg.excitation > 5) return fit("Unknown excitation.");
    // the excitation beyond the analysis band (fra_impulse_review.md, finding 1, option B)
    if (!(cfg.excite_below_oct >= 0.0 && cfg.excite_below_oct <= 4.0 && cfg.excite_above_oct >= 0.0 &&
          cfg.excite_above_oct <= 4.0))
        return fit("Excitation margins: 0 to 4 octaves.");
    double f1 = 0.0, f2 = 0.0;  // the band played; the analysis band stays cfg.low_hz to cfg.high_hz
    fra_excitation_band(cfg, fs, &f1, &f2);
    // 4 to 19: the periodic noise's table needs 16 samples, and one period must fit the impulse result of 524288
    // frames, which order 20 never does (the period against the rings is checked below). An MLS of order 4 has 15
    // samples, one fewer than the gateway's gate takes, so the MLS starts at 5 (fra_impulse_review.md, finding 5).
    if (periodic && (cfg.order < 4 || cfg.order > 19)) return fit("Sequence order: 4 to 19.");
    if (periodic && cfg.excitation == 4 && cfg.order < 5) return fit("MLS order: 5 to 19.");
    // up to the 16 bits of the command (interfaces.md, Section 13); the run reads one period at a time, so the count
    // costs time, not memory (framework_plan.md, Section 40)
    if (periodic && (cfg.points < 1 || cfg.points > 65535)) return fit("Periods averaged: 1 to 65535.");
    if (!periodic && !(cfg.sweep_s > 0.0 && cfg.sweep_s <= 1e9)) return fit("Sweep: above 0 s.");
    const SweepKind kind = cfg.excitation == 1 ? SWEEP_LINEAR : SWEEP_SYNCHRONIZED;
    // The period: 2^m frames for the periodic noises (their tables are powers of two), 2^m - 1 for an MLS of order m,
    // the number of non-zero states of an m-bit maximal-length shift register (gen_add_mls in generator.h; SciPy's
    // scipy.signal.max_len_seq, scipy/signal/_max_len_seq.py at tag v1.18.1, lines 22-30: "Length of the resulting
    // sequence will be (2**nbits) - 1", BSD-3-Clause).
    const uint32_t period = periodic ? (1u << cfg.order) - (cfg.excitation == 4 ? 1u : 0u) : 0;
    const uint64_t in_room = input.ring.capacity - input.hdr->largest_write_frames;
    const uint64_t out_room = output.ring.capacity - output.hdr->largest_write_frames;
    double log_rate = 0.0;  // L of the exponential sweeps (gen_sweep_frames); read for the synchronised sweep only
    uint64_t length, tail, before, record;
    if (periodic) {
        // One lead-in period, then the P periods averaged; the run reads one period at a time (run_periodic), so the
        // rings need to hold a period, not the whole train. The impulse response is one period long, shown from
        // `before` frames ahead of the reference origin.
        length = static_cast<uint64_t>(period) * (static_cast<uint64_t>(cfg.points) + 1);
        tail = 0;
        // b = min(0.1 s, N / 4) (plan Section 40.1): the sweeps' 0.1 s lead, but never more than a quarter of the
        // period, so that three quarters of the circular response are shown at non-negative delays; a design choice.
        before = std::min<uint64_t>(frames(0.1), period / 4);
        record = before + search;
        if (period > in_room || period > out_room || record > in_room) return fit("Period too long for buffers.");
        if (period > kImpulseMaxFrames) return fit("Period too long for results.");
    } else {
        length = gen_sweep_frames(kind, f1, f2, frames(cfg.sweep_s), fs, &log_rate);
        tail = frames(cfg.tail_s);
        before = frames(0.1);
        record = before + search + length + tail;
        if (before + search + tail > kImpulseMaxFrames) return fit("Tail too long at this rate.");
        if (record > in_room || length > out_room) return fit("Sweep too long for the buffers.");
    }
    const uint32_t mask = fra_output_mask(cfg);
    // The periodic excitations' ramps: 5 ms, as the stepped sine's, but at most a quarter of the excitation. The
    // sweep's own fades are frames(0.02) below, raised-cosine fades of 20 ms inside the sweep (gen_add_sweep's `fade`;
    // plan Section 46 names them tau = 20 ms). Both are design choices.
    const auto ramp = static_cast<uint32_t>(std::min(frames(0.005), length / 4));
    double peak = 0.0, rms = 0.0;
    int n;
    if (!periodic) {
        n = gen_add_sweep(&staging, mask, kind, f1, f2, frames(cfg.sweep_s),
                          fra_excitation_amplitude(cfg, nullptr, 0, level, &peak, &rms), frames(0.02), 0, 0);
    } else if (cfg.excitation == 4) {
        // the periodic excitations ramp out after their last period, so every period averaged is whole
        n = gen_add_mls(&staging, mask, cfg.order, fra_excitation_amplitude(cfg, nullptr, 0, level, &peak, &rms), 0, length,
                        ramp);
    } else {
        n = gen_add_periodic_noise(&staging, mask, period, cfg.excitation == 3, f1, f2,
                                   1.0, 1, 0, length, ramp, cfg.excitation == 5);
        if (n >= 0) staging.src[n].amplitude = fra_excitation_amplitude(cfg, &staging.src[n], period, level, &peak, &rms);
    }
    if (n < 0) return fit("Could not build the excitation.");
    Source& source = staging.src[n];
    source.ramp_frames = ramp;
    // 1 + 1e-9: a rounding guard, so that a peak computed to equal the limit through logarithms and square roots is not
    // refused for a difference in its last digits
    if (!(peak <= limit * (1.0 + 1e-9))) {  // the rms asked for gives a peak above the level limit
        gen_source_release(&source);
        source = {};
        staging.n_sources = 0;
        return fit("Peak above the level limit.");
    }
    uint32_t fft_length = 4;
    while (!periodic && fft_length < 2 * record) fft_length *= 2;
    plan = {length, tail, before, record, fft_length};
    plan.ir_before = kind == SWEEP_SYNCHRONIZED && !periodic
                         ? sweep_harmonics_before(log_rate, f1, f2, fs, before, search + tail, fft_length)
                         : before;
    plan.period = period;
    plan.periods = periodic ? static_cast<uint32_t>(cfg.points) : 0u;
    plan.peak_dbfs = 20.0 * std::log10(peak);
    plan.rms_dbfs = 20.0 * std::log10(rms);
    return nullptr;
}

// What a run leaves for the next on the same FraRun, which the command loop keeps: its impulse and noise, its frame
// range, its table, a window asked for, whether it was an alignment, which publishes nothing, and its end text. Every
// start clears them; the excitation is cleared by the starts that make none, since fra_start fills it before this
// point. An external trigger right after Align delay kept align_only and published no impulse (fra_impulse_review.md,
// 3); a run kept the end text of the run before until its own end, which the engine's console printed on each of its
// states (fra_impulse_review.md, 9). The command thread clears the text before it starts the worker, the only other
// thread that writes it.
static void clear_run_outputs(FraRun& run) {
    run.message = "";
    run.impulse.clear();
    run.noise.clear();
    run.unity.clear();
    run.first = run.end = 0;
    run.table.clear();
    run.want_from.store(-1, std::memory_order_relaxed);
    run.align_only = false;
    run.xmode = false;  // fra_start_free sets it again after this
}

const char* fra_start(FraRun& run, const FraSettings& cfg, Generator& staging, GenCommandQueue& queue,
                      StreamViews& input, StreamViews& output, const OutputCounters& counters, double limit,
                      uint64_t search, const GfBank* filters) {
    // code 89's setting of the automatic refinement is for this start alone, taken whether or not the run starts
    // (framework_plan.md, Section 108.10)
    const RefineSettings refine = run.refine_next;
    run.refine_next = {};
    // code 22's automatic level likewise (framework_plan.md, Section 143.7); a swept run ignores it
    const AutoLevelSettings auto_level = cfg.swept ? AutoLevelSettings{} : run.auto_next;
    run.auto_next = {};
    const uint32_t fs = output.hdr->sample_rate;
    if (input.hdr->sample_rate != fs) return fit("Input and output rates differ.");
    if (!(cfg.low_hz > 0)) return fit("Start: above 0 Hz.");
    if (!(cfg.high_hz > cfg.low_hz)) return fit("Stop must be above start.");
    if (!(cfg.high_hz < 0.5 * fs)) return fit("Stop must be below Nyquist.");
    if (!std::isfinite(cfg.level_dbfs)) return fit("Stimulus level must be finite.");
    // An rms asked for by an impulse method is checked against the limit by its peak (prepare_sweep). Under the
    // automatic level the drive's ceiling is, and the start (at or under the ceiling) plays first.
    if (auto_level.on) {
        if (!auto_level_valid(auto_level)) return fit("Auto level settings invalid.");
        if (!(auto_level.ceiling_dbfs <= 20.0 * std::log10(limit))) return fit("Stimulus ceiling above limit.");
        if (auto_level.hold != AL_HOLD_RESPONSE && cfg.reference < 0) return fit("Auto level needs a reference.");
        // each step a pass with a ticket of its own (fra_refine_poll), at most 2^16 in a run
        // The arithmetic behind 16000: fra_refine_poll posts at most 2^16 - 1 = 65535 passes in a run, and with the
        // default of 4 tries a point takes at most 4 passes (the first point's first try is the schedule's own), so
        // 16000 points, 16001 with an added 1 kHz point, need at most 4 * 16001 - 1 = 64003, which leaves room for
        // the refinement's default cap of 200 points at 4 tries each (800 more, 64803 in all). 16000 is a design
        // choice under 65535 / 4 = 16383. A run with more tries per point, or a refinement without a cap, can still
        // reach the limit, and fra_refine_poll then ends it with "Too many steps for the run.".
        if (cfg.points > 16000) return fit("Too many points for auto level.");
    } else if (!(cfg.swept && cfg.level_rms) && !(cfg.level_dbfs <= 20.0 * std::log10(limit))) {
        return fit("Stimulus above the level limit.");
    }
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

    const double amplitude = std::pow(10.0, (auto_level.on ? auto_level.start_dbfs : cfg.level_dbfs) / 20.0);
    const bool swept = cfg.swept;
    StepPlan steps = {};
    SweepPlan sweep = {};
    // A stepped run without a reference input uses the alignment kept for these streams, if any, and plays no pilot
    // (framework_plan.md, Section 89).
    const FraAlignment* kept = !swept && cfg.reference < 0 ? fra_alignment_now(run, run.keys) : nullptr;
    steps.kept = kept != nullptr;
    steps.kept_offset = kept ? kept->offset_frames : 0.0;
    const char* why = swept ? prepare_sweep(cfg, staging, input, output, search, amplitude, limit, sweep)
                             : prepare_steps(cfg, staging, input, output, search, amplitude, steps.kept,
                                             run.pilot_search_extra_s, steps, auto_level.on);
    if (why) return why;
    // A swept or periodic run without a recorded reference input divides the response by a reference. The output ring
    // holds the excitation after the FRA slot's filter, which would divide the filter out; with a filter the reference
    // is the excitation rendered here, before the filter is attached, from the source the generator will play, so that
    // the run measures the filter times the device (interfaces.md, Section 25.3). Without a filter it stays the output.
    run.excitation.clear();
    const bool filtered = filters != nullptr && filters->filter[kGfFraSlot] != nullptr;
    const char* refused = nullptr;
    // A periodic run needs one whole period after the lead-in: the reference renders two.
    if (swept && cfg.reference < 0 && filtered &&
        !fra_excitation_reference(staging.src[0], fs, sweep.period ? 2ull * sweep.period : sweep.frames,
                                  run.excitation))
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
    // a stepped run's refinement and what its passes need (Section 108.10)
    run.refine = swept ? RefineSettings{} : refine;
    run.auto_level = auto_level;
    run.cfg = cfg;
    run.amplitude = amplitude;
    run.pass_state.store(0, std::memory_order_relaxed);
    run.pass = {};
    run.passes = 0;
    run.added = 0;
    // the shortest and the longest step's dwell (plan Section 90); a swept run has no steps; under the automatic level
    // the grid's, whose first step alone is staged
    uint64_t dwell_lo = steps.dwell.empty() ? 0 : *std::min_element(steps.dwell.begin(), steps.dwell.end());
    uint64_t dwell_hi = steps.dwell.empty() ? 0 : *std::max_element(steps.dwell.begin(), steps.dwell.end());
    if (auto_level.on && !steps.all_freq.empty()) {
        const auto frames_of = [&](double f) {
            return static_cast<uint64_t>(std::llround(fra_step_dwell_s(cfg.dwell_s, f) * fs));
        };
        dwell_lo = dwell_hi = frames_of(steps.all_freq.front());
        for (const double f : steps.all_freq) {
            dwell_lo = std::min(dwell_lo, frames_of(f));
            dwell_hi = std::max(dwell_hi, frames_of(f));
        }
    }
    run.info = {run.id, cfg.level_dbfs, static_cast<double>(steps.steps.settle) / fs,
                static_cast<double>(dwell_lo) / fs, 0.0,
                static_cast<uint32_t>(cfg.output), static_cast<uint32_t>(cfg.response),
                static_cast<int32_t>(cfg.reference), steps.anchor >= 0 ? 1u : 0u,
                0u, 0u, 0.0, 0.0, static_cast<double>(dwell_hi) / fs};
    // the window (publish_result) and the 1 kHz values (once measured) come later
    double excite_lo = 0.0, excite_hi = 0.0;  // the band the excitation plays (fra_impulse_review.md, finding 1)
    fra_excitation_band(cfg, fs, &excite_lo, &excite_hi);
    run.impulse_info = {run.id, sweep.peak_dbfs, cfg.low_hz, cfg.high_hz, static_cast<double>(sweep.frames) / fs,
                        static_cast<double>(sweep.tail) / fs, 0, 0, static_cast<uint32_t>(cfg.output),
                        static_cast<uint32_t>(cfg.response), static_cast<int32_t>(cfg.reference), cfg.excitation,
                        sweep.rms_dbfs, sweep.periods, cfg.level_rms ? 1u : 0u, static_cast<float>(excite_lo),
                        static_cast<float>(excite_hi)};
    clear_run_outputs(run);
    const uint32_t points = auto_level.on ? static_cast<uint32_t>(steps.all_freq.size()) : steps.steps.n;
    try {
        if (!swept) run.table.reserve(points);
    } catch (const std::exception&) {
        return fit("No memory for that many points.");
    }
    run.rate = fs;
    // a periodic run counts the periods averaged, then the analysis; a sweep its three stages; a stepped run its
    // points, to which the automatic level adds each second try
    run.total = swept ? (sweep.periods ? sweep.periods + 1 : 3) : points;
    run.done.store(0, std::memory_order_relaxed);
    run.stop.store(false, std::memory_order_relaxed);
    run.state.store(FRA_ALIGNING, std::memory_order_release);
    try {
        run.worker = std::thread([&, swept, steps, sweep, capture_start, search, underruns, limited, amplitude] {
            try {
                if (swept && sweep.periods)
                    run_periodic(run, sweep, queue, input, output, counters, capture_start, search, underruns, limited);
                else if (swept)
                    run_sweep(run, sweep, queue, input, output, counters, capture_start, search, underruns, limited);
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
    // the external mode running free plays nothing: its stop ends the average, complete (fra_start_free)
    if (!run.stop.exchange(true, std::memory_order_relaxed) && !run.xmode) silence(queue);
}

const FraAlignment* fra_alignment_now(FraRun& run, const FraStreamKeys& keys) {
    if (run.found_ready.load(std::memory_order_acquire)) {
        run.kept = run.found;
        run.found_ready.store(false, std::memory_order_relaxed);
    }
    if (run.kept.have && !(run.kept.keys == keys)) run.kept = {};  // a stream reopened: its indices start anew
    return run.kept.have ? &run.kept : nullptr;
}

void fra_alignment_forget(FraRun& run) {
    run.found_ready.store(false, std::memory_order_relaxed);
    run.kept = {};
}

const char* fra_align_start(FraRun& run, const FraSettings& cfg, double seconds, Generator& staging,
                            GenCommandQueue& queue, StreamViews& input, StreamViews& output,
                            const OutputCounters& counters, double limit, uint64_t search, const GfBank* filters) {
    const uint32_t fs = output.hdr->sample_rate;
    if (input.hdr->sample_rate != fs) return fit("Input and output rates differ.");
    if (!std::isfinite(cfg.level_dbfs)) return fit("Stimulus level must be finite.");
    if (!(cfg.level_dbfs <= 20.0 * std::log10(limit))) return fit("Stimulus above the level limit.");
    const uint32_t out_mask = fra_output_mask(cfg);
    const uint32_t out_ch = output.ring.channels;
    if (out_mask == 0 || (out_ch < 32 && (out_mask >> out_ch) != 0) ||
        cfg.output < 0 || cfg.output >= output.ring.channels || cfg.output >= 32 ||
        !(out_mask >> cfg.output & 1u) || (out_mask & ((1u << cfg.output) - 1u)) != 0)
        return fit("Invalid stimulus outputs.");
    if (cfg.response < 0 || cfg.response >= input.ring.channels) return fit("No such response input.");
    // at least 0.1 s; the 10^6 s only keeps the frame count inside 64 bits, the rings refuse far less
    // (the 0.1 s minimum is a design choice)
    if (!(seconds >= 0.1 && seconds <= 1e6)) return fit("Align time: at least 0.1 s.");
    const auto frames = [fs](double s) { return static_cast<uint64_t>(std::llround(s * fs)); };
    // the 0.10 s of silence after the pilot and its 5 ms edges, as a stepped run's pilot has them (stage_stepped)
    const uint64_t pilot = frames(seconds), gap = frames(0.10), ramp = frames(0.005);
    // widened by --pilot-search-s, as far as the ring holds it (Sections 89.8 and 89.9)
    search = fra_pilot_search(search, pilot, input, run.pilot_search_extra_s);
    // pilot <= UINT32_MAX: estimate_pilot_delay (xcorr.h) takes the pilot's length as a 32-bit count
    if (pilot > UINT32_MAX || pilot + search > input.ring.capacity - input.hdr->largest_write_frames ||
        pilot > output.ring.capacity - output.hdr->largest_write_frames)
        return fit("Align time exceeds the buffers.");
    const double amplitude = std::pow(10.0, cfg.level_dbfs / 20.0);
    const int n = gen_add_pilot(&staging, out_mask, amplitude, pilot, ramp, gap, 0);
    if (n < 0) return fit("No memory for the pilot.");
    Source& source = staging.src[n];
    source.seed = 0x3eda12u;  // the stepped sine's pilot's (prepare_steps)
    source.ramp_frames = static_cast<uint32_t>(ramp);
    // the filter of the FRA's slot, as on a stepped run's pilot: the output ring holds the pilot filtered, which the
    // run correlates with
    const char* refused = filters != nullptr ? gf_bank_prepare(filters, kGfFraSlot, &staging.src[0]) : nullptr;
    if (refused != nullptr) {
        gen_source_release(&staging.src[0]);
        staging.src[0] = {};
        staging.n_sources = 0;
        return refused;
    }
    // what a run found but the command thread has not taken yet goes into kept before this run may find another
    fra_alignment_now(run, run.keys);
    GenCommand start = {};
    start.kind = GC_FRA_SET;
    start.tone = kFraSourceSlot;
    start.ticket = run.id + 1;
    start.source = staging.src[0];
    staging.src[0] = {};
    staging.n_sources = 0;
    const uint64_t capture_start = ring_write_count(&input.ring);
    const auto underruns = counters.underruns.load(std::memory_order_relaxed);
    const auto limited = output_clipped_on(counters, out_mask);
    run.output_mask = out_mask;
    if (!gen_commands_post(&queue, &start)) {
        gen_source_release(&start.source);
        return fit("Generator busy: try again.");
    }
    run.id = start.ticket;
    run.info = {run.id, cfg.level_dbfs, 0.0, 0.0, 0.0, static_cast<uint32_t>(cfg.output),
                static_cast<uint32_t>(cfg.response), -1, 0u, 0u, 0u, 0.0, 0.0, 0.0};  // no steps: no dwell
    run.impulse_info = {};  // no sweep and no external trigger: the status says it aligns (engine_main.cpp)
    run.impulse_info.run_id = run.id;
    clear_run_outputs(run);
    run.excitation.clear();
    run.align_only = true;  // an alignment publishes no result (fra_poll)
    run.rate = fs;
    run.total = 0;  // no steps: the status's total 0 says that the run is an alignment (interfaces.md, Section 13.5)
    run.done.store(0, std::memory_order_relaxed);
    run.stop.store(false, std::memory_order_relaxed);
    run.state.store(FRA_ALIGNING, std::memory_order_release);
    try {
        run.worker = std::thread([&, pilot, capture_start, search, underruns, limited] {
            try {
                run_align(run, pilot, queue, input, output, counters, capture_start, search, underruns, limited);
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

// The External trigger averaged over hits (framework_plan.md, Sections 176.3 and 176.9; the user's choice a2 of Section
// 176.8), from fra_start_external once its own checks have passed: cfg.hits records, one per hit, each `before` frames
// ahead of the crossing and `tail` after it, are averaged into H1, H2, the coherence and the SNR of Eq. 575, published
// into kXResponseSlot after each hit (run_hits). The force comes from the reference input, which the average divides
// by, so a reference input is needed; the trigger is looked for on it. Each record is padded with zeros to the power
// of two at or above its frames, at most kXMaxSegment, the free run's longest segment, which sizes the slot.
static const char* start_hits(FraRun& run, const FraSettings& cfg, StreamViews& input, uint64_t before,
                              uint64_t tail) {
    const uint32_t fs = input.hdr->sample_rate;
    if (cfg.reference < 0) return fit("Averaging hits needs a reference input.");
    if (!(cfg.tau_w_s >= 0.0 && cfg.tau_w_s <= 1e6)) return fit("Window time constant: 0 s or more.");
    const uint64_t n = before + tail;
    if (n > kXMaxSegment) return fit("Decay tail too long to average hits.");
    uint32_t nfft = 4;
    while (nfft < n) nfft *= 2;
    const double per_bin = static_cast<double>(fs) / nfft;
    const auto first_bin = static_cast<uint32_t>(std::ceil(cfg.low_hz / per_bin));
    const auto last_bin = std::min(nfft / 2, static_cast<uint32_t>(std::floor(cfg.high_hz / per_bin)));
    if (last_bin < first_bin) return fit("No FFT bin between Start and Stop.");
    std::unique_ptr<XPlan> plan(new (std::nothrow) XPlan);
    if (!plan) return fit("No memory for the records.");
    XPlan& p = *plan;
    p.mode = 2;
    p.channels = input.ring.channels;
    p.response = static_cast<uint32_t>(cfg.response);
    p.reference = static_cast<uint32_t>(cfg.reference);
    p.first_bin = first_bin;
    p.points = last_bin - first_bin + 1;
    p.hits = cfg.hits;
    p.tau_w_s = cfg.tau_w_s;
    p.before = before;
    p.tail = tail;
    // one segment per record: the hop a whole transform, the windows the record's own (xspec_add_record)
    WelchConfig wc = {};
    wc.nfft = nfft;
    wc.hop = nfft;
    wc.channels = 2;
    wc.window = WIN_RECT;
    wc.sample_rate = fs;
    wc.average = AVG_LINEAR;
    p.xs_ready = xspec_init(&p.xs, &wc);
    if (!p.xs_ready) return fit("No memory for the records.");
    try {
        const size_t bins = nfft / 2 + 1;
        p.x.resize(n);
        p.y.resize(n);
        p.wx.resize(n);
        p.wy.resize(n);
        p.h1.resize(2 * bins);
        p.h2.resize(2 * bins);
        p.coherence.resize(bins);
    } catch (const std::exception&) {
        return fit("No memory for the records.");
    }
    ++run.id;
    // the External trigger's info, so that the status reads as its (waiting for the trigger, recording)
    run.impulse_info = {run.id, 0.0, cfg.low_hz, cfg.high_hz, 0.0, cfg.tail_s, 0, 0, 0,
                        static_cast<uint32_t>(cfg.response), static_cast<int32_t>(cfg.reference), 6,
                        std::numeric_limits<double>::quiet_NaN(), 0, 0, static_cast<float>(cfg.low_hz),
                        static_cast<float>(cfg.high_hz)};
    clear_run_outputs(run);
    run.excitation.clear();  // none: the hammer is the excitation
    run.xmode = true;        // its result in kXResponseSlot, which the worker writes (FraRun::xmode)
    run.cfg = cfg;
    run.info = {};
    run.info.run_id = run.id;
    run.rate = fs;
    run.total = cfg.hits;  // done counts the hits averaged
    run.done.store(0, std::memory_order_relaxed);
    run.stop.store(false, std::memory_order_relaxed);
    run.state.store(FRA_ALIGNING, std::memory_order_release);
    try {
        run.worker = std::thread([&run, &input, held = std::move(plan), level = cfg.trigger_level,
                                  wait = cfg.sweep_s] {
            try {
                run_hits(run, input, *held, level, wait);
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

const char* fra_start_external(FraRun& run, const FraSettings& cfg, StreamViews& input) {
    const uint32_t fs = input.hdr->sample_rate;
    if (!(cfg.sweep_s > 0 && cfg.sweep_s <= 1e9)) return fit("Trigger timeout: above 0 s.");
    if (!(cfg.tail_s > 0 && cfg.tail_s <= 1e9)) return fit("Decay tail: above 0 s.");
    // |level| from 1e-5 FS (-100 dBFS), a design choice well above a converter's floor, up to just under full scale
    if (!(std::abs(cfg.trigger_level) >= 0.00001 && std::abs(cfg.trigger_level) < 1))
        return fit("Trigger level: 1e-5 to 1 FS.");
    if (!(cfg.low_hz > 0)) return fit("Start: above 0 Hz.");
    if (!(cfg.high_hz > cfg.low_hz)) return fit("Stop must be above start.");
    if (!(cfg.high_hz < 0.5 * fs)) return fit("Stop must be below Nyquist.");
    if (cfg.response < 0 || cfg.response >= input.ring.channels) return fit("No such response input.");
    if (cfg.reference < -1 || cfg.reference >= input.ring.channels) return fit("No such reference input.");
    if (cfg.reference == cfg.response) return fit("Choose two different inputs.");
    // fs / 10 frames: the same 0.1 s lead before the trigger as the sweeps keep before their origin
    const uint64_t before = fs / 10, tail = static_cast<uint64_t>(std::llround(cfg.tail_s * fs));
    if (before + tail > kImpulseMaxFrames || before + tail > input.ring.capacity - input.hdr->largest_write_frames)
        return fit("Tail too long for the buffers.");
    // more than one hit: averaged per FFT bin, the external mode's per-hit form (start_hits)
    if (cfg.hits >= 2) return start_hits(run, cfg, input, before, tail);
    ++run.id;
    run.impulse_info = {run.id, 0.0, cfg.low_hz, cfg.high_hz, 0.0, cfg.tail_s, 0, 0, 0,
                        static_cast<uint32_t>(cfg.response), static_cast<int32_t>(cfg.reference), 6,
                        std::numeric_limits<double>::quiet_NaN(), 0, 0, static_cast<float>(cfg.low_hz),
                        static_cast<float>(cfg.high_hz)};
    clear_run_outputs(run);  // align_only among them: the pulse's impulse is published (fra_poll)
    run.excitation.clear();  // none: the device plays its own pulse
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

const char* fra_start_free(FraRun& run, const FraSettings& cfg, StreamViews& input) {
    const uint32_t fs = input.hdr->sample_rate;
    // With no output nothing of the program's own is there to divide by (framework_plan.md, Section 176.8).
    if (cfg.reference < 0) return fit("No output ticked: choose a reference input.");
    if (cfg.response < 0 || cfg.response >= input.ring.channels) return fit("No such response input.");
    if (cfg.reference >= input.ring.channels) return fit("No such reference input.");
    if (cfg.reference == cfg.response) return fit("Choose two different inputs.");
    if (!(cfg.low_hz > 0)) return fit("Start: above 0 Hz.");
    if (!(cfg.high_hz > cfg.low_hz)) return fit("Stop must be above start.");
    if (!(cfg.high_hz < 0.5 * fs)) return fit("Stop must be below Nyquist.");
    if (!(cfg.dwell_s > 0.0 && cfg.dwell_s <= 1e9)) return fit("Minimum dwell: above 0 ms.");
    // The segment: the power of two of frames at or above the Minimum dwell (Section 176.9: the measured transform
    // plans cover powers of two, and a segment at least as long as asked keeps Herlufsen's rule of a record longer than
    // the reverberation, p. 24), at most kXMaxSegment = 2^18, the user's choice of Section 176.10, which sizes the
    // slot; from 4 frames, xspec_init's shortest. The hop is half a segment under the Hann window (176.8, c1).
    const double want = cfg.dwell_s * fs;
    if (want > kXMaxSegment) return fit("Dwell too long: segments hold at most 262144 frames.");
    uint32_t nfft = 4;
    while (nfft < want) nfft *= 2;
    const double per_bin = static_cast<double>(fs) / nfft;
    const auto first_bin = static_cast<uint32_t>(std::ceil(cfg.low_hz / per_bin));
    const auto last_bin = std::min(nfft / 2, static_cast<uint32_t>(std::floor(cfg.high_hz / per_bin)));
    if (last_bin < first_bin) return fit("No FFT bin between Start and Stop: lengthen the dwell.");
    // The delay from the reference to the response (plan Section 176.2, Eq. 576): from 0 to below a segment, beyond
    // which no response segment would meet its reference at all; its whole frames as taken below.
    const double delay = cfg.delay_s * fs;
    if (!(cfg.delay_s >= 0.0 && std::floor(delay + 1e-6) < nfft))
        return fit("Delay: from 0 to below a segment's length.");

    std::unique_ptr<XPlan> plan(new (std::nothrow) XPlan);
    if (!plan) return fit("No memory for the segments.");
    XPlan& p = *plan;
    p.channels = input.ring.channels;
    p.response = static_cast<uint32_t>(cfg.response);
    p.reference = static_cast<uint32_t>(cfg.reference);
    // a delay within a millionth of a frame below a whole frame is that frame: seconds that stand for whole frames do
    // not always give them back exactly once multiplied by the rate (15 / 44100 s times 44100 gives 14.999999999999998
    // in double precision; of the delays of 1 to 1999 frames at 44.1, 48, 96 and 192 kHz, 628 come back below the whole
    // frame, at most 2.3e-13 frames below; notes/framework/scripts_archive/external_mode/check_whole_frame_delays.py)
    p.delay = static_cast<uint64_t>(std::floor(delay + 1e-6));
    p.fraction = delay - static_cast<double>(p.delay);
    p.first_bin = first_bin;
    p.points = last_bin - first_bin + 1;
    // Hann segments half a segment apart, each one's mean removed, a linear mean until stopped: SciPy 1.18.1's
    // welch and csd defaults, the user's choice c1 of Section 176.8 (scipy/signal/_spectral_py.py: window='hann' and
    // detrend='constant' in the signatures, lines 497-498 and 672-673; the window DFT-even, that is periodic, lines
    // 515-520 and 688-693; noverlap = nperseg // 2, lines 526-527 and 699-701); an input at or above 0.999 FS leaves
    // its segment out, the threshold of the spectrum and the correlation averager (spectrum.h, reject_overload; plan
    // Section 51.2, Eq. 196)
    WelchConfig wc = {};
    wc.nfft = nfft;
    wc.hop = nfft / 2;
    wc.channels = 2;
    wc.window = WIN_HANN;
    wc.sample_rate = fs;
    wc.detrend_mean = true;
    wc.average = AVG_LINEAR;
    wc.average_count = 0;
    // the reader takes at most 0.1 s of frames a call (a design choice: 25 polls of 4 ms; it reads again at once while
    // it is behind, and the ring, about 10 s, bounds how far behind it may fall)
    const uint64_t buf_frames = std::max<uint64_t>(1, fs / 10);
    p.xs_ready = xspec_init(&p.xs, &wc);
    if (p.xs_ready) xspec_set_overload(&p.xs, 0.999);
    p.reader_ready = p.xs_ready && reader_init(&p.reader, &input, buf_frames);
    if (!p.reader_ready) return fit("No memory for the segments.");
    try {
        const size_t bins = nfft / 2 + 1;
        p.line.assign(p.delay, 0.0f);
        p.x.resize(buf_frames);
        p.y.resize(buf_frames);
        p.h1.resize(2 * bins);
        p.h2.resize(2 * bins);
        p.coherence.resize(bins);
    } catch (const std::exception&) {
        return fit("No memory for the segments.");
    }
    ++run.id;
    clear_run_outputs(run);
    run.excitation.clear();  // none: nothing is played
    run.xmode = true;
    run.cfg = cfg;
    run.info = {};
    run.info.run_id = run.id;
    run.impulse_info = {};  // not an impulse method: excitation 0, not the External trigger's 6
    run.impulse_info.run_id = run.id;
    run.rate = fs;
    run.total = 0;  // no end: it averages until stopped
    run.done.store(0, std::memory_order_relaxed);
    run.stop.store(false, std::memory_order_relaxed);
    run.state.store(FRA_MEASURING, std::memory_order_release);
    try {
        run.worker = std::thread([&run, held = std::move(plan)] {
            try {
                run_free(run, *held);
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
    // The external mode running free: a stop completes it, its worker has published its last result in the slot of its
    // own, and nothing plays to be silenced (fra_start_free).
    if (run.xmode) return;
    if (stopped(run)) finish(run, FRA_CANCELLED, "Measurement cancelled.");
    if (run.state.load(std::memory_order_acquire) != FRA_COMPLETE) {
        silence(queue);
        return;
    }
    // FraRun survives across commands: every start resets align_only (clear_run_outputs), the alignment's alone
    // setting it again
    if (!results || run.align_only) return;  // an alignment has no result (framework_plan.md, Section 89)
    void* const held = run.results;
    run.results = results;  // the worker has ended: the command thread writes the slot now
    publish_result(run, !run.impulse.empty(), RESF_COMPLETE, run.info);
    run.results = held;
}

void fra_want(FraRun& run, int64_t from, void* results) {
    if (from < 0) return;  // no request: one another gateway made stays until served
    if (run.worker.joinable() || fra_active(run)) {  // the worker's next window serves it
        run.want_from.store(from, std::memory_order_relaxed);
        return;
    }
    // after the run (the worker joined): the command thread publishes the window asked for now
    if (!results || !run.impulse.empty() || from >= static_cast<int64_t>(run.table.size())) return;
    const bool complete = run.state.load(std::memory_order_acquire) == FRA_COMPLETE;
    void* const held = run.results;
    run.results = results;
    publish_result(run, false, complete ? RESF_COMPLETE : RESF_PARTIAL, run.info, from);
    run.results = held;
}

void fra_refine_poll(FraRun& run, Generator& staging, GenCommandQueue& queue, const GfBank* filters) {
    uint32_t asked = 1;  // taken, unless the worker has withdrawn it
    if (!run.pass_state.compare_exchange_strong(asked, 4, std::memory_order_acq_rel)) return;
    FraPass& p = run.pass;
    const char* why = stopped(run) ? fit("Measurement cancelled.") : nullptr;
    StepPlan plan = {};
    // A ticket of the run's own for each pass, up to 2^16 of them (the ticket below): a run of the automatic level
    // posts one per step it measures.
    if (why == nullptr && run.passes + 1 >= (1u << 16)) why = fit("Too many steps for the run.");
    // the pass's stepped sine with the run's settle, dwells and ramps, no pilot: 0.10 s of silence, then its steps; a
    // step of the automatic level at its own amplitude and without the silence (framework_plan.md, Section 143.7)
    if (why == nullptr)
        why = p.auto_step ? stage_stepped(run.cfg, staging, p.freq, p.amplitude, 0, plan, 0.0)
                          : stage_stepped(run.cfg, staging, p.freq, run.amplitude, 0, plan);
    // through the filter of the FRA's slot, exactly, as the run's own steps (fra_start)
    if (why == nullptr && filters != nullptr) why = gf_bank_prepare(filters, kGfFraSlot, &staging.src[0]);
    if (why == nullptr) {
        GenCommand c = {};
        c.kind = GC_FRA_SET;
        c.tone = kFraSourceSlot;
        // a ticket of its own, which no run's (run.id, counting from 1) can equal
        // The pass number, 1 to 2^16 - 1 (the test above), goes into bits 48 to 63; the run's id stays in the low 48
        // bits, which a counter of runs never fills (2^48 = 2.8e14 runs).
        c.ticket = run.id + (static_cast<uint64_t>(run.passes + 1) << 48);
        c.source = staging.src[0];
        staging.src[0] = {};
        staging.n_sources = 0;
        if (!gen_commands_post(&queue, &c)) {
            gen_source_release(&c.source);
            why = fit("Generator busy: try again.");
        } else {
            p.ticket = c.ticket;
            p.step = plan.step;
            p.dwell = plan.dwell;
            p.begin = plan.begin;
            p.prelude = plan.steps.prelude;
            p.settle = plan.steps.settle;
            ++run.passes;
            if (p.auto_step) {
                run.total += p.counts;  // a second try of a point is one step more
            } else {
                run.added += static_cast<uint32_t>(p.freq.size());
                run.total += static_cast<uint32_t>(p.freq.size());  // the status counts the steps added
            }
        }
    }
    if (why != nullptr) {
        if (staging.n_sources != 0) {
            gen_source_release(&staging.src[0]);
            staging.src[0] = {};
            staging.n_sources = 0;
        }
        p.why = why;
        run.pass_state.store(3, std::memory_order_release);
        return;
    }
    run.pass_state.store(2, std::memory_order_release);
}
