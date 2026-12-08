// Loopback probe (framework plan, step 4 and Section 18): plays a programme on a render endpoint and records it on a
// capture endpoint, on one interface or on two, then measures
//   - the offset Delta between input and output indices (Eq. 14): a coarse value from the two streams' time stamps,
//     refined by cross-correlation with a noise burst at the start and again at the end, whose difference shows a
//     drift between the two clocks;
//   - the response at every step of a stepped sine, with the reference from the output index (Eq. 15) and, if input 2
//     carries the stimulus through a cable, with the reference recorded on input 2;
//   - every late write of the render thread (underrun), which can be provoked with --render-stall-at.
// It uses only the engine's modules: the host with a render and a capture slot, the generator, the output ring, the
// ingest, the delay estimator and the demodulator.
//
// Usage: loopback_probe --help
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <thread>
#include <vector>

#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#include <objbase.h>

#include "demod.h"
#include "engine_host.h"
#include "generator.h"
#include "wasapi_devices.h"
#include "wasapi_stream.h"
#include "xcorr.h"

static const double kPi = 3.14159265358979323846;
static std::atomic<int> g_stop{0};
static BOOL WINAPI on_ctrl(DWORD) {
    g_stop.store(1);
    return TRUE;
}

struct Options {
    int render_device, capture_device;
    ShareMode render_share, capture_share;
    WaitMode wait;
    double period_ms, queue_ms;
    uint32_t poll_ms;
    double level_dbfs, limit_dbfs;
    uint32_t steps;
    double fmin, fmax, settle_ms, dwell_ms, gap_ms, ramp_ms, noise_s;
    uint32_t input_channel;  // the input that records the response
    bool recorded_ref;       // input 2 (channel 1) carries the stimulus through a cable
    double stall_at_s, stall_ms;
    const char* out_dir;
};

static void usage() {
    std::printf(
        "usage: loopback_probe [options]\n"
        "  --render-device N  --capture-device M   endpoint indices from device_lister (default: the defaults)\n"
        "  --render-shared  --capture-shared       shared mode (default: exclusive for both)\n"
        "  --event                                 event-driven waiting for both (default: timer-driven)\n"
        "  --period-ms P        timer-driven exclusive: requested device period (default: the device's default)\n"
        "  --queue-ms Q         frames queued ahead of the device on the output (default 100)\n"
        "  --poll-ms P          poll interval in timer-driven mode (default 2)\n"
        "  --level L            stimulus level in dBFS (default -20)\n"
        "  --limit L            output level limit in dBFS (default -6)\n"
        "  --steps N --fmin F --fmax F   stepped sine, logarithmic (default 24 steps, 100 Hz to 16 kHz)\n"
        "  --settle-ms S --dwell-ms D --gap-ms G --ramp-ms R   (default 50, 200, 20, 5)\n"
        "  --noise-s T          length of each noise burst (default 2)\n"
        "  --input C            input channel that records the response (default 0)\n"
        "  --recorded-ref       input 2 carries the stimulus through a cable: also use the recorded reference\n"
        "  --render-stall-at S --render-stall-ms M   hold the render thread once, to test underrun detection\n"
        "  --out DIR            write response.csv and summary.json into DIR (it must exist)\n");
}

static bool parse(int argc, char** argv, Options* o) {
    std::memset(o, 0, sizeof(*o));
    o->render_device = o->capture_device = -1;
    o->render_share = o->capture_share = SHARE_EXCLUSIVE;
    o->wait = WAIT_TIMER;
    o->queue_ms = 100;
    o->poll_ms = 2;
    o->level_dbfs = -20;
    o->limit_dbfs = -6;
    o->steps = 24;
    o->fmin = 100;
    o->fmax = 16000;
    o->settle_ms = 50;
    o->dwell_ms = 200;
    o->gap_ms = 20;
    o->ramp_ms = 5;
    o->noise_s = 2;
    for (int i = 1; i < argc; ++i) {
        const char* a = argv[i];
        bool has = i + 1 < argc;
        auto num = [&]() { return std::atof(argv[++i]); };
        if (!std::strcmp(a, "--help")) return false;
        else if (!std::strcmp(a, "--render-shared")) o->render_share = SHARE_SHARED;
        else if (!std::strcmp(a, "--capture-shared")) o->capture_share = SHARE_SHARED;
        else if (!std::strcmp(a, "--event")) o->wait = WAIT_EVENT;
        else if (!std::strcmp(a, "--recorded-ref")) o->recorded_ref = true;
        else if (!has) return false;
        else if (!std::strcmp(a, "--render-device")) o->render_device = static_cast<int>(num());
        else if (!std::strcmp(a, "--capture-device")) o->capture_device = static_cast<int>(num());
        else if (!std::strcmp(a, "--period-ms")) o->period_ms = num();
        else if (!std::strcmp(a, "--queue-ms")) o->queue_ms = num();
        else if (!std::strcmp(a, "--poll-ms")) o->poll_ms = static_cast<uint32_t>(num());
        else if (!std::strcmp(a, "--level")) o->level_dbfs = num();
        else if (!std::strcmp(a, "--limit")) o->limit_dbfs = num();
        else if (!std::strcmp(a, "--steps")) o->steps = static_cast<uint32_t>(num());
        else if (!std::strcmp(a, "--fmin")) o->fmin = num();
        else if (!std::strcmp(a, "--fmax")) o->fmax = num();
        else if (!std::strcmp(a, "--settle-ms")) o->settle_ms = num();
        else if (!std::strcmp(a, "--dwell-ms")) o->dwell_ms = num();
        else if (!std::strcmp(a, "--gap-ms")) o->gap_ms = num();
        else if (!std::strcmp(a, "--ramp-ms")) o->ramp_ms = num();
        else if (!std::strcmp(a, "--noise-s")) o->noise_s = num();
        else if (!std::strcmp(a, "--input")) o->input_channel = static_cast<uint32_t>(num());
        else if (!std::strcmp(a, "--render-stall-at")) o->stall_at_s = num();
        else if (!std::strcmp(a, "--render-stall-ms")) o->stall_ms = num();
        else if (!std::strcmp(a, "--out")) o->out_dir = argv[++i];
        else return false;
    }
    return o->steps >= 1 && o->steps <= kMaxSteps && o->fmin > 0 && o->fmax > o->fmin && o->noise_s > 0.1;
}

static bool open_stream(WasapiStream* ws, bool render, int index, ShareMode share, const Options& o, char* err,
                        size_t errlen) {
    std::vector<DeviceInfo> devs(32);
    const wchar_t* id = nullptr;
    if (index >= 0) {
        int n = wasapi_list(!render, devs.data(), static_cast<int>(devs.size()), err, errlen);
        if (index >= n) {
            std::snprintf(err, errlen, "no %s endpoint %d (found %d)", render ? "render" : "capture", index, n);
            return false;
        }
        id = devs[index].id;
    }
    StreamConfig sc = {};
    sc.device_id = id;
    sc.share = share;
    sc.wait = o.wait;
    sc.poll_ms = o.poll_ms;
    sc.render = render;
    sc.period_100ns = static_cast<uint64_t>(o.period_ms * 1e4);
    return wasapi_open(ws, &sc, err, errlen) == 0;
}

static void print_stream(const char* what, const WasapiStream& ws) {
    std::printf("%s: %s\n  %s mode, %s, %s, %u Hz, %u channels; buffer %u frames = %.3f ms, period %.3f ms\n", what,
                ws.name, ws.share == SHARE_EXCLUSIVE ? "exclusive" : "shared",
                ws.wait == WAIT_EVENT ? "event-driven" : "timer-driven", format_name(ws.format), ws.rate, ws.channels,
                ws.buffer_frames, ws.buffer_100ns / 1e4, ws.period_100ns / 1e4);
}

static void set_status(StreamStatus* st, const WasapiStream& ws) {
    std::snprintf(st->device_name, sizeof(st->device_name), "%s", ws.name);
    WideCharToMultiByte(CP_UTF8, 0, ws.id, -1, st->device_id, sizeof(st->device_id), nullptr, nullptr);
    st->share_mode = ws.share;
    st->wait_mode = ws.wait;
    st->buffer_frames = ws.buffer_frames;
    st->period_100ns = ws.period_100ns;
}

// All frames of a ring from index 0 (the run must fit in the ring), as one channel.
static std::vector<float> ring_channel(StreamViews* v, uint32_t channel, uint64_t* frames) {
    uint64_t w = v->ring.counts->write_count.load(std::memory_order_acquire);
    std::vector<sample_t> all(static_cast<size_t>(w) * v->ring.channels);
    LossyCopy c = ring_copy_lossy(&v->ring, 0, w, v->hdr->largest_write_frames, all.data());
    std::vector<float> ch(static_cast<size_t>(c.frames));
    for (uint64_t i = 0; i < c.frames; ++i) ch[i] = all[i * v->ring.channels + channel];
    *frames = c.first_index == 0 ? c.frames : 0;  // 0 if the start was already overwritten
    return ch;
}

// The coarse offset from time stamps: a render record says which output index plays at its time (its play position;
// the output ring's index follows the device's time line), a capture record which input index was recorded at its.
static bool coarse_offset(StreamViews* rv, StreamViews* cv, uint32_t rate, double* delta) {
    std::vector<BlockRecord> r(rv->blocks.capacity), c(cv->blocks.capacity);
    bool complete = false;
    uint64_t nr = blocks_copy_since(&rv->blocks, 0, r.data(), r.size(), &complete);
    uint64_t nc = blocks_copy_since(&cv->blocks, 0, c.data(), c.size(), &complete);
    const BlockRecord* rr = nullptr;
    const BlockRecord* cr = nullptr;
    for (uint64_t j = nr / 2; j < nr && !rr; ++j)
        if (r[j].qpc_100ns != 0 && r[j].frames > 0 && !(r[j].flags & BLK_GAP)) rr = &r[j];
    for (uint64_t j = nc / 2; j < nc && !cr; ++j)
        if (c[j].qpc_100ns != 0 && c[j].frames > 0) cr = &c[j];
    if (!rr || !cr) return false;
    double t = (static_cast<double>(rr->qpc_100ns) - static_cast<double>(cr->qpc_100ns)) * 1e-7;
    *delta = static_cast<double>(cr->first_index) + t * rate - static_cast<double>(rr->device_position);
    return true;
}

// Statistics of the block records: the output queue at each write (output index minus play position) and the size of
// the input packets (the device period actually used).
struct Stats {
    double min, median, max;
    uint64_t n;
};

static Stats stats_of(std::vector<double> v) {
    Stats st = {0, 0, 0, v.size()};
    if (v.empty()) return st;
    std::sort(v.begin(), v.end());
    st.min = v.front();
    st.max = v.back();
    st.median = v[v.size() / 2];
    return st;
}

static std::vector<BlockRecord> all_blocks(StreamViews* v) {
    std::vector<BlockRecord> r(v->blocks.capacity);
    bool complete = false;
    uint64_t n = blocks_copy_since(&v->blocks, 0, r.data(), r.size(), &complete);
    r.resize(static_cast<size_t>(n));
    return r;
}

static void write_blocks(const std::string& path, const std::vector<BlockRecord>& r) {
    FILE* f = std::fopen(path.c_str(), "w");
    if (!f) return;
    std::fprintf(f, "first_index,device_position,qpc_100ns,frames,flags\n");
    for (const BlockRecord& b : r)
        std::fprintf(f, "%llu,%llu,%llu,%u,%u\n", static_cast<unsigned long long>(b.first_index),
                     static_cast<unsigned long long>(b.device_position), static_cast<unsigned long long>(b.qpc_100ns),
                     b.frames, b.flags);
    std::fclose(f);
}

struct Burst {
    uint64_t start, frames;
};

static DelayEstimate fine_offset(const std::vector<float>& out, const std::vector<float>& in, const Burst& b,
                                 double coarse, int64_t window, std::vector<double>* curve, int64_t* curve_from) {
    // Output frames of the burst's middle against input frames around where the coarse offset puts them.
    uint64_t a = b.start + b.frames / 4, len = b.frames / 2;
    int64_t from = static_cast<int64_t>(a) + static_cast<int64_t>(std::llround(coarse)) - window;
    DelayEstimate bad = {false, 0, 0, 0};
    if (from < 0 || a + len > out.size() || static_cast<uint64_t>(from) + len + 2 * window > in.size()) return bad;
    curve->assign(static_cast<size_t>(2 * window + 1), 0.0);
    DelayEstimate d =
        estimate_delay_curve(out.data() + a, len, in.data() + from, len + 2 * window, 0, 2 * window, curve->data());
    *curve_from = from - static_cast<int64_t>(a);  // the offset of curve[0]
    d.lag += static_cast<double>(from) - static_cast<double>(a);
    return d;
}

int main(int argc, char** argv) {
    Options o;
    if (!parse(argc, argv, &o)) {
        usage();
        return 2;
    }
    SetConsoleOutputCP(CP_UTF8);
    SetConsoleCtrlHandler(on_ctrl, TRUE);
    CoInitializeEx(nullptr, COINIT_MULTITHREADED);
    char err[256];
    WasapiStream rs = {}, cs = {};
    if (!open_stream(&rs, true, o.render_device, o.render_share, o, err, sizeof(err))) {
        std::printf("render stream: %s\n", err);
        return 1;
    }
    if (!open_stream(&cs, false, o.capture_device, o.capture_share, o, err, sizeof(err))) {
        std::printf("capture stream: %s\n", err);
        wasapi_close(&rs);
        return 1;
    }
    print_stream("output", rs);
    print_stream("input", cs);
    if (rs.rate != cs.rate) {
        std::printf("the output runs at %u Hz and the input at %u Hz; the probe needs one rate\n", rs.rate, cs.rate);
        return 1;
    }
    const uint32_t fs = rs.rate;
    if (o.input_channel >= cs.channels || (o.recorded_ref && cs.channels < 2)) {
        std::printf("the input has %u channels\n", cs.channels);
        return 1;
    }

    // ---- the programme, in output frames -------------------------------------------------------------------------
    const double amp = std::pow(10.0, o.level_dbfs / 20.0);
    const uint32_t ramp = static_cast<uint32_t>(o.ramp_ms * 1e-3 * fs);
    const uint32_t all_channels = (rs.channels >= 32) ? 0xFFFFFFFFu : ((1u << rs.channels) - 1u);
    Generator gen;
    gen_init(&gen, rs.channels, fs);
    const uint64_t lead = fs / 5, pause = static_cast<uint64_t>(0.3 * fs), noise = static_cast<uint64_t>(o.noise_s * fs);
    Burst first = {lead, noise};
    gen_add_noise(&gen, all_channels, amp / std::sqrt(3.0) * 1.0, 1234, false, first.start, first.start + noise, ramp);
    std::vector<double> freqs(o.steps);
    for (uint32_t k = 0; k < o.steps; ++k)
        freqs[k] = o.steps == 1 ? o.fmin : o.fmin * std::pow(o.fmax / o.fmin, static_cast<double>(k) / (o.steps - 1));
    const uint64_t sweep_start = first.start + noise + ramp + pause;
    int sweep = gen_add_stepped_sine(&gen, all_channels, freqs.data(), o.steps, amp,
                                     static_cast<uint64_t>(o.settle_ms * 1e-3 * fs),
                                     static_cast<uint64_t>(o.dwell_ms * 1e-3 * fs), ramp,
                                     static_cast<uint64_t>(o.gap_ms * 1e-3 * fs), sweep_start);
    if (sweep < 0) {
        std::printf("the stepped sine's settling must be at least its ramp\n");
        return 1;
    }
    double f0;
    uint64_t s0, st0, ws0, wl0;
    gen_step_info(&gen, sweep, o.steps - 1, &f0, &s0, &st0, &ws0, &wl0);
    const uint64_t sweep_end = st0 + (ws0 - st0) + wl0 + ramp + static_cast<uint64_t>(o.gap_ms * 1e-3 * fs);
    Burst last = {sweep_end + pause, noise};
    gen_add_noise(&gen, all_channels, amp / std::sqrt(3.0), 4321, false, last.start, last.start + noise, ramp);
    const uint64_t end = gen_end_index(&gen);
    const double run_s = static_cast<double>(end) / fs + o.queue_ms * 1e-3 + 0.7 + o.stall_ms * 1e-3;
    std::printf("programme: noise %.1f s, %u steps from %.0f to %.0f Hz at %.1f dBFS, noise %.1f s; %.1f s in all\n",
                o.noise_s, o.steps, o.fmin, o.fmax, o.level_dbfs, o.noise_s, run_s);

    // ---- the engine: control mapping, a render slot and a capture slot -------------------------------------------
    EngineHost host;
    if (!host_create_control(&host, 4096, 100, err, sizeof(err))) {
        std::printf("control mapping: %s\n", err);
        return 1;
    }
    StreamSizing rsz = {};
    rsz.sample_rate = fs;
    rsz.channels = rs.channels;
    rsz.device_format = rs.format;
    rsz.largest_write_frames = rs.buffer_frames;
    rsz.min_packet_frames = fs / 1000;
    rsz.ring_seconds = run_s + 2;
    rsz.level_limit_dbfs = o.limit_dbfs;
    int rslot = host_open_render(&host, &rsz, &gen, err, sizeof(err));
    StreamSizing csz = rsz;
    csz.channels = cs.channels;
    csz.device_format = cs.format;
    csz.largest_write_frames = cs.buffer_frames;
    csz.gap_max_seconds = 2.0;
    csz.position_tolerance_seconds = 1e-3;
    csz.drop_repeats = true;
    csz.time_tolerance_seconds = 5e-3;
    int cslot = host_open_capture(&host, &csz, err, sizeof(err));
    if (rslot < 0 || cslot < 0) {
        std::printf("stream slots: %s\n", err);
        return 1;
    }
    set_status(host_status(&host, rslot), rs);
    set_status(host_status(&host, cslot), cs);
    StreamSlot* rsl = &host.slots[rslot];
    StreamSlot* csl = &host.slots[cslot];

    // ---- run: capture first, then render ---------------------------------------------------------------------------
    long chr = 0, rhr = 0;
    std::atomic<int> cend{-1}, rend{-1};
    std::thread capture([&] {
        CoInitializeEx(nullptr, COINIT_MULTITHREADED);
        if (wasapi_start(&cs) != 0) cend.store(LOOP_ERROR);
        else {
            cend.store(wasapi_capture_loop(&cs, &csl->ingest, &g_stop, &chr));
            wasapi_stop(&cs);
        }
        CoUninitialize();
    });
    std::this_thread::sleep_for(std::chrono::milliseconds(100));
    RenderLoopConfig rcfg = {};
    rcfg.queue_frames = static_cast<uint64_t>(o.queue_ms * 1e-3 * fs);
    rcfg.tolerance_frames = fs / 1000;
    rcfg.stall_after_ms = static_cast<uint32_t>(o.stall_at_s * 1000);
    rcfg.stall_ms = static_cast<uint32_t>(o.stall_ms);
    std::thread render([&] {
        CoInitializeEx(nullptr, COINIT_MULTITHREADED);
        rend.store(wasapi_render_loop(&rs, &rsl->output, &g_stop, &rhr, &rcfg));
        wasapi_stop(&rs);
        CoUninitialize();
    });
    const auto t0 = std::chrono::steady_clock::now();
    uint64_t next_event = 0;
    while (true) {
        std::this_thread::sleep_for(std::chrono::milliseconds(100));
        host_publish_state(&host);
        for (uint64_t c = event_count(&host.control.events); next_event < c; ++next_event) {
            EventData e;
            if (event_read(&host.control.events, next_event, &e))
                std::printf("  event, stream %u: %s at index %llu (%llu, %llu)%s%s\n", e.stream, event_name(e.code),
                            static_cast<unsigned long long>(e.index), static_cast<unsigned long long>(e.arg0),
                            static_cast<unsigned long long>(e.arg1), e.text[0] ? " " : "", e.text);
        }
        double t = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        if (t > run_s || g_stop.load() || cend.load() >= 0 || rend.load() >= 0) break;
    }
    g_stop.store(1);
    render.join();
    capture.join();
    host_publish_state(&host);
    if (rend.load() != LOOP_STOPPED || cend.load() != LOOP_STOPPED)
        std::printf("a stream ended early: render %d (0x%08lx), capture %d (0x%08lx)\n", rend.load(),
                    static_cast<unsigned long>(rhr), cend.load(), static_cast<unsigned long>(chr));

    // ---- analysis ------------------------------------------------------------------------------------------------
    const StreamStatus* rst = host_status(&host, rslot);
    const StreamStatus* cst = host_status(&host, cslot);
    std::printf("output: %llu frames, %llu underruns (%llu frames skipped), %llu samples held at the limit\n",
                static_cast<unsigned long long>(rst->write_count), static_cast<unsigned long long>(rst->gap_events),
                static_cast<unsigned long long>(rst->gap_frames), static_cast<unsigned long long>(rst->clipped_samples));
    std::printf("input: %llu frames, %llu gaps, %llu repeats dropped, %llu positions corrected, %llu packets dropped "
                "by the time rule, %u sessions\n",
                static_cast<unsigned long long>(cst->write_count), static_cast<unsigned long long>(cst->gap_events),
                static_cast<unsigned long long>(cst->repeated_packets),
                static_cast<unsigned long long>(cst->position_corrections),
                static_cast<unsigned long long>(cst->time_mismatches), cst->session);
    uint64_t n_out = 0, n_in = 0, n_ref = 0;
    std::vector<float> out = ring_channel(&rsl->views, 0, &n_out);
    std::vector<float> in = ring_channel(&csl->views, o.input_channel, &n_in);
    std::vector<float> ref_in;
    if (o.recorded_ref) ref_in = ring_channel(&csl->views, 1, &n_ref);
    double coarse = 0;
    if (n_out == 0 || n_in == 0 || !coarse_offset(&rsl->views, &csl->views, fs, &coarse)) {
        std::printf("the rings do not hold the run, or no time stamps: no analysis\n");
        host_close(&host);
        return 1;
    }
    // Search +-0.25 s around the time stamps' estimate; if the peak lies at the edge of that window, search +-1 s.
    int64_t window = fs / 4;
    std::vector<double> curve_a, curve_b;
    int64_t from_a = 0, from_b = 0;
    DelayEstimate da = fine_offset(out, in, first, coarse, window, &curve_a, &from_a);
    if (!da.ok || std::fabs(da.lag - coarse) > 0.95 * window) {
        window = fs;
        da = fine_offset(out, in, first, coarse, window, &curve_a, &from_a);
        std::printf("the offset lies far from the time stamps' estimate: searched +-1 s\n");
    }
    DelayEstimate db = fine_offset(out, in, last, coarse, window, &curve_b, &from_b);
    if (!da.ok || !db.ok || da.quality < 0.01 || db.quality < 0.01)
        std::printf("WARNING: no clear correlation peak (quality %.3f and %.3f): the offset and the response are "
                    "not reliable\n", da.quality, db.quality);
    const double span_s = static_cast<double>(last.start - first.start) / fs;
    // The change of the offset from the shapes of the two correlation curves: each curve is taken +-200 frames around
    // its own highest peak, and the shift that lines the second up with the first corrects the difference of the
    // peaks. Through a room, several peaks of nearly equal height lie a few frames apart, so the highest peak alone
    // can jump between them; the whole shape does not.
    double shape_change = 0.0, shape_quality = 0.0;
    if (da.ok && db.ok) {
        const int64_t centre = static_cast<int64_t>(std::llround(da.lag)), half = 200;
        const int64_t centre_b = static_cast<int64_t>(std::llround(db.lag));
        std::vector<float> ca(2 * half + 1), cb(2 * half + 1);
        for (int64_t d = -half; d <= half; ++d) {
            int64_t ia = centre + d - from_a, ib = centre_b + d - from_b;
            ca[d + half] = (ia >= 0 && ia < static_cast<int64_t>(curve_a.size())) ? static_cast<float>(curve_a[ia]) : 0.f;
            cb[d + half] = (ib >= 0 && ib < static_cast<int64_t>(curve_b.size())) ? static_cast<float>(curve_b[ib]) : 0.f;
        }
        DelayEstimate dc = estimate_delay(ca.data(), ca.size(), cb.data(), cb.size(), -50, 50);
        shape_change = static_cast<double>(centre_b - centre) + dc.lag;
        shape_quality = dc.quality;
    }
    const double drift_ppm = shape_change / (span_s * fs) * 1e6;
    std::printf("offset Delta: coarse %.1f frames from the time stamps; highest peak %.3f at the first burst (quality "
                "%.3f), %.3f at the last (quality %.3f)\n",
                coarse, da.lag, da.quality, db.lag, db.quality);
    std::printf("change of the offset from the curves' shapes: %.3f frames over %.1f s (%.2f ppm, shape match %.3f)\n",
                shape_change, span_s, drift_ppm, shape_quality);
    // Good runs give shape matches of 0.67 to 0.98; runs whose input lost frames without a record gave 0.46 and less.
    if (shape_quality < 0.5)
        std::printf("WARNING: the two correlation curves differ in shape (match %.3f): the change of the offset is not "
                    "reliable, and the input may have lost frames\n", shape_quality);

    std::vector<BlockRecord> rblocks = all_blocks(&rsl->views), cblocks = all_blocks(&csl->views);
    std::vector<double> queue, packets;
    for (const BlockRecord& b : rblocks)
        if (b.qpc_100ns != 0 && b.frames > 0 && !(b.flags & BLK_GAP) && b.first_index >= b.device_position)
            queue.push_back(static_cast<double>(b.first_index - b.device_position));
    for (const BlockRecord& b : cblocks)
        if (b.frames > 0 && !(b.flags & BLK_GAP)) packets.push_back(static_cast<double>(b.frames));
    const Stats qs = stats_of(queue), ps = stats_of(packets);
    const double hidden_ms = (da.lag - coarse) / fs * 1e3;
    std::printf("output queue at each write: %.0f / %.0f / %.0f frames (min / median / max) = %.1f / %.1f / %.1f ms\n",
                qs.min, qs.median, qs.max, qs.min / fs * 1e3, qs.median / fs * 1e3, qs.max / fs * 1e3);
    std::printf("input packets: %.0f / %.0f / %.0f frames (min / median / max)\n", ps.min, ps.median, ps.max);
    std::printf("latency outside the time stamps (measured offset minus coarse offset): %.2f ms\n", hidden_ms);
    std::vector<double> gain(o.steps), phase(o.steps), gain_rec(o.steps), phase_rec(o.steps);
    for (uint32_t k = 0; k < o.steps; ++k) {
        double f;
        uint64_t step, st, ws, wl;
        gen_step_info(&gen, sweep, k, &f, &step, &st, &ws, &wl);
        // The offset at this step, interpolated between the two bursts (constant if the clocks are one).
        double frac = static_cast<double>(st - first.start) / static_cast<double>(last.start - first.start);
        double dk = da.lag + frac * shape_change;
        int64_t di = static_cast<int64_t>(std::llround(dk));
        DemodRef ref = {st + di, 0, step, -2.0 * kPi * f * (dk - di) / fs};
        Demod d;
        demod_reset(&d);
        demod_add(&d, in.data(), 1, 0, in.size(), &ref, ws + di, wl);
        double a, ph;
        demod_result(&d, &a, &ph);
        gain[k] = a / amp;
        phase[k] = ph;
        if (o.recorded_ref) {
            Demod r;
            demod_reset(&r);
            demod_add(&r, ref_in.data(), 1, 0, ref_in.size(), &ref, ws + di, wl);
            double ar, pr;
            demod_result(&r, &ar, &pr);
            gain_rec[k] = ar > 0 ? a / ar : 0;
            phase_rec[k] = std::remainder(ph - pr, 2 * kPi);
        }
        std::printf("  %8.1f Hz  %7.2f dB  %7.1f deg%s", f, 20 * std::log10(gain[k] > 0 ? gain[k] : 1e-12),
                    phase[k] * 180 / kPi, o.recorded_ref ? "" : "\n");
        if (o.recorded_ref)
            std::printf("   recorded: %7.2f dB  %7.1f deg\n", 20 * std::log10(gain_rec[k] > 0 ? gain_rec[k] : 1e-12),
                        phase_rec[k] * 180 / kPi);
    }

    if (o.out_dir) {
        std::string dir = o.out_dir;
        FILE* f = std::fopen((dir + "/response.csv").c_str(), "w");
        if (f) {
            std::fprintf(f, "frequency_hz,gain,gain_db,phase_deg,gain_recorded,phase_recorded_deg\n");
            for (uint32_t k = 0; k < o.steps; ++k)
                std::fprintf(f, "%.6f,%.9e,%.6f,%.6f,%.9e,%.6f\n", freqs[k], gain[k],
                             20 * std::log10(gain[k] > 0 ? gain[k] : 1e-12), phase[k] * 180 / kPi, gain_rec[k],
                             phase_rec[k] * 180 / kPi);
            std::fclose(f);
        }
        f = std::fopen((dir + "/summary.json").c_str(), "w");
        if (f) {
            std::fprintf(f,
                         "{\n  \"output\": \"%s\",\n  \"input\": \"%s\",\n  \"output_mode\": \"%s, %s\",\n"
                         "  \"input_mode\": \"%s, %s\",\n  \"output_format\": \"%s\",\n  \"input_format\": \"%s\",\n"
                         "  \"sample_rate\": %u,\n  \"output_buffer_frames\": %u,\n  \"input_buffer_frames\": %u,\n"
                         "  \"output_period_ms\": %.4f,\n  \"input_period_ms\": %.4f,\n  \"queue_ms\": %.1f,\n"
                         "  \"poll_ms\": %u,\n  \"level_dbfs\": %.2f,\n  \"limit_dbfs\": %.2f,\n",
                         rs.name, cs.name, rs.share ? "shared" : "exclusive", rs.wait ? "timer" : "event",
                         cs.share ? "shared" : "exclusive", cs.wait ? "timer" : "event", format_name(rs.format),
                         format_name(cs.format), fs, rs.buffer_frames, cs.buffer_frames, rs.period_100ns / 1e4,
                         cs.period_100ns / 1e4, o.queue_ms, o.poll_ms, o.level_dbfs, o.limit_dbfs);
            std::fprintf(f,
                         "  \"delta_coarse\": %.3f,\n  \"delta_first\": %.4f,\n  \"delta_first_quality\": %.4f,\n"
                         "  \"delta_last\": %.4f,\n  \"delta_last_quality\": %.4f,\n  \"burst_span_s\": %.4f,\n"
                         "  \"shape_change_frames\": %.4f,\n  \"shape_match\": %.4f,\n"
                         "  \"drift_ppm\": %.4f,\n  \"render_stall_at_s\": %.3f,\n  \"render_stall_ms\": %.1f,\n"
                         "  \"output_frames\": %llu,\n  \"output_underruns\": %llu,\n  \"output_skipped_frames\": %llu,\n"
                         "  \"output_clipped_samples\": %llu,\n  \"output_rate_hz\": %.3f,\n  \"input_frames\": %llu,\n"
                         "  \"input_gaps\": %llu,\n  \"input_repeats_dropped\": %llu,\n"
                         "  \"input_positions_corrected\": %llu,\n  \"input_time_mismatches\": %llu,\n"
                         "  \"input_sessions\": %u,\n  \"input_rate_hz\": %.3f,\n"
                         "  \"steps\": %u,\n  \"recorded_reference\": %s,\n"
                         "  \"queue_frames_min\": %.0f,\n  \"queue_frames_median\": %.0f,\n  \"queue_frames_max\": %.0f,\n"
                         "  \"input_packet_frames_median\": %.0f,\n  \"latency_outside_timestamps_ms\": %.3f\n}\n",
                         coarse, da.lag, da.quality, db.lag, db.quality, span_s, shape_change, shape_quality, drift_ppm,
                         o.stall_at_s, o.stall_ms,
                         static_cast<unsigned long long>(rst->write_count),
                         static_cast<unsigned long long>(rst->gap_events),
                         static_cast<unsigned long long>(rst->gap_frames),
                         static_cast<unsigned long long>(rst->clipped_samples), rst->measured_rate_hz,
                         static_cast<unsigned long long>(cst->write_count),
                         static_cast<unsigned long long>(cst->gap_events),
                         static_cast<unsigned long long>(cst->repeated_packets),
                         static_cast<unsigned long long>(cst->position_corrections),
                         static_cast<unsigned long long>(cst->time_mismatches), cst->session,
                         cst->measured_rate_hz, o.steps, o.recorded_ref ? "true" : "false", qs.min, qs.median,
                         qs.max, ps.median, hidden_ms);
            std::fclose(f);
        }
        write_blocks(dir + "/blocks_output.csv", rblocks);
        f = std::fopen((dir + "/correlation.csv").c_str(), "w");  // +-500 frames around the first peak
        if (f && !curve_a.empty() && !curve_b.empty()) {
            std::fprintf(f, "offset_frames,first_burst,last_burst\n");
            int64_t centre = static_cast<int64_t>(std::llround(da.lag));
            for (int64_t d = centre - 500; d <= centre + 500; ++d) {
                int64_t ia = d - from_a, ib = d - from_b;
                double va = (ia >= 0 && ia < static_cast<int64_t>(curve_a.size())) ? curve_a[ia] : 0.0;
                double vb = (ib >= 0 && ib < static_cast<int64_t>(curve_b.size())) ? curve_b[ib] : 0.0;
                std::fprintf(f, "%lld,%.6e,%.6e\n", static_cast<long long>(d), va, vb);
            }
        }
        if (f) std::fclose(f);
        write_blocks(dir + "/blocks_input.csv", cblocks);
        std::printf("wrote %s/response.csv, summary.json and the block logs\n", o.out_dir);
    }
    host_close(&host);
    gen_free(&gen);
    wasapi_close(&rs);
    wasapi_close(&cs);
    CoUninitialize();
    return 0;
}
