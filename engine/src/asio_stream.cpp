// The ASIO stream (asio_stream.h; framework_plan.md, Section 110.3).
#include "asio_stream.h"

#include <cmath>
#include <cstdio>
#include <cstring>
#include <vector>

#include <windows.h>
#include <objbase.h>  // the COM declarations the SDK's headers use, which WIN32_LEAN_AND_MEAN leaves out of windows.h

#include "asiosys.h"  // first: the platform's definitions for asio.h
#include "asio.h"
#include "platform.h"

// The sample types of asio_core.h are asio.h's (compared as integers: the two enumerations are different types).
static constexpr bool same_type(int32_t core, int32_t sdk) { return core == sdk; }
static_assert(same_type(ASIO_T_INT16LSB, ASIOSTInt16LSB) && same_type(ASIO_T_INT24LSB, ASIOSTInt24LSB) &&
                  same_type(ASIO_T_INT32LSB, ASIOSTInt32LSB) && same_type(ASIO_T_FLOAT32LSB, ASIOSTFloat32LSB) &&
                  same_type(ASIO_T_FLOAT64LSB, ASIOSTFloat64LSB) && same_type(ASIO_T_INT32LSB16, ASIOSTInt32LSB16) &&
                  same_type(ASIO_T_INT32LSB18, ASIOSTInt32LSB18) && same_type(ASIO_T_INT32LSB20, ASIOSTInt32LSB20) &&
                  same_type(ASIO_T_INT32LSB24, ASIOSTInt32LSB24),
              "the sample types of asio_core.h are asio.h's");

namespace {

// The SDK's callbacks carry no context: the program's one stream, set before its buffers are created.
std::atomic<AsioStream*> g_stream{nullptr};

uint64_t samples_of(const ASIOSamples& s) { return (static_cast<uint64_t>(s.hi) << 32) | s.lo; }

void bump(std::atomic<uint64_t>& a, uint64_t n = 1) { a.fetch_add(n, std::memory_order_relaxed); }

// One switch: the position from the time information (or the one expected), the core, ASIOOutputReady, and the time
// the work took, from the performance counter at the callback's entry.
void serve(AsioStream* s, const ASIOTime* t, ASIOInt32 index, uint64_t t_cb) {
    bump(s->counts.callbacks);
    uint64_t pos = 0;
    if (t != nullptr && (t->timeInfo.flags & kSamplePositionValid)) {
        pos = samples_of(t->timeInfo.samplePosition);
    } else {
        pos = s->core.have_pos ? s->core.next_pos : 0;
        bump(s->counts.without_position);
    }
    asio_core_switch(&s->core, static_cast<int>(index), pos, t_cb);
    if (s->output_ready) ASIOOutputReady();
    const uint64_t now = plat_monotonic_100ns();
    const uint64_t work = now > t_cb ? now - t_cb : 0;
    bump(s->counts.work_sum_100ns, work);
    if (work > s->counts.work_max_100ns.load(std::memory_order_relaxed))
        s->counts.work_max_100ns.store(work, std::memory_order_relaxed);
    if (static_cast<double>(work) > static_cast<double>(s->size) * 1e7 / s->rate) bump(s->counts.late);
}

ASIOTime* on_switch_time_info(ASIOTime* t, ASIOInt32 index, ASIOBool) {
    const uint64_t t_cb = plat_monotonic_100ns();
    AsioStream* s = g_stream.load(std::memory_order_acquire);
    if (s != nullptr) serve(s, t, index, t_cb);
    return nullptr;
}

void on_switch(ASIOInt32 index, ASIOBool) {  // a driver without time information: the position asked for
    const uint64_t t_cb = plat_monotonic_100ns();
    AsioStream* s = g_stream.load(std::memory_order_acquire);
    if (s == nullptr) return;
    bump(s->counts.without_time_info);
    ASIOTime t = {};
    if (ASIOGetSamplePosition(&t.timeInfo.samplePosition, &t.timeInfo.systemTime) == ASE_OK)
        t.timeInfo.flags = kSamplePositionValid | kSystemTimeValid;
    serve(s, &t, index, t_cb);
}

void on_rate(ASIOSampleRate r) {
    AsioStream* s = g_stream.load(std::memory_order_acquire);
    if (s == nullptr) return;
    bump(s->counts.rate_changes);
    if (std::fabs(r - s->rate) > 0.5) s->reset_requests.fetch_add(1, std::memory_order_release);  // the rings' rate
}

ASIOInt32 on_message(ASIOInt32 selector, ASIOInt32 value, void*, double*) {
    AsioStream* s = g_stream.load(std::memory_order_acquire);
    switch (selector) {
        case kAsioSelectorSupported:
            return value == kAsioEngineVersion || value == kAsioResetRequest || value == kAsioResyncRequest ||
                           value == kAsioLatenciesChanged || value == kAsioSupportsTimeInfo || value == kAsioOverload
                       ? 1
                       : 0;
        case kAsioEngineVersion: return 2;
        case kAsioResetRequest:
            if (s != nullptr) {
                bump(s->counts.resets);
                s->reset_requests.fetch_add(1, std::memory_order_release);
            }
            return 1;
        case kAsioResyncRequest:
            if (s != nullptr) bump(s->counts.resyncs);
            return 1;
        case kAsioLatenciesChanged:
            if (s != nullptr) {
                bump(s->counts.latency_changes);
                s->latency_requests.fetch_add(1, std::memory_order_release);
            }
            return 1;
        case kAsioSupportsTimeInfo: return 1;
        case kAsioOverload:
            if (s != nullptr) bump(s->counts.overloads);
            return 1;
        default: return 0;  // kAsioBufferSizeChange among them: asio.h has drivers send a reset request instead
    }
}

ASIOCallbacks g_callbacks = {on_switch, on_rate, on_message, on_switch_time_info};

bool failed(char* err, size_t errlen, const char* what, ASIOError e) {
    std::snprintf(err, errlen, "%s: %s", what, asio_error_name(e));
    return false;
}

}  // namespace

bool asio_stream_open(AsioStream* s, const char* driver, void* hwnd, double rate, int32_t size, char* err,
                      size_t errlen) {
    if (s->loaded) {
        std::snprintf(err, errlen, "the ASIO stream is open already");
        return false;
    }
    std::snprintf(s->driver, sizeof(s->driver), "%s", driver);
    if (!asio_load(driver, hwnd, &s->desc, err, errlen)) return false;
    s->loaded = true;
    const auto give_up = [&]() {
        if (s->prepared) ASIODisposeBuffers();
        s->prepared = false;
        g_stream.store(nullptr, std::memory_order_release);
        asio_unload();
        s->loaded = false;
        return false;
    };
    if (rate > 0.0) {
        ASIOError e = ASIOCanSampleRate(rate);
        if (e == ASE_OK) e = ASIOSetSampleRate(rate);
        if (e != ASE_OK) {
            std::snprintf(err, errlen, "the ASIO driver \"%s\" does not run at %.0f Hz: %s", driver, rate,
                          asio_error_name(e));
            return give_up();
        }
    }
    if (!asio_describe(&s->desc, err, errlen)) return give_up();
    if (rate > 0.0 && std::fabs(s->desc.rate - rate) > 0.5) {
        std::snprintf(err, errlen, "the ASIO driver \"%s\" runs at %.0f Hz after being set to %.0f Hz", driver,
                      s->desc.rate, rate);
        return give_up();
    }
    s->rate = s->desc.rate;
    s->size = size > 0 ? size : s->desc.preferred_size;
    bool offered = false;
    for (int32_t z : s->desc.sizes) offered = offered || z == s->size;
    if (!offered) {
        std::snprintf(err, errlen, "the ASIO driver \"%s\" offers no buffer of %d frames (%d to %d, preferred %d)",
                      driver, s->size, s->desc.min_size, s->desc.max_size, s->desc.preferred_size);
        return give_up();
    }
    std::vector<int32_t> in_types, out_types;
    std::vector<ASIOBufferInfo> bi;
    for (const AsioChannelDesc& c : s->desc.channels) {
        if (!asio_core_type_supported(c.type)) {
            std::snprintf(err, errlen, "%s %d (\"%s\") of the ASIO driver \"%s\" has the sample type %s, which the "
                          "stream does not convert",
                          c.input ? "input" : "output", c.index + 1, c.name, driver, asio_sample_type_name(c.type));
            return give_up();
        }
        (c.input ? in_types : out_types).push_back(c.type);
        ASIOBufferInfo b = {};
        b.isInput = c.input ? ASIOTrue : ASIOFalse;
        b.channelNum = c.index;
        bi.push_back(b);
    }
    g_stream.store(s, std::memory_order_release);  // the driver may send messages from ASIOCreateBuffers on
    ASIOError e = ASIOCreateBuffers(bi.data(), static_cast<ASIOInt32>(bi.size()), s->size, &g_callbacks);
    if (e != ASE_OK) {
        char what[64];
        std::snprintf(what, sizeof(what), "ASIOCreateBuffers (%d frames)", s->size);
        failed(err, errlen, what, e);
        return give_up();
    }
    s->prepared = true;
    ASIOInt32 li = 0, lo = 0;
    e = ASIOGetLatencies(&li, &lo);
    if (e != ASE_OK) {
        failed(err, errlen, "ASIOGetLatencies", e);
        return give_up();
    }
    s->in_latency = li > 0 ? li : 0;
    s->out_latency = lo > 0 ? lo : 0;
    s->output_ready = ASIOOutputReady() == ASE_OK;
    const char* why = nullptr;
    if (!asio_core_init(&s->core, static_cast<uint32_t>(in_types.size()), in_types.data(),
                        static_cast<uint32_t>(out_types.size()), out_types.data(), static_cast<uint32_t>(s->size),
                        s->rate, static_cast<uint32_t>(s->in_latency), static_cast<uint32_t>(s->out_latency), &why)) {
        std::snprintf(err, errlen, "the ASIO stream: %s", why);
        return give_up();
    }
    uint32_t ki = 0, ko = 0;
    for (const ASIOBufferInfo& b : bi) {
        const bool input = b.isInput == ASIOTrue;
        asio_core_set_halves(&s->core, input, input ? ki++ : ko++, b.buffers[0], b.buffers[1]);
    }
    return true;
}

bool asio_stream_start(AsioStream* s, Ingest* in, Output* out, char* err, size_t errlen) {
    if (!s->prepared || s->running) {
        std::snprintf(err, errlen, "%s", s->running ? "the ASIO stream runs already" : "the ASIO stream is not open");
        return false;
    }
    s->core.ingest = in;
    s->core.output = out;
    for (uint32_t k = 0; k < s->core.outputs; ++k)
        for (size_t h = 0; h < 2; ++h)
            std::memset(s->core.out_halves[2 * k + h], 0,
                        static_cast<size_t>(s->size) * asio_core_type_bytes(s->core.out_types[k]));
    const ASIOError e = ASIOStart();
    if (e != ASE_OK) return failed(err, errlen, "ASIOStart", e);
    s->running = true;
    return true;
}

void asio_stream_stop(AsioStream* s) {
    if (!s->running) return;
    ASIOStop();
    s->running = false;
}

void asio_stream_close(AsioStream* s) {
    asio_stream_stop(s);
    if (s->prepared) ASIODisposeBuffers();
    s->prepared = false;
    if (s->loaded) asio_unload();
    s->loaded = false;
    g_stream.store(nullptr, std::memory_order_release);
    s->core.ingest = nullptr;
    s->core.output = nullptr;
}

bool asio_stream_reopen(AsioStream* s, void* hwnd, char* err, size_t errlen) {
    Ingest* in = s->core.ingest;
    Output* out = s->core.output;
    const std::vector<int32_t> in_types = s->core.in_types, out_types = s->core.out_types;
    const double rate = s->rate;
    const int32_t size = s->size;
    char driver[kAsioNameLength];
    std::snprintf(driver, sizeof(driver), "%s", s->driver);
    asio_stream_close(s);
    if (!asio_stream_open(s, driver, hwnd, rate, size, err, errlen)) return false;
    if (s->core.in_types != in_types || s->core.out_types != out_types) {
        std::snprintf(err, errlen, "the ASIO driver \"%s\" has other channels after its reset", driver);
        asio_stream_close(s);
        return false;
    }
    s->core.ingest = in;
    s->core.output = out;
    asio_core_restart(&s->core);
    if (!asio_stream_start(s, in, out, err, errlen)) {
        asio_stream_close(s);
        return false;
    }
    return true;
}

bool asio_stream_update_latencies(AsioStream* s, char* err, size_t errlen) {
    ASIOInt32 li = 0, lo = 0;
    const ASIOError e = ASIOGetLatencies(&li, &lo);
    if (e != ASE_OK) return failed(err, errlen, "ASIOGetLatencies", e);
    s->in_latency = li > 0 ? li : 0;
    s->out_latency = lo > 0 ? lo : 0;
    asio_core_set_latencies(&s->core, static_cast<uint32_t>(s->in_latency), static_cast<uint32_t>(s->out_latency));
    return true;
}
