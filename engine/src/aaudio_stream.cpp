// AAudio streams (aaudio_stream.h; framework_plan.md, Sections 159.9 and 159.13). Only calls of API 28 and lower, the
// app's lowest version (Section 159.10).
#include "aaudio_stream.h"

#include <cerrno>
#include <climits>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>

#include <aaudio/AAudio.h>
#include <pthread.h>
#include <sched.h>
#include <sys/resource.h>
#include <unistd.h>

#include "android_reports.h"
#include "device_list.h"  // kDeviceRates
#include "events.h"
#include "platform.h"
#include "ring.h"

static AAudioStream* aa(AndroidAudioStream* s) { return static_cast<AAudioStream*>(s->stream); }

static void fail(char* err, size_t errlen, const char* what, aaudio_result_t r) {
    if (err != nullptr && errlen > 0) std::snprintf(err, errlen, "%s: %s", what, AAudio_convertResultToText(r));
}

static aaudio_format_t aaudio_format_of(SampleFormat f) {
    switch (f) {
    case FMT_I16: return AAUDIO_FORMAT_PCM_I16;
    case FMT_F32: return AAUDIO_FORMAT_PCM_FLOAT;
    case FMT_I24: return AAUDIO_FORMAT_PCM_I24_PACKED;  // from API 31; older systems refuse it
    case FMT_I24_IN_32:
    case FMT_I32: return AAUDIO_FORMAT_PCM_I32;  // from API 31
    default: return AAUDIO_FORMAT_UNSPECIFIED;
    }
}

static SampleFormat sample_format_of(aaudio_format_t f) {
    switch (f) {
    case AAUDIO_FORMAT_PCM_I16: return FMT_I16;
    case AAUDIO_FORMAT_PCM_FLOAT: return FMT_F32;
    case AAUDIO_FORMAT_PCM_I24_PACKED: return FMT_I24;
    case AAUDIO_FORMAT_PCM_I32: return FMT_I32;
    default: return FMT_UNKNOWN;
    }
}

static const char* sharing_name(aaudio_sharing_mode_t m) {
    return m == AAUDIO_SHARING_MODE_EXCLUSIVE ? "exclusive" : "shared";
}

static const char* performance_name(aaudio_performance_mode_t m) {
    switch (m) {
    case AAUDIO_PERFORMANCE_MODE_LOW_LATENCY: return "low latency";
    case AAUDIO_PERFORMANCE_MODE_POWER_SAVING: return "power saving";
    default: return "ordinary";
    }
}

static const char* format_text(aaudio_format_t f) {
    switch (f) {
    case AAUDIO_FORMAT_PCM_I16: return "int16";
    case AAUDIO_FORMAT_PCM_FLOAT: return "float32";
    case AAUDIO_FORMAT_PCM_I24_PACKED: return "packed int24";
    case AAUDIO_FORMAT_PCM_I32: return "int32";
    case AAUDIO_FORMAT_UNSPECIFIED: return "the device's own format";
    default: return "an unknown format";
    }
}

// ---- endpoints ---------------------------------------------------------------------------------------------------

// The default device first, AAudio's own choice, which follows Android's routing; then the devices that the app reports
// from Java's AudioManager, which alone can list them (framework_plan.md, Section 159.34; android_reports.h), each by
// AAudio's id in decimal, which resolve() opens. Every format stays zero: AAudio gives it only once a stream is open.
int audio_list(bool capture, DeviceInfo* out, int max, char* err, size_t errlen) {
    if (err != nullptr && errlen > 0) err[0] = 0;
    if (max < 1) return 0;
    DeviceInfo& d = out[0];
    std::memset(&d, 0, sizeof(d));
    plat_utf8_to_wide("default", d.id, 256);
    std::snprintf(d.name, sizeof(d.name), "Default %s", capture ? "input" : "output");
    d.is_default = true;
    std::snprintf(d.group, sizeof(d.group), "default");  // Android's routing, one interface (Section 185.3)
    int n = 1;
    AndroidDevice reported[32];
    const int got = android_reports_devices(capture, reported, max - 1 < 32 ? max - 1 : 32);
    for (int i = 0; i < got; ++i) {
        DeviceInfo& r = out[n++];
        std::memset(&r, 0, sizeof(r));
        char id[16];
        std::snprintf(id, sizeof(id), "%d", static_cast<int>(reported[i].id));
        plat_utf8_to_wide(id, r.id, 256);
        std::snprintf(r.name, sizeof(r.name), "%s", reported[i].name);
    }
    return n;
}

// AAudio grants exclusive mode, its MMAP path, or falls back to shared mode only when a stream opens, and gives the
// format only then (the backend's line says which; framework_plan.md, Sections 159.25 and 159.26). A device that the
// app reported with the rates Android lists for it (AudioDeviceInfo, Section 159.54) gives one entry for each of those
// rates, of unknown channels and format, so that the device list's exclusive rates hold them and the pages offer them
// in exclusive mode; whether AAudio's MMAP path opens at a rate shows only when the stream opens, on the backend's
// line. The default devices, which reach whatever device is plugged in, and a device that lists none of the rates,
// give one entry whose rate, channels and format are unknown (0), and their exclusive rates stay empty.
int audio_exclusive_formats(bool capture, const wchar_t* id, uint32_t, FormatSupport* out, int max) {
    if (out == nullptr || max < 1) return 0;
    char text[32] = {};
    if (id != nullptr) plat_wide_to_utf8(id, text, sizeof(text));
    char* end = nullptr;
    const long want = std::strtol(text, &end, 10);
    if (end != text && *end == 0 && want > 0) {
        AndroidDevice reported[32];
        const int got = android_reports_devices(capture, reported, 32);
        for (int i = 0; i < got; ++i) {
            if (reported[i].id != static_cast<int32_t>(want) || reported[i].rate_bits == 0) continue;
            int n = 0;
            for (uint32_t b = 0; b < 8 && n < max; ++b)
                if (reported[i].rate_bits & (1u << b)) out[n++] = FormatSupport{kDeviceRates[b], 0, FMT_UNKNOWN};
            return n;
        }
    }
    out[0] = FormatSupport{0, 0, FMT_UNKNOWN};
    return 1;
}

// ---- opening -----------------------------------------------------------------------------------------------------

// The device from the identifier: none or "default" for AAudio's default device (AAUDIO_UNSPECIFIED), a decimal number
// for an AAudio device id (Java's AudioDeviceInfo.getId(), once the app lists the devices).
static bool resolve(const StreamConfig* cfg, int32_t* device, char* id, size_t n, char* err, size_t errlen) {
    id[0] = 0;
    if (cfg->device_id != nullptr) plat_wide_to_utf8(cfg->device_id, id, n);
    if (id[0] == 0 || std::strcmp(id, "default") == 0) {
        std::snprintf(id, n, "default");
        *device = AAUDIO_UNSPECIFIED;
        return true;
    }
    char* end = nullptr;
    const long v = std::strtol(id, &end, 10);
    if (end == id || *end != 0 || v <= 0 || v > INT32_MAX) {
        std::snprintf(err, errlen,
                      "%s names no AAudio device: on Android the engine opens the default devices, or a device by "
                      "AAudio's number",
                      id);
        return false;
    }
    *device = static_cast<int32_t>(v);
    return true;
}

int audio_open(AndroidAudioStream* s, const StreamConfig* cfg, char* err, size_t errlen) {
    std::memset(s, 0, sizeof(*s));
    char id[64];
    int32_t device = AAUDIO_UNSPECIFIED;
    if (!resolve(cfg, &device, id, sizeof(id), err, errlen)) return -1;
    const bool exclusive = cfg->share == SHARE_EXCLUSIVE;
    const bool event = cfg->wait == WAIT_EVENT;
    const char* dir = cfg->render ? "output" : "input";

    // The buffer, sized as the ALSA layer sizes its own: event-driven, a period of buffer_100ns (0: 10 ms) and a
    // capacity of four periods for an input and three for an output; timer-driven, a capacity of buffer_100ns (0:
    // 200 ms). AAudio takes the capacity as a wish and fits it to its bursts.
    const double rate_wish = cfg->rate != 0 ? static_cast<double>(cfg->rate) : 48000.0;
    const uint64_t period_100ns = event ? (cfg->buffer_100ns != 0 ? cfg->buffer_100ns : 100000) : 0;
    const uint64_t capacity_100ns =
        event ? period_100ns * (cfg->render ? 3 : 4) : (cfg->buffer_100ns != 0 ? cfg->buffer_100ns : 2000000);
    const int32_t capacity_wish = static_cast<int32_t>(std::llround(static_cast<double>(capacity_100ns) * 1e-7 * rate_wish));

    // What is asked. An exclusive stream exists only in the low-latency performance mode (MMAP). A shared
    // timer-driven stream takes it too while the Settings dialog's checkbox asks for it, as by default (low_latency,
    // code 101), else the ordinary mode, whose larger buffers cost about one burst of 100 ms more after AAudio's
    // buffer (framework_plan.md, Section 159.32). Shared mode converts to float as the other systems' shared modes do;
    // exclusive mode takes the device's own format unless one is asked for.
    const aaudio_sharing_mode_t want_sharing = exclusive ? AAUDIO_SHARING_MODE_EXCLUSIVE : AAUDIO_SHARING_MODE_SHARED;
    const aaudio_performance_mode_t want_perf = exclusive || event || cfg->low_latency
                                                    ? AAUDIO_PERFORMANCE_MODE_LOW_LATENCY
                                                    : AAUDIO_PERFORMANCE_MODE_NONE;
    const aaudio_format_t want_format = !exclusive                 ? AAUDIO_FORMAT_PCM_FLOAT
                                        : cfg->format != FMT_UNKNOWN ? aaudio_format_of(cfg->format)
                                                                     : AAUDIO_FORMAT_UNSPECIFIED;
    const int32_t want_channels = cfg->channels != 0 ? static_cast<int32_t>(cfg->channels) : 2;
    const aaudio_input_preset_t preset =
        cfg->processing == PROC_DEFAULT ? AAUDIO_INPUT_PRESET_VOICE_RECOGNITION : AAUDIO_INPUT_PRESET_UNPROCESSED;

    AAudioStreamBuilder* b = nullptr;
    aaudio_result_t r = AAudio_createStreamBuilder(&b);
    if (r != AAUDIO_OK) {
        fail(err, errlen, "AAudio_createStreamBuilder", r);
        return -1;
    }
    AAudioStreamBuilder_setDirection(b, cfg->render ? AAUDIO_DIRECTION_OUTPUT : AAUDIO_DIRECTION_INPUT);
    AAudioStreamBuilder_setDeviceId(b, device);
    AAudioStreamBuilder_setSharingMode(b, want_sharing);
    AAudioStreamBuilder_setPerformanceMode(b, want_perf);
    AAudioStreamBuilder_setFormat(b, want_format);
    AAudioStreamBuilder_setSampleRate(b, cfg->rate != 0 ? static_cast<int32_t>(cfg->rate) : AAUDIO_UNSPECIFIED);
    AAudioStreamBuilder_setChannelCount(b, want_channels);
    AAudioStreamBuilder_setBufferCapacityInFrames(b, capacity_wish);
    if (cfg->render) {
        AAudioStreamBuilder_setUsage(b, AAUDIO_USAGE_MEDIA);
        AAudioStreamBuilder_setContentType(b, AAUDIO_CONTENT_TYPE_MUSIC);
    } else {
        AAudioStreamBuilder_setInputPreset(b, preset);
    }
    AAudioStream* st = nullptr;
    r = AAudioStreamBuilder_openStream(b, &st);
    AAudioStreamBuilder_delete(b);
    if (r != AAUDIO_OK) {
        char what[200];
        std::snprintf(what, sizeof(what), "AAudio did not open the %s %s (%s, %s performance, %s)", id, dir,
                      sharing_name(want_sharing), performance_name(want_perf), format_text(want_format));
        fail(err, errlen, what, r);
        return -1;
    }

    // What AAudio granted.
    const aaudio_format_t got_format = AAudioStream_getFormat(st);
    const aaudio_sharing_mode_t got_sharing = AAudioStream_getSharingMode(st);
    const int32_t rate = AAudioStream_getSampleRate(st);
    const int32_t channels = AAudioStream_getChannelCount(st);
    const int32_t burst = AAudioStream_getFramesPerBurst(st);
    const int32_t capacity = AAudioStream_getBufferCapacityInFrames(st);
    const SampleFormat fmt = sample_format_of(got_format);
    if (fmt == FMT_UNKNOWN || rate <= 0 || channels <= 0 || burst <= 0 || capacity < burst) {
        std::snprintf(err, errlen,
                      "AAudio opened the %s %s with what the engine cannot use: %s, %d Hz, %d channels, burst %d, "
                      "capacity %d frames",
                      id, dir, format_text(got_format), rate, channels, burst, capacity);
        AAudioStream_close(st);
        return -1;
    }
    s->stream = st;
    s->render = cfg->render;
    s->share = got_sharing == AAUDIO_SHARING_MODE_EXCLUSIVE ? SHARE_EXCLUSIVE : SHARE_SHARED;
    s->wait = cfg->wait;
    s->format = fmt;
    s->rate = static_cast<uint32_t>(rate);
    s->channels = static_cast<uint32_t>(channels);
    s->valid_bits = format_bytes(fmt) * 8;
    s->buffer_frames = static_cast<uint32_t>(capacity);
    s->burst_frames = static_cast<uint32_t>(burst);
    s->period_100ns = static_cast<uint64_t>(std::llround(burst * 1e7 / rate));
    s->buffer_100ns = static_cast<uint64_t>(std::llround(capacity * 1e7 / rate));
    s->device_id = AAudioStream_getDeviceId(st);
    s->performance = AAudioStream_getPerformanceMode(st);
    s->poll_ms = cfg->poll_ms != 0 ? cfg->poll_ms : 2;
    s->rt_priority = cfg->rt_priority;
    s->raw_supported = !cfg->render;
    s->raw_active = !cfg->render && preset == AAUDIO_INPUT_PRESET_UNPROCESSED;
    // event-driven render: the period asked, in whole bursts, two at least, within the capacity
    const uint64_t period_frames = static_cast<uint64_t>(std::llround(static_cast<double>(period_100ns) * 1e-7 * rate));
    uint64_t q = (period_frames + static_cast<uint64_t>(burst) - 1) / static_cast<uint64_t>(burst) * static_cast<uint64_t>(burst);
    if (q < 2 * static_cast<uint64_t>(burst)) q = 2 * static_cast<uint64_t>(burst);
    if (q > static_cast<uint64_t>(capacity)) q = static_cast<uint64_t>(capacity);
    s->queue_frames = static_cast<uint32_t>(q);
    // the name the device list gives the device, so that a name kept in a preset finds it again: the default
    // device's, or for a device chosen by its id the name that the app reported for the device that AAudio opened
    // (framework_plan.md, Section 159.34), else AAudio's number, as before the app reported devices
    if (device == AAUDIO_UNSPECIFIED) std::snprintf(s->name, sizeof(s->name), "Default %s", dir);
    else {
        std::snprintf(s->name, sizeof(s->name), "AAudio %s %d", dir, device);
        AndroidDevice reported[32];
        const int n = android_reports_devices(!cfg->render, reported, 32);
        for (int i = 0; i < n; ++i)
            if (reported[i].id == s->device_id) std::snprintf(s->name, sizeof(s->name), "%s", reported[i].name);
    }
    // Android may open another device than the one asked for (Android NDK reference, AAudio,
    // AAudioStream_getDeviceId): the stream then names the device that plays, whose name it already took above, so that
    // the status's id and name agree and a preset's check sees the change (android_aaudio_review.md, finding 4).
    if (device != AAUDIO_UNSPECIFIED && s->device_id != device) {
        char granted[32];
        std::snprintf(granted, sizeof(granted), "%d", s->device_id);
        plat_utf8_to_wide(granted, s->id, 256);
        std::printf("AAudio %s: device %d asked, device %d opened instead; the stream's status names device %d\n", dir,
                    device, s->device_id, s->device_id);
    } else {
        plat_utf8_to_wide(id, s->id, 256);
    }
    s->io = std::calloc(static_cast<size_t>(capacity) * static_cast<size_t>(channels), format_bytes(fmt));
    if (s->io == nullptr) {
        std::snprintf(err, errlen, "out of memory");
        audio_close(s);
        return -1;
    }
    std::printf("AAudio %s: device %d, %s mode (%s asked), %s performance (%s asked), %s (%s asked), %d Hz, "
                "%d channels, burst %d frames, capacity %d frames%s\n",
                dir, s->device_id, sharing_name(got_sharing), sharing_name(want_sharing),
                performance_name(s->performance), performance_name(want_perf), format_text(got_format),
                format_text(want_format), rate, channels, burst, capacity,
                cfg->render ? ""
                : preset == AAUDIO_INPUT_PRESET_UNPROCESSED ? ", input preset unprocessed"
                                                            : ", input preset voice recognition");
    std::fflush(stdout);
    if (cfg->render) android_reports_set_output_device(s->device_id);  // the app reads the volume for its type
    return 0;
}

int audio_start(AndroidAudioStream* s) {
    if (s->stream == nullptr) return -1;
    if (s->render) return 0;  // the render loop starts its stream after the first fill
    s->start_ns = static_cast<int64_t>(plat_monotonic_100ns()) * 100;
    const aaudio_result_t r = AAudioStream_requestStart(aa(s));
    if (r != AAUDIO_OK) {
        std::printf("capture stream: AAudio did not start it: %s\n", AAudio_convertResultToText(r));
        std::fflush(stdout);
        return -1;
    }
    const int64_t read = AAudioStream_getFramesRead(aa(s));
    s->frames = read > 0 ? static_cast<uint64_t>(read) : 0;
    const int32_t x = AAudioStream_getXRunCount(aa(s));
    s->xruns = x > 0 ? x : 0;
    return 0;
}

int audio_stop(AndroidAudioStream* s) {
    if (s->stream == nullptr) return 0;
    if (AAudioStream_requestStop(aa(s)) != AAUDIO_OK) return -1;
    // the stop is asynchronous: wait (at most 200 ms) until the stream has left the stopping state
    aaudio_stream_state_t next = AAUDIO_STREAM_STATE_UNINITIALIZED;
    AAudioStream_waitForStateChange(aa(s), AAUDIO_STREAM_STATE_STOPPING, &next, 200000000LL);
    return 0;
}

void audio_close(AndroidAudioStream* s) {
    if (s->stream != nullptr) {
        if (s->render) android_reports_set_output_device(0);
        AAudioStream_close(aa(s));
    }
    std::free(s->io);
    std::memset(s, 0, sizeof(*s));
}

// The volume that Android applies to the engine's output, the media stream's at the output device's type, as the app
// reports it (android_reports.h; framework_plan.md, Section 159.28): the engine reads it once a second into the stream
// status, as it reads Windows' endpoint volume (interfaces.md, Section 22.1), so that the calibration page sees a
// volume moved since the calibration. Android applies it in its mixer, or for an exclusive (MMAP) stream in AAudio's
// client (Section 159.15), not in the device, hence not hardware. An input has no volume that an app can read on
// Android, and nothing is known without the app (from adb's shell).
bool audio_volume_read(AndroidAudioStream* s, VolumeReading* v) {
    std::memset(v, 0, sizeof(*v));
    if (!s->render) return false;
    const AndroidVolumeReport r = android_reports_volume();
    if (!r.known) return false;
    v->known = true;
    v->mute = r.mute;
    v->hardware = false;
    v->db = r.db;
    v->scalar = r.scalar;
    return true;
}

// The effects that Android applies to the engine's input, as the app reports them from Android's recording
// configuration (API 29 and later; android_reports.h, framework_plan.md, Section 159.28). The engine switches none of
// them, so each effect on is also one the stream does not switch off. True where the effects, or whether they are
// known, changed since the last call; the engine calls it once a second for a shared input, as on Windows.
bool audio_effects_refresh(AndroidAudioStream* s) {
    if (s->render) return false;
    const AndroidEffectsReport e = android_reports_effects();
    const uint32_t on = e.known ? e.on : 0u;
    const bool changed = e.known != s->effects_known || on != s->effects_on || on != s->effects_fixed;
    s->effects_known = e.known;
    s->effects_on = on;
    s->effects_fixed = on;
    return changed;
}

// ---- loops -------------------------------------------------------------------------------------------------------

// The loop's thread asks for SCHED_FIFO at --rt-priority, which Android grants to AAudio's own callback threads and not
// to a program's own; failing that, the niceness of Android's urgent audio priority, -19 (THREAD_PRIORITY_URGENT_AUDIO
// of android.os.Process). It prints which it got.
static void raise_priority(AndroidAudioStream* s, const char* what) {
    if (s->rt_priority == 0) {
        std::printf("%s thread: normal priority (--rt-priority 0)\n", what);
        std::fflush(stdout);
        return;
    }
    sched_param sp = {};
    sp.sched_priority = static_cast<int>(s->rt_priority);
    const int e = pthread_setschedparam(pthread_self(), SCHED_FIFO, &sp);
    if (e == 0) {
        std::printf("%s thread: real-time priority %u (SCHED_FIFO)\n", what, s->rt_priority);
    } else if (setpriority(PRIO_PROCESS, static_cast<id_t>(gettid()), -19) == 0) {
        std::printf("%s thread: niceness -19, Android's urgent audio priority; SCHED_FIFO %u was refused (%s)\n", what,
                    s->rt_priority, std::strerror(e));
    } else {
        const int e2 = errno;
        std::printf("%s thread: normal priority; SCHED_FIFO %u (%s) and niceness -19 (%s) were refused\n", what,
                    s->rt_priority, std::strerror(e), std::strerror(e2));
    }
    std::fflush(stdout);
}

static int loop_end_of(aaudio_result_t r) { return r == AAUDIO_ERROR_DISCONNECTED ? LOOP_DEVICE_LOST : LOOP_ERROR; }

// AAudio's time stamp, if it belongs to this run of the stream. On the test phone the legacy output path gave, just
// after the start, a stamp some 5221 s old, from before the stream existed (framework_plan.md, Section 159.14): taken as
// a reference it made the device seem to have played that long without data. Only a stamp at or after the stream's
// start, with a position past 0, is taken.
static bool stamp(AndroidAudioStream* s, int64_t* pos, int64_t* ns) {
    return AAudioStream_getTimestamp(aa(s), CLOCK_MONOTONIC, pos, ns) == AAUDIO_OK && *ns >= s->start_ns && *pos > 0;
}

// ---- latency -------------------------------------------------------------------------------------------------------

// The time at which frame k passes the device, from a stamp (frame pos at time ns) and the rate: T(k) = ns + (k - pos)
// / fs. AAudio's stamp position and its read and write counts count the same frames since the stream was created.
static double frame_time_ns(int64_t pos, int64_t ns, int64_t k, double fs) {
    return static_cast<double>(ns) + static_cast<double>(k - pos) * 1e9 / fs;
}

// The latencies each loop prints, from AAudio's time stamps (framework_plan.md, Section 159.16). Render: from the
// engine's write to the device's output, T(W) - now with W the frames written, and of it the part after AAudio's
// buffer, T(R) - now with R the frames the device has taken. Capture: from the device's input to the engine's read,
// now - T(R) with R the frames read, and of it the part before AAudio's buffer, now - T(W) with W the frames the device
// has written into it. AAudio has no call that gives a latency; these are its own estimates, as good as its stamps.
// One line once the stream's first second is over, with the mean and range over that second, and a summary over the
// whole run when the loop ends.
struct LatencyWatch {
    struct Range {
        uint64_t n = 0;
        double sum_total = 0.0, lo_total = 0.0, hi_total = 0.0;
        double sum_part = 0.0, lo_part = 0.0, hi_part = 0.0;
        void add(double total, double part) {
            if (n == 0 || total < lo_total) lo_total = total;
            if (n == 0 || total > hi_total) hi_total = total;
            if (n == 0 || part < lo_part) lo_part = part;
            if (n == 0 || part > hi_part) hi_part = part;
            sum_total += total;
            sum_part += part;
            ++n;
        }
    };
    Range first;  // the stream's first second
    Range run;    // the whole run
    bool reported = false;
    int64_t first_ns = 0;
    int64_t last_ns = 0;
};

static void latency_add(const AndroidAudioStream* s, LatencyWatch* w, double total_ms, double part_ms, int64_t now_ns) {
    if (w->run.n == 0) w->first_ns = now_ns;
    w->last_ns = now_ns;
    w->run.add(total_ms, part_ms);
    if (w->reported) return;
    w->first.add(total_ms, part_ms);
    if (now_ns - s->start_ns < 1000000000LL) return;
    const LatencyWatch::Range& f = w->first;
    if (s->render)
        std::printf("render: latency %.2f ms from the engine's write to the device's output (%.2f to %.2f ms in the "
                    "first second), %.2f ms of it after AAudio's buffer; from AAudio's time stamps\n",
                    f.sum_total / f.n, f.lo_total, f.hi_total, f.sum_part / f.n);
    else
        std::printf("capture: latency %.2f ms from the device's input to the engine's read (%.2f to %.2f ms in the "
                    "first second), %.2f ms of it before AAudio's buffer; from AAudio's time stamps\n",
                    f.sum_total / f.n, f.lo_total, f.hi_total, f.sum_part / f.n);
    std::fflush(stdout);
    w->reported = true;
}

static void latency_summary(const AndroidAudioStream* s, const LatencyWatch& w) {
    const char* what = s->render ? "render" : "capture";
    const LatencyWatch::Range& r = w.run;
    if (r.n == 0) {
        std::printf("%s: AAudio gave no time stamp of this run, so no latency\n", what);
    } else {
        std::printf("%s: latency over %.1f s %.2f to %.2f ms, mean %.2f ms; %s AAudio's buffer %.2f to %.2f ms, mean "
                    "%.2f ms (%llu readings)\n",
                    what, static_cast<double>(w.last_ns - w.first_ns) * 1e-9, r.lo_total, r.hi_total,
                    r.sum_total / r.n, s->render ? "after" : "before", r.lo_part, r.hi_part, r.sum_part / r.n,
                    static_cast<unsigned long long>(r.n));
    }
    std::fflush(stdout);
}

int audio_capture_loop(AndroidAudioStream* s, Ingest* in, std::atomic<int>* stop, long* code_out) {
    raise_priority(s, "capture");
    AAudioStream* st = aa(s);
    const double fs = static_cast<double>(s->rate);
    const bool event = s->wait == WAIT_EVENT;
    // Event-driven: a burst at a time, blocking at most 100 ms, so that a stop is seen soon. Timer-driven: every frame
    // that is there, without blocking, and then the poll interval.
    const int32_t want = event ? static_cast<int32_t>(s->burst_frames) : static_cast<int32_t>(s->buffer_frames);
    const int64_t timeout_ns = event ? 100000000LL : 0;
    int end = LOOP_STOPPED;
    *code_out = 0;
    uint32_t pending = 0;
    bool stamped = false;  // the last packet's time came from a stamp
    bool any = false;      // a packet has been handed to the ingest
    LatencyWatch lat;
    // A stamp that steps against the one before by more than the time rule's tolerance is said in the console and
    // counted for the summary, which also gives the largest step of all, so that runs show how often and how far a
    // path's stamps stray (framework_plan.md, Sections 159.21 and 159.22). The step is the change of t_s - p_s / f_s,
    // the time the stamp gives frame 0; later is positive.
    const double step_tol_ns = in->time_tolerance > 0 ? static_cast<double>(in->time_tolerance) * 1e9 / fs : 0.0;
    bool have_offset = false;
    double last_offset_ns = 0.0;
    int64_t last_stamp_pos = -1, last_stamp_ns = -1;
    uint64_t steps = 0;            // beyond the tolerance
    double largest_step_ms = 0.0;  // of all steps
    // reads that bring no frame: said in the console after a second, and again when frames come (finding 5 of
    // android_aaudio_review.md; a stalled capture thread is said in the console, as the other systems say theirs)
    uint64_t idle_since = 0;
    bool idle_said = false;
    // the device's count ahead of the frames read by more than AAudio's buffer: said once per stretch (finding 3)
    bool overflow_said = false;
    while (stop->load(std::memory_order_relaxed) == 0) {
        const aaudio_result_t r = AAudioStream_read(st, s->io, want, timeout_ns);
        if (r < 0 && r != AAUDIO_ERROR_TIMEOUT) {
            *code_out = r;
            end = loop_end_of(r);
            break;
        }
        if (r <= 0) {
            const uint64_t now = plat_monotonic_100ns();
            if (idle_since == 0) idle_since = now;
            else if (!idle_said && now - idle_since >= 10000000) {
                std::printf("capture: AAudio has given no frame for 1 s\n");
                std::fflush(stdout);
                idle_said = true;
            }
            if (r == 0 && !event) plat_sleep_ms(s->poll_ms);
            continue;
        }
        if (idle_said) {
            std::printf("capture: AAudio gives frames again after %.1f s without\n",
                        static_cast<double>(plat_monotonic_100ns() - idle_since) * 1e-7);
            std::fflush(stdout);
            idle_said = false;
        }
        idle_since = 0;
        // The packet's first frame: AAudio's read count after the read, less the frames read. Where an overrun made
        // AAudio move its read count on past frames it lost, the packet starts later than the last one ended, and
        // the ingest fills the missing frames with zeros.
        const int64_t read_after = AAudioStream_getFramesRead(st);
        const uint64_t pos = read_after >= r ? static_cast<uint64_t>(read_after - r) : s->frames;
        if (pos > s->frames) pending |= BLK_DISCONTINUITY;
        const int32_t x = AAudioStream_getXRunCount(st);
        if (x > s->xruns) {
            pending |= BLK_DISCONTINUITY;
            s->xruns = x;
        }
        // An input's read count may count only the frames this app took (AAudio's legacy path, AudioStreamRecord,
        // which also gives no xrun count), so frames lost to an overrun need not move it on, and the packet times,
        // taken from the same stamps, cannot show them either (android_aaudio_review.md, finding 3). The device's own
        // count (getFramesWritten of an input) can: when it runs ahead of the frames read by more than AAudio's buffer
        // and a burst, frames were lost, of unknown number, and the packet is marked as a discontinuity.
        const int64_t device_count = AAudioStream_getFramesWritten(st);
        const int64_t backlog = device_count - read_after;
        const int64_t holds = static_cast<int64_t>(s->buffer_frames) + static_cast<int64_t>(s->burst_frames);
        if (device_count > 0 && backlog > holds) {
            pending |= BLK_DISCONTINUITY;
            if (!overflow_said) {
                std::printf("capture: the device ran %lld frames ahead of the frames read, more than AAudio's buffer "
                            "of %u: frames were lost, the packet is marked as a discontinuity\n",
                            static_cast<long long>(backlog), s->buffer_frames);
                std::fflush(stdout);
                overflow_said = true;
            }
        } else {
            overflow_said = false;
        }
        // Its time: the frame at the stamp's position entered the device at the stamp's time, and the packet's first
        // frame is (pos - stamp position) frames later.
        uint64_t qpc;
        int64_t ts_pos = 0, ts_ns = 0;
        if (stamp(s, &ts_pos, &ts_ns)) {
            qpc = static_cast<uint64_t>(std::llround(static_cast<double>(ts_ns) / 100.0 +
                                                     (static_cast<double>(pos) - static_cast<double>(ts_pos)) * 1e7 / fs));
            // The first stamped packet after packets timed by their reads is marked too: the reads' times lag the
            // capture by the input's buffering, and against them the ingest would drop it as a time mismatch (seen
            // on the test phone, Section 159.14).
            if (any && !stamped) pending |= BLK_TIMESTAMP_ERROR;
            stamped = true;
            if (step_tol_ns > 0.0 && (ts_pos != last_stamp_pos || ts_ns != last_stamp_ns)) {
                const double offset_ns = static_cast<double>(ts_ns) - static_cast<double>(ts_pos) * 1e9 / fs;
                if (have_offset) {
                    const double step_ns = offset_ns - last_offset_ns;
                    const double size_ns = step_ns < 0.0 ? -step_ns : step_ns;
                    if (size_ns * 1e-6 > largest_step_ms) largest_step_ms = size_ns * 1e-6;
                    if (size_ns > step_tol_ns) {
                        ++steps;
                        std::printf("capture: AAudio's time stamp stepped by %+.2f ms against the one before, more "
                                    "than the time rule's %.1f ms (the stamp at AAudio's frame %lld)\n",
                                    step_ns * 1e-6, step_tol_ns * 1e-6, static_cast<long long>(ts_pos));
                        std::fflush(stdout);
                    }
                }
                last_offset_ns = offset_ns;
                have_offset = true;
                last_stamp_pos = ts_pos;
                last_stamp_ns = ts_ns;
            }
            // the latency: from the input to this read, and the part before AAudio's buffer
            const int64_t device_written = AAudioStream_getFramesWritten(st);  // an input's: the device's count
            const int64_t now_ns = static_cast<int64_t>(plat_monotonic_100ns()) * 100;
            latency_add(s, &lat, (now_ns - frame_time_ns(ts_pos, ts_ns, read_after, fs)) * 1e-6,
                        (now_ns - frame_time_ns(ts_pos, ts_ns, device_written, fs)) * 1e-6, now_ns);
        } else {
            // No stamp of this run yet, in the first moments after the start: the read's return less the packet's
            // length, marked so that the ingest does not hold the time against the position.
            qpc = plat_monotonic_100ns() - static_cast<uint64_t>(std::llround(r * 1e7 / fs));
            pending |= BLK_TIMESTAMP_ERROR;
            stamped = false;
        }
        ingest_packet(in, s->io, static_cast<uint32_t>(r), pos, qpc, pending);
        pending = 0;
        any = true;
        s->frames = pos + static_cast<uint64_t>(r);
        if (!event && r < want) plat_sleep_ms(s->poll_ms);  // timer-driven: all read, wait for the next poll
    }
    latency_summary(s, lat);
    if (step_tol_ns > 0.0) {
        if (steps == 0)
            std::printf("capture: no step of AAudio's time stamps beyond the time rule's %.1f ms; the largest step "
                        "%.2f ms\n",
                        step_tol_ns * 1e-6, largest_step_ms);
        else
            std::printf("capture: %llu steps of AAudio's time stamps beyond the time rule's %.1f ms; the largest "
                        "step %.2f ms\n",
                        static_cast<unsigned long long>(steps), step_tol_ns * 1e-6, largest_step_ms);
        std::fflush(stdout);
    }
    if (end == LOOP_DEVICE_LOST)
        event_write(in->events, in->stream_id, EV_DEVICE_LOST, ring_write_count(in->ring), 0, in->session,
                    static_cast<uint64_t>(static_cast<uint32_t>(*code_out)), 0, nullptr);
    return end;
}

// Render n frames at the output's next index and give all of them to AAudio: blocking, at most 100 ms a try, until
// they are written or a stop is asked; without blocking before the stream starts, when AAudio takes the first fill
// up to its buffer size. Returns AAUDIO_OK or AAudio's error (AAUDIO_ERROR_TIMEOUT when frames were left over).
static aaudio_result_t render_write(AndroidAudioStream* s, Output* out, uint32_t n, uint64_t play, uint64_t qpc,
                                    const std::atomic<int>* stop, bool block) {
    const float* x = output_render(out, n, play, qpc, 0);
    convert_from_samples(s->format, x, s->io, static_cast<uint64_t>(n) * s->channels);
    const uint32_t bpf = format_bytes(s->format) * s->channels;
    const char* p = static_cast<const char*>(s->io);
    uint32_t left = n;
    int empty = 0;  // tries in a row that took no frame, 100 ms each: said in the console after a second (finding 5)
    while (left > 0) {
        const aaudio_result_t r = AAudioStream_write(aa(s), p, static_cast<int32_t>(left), block ? 100000000LL : 0);
        if (r < 0) return r;
        if (r == 0 && block && ++empty == 10) {
            std::printf("render: AAudio has taken no frame for 1 s\n");
            std::fflush(stdout);
        }
        if (r > 0) {
            if (empty >= 10) {
                std::printf("render: AAudio takes frames again after %.1f s without\n", empty * 0.1);
                std::fflush(stdout);
            }
            empty = 0;
        }
        p += static_cast<size_t>(r) * bpf;
        left -= static_cast<uint32_t>(r);
        if (left > 0 && (!block || stop->load(std::memory_order_relaxed) != 0)) break;
    }
    return left == 0 ? AAUDIO_OK : AAUDIO_ERROR_TIMEOUT;
}

// The render loop's record of the device's time line: the frames the device played without data, and the last stamp.
struct RenderTrack {
    uint64_t skipped = 0;
    bool have_stamp = false;
    int64_t stamp_pos = 0;
    int64_t stamp_ns = 0;
    bool held = false;    // a stamp showed a shortfall beyond the threshold, not yet confirmed
    int64_t held_ns = 0;  // that stamp's time
};

// The play position on the device's time line, and its time: AAudio's stamp, the frame that left the device at the
// stamp's time, plus the frames played without data. Where the time between two stamps exceeds the frames between
// them by more than the threshold, the device may have played that many frames without data; but one stamp that
// strays gives the same shortfall, and the next stamp undoes it (android_aaudio_review.md, finding 2). So the shortfall
// is held, with the earlier stamp kept as the baseline, until another stamp, of another time, still shows it against
// that baseline, or AAudio counts an xrun (xrun_rose): only then are the frames recorded with output_skip, which also
// writes the underrun event, and *gap says so. A shortfall that the next stamp undoes is dropped. Without a stamp of
// this run yet, the frames AAudio has taken, at the present time. Returns whether a stamp was taken, and that stamp in
// *stamp_pos and *stamp_ns.
static bool play_position(AndroidAudioStream* s, Output* out, RenderTrack* t, uint64_t threshold, bool xrun_rose,
                          bool* gap, uint64_t* play, uint64_t* qpc, int64_t* stamp_pos, int64_t* stamp_ns) {
    *gap = false;
    AAudioStream* st = aa(s);
    int64_t pos = 0, ns = 0;
    if (!stamp(s, &pos, &ns)) {
        const int64_t taken = AAudioStream_getFramesRead(st);
        *play = (taken > 0 ? static_cast<uint64_t>(taken) : 0) + t->skipped;
        *qpc = plat_monotonic_100ns();
        return false;
    }
    bool advance = !t->have_stamp || ns != t->stamp_ns;
    if (t->have_stamp && ns > t->stamp_ns) {
        const double elapsed = static_cast<double>(ns - t->stamp_ns) * 1e-9 * s->rate;
        const double shortfall = elapsed - static_cast<double>(pos - t->stamp_pos);
        if (shortfall > static_cast<double>(threshold)) {
            if (xrun_rose || (t->held && ns != t->held_ns)) {  // confirmed: an xrun, or a second stamp shows it too
                const uint64_t k = static_cast<uint64_t>(std::llround(shortfall));
                output_skip(out, k, static_cast<uint64_t>(pos) + t->skipped + k, static_cast<uint64_t>(ns / 100));
                t->skipped += k;
                s->frames += k;
                t->held = false;
                *gap = true;
            } else {  // the first stamp to show it: held, the baseline kept
                t->held = true;
                t->held_ns = ns;
                advance = false;
            }
        } else {
            t->held = false;  // none, or undone by this stamp
        }
    }
    if (advance) {
        t->stamp_pos = pos;
        t->stamp_ns = ns;
        t->have_stamp = true;
    }
    *play = static_cast<uint64_t>(pos) + t->skipped;
    *qpc = static_cast<uint64_t>(ns / 100);
    *stamp_pos = pos;
    *stamp_ns = ns;
    return true;
}

int audio_render_loop(AndroidAudioStream* s, Output* out, std::atomic<int>* stop, long* code_out,
                      const RenderLoopConfig* cfg) {
    raise_priority(s, "render");
    AAudioStream* st = aa(s);
    *code_out = 0;
    const bool event = s->wait == WAIT_EVENT;
    const uint64_t burst = s->burst_frames;
    const uint64_t capacity = s->buffer_frames;
    // The queue. Event-driven: queue_frames, refilled a burst at a time by writes that block until there is room.
    // Timer-driven: cfg->queue_frames, at most the capacity less a burst, refilled every poll interval by writes of at
    // most the free space, which block, 100 ms a try, only where AAudio takes less than it said it had room for.
    // Either way AAudio's buffer size is the queue: with the buffer size the whole capacity and a first fill
    // of half of it, the test phone's output on AAudio's legacy path took the first fill and no more frames, as if
    // Android's mixer waited for a full buffer before it started the track (framework_plan.md, Section 159.14).
    uint64_t target = s->queue_frames;
    if (!event) {
        const uint64_t room = capacity > burst ? capacity - burst : capacity;
        target = cfg->queue_frames;
        if (target == 0 || target > room) target = room;
    }
    if (target > out->largest_write) target = out->largest_write;
    // AAudio may hold the buffer size below what was asked, or refuse the call: the queue, and the first fill, keep
    // within the size it then has, read back rather than taken from the setter's return (finding 5 of
    // android_aaudio_review.md), so that the first fill, which does not block, is taken whole
    AAudioStream_setBufferSizeInFrames(st, static_cast<int32_t>(target));
    const int32_t size = AAudioStream_getBufferSizeInFrames(st);
    if (size > 0 && static_cast<uint64_t>(size) < target) target = static_cast<uint64_t>(size);
    s->frames = 0;  // frames written plus frames skipped: the device's time line
    aaudio_result_t r = render_write(s, out, static_cast<uint32_t>(target), 0, 0, stop, false);
    s->start_ns = static_cast<int64_t>(plat_monotonic_100ns()) * 100;
    if (r == AAUDIO_OK) r = AAudioStream_requestStart(st);
    if (r != AAUDIO_OK) {
        *code_out = r;
        return loop_end_of(r);
    }
    s->frames = target;
    const int32_t x0 = AAudioStream_getXRunCount(st);
    s->xruns = x0 > 0 ? x0 : 0;
    // stamps jitter by up to a burst: a shortfall counts from two bursts or the engine's tolerance, whichever is larger
    const uint64_t threshold = cfg->tolerance_frames > 2 * burst ? cfg->tolerance_frames : 2 * burst;
    RenderTrack track;
    LatencyWatch lat;
    const double fs = static_cast<double>(s->rate);
    const uint64_t t_start = plat_monotonic_100ns();
    bool stalled = false;
    int64_t dry_since_ns = 0;  // when AAudio's stamps first put the last frame written in the past; 0 while they do not
    int end = LOOP_STOPPED;
    while (stop->load(std::memory_order_relaxed) == 0) {
        if (cfg->stall_ms > 0 && !stalled && plat_monotonic_100ns() - t_start >= uint64_t{cfg->stall_after_ms} * 10000) {
            stalled = true;
            plat_sleep_ms(cfg->stall_ms);  // debug: the render thread is late on purpose
        }
        if (!event) {
            // Timer-driven, the stream's state first. AAudio's client takes in what its service sends (the start, the
            // time stamps, a disconnection) only within a read, a write or a query of the state, and on an exclusive
            // (MMAP) output it moves its read count on only from those stamps or within a write (AOSP frameworks/av,
            // media/libaaudio, branch main: AudioStream::updateStateMachine in core/AudioStream.h and
            // AudioStreamInternalPlay::processDataNow both call AudioStreamInternal::processCommands;
            // AudioStreamInternalPlay::getFramesRead). This loop writes only when the read count shows room, so after
            // the first fill the two could wait on each other for good: on the test phone the output then took nothing
            // for minutes, without an error (framework_plan.md, Section 159.20). A query with a zero timeout lets AAudio
            // take them in at every poll (Android NDK reference, AAudio, AAudioStream_getState: "If you want to update
            // the client state based on the server state then call AAudioStream_waitForStateChange() with currentState
            // set to AAUDIO_STREAM_STATE_UNKNOWN and a zero timeout."), and it tells of a disconnection, which a full
            // queue, written to no more, would hide.
            aaudio_stream_state_t now_state = AAUDIO_STREAM_STATE_UNKNOWN;
            const aaudio_result_t q = AAudioStream_waitForStateChange(st, AAUDIO_STREAM_STATE_UNKNOWN, &now_state, 0);
            if (q < 0 || now_state == AAUDIO_STREAM_STATE_DISCONNECTED) {
                r = q < 0 ? q : AAUDIO_ERROR_DISCONNECTED;
                *code_out = r;
                end = loop_end_of(r);
                break;
            }
        }
        uint64_t play = 0, qpc = 0;
        int64_t spos = 0, sns = 0;
        const int32_t x = AAudioStream_getXRunCount(st);
        const bool xrun_rose = x > s->xruns;
        bool gap = false;
        const bool stamped = play_position(s, out, &track, threshold, xrun_rose, &gap, &play, &qpc, &spos, &sns);
        if (xrun_rose) {
            event_write(out->events, out->stream_id, EV_UNDERRUN, output_next_index(out), qpc, out->session, 0, play,
                        "xrun");
            // AAudio tells how many interruptions, not how long: without a gap from the stamps in this poll, the
            // underrun counter that FRA compares still rises by them (android_aaudio_review.md, finding 1); with one,
            // that gap counted the interruption already
            if (!gap) output_note_interruptions(out, static_cast<uint64_t>(x - s->xruns));
            s->xruns = x;
        }
        uint64_t n = burst;  // event-driven: the write waits until AAudio has room for it
        if (!event) {
            // Timer-driven: the frames AAudio holds are those written less those the device has taken. They reach 0
            // each time the device takes a burst as large as the queue (on the test phone's ordinary output path 4800
            // frames, 100 ms, at once) without the device running dry, so an empty queue is not counted as an
            // underrun here; the xrun count and the stamps find the real ones.
            const int64_t written = AAudioStream_getFramesWritten(st);
            const int64_t taken = AAudioStream_getFramesRead(st);
            const uint64_t queued = written > taken ? static_cast<uint64_t>(written - taken) : 0;
            n = target > queued ? target - queued : 0;
            const uint64_t space = capacity > queued ? capacity - queued : 0;
            if (n > space) n = space;
        }
        if (n > out->largest_write) n = out->largest_write;
        if (n > 0) {
            r = render_write(s, out, static_cast<uint32_t>(n), play, qpc, stop, true);
            if (r != AAUDIO_OK) {
                if (stop->load(std::memory_order_relaxed) != 0) break;  // stopped in the middle of a write
                *code_out = r;
                end = loop_end_of(r);
                break;
            }
            s->frames += n;
        }
        if (stamped) {  // the latency: from this write to the output, and the part after AAudio's buffer
            const int64_t written = AAudioStream_getFramesWritten(st);
            const int64_t taken = AAudioStream_getFramesRead(st);
            const int64_t now_ns = static_cast<int64_t>(plat_monotonic_100ns()) * 100;
            const double total_ms = (frame_time_ns(spos, sns, written, fs) - now_ns) * 1e-6;
            latency_add(s, &lat, total_ms, (frame_time_ns(spos, sns, taken, fs) - now_ns) * 1e-6, now_ns);
            // By AAudio's own stamps the last frame written is already due: the device has run dry, or AAudio no
            // longer tells of its progress. The console says so where such a stretch begins and where it ends, since an
            // output that falls silent unnoticed is the worse fault (as for a stalled render thread, race_audit.md,
            // RACE-9).
            if (total_ms < 0.0 && dry_since_ns == 0) {
                dry_since_ns = now_ns;
                std::printf("render: by AAudio's time stamps the last frame the engine wrote was due %.1f ms ago and "
                            "nothing has followed it: the device has run dry, or AAudio no longer tells of its "
                            "progress\n",
                            -total_ms);
                std::fflush(stdout);
            } else if (total_ms >= 0.0 && dry_since_ns != 0) {
                std::printf("render: AAudio's time stamps put the engine's last frame ahead again, after %.3f s\n",
                            static_cast<double>(now_ns - dry_since_ns) * 1e-9);
                std::fflush(stdout);
                dry_since_ns = 0;
            }
        }
        if (!event) plat_sleep_ms(s->poll_ms);
    }
    if (dry_since_ns != 0) {
        std::printf("render: by AAudio's time stamps nothing had followed the engine's last frame for %.3f s when the "
                    "loop ended\n",
                    static_cast<double>(static_cast<int64_t>(plat_monotonic_100ns()) * 100 - dry_since_ns) * 1e-9);
        std::fflush(stdout);
    }
    latency_summary(s, lat);
    if (end == LOOP_DEVICE_LOST)
        event_write(out->events, out->stream_id, EV_DEVICE_LOST, output_next_index(out), 0, out->session,
                    static_cast<uint64_t>(static_cast<uint32_t>(*code_out)), 0, nullptr);
    return end;
}

// ---- the duplex mode: not on Android yet -------------------------------------------------------------------------

bool audio_same_device(const AndroidAudioStream*, const AndroidAudioStream*) { return false; }

int audio_duplex_loop(AndroidAudioStream*, Output*, std::atomic<int>*, long* code_out, const RenderLoopConfig*,
                      DuplexLink*) {
    *code_out = AAUDIO_ERROR_UNIMPLEMENTED;
    return LOOP_ERROR;
}
