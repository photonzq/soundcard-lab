#include "generator.h"

#include <cmath>
#include <cstdlib>
#include <cstring>

static const double kPi = 3.14159265358979323846;

void gen_init(Generator* g, uint32_t channels, uint32_t sample_rate) {
    std::memset(g, 0, sizeof(*g));
    g->channels = channels;
    g->sample_rate = sample_rate;
    cos_table_init(&g->table);
}

void gen_free(Generator* g) {
    for (uint32_t i = 0; i < g->n_sources; ++i) std::free(g->src[i].steps);
    g->n_sources = 0;
}

static Source* new_source(Generator* g, SourceKind kind, uint32_t mask, double amplitude, uint64_t start,
                          uint64_t stop, uint32_t ramp) {
    if (g->n_sources >= kMaxSources) return nullptr;
    Source* s = &g->src[g->n_sources];
    std::memset(s, 0, sizeof(*s));
    s->kind = kind;
    s->channel_mask = mask;
    s->amplitude = amplitude;
    s->start_index = start;
    s->stop_index = stop;
    s->ramp_frames = ramp;
    return s;
}

// 64-bit phase of an angle in radians (2^64 = one cycle).
static uint64_t phase_of(double rad) {
    double cycles = rad / (2.0 * kPi);
    cycles -= std::floor(cycles);
    return static_cast<uint64_t>(cycles * kTwoTo64);
}

int gen_add_tone(Generator* g, uint32_t channel_mask, double freq_hz, double amplitude, double phase_rad,
                 uint64_t start_index, uint64_t stop_index, uint32_t ramp_frames) {
    Source* s = new_source(g, SRC_TONE, channel_mask, amplitude, start_index, stop_index, ramp_frames);
    if (!s) return -1;
    s->tone.index0 = start_index;
    s->tone.phase0 = phase_of(phase_rad);
    s->tone.step = nco_step(freq_hz, g->sample_rate);
    return static_cast<int>(g->n_sources++);
}

int gen_add_stepped_sine(Generator* g, uint32_t channel_mask, const double* freqs, uint32_t n, double amplitude,
                         uint64_t settle, uint64_t dwell, uint64_t ramp, uint64_t gap, uint64_t start_index) {
    if (n == 0 || n > kMaxSteps || settle < ramp) return -1;
    Source* s = new_source(g, SRC_STEPPED_SINE, channel_mask, amplitude, start_index, UINT64_MAX, 0);
    if (!s) return -1;
    s->steps = static_cast<StepSchedule*>(std::calloc(1, sizeof(StepSchedule)));
    if (!s->steps) return -1;
    StepSchedule* st = s->steps;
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
}

int gen_add_noise(Generator* g, uint32_t channel_mask, double rms, uint64_t seed, bool gaussian, uint64_t start_index,
                  uint64_t stop_index, uint32_t ramp_frames) {
    Source* s = new_source(g, SRC_NOISE, channel_mask, rms, start_index, stop_index, ramp_frames);
    if (!s) return -1;
    s->seed = seed;
    s->gaussian = gaussian ? 1u : 0u;
    return static_cast<int>(g->n_sources++);
}

bool gen_retune(Generator* g, int source, double freq_hz, double phase_jump_rad, uint64_t at_index) {
    if (source < 0 || static_cast<uint32_t>(source) >= g->n_sources || g->src[source].kind != SRC_TONE) return false;
    ToneState* t = &g->src[source].tone;
    if (t->pending || at_index < t->index0) return false;
    t->pending = true;
    t->pending_index = at_index;
    t->pending_step = nco_step(freq_hz, g->sample_rate);
    t->pending_jump = phase_of(phase_jump_rad);
    return true;
}

// Raised-cosine envelope of a source with start, stop and ramp (1 between the ramps, 0 outside).
static double envelope(uint64_t n, uint64_t start, uint64_t stop, uint32_t ramp) {
    if (n < start) return 0.0;
    double e = 1.0;
    if (ramp > 0 && n - start < ramp) e = 0.5 - 0.5 * std::cos(kPi * static_cast<double>(n - start) / ramp);
    if (stop != UINT64_MAX && n >= stop) {
        if (ramp == 0 || n - stop >= ramp) return 0.0;
        e *= 0.5 + 0.5 * std::cos(kPi * static_cast<double>(n - stop) / ramp);
    }
    return e;
}

// splitmix64: a well-mixed 64-bit value from a counter, so noise is a function of (seed, index).
static uint64_t mix64(uint64_t x) {
    x += 0x9E3779B97F4A7C15ull;
    x = (x ^ (x >> 30)) * 0xBF58476D1CE4E5B9ull;
    x = (x ^ (x >> 27)) * 0x94D049BB133111EBull;
    return x ^ (x >> 31);
}

static double unit_open(uint64_t x) { return (static_cast<double>(x >> 11) + 0.5) * (1.0 / 9007199254740992.0); }

static double noise_value(const Source* s, uint64_t n) {
    uint64_t h = mix64(s->seed ^ mix64(n));
    if (!s->gaussian) return std::sqrt(3.0) * (2.0 * unit_open(h) - 1.0);  // uniform, rms 1
    double u1 = unit_open(h), u2 = unit_open(mix64(h ^ 0xD1B54A32D192ED03ull));
    return std::sqrt(-2.0 * std::log(u1)) * std::cos(2.0 * kPi * u2);  // Gaussian, rms 1
}

static double tone_sin(const Generator* g, uint64_t phase) {
    double c, s;
    nco_cos_sin(&g->table, phase, &c, &s);
    return s;
}

// Fold a pending retune into the tone once rendering has reached it.
static void tone_fold(ToneState* t, uint64_t first) {
    if (!t->pending || first < t->pending_index) return;
    uint64_t at = t->pending_index;
    t->phase0 = t->phase0 + (at - t->index0) * t->step + t->pending_jump;
    t->index0 = at;
    t->step = t->pending_step;
    t->pending = false;
}

static uint64_t tone_phase_at(const ToneState* t, uint64_t n) {
    if (t->pending && n >= t->pending_index) {
        uint64_t at = t->pending_index;
        uint64_t p_at = t->phase0 + (at - t->index0) * t->step + t->pending_jump;
        return p_at + (n - at) * t->pending_step;
    }
    return t->phase0 + (n - t->index0) * t->step;
}

uint64_t gen_tone_phase(const Generator* g, int source, uint64_t n) { return tone_phase_at(&g->src[source].tone, n); }

static void add_to_channels(float* frame, uint32_t channels, uint32_t mask, double v) {
    for (uint32_t c = 0; c < channels; ++c)
        if (mask & (1u << c)) frame[c] += static_cast<float>(v);
}

void gen_render(Generator* g, uint64_t first, uint32_t frames, float* out) {
    const uint32_t ch = g->channels;
    std::memset(out, 0, static_cast<size_t>(frames) * ch * sizeof(float));
    for (uint32_t si = 0; si < g->n_sources; ++si) {
        Source* s = &g->src[si];
        if (s->kind == SRC_TONE) tone_fold(&s->tone, first);
        for (uint32_t i = 0; i < frames; ++i) {
            const uint64_t n = first + i;
            if (n < s->start_index) continue;
            double v = 0.0;
            switch (s->kind) {
            case SRC_TONE: {
                double e = envelope(n, s->start_index, s->stop_index, s->ramp_frames);
                if (e != 0.0) v = s->amplitude * e * tone_sin(g, tone_phase_at(&s->tone, n));
                break;
            }
            case SRC_NOISE: {
                double e = envelope(n, s->start_index, s->stop_index, s->ramp_frames);
                if (e != 0.0) v = s->amplitude * e * noise_value(s, n);
                break;
            }
            case SRC_STEPPED_SINE: {
                const StepSchedule* st = s->steps;
                uint64_t rel = n - s->start_index, k = rel / st->length;
                if (k >= st->n) break;
                uint64_t u = rel - k * st->length;
                uint64_t down = st->settle + st->dwell;
                if (u >= down + st->ramp) break;  // in the gap
                double e = 1.0;
                if (st->ramp > 0 && u < st->ramp) e = 0.5 - 0.5 * std::cos(kPi * static_cast<double>(u) / st->ramp);
                if (st->ramp > 0 && u >= down)
                    e = 0.5 + 0.5 * std::cos(kPi * static_cast<double>(u - down) / st->ramp);
                v = s->amplitude * e * tone_sin(g, u * st->step[k]);
                break;
            }
            default: break;
            }
            if (v != 0.0) add_to_channels(out + static_cast<size_t>(i) * ch, ch, s->channel_mask, v);
        }
    }
}

bool gen_step_info(const Generator* g, int source, uint32_t k, double* freq_hz, uint64_t* phase_step,
                   uint64_t* step_start, uint64_t* window_start, uint64_t* window_frames) {
    if (source < 0 || static_cast<uint32_t>(source) >= g->n_sources) return false;
    const Source* s = &g->src[source];
    if (s->kind != SRC_STEPPED_SINE || k >= s->steps->n) return false;
    const StepSchedule* st = s->steps;
    *freq_hz = st->freq[k];
    *phase_step = st->step[k];
    *step_start = s->start_index + k * st->length;
    *window_start = *step_start + st->settle;
    *window_frames = st->dwell;
    return true;
}

uint64_t gen_end_index(const Generator* g) {
    uint64_t end = 0;
    for (uint32_t i = 0; i < g->n_sources; ++i) {
        const Source* s = &g->src[i];
        uint64_t e;
        if (s->kind == SRC_STEPPED_SINE)
            e = s->start_index + s->steps->n * s->steps->length;
        else if (s->stop_index == UINT64_MAX)
            return UINT64_MAX;
        else
            e = s->stop_index + s->ramp_frames;
        if (e > end) end = e;
    }
    return end;
}
