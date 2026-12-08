// Acquire-and-FFT console demo, built only from the engine's own modules: the engine host creates the control and
// stream mappings, a capture thread feeds packets from WASAPI (exclusive or shared mode, event- or timer-driven) or
// from the synthetic test source into the packet ingest, and the main thread reads the stream mapping like any other
// client (stream_reader.h), averages spectra (spectrum.h) and prints peak, level, noise floor and capture counters
// once per second. With --out it writes the averaged spectrum, a summary with every event, and optionally the frames
// it analysed, so that a NumPy reference can check the spectrum.
//
// Usage: fft_demo --help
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

#include "engine_host.h"
#include "spectrum.h"
#include "stream_reader.h"
#include "test_source.h"
#include "wasapi_devices.h"
#include "wasapi_stream.h"

static std::atomic<int> g_stop{0};

static BOOL WINAPI on_ctrl(DWORD) {
    g_stop.store(1);
    return TRUE;
}

struct Options {
    int device;  // index among the active capture endpoints; -1 = default
    ShareMode share;
    WaitMode wait;
    uint32_t rate, channels;
    SampleFormat format;
    double buffer_ms;
    uint32_t poll_ms;
    uint32_t nfft;
    double overlap;
    WindowKind window;
    int cross_a, cross_b;  // -1: no cross-spectrum
    ProcessingMode processing;
    double seconds;
    double ring_seconds;
    double position_tolerance_ms;
    bool keep_repeats;
    const char* out_dir;
    bool raw;
    bool blocks;
    bool test;
    TestSourceConfig tcfg;
};

static void usage() {
    std::printf(
        "usage: fft_demo [options]\n"
        "  --device N         capture endpoint index from device_lister (default: the default endpoint)\n"
        "  --exclusive        exclusive mode (default)\n"
        "  --shared           shared mode (the Windows mix format)\n"
        "  --event | --timer  event-driven (default) or timer-driven waiting\n"
        "  --rate R --channels C --format int16|int24|int24in32|int32|float32\n"
        "  --buffer-ms B      buffer duration (event-driven exclusive: the period)\n"
        "  --poll-ms P        poll interval in timer-driven mode (default 2)\n"
        "  --nfft N           FFT length (default 16384)\n"
        "  --overlap X        segment overlap, 0 to 0.9 (default 0.5)\n"
        "  --window hann|flattop|blackman-harris|blackman-harris-7|rect (default hann)\n"
        "  --cross A,B        also average the cross-spectrum conj(X_A) X_B of input channels A and B\n"
        "  --processing raw|default  shared mode: bypass Windows' signal processing (raw, the default) or keep it\n"
        "  --seconds S        run time (default 10; Ctrl+C stops earlier)\n"
        "  --ring-seconds T   ring length (default 10)\n"
        "  --position-tolerance-ms X  device positions off by no more than X ms count as jitter (default 1;\n"
        "                     0 = positions must be exact)\n"
        "  --keep-repeats     keep packets that repeat the previous one (dropped by default)\n"
        "  --out DIR          write spectrum.csv and summary.json into DIR (it must exist)\n"
        "  --raw              with --out, also write the analysed frames to frames.f32\n"
        "  --blocks           with --out, also write the block records to blocks.csv\n"
        "  --test F:A[,F:A]  synthetic source with tones (Hz:amplitude) instead of a device;\n"
        "                     --test-rate, --test-channels, --test-noise RMS, --test-faults\n");
}

static SampleFormat parse_format(const char* s) {
    if (!std::strcmp(s, "int16")) return FMT_I16;
    if (!std::strcmp(s, "int24")) return FMT_I24;
    if (!std::strcmp(s, "int24in32")) return FMT_I24_IN_32;
    if (!std::strcmp(s, "int32")) return FMT_I32;
    if (!std::strcmp(s, "float32")) return FMT_F32;
    return FMT_UNKNOWN;
}

static bool parse(int argc, char** argv, Options* o) {
    std::memset(o, 0, sizeof(*o));
    o->device = -1;
    o->share = SHARE_EXCLUSIVE;
    o->wait = WAIT_EVENT;
    o->poll_ms = 2;
    o->nfft = 16384;
    o->overlap = 0.5;
    o->window = WIN_HANN;
    o->cross_a = -1;
    o->processing = PROC_RAW;
    o->cross_b = -1;
    o->seconds = 10;
    o->ring_seconds = 10;
    o->position_tolerance_ms = 1.0;
    o->tcfg.sample_rate = 48000;
    o->tcfg.channels = 2;
    o->tcfg.packet_frames = 480;
    o->tcfg.packet_jitter = 0;
    o->tcfg.real_time = true;
    o->tcfg.seed = 1;
    for (int i = 1; i < argc; ++i) {
        const char* a = argv[i];
        const char* v = (i + 1 < argc) ? argv[i + 1] : nullptr;
        if (!std::strcmp(a, "--help")) return false;
        else if (!std::strcmp(a, "--exclusive")) o->share = SHARE_EXCLUSIVE;
        else if (!std::strcmp(a, "--shared")) o->share = SHARE_SHARED;
        else if (!std::strcmp(a, "--event")) o->wait = WAIT_EVENT;
        else if (!std::strcmp(a, "--timer")) o->wait = WAIT_TIMER;
        else if (!std::strcmp(a, "--raw")) o->raw = true;
        else if (!std::strcmp(a, "--blocks")) o->blocks = true;
        else if (!std::strcmp(a, "--keep-repeats")) o->keep_repeats = true;
        else if (!std::strcmp(a, "--test-faults")) {
            o->tcfg.faults[0] = {48000 * 3, FAULT_GAP, 2400};
            o->tcfg.faults[1] = {48000 * 5, FAULT_DISCONTINUITY, 0};
            o->tcfg.faults[2] = {48000 * 7, FAULT_POSITION_BACK, 480};
            o->tcfg.n_faults = 3;
        } else if (v == nullptr) return false;
        else if (!std::strcmp(a, "--device")) o->device = std::atoi(argv[++i]);
        else if (!std::strcmp(a, "--rate")) o->rate = static_cast<uint32_t>(std::atoi(argv[++i]));
        else if (!std::strcmp(a, "--channels")) o->channels = static_cast<uint32_t>(std::atoi(argv[++i]));
        else if (!std::strcmp(a, "--format")) {
            o->format = parse_format(argv[++i]);
            if (o->format == FMT_UNKNOWN) return false;
        } else if (!std::strcmp(a, "--buffer-ms")) o->buffer_ms = std::atof(argv[++i]);
        else if (!std::strcmp(a, "--poll-ms")) o->poll_ms = static_cast<uint32_t>(std::atoi(argv[++i]));
        else if (!std::strcmp(a, "--nfft")) o->nfft = static_cast<uint32_t>(std::atoi(argv[++i]));
        else if (!std::strcmp(a, "--overlap")) o->overlap = std::atof(argv[++i]);
        else if (!std::strcmp(a, "--processing")) {
            const char* m = argv[++i];
            if (!std::strcmp(m, "raw")) o->processing = PROC_RAW;
            else if (!std::strcmp(m, "default")) o->processing = PROC_DEFAULT;
            else return false;
        }
        else if (!std::strcmp(a, "--cross")) {
            if (std::sscanf(argv[++i], "%d,%d", &o->cross_a, &o->cross_b) != 2) return false;
        }
        else if (!std::strcmp(a, "--window")) {
            const char* w = argv[++i];
            if (!std::strcmp(w, "hann")) o->window = WIN_HANN;
            else if (!std::strcmp(w, "flattop")) o->window = WIN_FLATTOP;
            else if (!std::strcmp(w, "blackman-harris")) o->window = WIN_BLACKMAN_HARRIS;
            else if (!std::strcmp(w, "blackman-harris-7")) o->window = WIN_BLACKMAN_HARRIS_7;
            else if (!std::strcmp(w, "rect")) o->window = WIN_RECT;
            else return false;
        } else if (!std::strcmp(a, "--seconds")) o->seconds = std::atof(argv[++i]);
        else if (!std::strcmp(a, "--ring-seconds")) o->ring_seconds = std::atof(argv[++i]);
        else if (!std::strcmp(a, "--position-tolerance-ms")) o->position_tolerance_ms = std::atof(argv[++i]);
        else if (!std::strcmp(a, "--out")) o->out_dir = argv[++i];
        else if (!std::strcmp(a, "--test-rate")) o->tcfg.sample_rate = static_cast<uint32_t>(std::atoi(argv[++i]));
        else if (!std::strcmp(a, "--test-channels")) o->tcfg.channels = static_cast<uint32_t>(std::atoi(argv[++i]));
        else if (!std::strcmp(a, "--test-noise")) o->tcfg.noise_rms = std::atof(argv[++i]);
        else if (!std::strcmp(a, "--test")) {
            o->test = true;
            std::string s = argv[++i];
            size_t pos = 0;
            while (pos < s.size() && o->tcfg.n_tones < 4) {
                size_t comma = s.find(',', pos);
                std::string item = s.substr(pos, comma == std::string::npos ? std::string::npos : comma - pos);
                size_t colon = item.find(':');
                if (colon == std::string::npos) return false;
                o->tcfg.tones[o->tcfg.n_tones++] = {std::atof(item.substr(0, colon).c_str()),
                                                    std::atof(item.substr(colon + 1).c_str())};
                if (comma == std::string::npos) break;
                pos = comma + 1;
            }
        } else return false;
    }
    return o->nfft >= 16 && o->overlap >= 0 && o->overlap <= 0.9;
}

// Tone power: density summed over +-half bins around a peak, times the bin width.
static double tone_power(const double* psd, uint32_t bins, double bin_hz, uint32_t peak, uint32_t half) {
    double p = 0;
    for (uint32_t k = peak > half ? peak - half : 0; k <= peak + half && k < bins; ++k) p += psd[k] * bin_hz;
    return p;
}

static double median_db(const double* psd, uint32_t from, uint32_t to) {
    std::vector<double> v(psd + from, psd + to);
    if (v.empty()) return -999;
    std::nth_element(v.begin(), v.begin() + v.size() / 2, v.end());
    double m = v[v.size() / 2];
    return m > 0 ? 10 * std::log10(m) : -999;
}

static void json_string(FILE* f, const char* s) {
    std::fputc('"', f);
    for (; *s; ++s) {
        if (*s == '"' || *s == '\\') std::fputc('\\', f);
        if (static_cast<unsigned char>(*s) >= 0x20) std::fputc(*s, f);
    }
    std::fputc('"', f);
}

struct Piece {
    uint64_t first_index;
    uint64_t frames;
};

int main(int argc, char** argv) {
    Options o;
    if (!parse(argc, argv, &o)) {
        usage();
        return 2;
    }
    SetConsoleOutputCP(CP_UTF8);
    SetConsoleCtrlHandler(on_ctrl, TRUE);
    if (FAILED(CoInitializeEx(nullptr, COINIT_MULTITHREADED))) {
        std::printf("COM initialisation failed\n");
        return 1;
    }
    char err[256];
    EngineHost host;
    if (!host_create_control(&host, 4096, 100, err, sizeof(err))) {
        std::printf("control mapping: %s\n", err);
        return 1;
    }
    std::printf("control mapping: %s\n", host.control_map.name);

    // ---- open the source -----------------------------------------------------------------------------------------
    WasapiStream ws;
    std::memset(&ws, 0, sizeof(ws));
    StreamSizing sz;
    std::memset(&sz, 0, sizeof(sz));
    sz.ring_seconds = o.ring_seconds;
    sz.gap_max_seconds = 2.0;
    sz.position_tolerance_seconds = o.position_tolerance_ms * 1e-3;
    sz.drop_repeats = !o.keep_repeats;
    sz.time_tolerance_seconds = 5e-3;
    std::vector<DeviceInfo> devs(32);
    if (o.test) {
        sz.sample_rate = o.tcfg.sample_rate;
        sz.channels = o.tcfg.channels;
        sz.device_format = FMT_F32;
        sz.largest_write_frames = test_source_largest_packet(&o.tcfg);
        sz.min_packet_frames = o.tcfg.packet_frames - o.tcfg.packet_jitter;
        std::printf("source: test source, %u Hz, %u channels, %u tones, noise rms %g\n", sz.sample_rate, sz.channels,
                    o.tcfg.n_tones, o.tcfg.noise_rms);
    } else {
        const wchar_t* id = nullptr;
        if (o.device >= 0) {
            int n = wasapi_list(true, devs.data(), static_cast<int>(devs.size()), err, sizeof(err));
            if (o.device >= n) {
                std::printf("no capture endpoint %d (found %d)\n", o.device, n);
                return 1;
            }
            id = devs[o.device].id;
        }
        StreamConfig sc = {id,          o.share, o.wait, o.rate, o.channels, o.format,
                           static_cast<uint64_t>(o.buffer_ms * 1e4), o.poll_ms};
        sc.processing = o.processing;
        if (wasapi_open(&ws, &sc, err, sizeof(err)) != 0) {
            std::printf("opening the stream: %s\n", err);
            host_close(&host);
            return 1;
        }
        sz.sample_rate = ws.rate;
        sz.channels = ws.channels;
        sz.device_format = ws.format;
        sz.largest_write_frames = ws.buffer_frames;
        sz.min_packet_frames = ws.rate / 1000;  // packets of 1 ms or longer
        std::printf("source: %s\n  %s mode, %s, %s, %u Hz, %u channels (%u valid bits)\n  buffer %u frames = %.3f ms, "
                    "period %.3f ms%s\n",
                    ws.name, ws.share == SHARE_EXCLUSIVE ? "exclusive" : "shared",
                    ws.wait == WAIT_EVENT ? "event-driven" : "timer-driven", format_name(ws.format), ws.rate,
                    ws.channels, ws.valid_bits, ws.buffer_frames, ws.buffer_100ns / 1e4, ws.period_100ns / 1e4,
                    ws.wait == WAIT_TIMER ? "" : "");
        if (ws.wait == WAIT_TIMER) std::printf("  poll every %u ms\n", ws.poll_ms);
        if (ws.share == SHARE_SHARED) {
            std::printf("  Windows processing: raw mode %s (endpoint %s it)", ws.raw_active ? "on" : "off",
                        ws.raw_supported ? "supports" : "does not state");
            if (!ws.effects_known) std::printf(", effects unknown\n");
            else {
                std::printf(", effects on:");
                if (!ws.effects_on) std::printf(" none");
                for (uint32_t k = 0; k < 32; ++k)
                    if (ws.effects_on & (1u << k))
                        std::printf(" %s%s", effect_bit_name(k), (ws.effects_fixed & (1u << k)) ? " (fixed)" : "");
                for (uint32_t k = 0; k < 32; ++k)
                    if (ws.effects_switched_off & (1u << k)) std::printf("; switched off: %s", effect_bit_name(k));
                std::printf("\n");
            }
        }
    }
    const int slot = host_open_capture(&host, &sz, err, sizeof(err));
    if (slot < 0) {
        std::printf("stream mapping: %s\n", err);
        if (!o.test) wasapi_close(&ws);
        host_close(&host);
        return 1;
    }
    StreamSlot* sl = &host.slots[slot];
    StreamStatus* st = host_status(&host, slot);
    if (o.test) {
        std::snprintf(st->device_name, sizeof(st->device_name), "test source");
    } else {
        std::snprintf(st->device_name, sizeof(st->device_name), "%s", ws.name);
        WideCharToMultiByte(CP_UTF8, 0, ws.id, -1, st->device_id, sizeof(st->device_id), nullptr, nullptr);
        st->share_mode = ws.share;
        st->wait_mode = ws.wait;
        st->buffer_frames = ws.buffer_frames;
        st->period_100ns = ws.period_100ns;
    }
    std::printf("stream mapping: %s (ring %llu frames = %.2f s, %llu block records)\n", sl->map.name,
                static_cast<unsigned long long>(sl->views.hdr->capacity_frames),
                double(sl->views.hdr->capacity_frames) / sz.sample_rate,
                static_cast<unsigned long long>(sl->views.hdr->block_capacity));
    event_write(&host.control.events, static_cast<uint32_t>(slot), EV_STREAM_OPEN, 0, 0, 0, sz.sample_rate, sz.channels, nullptr);

    // ---- reader and spectrum -------------------------------------------------------------------------------------
    StreamReader rd;
    reader_init(&rd, &sl->views, sz.sample_rate);  // up to one second per poll
    WelchConfig wc;
    wc.nfft = o.nfft;
    wc.hop = welch_hop_from_overlap(o.nfft, o.overlap);
    wc.channels = sz.channels;
    wc.window = o.window;
    wc.sample_rate = sz.sample_rate;
    wc.detrend_mean = true;
    Welch welch;
    if (!welch_init(&welch, &wc)) {
        std::printf("spectrum set-up failed\n");
        return 1;
    }
    const bool cross = o.cross_a >= 0 && o.cross_b >= 0;
    if (cross && !welch_set_cross(&welch, CROSS_MAGNITUDE, static_cast<uint32_t>(o.cross_a),
                                  static_cast<uint32_t>(o.cross_b))) {
        std::printf("cross-spectrum: channels %d and %d are not two different input channels\n", o.cross_a, o.cross_b);
        return 1;
    }
    std::printf("spectrum: %s window, nfft %u (bin %.3f Hz), hop %u\n", window_name(o.window), wc.nfft,
                welch_bin_hz(&welch), wc.hop);
    std::vector<float> raw;
    std::vector<Piece> pieces;
    reader_poll(&rd);  // sets the starting point at the current write count

    // ---- capture thread ------------------------------------------------------------------------------------------
    std::atomic<int> loop_end{-1};
    long loop_hr = 0;
    st->stream_state = ST_RUNNING;
    event_write(&host.control.events, static_cast<uint32_t>(slot), EV_STREAM_START, 0, 0, 0, 0, 0, nullptr);
    std::thread capture([&] {
        CoInitializeEx(nullptr, COINIT_MULTITHREADED);
        if (o.test) {
            test_source_run(&o.tcfg, &sl->ingest, &g_stop);
            loop_end.store(LOOP_STOPPED);
        } else {
            if (wasapi_start(&ws) != 0) {
                loop_end.store(LOOP_ERROR);
            } else {
                loop_end.store(wasapi_capture_loop(&ws, &sl->ingest, &g_stop, &loop_hr));
                wasapi_stop(&ws);
            }
        }
        CoUninitialize();
    });

    // ---- main loop -----------------------------------------------------------------------------------------------
    const uint32_t bins = welch_bins(&welch);
    const double bin_hz = welch_bin_hz(&welch);
    std::vector<double> psd(bins);
    uint64_t next_event = 0;
    const auto t0 = std::chrono::steady_clock::now();
    double next_print = 1.0;
    uint64_t breaks = 0;
    auto consume = [&]() {
        ReadResult res = reader_poll(&rd);
        for (uint32_t i = 0; i < res.n_pieces; ++i) {
            const DataPiece* pc = &res.pieces[i];
            if (pc->after_break) {
                ++breaks;
                welch_break(&welch);
            }
            const sample_t* p = rd.buf + (pc->first_index - res.first_index) * sz.channels;
            welch_feed(&welch, p, pc->frames, pc->first_index);
            if (o.raw) {
                if (pc->after_break || pieces.empty()) pieces.push_back({pc->first_index, 0});
                pieces.back().frames += pc->frames;
                raw.insert(raw.end(), p, p + pc->frames * sz.channels);
            }
        }
    };
    for (;;) {
        std::this_thread::sleep_for(std::chrono::milliseconds(100));
        host_publish_state(&host);
        consume();
        for (uint64_t c = event_count(&host.control.events); next_event < c; ++next_event) {
            EventData e;
            if (event_read(&host.control.events, next_event, &e) && e.code != EV_STREAM_OPEN &&
                e.code != EV_STREAM_START)
                std::printf("  event: %s at index %llu (session %u, %llu, %llu)\n", event_name(e.code),
                            static_cast<unsigned long long>(e.index), e.session,
                            static_cast<unsigned long long>(e.arg0), static_cast<unsigned long long>(e.arg1));
        }
        double t = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        if (t >= next_print) {
            next_print += 1.0;
            const StreamStatus* s = st;
            std::printf("t=%4.1f s  packets %llu  gaps %llu (%llu frames)  refused %llu  discont. %llu  "
                        "repeats %llu  corrections %llu (max %llu)  rate %.2f Hz  segments %llu\n",
                        t, static_cast<unsigned long long>(s->packets), static_cast<unsigned long long>(s->gap_events),
                        static_cast<unsigned long long>(s->gap_frames),
                        static_cast<unsigned long long>(s->refused_packets),
                        static_cast<unsigned long long>(s->discontinuities),
                        static_cast<unsigned long long>(s->repeated_packets),
                        static_cast<unsigned long long>(s->position_corrections),
                        static_cast<unsigned long long>(s->largest_correction), s->measured_rate_hz,
                        static_cast<unsigned long long>(welch.segments));
            uint32_t kmin = static_cast<uint32_t>(std::ceil(20.0 / bin_hz));
            if (kmin < 3) kmin = 3;
            for (uint32_t c = 0; c < sz.channels && welch.segments > 0; ++c) {
                welch_density(&welch, c, psd.data());
                uint32_t peak = kmin;
                for (uint32_t k = kmin; k < bins; ++k)
                    if (psd[k] > psd[peak]) peak = k;
                double pw = tone_power(psd.data(), bins, bin_hz, peak, 6);
                double total = 0;
                for (uint32_t k = kmin; k < bins; ++k) total += psd[k] * bin_hz;
                std::printf("    ch%u  peak %9.2f Hz %7.2f dBFS   floor %7.1f dB re FS^2/Hz   total %7.2f dBFS\n", c,
                            peak * bin_hz, pw > 0 ? 10 * std::log10(2 * pw) : -999.0,
                            median_db(psd.data(), kmin, bins), total > 0 ? 10 * std::log10(2 * total) : -999.0);
            }
        }
        if (t >= o.seconds) g_stop.store(1);
        if (g_stop.load() && loop_end.load() >= 0) break;
        if (loop_end.load() >= 0 && !g_stop.load()) {
            std::printf("capture ended: %s (HRESULT 0x%08lx)\n",
                        loop_end.load() == LOOP_DEVICE_LOST ? "device lost" : "stopped",
                        static_cast<unsigned long>(loop_hr));
            g_stop.store(1);
        }
    }
    capture.join();
    consume();
    st->stream_state = ST_OPEN;
    host_publish_state(&host);
    event_write(&host.control.events, static_cast<uint32_t>(slot), EV_STREAM_STOP, ring_write_count(&sl->views.ring), 0, 0, 0, 0, nullptr);

    // ---- outputs -------------------------------------------------------------------------------------------------
    if (o.out_dir) {
        std::string dir = o.out_dir;
        FILE* f = std::fopen((dir + "/spectrum.csv").c_str(), "w");
        if (f) {
            std::fprintf(f, "frequency_hz");
            for (uint32_t c = 0; c < sz.channels; ++c) std::fprintf(f, ",psd_ch%u_fs2_per_hz", c);
            for (uint32_t c = 0; c < sz.channels; ++c) std::fprintf(f, ",power_ch%u_fs2", c);
            if (cross) std::fprintf(f, ",cross_re_fs2,cross_im_fs2");
            std::fprintf(f, "\n");
            std::vector<double> xg(2 * size_t{bins});
            if (cross) welch_cross(&welch, false, xg.data());
            std::vector<std::vector<double>> d(sz.channels, std::vector<double>(bins)), p(sz.channels,
                                                                                          std::vector<double>(bins));
            for (uint32_t c = 0; c < sz.channels; ++c) {
                welch_density(&welch, c, d[c].data());
                welch_power(&welch, c, p[c].data());
            }
            for (uint32_t k = 0; k < bins; ++k) {
                std::fprintf(f, "%.6f", k * bin_hz);
                for (uint32_t c = 0; c < sz.channels; ++c) std::fprintf(f, ",%.9e", d[c][k]);
                for (uint32_t c = 0; c < sz.channels; ++c) std::fprintf(f, ",%.9e", p[c][k]);
                if (cross) std::fprintf(f, ",%.12e,%.12e", xg[2 * k], xg[2 * k + 1]);
                std::fprintf(f, "\n");
            }
            std::fclose(f);
        }
        if (o.raw) {
            f = std::fopen((dir + "/frames.f32").c_str(), "wb");
            if (f) {
                std::fwrite(raw.data(), sizeof(float), raw.size(), f);
                std::fclose(f);
            }
        }
        if (o.blocks) {
            std::vector<BlockRecord> recs(sl->views.blocks.capacity);
            bool complete = false;
            uint64_t n = blocks_copy_since(&sl->views.blocks, 0, recs.data(), recs.size(), &complete);
            f = std::fopen((dir + "/blocks.csv").c_str(), "w");
            if (f) {
                std::fprintf(f, "first_index,device_position,qpc_100ns,frames,flags\n");
                for (uint64_t j = 0; j < n; ++j)
                    std::fprintf(f, "%llu,%llu,%llu,%u,%u\n", static_cast<unsigned long long>(recs[j].first_index),
                                 static_cast<unsigned long long>(recs[j].device_position),
                                 static_cast<unsigned long long>(recs[j].qpc_100ns), recs[j].frames, recs[j].flags);
                std::fclose(f);
            }
        }
        f = std::fopen((dir + "/summary.json").c_str(), "w");
        if (f) {
            const StreamStatus* s = st;
            std::fprintf(f, "{\n  \"source\": ");
            json_string(f, s->device_name);
            std::fprintf(f, ",\n  \"device_id\": ");
            json_string(f, s->device_id);
            std::fprintf(f,
                         ",\n  \"test_source\": %s,\n  \"share_mode\": \"%s\",\n  \"wait_mode\": \"%s\",\n"
                         "  \"device_format\": \"%s\",\n  \"sample_rate\": %u,\n  \"channels\": %u,\n"
                         "  \"buffer_frames\": %u,\n  \"period_ms\": %.4f,\n",
                         o.test ? "true" : "false", s->share_mode ? "shared" : "exclusive",
                         s->wait_mode ? "timer" : "event", format_name(static_cast<SampleFormat>(s->device_format)),
                         sz.sample_rate, sz.channels, s->buffer_frames, s->period_100ns / 1e4);
            std::fprintf(f,
                         "  \"nfft\": %u,\n  \"hop\": %u,\n  \"window\": \"%s\",\n  \"detrend_mean\": true,\n"
                         "  \"cross\": [%d, %d],\n"
                         "  \"segments\": %llu,\n  \"averaged_first_index\": %llu,\n  \"averaged_end_index\": %llu,\n",
                         wc.nfft, wc.hop, window_name(wc.window), cross ? o.cross_a : -1, cross ? o.cross_b : -1,
                         static_cast<unsigned long long>(welch.segments),
                         static_cast<unsigned long long>(welch.acc_first_index),
                         static_cast<unsigned long long>(welch.acc_end_index));
            std::fprintf(f,
                         "  \"packets\": %llu,\n  \"frames_written\": %llu,\n  \"gap_events\": %llu,\n"
                         "  \"gap_frames\": %llu,\n  \"refused_packets\": %llu,\n  \"discontinuities\": %llu,\n"
                         "  \"timestamp_errors\": %llu,\n  \"silent_packets\": %llu,\n"
                         "  \"repeated_packets\": %llu,\n  \"position_corrections\": %llu,\n"
                         "  \"largest_correction\": %llu,\n  \"position_tolerance_ms\": %.3f,\n  \"sessions\": %u,\n"
                         "  \"reader_missed_frames\": %llu,\n  \"reader_breaks\": %llu,\n"
                         "  \"measured_rate_hz\": %.4f,\n",
                         static_cast<unsigned long long>(s->packets), static_cast<unsigned long long>(s->write_count),
                         static_cast<unsigned long long>(s->gap_events), static_cast<unsigned long long>(s->gap_frames),
                         static_cast<unsigned long long>(s->refused_packets),
                         static_cast<unsigned long long>(s->discontinuities),
                         static_cast<unsigned long long>(s->timestamp_errors),
                         static_cast<unsigned long long>(s->silent_packets),
                         static_cast<unsigned long long>(s->repeated_packets),
                         static_cast<unsigned long long>(s->position_corrections),
                         static_cast<unsigned long long>(s->largest_correction), o.position_tolerance_ms, s->session,
                         static_cast<unsigned long long>(rd.missed_total), static_cast<unsigned long long>(breaks),
                         s->measured_rate_hz);
            std::fprintf(f, "  \"raw_pieces\": [");
            for (size_t i = 0; i < pieces.size(); ++i)
                std::fprintf(f, "%s{\"first_index\": %llu, \"frames\": %llu}", i ? ", " : "",
                             static_cast<unsigned long long>(pieces[i].first_index),
                             static_cast<unsigned long long>(pieces[i].frames));
            std::fprintf(f, "],\n  \"events\": [\n");
            uint64_t c = event_count(&host.control.events);
            bool first = true;
            for (uint64_t i = c > 4096 ? c - 4096 : 0; i < c; ++i) {
                EventData e;
                if (!event_read(&host.control.events, i, &e)) continue;
                std::fprintf(f, "%s    {\"event\": \"%s\", \"index\": %llu, \"session\": %u, \"arg0\": %llu, "
                                "\"arg1\": %llu}",
                             first ? "" : ",\n", event_name(e.code), static_cast<unsigned long long>(e.index),
                             e.session, static_cast<unsigned long long>(e.arg0),
                             static_cast<unsigned long long>(e.arg1));
                first = false;
            }
            std::fprintf(f, "\n  ]\n}\n");
            std::fclose(f);
        }
        std::printf("wrote %s/spectrum.csv and summary.json%s\n", o.out_dir, o.raw ? " and frames.f32" : "");
    }

    welch_free(&welch);
    reader_free(&rd);
    if (!o.test) wasapi_close(&ws);
    host_close(&host);
    CoUninitialize();
    return 0;
}
