"""The engine's stepped sine with a dwell per step (framework_plan.md, Section 90): the schedule's dwell and each step's
start per step (generator.h, generator.cpp), the end of a source (gen_commands.cpp), the FRA run's dwell per point by
Eq. 335 (fra_run.cpp), the result's shortest and longest dwell with results layout version 10 (results_layout.h,
frontend/scm_client/layout.py), and the one line of dsp_checks.cpp that read the step length.
Usage: python edit_engine_dwell.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        assert n == 1, f"{rel}: {n} matches for: {old[:90]!r}"
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{rel} edited;", "CRLF" if crlf else "LF")


edit("engine/src/generator.h", [
    ("""struct StepSchedule {
    uint32_t n;
    double* freq;              // n frequencies and n 64-bit phase steps, in the schedule's own allocation (one free)
    uint64_t* step;
    uint64_t settle;           // frames from the step's start to its measuring window (includes the ramp-up)
    uint64_t dwell;            // frames of the measuring window
    uint64_t ramp;             // frames of each raised-cosine ramp
    uint64_t gap;              // frames of silence after the ramp-down
    uint64_t length;           // settle + dwell + ramp + gap
    uint64_t pilot;            // optional noise burst before the first step
    uint64_t prelude;          // pilot and the following silence
};""",
     """struct StepSchedule {
    uint32_t n;
    // n frequencies, n 64-bit phase steps, n dwells and n + 1 starts, in the schedule's own allocation (one free)
    double* freq;
    uint64_t* step;
    uint64_t* dwell;           // frames of each step's measuring window: they may differ (framework_plan.md, Section 90)
    uint64_t* begin;           // each step's first frame after the prelude, begin[0] = 0; begin[n] the last step's end
    uint64_t settle;           // frames from the step's start to its measuring window (includes the ramp-up)
    uint64_t ramp;             // frames of each raised-cosine ramp
    uint64_t gap;              // frames of silence after the ramp-down
    uint64_t pilot;            // optional noise burst before the first step
    uint64_t prelude;          // pilot and the following silence
};"""),
    ("""// Stepped sine: step k starts at start_index + k * (settle + dwell + ramp + gap), at phase 0, with a raised-cosine
// ramp-up inside the settling time and a ramp-down after the measuring window.
int gen_add_stepped_sine(Generator* g, uint32_t channel_mask, const double* freqs, uint32_t n, double amplitude,
                         uint64_t settle, uint64_t dwell, uint64_t ramp, uint64_t gap, uint64_t start_index);""",
     """// Stepped sine: step k starts at start_index + prelude + begin[k], at phase 0, with a raised-cosine ramp-up inside the
// settling time and a ramp-down after its measuring window, begin[k + 1] = begin[k] + settle + dwell_k + ramp + gap.
// The first form gives every step the same dwell; the second each step its own, dwells[k] frames (framework_plan.md,
// Section 90).
int gen_add_stepped_sine(Generator* g, uint32_t channel_mask, const double* freqs, uint32_t n, double amplitude,
                         uint64_t settle, uint64_t dwell, uint64_t ramp, uint64_t gap, uint64_t start_index);
int gen_add_stepped_sine_dwells(Generator* g, uint32_t channel_mask, const double* freqs, const uint64_t* dwells,
                                uint32_t n, double amplitude, uint64_t settle, uint64_t ramp, uint64_t gap,
                                uint64_t start_index);
// The step that frame `rel` after the prelude falls in: k with begin[k] <= rel < begin[k + 1], or n after the last step.
uint32_t gen_step_at(const StepSchedule* st, uint64_t rel);"""),
])

edit("engine/src/generator.cpp", [
    ("""int gen_add_stepped_sine(Generator* g, uint32_t channel_mask, const double* freqs, uint32_t n, double amplitude,
                         uint64_t settle, uint64_t dwell, uint64_t ramp, uint64_t gap, uint64_t start_index) {
    if (n == 0 || settle < ramp) return -1;
    Source* s = new_source(g, SRC_STEPPED_SINE, channel_mask, amplitude, start_index, UINT64_MAX, 0);
    if (!s) return -1;
    // any number of steps: the frequencies and phase steps follow the schedule in one allocation, freed with it
    const size_t bytes = sizeof(StepSchedule) + static_cast<size_t>(n) * (sizeof(double) + sizeof(uint64_t));
    s->steps = static_cast<StepSchedule*>(std::calloc(1, bytes));
    if (!s->steps) return -1;
    StepSchedule* st = s->steps;
    st->freq = reinterpret_cast<double*>(st + 1);
    st->step = reinterpret_cast<uint64_t*>(st->freq + n);
    st->n = n;
    for (uint32_t k = 0; k < n; ++k) {
        st->freq[k] = freqs[k];
        st->step[k] = nco_step(freqs[k], g->sample_rate);
    }
    st->settle = settle;
    st->dwell = dwell;
    st->ramp = ramp;
    st->gap = gap;
    st->length = settle + dwell + ramp + gap;
    return static_cast<int>(g->n_sources++);
}""",
     """// A stepped sine with each step's dwell from `dwells`, or `one` for every step where it is null.
static int add_stepped_sine(Generator* g, uint32_t channel_mask, const double* freqs, const uint64_t* dwells,
                            uint64_t one, uint32_t n, double amplitude, uint64_t settle, uint64_t ramp, uint64_t gap,
                            uint64_t start_index) {
    if (n == 0 || settle < ramp) return -1;
    Source* s = new_source(g, SRC_STEPPED_SINE, channel_mask, amplitude, start_index, UINT64_MAX, 0);
    if (!s) return -1;
    // any number of steps: the frequencies, phase steps, dwells and starts follow the schedule in one allocation, freed
    // with it
    const size_t bytes = sizeof(StepSchedule) + static_cast<size_t>(n) * (sizeof(double) + 2 * sizeof(uint64_t)) +
                         (static_cast<size_t>(n) + 1) * sizeof(uint64_t);
    s->steps = static_cast<StepSchedule*>(std::calloc(1, bytes));
    if (!s->steps) return -1;
    StepSchedule* st = s->steps;
    st->freq = reinterpret_cast<double*>(st + 1);
    st->step = reinterpret_cast<uint64_t*>(st->freq + n);
    st->dwell = st->step + n;
    st->begin = st->dwell + n;
    st->n = n;
    st->begin[0] = 0;
    for (uint32_t k = 0; k < n; ++k) {
        st->freq[k] = freqs[k];
        st->step[k] = nco_step(freqs[k], g->sample_rate);
        st->dwell[k] = dwells != nullptr ? dwells[k] : one;
        st->begin[k + 1] = st->begin[k] + settle + st->dwell[k] + ramp + gap;
    }
    st->settle = settle;
    st->ramp = ramp;
    st->gap = gap;
    return static_cast<int>(g->n_sources++);
}

int gen_add_stepped_sine(Generator* g, uint32_t channel_mask, const double* freqs, uint32_t n, double amplitude,
                         uint64_t settle, uint64_t dwell, uint64_t ramp, uint64_t gap, uint64_t start_index) {
    return add_stepped_sine(g, channel_mask, freqs, nullptr, dwell, n, amplitude, settle, ramp, gap, start_index);
}

int gen_add_stepped_sine_dwells(Generator* g, uint32_t channel_mask, const double* freqs, const uint64_t* dwells,
                                uint32_t n, double amplitude, uint64_t settle, uint64_t ramp, uint64_t gap,
                                uint64_t start_index) {
    if (dwells == nullptr) return -1;
    return add_stepped_sine(g, channel_mask, freqs, dwells, 0, n, amplitude, settle, ramp, gap, start_index);
}

uint32_t gen_step_at(const StepSchedule* st, uint64_t rel) {
    const uint64_t* b = st->begin;
    if (rel >= b[st->n]) return st->n;
    // the last start at or before rel: begin rises with k, and begin[0] = 0 <= rel
    return static_cast<uint32_t>(std::upper_bound(b, b + st->n + 1, rel) - b - 1);
}"""),
    ("""    s->steps = static_cast<StepSchedule*>(std::calloc(1, sizeof(StepSchedule)));
    if (!s->steps) return -1;
    StepSchedule* st = s->steps;
    st->n = 0;  // no steps: the renderer finds every frame after the prelude beyond the last step, and plays silence
    st->freq = nullptr;
    st->step = nullptr;
    st->settle = ramp;
    st->dwell = 1;
    st->ramp = ramp;
    st->gap = gap;
    st->length = st->settle + st->dwell + ramp + gap;  // above 0: the renderer divides by it
    st->pilot = pilot;""",
     """    // the schedule and its one start, begin[0] = 0, in one allocation
    s->steps = static_cast<StepSchedule*>(std::calloc(1, sizeof(StepSchedule) + sizeof(uint64_t)));
    if (!s->steps) return -1;
    StepSchedule* st = s->steps;
    st->n = 0;  // no steps: the renderer finds every frame after the prelude beyond the last step, and plays silence
    st->freq = nullptr;
    st->step = nullptr;
    st->dwell = nullptr;
    st->begin = reinterpret_cast<uint64_t*>(st + 1);
    st->settle = ramp;
    st->ramp = ramp;
    st->gap = gap;
    st->pilot = pilot;"""),
    ("""                rel -= st->prelude;
                const uint64_t k = rel / st->length;
                if (k >= st->n) break;
                uint64_t u = rel - k * st->length;
                uint64_t down = st->settle + st->dwell;""",
     """                rel -= st->prelude;
                const uint32_t k = gen_step_at(st, rel);  // the steps may differ in length (plan Section 90)
                if (k >= st->n) break;
                uint64_t u = rel - st->begin[k];
                uint64_t down = st->settle + st->dwell[k];"""),
    ("""    *step_start = s->start_index + st->prelude + k * st->length;
    *window_start = *step_start + st->settle;
    *window_frames = st->dwell;""",
     """    *step_start = s->start_index + st->prelude + st->begin[k];
    *window_start = *step_start + st->settle;
    *window_frames = st->dwell[k];"""),
    ("""            e = s->start_index + s->steps->prelude + s->steps->n * s->steps->length;""",
     """            e = s->start_index + s->steps->prelude + s->steps->begin[s->steps->n];"""),
])

edit("engine/src/gen_commands.cpp", [
    ("""        index >= s->start_index + s->steps->prelude + s->steps->n * s->steps->length) return true;""",
     """        index >= s->start_index + s->steps->prelude + s->steps->begin[s->steps->n]) return true;"""),
])

edit("engine/src/results_layout.h", [
    ("""// 76.9. Version 9 fills frames_held in the scope's pictures too, the traces the picture holds, plan Section 81: a
// gateway that reads it there must not run with an engine that leaves it 0.
constexpr uint32_t kResultsLayoutVersion = 9;""",
     """// 76.9. Version 9 fills frames_held in the scope's pictures too, the traces the picture holds, plan Section 81: a
// gateway that reads it there must not run with an engine that leaves it 0. Version 10 gives each step of a stepped
// sine its own dwell: FraResultInfo's dwell_s is the shortest and dwell_max_s the longest, plan Section 90.
constexpr uint32_t kResultsLayoutVersion = 10;"""),
    ("""    double level_dbfs, settle_s, dwell_s, offset_frames;
    uint32_t output_channel, response_channel;""",
     """    double level_dbfs, settle_s, dwell_s, offset_frames;  // dwell_s: the shortest step's dwell (plan Section 90)
    uint32_t output_channel, response_channel;"""),
    ("""    double norm_db, norm_deg;   // the 1 kHz value: H1's rows travel un-normalized, the reader subtracts these
};
static_assert(sizeof(FraResultInfo) == 80);  // within the 104 bytes from byte 152 of the buffer header""",
     """    double norm_db, norm_deg;   // the 1 kHz value: H1's rows travel un-normalized, the reader subtracts these
    double dwell_max_s;         // the longest step's dwell (version 10; plan Section 90)
};
static_assert(sizeof(FraResultInfo) == 88);  // within the 104 bytes from byte 152 of the buffer header"""),
])

edit("frontend/scm_client/layout.py", [
    ("""RESULTS_VERSION = 9  # the results mapping (kResultsLayoutVersion); 3 added slot 8, harmonics, and 48 meter columns;""",
     """RESULTS_VERSION = 10  # the results mapping (kResultsLayoutVersion); 3 added slot 8, harmonics, and 48 meter columns;"""),
    ("""# 9 fills frames_held in the scope's pictures too, the traces the picture holds, plan Section 81
""",
     """# 9 fills frames_held in the scope's pictures too, the traces the picture holds, plan Section 81
# 10 gives each step of a stepped sine its own dwell: FraResultInfo's dwell_s the shortest, dwell_max_s the longest,
# plan Section 90
"""),
])

edit("engine/src/fra_run.cpp", [
    ("""    std::vector<double> freq;
    std::vector<uint64_t> step;
    int anchor = -1;""",
     """    std::vector<double> freq;
    std::vector<uint64_t> step;
    std::vector<uint64_t> dwell;  // each step's measuring window, frames (framework_plan.md, Section 90)
    std::vector<uint64_t> begin;  // each step's first frame after the prelude, and the end of the last step
    int anchor = -1;"""),
    ("""        const uint64_t step = s.prelude + k * s.length;
        const uint64_t window = pilot_index + step + s.settle;""",
     """        const uint64_t step = s.prelude + plan.begin[k];
        const uint64_t window = pilot_index + step + s.settle;
        const uint64_t dwell = plan.dwell[k];  // this step's own (plan Section 90, Eq. 335)"""),
    ("""        if (!read_window(run, input, window, s.dwell, captured, blocks)) {""",
     """        if (!read_window(run, input, window, dwell, captured, blocks)) {"""),
    ("""            valid[k] = fra_stepped_pair(captured.data() + alignment_channel, y, in_ch, s.dwell, step_of[k], &point);
            if (valid[k]) {
                h1[k] = point.h1;
                h2[k] = point.h2;
                coherence[k] = point.coherence;
                keep_snr(fra_stepped_snr(captured.data() + alignment_channel, in_ch, y, in_ch, 0, s.dwell, 0, 0,
                                         step_of[k], amplitude, 0, s.dwell, nullptr));
                SteppedPoint dist;
                if (fra_stepped_point(nullptr, 0, y, in_ch, 0, s.dwell, 0, 0, step_of[k], amplitude, 0, s.dwell, n_harm,
                                      &dist) && dist.y_amplitude > 1e-6)""",
     """            valid[k] = fra_stepped_pair(captured.data() + alignment_channel, y, in_ch, dwell, step_of[k], &point);
            if (valid[k]) {
                h1[k] = point.h1;
                h2[k] = point.h2;
                coherence[k] = point.coherence;
                keep_snr(fra_stepped_snr(captured.data() + alignment_channel, in_ch, y, in_ch, 0, dwell, 0, 0,
                                         step_of[k], amplitude, 0, dwell, nullptr));
                SteppedPoint dist;
                if (fra_stepped_point(nullptr, 0, y, in_ch, 0, dwell, 0, 0, step_of[k], amplitude, 0, dwell, n_harm,
                                      &dist) && dist.y_amplitude > 1e-6)"""),
    ("""            valid[k] = fra_stepped_point(nullptr, 0, y, in_ch, s.settle, s.dwell, 0, 0, step_of[k], amplitude,
                                         s.settle, s.dwell, n_harm, &point) && point.y_amplitude > 1e-6;""",
     """            valid[k] = fra_stepped_point(nullptr, 0, y, in_ch, s.settle, dwell, 0, 0, step_of[k], amplitude,
                                         s.settle, dwell, n_harm, &point) && point.y_amplitude > 1e-6;"""),
    ("""                keep_snr(fra_stepped_snr(nullptr, 0, y, in_ch, s.settle, s.dwell, 0, 0, step_of[k], amplitude, s.settle,
                                         s.dwell, nullptr));
            }
        }
        run.end = window + s.dwell;""",
     """                keep_snr(fra_stepped_snr(nullptr, 0, y, in_ch, s.settle, dwell, 0, 0, step_of[k], amplitude, s.settle,
                                         dwell, nullptr));
            }
        }
        run.end = window + dwell;"""),
    ("""    const double min_frequency = normalize ? std::min(cfg.low_hz, kAnchorHz) : cfg.low_hz;
    // at least 16 periods of the lowest frequency; one longer than any ring becomes UINT64_MAX before it becomes a
    // frame count, which the ring's check below refuses
    const double dwell_s = std::max(cfg.dwell_s, 16.0 / min_frequency);
    const uint64_t dwell = dwell_s * fs < static_cast<double>(input.ring.capacity) ? frames(dwell_s) : UINT64_MAX;
    if (pilot + search > input.ring.capacity - input.hdr->largest_write_frames ||
        pilot > output.ring.capacity - output.hdr->largest_write_frames)
        return fit("Buffers too short to align.");
    if (dwell > input.ring.capacity - input.hdr->largest_write_frames) return fit("Dwell too long for the buffers.");""",
     """    const double min_frequency = normalize ? std::min(cfg.low_hz, kAnchorHz) : cfg.low_hz;
    // Each step dwells the longer of the minimum dwell and 16 periods of its own frequency (plan Section 90, Eq. 335),
    // so the longest is the lowest frequency's; it must fit in the input ring. One longer than any ring becomes
    // UINT64_MAX before it becomes a frame count, which the ring's check refuses.
    const auto dwell_of = [&cfg](double f) { return std::max(cfg.dwell_s, 16.0 / f); };
    const double longest_s = dwell_of(min_frequency);
    const uint64_t longest = longest_s * fs < static_cast<double>(input.ring.capacity) ? frames(longest_s) : UINT64_MAX;
    if (pilot + search > input.ring.capacity - input.hdr->largest_write_frames ||
        pilot > output.ring.capacity - output.hdr->largest_write_frames)
        return fit("Buffers too short to align.");
    if (longest > input.ring.capacity - input.hdr->largest_write_frames) return fit("Dwell too long for the buffers.");"""),
    ("""    const int n = gen_add_stepped_sine(&staging, fra_output_mask(cfg), freqs.data(),
                                      static_cast<uint32_t>(freqs.size()), amplitude, settle, dwell, ramp, gap, 0);""",
     """    std::vector<uint64_t> dwells;
    try {
        dwells.reserve(freqs.size());
    } catch (const std::exception&) {
        return fit("No memory for that many points.");
    }
    for (const double f : freqs) dwells.push_back(frames(dwell_of(f)));  // none longer than `longest`, checked above
    const int n = gen_add_stepped_sine_dwells(&staging, fra_output_mask(cfg), freqs.data(), dwells.data(),
                                              static_cast<uint32_t>(freqs.size()), amplitude, settle, ramp, gap, 0);"""),
    ("""    plan.steps = *source.steps;
    plan.steps.freq = nullptr;  // the schedule belongs to the source: the run keeps its own copies
    plan.steps.step = nullptr;
    try {
        plan.freq.assign(source.steps->freq, source.steps->freq + source.steps->n);
        plan.step.assign(source.steps->step, source.steps->step + source.steps->n);
    } catch (const std::exception&) {""",
     """    plan.steps = *source.steps;
    plan.steps.freq = nullptr;  // the schedule belongs to the source: the run keeps its own copies
    plan.steps.step = nullptr;
    plan.steps.dwell = nullptr;
    plan.steps.begin = nullptr;
    try {
        plan.freq.assign(source.steps->freq, source.steps->freq + source.steps->n);
        plan.step.assign(source.steps->step, source.steps->step + source.steps->n);
        plan.dwell.assign(source.steps->dwell, source.steps->dwell + source.steps->n);
        plan.begin.assign(source.steps->begin, source.steps->begin + source.steps->n + 1);
    } catch (const std::exception&) {"""),
    ("""    run.info = {run.id, cfg.level_dbfs, static_cast<double>(steps.steps.settle) / fs,
                static_cast<double>(steps.steps.dwell) / fs, 0.0,
                static_cast<uint32_t>(cfg.output), static_cast<uint32_t>(cfg.response),
                static_cast<int32_t>(cfg.reference), steps.anchor >= 0 ? 1u : 0u,
                0u, 0u, 0.0, 0.0};  // the window (publish_result) and the 1 kHz values (once measured) come later""",
     """    // the shortest and the longest step's dwell (plan Section 90); a swept run has no steps
    const uint64_t dwell_lo = steps.dwell.empty() ? 0 : *std::min_element(steps.dwell.begin(), steps.dwell.end());
    const uint64_t dwell_hi = steps.dwell.empty() ? 0 : *std::max_element(steps.dwell.begin(), steps.dwell.end());
    run.info = {run.id, cfg.level_dbfs, static_cast<double>(steps.steps.settle) / fs,
                static_cast<double>(dwell_lo) / fs, 0.0,
                static_cast<uint32_t>(cfg.output), static_cast<uint32_t>(cfg.response),
                static_cast<int32_t>(cfg.reference), steps.anchor >= 0 ? 1u : 0u,
                0u, 0u, 0.0, 0.0, static_cast<double>(dwell_hi) / fs};
    // the window (publish_result) and the 1 kHz values (once measured) come later"""),
])

edit("engine/diagnostics/dsp_checks.cpp", [
    ("""        const std::vector<float> out = render(&g, static_cast<uint32_t>(st.prelude + st.n * st.length));""",
     """        const std::vector<float> out = render(&g, static_cast<uint32_t>(st.prelude + st.begin[st.n]));"""),
])
