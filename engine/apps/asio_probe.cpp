// The ASIO host probe (framework_plan.md, Table 269, phase 2; Section 110.12, step 4): lists the ASIO drivers in the
// registry and describes each, or the one named: its channels with their names and sample types, its buffer sizes,
// the rates it accepts, its clock sources, and the latencies with buffers of its preferred size (and of its smallest
// and largest, if it offers more than one). With --run it starts the driver for a few seconds with buffers for every
// channel, its outputs silent, and reports the callbacks: their number and period, the steps of the sample position,
// the driver's system time against the performance counter, and the driver's messages. Every call to the driver runs
// on the ASIO control thread (asio_host.h). Built with ENGINE_WITH_ASIO only.
//
//   asio_probe [--driver NAME] [--size N] [--rate HZ] [--run SECONDS]
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include <windows.h>
#include <objbase.h>

#include "asio_host.h"
#include "asiosys.h"
#include "asio.h"

namespace {

struct Args {
    std::string driver;  // empty: every driver
    int32_t size = 0;    // 0: the driver's preferred size
    double rate = 0.0;   // 0: the rate the driver runs at
    double run_s = 0.0;  // 0: no run
};

// ---- the run's callbacks (the driver's threads) ----

struct Run {
    std::vector<ASIOBufferInfo> bi;
    std::vector<uint32_t> bytes;  // per buffer: bytes per sample
    int32_t size = 0;
    bool output_ready = false;
    double qpc_ms = 0.0;  // milliseconds per tick of the performance counter
    std::atomic<uint32_t> calls{0}, time_info_calls{0};
    std::atomic<uint32_t> resets{0}, resyncs{0}, latency_changes{0}, overloads{0}, rate_changes{0};
    // written by the callback, read after the driver has stopped
    int64_t qpc_first = 0, qpc_last = 0;
    double period_min = 0.0, period_max = 0.0;
    uint64_t pos_first = 0, pos_last = 0;
    int64_t step_min = 0, step_max = 0;
    bool pos_valid = false, pos_seen = false;
    uint64_t sys_first_ns = 0, sys_last_ns = 0;
    uint64_t sys_steps = 0;  // calls whose system time differs from the previous one
};
Run g_run;

uint64_t samples_of(const ASIOSamples& s) { return (static_cast<uint64_t>(s.hi) << 32) | s.lo; }
uint64_t stamp_of(const ASIOTimeStamp& t) { return (static_cast<uint64_t>(t.hi) << 32) | t.lo; }

ASIOTime* on_time_info(ASIOTime* t, ASIOInt32 index, ASIOBool) {
    LARGE_INTEGER now;
    QueryPerformanceCounter(&now);
    const uint32_t k = g_run.calls.fetch_add(1, std::memory_order_relaxed);
    if (k == 0) {
        g_run.qpc_first = now.QuadPart;
    } else {
        const double d = static_cast<double>(now.QuadPart - g_run.qpc_last) * g_run.qpc_ms;
        if (k == 1 || d < g_run.period_min) g_run.period_min = d;
        if (k == 1 || d > g_run.period_max) g_run.period_max = d;
    }
    g_run.qpc_last = now.QuadPart;
    if (t != nullptr && (t->timeInfo.flags & kSamplePositionValid)) {
        const uint64_t p = samples_of(t->timeInfo.samplePosition);
        if (g_run.pos_seen) {
            const int64_t s = static_cast<int64_t>(p - g_run.pos_last);
            if (!g_run.pos_valid || s < g_run.step_min) g_run.step_min = s;
            if (!g_run.pos_valid || s > g_run.step_max) g_run.step_max = s;
            g_run.pos_valid = true;
        } else {
            g_run.pos_first = p;
        }
        g_run.pos_last = p;
        g_run.pos_seen = true;
    }
    if (t != nullptr && (t->timeInfo.flags & kSystemTimeValid)) {
        const uint64_t ns = stamp_of(t->timeInfo.systemTime);
        if (k == 0) g_run.sys_first_ns = ns;
        else if (ns != g_run.sys_last_ns) ++g_run.sys_steps;
        g_run.sys_last_ns = ns;
    }
    // the outputs silent: zeros in the half the driver hands over
    for (size_t i = 0; i < g_run.bi.size(); ++i)
        if (g_run.bi[i].isInput == ASIOFalse && g_run.bytes[i] > 0)
            std::memset(g_run.bi[i].buffers[index], 0, static_cast<size_t>(g_run.size) * g_run.bytes[i]);
    if (g_run.output_ready) ASIOOutputReady();
    return nullptr;
}

ASIOTime* on_switch_time_info(ASIOTime* t, ASIOInt32 index, ASIOBool direct) {
    g_run.time_info_calls.fetch_add(1, std::memory_order_relaxed);
    return on_time_info(t, index, direct);
}

void on_switch(ASIOInt32 index, ASIOBool direct) {  // a driver without time info: the position asked for
    ASIOTime t = {};
    if (ASIOGetSamplePosition(&t.timeInfo.samplePosition, &t.timeInfo.systemTime) == ASE_OK)
        t.timeInfo.flags = kSystemTimeValid | kSamplePositionValid;
    on_time_info(&t, index, direct);
}

void on_rate(ASIOSampleRate) { g_run.rate_changes.fetch_add(1, std::memory_order_relaxed); }

ASIOInt32 on_message(ASIOInt32 selector, ASIOInt32 value, void*, double*) {
    switch (selector) {
        case kAsioSelectorSupported:
            return value == kAsioResetRequest || value == kAsioEngineVersion || value == kAsioResyncRequest ||
                           value == kAsioLatenciesChanged || value == kAsioSupportsTimeInfo || value == kAsioOverload
                       ? 1
                       : 0;
        case kAsioEngineVersion: return 2;
        case kAsioResetRequest: g_run.resets.fetch_add(1); return 1;
        case kAsioResyncRequest: g_run.resyncs.fetch_add(1); return 1;
        case kAsioLatenciesChanged: g_run.latency_changes.fetch_add(1); return 1;
        case kAsioSupportsTimeInfo: return 1;
        case kAsioOverload: g_run.overloads.fetch_add(1); return 1;
        default: return 0;
    }
}

// ---- the report ----

void print_desc(const AsioDesc& d) {
    std::printf("  name: %s, driver version %d\n", d.name, d.driver_version);
    std::printf("  channels: %d inputs, %d outputs\n", d.inputs, d.outputs);
    for (const AsioChannelDesc& c : d.channels)
        std::printf("    %s %2d: %-31s  %s (%u bytes), group %d\n", c.input ? "in " : "out", c.index, c.name,
                    asio_sample_type_name(c.type), asio_sample_type_bytes(c.type), c.group);
    std::printf("  buffer sizes: smallest %d, largest %d, preferred %d, granularity %d; the sizes:", d.min_size,
                d.max_size, d.preferred_size, d.granularity);
    for (size_t i = 0; i < d.sizes.size() && i < 64; ++i) std::printf(" %d", d.sizes[i]);
    if (d.sizes.size() > 64) std::printf(" ... (%zu)", d.sizes.size());
    std::printf("\n  rate now: %.0f Hz; accepted of those tried:", d.rate);
    for (double r : d.rates) std::printf(" %.0f", r);
    std::printf("\n  clock sources:");
    for (const AsioClockDesc& c : d.clocks) std::printf(" [%d] %s%s", c.index, c.name, c.current ? " (current)" : "");
    std::printf("\n  time info: %s; reports overloads: %s\n", d.can_time_info ? "yes" : "no",
                d.can_report_overload ? "yes" : "no");
}

void print_latency(const AsioLatency& l, double rate) {
    const double ms = rate > 0 ? 1000.0 / rate : 0.0;
    std::printf("  buffers of %d frames: input latency %d frames (%.3f ms), output latency %d frames (%.3f ms), "
                "sum %d frames (%.3f ms); ",
                l.size, l.input, l.input * ms, l.output, l.output * ms, l.input + l.output, (l.input + l.output) * ms);
    if (l.internal_known)
        std::printf("the driver's own buffering within them: input %d, output %d frames; ", l.internal_input,
                    l.internal_output);
    else
        std::printf("the driver's own buffering: not reported; ");
    std::printf("ASIOOutputReady: %s\n", l.output_ready ? "supported" : "not supported");
}

bool do_run(const AsioDesc& d, int32_t size, double seconds, char* err, size_t errlen) {
    g_run.bi.clear();
    g_run.bytes.clear();
    for (const AsioChannelDesc& c : d.channels) {
        ASIOBufferInfo b = {};
        b.isInput = c.input ? ASIOTrue : ASIOFalse;
        b.channelNum = c.index;
        g_run.bi.push_back(b);
        g_run.bytes.push_back(asio_sample_type_bytes(c.type));
    }
    g_run.size = size;
    LARGE_INTEGER f;
    QueryPerformanceFrequency(&f);
    g_run.qpc_ms = 1000.0 / static_cast<double>(f.QuadPart);
    static ASIOCallbacks cb = {on_switch, on_rate, on_message, on_switch_time_info};
    ASIOError e = ASIOCreateBuffers(g_run.bi.data(), static_cast<ASIOInt32>(g_run.bi.size()), size, &cb);
    if (e != ASE_OK) {
        std::snprintf(err, errlen, "ASIOCreateBuffers: %s", asio_error_name(e));
        return false;
    }
    g_run.output_ready = ASIOOutputReady() == ASE_OK;
    for (size_t i = 0; i < g_run.bi.size(); ++i)  // both halves silent before the start
        if (g_run.bi[i].isInput == ASIOFalse && g_run.bytes[i] > 0)
            for (int h = 0; h < 2; ++h) std::memset(g_run.bi[i].buffers[h], 0, static_cast<size_t>(size) * g_run.bytes[i]);
    e = ASIOStart();
    if (e != ASE_OK) {
        ASIODisposeBuffers();
        std::snprintf(err, errlen, "ASIOStart: %s", asio_error_name(e));
        return false;
    }
    asio_pump_messages(static_cast<uint32_t>(seconds * 1000.0));
    ASIOStop();
    ASIOSamples sp = {};
    ASIOTimeStamp ts = {};
    const ASIOError pe = ASIOGetSamplePosition(&sp, &ts);
    ASIODisposeBuffers();
    const uint32_t calls = g_run.calls.load();
    double rate = 0.0;
    ASIOSampleRate r = 0.0;
    if (ASIOGetSampleRate(&r) == ASE_OK) rate = r;
    const double expect_ms = rate > 0 ? size * 1000.0 / rate : 0.0;
    std::printf("  run: %.1f s at %.0f Hz, buffers of %d frames for %d inputs and %d outputs, outputs silent\n", seconds,
                rate, size, d.inputs, d.outputs);
    std::printf("    callbacks: %u (with time info %u); %.1f expected from the rate\n", calls,
                g_run.time_info_calls.load(), expect_ms > 0 ? seconds * 1000.0 / expect_ms : 0.0);
    if (calls > 1) {
        const double mean = static_cast<double>(g_run.qpc_last - g_run.qpc_first) * g_run.qpc_ms / (calls - 1);
        std::printf("    period: mean %.4f ms, min %.4f ms, max %.4f ms; %.4f ms expected (N / fs)\n", mean,
                    g_run.period_min, g_run.period_max, expect_ms);
    }
    if (g_run.pos_valid)
        std::printf("    sample position: from %llu to %llu, steps from %lld to %lld frames\n",
                    static_cast<unsigned long long>(g_run.pos_first), static_cast<unsigned long long>(g_run.pos_last),
                    static_cast<long long>(g_run.step_min), static_cast<long long>(g_run.step_max));
    else
        std::printf("    sample position: not reported in the callbacks\n");
    if (calls > 1 && g_run.sys_last_ns > g_run.sys_first_ns) {
        const double sys_ms = static_cast<double>(g_run.sys_last_ns - g_run.sys_first_ns) * 1e-6;
        const double qpc_span = static_cast<double>(g_run.qpc_last - g_run.qpc_first) * g_run.qpc_ms;
        std::printf("    the driver's system time: %.3f ms over the run against %.3f ms of the performance counter; it "
                    "changed in %llu of %u callbacks\n",
                    sys_ms, qpc_span, static_cast<unsigned long long>(g_run.sys_steps), calls - 1);
    }
    if (pe == ASE_OK)
        std::printf("    ASIOGetSamplePosition after the stop: %llu\n", static_cast<unsigned long long>(samples_of(sp)));
    std::printf("    messages: reset requests %u, resyncs %u, latencies changed %u, overloads %u, rate changes %u\n",
                g_run.resets.load(), g_run.resyncs.load(), g_run.latency_changes.load(), g_run.overloads.load(),
                g_run.rate_changes.load());
    return true;
}

void probe_driver(AsioControl& ctl, const std::string& name, const Args& a) {
    std::printf("\ndriver: %s\n", name.c_str());
    char err[256] = {};
    AsioDesc d = {};
    if (!asio_load(name.c_str(), ctl.window(), &d, err, sizeof(err))) {
        std::printf("  %s\n", err);
        return;
    }
    if (a.rate > 0) {
        const ASIOError e = ASIOSetSampleRate(a.rate);
        std::printf("  ASIOSetSampleRate(%.0f): %s\n", a.rate, asio_error_name(e));
    }
    if (!asio_describe(&d, err, sizeof(err))) {
        std::printf("  %s\n", err);
        asio_unload();
        return;
    }
    print_desc(d);
    std::vector<int32_t> sizes;
    sizes.push_back(a.size > 0 ? a.size : d.preferred_size);
    if (a.size == 0 && d.sizes.size() > 1) {
        if (d.min_size != d.preferred_size) sizes.push_back(d.min_size);
        if (d.max_size != d.preferred_size) sizes.push_back(d.max_size);
    }
    for (int32_t s : sizes) {
        AsioLatency l = {};
        if (asio_latencies(d, s, &l, err, sizeof(err))) print_latency(l, d.rate);
        else std::printf("  buffers of %d frames: %s\n", s, err);
    }
    if (a.run_s > 0 && !do_run(d, sizes[0], a.run_s, err, sizeof(err))) std::printf("  run: %s\n", err);
    asio_unload();
}

bool parse(int argc, char** argv, Args* a) {
    for (int i = 1; i < argc; ++i) {
        const bool more = i + 1 < argc;
        if (!std::strcmp(argv[i], "--driver") && more) a->driver = argv[++i];
        else if (!std::strcmp(argv[i], "--size") && more) a->size = std::atoi(argv[++i]);
        else if (!std::strcmp(argv[i], "--rate") && more) a->rate = std::atof(argv[++i]);
        else if (!std::strcmp(argv[i], "--run") && more) a->run_s = std::atof(argv[++i]);
        else return false;
    }
    return a->size >= 0 && a->rate >= 0 && a->run_s >= 0 && a->run_s <= 60;
}

}  // namespace

int main(int argc, char** argv) {
    Args a;
    if (!parse(argc, argv, &a)) {
        std::printf("usage: asio_probe [--driver NAME] [--size N] [--rate HZ] [--run SECONDS (at most 60)]\n");
        return 2;
    }
    AsioControl ctl;
    char err[256] = {};
    if (!ctl.start(err, sizeof(err))) {
        std::printf("%s\n", err);
        return 1;
    }
    std::vector<std::string> names;
    ctl.run([&] { names = asio_driver_names(); });
    std::printf("ASIO drivers registered (HKEY_LOCAL_MACHINE\\SOFTWARE\\ASIO): %zu\n", names.size());
    for (size_t i = 0; i < names.size(); ++i) std::printf("  [%zu] %s\n", i, names[i].c_str());
    bool found = a.driver.empty();
    for (const std::string& n : names) {
        if (!a.driver.empty() && n != a.driver) continue;
        found = true;
        ctl.run([&] { probe_driver(ctl, n, a); });
    }
    if (!found) std::printf("no driver named \"%s\"\n", a.driver.c_str());
    ctl.stop();
    return found ? 0 : 1;
}
