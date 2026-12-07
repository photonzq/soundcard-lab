// Device lister (framework plan, step 2): every active capture and render endpoint with its identifier, the
// shared-mode mix format, the default and minimum device periods, and the formats accepted in exclusive mode.
// With --buffers it also opens each capture endpoint briefly in exclusive mode, without starting it, to find the
// longest buffer the timer-driven mode is granted and the period the event-driven mode gets at the minimum period.
//
// Usage: device_lister [--buffers] [--max-channels N]
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#include <objbase.h>

#include "wasapi_devices.h"
#include "wasapi_stream.h"

static void print_device(int i, const DeviceInfo* d) {
    std::printf("[%d]%s %s\n", i, d->is_default ? " (default)" : "", d->name);
    std::printf("     id: %ls\n", d->id);
    std::printf("     mix format: %u Hz, %u channels, %s (%u valid bits)\n", d->mix_rate, d->mix_channels,
                format_name(d->mix_format), d->mix_valid_bits);
    std::printf("     device period: default %.3f ms, minimum %.3f ms\n", d->default_period_100ns / 1e4,
                d->min_period_100ns / 1e4);
}

static void print_exclusive(const DeviceInfo* d, uint32_t max_channels) {
    std::vector<FormatSupport> fs(512);
    int n = wasapi_exclusive_formats(d->id, max_channels, fs.data(), static_cast<int>(fs.size()));
    if (n < 0) {
        std::printf("     exclusive mode: could not query\n");
        return;
    }
    if (n == 0) {
        std::printf("     exclusive mode: no format accepted among those tried\n");
        return;
    }
    std::printf("     exclusive mode accepts:\n");
    // One line per (channels, format), listing the rates.
    for (uint32_t ch = 1; ch <= max_channels; ++ch)
        for (uint32_t f = FMT_I16; f <= FMT_F32; ++f) {
            char line[256] = {0};
            int len = 0;
            for (int i = 0; i < n; ++i)
                if (fs[i].channels == ch && fs[i].format == f)
                    len += std::snprintf(line + len, sizeof(line) - len, " %u", fs[i].rate);
            if (len > 0) std::printf("       %u ch %-12s:%s Hz\n", ch, format_name(static_cast<SampleFormat>(f)), line);
        }
}

static void probe_buffers(const DeviceInfo* d) {
    char err[256];
    // Event-driven at the minimum period.
    StreamConfig ec = {d->id, SHARE_EXCLUSIVE, WAIT_EVENT, 0, 0, FMT_UNKNOWN, d->min_period_100ns, 0};
    WasapiStream s;
    if (wasapi_open(&s, &ec, err, sizeof(err)) == 0) {
        std::printf("     event-driven, exclusive, at the minimum period: buffer %u frames = %.3f ms (%s, %u Hz)\n",
                    s.buffer_frames, s.buffer_100ns / 1e4, format_name(s.format), s.rate);
        wasapi_close(&s);
    } else {
        std::printf("     event-driven, exclusive: %s\n", err);
    }
    // Timer-driven: increasing buffer durations until one is refused.
    const double tries_ms[] = {50, 100, 200, 500, 1000, 2000};
    double granted = 0;
    for (double ms : tries_ms) {
        StreamConfig tc = {d->id, SHARE_EXCLUSIVE, WAIT_TIMER, 0, 0, FMT_UNKNOWN, static_cast<uint64_t>(ms * 1e4), 2};
        if (wasapi_open(&s, &tc, err, sizeof(err)) != 0) {
            std::printf("     timer-driven, exclusive, %.0f ms requested: %s\n", ms, err);
            break;
        }
        std::printf("     timer-driven, exclusive, %.0f ms requested: buffer %u frames = %.3f ms\n", ms, s.buffer_frames,
                    s.buffer_100ns / 1e4);
        granted = s.buffer_100ns / 1e4;
        wasapi_close(&s);
    }
    std::printf("     longest timer-driven buffer granted: %.3f ms\n", granted);
}

int main(int argc, char** argv) {
    bool buffers = false;
    uint32_t max_channels = 2;
    for (int i = 1; i < argc; ++i) {
        if (std::strcmp(argv[i], "--buffers") == 0) buffers = true;
        else if (std::strcmp(argv[i], "--max-channels") == 0 && i + 1 < argc) max_channels = std::atoi(argv[++i]);
        else {
            std::printf("usage: device_lister [--buffers] [--max-channels N]\n");
            return 2;
        }
    }
    SetConsoleOutputCP(CP_UTF8);
    if (FAILED(CoInitializeEx(nullptr, COINIT_MULTITHREADED))) {
        std::printf("COM initialisation failed\n");
        return 1;
    }
    char err[256];
    std::vector<DeviceInfo> devs(32);
    for (int pass = 0; pass < 2; ++pass) {
        bool capture = pass == 0;
        int n = wasapi_list(capture, devs.data(), static_cast<int>(devs.size()), err, sizeof(err));
        std::printf("%s endpoints: %d\n", capture ? "capture" : "render", n);
        if (n < 0) std::printf("  %s\n", err);
        for (int i = 0; i < n; ++i) {
            print_device(i, &devs[i]);
            uint32_t mc = devs[i].mix_channels > max_channels ? devs[i].mix_channels : max_channels;
            if (capture) {
                print_exclusive(&devs[i], mc);
                if (buffers) probe_buffers(&devs[i]);
            }
        }
        std::printf("\n");
    }
    CoUninitialize();
    return 0;
}
