// The ASIO stream's work at each buffer switch (asio_core.h; framework_plan.md, Section 110.3).
#include "asio_core.h"

#include <bit>
#include <climits>
#include <cmath>
#include <cstring>

#include "block_log.h"

static_assert(std::endian::native == std::endian::little,
              "the LSB sample types are read and written as the host's own integers and floats");

namespace {

void bump(std::atomic<uint64_t>& a, uint64_t n = 1) {
    a.store(a.load(std::memory_order_relaxed) + n, std::memory_order_relaxed);  // one writer: the driver's callback
}

bool is_float(int32_t t) { return t == ASIO_T_FLOAT32LSB || t == ASIO_T_FLOAT64LSB; }

// The valid bits of the 32-bit word types: 32 for Int32LSB, and for the words that hold fewer, right-aligned (asio.h:
// "32 bit data with 16 bit alignment" and so on), 16, 18, 20 or 24; 0 for the other types.
int word_bits(int32_t t) {
    switch (t) {
        case ASIO_T_INT32LSB: return 32;
        case ASIO_T_INT32LSB16: return 16;
        case ASIO_T_INT32LSB18: return 18;
        case ASIO_T_INT32LSB20: return 20;
        case ASIO_T_INT32LSB24: return 24;
        default: return 0;
    }
}

// A sample as a code of `bits` bits, full scale at +-1: rounded to the nearest code and held at the largest codes, as
// convert_from_samples writes the integer formats (sample.cpp).
int32_t code_of(double x, int bits) {
    const double scale = std::ldexp(1.0, bits - 1);
    const double v = std::nearbyint(x * scale);
    if (v >= scale - 1.0) return static_cast<int32_t>(scale - 1.0);
    if (v <= -scale) return static_cast<int32_t>(-scale);
    return static_cast<int32_t>(v);
}

// Input channel k's half into column k of N interleaved full-scale words (stride: the inputs).
void input_words(int32_t t, const void* src, int32_t* dst, uint32_t stride, uint32_t n) {
    switch (t) {
        case ASIO_T_INT16LSB: {
            const int16_t* s = static_cast<const int16_t*>(src);
            for (uint32_t j = 0; j < n; ++j) dst[static_cast<size_t>(j) * stride] = static_cast<int32_t>(s[j]) * 65536;
            break;
        }
        case ASIO_T_INT24LSB: {
            const uint8_t* s = static_cast<const uint8_t*>(src);
            for (uint32_t j = 0; j < n; ++j) {
                const uint32_t u = static_cast<uint32_t>(s[3 * j]) | static_cast<uint32_t>(s[3 * j + 1]) << 8 |
                                   static_cast<uint32_t>(s[3 * j + 2]) << 16;
                dst[static_cast<size_t>(j) * stride] = static_cast<int32_t>(u << 8);
            }
            break;
        }
        case ASIO_T_FLOAT32LSB: {
            const float* s = static_cast<const float*>(src);
            for (uint32_t j = 0; j < n; ++j) dst[static_cast<size_t>(j) * stride] = code_of(s[j], 32);
            break;
        }
        case ASIO_T_FLOAT64LSB: {
            const double* s = static_cast<const double*>(src);
            for (uint32_t j = 0; j < n; ++j) dst[static_cast<size_t>(j) * stride] = code_of(s[j], 32);
            break;
        }
        default: {  // Int32LSB, and the words of 16 to 24 bits moved to the top of the word (their sign bit with them)
            const int shift = 32 - word_bits(t);
            const uint32_t* s = static_cast<const uint32_t*>(src);
            for (uint32_t j = 0; j < n; ++j) dst[static_cast<size_t>(j) * stride] = static_cast<int32_t>(s[j] << shift);
            break;
        }
    }
}

// The same into floats, when every input is a float type.
void input_floats(int32_t t, const void* src, float* dst, uint32_t stride, uint32_t n) {
    if (t == ASIO_T_FLOAT32LSB) {
        const float* s = static_cast<const float*>(src);
        for (uint32_t j = 0; j < n; ++j) dst[static_cast<size_t>(j) * stride] = s[j];
    } else {
        const double* s = static_cast<const double*>(src);
        for (uint32_t j = 0; j < n; ++j) dst[static_cast<size_t>(j) * stride] = static_cast<float>(s[j]);
    }
}

// Output channel k's samples of n interleaved frames x into its half, from frame `at` of the half.
void output_column(AsioCore* c, uint32_t k, void* half, uint32_t at, const float* x, uint32_t n) {
    const int32_t t = c->out_types[k];
    const uint32_t C = c->outputs;
    float* col = c->column.data();
    for (uint32_t j = 0; j < n; ++j) col[j] = x[static_cast<size_t>(j) * C + k];
    uint8_t* d = static_cast<uint8_t*>(half) + static_cast<size_t>(at) * asio_core_type_bytes(t);
    switch (t) {
        case ASIO_T_INT16LSB: convert_from_samples(FMT_I16, col, d, n); break;
        case ASIO_T_INT24LSB: convert_from_samples(FMT_I24, col, d, n); break;
        case ASIO_T_INT32LSB: convert_from_samples(FMT_I32, col, d, n); break;
        case ASIO_T_FLOAT32LSB: convert_from_samples(FMT_F32, col, d, n); break;
        case ASIO_T_FLOAT64LSB: {
            double* w = reinterpret_cast<double*>(d);
            for (uint32_t j = 0; j < n; ++j) w[j] = col[j];
            break;
        }
        default: {  // the words of 16 to 24 bits: the code right-aligned, its sign extended through the word
            const int bits = word_bits(t);
            int32_t* w = reinterpret_cast<int32_t*>(d);
            for (uint32_t j = 0; j < n; ++j) w[j] = code_of(col[j], bits);
            break;
        }
    }
}

}  // namespace

bool asio_core_type_supported(int32_t type) { return asio_core_type_bytes(type) != 0; }

uint32_t asio_core_type_bytes(int32_t type) {
    switch (type) {
        case ASIO_T_INT16LSB: return 2;
        case ASIO_T_INT24LSB: return 3;
        case ASIO_T_INT32LSB:
        case ASIO_T_FLOAT32LSB:
        case ASIO_T_INT32LSB16:
        case ASIO_T_INT32LSB18:
        case ASIO_T_INT32LSB20:
        case ASIO_T_INT32LSB24: return 4;
        case ASIO_T_FLOAT64LSB: return 8;
        default: return 0;
    }
}

bool asio_core_init(AsioCore* c, uint32_t inputs, const int32_t* in_types, uint32_t outputs, const int32_t* out_types,
                    uint32_t size, double rate, uint32_t in_latency, uint32_t out_latency, const char** why) {
    *why = nullptr;
    if (size == 0 || !(rate > 0.0)) {
        *why = "the buffer size and the rate must be above zero";
        return false;
    }
    for (uint32_t k = 0; k < inputs; ++k)
        if (!asio_core_type_supported(in_types[k])) {
            *why = "an input's sample type is not one the stream converts (big-endian or DSD)";
            return false;
        }
    for (uint32_t k = 0; k < outputs; ++k)
        if (!asio_core_type_supported(out_types[k])) {
            *why = "an output's sample type is not one the stream converts (big-endian or DSD)";
            return false;
        }
    c->inputs = inputs;
    c->outputs = outputs;
    c->in_types.assign(in_types, in_types + inputs);
    c->out_types.assign(out_types, out_types + outputs);
    c->in_halves.assign(2 * static_cast<size_t>(inputs), nullptr);
    c->out_halves.assign(2 * static_cast<size_t>(outputs), nullptr);
    c->size = size;
    c->rate = rate;
    c->in_latency.store(in_latency, std::memory_order_relaxed);
    c->out_latency.store(out_latency, std::memory_order_relaxed);
    bool all_float = inputs > 0;
    for (uint32_t k = 0; k < inputs; ++k) all_float = all_float && is_float(in_types[k]);
    c->ingest_format = all_float ? FMT_F32 : FMT_I32;
    c->in_words.assign(all_float ? 0 : static_cast<size_t>(size) * inputs, 0);
    c->in_floats.assign(all_float ? static_cast<size_t>(size) * inputs : 0, 0.0f);
    c->column.assign(size, 0.0f);
    c->have_pos = false;
    c->next_pos = 0;
    c->dll_on = false;
    c->ring_shift_valid.store(0, std::memory_order_relaxed);
    return true;  // the counts go on: a stream opened again keeps counting
}

uint64_t asio_core_smoothed_time(AsioCore* c, uint64_t pos, uint64_t qpc_100ns) {
    if (qpc_100ns == 0) return 0;
    if (!(c->dll_bandwidth_hz > 0.0)) return qpc_100ns;
    const double half = static_cast<double>(c->size) * 1e7 / c->rate;  // a half's duration, 100 ns
    if (!c->dll_on || pos < c->dll_pos) {  // the first switch, or a position back: the loop starts from this callback
        // Adriaensen's second-order loop ("Using a DLL to filter time", 2005): Section 3, Eqs. (9) to (12), w = 2 pi B T
        // for a period T = N / fs, b = sqrt(2) w, c = w^2; Section 4, the start below and the update after it
        const double w = 2.0 * 3.14159265358979323846 * c->dll_bandwidth_hz * static_cast<double>(c->size) / c->rate;
        c->dll_b = std::sqrt(2.0) * w;
        c->dll_c = w * w;
        c->dll_base = qpc_100ns;
        c->dll_e2 = half;
        c->dll_t0 = 0.0;
        c->dll_t1 = half;
        c->dll_pos = pos + c->size;
        c->dll_on = true;
        return qpc_100ns;
    }
    if (pos > c->dll_pos)  // halves skipped: the prediction moves on by them
        c->dll_t1 += static_cast<double>(pos - c->dll_pos) * c->dll_e2 / static_cast<double>(c->size);
    const double tm = static_cast<double>(static_cast<int64_t>(qpc_100ns - c->dll_base));
    const double e = tm - c->dll_t1;
    c->dll_t0 = c->dll_t1;
    c->dll_t1 += c->dll_b * e + c->dll_e2;
    c->dll_e2 += c->dll_c * e;
    c->dll_pos = pos + c->size;
    return static_cast<uint64_t>(static_cast<int64_t>(c->dll_base) + std::llround(c->dll_t0));
}

void asio_core_set_halves(AsioCore* c, bool input, uint32_t k, void* half0, void* half1) {
    std::vector<void*>& v = input ? c->in_halves : c->out_halves;
    v[2 * static_cast<size_t>(k)] = half0;
    v[2 * static_cast<size_t>(k) + 1] = half1;
}

void asio_core_set_latencies(AsioCore* c, uint32_t in_latency, uint32_t out_latency) {
    c->in_latency.store(in_latency, std::memory_order_relaxed);
    c->out_latency.store(out_latency, std::memory_order_relaxed);
}

void asio_core_switch(AsioCore* c, int index, uint64_t pos, uint64_t qpc_100ns) {
    const uint32_t N = c->size;
    const size_t h = static_cast<size_t>(index & 1);
    bump(c->switches);
    uint32_t flags = 0;
    uint64_t skip = 0;
    if (c->have_pos && pos != c->next_pos) {
        flags = BLK_DISCONTINUITY;
        if (pos > c->next_pos) {
            skip = pos - c->next_pos;
            bump(c->jumps);
            bump(c->jumped_frames, skip);
        } else {
            bump(c->backs);
        }
    }
    c->have_pos = true;
    c->next_pos = pos + N;
    // The switch's time: the loop's smoothed time for it (design C, Section 110.19), or the callback's own.
    const uint64_t t_sw = asio_core_smoothed_time(c, pos, qpc_100ns);

    // The input first (Section 110.3, item 7). Eq. (446): its first frame was taken L_in before the switch.
    bool have_in = false;
    uint64_t in_first = 0;  // the ingest's index of the half's first frame
    if (c->ingest != nullptr && c->inputs > 0) {
        const void* data = nullptr;
        if (c->ingest_format == FMT_F32) {
            for (uint32_t k = 0; k < c->inputs; ++k)
                input_floats(c->in_types[k], c->in_halves[2 * k + h], c->in_floats.data() + k, c->inputs, N);
            data = c->in_floats.data();
        } else {
            for (uint32_t k = 0; k < c->inputs; ++k)
                input_words(c->in_types[k], c->in_halves[2 * k + h], c->in_words.data() + k, c->inputs, N);
            data = c->in_words.data();
        }
        const double l_in = static_cast<double>(c->in_latency.load(std::memory_order_relaxed));
        const uint64_t age = static_cast<uint64_t>(std::llround(l_in * 1e7 / c->rate));
        const uint64_t t0 = t_sw > age ? t_sw - age : 0;
        if (ingest_packet(c->ingest, data, N, pos, t0, flags) == INGEST_WRITTEN) {
            in_first = ring_write_count(c->ingest->ring) - N;
            have_in = true;
        }
    }

    Output* o = c->output;
    if (o == nullptr || o->largest_write == 0) {
        for (uint32_t k = 0; k < c->outputs; ++k)
            std::memset(c->out_halves[2 * k + h], 0, static_cast<size_t>(N) * asio_core_type_bytes(c->out_types[k]));
        return;
    }
    // The frame sounding at the switch, which the half's first frame follows L_out frames later.
    const uint64_t l_out = c->out_latency.load(std::memory_order_relaxed);
    const uint64_t n0 = output_next_index(o) + skip;
    const bool timed = n0 >= l_out && t_sw != 0;
    const uint64_t play = timed ? n0 - l_out : 0;
    const uint64_t t = timed ? t_sw : 0;
    if (skip > 0) output_skip(o, skip, play, t);
    for (uint32_t done = 0; done < N;) {  // in pieces of at most the output's K
        const uint32_t n = static_cast<uint32_t>(N - done < o->largest_write ? N - done : o->largest_write);
        const float* x = output_render(o, n, play, t, 0);
        for (uint32_t k = 0; k < c->outputs; ++k) output_column(c, k, c->out_halves[2 * k + h], done, x, n);
        done += n;
    }
    if (have_in) {  // both rings hold this half: their shift (Section 110.19)
        c->ring_shift.store(static_cast<int64_t>(in_first - n0), std::memory_order_relaxed);
        c->ring_shift_valid.store(1, std::memory_order_release);
    }
}

void asio_core_restart(AsioCore* c) {
    c->have_pos = false;
    c->dll_on = false;
    c->ring_shift_valid.store(0, std::memory_order_relaxed);  // the new sessions' shift comes with the next switch
    bump(c->restarts);
    if (c->ingest != nullptr) ingest_end_session(c->ingest);
    if (c->output != nullptr) output_new_session(c->output);
}
