// The engine executable (framework plan, Sections 2, 3 and 7; notes/framework/interfaces.md): it opens one capture
// stream and one render stream from its command line, keeps them running, publishes the control, stream, directory,
// command and results mappings, and executes the commands that clients write into the command ring: tones and the
// generator's other sources on the output, the live oscilloscope and spectrum of the input (published in the results
// mapping), ping and shutdown. Clients (the Python gateway, scripts) read the results and the samples.
//
// Usage: engine --help (the options of the system it runs on; framework_plan.md, Section 179)
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdarg>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <limits>
#include <memory>
#include <string>
#include <cwchar>
#include <thread>
#include <vector>

#include "audio.h"
#include "command_ring.h"
#include "crash_report.h"
#include "device_list.h"
#include "device_rank.h"
#include "engine_dir.h"
#include "engine_host.h"
#include "fft.h"
#include "fra_run.h"
#include "gen_commands.h"
#include "harmonic_sum.h"
#include "harmonics.h"
#include "harmonics_command.h"
#include "input_controls.h"
#include "input_controls_platform.h"
#include "live.h"
#include "passthrough.h"
#include "playback.h"
#include "platform.h"
#include "seqlock.h"
#include "sysfx.h"
#ifdef SCM_ASIO
#include "asio_host.h"
#include "asio_stream.h"
#endif
#if defined(__ANDROID__)
#include "android_reports.h"
#endif

static std::atomic<int> g_stop{0};

// The reply of an input reopen refused because the render thread still held the old input (race_audit.md, RACE-9).
static const char* const kOutputBusy = "The output is busy: try again.";

// A command's debug detail for the console: what was requested and what is allowed when it is refused, what was
// adjusted (clamped to a limit, or replaced by a default) when it is accepted with a change. Appended to a buffer that
// is printed under the command's own line.
static void detailf(char* buf, size_t cap, const char* fmt, ...) {
    const size_t n = std::strlen(buf);
    if (n + 4 >= cap) return;
    if (n > 0) {
        std::strcat(buf, "; ");
    }
    const size_t m = std::strlen(buf);
    va_list ap;
    va_start(ap, fmt);
    std::vsnprintf(buf + m, cap - m, fmt, ap);
    va_end(ap);
}

static void log_status(const char* fmt, ...) {
    unsigned hour = 0, minute = 0, second = 0;
    plat_local_time(&hour, &minute, &second);
    std::printf("[%02u:%02u:%02u] [engine] ", hour, minute, second);
    va_list ap;
    va_start(ap, fmt);
    std::vprintf(fmt, ap);
    va_end(ap);
    std::printf("\n");
    std::fflush(stdout);
}

static const char* command_code_name(uint32_t code) {
    switch (code) {
    case CMD_PING: return "PING";
    case CMD_TONE_SET: return "TONE_SET";
    case CMD_TONE_OFF: return "TONE_OFF";
    case CMD_SCOPE_SET: return "SCOPE_SET";
    case CMD_SCOPE_ARM: return "SCOPE_ARM";
    case CMD_SCOPE_OFF: return "SCOPE_OFF";
    case CMD_SPECTRUM_SET: return "SPECTRUM_SET";
    case CMD_SPECTRUM_CLEAR: return "SPECTRUM_CLEAR";
    case CMD_DELTA_SET: return "DELTA_SET";
    case CMD_SPECTRUM_OFF: return "SPECTRUM_OFF";
    case CMD_SPECTRUM_CROSS: return "SPECTRUM_CROSS";
    case CMD_SPECTRUM_HOLD: return "SPECTRUM_HOLD";
    case CMD_PERSIST_SET: return "PERSIST_SET";
    case CMD_XY_PERSIST_SET: return "XY_PERSIST_SET";
    case CMD_SCOPE_AVERAGE: return "SCOPE_AVERAGE";
    case CMD_SOURCE_SET: return "SOURCE_SET";
    case CMD_SOURCE_OFF: return "SOURCE_OFF";
    case CMD_SOURCE_BURST: return "SOURCE_BURST";
    case CMD_SOURCE_STATUS: return "SOURCE_STATUS";
    case CMD_PASS_SET: return "PASS_SET";
    case CMD_PASS_STATUS: return "PASS_STATUS";
    case CMD_TABLE_LOAD: return "TABLE_LOAD";
    case CMD_STREAM_OPEN: return "STREAM_OPEN";
    case CMD_LOCKIN_SET: return "LOCKIN_SET";
    case CMD_LOCKIN_OFF: return "LOCKIN_OFF";
    case CMD_LOCKIN_AUTOPHASE: return "LOCKIN_AUTOPHASE";
    case CMD_LOCKIN_RESET: return "LOCKIN_RESET";
    case CMD_LOCKIN_RETUNE: return "LOCKIN_RETUNE";
    case CMD_LOCKIN_PHASE: return "LOCKIN_PHASE";
    case CMD_GEN_REFERENCE: return "GEN_REFERENCE";
    case CMD_LOCKIN_STATS: return "LOCKIN_STATS";
    case CMD_COUNTERS_RESET: return "COUNTERS_RESET";
    case CMD_PLL_SET: return "PLL_SET";
    case CMD_PLL_OFF: return "PLL_OFF";
    case CMD_FAST_SET: return "FAST_SET";
    case CMD_FAST_OFF: return "FAST_OFF";
    case CMD_CTL_SET: return "CTL_SET";
    case CMD_CTL_OFF: return "CTL_OFF";
    case CMD_INPUT_REOPEN: return "INPUT_REOPEN";
    case CMD_SYSFX_DISABLE: return "SYSFX_DISABLE";
    case CMD_SYSFX_RESTORE: return "SYSFX_RESTORE";
    case CMD_DEVICES_REFRESH: return "DEVICES_REFRESH";
    case CMD_OUTPUT_REOPEN: return "OUTPUT_REOPEN";
    case CMD_STREAM_LATENCY: return "STREAM_LATENCY";
    case CMD_FRA_START: return "FRA_START";
    case CMD_FRA_CANCEL: return "FRA_CANCEL";
    case CMD_FRA_STATUS: return "FRA_STATUS";
    case CMD_FRA_SWEEP_START: return "FRA_SWEEP_START";
    case CMD_FRA_ALIGN: return "FRA_ALIGN";
    case CMD_RESUME: return "RESUME";
    case CMD_METERS_SET: return "METERS_SET";
    case CMD_METERS_RESET: return "METERS_RESET";
    case CMD_METERS_HARMONICS: return "METERS_HARMONICS";
    case CMD_METERS_PEAKS: return "METERS_PEAKS";
    case CMD_REC_TRIGGER_SET: return "REC_TRIGGER_SET";
    case CMD_REC_TRIGGER_OFF: return "REC_TRIGGER_OFF";
    case CMD_ZOOM_SET: return "ZOOM_SET";
    case CMD_ZOOM_OFF: return "ZOOM_OFF";
    case CMD_ZOOM_AVERAGE: return "ZOOM_AVERAGE";
    case CMD_GEN_MOD_SET: return "GEN_MOD_SET";
    case CMD_FRA_REFINE: return "FRA_REFINE";
    case CMD_FRA_AUTO_LEVEL: return "FRA_AUTO_LEVEL";
    case CMD_CORR_SET: return "CORR_SET";
    case CMD_CORR_ENTRIES: return "CORR_ENTRIES";
    case CMD_CORR_OFF: return "CORR_OFF";
    case CMD_CORR_AVERAGE: return "CORR_AVERAGE";
    case CMD_FILTER_LOAD: return "FILTER_LOAD";
    case CMD_FILTER_APPLY: return "FILTER_APPLY";
    case CMD_FILTER_OFF: return "FILTER_OFF";
    case CMD_FILTER_TAPS: return "FILTER_TAPS";
    case CMD_GEN_FILTER_LOAD: return "GEN_FILTER_LOAD";
    case CMD_GEN_FILTER_TAPS: return "GEN_FILTER_TAPS";
    case CMD_GEN_FILTER_APPLY: return "GEN_FILTER_APPLY";
    case CMD_GEN_FILTER_OFF: return "GEN_FILTER_OFF";
    case CMD_HARMONICS_MEASURE: return "HARMONICS_MEASURE";
    case CMD_INPUT_CONTROLS_REFRESH: return "INPUT_CONTROLS_REFRESH";
    case CMD_INPUT_CONTROL_SET: return "INPUT_CONTROL_SET";
    case CMD_INPUT_ROUTE_SET: return "INPUT_ROUTE_SET";
    case CMD_INPUT_CHANNELS_SET: return "INPUT_CHANNELS_SET";
    case CMD_SHUTDOWN: return "SHUTDOWN";
    default: return "UNKNOWN";
    }
}

static const char* fra_state_name(FraRunState st) {
    switch (st) {
    case FRA_IDLE: return "idle";
    case FRA_ALIGNING: return "aligning";
    case FRA_MEASURING: return "measuring";
    case FRA_ANALYZING: return "analyzing";
    case FRA_COMPLETE: return "complete";
    case FRA_CANCELLED: return "cancelled";
    case FRA_FAILED: return "failed";
    default: return "?";
    }
}

// The FRA's texts in the replies to FRA_START, FRA_SWEEP_START and FRA_STATUS: a reply holds at most 63 characters
// (CommandRecord.reply; interfaces.md, Section 8.3), which the build checks here; fra_run.cpp checks its own.
static constexpr char kFraWaitTrigger[] = "Waiting for external trigger.";
static constexpr char kFraWaitExcitation[] = "Waiting for excitation.";
static constexpr char kFraAligning[] = "Aligning output and input.";
static constexpr char kFraRecording[] = "Recording the response.";
static constexpr char kFraStepping[] = "Measuring stepped sine.";
static constexpr char kFraRefining[] = "Refining the stepped sine.";  // a refinement pass (plan Section 108.10)
static constexpr char kFraAnalyzing[] = "Computing the impulse response.";
// the external mode running free (framework_plan.md, Section 176.9): nothing played, the two inputs averaged
static constexpr char kFraAveraging[] = "Averaging the inputs.";
static_assert(sizeof(kFraAveraging) <= sizeof(CommandRecord::reply) &&
                  sizeof(kFraWaitTrigger) <= sizeof(CommandRecord::reply) &&
                  sizeof(kFraWaitExcitation) <= sizeof(CommandRecord::reply) &&
                  sizeof(kFraAligning) <= sizeof(CommandRecord::reply) &&
                  sizeof(kFraRecording) <= sizeof(CommandRecord::reply) &&
                  sizeof(kFraStepping) <= sizeof(CommandRecord::reply) &&
                  sizeof(kFraRefining) <= sizeof(CommandRecord::reply) &&
                  sizeof(kFraAnalyzing) <= sizeof(CommandRecord::reply),
              "an FRA reply holds at most 63 characters");

constexpr uint32_t kScopePoints = 131072;  // values per channel of a scope result (the gateway asks for 2 per pixel)
constexpr uint32_t kMaxNfft = 524288;      // longest spectrum segment (plan Section 57: both enlarged)
constexpr double kAutoTimeoutS = 0.25;    // auto trigger: an untriggered trace after this long without a trigger

struct Options {
    int capture_device;  // index among active capture endpoints; -1 = default
    int render_device;
    char capture_name[128];  // or a word of a capture endpoint's identifier or name (empty: by index)
    char render_name[128];
    uint32_t rate;           // the rate asked of an endpoint opened in exclusive mode (Hz; 0: the device's default)
    ShareMode capture_share;
    ShareMode render_share;
    WaitMode wait;
    double buffer_ms;
    uint32_t poll_ms;
    double queue_ms;
    double ring_seconds;
    double pilot_search_s;   // FRA: a pilot searched for over the streams' buffering plus this (s; plan Section 89.9)
    double limit_dbfs;
    double ramp_ms;
    double position_tolerance_ms;
    bool no_capture;
    bool no_render;
    bool duplex;  // --duplex: an input of the output's device is served in the output's thread (Section 110.12)
    char asio_driver[64];  // --asio: both streams on this ASIO driver instead of WASAPI (Section 110.18); empty: none
    int32_t asio_size;     // --asio-size: frames per half of its buffer (0: the driver's preferred size)
    ProcessingMode processing;  // shared input: raw (default) or Windows' processing
    uint32_t rt_priority;       // Linux: SCHED_FIFO priority of the stream threads (0: normal scheduling)
    char fftw_wisdom[1024];     // --fftw-wisdom: the FFT wisdom file, "off" (every plan estimated), or empty: the default
    uint32_t instance;          // --instance: this engine's instance, its directory and journal (Section 148); 1 first
    bool help;                  // --help or -h: the help asked for, which ends the engine with exit code 0
};

// The help (--help or -h; an option the engine does not take prints it too, with exit code 2): the options that apply
// on this system alone, each in this system's terms (framework_plan.md, Section 179): WASAPI's endpoints on Windows,
// with ASIO's drivers where the build has ASIO; ALSA's PCMs on Linux; AAudio on Android. The option of the FFT wisdom
// shows only where the FFT library measures its plans (FFTW), as the library says (fft_backend_measures).
static const char* const kHelpDevices =
    "usage: engine [options]\n"
    "Opens the audio input and output, keeps them running, and serves the gateway, the recorder and scripts through\n"
    "shared memory (notes/framework/interfaces.md). Ctrl+C stops it.\n"
#if defined(_WIN32)
    "  --capture-device D   capture endpoint: a word of its name or identifier, such as E2x2, or its index among\n"
    "                       the active capture endpoints, from 0 (default: Windows' default endpoint)\n"
    "  --render-device D    render endpoint, as --capture-device (default: Windows' default endpoint)\n"
    "  --capture-shared     capture in shared mode, through Windows' audio engine beside other programs (default:\n"
    "                       exclusive mode, the endpoint for the engine alone)\n"
    "  --render-shared      render in shared mode, as --capture-shared\n"
#elif defined(__ANDROID__)
    "  --capture-device D   input device: a word of its name, its AAudio id, or its index in the device list, from\n"
    "                       0 (default: the default input, which follows Android's routing); a program run from\n"
    "                       adb's shell lists the default alone, since only the app can report the others\n"
    "  --render-device D    output device, as --capture-device (default: the default output)\n"
    "  --capture-shared     capture in AAudio's shared mode (default: exclusive mode, AAudio's MMAP path, which\n"
    "                       falls back to shared mode where the phone does not grant it)\n"
    "  --render-shared      render in AAudio's shared mode, as --capture-shared\n"
#else
    "  --capture-device D   capture PCM for exclusive mode: a word of a card PCM's identifier or name, such as E2x2\n"
    "                       for hw:CARD=E2x2,DEV=0, or its index in the device list, from 0 (default: the first\n"
    "                       card's PCM)\n"
    "  --render-device D    render PCM, as --capture-device\n"
    "  --capture-shared     capture through the PCM \"default\", which the sound server (PipeWire or PulseAudio)\n"
    "                       usually serves, beside other programs (default: exclusive mode, a card's PCM for the\n"
    "                       engine alone)\n"
    "  --render-shared      render through the PCM \"default\", as --capture-shared\n"
#endif
    "  --capture-exclusive | --render-exclusive  exclusive mode again (the default; overrides a shared option)\n";

static const char* const kHelpTiming =
#if defined(_WIN32)
    "  --rate HZ            the rate asked of an endpoint in exclusive mode, 8000 to 768000 (default: the\n"
    "                       endpoint's mix rate, which Windows' sound settings set as its default format)\n"
#elif defined(__ANDROID__)
    "  --rate HZ            the rate asked of AAudio, 8000 to 768000 (default: the device's own)\n"
#else
    "  --rate HZ            the rate asked of the PCM, 8000 to 768000: exactly in exclusive mode, the nearest the\n"
    "                       sound server takes in shared mode (default 48 kHz, or the nearest the PCM takes)\n"
#endif
    "  --event | --timer    event-driven or timer-driven waiting (default timer-driven)\n"
#if defined(_WIN32)
    "  --duplex             with --event and exclusive streams of one device: serve the input and the output in\n"
    "                       one thread, the input first when both are ready\n"
#elif !defined(__ANDROID__)
    "  --duplex             with --event and exclusive streams of one card's PCMs: serve the input and the output\n"
    "                       in one thread, the input first when both are ready\n"
#endif
#if defined(SCM_ASIO)
    "  --asio NAME          start with both streams on the ASIO driver NAME instead of WASAPI, with every channel\n"
    "                       of it, the driver's callback feeding both (a page's device list names the drivers);\n"
    "                       --rate sets its rate (default: the driver's); the device options and the modes do not\n"
    "                       apply; a page's Settings can change it\n"
    "  --asio-size N        frames per half of an ASIO driver's buffer (default: its preferred size)\n"
#endif
#if defined(_WIN32)
    "  --buffer-ms B        buffer duration (default 200 ms timer-driven; event-driven, the device's period); a\n"
    "                       page's Settings can change it for each direction\n"
#else
    "  --buffer-ms B        buffer duration timer-driven (default 200 ms); event-driven, the period, of which the\n"
    "                       buffer holds four for an input and three for an output (default 10 ms); a page's\n"
    "                       Settings can change it for each direction\n"
#endif
    "  --poll-ms P          poll interval in timer-driven mode (default 2)\n"
    "  --queue-ms Q         frames kept queued ahead of the output (default 100 ms)\n"
    "  --ring-seconds T     the length of the input's and the output's rings in shared memory, which the gateway\n"
    "                       and the recorder read (default 10)\n"
    "  --pilot-search-s S   FRA: a stepped run's and Align delay's pilot searched for over the streams' buffering\n"
    "                       plus S seconds, as far as the input ring holds it after the pilot (default 0.5; a\n"
    "                       smaller S searches 0.5); larger for a long path, such as through a wireless link\n"
    "  --limit-dbfs L       output level limit (default 0 dBFS, full scale; lower it to protect a load)\n"
    "  --ramp-ms R          ramps of tone and source starts, stops and level changes (default 10)\n"
#if defined(_WIN32)
    "  --processing raw|default  shared input: bypass Windows' processing (raw, the default) or keep it\n"
#elif defined(__ANDROID__)
    "  --processing raw|default  the input's preset: unprocessed (raw, the default) or Android's for voice\n"
    "                       recognition (default)\n"
    "  --rt-priority P      SCHED_FIFO priority asked for the stream threads, 1 to 99 (default 80; 0: normal);\n"
    "                       Android refuses it to a program's own threads, which then take niceness -19, its\n"
    "                       urgent audio priority, and the engine says which they got\n"
#else
    "  --rt-priority P      SCHED_FIFO priority of the stream threads, 1 to 99 (default 80; 0: normal scheduling);\n"
    "                       a refused priority leaves them at normal priority, and the engine says so\n"
#endif
    ;

static const char* const kHelpWisdom =
    "  --fftw-wisdom FILE|off  the file of FFTW's measured plans, which the launcher fills before it starts the\n"
#if defined(_WIN32)
    "                       engine and the gateway reads too (default: fftw-wisdom.txt in\n"
    "                       %LOCALAPPDATA%\\soundcard-engine); a length it lacks is estimated; off: every plan\n"
    "                       estimated, no file\n";
#else
    "                       engine and the gateway reads too (default: ~/.cache/soundcard-engine/fftw-wisdom.txt,\n"
    "                       or under $XDG_CACHE_HOME when that is set); a length it lacks is estimated; off: every\n"
    "                       plan estimated, no file\n";
#endif

static const char* const kHelpInstance =
    "  --instance K         this engine's instance of the program, 1 to 100 (default 1); from 2 on its directory\n"
#if defined(_WIN32)
    "                       is Local\\scm-engine-K and its journal of the endpoints' enhancements\n"
    "                       sysfx_journal-K.txt; the launcher sets it\n"
#elif defined(__ANDROID__)
    "                       is /scm-<uid>-engine-K, which a gateway's --instance K names\n"
#else
    "                       is /scm-<uid>-engine-K; the launcher sets it\n"
#endif
    "  --no-capture | --no-render  run without an input, or without an output (not both)\n"
    "  --help, -h           this text\n"
    "Options in the environment variable SCM_ENGINE_ARGS, separated by spaces, follow the command line's and\n"
    "override them.\n";

static void usage() {
    std::fputs(kHelpDevices, stdout);
    std::fputs(kHelpTiming, stdout);
    if (fft_backend_measures()) std::fputs(kHelpWisdom, stdout);
    std::fputs(kHelpInstance, stdout);
}

// A device option's value: an index among the direction's endpoints (a whole number), or else a word that an
// endpoint's identifier or name contains (device_id_at).
static void device_option(const char* v, int* index, char* name, size_t n) {
    char* end = nullptr;
    const long k = std::strtol(v, &end, 10);
    if (end != v && *end == 0) {
        *index = static_cast<int>(k);
        name[0] = 0;
    } else {
        *index = -1;
        std::snprintf(name, n, "%s", v);
    }
}

// A number option's value as std::strtod reads it (text that is not a number reads 0, as std::atof read it); false,
// with a line naming the option, when the value would break the engine: not finite, or outside [lo, hi], beyond which
// its arithmetic overflows, casts a negative to an unsigned type, or loops (the user's rule: only the crash cases are
// refused here; every other value is the application's to judge).
static bool number_option(const char* option, const char* text, double lo, double hi, const char* why, double* v) {
    *v = std::strtod(text, nullptr);
    if (std::isfinite(*v) && *v >= lo && *v <= hi) return true;
    std::printf("%s %s: the value must be a finite number from %g to %g (%s)\n", option, text, lo, hi, why);
    return false;
}

static bool parse(int argc, char** argv, Options* o) {
    std::memset(o, 0, sizeof(*o));
    o->capture_device = -1;
    o->render_device = -1;
    o->capture_share = SHARE_EXCLUSIVE;
    o->render_share = SHARE_EXCLUSIVE;
    o->wait = WAIT_TIMER;
    o->poll_ms = 2;
    o->queue_ms = 100;
    o->ring_seconds = 10;
    o->pilot_search_s = 0.5;  // the streams' buffering plus 0.5 s, the impulse methods' slack (plan Section 89.9)
    o->limit_dbfs = 0;  // full scale: no limit below it unless the user asks for one (framework_plan.md, Table 18)
    o->ramp_ms = 10;
    o->position_tolerance_ms = 1;
    o->rt_priority = 80;
    o->instance = 1;
    for (int i = 1; i < argc; ++i) {
        const char* a = argv[i];
        bool has_value = i + 1 < argc;
        if (!std::strcmp(a, "--help") || !std::strcmp(a, "-h")) {
            o->help = true;
            return false;
        }
        else if (!std::strcmp(a, "--capture-shared")) o->capture_share = SHARE_SHARED;
        else if (!std::strcmp(a, "--render-shared")) o->render_share = SHARE_SHARED;
        else if (!std::strcmp(a, "--capture-exclusive")) o->capture_share = SHARE_EXCLUSIVE;
        else if (!std::strcmp(a, "--render-exclusive")) o->render_share = SHARE_EXCLUSIVE;
        else if (!std::strcmp(a, "--event")) o->wait = WAIT_EVENT;
        else if (!std::strcmp(a, "--timer")) o->wait = WAIT_TIMER;
        else if (!std::strcmp(a, "--duplex")) o->duplex = true;
        else if (!std::strcmp(a, "--no-capture")) o->no_capture = true;
        else if (!std::strcmp(a, "--no-render")) o->no_render = true;
        else if (!has_value) return false;
        else if (!std::strcmp(a, "--capture-device"))
            device_option(argv[++i], &o->capture_device, o->capture_name, sizeof(o->capture_name));
        else if (!std::strcmp(a, "--render-device"))
            device_option(argv[++i], &o->render_device, o->render_name, sizeof(o->render_name));
        else if (!std::strcmp(a, "--rate")) {
            char* end = nullptr;
            const char* text = argv[++i];
            const double v = std::strtod(text, &end);
            if (end == text || *end || !(v >= 8000 && v <= 768000) || v != std::floor(v)) return false;
            o->rate = static_cast<uint32_t>(std::llround(v));
        }
        else if (!std::strcmp(a, "--buffer-ms")) {
            if (!number_option(a, argv[++i], 0.0, 1e9, "its count of 100 ns is a 64-bit integer", &o->buffer_ms))
                return false;
        }
        else if (!std::strcmp(a, "--poll-ms")) {
            double v = 0.0;
            if (!number_option(a, argv[++i], 0.0, 2147483647.0, "the timer's period is a 32-bit integer", &v))
                return false;
            o->poll_ms = static_cast<uint32_t>(v);  // whole milliseconds, as std::atoi read them
        }
        else if (!std::strcmp(a, "--queue-ms")) {
            if (!number_option(a, argv[++i], 0.0, 1e9, "its frame count is a 64-bit integer", &o->queue_ms))
                return false;
        }
        else if (!std::strcmp(a, "--ring-seconds")) {
            if (!number_option(a, argv[++i], 0.0, 1e9, "the ring's frames are rounded up to a power of two in 64 bits",
                               &o->ring_seconds))
                return false;
        }
        else if (!std::strcmp(a, "--pilot-search-s") && has_value) {
            if (!number_option(a, argv[++i], 0.0, 1e6, "its frame count is a 64-bit integer at up to 768 kHz",
                               &o->pilot_search_s))
                return false;
        }
        else if (!std::strcmp(a, "--limit-dbfs")) o->limit_dbfs = std::atof(argv[++i]);
        else if (!std::strcmp(a, "--ramp-ms")) {
            if (!number_option(a, argv[++i], 0.0, 5e6, "its frame count is a 32-bit integer at up to 768 kHz",
                               &o->ramp_ms))
                return false;
        }
        else if (!std::strcmp(a, "--rt-priority")) {
            const double v = std::strtod(argv[++i], nullptr);  // not std::atoi: undefined on overflow
            if (!(v >= 0 && v <= 99)) return false;
            o->rt_priority = static_cast<uint32_t>(v);
        }
        else if (!std::strcmp(a, "--fftw-wisdom") && has_value)
            std::snprintf(o->fftw_wisdom, sizeof(o->fftw_wisdom), "%s", argv[++i]);
        else if (!std::strcmp(a, "--instance") && has_value) {
            double v = 0.0;  // which instance of the program this engine is (framework_plan.md, Section 148)
            if (!number_option(a, argv[++i], 1.0, kMaxInstance, "the instance, a whole number", &v)) return false;
            if (v != std::floor(v)) {
                std::printf("--instance %s: the instance must be a whole number\n", argv[i]);
                return false;
            }
            o->instance = static_cast<uint32_t>(v);
        }
        else if (!std::strcmp(a, "--asio"))
            std::snprintf(o->asio_driver, sizeof(o->asio_driver), "%s", argv[++i]);
        else if (!std::strcmp(a, "--asio-size")) {
            double v = 0.0;
            if (!number_option(a, argv[++i], 0.0, 1048576.0, "frames per half of the driver's buffer", &v)) return false;
            o->asio_size = static_cast<int32_t>(v);
        }
        else if (!std::strcmp(a, "--processing")) {
            const char* m = argv[++i];
            if (!std::strcmp(m, "raw")) o->processing = PROC_RAW;
            else if (!std::strcmp(m, "default")) o->processing = PROC_DEFAULT;
            else return false;
        }
        else return false;
    }
    return !(o->no_capture && o->no_render);
}

// The identifier of the index-th active endpoint of a direction (the command line's --capture-device and
// --render-device); an empty identifier for index -1, the default endpoint.
// With a word instead of an index (the device options' name), the first endpoint whose identifier or name contains
// it, letters of either case alike, other than the direction's default (on Linux PipeWire's): "E2x2" finds
// hw:CARD=E2x2,DEV=0.
static bool lower_contains(const char* text, const char* word) {
    const size_t nt = std::strlen(text), nw = std::strlen(word);
    auto low = [](char c) { return c >= 'A' && c <= 'Z' ? static_cast<char>(c - 'A' + 'a') : c; };
    for (size_t i = 0; nw > 0 && i + nw <= nt; ++i) {
        size_t k = 0;
        while (k < nw && low(text[i + k]) == low(word[k])) ++k;
        if (k == nw) return true;
    }
    return false;
}

static bool device_id_at(bool render, int index, const char* name, wchar_t* id, size_t n, char* err, size_t errlen) {
    id[0] = 0;
    if (name != nullptr && name[0] != 0) {
        std::vector<DeviceInfo> devs(32);
        const int count = audio_list(!render, devs.data(), static_cast<int>(devs.size()), err, errlen);
        for (int i = 0; i < count; ++i) {
            char ident[256];
            plat_wide_to_utf8(devs[i].id, ident, sizeof(ident));
            if (devs[i].is_default && std::strcmp(ident, "default") == 0) continue;
            if (lower_contains(ident, name) || lower_contains(devs[i].name, name)) {
                std::wcsncpy(id, devs[i].id, n - 1);
                id[n - 1] = 0;
                return true;
            }
        }
        std::snprintf(err, errlen, "no %s endpoint's identifier or name contains \"%s\" (found %d)",
                      render ? "render" : "capture", name, count < 0 ? 0 : count);
        return false;
    }
    if (index < 0) return true;
    std::vector<DeviceInfo> devs(32);
    int count = audio_list(!render, devs.data(), static_cast<int>(devs.size()), err, errlen);
    if (index >= count) {
        std::snprintf(err, errlen, "no %s endpoint %d (found %d)", render ? "render" : "capture", index, count);
        return false;
    }
    std::wcsncpy(id, devs[index].id, n - 1);
    id[n - 1] = 0;
    return true;
}

// The endpoint identifier in a command's text field (UTF-8); false if the field is empty.
static bool device_id_of_text(const char* text, size_t len, wchar_t* id, size_t n) {
    char buf[128];
    const size_t k = len < sizeof(buf) - 1 ? len : sizeof(buf) - 1;
    std::memcpy(buf, text, k);
    buf[k] = 0;
    if (buf[0] == 0) return false;
    return plat_utf8_to_wide(buf, id, n);
}

#ifdef SCM_ASIO
// The ASIO driver a command's text names: "asio:" and the driver's name, as the device list gives it (framework_plan.md,
// Section 110.19); false if the text names none.
static bool asio_name_of_text(const char* text, size_t len, char* name, size_t n) {
    char buf[128];
    const size_t k = len < sizeof(buf) - 1 ? len : sizeof(buf) - 1;
    std::memcpy(buf, text, k);
    buf[k] = 0;
    if (std::strncmp(buf, "asio:", 5) != 0 || buf[5] == 0) return false;
    std::snprintf(name, n, "%s", buf + 5);
    return true;
}
#endif

// The rate each direction asks of an endpoint opened in exclusive mode (Hz; 0: the device's default, 48 kHz on Linux,
// the mix rate on Windows): from --rate at the start, then as codes 60 and 64 set it (interfaces.md, Section 5).
// Index 0 the input, 1 the output; shared mode always takes the shared rate.
static uint32_t g_rate_req[2] = {0, 0};
// The buffer each direction asks (ms; 0: the mode's default, Table 268 of the plan): from --buffer-ms at the start,
// then as codes 60 and 64 set it in args[1] (framework_plan.md, Section 110.19, D6). Index 0 the input, 1 the output.
static double g_buffer_req[2] = {0.0, 0.0};
// Shared streams in AAudio's low-latency performance mode, for both directions (code 101, the Settings dialog's
// checkbox; on by default, the user's choice); the other systems ignore it (StreamConfig).
static bool g_low_latency_req = true;

// Open a stream on an endpoint (null or empty: the default endpoint of the direction).
static bool open_stream(AudioStream* ws, bool render, const wchar_t* id, ShareMode share, ProcessingMode processing,
                        const Options& o, char* err, size_t errlen) {
    StreamConfig sc = {};
    sc.device_id = (id != nullptr && id[0] != 0) ? id : nullptr;
    sc.rate = share == SHARE_EXCLUSIVE ? g_rate_req[render ? 1 : 0] : 0;
    sc.share = share;
    sc.wait = o.wait;
    sc.buffer_100ns = static_cast<uint64_t>(g_buffer_req[render ? 1 : 0] * 1e4);
    sc.poll_ms = o.poll_ms;
    sc.render = render;
    sc.processing = processing;
    sc.rt_priority = o.rt_priority;
    sc.low_latency = g_low_latency_req;
    return audio_open(ws, &sc, err, errlen) == 0;
}

static void print_stream(const char* what, const AudioStream& ws) {
    std::printf("%s: %s\n  %s mode, %s, %s, %u Hz, %u channels; buffer %u frames = %.3f ms\n", what, ws.name,
                ws.share == SHARE_EXCLUSIVE ? "exclusive" : "shared",
                ws.wait == WAIT_EVENT ? "event-driven" : "timer-driven", format_name(ws.format), ws.rate, ws.channels,
                ws.buffer_frames, ws.buffer_100ns / 1e4);
}

static bool asio_mode();  // below, with the ASIO stream

static void set_status(StreamStatus* st, const AudioStream& ws) {
    std::snprintf(st->device_name, sizeof(st->device_name), "%s", ws.name);
    plat_wide_to_utf8(ws.id, st->device_id, sizeof(st->device_id));
    st->share_mode = ws.share;
    st->wait_mode = ws.wait;
    st->buffer_frames = ws.buffer_frames;
    st->period_100ns = ws.period_100ns;
    // the buffer asked of the direction (g_buffer_req), in microseconds up to the field's largest value; 0 on ASIO
    const double asked_us = asio_mode() ? 0.0 : g_buffer_req[ws.render ? 1 : 0] * 1e3;
    st->buffer_asked_us = asked_us >= 4294967295.0 ? 4294967295u : static_cast<uint32_t>(std::llround(asked_us));
#ifdef __ANDROID__
    st->low_latency_asked = g_low_latency_req ? 1u : 0u;  // code 101 (shm_layout.h)
#endif
}

// The processing state of an input (interfaces.md Section 17).
static void set_processing(StreamStatus* st, const AudioStream& ws, ProcessingMode mode, bool sysfx_held) {
    st->raw_supported = ws.raw_supported;
    st->raw_active = ws.raw_active;
    st->effects_known = ws.effects_known;
    st->effects_on = ws.effects_on;
    st->effects_fixed = ws.effects_fixed;
    st->effects_switched_off = ws.effects_switched_off;
    int32_t v = -1;
    char e[128];
    st->sysfx_value = sysfx_get(ws.id, &v, e, sizeof(e)) == 0 ? v : -1;
    st->sysfx_changed = sysfx_held ? 1u : 0u;
    st->processing_mode = mode;
}

// Windows' volume settings of a stream's endpoint (interfaces.md Section 22.1): read into the stream status once a
// second, with the event EV_VOLUME_CHANGED when the level or the mute changed since the last reading.
struct VolumeSeen {
    bool valid = false;
    bool mute = false;
    double db = 0.0;
};

static void poll_volume(StreamStatus* st, AudioStream* ws, VolumeSeen* seen, EventRing* events, uint32_t slot,
                        uint64_t index) {
    VolumeReading v;
    if (!audio_volume_read(ws, &v)) {
        st->volume_known = 0;
        seen->valid = false;
        return;
    }
    st->volume_known = 1;
    st->volume_mute = v.mute ? 1u : 0u;
    st->volume_hardware = v.hardware ? 1u : 0u;
    st->volume_db = v.db;
    st->volume_scalar = v.scalar;
    if (seen->valid && (v.mute != seen->mute || std::fabs(v.db - seen->db) > 1e-3)) {
        st->volume_changes += 1;
        event_write(events, slot, EV_VOLUME_CHANGED, index, 0, 0, v.mute ? 1u : 0u,
                    static_cast<uint64_t>(static_cast<int64_t>(std::llround(v.db * 1000.0))), nullptr);
    }
    seen->valid = true;
    seen->mute = v.mute;
    seen->db = v.db;
}

static uint64_t now_ms() {
    return static_cast<uint64_t>(
        std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now().time_since_epoch())
            .count());
}

static bool process_alive(uint32_t pid) { return plat_process_alive(pid); }

static void reply(CommandRecord* r, int32_t code, const char* text) {
    r->result_code = code;
    std::snprintf(r->reply, sizeof(r->reply), "%s", text);
}

static uint64_t frames_of(double seconds, double fs) {
    return seconds > 0.0 ? static_cast<uint64_t>(std::llround(seconds * fs)) : 0;
}

// The oscilloscope's settings as the last SCOPE_SET gave them, kept so that the generator trigger can be set again
// when its tone or the offset Delta changes.
struct ScopeKeep {
    bool set;
    LiveScopeSettings s;
    uint32_t tone;            // generator trigger: the tone number
    uint64_t tone_index0, tone_phase0, tone_step;  // the tone's reference the trigger was set with
};

// Write a tone's reference (step 0: no tone) into the generator trigger and its keep.
static void take_generator_reference(TriggerConfig* tc, ScopeKeep* keep, uint64_t i0, uint64_t p0, uint64_t st,
                                     double delta) {
    tc->ref_index0 = i0;
    tc->ref_phase0 = p0;
    tc->ref_step = st;
    tc->ref_delta = delta;
    keep->tone_index0 = i0;
    keep->tone_phase0 = p0;
    keep->tone_step = st;
}

// Fill the generator trigger's reference from the tone's published phase. False if the tone does not play.
static bool fill_generator_reference(GenCommandQueue* q, uint32_t tone, double delta, TriggerConfig* tc,
                                     ScopeKeep* keep) {
    uint64_t i0 = 0, p0 = 0, st = 0;
    const bool playing = q != nullptr && gen_commands_tone_reference(q, tone, &i0, &p0, &st);
    take_generator_reference(tc, keep, i0, p0, playing ? st : 0, delta);  // 0: no tone, so no trigger (auto mode
                                                                          // then shows untriggered traces)
    tc->prev_index0 = tc->prev_phase0 = tc->prev_step = 0;  // the grid holds throughout (RACE-8)
    tc->prev_delta = 0.0;
    tc->switch_index = 0.0;
    return playing;
}

// The tone's new grid, from output index i0 (its change, or its stop) on: it reaches the input at i0 + Delta, and the
// input frames before that still carry the tone as it was, so the grid before the change is kept for them
// (race_audit.md, RACE-8).
static void switch_generator_reference(TriggerConfig* tc, ScopeKeep* keep, uint64_t i0, uint64_t p0, uint64_t st,
                                      double delta) {
    tc->prev_index0 = tc->ref_index0;
    tc->prev_phase0 = tc->ref_phase0;
    tc->prev_step = tc->ref_step;
    tc->prev_delta = tc->ref_delta;
    take_generator_reference(tc, keep, i0, p0, st, delta);
    tc->switch_index = static_cast<double>(i0) + delta;
}

// Whether a tone's reference (i0, p0, st) lies on the grid the trigger was set with: the same step and the same phase
// at output index 0. A change of level alone republishes the reference at a new index on the same grid, and must not
// disturb the trigger (race_audit.md, RACE-2).
static bool same_grid(const ScopeKeep& k, uint64_t i0, uint64_t p0, uint64_t st) {
    if (st != k.tone_step) return false;
    return st == 0 || p0 - st * i0 == k.tone_phase0 - k.tone_step * k.tone_index0;
}

// The trigger of codes 30 and 83, as both pack it (command_ring.h): iargs[0] the kind (type, slope, condition,
// negative), iargs[1] the channel, args[2] the level, args[3] the hysteresis (clipped at 0), args[6] and args[7] the
// window's low and high (FS) or the pulse's shortest and longest width (s, here in frames). The caller checks the kind
// and the channel, and fills the generator trigger's reference.
static void trigger_from_command(const CommandRecord* r, double fs, TriggerConfig* tc) {
    const uint64_t code = static_cast<uint64_t>(r->iargs[0]);
    const uint32_t sub = (code >> 24) & 0xFF;
    tc->type = static_cast<TriggerType>(code & 0xFF);
    tc->channel = static_cast<uint32_t>(r->iargs[1]);
    tc->slope = static_cast<TriggerSlope>((code >> 8) & 0xFF);
    tc->level = r->args[2];
    tc->hysteresis = r->args[3] > 0.0 ? r->args[3] : 0.0;
    tc->low = r->args[6];
    tc->high = r->args[7];
    tc->window_when = static_cast<WindowWhen>(sub & 1);
    tc->pulse = static_cast<PulseCondition>(sub);
    tc->negative = (code >> 32) & 1;
    tc->width_min = r->args[6] * fs;
    tc->width_max = r->args[7] * fs;
}

// The recording trigger's settings as the last REC_TRIGGER_SET gave them (recording.md, Section 7), kept as the scope's
// are: its generator trigger follows the tone and the offset Delta, and a reopened input gets it again.
struct RecTrigKeep {
    ScopeKeep k;          // k.set, k.s.scope.trigger (the trigger), k.tone and the tone's reference, as for the scope
    uint64_t min_gap;     // frames
    uint64_t generation;  // settings given so far; each setting, and each reopen of the input, counts one
};

// A demodulator's settings as the last LOCKIN_SET gave them, kept so that a generator reference follows its tone.
struct LockinKeep {
    bool set;
    DemodConfig c;
    uint32_t tone;  // REF_GENERATOR: the tone number
};

// Give the bank a new lock-in stream whenever its output rate changes (interfaces.md, Section 16.2).
static void lockin_stream_follow(EngineHost* host, Live* live, uint32_t* stream_rate) {
    const uint32_t rate = static_cast<uint32_t>(std::llround(lockin_rate(live_lockin(live))));
    if (rate == *stream_rate) return;
    char err[160];
    StreamViews* v = host_create_lockin_stream(host, rate, 60.0, err, sizeof(err));
    if (v == nullptr) {
        std::printf("lock-in stream: %s\n", err);
        return;
    }
    live_lockin_stream(live, v, host->lockin_map.name, host->lockin_generation);
    *stream_rate = rate;
}

// The input: its stream, slot, thread and stop flag, so that it can be reopened in another mode while the output runs.
struct Input {
    AudioStream ws;
    int slot;
    std::thread thread;
    std::atomic<int> stop{0};
    std::atomic<int> end{-1};
    long hr;
    ShareMode share;
    ProcessingMode processing;
    bool attached = false;  // served by the render thread's duplex loop instead of a thread of its own
};

// The duplex mode (framework_plan.md, Section 110.12; stream_types.h, DuplexLink): with --duplex, the render thread runs
// the duplex loop on an exclusive, event-driven render stream, and an exclusive, event-driven input of the same device
// at the same rate attaches to it instead of running a capture thread of its own. Each direction still opens, closes
// and reopens on its own: an input closing detaches first, and an output closing hands its input back to a thread of
// the input's own, so that neither reopening stops the other direction.
static DuplexLink g_duplex;
static AudioStream* g_duplex_render = nullptr;  // the render stream of the duplex loop that runs, for the checks below

// Why an input cannot join the duplex loop that runs; null when it can.
static const char* duplex_refusal(const Input* in) {
    const AudioStream* r = g_duplex_render;
    if (!kAudioDuplex) return "not built for this system yet";
    if (r == nullptr || g_duplex.running.load(std::memory_order_acquire) == 0) return "no duplex loop runs";
    if (in->slot < 0) return "no input is open";
    if (in->ws.share != SHARE_EXCLUSIVE || in->ws.wait != WAIT_EVENT) return "the input is not exclusive and event-driven";
    if (in->ws.rate != r->rate) return "the input's rate differs from the output's";
    if (!audio_same_device(&in->ws, r)) return "the input and the output are not endpoints of one device";
    return nullptr;
}

// Post a request to the duplex loop and wait until it is served, or until the loop has ended. The loop wakes at least
// every kDuplexPollMs, so the wait is short; while it lasts, a line every second says so. Returns true if the loop
// served the request with success.
static bool duplex_request(int op, Input* in, EngineHost* host) {
    if (g_duplex.running.load(std::memory_order_acquire) == 0) return false;
    g_duplex.op = op;
    g_duplex.stream = op == DUPLEX_ATTACH ? static_cast<void*>(&in->ws) : nullptr;
    g_duplex.ingest = op == DUPLEX_ATTACH ? &host->slots[in->slot].ingest : nullptr;
    g_duplex.end = &in->end;
    g_duplex.code = &in->hr;
    g_duplex.result = -1;
    const uint64_t seq = g_duplex.req_seq.load(std::memory_order_relaxed) + 1;
    g_duplex.req_seq.store(seq, std::memory_order_release);
    for (uint64_t waited = 0;; ++waited) {
        if (g_duplex.ack_seq.load(std::memory_order_acquire) == seq) return g_duplex.result == 0;
        if (g_duplex.running.load(std::memory_order_acquire) == 0) return false;  // ended: it serves no input now
        if (waited > 0 && waited % 1000 == 0)
            std::printf("duplex: still waiting for the output's thread to %s the input\n",
                        op == DUPLEX_ATTACH ? "take" : "release");
        plat_sleep_ms(1);
    }
}

// The fast demodulators and the controller (feedback.h): made once, before the streams, so that every reopened stream
// is handed the same ones.
static FastLockin* g_fast = nullptr;
static Controller* g_ctl = nullptr;
// The pass-through (passthrough.h): made once, handed to every render stream; its input is the input stream's slot.
static PassThrough* g_pass = nullptr;
// The input's channel mapping (interfaces.md, Section 28.5): kept for the engine's run, handed to every input opened.
static uint32_t g_channel_map = CHMAP_LR;

// --asio (framework_plan.md, Section 110.18): the input and the output run on one ASIO driver instead of WASAPI. The
// driver's callback feeds both slots (asio_stream.h), so neither has a thread of its own. The input's and the output's
// stream records then only describe the ASIO stream, with no WASAPI object behind them (asio_describe), so that the
// slots, their status and the rest of the engine take it as they take a WASAPI stream; closing such a record, reading
// its volume and listing its controls do nothing.
#ifdef SCM_ASIO
static AsioControl* g_asio_ctl = nullptr;
static AsioStream* g_asio = nullptr;
#endif

static bool asio_mode() {
#ifdef SCM_ASIO
    return g_asio != nullptr;
#else
    return false;
#endif
}

// Whether the ASIO driver runs, so that its callback renders the output and may hold the pass-through's input. The
// flag is set and cleared on the control thread inside the synchronous calls that start and stop the driver, so the
// main thread reads it after them (framework_plan.md, Section 160.6).
static bool asio_serving() {
#ifdef SCM_ASIO
    return g_asio != nullptr && g_asio->running;
#else
    return false;
#endif
}

#ifdef SCM_ASIO
// The stream record of the ASIO stream's input or output side. The input's format is what the core hands the ingest
// (asio_core.h); the output's, a full-scale 32-bit word unless every output takes floats, is only reported.
static void asio_describe(AudioStream* ws, bool render) {
    const AsioStream& s = *g_asio;
    *ws = AudioStream{};
    ws->render = render;
    ws->share = SHARE_EXCLUSIVE;
    ws->wait = WAIT_EVENT;
    bool all_float = s.core.outputs > 0;
    for (int32_t t : s.core.out_types) all_float = all_float && (t == ASIO_T_FLOAT32LSB || t == ASIO_T_FLOAT64LSB);
    ws->format = render ? (all_float ? FMT_F32 : FMT_I32) : s.core.ingest_format;
    ws->rate = static_cast<uint32_t>(std::lround(s.rate));
    ws->channels = render ? s.core.outputs : s.core.inputs;
    ws->valid_bits = 32;
    ws->buffer_frames = static_cast<uint32_t>(s.size);
    ws->period_100ns = static_cast<uint64_t>(std::llround(s.size * 1e7 / s.rate));
    ws->buffer_100ns = 2 * ws->period_100ns;
    // "ASIO: " and the driver's name in the registry, as the pages' device lists show the driver (Section 110.19)
    std::snprintf(ws->name, sizeof(ws->name), "ASIO: %s", s.driver);
    char id[sizeof(ws->id) / sizeof(ws->id[0])];
    std::snprintf(id, sizeof(id), "asio:%s", s.driver);
    plat_utf8_to_wide(id, ws->id, sizeof(ws->id) / sizeof(ws->id[0]));
}

// Start the driver feeding the input's and the output's slots (either may be closed), or stop it: no callback runs
// after the stop returns. Both run on the ASIO control thread, as every call to the driver does.
static bool asio_run(EngineHost* host, int in_slot, int out_slot, char* err, size_t errlen) {
    Ingest* in = in_slot >= 0 ? &host->slots[in_slot].ingest : nullptr;
    Output* out = out_slot >= 0 ? &host->slots[out_slot].output : nullptr;
    bool ok = false;
    g_asio_ctl->run([&] { ok = asio_stream_start(g_asio, in, out, err, errlen); });
    return ok;
}

static void asio_halt() {
    if (g_asio != nullptr) g_asio_ctl->run([] { asio_stream_stop(g_asio); });
}

// The ASIO drivers as entries of the device list (version 2; framework_plan.md, Section 110.19): each driver twice,
// as an input and as an output, under the identifier "asio:" followed by its name in the registry, with its rate, its
// channels, the rates it accepts and its buffer sizes. A driver is described once, by loading it on the control
// thread, and the description is kept: loading a driver while the device streams through WASAPI could disturb that
// stream, so a refresh loads only drivers not described yet (none with load_new false), and none while a driver is
// open, whose own description comes from its open stream, at the rate it runs at, and replaces the kept one. A
// description can change between loads: the E2x2's driver reports as its preferred size the size of the buffers it
// created last (research_records/asio_plan/asio_probe_preferred_size.txt), and its rate is the one it was last set
// to; so the engine writes the drivers' records again after each move onto a driver or off it
// (device_list_set_extra). A driver that cannot be described is listed by its name alone.
static void asio_device_records(AsioControl* ctl, const AsioStream* open,
                                std::vector<std::pair<std::string, AsioDesc>>* described,
                                std::vector<DeviceRecord>* out, bool load_new = true) {
    std::vector<std::string> names;
    ctl->run([&] { names = asio_driver_names(); });
    for (const std::string& name : names) {
        const AsioDesc* d = nullptr;
        if (open != nullptr && name == open->driver) {
            d = &open->desc;
            bool kept = false;
            for (auto& k : *described)
                if (k.first == name) {
                    k.second = open->desc;
                    kept = true;
                }
            if (!kept) described->emplace_back(name, open->desc);
        } else {
            for (const auto& kept : *described)
                if (kept.first == name) d = &kept.second;
            if (d == nullptr && open == nullptr && load_new) {
                AsioDesc fresh;
                bool ok = false;
                char e[256] = {};
                ctl->run([&] {
                    if (asio_load(name.c_str(), ctl->window(), &fresh, e, sizeof(e))) {
                        ok = asio_describe(&fresh, e, sizeof(e));
                        asio_unload();
                    }
                });
                if (ok) {
                    described->emplace_back(name, fresh);
                    d = &described->back().second;
                } else {
                    std::printf("ASIO: the driver \"%s\" could not be described: %s\n", name.c_str(), e);
                }
            }
        }
        for (int dir = 0; dir < 2; ++dir) {
            DeviceRecord r;
            std::memset(&r, 0, sizeof(r));
            r.direction = dir == 0 ? DIR_CAPTURE : DIR_RENDER;
            r.backend = DEVICE_BACKEND_ASIO;
            std::snprintf(r.id, sizeof(r.id), "asio:%s", name.c_str());
            std::snprintf(r.name, sizeof(r.name), "%s", name.c_str());
            if (d != nullptr) {
                r.mix_rate = static_cast<uint32_t>(std::lround(d->rate));
                r.mix_channels = static_cast<uint32_t>(dir == 0 ? d->inputs : d->outputs);
                bool all_float = true;
                for (const AsioChannelDesc& c : d->channels)
                    if (c.input == (dir == 0))
                        all_float = all_float && (c.type == ASIO_T_FLOAT32LSB || c.type == ASIO_T_FLOAT64LSB);
                r.mix_format = all_float ? FMT_F32 : FMT_I32;
                r.exclusive_formats = 1;
                for (double rate : d->rates)
                    for (uint32_t b = 0; b < 8; ++b)
                        if (std::lround(rate) == static_cast<long>(kDeviceRates[b])) r.exclusive_rates |= 1u << b;
                r.asio_min_size = d->min_size;
                r.asio_max_size = d->max_size;
                r.asio_preferred_size = d->preferred_size;
                r.asio_granularity = d->granularity;
            }
            out->push_back(r);
        }
    }
}
#endif

static bool input_open(Input* in, EngineHost* host, const Options& o, const wchar_t* device, ShareMode share,
                       ProcessingMode processing, bool sysfx_held, char* err, size_t errlen) {
    const bool asio = asio_mode();
#ifdef SCM_ASIO
    if (asio) asio_describe(&in->ws, false);
#endif
    if (!asio && !open_stream(&in->ws, false, device, share, processing, o, err, errlen)) return false;
    StreamSizing csz = {};
    csz.sample_rate = in->ws.rate;
    csz.channels = in->ws.channels;
    csz.device_format = in->ws.format;
    csz.largest_write_frames = in->ws.buffer_frames;
    csz.min_packet_frames = in->ws.rate / 1000;
    csz.ring_seconds = o.ring_seconds;
    csz.gap_max_seconds = 2.0;
    // An ASIO driver hands over new frames at the position it names in every half, and its callbacks can come in
    // bursts microseconds apart: positions exact, no half dropped as a repeat, no time rule (asio_core.h).
    csz.position_tolerance_seconds = asio ? 0.0 : o.position_tolerance_ms * 1e-3;
    csz.drop_repeats = !asio;
    // The time rule of ingest.h, with the tolerance of the FFT demo, 5 ms, or half the stream's period where that is
    // longer (framework_plan.md, Sections 159.21 and 159.22): the tolerance must exceed the spread of a path's stamps,
    // which on AAudio's shared input stray by 5 to 7 ms with bursts of 20 ms, and stay below a stale packet, a whole
    // period at least in event-driven mode (Sections 4 and 18).
    csz.time_tolerance_seconds = asio ? 0.0 : std::max(5e-3, 0.5e-7 * static_cast<double>(in->ws.period_100ns));
    in->slot = host_open_capture(host, &csz, err, errlen);
    if (in->slot < 0) {
        audio_close(&in->ws);
        return false;
    }
    fast_restart(g_fast, static_cast<double>(in->ws.rate));  // its capture thread has not started yet
    host->slots[in->slot].ingest.channel_map.store(g_channel_map, std::memory_order_relaxed);
    host->slots[in->slot].ingest.fast = g_fast;  // the fast demodulators run in this stream's capture thread
    in->share = share;
    in->processing = processing;
    StreamStatus* st = host_status(host, in->slot);
    set_status(st, in->ws);
    set_processing(st, in->ws, processing, sysfx_held);
    return true;
}

// The input's own capture thread.
static void input_thread_start(Input* in, EngineHost* host) {
    in->stop.store(0);
    in->end.store(-1);
    if (asio_mode()) {  // the ASIO driver's callback feeds the input (asio_run)
        host_status(host, in->slot)->stream_state = ST_RUNNING;
        return;
    }
    in->thread = std::thread([in, host] {
        plat_thread_begin();
        if (audio_start(&in->ws) != 0) in->end.store(LOOP_ERROR);
        else {
            in->end.store(audio_capture_loop(&in->ws, &host->slots[in->slot].ingest, &in->stop, &in->hr));
            audio_stop(&in->ws);
        }
        plat_thread_end();
    });
    host_status(host, in->slot)->stream_state = ST_RUNNING;
}

// Start the input: in the duplex loop that runs when it may join it (duplex_refusal), else in a thread of its own.
static void input_start(Input* in, EngineHost* host) {
    if (duplex_refusal(in) == nullptr) {
        in->stop.store(0);
        in->end.store(-1);
        if (duplex_request(DUPLEX_ATTACH, in, host)) {
            in->attached = true;
            host_status(host, in->slot)->stream_state = ST_RUNNING;
            std::printf("duplex: the input is served in the output's thread\n");
            return;
        }
        if (in->end.load() >= 0) return;  // the loop could not start it; the watcher in main reports it
        // the duplex loop ended meanwhile: a thread of its own
    }
    input_thread_start(in, host);
}

// Detach the input from the duplex loop, which stops it; a loop that has ended has stopped it already.
static void input_detach(Input* in, EngineHost* host) {
    if (!in->attached) return;
    duplex_request(DUPLEX_DETACH, in, host);
    in->attached = false;
}

static void input_close(Input* in, EngineHost* host) {
    in->stop.store(1);
#ifdef SCM_ASIO
    if (asio_mode()) asio_halt();  // the driver's callback writes into the slot: it stops first
#endif
    input_detach(in, host);
    if (in->thread.joinable()) in->thread.join();
    if (in->slot >= 0) {
        host_status(host, in->slot)->stream_state = ST_CLOSED;
        host_close_stream(host, in->slot);
        audio_close(&in->ws);
        in->slot = -1;
    }
}

// Reopen the input in a mode, on an endpoint (null: the same one); if that fails, reopen it as it was. Returns true if
// the new mode is in use. The caller frees the live processing of the old slot before and sets it up for the new
// slot after (main, reopen_input).
// rate: the exclusive-mode rate to ask from now on (0: the one asked so far); buffer_ms: the buffer to ask from now on
// (ms, 0 the mode's default; negative: the one asked so far); a failed reopen keeps the ones before.
static bool input_reopen(Input* in, EngineHost* host, const Options& o, const wchar_t* device, ShareMode share,
                         ProcessingMode processing, bool sysfx_held, char* err, size_t errlen, uint32_t rate,
                         double buffer_ms = -1.0) {
    const ShareMode old_share = in->share;
    const ProcessingMode old_processing = in->processing;
    const uint32_t old_rate = g_rate_req[0];
    const double old_buffer = g_buffer_req[0];
    wchar_t old_id[256];
    std::wcsncpy(old_id, in->ws.id, 255);
    old_id[255] = 0;
    wchar_t new_id[256];
    std::wcsncpy(new_id, device != nullptr ? device : old_id, 255);
    new_id[255] = 0;
    input_close(in, host);
    if (rate != 0 || std::wcscmp(old_id, new_id) != 0) g_rate_req[0] = rate;
    if (buffer_ms >= 0.0) g_buffer_req[0] = buffer_ms;
    if (input_open(in, host, o, new_id, share, processing, sysfx_held, err, errlen)) {
        input_start(in, host);
        return true;
    }
    g_rate_req[0] = old_rate;  // the input as before, at the rate and the buffer it was asked
    g_buffer_req[0] = old_buffer;
    char err2[128];
    if (input_open(in, host, o, old_id, old_share, old_processing, sysfx_held, err2, sizeof(err2)))
        input_start(in, host);
    return false;
}

// Whether two endpoints are PCM devices of one ALSA card (hw:CARD=<id>,DEV=<n>). A card's capture and playback can be
// held to one rate while both are open: a USB interface whose playback takes its clock from its capture (implicit
// feedback) gives a second stream only the first one's rate. A new rate on such a card therefore reopens both
// directions (codes 60 and 64). Windows' endpoints never compare equal here.
static bool same_card(const wchar_t* a, const wchar_t* b) {
    char x[256], y[256];
    plat_wide_to_utf8(a, x, sizeof(x));
    plat_wide_to_utf8(b, y, sizeof(y));
    if (std::strncmp(x, "hw:CARD=", 8) != 0 || std::strncmp(y, "hw:CARD=", 8) != 0) return false;
    const char* cx = std::strchr(x, ',');
    const char* cy = std::strchr(y, ',');
    const size_t nx = cx != nullptr ? static_cast<size_t>(cx - x) : std::strlen(x);
    const size_t ny = cy != nullptr ? static_cast<size_t>(cy - y) : std::strlen(y);
    return nx == ny && std::strncmp(x, y, nx) == 0;
}

// An environment variable's value, or an empty string (_dupenv_s on Windows, where getenv is deprecated).
static std::string env_value(const char* name) {
#ifdef _WIN32
    char* v = nullptr;
    size_t n = 0;
    if (_dupenv_s(&v, &n, name) != 0 || v == nullptr) return std::string();
    std::string s(v);
    std::free(v);
    return s;
#else
    const char* v = std::getenv(name);
    return v != nullptr ? std::string(v) : std::string();
#endif
}

#if defined(SCM_PROGRAM_LIBRARY)
// The app's Stop (framework_plan.md, Section 159.23): what SIGINT and SIGTERM do from a shell. In an app's process the
// threads that Android started do not block those signals, so the engine's service stops the engine with this call.
extern "C" void scm_engine_stop() { g_stop.store(1); }
#endif

#if defined(SCM_PROGRAM_LIBRARY) && defined(__ANDROID__)
// What only the app's Java side can read (framework_plan.md, Section 159.28; interfaces.md, Section 27.7): the media
// volume on the engine's output and the effects and the silencing of its input, which the app reports once a second
// with these calls, and the AAudio device of the engine's output, on whose type the volume depends (android_reports.h).
extern "C" void scm_engine_report_output_volume(int device_id, int known, int mute, double db, double scalar) {
    android_reports_set_volume(device_id, known != 0, mute != 0, db, scalar);
}
extern "C" void scm_engine_report_input_effects(int known, const char* tags, int silenced) {
    android_reports_set_effects(known != 0, tags, silenced != 0);
}
extern "C" int scm_engine_output_device_id() { return static_cast<int>(android_reports_output_device()); }
// The devices that Android lists for one direction (capture nonzero for the inputs), which only Java can list: one line
// per device, AAudio's id, a tab and the name (framework_plan.md, Section 159.34; android_reports.h).
extern "C" void scm_engine_report_devices(int capture, const char* lines) {
    android_reports_set_devices(capture != 0, lines);
}
#endif

// The program. Android's app loads the engine as a shared library, which has no main, and its engine service calls the
// program as scm_engine_main on a thread of the engine's own process (framework_plan.md, Section 159.10); everywhere
// else, the program from adb's shell on Android included, it is main as before.
#if defined(SCM_PROGRAM_LIBRARY)
extern "C" int scm_engine_main(int argc, char** argv) {
#else
int main(int argc, char** argv) {
#endif
    crash_report_install();  // a crash's exception and stack on the error output, best effort (crash_report.h)
    // The options of SCM_ENGINE_ARGS (words separated by spaces) follow the command line's and so override them: the
    // checks start every engine on a chosen interface and rate this way (interfaces.md, Section 5).
    const std::string env_args = env_value("SCM_ENGINE_ARGS");
    std::vector<std::string> env_words;
    for (size_t i = 0; i < env_args.size();) {
        while (i < env_args.size() && (env_args[i] == ' ' || env_args[i] == '\t')) ++i;
        size_t j = i;
        while (j < env_args.size() && env_args[j] != ' ' && env_args[j] != '\t') ++j;
        if (j > i) env_words.push_back(env_args.substr(i, j - i));
        i = j;
    }
    std::vector<char*> args(argv, argv + argc);
    for (std::string& w : env_words) args.push_back(&w[0]);
    Options o;
    if (!parse(static_cast<int>(args.size()), args.data(), &o)) {
        usage();
        return o.help ? 0 : 2;
    }
    if (!env_words.empty()) std::printf("options from SCM_ENGINE_ARGS: %s\n", env_args.c_str());
    // The instance names the directory and the journal before either is touched (framework_plan.md, Section 148).
    engine_dir_set_instance(o.instance);
    if (o.instance > 1) std::printf("instance %u\n", o.instance);
    // Ctrl+C is caught from here on, before the FFT wisdom, so that a stop during the start ends the engine in order
    // (framework_plan.md, Section 161, case D1).
    char err[256];
    if (!plat_init(&g_stop, err, sizeof(err))) {
        std::printf("%s\n", err);
        return 1;
    }
    // The instance's lock, held until the engine ends (Section 161, case A): a second engine on this instance stops
    // here, with exit code 3, instead of writing over the first engine's directory.
    {
        const int claim = engine_dir_claim(o.instance, err, sizeof(err));
        if (claim == 0) {
            std::printf("instance %u is in use by another engine (its lock is held); this engine stops (exit code 3)\n",
                        o.instance);
            plat_done();
            return 3;
        }
        if (claim < 0) std::printf("%s; the engine goes on without it\n", err);
    }
#ifndef SCM_ASIO
    if (o.asio_driver[0] != 0) {
        std::printf("--asio %s: this engine was built without ASIO (ENGINE_WITH_ASIO, Windows only)\n", o.asio_driver);
        return 2;
    }
#endif
    if (o.pilot_search_s > 0.5)
        std::printf("FRA: a pilot searched for over the streams' buffering plus %g s (--pilot-search-s)\n",
                    o.pilot_search_s);
    // The FFT's planning (fft.h): the spectrum's plans measured and kept in the wisdom file, unless --fftw-wisdom off.
    {
        // The package's FFT library (scmfft in bin/, SCM_FFT_SHARED) must export this engine's version of fft.h's
        // functions, or it is refused rather than called wrongly (framework_plan.md, Section 178.5); a build with the
        // layer linked in always does.
        if (fft_interface_version() != kFftInterfaceVersion) {
            std::printf("the FFT library (scmfft in bin/) exports version %u of the FFT functions, this engine needs "
                        "version %u: unpack the package anew\n",
                        static_cast<unsigned>(fft_interface_version()), static_cast<unsigned>(kFftInterfaceVersion));
            plat_done();
            return 1;
        }
        const bool measure = std::strcmp(o.fftw_wisdom, "off") != 0;
        char wisdom[1024] = "", why[1200] = "";
        if (measure && o.fftw_wisdom[0] != 0) std::snprintf(wisdom, sizeof(wisdom), "%s", o.fftw_wisdom);
        else if (measure) fft_default_wisdom_path("engine", wisdom, sizeof(wisdom));
        if (!fft_planning_configure(measure, wisdom, why, sizeof(why))) std::printf("%s\n", why);
        if (fft_backend_measures() && measure && wisdom[0] != 0)
            std::printf("FFT: %s, wisdom in %s (measured by the launcher; the engine measures nothing)\n",
                        fft_backend_text(), wisdom);
        else
            std::printf("FFT: %s\n", fft_backend_text());
    }
    // A stop during the FFT wisdom ends the engine here, before it has made anything (Section 161, case D1); a later
    // one ends the run loop at once, and the engine then stops as it always does.
    if (g_stop.load()) {
        std::printf("stopped\n");
        plat_done();
        return 0;
    }
    g_rate_req[0] = g_rate_req[1] = o.rate;
    g_buffer_req[0] = g_buffer_req[1] = o.buffer_ms;
#if defined(__ANDROID__)
    // The hub that hands the shared regions' descriptors to the gateway and the recorder (shm.h; framework_plan.md,
    // Section 159.17): started before the engine creates its first region, stopped on every way out of this function.
    if (!shm_serve_start(err, sizeof(err))) {
        std::printf("%s\n", err);
        plat_done();
        return 1;
    }
    struct HubStop {
        ~HubStop() { shm_serve_stop(); }
    } hub_stop;
#endif
    // Linux: remove the mappings an engine of this user left when it ended without stopping (shm.h).
    const int stale = shm_remove_stale(plat_name_prefix());
    if (stale > 0) std::printf("removed %d mapping(s) left by an earlier run that did not stop\n", stale);
    // Put back any endpoint setting that an earlier run changed and could not restore (for example after a crash).
    char journal[1024] = "";
    if (sysfx_default_journal(journal, sizeof(journal), o.instance)) {  // this instance's own (sysfx.h)
        int restored = sysfx_restore_all(journal, err, sizeof(err));
        if (restored > 0) std::printf("put back the enhancements setting of %d endpoint(s) left by an earlier run\n", restored);
        if (restored < 0) std::printf("could not put back an earlier change: %s\n", err);
    }
    EngineHost host;
    if (!host_create_control(&host, 4096, 100, err, sizeof(err))) {
        std::printf("control mapping: %s\n", err);
        return 1;
    }

    // ---- streams -------------------------------------------------------------------------------------------------
#ifdef SCM_ASIO
    // ASIO (framework_plan.md, Sections 110.18 and 110.19): the control thread makes every call to a driver; it lists
    // the drivers for the device list, and codes 60 and 64 open one for both directions while the engine runs. With
    // --asio the driver is opened before the streams, which then describe it (asio_describe); a driver that cannot be
    // opened then stops the engine with the driver's reason.
    AsioControl asio_ctl;
    AsioStream asio_stream;
    uint32_t asio_resets_served = 0, asio_latencies_served = 0;
    uint64_t asio_said[6] = {};  // jumps, frames jumped, positions back, late callbacks, resyncs, overloads, as logged
    // The drivers described so far, by their names in the registry (asio_device_records).
    std::vector<std::pair<std::string, AsioDesc>> asio_described;
    // What the engine used before it went onto a driver: each direction goes back to it when the driver is left.
    struct BeforeAsio {
        bool have_in = false, have_out = false;
        std::wstring in_id, out_id;
        ShareMode in_share = SHARE_SHARED, out_share = SHARE_SHARED;
        ProcessingMode in_processing = PROC_RAW;
    } before_asio;
    // The buffer asked of a driver (frames per half; 0: its preferred size): --asio-size, then as codes 60 and 64 ask.
    int32_t asio_size_req = o.asio_size;
    const bool asio_ok = asio_ctl.start(err, sizeof(err));
    if (!asio_ok) std::printf("ASIO: %s; the engine offers no ASIO driver\n", err);
    else g_asio_ctl = &asio_ctl;
    const auto asio_print = [&]() {
        std::printf("ASIO: driver \"%s\" (\"%s\", version %d) at %.0f Hz, buffers of %d frames (%.3f ms), %u inputs and "
                    "%u outputs, latencies %d and %d frames (D = %d), ASIOOutputReady %s; the driver's callback feeds "
                    "both streams\n",
                    asio_stream.driver, asio_stream.desc.name, asio_stream.desc.driver_version, asio_stream.rate,
                    asio_stream.size, 1000.0 * asio_stream.size / asio_stream.rate, asio_stream.core.inputs,
                    asio_stream.core.outputs, asio_stream.in_latency, asio_stream.out_latency,
                    asio_stream.in_latency + asio_stream.out_latency, asio_stream.output_ready ? "supported" : "not supported");
    };
    if (o.asio_driver[0] != 0) {
        if (!asio_ok) return 1;
        bool opened = false;
        asio_ctl.run([&] {
            opened = asio_stream_open(&asio_stream, o.asio_driver, asio_ctl.window(), o.rate, o.asio_size, err,
                                      sizeof(err));
        });
        if (!opened) {
            std::printf("ASIO: %s\n", err);
            return 1;
        }
        g_asio_ctl = &asio_ctl;
        g_asio = &asio_stream;
        asio_print();
        if (o.duplex) std::printf("ASIO: --duplex does not apply: the driver's callback serves both streams\n");
    }
#endif
    AudioStream rs = {};
    Input in;
    in.ws = AudioStream{};  // no endpoint until one opens (an engine may run without an input: plan Section 62)
    in.slot = -1;
    int rslot = -1;
    bool sysfx_held = false;  // the engine holds the input endpoint's enhancements off
    int sysfx_owner = -1;     // the client that asked for it
    Generator gen, staging;
    GenCommandQueue* queue = nullptr;  // on the heap: each of its records holds a whole source
    g_ctl = new Controller;
    ctl_init(g_ctl, 48000.0, nullptr, nullptr);
    g_fast = new FastLockin;
    fast_init(g_fast, 48000.0, g_ctl->refs);  // the rate is set again when the input opens
    g_pass = new PassThrough;
    pass_init(g_pass);
    // The filter on each generator source (gen_filter.h; interfaces.md, Section 25): the command thread's copy of
    // each slot's filter, the staging areas of codes 93 and 94, and what plays in each source slot. Emptied with every
    // new output stream, whose rate the filters were designed for.
    GfBank gfbank;
    if (!gf_bank_init(&gfbank)) {
        std::printf("generator filters: out of memory\n");
        return 1;
    }
    // Each row's modulation as this thread last set it (gen_mod.h; code 88), emptied with every new output stream, as
    // the render thread's is.
    ModSet mod_cmd[kModRows] = {};
    bool have_gen = false;
    // An endpoint missing at the start (the interface unplugged, an index that names none) leaves the engine running
    // without that stream; codes 60 and 64 open one later (plan Section 62).
    wchar_t cap_id[256] = L"", ren_id[256] = L"";
    // With --asio the streams are the driver's: no endpoint is looked up.
    bool have_cap_id = asio_mode() || device_id_at(false, o.capture_device, o.capture_name, cap_id, 256, err, sizeof(err));
    if (!have_cap_id && !o.no_capture) std::printf("capture endpoint: %s; the engine runs without an input; plug the device in, refresh the device list and choose it in a page's Settings\n", err);
    bool have_ren_id = asio_mode() || device_id_at(true, o.render_device, o.render_name, ren_id, 256, err, sizeof(err));
    if (!have_ren_id && !o.no_render) std::printf("render endpoint: %s; the engine runs without an output; plug the device in, refresh the device list and choose it in a page's Settings\n", err);
    // Probe before opening either exclusive PCM. ALSA cannot probe a busy endpoint a second time.
    // The device list (Section 17.6): every active endpoint, for the page's device selectors.
    SharedMapping dev_map;
    std::memset(&dev_map, 0, sizeof(dev_map));
    // The list: the system's endpoints, then, in an ASIO build, the ASIO drivers (asio_device_records).
    auto devices_refresh = [&](char* e, size_t elen) -> int {
        std::vector<DeviceRecord> extra;
#ifdef SCM_ASIO
        if (asio_ok) asio_device_records(&asio_ctl, asio_mode() ? &asio_stream : nullptr, &asio_described, &extra);
#endif
        return device_list_refresh(dev_map.base, in.slot >= 0 ? in.ws.id : nullptr, rslot >= 0 ? rs.id : nullptr, e,
                                   elen, extra.data(), static_cast<uint32_t>(extra.size()));
    };
    {
        char dev_name[sizeof(host.state.devices_mapping)];  // the name as the state record publishes it, whole
        const bool fits = std::snprintf(dev_name, sizeof(dev_name), "%s-dev-%u-%llu", plat_name_prefix(), host.pid,
                                        static_cast<unsigned long long>(host.start_utc_100ns)) <
                          static_cast<int>(sizeof(dev_name));
        if (!fits) {
            std::printf("device list mapping: its name is longer than %d characters\n",
                        static_cast<int>(sizeof(dev_name)) - 1);
        } else if (shm_create(&dev_map, dev_name, device_list_bytes(), err, sizeof(err))) {
            device_list_init(dev_map.base);
            if (devices_refresh(err, sizeof(err)) < 0) std::printf("device list: %s\n", err);
            std::snprintf(host.state.devices_mapping, sizeof(host.state.devices_mapping), "%s", dev_name);
        } else {
            std::printf("device list mapping: %s\n", err);
        }
    }
    // The best interface at start (framework_plan.md, Sections 185.10 to 185.13): when nothing names a device, an ASIO
    // driver or a shared mode, the device list's interfaces are rated (device_rank.h) and the first opens, in exclusive
    // mode or on its ASIO driver, at the highest rate its input and output both accept, unless --rate gives the rate;
    // an interface that runs in shared mode only opens in shared mode. One that does not open is followed by its next
    // rate, then by the next interface, then by the default endpoints as before the rating (after the output's
    // opening, below). Not on Android, whose default devices follow Android's routing (Section 185.9, C6).
    ShareMode cap_share = o.capture_share, ren_share_start = o.render_share;
    std::vector<RankedInterface> start_ranked;  // the interfaces as rated at start, best first
    size_t start_at = 0;                        // the one opened, or being opened
    uint32_t start_rate = 0;                    // the rate asked of it (Hz; 0: none, as in shared mode)
    bool start_rated = false;                   // the rating chose the devices
    const DeviceRecord* start_recs = dev_map.base != nullptr ? device_list_records(dev_map.base) : nullptr;
    auto start_describe = [&](size_t k) {
        const RankedInterface& r = start_ranked[k];
        const char* in_name = r.capture >= 0 ? start_recs[r.capture].name : "(none)";
        const char* out_name = r.render >= 0 ? start_recs[r.render].name : "(none)";
        std::printf("best interface, %zu of %zu: input \"%s\", output \"%s\"; %s, %s, %u Hz, %u bits, %u in and %u out "
                    "channels%s\n",
                    k + 1, start_ranked.size(), in_name, out_name,
                    r.capture >= 0 && r.render >= 0 ? "both directions" : "one direction",
                    r.asio ? "its ASIO driver" : r.exclusive ? "exclusive mode" : "shared mode only", r.rate, r.bits,
                    r.in_channels, r.out_channels, r.is_default ? ", the system's default" : "");
    };
    // The endpoints, the modes and the rate of interface k, asked at `rate` (0: as before); an ASIO driver is opened
    // here, as --asio opens one, and false means it did not open.
    auto start_take = [&](size_t k, uint32_t rate) -> bool {
        const RankedInterface& r = start_ranked[k];
        start_at = k;
#ifdef SCM_ASIO
        if (r.asio) {
            if (!asio_ok) return false;
            const char* driver = start_recs[r.first].id + 5;  // "asio:" and the driver's name
            const double want = o.rate != 0 ? static_cast<double>(o.rate) : static_cast<double>(rate);
            bool opened = false;
            asio_ctl.run([&] {
                opened = asio_stream_open(&asio_stream, driver, asio_ctl.window(), want, o.asio_size, err, sizeof(err));
            });
            if (!opened) {
                std::printf("best interface: the ASIO driver \"%s\" did not open: %s\n", driver, err);
                return false;
            }
            g_asio = &asio_stream;
            asio_print();
            // the drivers' records again, the one in use from its open stream, as after a move onto a driver
            std::vector<DeviceRecord> extra;
            asio_device_records(&asio_ctl, &asio_stream, &asio_described, &extra, false);
            device_list_set_extra(dev_map.base, extra.data(), static_cast<uint32_t>(extra.size()), nullptr, nullptr);
            have_cap_id = have_ren_id = true;
            start_rate = static_cast<uint32_t>(std::lround(asio_stream.rate));
            return true;
        }
#endif
        if (r.asio) return false;
        // a direction the interface lacks takes the default endpoint, as without the rating
        cap_id[0] = ren_id[0] = 0;
        if (r.capture >= 0) plat_utf8_to_wide(start_recs[r.capture].id, cap_id, 256);
        if (r.render >= 0) plat_utf8_to_wide(start_recs[r.render].id, ren_id, 256);
        have_cap_id = have_ren_id = true;
        cap_share = r.capture >= 0 && !r.exclusive ? SHARE_SHARED : o.capture_share;
        ren_share_start = r.render >= 0 && !r.exclusive ? SHARE_SHARED : o.render_share;
        start_rate = r.exclusive ? (o.rate != 0 ? o.rate : rate) : 0;
        if (r.exclusive && o.rate == 0) g_rate_req[0] = g_rate_req[1] = rate;
        return true;
    };
#ifndef __ANDROID__
    if (start_recs != nullptr && o.capture_device < 0 && o.render_device < 0 && o.capture_name[0] == 0 &&
        o.render_name[0] == 0 && o.asio_driver[0] == 0 && o.capture_share == SHARE_EXCLUSIVE &&
        o.render_share == SHARE_EXCLUSIVE && !o.no_capture && !o.no_render) {
        start_ranked = rank_interfaces(start_recs, static_cast<const DeviceListHeader*>(dev_map.base)->count);
        for (size_t k = 0; k < start_ranked.size() && !start_rated; ++k) {
            const std::vector<uint32_t> rates = rank_rates(start_recs, start_ranked[k]);
            start_describe(k);
            start_rated = start_take(k, rates.empty() ? 0 : rates.front());
        }
        if (start_rated && start_rate != 0) std::printf("best interface: opened at %u Hz\n", start_rate);
    }
#endif
    char start_in_err[256] = "";  // the input's reason, when the rating's fallbacks follow
    if (!o.no_capture && have_cap_id) {
        if (input_open(&in, &host, o, cap_id, cap_share, o.processing, false, err, sizeof(err)))
            print_stream("input", in.ws);
        else if (start_rated && !asio_mode())
            std::snprintf(start_in_err, sizeof(start_in_err), "%s", err);
        else
            std::printf("capture stream: %s; the engine runs without an input; plug the device in, refresh the device list and choose it in a page's Settings\n", err);
    }
    // The output: opened, started and closed by these steps, so that it can be reopened on another endpoint (code 64).
    // The generator, its staging copy and the command queue are made for the output's channels and rate, and made
    // again on a reopen; tones and sources stop.
    ShareMode render_share = o.render_share;
    std::atomic<int> rstop{0}, rend{-1};
    long rhr = 0;
    CommandHeader* urgent = nullptr;
    std::thread render;
    RenderLoopConfig rcfg = {};
    uint32_t all_channels = 0;
    double fs_out = 0.0;
    auto render_open = [&](const wchar_t* id, ShareMode sh, char* e, size_t elen) -> bool {
#ifdef SCM_ASIO
        if (asio_mode()) asio_describe(&rs, true);
#endif
        if (!asio_mode() && !open_stream(&rs, true, id, sh, PROC_RAW, o, e, elen)) return false;
        gen_init(&gen, rs.channels, rs.rate);
        gen_init(&staging, rs.channels, rs.rate);
        queue = new GenCommandQueue;
        gen_commands_init(queue, static_cast<uint32_t>(o.ramp_ms * 1e-3 * rs.rate));
        gf_bank_reset(&gfbank, static_cast<double>(rs.rate), queue->ramp_frames);  // no filter until loaded again
        // the pass-through's ramps at missing frames last at most the generator's ramp at this rate, from the start
        // and not only after a code 44 (passthrough.cpp, pass_init)
        pass_set_ramp_max(g_pass, queue->ramp_frames);
        std::memset(mod_cmd, 0, sizeof(mod_cmd));  // nor modulation: the generator's block starts empty
        if (gen_mod_attach(&gen, queue->ramp_frames) == nullptr) {
            std::snprintf(e, elen, "generator modulation: out of memory");
            audio_close(&rs);
            gen_commands_free(queue);
            delete queue;
            queue = nullptr;
            gen_free(&gen);
            gen_free(&staging);
            have_gen = false;
            return false;
        }
        have_gen = true;
        StreamSizing rsz = {};
        rsz.sample_rate = rs.rate;
        rsz.channels = rs.channels;
        rsz.device_format = rs.format;
        rsz.largest_write_frames = rs.buffer_frames;
        rsz.min_packet_frames = rs.rate / 1000;
        rsz.ring_seconds = o.ring_seconds;
        rsz.level_limit_dbfs = o.limit_dbfs;
        rslot = host_open_render(&host, &rsz, &gen, e, elen);
        if (rslot < 0) {
            audio_close(&rs);
            gen_commands_free(queue);
            delete queue;
            queue = nullptr;
            gen_free(&gen);
            gen_free(&staging);
            have_gen = false;
            return false;
        }
        host.slots[rslot].output.commands = queue;
        ctl_init(g_ctl, static_cast<double>(rs.rate), g_fast, queue);  // the queue is new: so is the controller
        host.slots[rslot].output.feedback = g_ctl;
        host.slots[rslot].output.pass = g_pass;
        set_status(host_status(&host, rslot), rs);
        render_share = sh;
        all_channels = (rs.channels >= 32) ? 0xFFFFFFFFu : ((1u << rs.channels) - 1u);
        fs_out = static_cast<double>(rs.rate);
        return true;
    };
    auto render_start = [&]() {
        // A reopened output starts at frame zero even if capture kept running. output_init ran before
        // the pass-through was attached, so invalidate its old offset here, before any callback can run.
        pass_render_restart(g_pass);
        host.slots[rslot].output.stop_requested = &urgent->stop_requested;
        host.slots[rslot].output.stop_resumed = &urgent->stop_resumed;
        rstop.store(0);
        rend.store(-1);
        rcfg.queue_frames = static_cast<uint64_t>(o.queue_ms * 1e-3 * rs.rate);
        rcfg.tolerance_frames = rs.rate / 1000;
        if (asio_mode()) {  // the ASIO driver's callback renders the output once main starts the driver (asio_run)
            host_status(&host, rslot)->stream_state = ST_RUNNING;
            return;
        }
        // --duplex: the duplex loop on an exclusive, event-driven output (framework_plan.md, Section 110.12)
        const bool duplex = o.duplex && kAudioDuplex && rs.share == SHARE_EXCLUSIVE && rs.wait == WAIT_EVENT;
        if (o.duplex && !duplex)
            std::printf("duplex: the output is not exclusive and event-driven; input and output keep a thread each\n");
        render = std::thread([&, duplex] {
            plat_thread_begin();
            if (duplex) rend.store(audio_duplex_loop(&rs, &host.slots[rslot].output, &rstop, &rhr, &rcfg, &g_duplex));
            else rend.store(audio_render_loop(&rs, &host.slots[rslot].output, &rstop, &rhr, &rcfg));
            audio_stop(&rs);
            plat_thread_end();
        });
        host_status(&host, rslot)->stream_state = ST_RUNNING;
        if (duplex) {
            // once the loop runs (it fills the first buffer and starts the stream), the input moves into it
            for (int ms = 0; ms < 2000 && g_duplex.running.load() == 0 && rend.load() < 0; ++ms) plat_sleep_ms(1);
            if (g_duplex.running.load() != 0) {
                g_duplex_render = &rs;
                const char* why = duplex_refusal(&in);
                if (why == nullptr && !in.attached && in.end.load() < 0) {
                    in.stop.store(1);
                    if (in.thread.joinable()) in.thread.join();  // its loop stops the stream on the way out
                    input_start(&in, &host);
                } else if (why != nullptr && in.slot >= 0) {
                    std::printf("duplex: the input keeps a thread of its own: %s\n", why);
                }
            }
        }
    };
    auto render_close = [&]() {
#ifdef SCM_ASIO
        if (asio_mode()) asio_halt();  // the driver's callback renders into the slot: it stops first
#endif
        // An input that the duplex loop serves goes on in a thread of its own; no input joins the loop from here on.
        g_duplex_render = nullptr;
        if (in.attached) {
            input_detach(&in, &host);
            if (in.slot >= 0 && in.end.load() < 0) input_thread_start(&in, &host);
        }
        rstop.store(1);
        if (render.joinable()) render.join();
        if (rslot >= 0) {
            host_status(&host, rslot)->stream_state = ST_CLOSED;
            host_close_stream(&host, rslot);
            audio_close(&rs);
            rslot = -1;
        }
        if (have_gen) {
            gen_commands_free(queue);  // with the render thread's filters
            delete queue;
            queue = nullptr;
            gen_free(&gen);
            gen_free(&staging);
            gf_bank_reset(&gfbank, 0.0, 0);
            have_gen = false;
        }
    };
    // An output whose device was lost stays open, its thread ended (plan Section 61): it plays nothing until reopened.
    auto output_running = [&]() { return rslot >= 0 && rend.load() < 0; };
    if (!o.no_render && have_ren_id) {
        if (render_open(ren_id, ren_share_start, err, sizeof(err)))
            print_stream("output", rs);
        else if (start_rated && !asio_mode())
            std::printf("best interface: the output did not open: %s\n", err);
        else
            std::printf("render stream: %s; the engine runs without an output; plug the device in, refresh the device list and choose it in a page's Settings\n", err);
    }
    // The rating's fallbacks (framework_plan.md, Section 185.6): the interface's next rates, highest first (unless
    // --rate gives the rate), then the next interfaces at their highest rates (the ASIO drivers among them are left to
    // the Settings dialog), then the default endpoints as before the rating.
    if (start_rated && !asio_mode() && (in.slot < 0 || rslot < 0)) {
        if (start_in_err[0] != 0) std::printf("best interface: the input did not open: %s\n", start_in_err);
        auto close_both = [&]() {
            if (in.slot >= 0) input_close(&in, &host);
            if (rslot >= 0) render_close();
        };
        auto open_both = [&]() -> bool {
            char e1[256] = "", e2[256] = "";
            const bool a = input_open(&in, &host, o, cap_id, cap_share, o.processing, false, e1, sizeof(e1));
            const bool b = render_open(ren_id, ren_share_start, e2, sizeof(e2));
            if (a && b) {
                print_stream("input", in.ws);
                print_stream("output", rs);
                return true;
            }
            std::printf("best interface: %s%s%s\n", a ? "" : "the input did not open: ", a ? "" : e1,
                        b ? "" : (std::string(a ? "" : "; ") + "the output did not open: " + e2).c_str());
            close_both();
            return false;
        };
        close_both();
        bool opened = false;
        if (start_ranked[start_at].exclusive && o.rate == 0) {
            const std::vector<uint32_t> rates = rank_rates(start_recs, start_ranked[start_at]);
            for (size_t k = 1; k < rates.size() && !opened; ++k) {
                std::printf("best interface: trying %u Hz\n", rates[k]);
                start_take(start_at, rates[k]);
                opened = open_both();
            }
        }
        for (size_t k = start_at + 1; k < start_ranked.size() && !opened; ++k) {
            if (start_ranked[k].asio) continue;
            const std::vector<uint32_t> rates = rank_rates(start_recs, start_ranked[k]);
            start_describe(k);
            start_take(k, rates.empty() ? 0 : rates.front());
            opened = open_both();
        }
        if (!opened) {
            std::printf("best interface: none of the rated interfaces opened; the default endpoints, as before\n");
            cap_id[0] = ren_id[0] = 0;
            cap_share = o.capture_share;
            ren_share_start = o.render_share;
            g_rate_req[0] = g_rate_req[1] = o.rate;
            start_at = start_ranked.size();
            start_rate = 0;
            if (input_open(&in, &host, o, cap_id, cap_share, o.processing, false, err, sizeof(err)))
                print_stream("input", in.ws);
            else
                std::printf("capture stream: %s; the engine runs without an input; plug the device in, refresh the device list and choose it in a page's Settings\n", err);
            if (render_open(ren_id, ren_share_start, err, sizeof(err)))
                print_stream("output", rs);
            else
                std::printf("render stream: %s; the engine runs without an output; plug the device in, refresh the device list and choose it in a page's Settings\n", err);
        } else if (start_rate != 0) {
            std::printf("best interface: opened at %u Hz\n", start_rate);
        }
    }
    if (start_rated && dev_map.base != nullptr)
        device_list_set_start(dev_map.base, 1,
                              start_at < start_ranked.size() ? start_ranked[start_at].interface_id : 0u, start_rate);

    // The input's controls (interfaces.md, Section 28): the gains, their kinds, the microphones and the channel map.
    SharedMapping ic_map;
    std::memset(&ic_map, 0, sizeof(ic_map));
    {
        char ic_name[96];
        std::snprintf(ic_name, sizeof(ic_name), "%s-inc-%u-%llu", plat_name_prefix(), host.pid,
                      static_cast<unsigned long long>(host.start_utc_100ns));
        if (shm_create(&ic_map, ic_name, input_controls_bytes(), err, sizeof(err))) {
            input_controls_init(ic_map.base);
            std::snprintf(host.state.input_controls_mapping, sizeof(host.state.input_controls_mapping), "%.63s", ic_name);
        } else {
            std::printf("input controls mapping: %s\n", err);
        }
    }
    // List the input's controls: full at an open (the tools and the codec read again, the digital gains put at 0 dB),
    // otherwise the values, with the slow sources only when the platform's layer sees a reason for them
    // (input_controls_refresh.h).
    auto controls_update = [&](bool full, bool zero_digital) {
        if (ic_map.base != nullptr)
            input_controls_update(ic_map.base, in.slot >= 0 ? &in.ws : nullptr, g_channel_map, full, zero_digital);
    };
    auto devices_mark = [&]() {
        if (dev_map.base != nullptr)
            device_list_mark(dev_map.base, in.slot >= 0 ? in.ws.id : nullptr, rslot >= 0 ? rs.id : nullptr);
    };

    devices_mark();

    // ---- results mapping and live processing (interfaces.md, Sections 10 and 11) -------------------------------------
    Live live;
    std::memset(&live, 0, sizeof(live));
    bool live_ready = false;
    uint64_t max_trace = 0;
    double fs_in = 0.0;
    ScopeKeep scope = {};
    RecTrigKeep rectrig = {};  // the recording trigger (recording.md, Section 7)
    uint32_t lockin_stream_rate = 0;
    LockinKeep lockin_keep[kMaxDemods] = {};
    uint32_t lockin_means_keep = 2;  // the bank's means before each output (command 50's args[5]), kept across a reopen
    // The zoom spectrum as code 85 last set it (framework_plan.md, Section 99), set again, as a new zoom, after a reopen
    // of the input; its settings are numbered from 1 since the engine started, every new zoom one more.
    bool zoom_keep_set = false;
    ZoomSettings zoom_keep = {};
    uint64_t zoom_generation = 0;
    // The correlation page's averager as code 23 last set it (framework_plan.md, Section 145), set again, as a new
    // averager, after a reopen of the input; its settings are numbered from 1 since the engine started. Code 24 stages
    // the entries of the next setting under a load number.
    bool corr_keep_set = false;
    CorrSettings corr_keep = {};
    std::vector<CorrEntry> corr_keep_entries;
    double corr_keep_min_publish = 0.0;
    uint64_t corr_generation = 0;
    std::vector<CorrEntry> corr_stage(kCorrMaxEntries);
    std::vector<uint8_t> corr_staged(kCorrMaxEntries, 0);
    int64_t corr_stage_load = -1;
    double meters_interval = 0.1;  // the meters' update interval, kept across a reopen of the input (Section 19)
    uint32_t meters_peaks = MP_SAMPLES;  // how they read their peaks, as code 100 left it, kept likewise
    // The meters' harmonic readings as code 82 left them (Section 26.6), set again after a reopen of the input, and the
    // reference tone's phase last handed to them, which the main loop compares with the tone's published one.
    struct MetersHarmonicsKeep {
        bool on = false;
        uint32_t tone = 0;
        HarmonicsWindow window = HARM_PERIODS;
        bool sent = false;  // a reference has been handed to the meters since they were switched on or set up
        bool playing = false;
        uint64_t index0 = 0, phase0 = 0, step = 0;
        double delta = 0.0;
    } mh;
    // The scope's persistence as the last PERSIST_SET left it, set again after a reopen of the input (Section 24).
    PersistConfig persist_keep = {};
    for (uint32_t c = 0; c < kPersistMaxChannels; ++c) {
        persist_keep.y_min[c] = -1.0f;
        persist_keep.y_max[c] = 1.0f;
    }
    double persist_rate = 10.0, persist_tag = 0.0;
    // The X-Y picture as the last XY_PERSIST_SET left it, set again after a reopen of the input (Section 33.5).
    PersistConfig xy_keep = {};
    double xy_rate = 10.0, xy_tag = 0.0;
    // The scope's triggered average as the last SCOPE_AVERAGE left it, set again after a reopen (Section 52).
    struct {
        ScopeAverageMode mode = SAVG_OFF;
        uint32_t count = 0;
    } savg_keep;
    // The input filter (input_filter.h; interfaces.md, Section 20): the sections the gateway staged (code 90), the
    // filter applied to each channel, kept across a reopen of the input at the same sample rate, and what the filter
    // slot showed last.
    struct FilterStage {
        int64_t load_id = -1;
        uint32_t loaded = 0;  // bit k: section k is staged
        double taps[kFilterMaxTaps] = {};
        uint64_t taps_loaded[(kFilterMaxTaps + 63) / 64] = {};  // bit m: tap m is staged (code 98)
        double sos[kFilterMaxSections][5] = {};
    } fstage;
    std::unique_ptr<FilterConfig> fapplied(new FilterConfig());  // zeroed: no filter
    std::unique_ptr<FilterConfig> fsubmit(new FilterConfig());
    double fapplied_fs = 0.0;
    bool frate_mismatch = false;  // the applied filter was designed for another rate: off until the gateway reloads
    uint32_t fgeneration = 0;
    uint32_t fchan_gen[kFilterMaxChannels] = {};
    double fchan_settle_s[kFilterMaxChannels] = {};
    uint64_t fsettled_seen = UINT64_MAX;
    uint32_t fgen_seen = 0;
    // The filter slot (interfaces.md, Section 20.3): one row of 64-bit values per channel, the filtered stream's name
    // at byte 160 of the buffer header.
    auto publish_filter = [&]() {
        if (!live_ready || in.slot < 0 || host.results == nullptr) return;
        StreamSlot& sl = host.slots[in.slot];
        const uint32_t C = sl.views.ring.channels < kFilterMaxChannels ? sl.views.ring.channels : kFilterMaxChannels;
        const uint64_t start = sl.has_filter ? sl.filter.start_index.load(std::memory_order_acquire) : UINT64_MAX;
        const uint64_t settled = sl.has_filter ? sl.filter.settled_index.load(std::memory_order_acquire) : UINT64_MAX;
        ResultBuffer* b = results_begin(host.results, kFilterSlot);
        double* v = reinterpret_cast<double*>(results_values(b));
        std::memset(v, 0, sizeof(double) * C * kFilterColumns);
        for (uint32_t c = 0; c < C; ++c) {
            double* row = v + static_cast<size_t>(c) * kFilterColumns;
            const FilterChannelConfig& q = fapplied->ch[c];
            const bool set = q.n_sections > 0 || q.n_taps > 0;
            row[FC_FLAGS] = (set ? 1.0 : 0.0) + (set && settled != UINT64_MAX ? 2.0 : 0.0) + (frate_mismatch ? 4.0 : 0.0);
            row[FC_SECTIONS] = q.n_sections;
            row[FC_TAPS] = q.n_taps;
            row[FC_SIGMA] = q.fir_sigma;
            row[FC_START] = start == UINT64_MAX ? -1.0 : static_cast<double>(start);
            row[FC_SETTLED] = settled == UINT64_MAX ? -1.0 : static_cast<double>(settled);
            row[FC_GENERATION] = fchan_gen[c];
            row[FC_SETTLE_S] = fchan_settle_s[c];
            row[FC_PARALLEL] = q.n_parallel;
            std::memcpy(row + FC_SOS, q.sos, sizeof(q.sos));
        }
        b->kind = RES_FILTER;
        b->channels = C;
        b->points = kFilterColumns;
        b->flags = 0;
        b->first_index = start == UINT64_MAX ? 0 : start;
        b->end_index = settled == UINT64_MAX ? 0 : settled;
        b->sample_rate = fs_in;
        b->dx = 0.0;
        char* name = reinterpret_cast<char*>(b) + 160;
        std::memset(name, 0, 64);
        std::snprintf(name, 64, "%s", sl.has_filter ? sl.fmap.name : "");
        results_publish(host.results, kFilterSlot, b);
    };
    auto filter_any = [&]() {
        for (uint32_t c = 0; c < kFilterMaxChannels; ++c)
            if (fapplied->ch[c].n_sections > 0 || fapplied->ch[c].n_taps > 0) return true;
        return false;
    };
    // After a reopen of the input: the filter as it was if the rate is the same, otherwise none until the gateway
    // designs it again for the new rate (the slot's flag bit 2 says so).
    auto filter_reattach = [&]() {
        if (in.slot < 0) return;
        StreamSlot& sl = host.slots[in.slot];
        fsettled_seen = UINT64_MAX;
        fgen_seen = 0;
        if (filter_any() && sl.has_filter) {
            if (std::fabs(fapplied_fs - fs_in) < 0.5) {
                *fsubmit = *fapplied;
                fsubmit->mask = 0;
                uint64_t settle = 0;
                for (uint32_t c = 0; c < sl.views.ring.channels && c < kFilterMaxChannels; ++c) {
                    fsubmit->mask |= 1u << c;
                    const uint64_t s = filter_settle_frames(&fapplied->ch[c]);
                    if (s > settle) settle = s;
                }
                fsubmit->generation = ++fgeneration;
                fsubmit->settle_frames = settle;
                filter_submit(&sl.filter, fsubmit.get(), 50);
                frate_mismatch = false;
            } else {
                std::memset(static_cast<void*>(fapplied.get()), 0, sizeof(FilterConfig));
                frate_mismatch = true;
            }
        }
        live.filtered_active = filter_any();
        publish_filter();
    };
    // Set up the results mapping and the live processor for the input's slot; a reopened input gets new ones, under a
    // new name, which the gateway follows (it sets the scope and the spectrum again).
    auto live_attach = [&]() -> bool {
        if (in.slot < 0) return false;
        char e[256];
        // the longest trace: 10 s, at most the input's ring less 0.1 s (live_max_trace_frames; plan Section 57)
        max_trace = live_max_trace_frames(in.ws.rate, host.slots[in.slot].views.ring.capacity);
        fs_in = static_cast<double>(in.ws.rate);
        void* res = host_create_results(&host, in.slot, kScopePoints, kMaxNfft, e, sizeof(e));
        if (res == nullptr) {
            std::printf("results mapping: %s\n", e);
            return false;
        }
        StreamSlot& sl = host.slots[in.slot];
        // With the input filter, the scope, the spectrum and the meters read the filtered stream and the lock-in the
        // raw one (framework plan, Section 27.6).
        if (!live_init(&live, sl.has_filter ? &sl.fviews : &sl.views, res, 0, 1, max_trace, kMaxNfft) ||
            (sl.has_filter && !live_set_raw(&live, &sl.views))) {
            std::printf("live processing could not be set up\n");
            return false;
        }
        live_ready = true;
        live.fast = g_fast;
        live.ctl = g_ctl;
        if (live_lockin_init(&live, 2)) {  // the lock-in (Section 16), again after every reopen of the input
            lockin_set_rate(live_lockin(&live), 100.0);
            lockin_set_means(live_lockin(&live), lockin_means_keep);
            lockin_stream_rate = 0;
            lockin_stream_follow(&host, &live, &lockin_stream_rate);
            for (uint32_t j = 0; j < kMaxDemods; ++j)  // the demodulators as they were set
                if (lockin_keep[j].set) lockin_set_demod(live_lockin(&live), j, &lockin_keep[j].c, nullptr, nullptr);
            lockin_stream_follow(&host, &live, &lockin_stream_rate);
            live_lockin_snapshot(&live);
        }
        if (!live_meters_init(&live, kMetersSlot, meters_interval)) {  // the meters (Section 19)
            std::printf("meters could not be set up\n");
        } else {
            live_meters_peaks(&live, meters_peaks);  // their peaks as code 100 left them
            if (mh.on)  // their harmonic readings as they were; the main loop hands them the tone's phase again
                live_meters_harmonics(&live, true, mh.window);
        }
        mh.sent = false;
        if (!live_persist_init(&live, kPersistSlot))  // the scope's persistence (Section 24)
            std::printf("scope persistence could not be set up\n");
        else if ((persist_keep.flags & PERSIST_ON) && !live_set_persist(&live, &persist_keep, persist_rate, persist_tag))
            std::printf("scope persistence could not be set again\n");
        if (!live_xy_persist_init(&live, kXyPersistSlot))  // the X-Y picture (Section 33.5)
            std::printf("X-Y picture could not be set up\n");
        else if ((xy_keep.flags & PERSIST_ON) && !live_set_xy_persist(&live, &xy_keep, xy_rate, xy_tag))
            std::printf("X-Y picture could not be set again (its channels may be gone)\n");
        if (!live_savg_init(&live, kScopeAvgSlot))  // the scope's triggered average (Section 52)
            std::printf("scope average could not be set up\n");
        else if (savg_keep.mode != SAVG_OFF && !live_scope_average(&live, savg_keep.mode, savg_keep.count))
            std::printf("scope average could not be set again\n");
        if (!live_zoom_init(&live, kZoomSlot))  // the zoom spectrum (framework_plan.md, Section 99)
            std::printf("zoom spectrum could not be set up\n");
        else if (zoom_keep_set && live.lockin_on) {  // as it was set, a new zoom: a reopened input resets it
            char zb[200];
            bool restarted = false;
            if (const char* p = live_zoom_set(&live, &zoom_keep, ++zoom_generation, false, &restarted, zb, sizeof(zb)))
                std::printf("zoom spectrum could not be set again: %s\n", p);
        }
        if (!live_corr_init(&live, kCorrSlot))  // the correlation page's averager (framework_plan.md, Section 145)
            std::printf("correlation could not be set up\n");
        else if (corr_keep_set) {  // as it was set, a new averager; the main loop hands it the offset in force
            char cb[200] = "";
            corr_keep.entry = corr_keep_entries.data();
            if (const char* p = live_corr_set(&live, &corr_keep, corr_keep_min_publish, ++corr_generation, false, 0.0,
                                              cb, sizeof(cb)))
                std::printf("correlation could not be set again: %s\n", p);
        }
        if (!live_rec_trigger_init(&live, kRecTriggerSlot))  // the recording trigger (recording.md, Section 7)
            std::printf("recording trigger could not be set up\n");
        else if (rectrig.k.set && rectrig.k.s.scope.trigger.channel < live.channels) {
            // a generator trigger takes the tone's reference and the offset again in the main loop's next pass
            if (rectrig.k.s.scope.trigger.type == TRIG_GENERATOR) rectrig.k.tone_step = ~0ull;
            live_set_rec_trigger(&live, &rectrig.k.s.scope.trigger, rectrig.min_gap, ++rectrig.generation);
        }
        filter_reattach();
        return true;
    };
    auto live_detach = [&]() {
        if (live_ready) live_free(&live);
        live_ready = false;
        scope.set = false;
        host_close_results(&host);
        // The lock-in stream goes with the live processing it serves, so that a failed live_attach leaves no stale
        // stream behind; a successful one creates a fresh stream and sets the kept demodulators again.
        host_close_lockin_stream(&host);
        lockin_stream_rate = 0;
    };
    // The pass-through's input (passthrough.h): the input slot's raw and filtered streams, handed to the render thread,
    // and taken back (after a complete block acknowledges the replacement) before the input closes. The render
    // thread is waited for at most kPassWaitMs; a block that takes longer means a stalled render thread, which the
    // console reports, since the stall itself may be the bigger problem (race_audit.md, RACE-9).
    constexpr uint32_t kPassWaitMs = 1000;
    // False when the render thread did not let go in time: the old input is then put back, since a block that began
    // before may still read its rings, and the caller must not close the input.
    auto pass_detach = [&]() -> bool {
        PassInput* old = nullptr;
        // a renderer runs: the render thread, or the ASIO driver, whose callback renders the output and acknowledges a
        // replaced input as the render thread does (Section 160.6)
        const bool running = rslot >= 0 && rend.load() < 0 && (render.joinable() || asio_serving());
        if (pass_swap_input(g_pass, nullptr, running, kPassWaitMs, &old)) {
            pass_input_free(old);
            return true;
        }
        PassInput* none = nullptr;
        // Reinstall the same live buffers with a fresh generation. Replacing null needs no wait.
        pass_swap_input(g_pass, old, running, 0, &none);
        log_status("the render thread has not finished an output block for %u ms (stalled?) while the pass-through's "
                   "input was taken back to close the input: the input stays open", kPassWaitMs);
        return false;
    };
    auto pass_attach = [&]() {
        if (in.slot < 0) return;
        StreamSlot& sl = host.slots[in.slot];
        PassInput* pin = pass_input_make(&sl.views, sl.has_filter ? &sl.fviews : nullptr, in.ws.channels, in.ws.rate,
                                         in.ws.rate);  // blocks of up to one second
        if (pin == nullptr) {
            std::printf("the pass-through could not be set up for this input\n");
            return;
        }
        // On ASIO one driver serves both directions, and its callback ingests the input before it renders the output
        // (asio_core.h): the pass-through then leaves the margin out of its offset (framework_plan.md, Section 160).
        pin->same_callback = asio_mode();
        PassInput* old = nullptr;
        // a renderer runs: the render thread, or the ASIO driver, whose callback renders the output and acknowledges a
        // replaced input as the render thread does (Section 160.6)
        const bool running = rslot >= 0 && rend.load() < 0 && (render.joinable() || asio_serving());
        if (pass_swap_input(g_pass, pin, running, kPassWaitMs, &old)) pass_input_free(old);
        else
            log_status("the render thread has not finished an output block for %u ms (stalled?) while the "
                       "pass-through took a new input: the previous input's buffers are kept", kPassWaitMs);
    };
    if (in.slot >= 0 && !live_attach()) return 1;
    pass_attach();

    // ---- command and directory mappings --------------------------------------------------------------------------
    SharedMapping cmd_map, dir_map;
    CommandViews cmd;
    char cmd_name[96];
    std::snprintf(cmd_name, sizeof(cmd_name), "%s-cmd-%u-%llu", plat_name_prefix(), host.pid,
                  static_cast<unsigned long long>(host.start_utc_100ns));
    if (!shm_create(&cmd_map, cmd_name, command_total_bytes(), err, sizeof(err)) ||
        !command_init(cmd_map.base, cmd_map.bytes, &cmd)) {
        std::printf("command mapping: %s\n", err);
        return 1;
    }
    if (!engine_dir_publish(&dir_map, host.pid, host.start_utc_100ns, host.control_map.name, cmd_name, err,
                            sizeof(err))) {
        std::printf("directory mapping: %s\n", err);
        return 1;
    }
    std::printf("directory: %s\ncontrol: %s\ncommands: %s\n", engine_dir_name(), host.control_map.name, cmd_name);
    urgent = cmd.hdr;
    if (live_ready) std::printf("results: %s\n", host.state.results_mapping);

    // ---- threads -------------------------------------------------------------------------------------------------
    if (in.slot >= 0) input_start(&in, &host);
    if (rslot >= 0) render_start();
#ifdef SCM_ASIO
    // --asio: both slots are set; the driver starts and its callback feeds them from now on. A driver that does not
    // start ends both streams as failed, which the main loop reports as for any stream that fails.
    if (asio_mode() && (in.slot >= 0 || rslot >= 0) && !asio_run(&host, in.slot, rslot, err, sizeof(err))) {
        std::printf("ASIO: %s\n", err);
        if (in.slot >= 0) in.end.store(LOOP_ERROR);
        if (rslot >= 0) rend.store(LOOP_ERROR);
    }
#endif
    controls_update(true, true);  // after the capture starts, so that the codec shows the converter that records
    std::printf("running; Ctrl+C or the SHUTDOWN command stops the engine\n");
    std::fflush(stdout);
    FraRunState last_fra_state = FRA_IDLE;
    uint64_t last_gaps = 0, last_repeats = 0, last_time_mm = 0, last_clipped = 0;
    uint64_t last_slow_renders = 0, t_slow_said = 0;  // the generator's slow blocks said so far (Section 133.4)
    uint64_t live_missed_said = 0;  // the input frames the live analysis lost, said so far (Section 134.4)
    log_status("harmonic playback: %s", harmonic_sum_uses_avx2() ? "four chains, AVX2 and FMA"
                                                                 : "four chains, the portable code");

    // ---- main loop: commands, live processing, heartbeat, clients --------------------------------------------------
    const double limit = std::pow(10.0, o.limit_dbfs / 20.0);
    int tone_owner[kMaxTones], source_owner[kMaxSourceSlots];
    for (int& t : tone_owner) t = -1;
    for (int& s : source_owner) s = -1;
    struct ArbSlot {
        std::vector<float> samples;
        int64_t load_id = 0;
    };
    ArbSlot arb_slots[kMaxSourceSlots];
    // The playback rings of streaming sources (playback.h; Section 48.2): every view the engine holds, and the one each
    // source slot's next SRK_STREAM source takes. A view leaves its slot when a source starts on it; one that no slot
    // stages and no source uses is closed (the render thread hands a source back by lowering its users).
    std::vector<PlaybackView*> play_views;
    PlaybackView* play_staged[kMaxSourceSlots] = {};
    const auto play_collect = [&]() {
        for (size_t i = 0; i < play_views.size();) {
            PlaybackView* v = play_views[i];
            bool staged = false;
            for (PlaybackView* s : play_staged) staged = staged || s == v;
            if (staged || v->users.load(std::memory_order_acquire) != 0) {
                ++i;
                continue;
            }
            shm_close(&v->map);
            delete v;
            play_views.erase(play_views.begin() + static_cast<std::ptrdiff_t>(i));
        }
    };
    double delta = 0.0;  // n_in = n_out + delta (command 35)
    uint64_t harmonics_requests = 0;  // code 97's requests accepted so far: each result carries its number
    // The meters' harmonic readings follow their reference tone (Section 26.6): whenever the tone's published phase
    // reference changes (a new frequency or level, a start or a stop), or Delta changes, the meters get the new one,
    // and the interval that holds the change, with the tone's ramp after it, gives no reading. A tone played at
    // another rate than the input's counts as not playing, since its step would not be its frequency on the input.
    auto meters_harmonics_follow = [&]() {
        if (!live_ready || !mh.on || live.meters.fs <= 0.0) return;
        uint64_t g0 = 0, p0 = 0, st = 0;
        const bool playing = queue != nullptr && std::fabs(fs_out - fs_in) < 0.5 &&
                             gen_commands_tone_reference(queue, mh.tone, &g0, &p0, &st) && st != 0;
        if (mh.sent && playing == mh.playing && delta == mh.delta &&
            (!playing || (g0 == mh.index0 && p0 == mh.phase0 && st == mh.step)))
            return;
        uint64_t change = 0;
        const DemodRef ref = harmonics_tone_reference(g0, p0, st, delta, &change);
        // A stop holds at once (change index 0); a change of the tone, or of Delta, from the input frame of the tone's
        // latest change on, which the meters apply at once if they have read past it already.
        live_meters_harmonics_reference(&live, playing, &ref, playing ? change : 0, queue ? queue->ramp_frames : 0);
        mh.sent = true;
        mh.playing = playing;
        mh.index0 = g0;
        mh.phase0 = p0;
        mh.step = st;
        mh.delta = delta;
    };
    // The pass-through's settings (command 44): margin 2 ms, the least latency, and a gain limit of 0 dB unless the
    // user raises it (framework plan, Table 60).
    PassConfig pass_cfg = {0.002, 0.0, 0.0, 0};
    double pass_gain_limit_db = 0.0;
    // The streams the pass-through's Delta (pass_cfg.delta, from code 35) was set for. Delta belongs to the sessions it
    // was measured on: when either stream is opened again or starts a new session, the pass-through's Delta goes back
    // to 0 until code 35 brings a new one (framework_plan.md, Section 160.7, the user's choice). The other users of
    // Delta (the lock-in, the fast demodulators, the generator trigger) keep the offset in force, as before.
    FraStreamKeys pass_delta_keys;
    uint64_t last_beat[kClientSlots] = {}, beat_seen_ms[kClientSlots] = {};
    uint64_t duplex_said = 0;  // the duplex loop's phase window last printed (0: none since the input joined)
    uint64_t since = 0, t_state = 0, t_clients = 0, t_effects = 0, t_volume = 0;
#if defined(__ANDROID__)
    uint64_t devices_seen = 0;  // the app's device reports already listed (framework_plan.md, Section 159.34)
#endif
    VolumeSeen vol_in, vol_out;  // the last Windows volume settings read for the input and the output
    bool shutdown = false;
    FraRun fra;
    fra.urgent_stop = &urgent->stop_requested;
    fra.pilot_search_extra_s = std::max(0.0, o.pilot_search_s - 0.5);  // --pilot-search-s (plan Section 89.9)
    uint64_t seen_stop = 0;
    uint64_t stop_drops_said = 0;  // starts the render thread dropped because a Stop overtook them, as logged
    auto observe_stop = [&]() {
        const uint64_t requested = urgent->stop_requested.load(std::memory_order_acquire);
        if (requested != seen_stop) {
            seen_stop = requested;
            if (queue != nullptr) gen_commands_forget_posted(queue);  // the stop ends them all (RACE-4)
            fra_cancel(fra, queue);
            for (int& owner : tone_owner) owner = -1;
            for (int& owner : source_owner) owner = -1;
        }
        return queue && queue->stop_seen.load(std::memory_order_acquire) != seen_stop;
    };
    int fra_owner = -1;
    // The input and output streams' generation and session (StreamStatus): the FRA keeps a delay alignment for these
    // (framework_plan.md, Section 89). Only while both streams are open.
    auto fra_keys = [&]() {
        FraStreamKeys k;
        if (in.slot >= 0 && rslot >= 0) {
            k.in_generation = host_status(&host, in.slot)->generation;
            k.in_session = host_status(&host, in.slot)->session;
            k.out_generation = host_status(&host, rslot)->generation;
            k.out_session = host_status(&host, rslot)->session;
        }
        return k;
    };
    // On ASIO the rings are tied (framework_plan.md, Section 110.19, design C): the FRA maps the output onto the input
    // by the rings' shift and the driver's latencies instead of through the time stamps. Set with fra_keys before a run.
    auto fra_tie = [&]() {
        fra.tied = false;
        fra.tied_offset = 0;
#ifdef SCM_ASIO
        const AsioCore& ac = asio_stream.core;
        if (asio_mode() && ac.ring_shift_valid.load(std::memory_order_acquire)) {
            fra.tied = true;
            fra.tied_offset = ac.ring_shift.load(std::memory_order_relaxed) +
                              static_cast<int64_t>(ac.in_latency.load(std::memory_order_relaxed)) +
                              static_cast<int64_t>(ac.out_latency.load(std::memory_order_relaxed));
        }
#endif
    };
    auto fail = [](CommandRecord* r, uint32_t* status, int32_t code, const char* text) {
        reply(r, code, text);
        *status = CS_FAILED;
    };
    // Reopen the input (Section 17): the live processing of the old slot is freed first and set up for the new one.
    // rate: the exclusive-mode rate to ask from now on (0: the one asked so far); buffer_ms: the buffer (input_reopen)
    auto reopen_input = [&](const wchar_t* device, ShareMode sh, ProcessingMode pm, bool held, char* e,
                            size_t elen, uint32_t rate = 0, double buffer_ms = -1.0) -> bool {
        fra_cancel(fra, queue);
        if (fra.worker.joinable()) fra.worker.join();
        if (!pass_detach()) {  // the render thread may still read the old input: nothing is closed (RACE-9)
            std::snprintf(e, elen, "%s", kOutputBusy);
            return false;
        }
        live_detach();
        const bool ok = input_reopen(&in, &host, o, device, sh, pm, held, e, elen, rate, buffer_ms);
        if (in.slot >= 0) live_attach();
        pass_attach();
        devices_mark();
        controls_update(true, true);
        host_publish_state(&host);
        return ok;
    };
    // A shared hardware clock makes a rate change one operation. Close playback first and
    // restore capture before playback if the second half fails. The old generator is gone
    // even on rollback, so the gateway must clear its playing flags in either case.
    // in_buffer, out_buffer: the buffers to ask from now on (ms, 0 the mode's default; negative: the ones asked so far)
    auto reopen_pair = [&](const wchar_t* input_id, const wchar_t* output_id, uint32_t rate, double in_buffer = -1.0,
                           double out_buffer = -1.0) {
        const std::wstring old_in(in.ws.id), old_out(rs.id);
        const uint32_t old_in_rate = g_rate_req[0], old_out_rate = g_rate_req[1];
        const double old_in_buffer = g_buffer_req[0], old_out_buffer = g_buffer_req[1];
        const ShareMode old_in_share = in.share, old_out_share = render_share;
        const ProcessingMode old_processing = in.processing;
        for (int& k : tone_owner) k = -1;
        for (int& k : source_owner) k = -1;
        if (scope.set && scope.s.scope.trigger.type == TRIG_GENERATOR) scope.tone_step = ~0ull;
        if (rectrig.k.set && rectrig.k.s.scope.trigger.type == TRIG_GENERATOR) rectrig.k.tone_step = ~0ull;
        render_close();
        bool ok = reopen_input(input_id, SHARE_EXCLUSIVE, PROC_RAW, sysfx_held, err, sizeof(err), rate, in_buffer);
        if (ok) {
            g_rate_req[1] = rate;
            if (out_buffer >= 0.0) g_buffer_req[1] = out_buffer;
            ok = render_open(output_id, SHARE_EXCLUSIVE, err, sizeof(err));
            if (!ok) {
                char why[160];
                // the old rate also when the request had changed the input's device (input_reopen takes a new
                // device's rate from its argument)
                g_rate_req[0] = old_in_rate;
                if (!reopen_input(old_in.c_str(), old_in_share, old_processing, sysfx_held, why, sizeof(why),
                                  old_in_rate, old_in_buffer))
                    std::printf("restoring input: %s\n", why);
            }
        }
        if (!ok) {
            std::printf("changing rate: %s\n", err);
            g_rate_req[1] = old_out_rate;
            g_buffer_req[1] = old_out_buffer;
            char why[160];
            if (!render_open(old_out.c_str(), old_out_share, why, sizeof(why)))
                std::printf("restoring output: %s\n", why);
        }
        if (rslot >= 0) render_start();
        devices_mark();
        host_publish_state(&host);
        return ok;
    };
#ifdef SCM_ASIO
    // Codes 60 and 64 with the mode ASIO (framework_plan.md, Section 110.19): both directions onto one driver, the one
    // named at the rate and buffer asked (0: the rate the driver runs at, the driver's preferred size). What runs is
    // closed first: the WASAPI streams, kept for going back (before_asio), or the driver in use. Both slots open on the
    // driver as one stream; the generator is made again, so every tone and source stops. If the driver cannot be
    // opened, what ran is opened again. The FRA, the pass-through's input and the live processing follow the streams,
    // as for reopen_pair.
    auto asio_streams_up = [&](char* e, size_t elen) -> bool {  // the slots on the open driver, started
        bool ok = input_open(&in, &host, o, nullptr, SHARE_EXCLUSIVE, PROC_RAW, false, e, elen);
        char e2[256] = {};
        if (!render_open(nullptr, SHARE_EXCLUSIVE, e2, sizeof(e2))) {
            if (ok) std::snprintf(e, elen, "%s", e2);
            ok = false;
        }
        if (in.slot >= 0) input_start(&in, &host);
        if (rslot >= 0) render_start();
        if ((in.slot >= 0 || rslot >= 0) && !asio_run(&host, in.slot, rslot, e2, sizeof(e2))) {
            std::snprintf(e, elen, "%s", e2);
            ok = false;
        }
        asio_resets_served = asio_stream.reset_requests.load();
        asio_latencies_served = asio_stream.latency_requests.load();
        return ok;
    };
    auto streams_down = [&]() -> bool {  // everything that runs closed; false (nothing closed) if the render thread
        fra_cancel(fra, queue);           // still holds the pass-through's input (RACE-9)
        if (fra.worker.joinable()) fra.worker.join();
        if (asio_mode()) asio_halt();
        if (!pass_detach()) return false;
        live_detach();
        for (int& k : tone_owner) k = -1;  // the generator is made again: every tone and source stops
        for (int& k : source_owner) k = -1;
        if (scope.set && scope.s.scope.trigger.type == TRIG_GENERATOR) scope.tone_step = ~0ull;
        if (rectrig.k.set && rectrig.k.s.scope.trigger.type == TRIG_GENERATOR) rectrig.k.tone_step = ~0ull;
        input_close(&in, &host);
        render_close();
        if (asio_mode()) {
            asio_ctl.run([&] { asio_stream_close(&asio_stream); });
            g_asio = nullptr;
        }
        return true;
    };
    auto streams_after = [&]() {
        if (in.slot >= 0) live_attach();
        pass_attach();
        // the drivers' records again, the one in use from its open stream at the rate it runs at; no driver is loaded
        if (dev_map.base != nullptr) {
            std::vector<DeviceRecord> extra;
            asio_device_records(&asio_ctl, asio_mode() ? &asio_stream : nullptr, &asio_described, &extra, false);
            device_list_set_extra(dev_map.base, extra.data(), static_cast<uint32_t>(extra.size()),
                                  in.slot >= 0 ? in.ws.id : nullptr, rslot >= 0 ? rs.id : nullptr);
        }
        controls_update(true, true);
        host_publish_state(&host);
    };
    auto use_asio = [&](const char* driver, double rate, int32_t size, char* e, size_t elen) -> bool {
        if (!asio_ok) {
            std::snprintf(e, elen, "the ASIO control thread did not start");
            return false;
        }
        const bool was_asio = asio_mode();
        const std::string old_driver = was_asio ? asio_stream.driver : "";
        const double old_rate = was_asio ? asio_stream.rate : 0.0;
        const int32_t old_size = was_asio ? asio_stream.size : 0;
        if (!was_asio) {  // the WASAPI streams, to go back to
            before_asio.have_in = in.slot >= 0;
            before_asio.have_out = rslot >= 0;
            if (in.slot >= 0) {
                before_asio.in_id = in.ws.id;
                before_asio.in_share = in.share;
                before_asio.in_processing = in.processing;
            }
            if (rslot >= 0) {
                before_asio.out_id = rs.id;
                before_asio.out_share = render_share;
            }
        }
        if (!streams_down()) {
            std::snprintf(e, elen, "%s", kOutputBusy);
            return false;
        }
        bool opened = false;
        asio_ctl.run([&] { opened = asio_stream_open(&asio_stream, driver, asio_ctl.window(), rate, size, e, elen); });
        bool ok = opened;
        if (opened) {
            g_asio = &asio_stream;
            ok = asio_streams_up(e, elen);
            asio_print();
        } else {  // what ran before, again
            std::printf("ASIO: %s\n", e);
            char e2[256];
            bool back = false;
            if (was_asio) {
                asio_ctl.run([&] {
                    back = asio_stream_open(&asio_stream, old_driver.c_str(), asio_ctl.window(), old_rate, old_size, e2,
                                            sizeof(e2));
                });
                if (back) {
                    g_asio = &asio_stream;
                    back = asio_streams_up(e2, sizeof(e2));
                }
            } else {
                back = true;
                if (before_asio.have_in && !input_open(&in, &host, o, before_asio.in_id.c_str(), before_asio.in_share,
                                                       before_asio.in_processing, sysfx_held, e2, sizeof(e2)))
                    back = false;
                if (before_asio.have_out &&
                    !render_open(before_asio.out_id.c_str(), before_asio.out_share, e2, sizeof(e2)))
                    back = false;
                if (in.slot >= 0) input_start(&in, &host);
                if (rslot >= 0) render_start();
            }
            if (!back) std::printf("the streams could not be opened again as they were: %s\n", e2);
        }
        streams_after();
        return ok;
    };
    // Codes 60 and 64 with a WASAPI mode while a driver is in use: the driver is closed and the direction asked opens
    // on the endpoint named (null or empty: the default), in the mode asked. If it cannot, the driver opens again as it
    // was. The other direction goes back to what it used before the driver (before_asio), else to the default endpoint
    // in the engine's own mode for it; if neither opens, the engine runs without it (plan Section 62).
    auto leave_asio = [&](bool input_asked, const wchar_t* dev, ShareMode sh, ProcessingMode pm, char* e,
                          size_t elen) -> bool {
        const std::string old_driver = asio_stream.driver;
        const double old_rate = asio_stream.rate;
        const int32_t old_size = asio_stream.size;
        if (!streams_down()) {
            std::snprintf(e, elen, "%s", kOutputBusy);
            return false;
        }
        const bool asked = input_asked ? input_open(&in, &host, o, dev, sh, pm, false, e, elen)
                                       : render_open(dev, sh, e, elen);
        if (!asked) {
            log_status("opening the %s: %s; the ASIO driver is opened again", input_asked ? "input" : "output", e);
            char e2[256] = {};
            bool back = false;
            asio_ctl.run([&] {
                back = asio_stream_open(&asio_stream, old_driver.c_str(), asio_ctl.window(), old_rate, old_size, e2,
                                        sizeof(e2));
            });
            if (back) {
                g_asio = &asio_stream;
                back = asio_streams_up(e2, sizeof(e2));
                asio_print();
            }
            if (!back) log_status("ASIO: the driver could not be opened again: %s", e2);
            streams_after();
            return false;
        }
        char e2[256] = {};
        if (input_asked) {
            const bool out_ok =
                (before_asio.have_out && render_open(before_asio.out_id.c_str(), before_asio.out_share, e2, sizeof(e2))) ||
                render_open(nullptr, o.render_share, e2, sizeof(e2));
            if (!out_ok) log_status("the output could not be opened: %s; the engine runs without one", e2);
        } else {
            const bool in_ok = (before_asio.have_in && input_open(&in, &host, o, before_asio.in_id.c_str(),
                                                                   before_asio.in_share, before_asio.in_processing,
                                                                   false, e2, sizeof(e2))) ||
                               input_open(&in, &host, o, nullptr, o.capture_share, o.processing, false, e2, sizeof(e2));
            if (!in_ok) log_status("the input could not be opened: %s; the engine runs without one", e2);
        }
        if (in.slot >= 0) input_start(&in, &host);
        if (rslot >= 0) render_start();
        if (in.slot >= 0) print_stream("input", in.ws);
        if (rslot >= 0) print_stream("output", rs);
        streams_after();
        return true;
    };
    // Codes 60 and 64 with the mode ASIO (iargs[0] = 3): the driver the text names ("asio:" and its name), at the rate
    // in args[0] (0: the rate it runs at now, if it is the driver in use, else the driver's own) and the buffer in
    // args[1] (frames per half; 0: the size asked so far, negative: the driver's preferred size). Both directions and
    // the generator are new: the reply "input and output reopened" tells the gateway so. Leaving a Windows endpoint
    // puts its enhancements back if the engine had switched them off, as moving the input to another endpoint does.
    auto asio_command = [&](CommandRecord* r, uint32_t* status, double rq, double bq) {
        char name[128];
        if (!asio_name_of_text(r->text, sizeof(r->text), name, sizeof(name))) {
            fail(r, status, 2, "no ASIO driver named");
            return;
        }
        const bool same = asio_mode() && std::strcmp(name, asio_stream.driver) == 0;
        const double rate = rq != 0 ? rq : (same ? asio_stream.rate : 0.0);
        const int32_t old_size_req = asio_size_req;
        if (bq > 0) asio_size_req = static_cast<int32_t>(bq);
        else if (bq < 0) asio_size_req = 0;
        if (sysfx_held && !asio_mode() && in.slot >= 0 && sysfx_restore(in.ws.id, journal, err, sizeof(err)) == 0) {
            sysfx_held = false;
            sysfx_owner = -1;
        }
        char e[256] = {};
        if (use_asio(name, rate, asio_size_req, e, sizeof(e))) {
            r->results[0] = in.slot;
            r->results[1] = rslot;
            reply(r, 0, "input and output reopened");
            return;
        }
        asio_size_req = old_size_req;
        log_status("ASIO: %s", e);
        fail(r, status, 6, std::strcmp(e, kOutputBusy) == 0 ? kOutputBusy : "ASIO failed; see the console");
    };
#endif
    // SCM_TEST_DEVICE_LOSS=input:S or output:S: that stream ends S seconds after the start as a lost device would,
    // to check the path below without unplugging anything (plan Section 61).
    int loss_test = -1;  // 0 the input, 1 the output; -1 none
    uint64_t loss_test_ms = 0;
    if (const char* lt = std::getenv("SCM_TEST_DEVICE_LOSS")) {
        const bool output = std::strncmp(lt, "output:", 7) == 0;
        if (output || std::strncmp(lt, "input:", 6) == 0) {
            loss_test = output ? 1 : 0;
            loss_test_ms = now_ms() + static_cast<uint64_t>(1000.0 * std::atof(lt + (output ? 7 : 6)));
            std::printf("test: the %s stream will end as a lost device would, at SCM_TEST_DEVICE_LOSS=%s\n",
                        output ? "output" : "input", lt);
        }
    }
    bool in_lost_said = false, out_lost_said = false;  // the loss of the stream now open has been dealt with
    // A console line for each drop and each run of zeros (framework_plan.md, Section 110.21): the events of the
    // control ring that say frames were lost, dropped or skipped, in either direction
    // and on WASAPI, ALSA or an ASIO driver alike, and the input's runs of exact zeros (Section 77), each with the moment
    // it happened as well as it can be known. That moment is the frame's time from the stream's block records, that is
    // the packets' time stamps (on an ASIO driver the callbacks' times smoothed, Section 110.20; blocks_time_of), else
    // the event's own stamp, else the moment the line is written, which the line then says. It is given as the local
    // time of day to the millisecond, beside the frame's index in the stream's ring, which a recording keeps. A run of
    // zeros that starts on several channels at one frame is one line. At most kEventLines lines a second; the rest are
    // counted in a line of their own. The "input warnings" line with the counts stays.
    constexpr uint32_t kEventLines = 20;
    uint64_t ev_next = 0;           // the next event of the ring to read
    uint64_t ev_stuck_ms = 0;       // since when ev_next could not be read (a writer may have given it up: events.h)
    uint64_t ev_window_ms = 0;      // the second the line count belongs to
    uint32_t ev_lines = 0;          // lines written in it
    uint64_t ev_held = 0;           // events of it past the limit, not written
    std::vector<BlockRecord> ev_blocks(1024);
    uint64_t ev_gap_end = ~0ull;    // where the last gap ended, and in which stream: the driver's discontinuity mark on
    uint32_t ev_gap_stream = ~0u;   // the packet after a gap (an ASIO driver's jump, a WASAPI glitch) adds nothing to it
    struct ZeroRuns {               // runs of zeros at one frame, on one or more channels, gathered into one line
        bool on = false;
        uint32_t stream = 0, rate = 0, channels = 0;
        uint64_t index = 0, length = 0, moment = 0;
        std::vector<uint32_t> list;
    } ev_zero;
    auto ev_say = [&](const char* fmt, ...) {
        if (ev_lines >= kEventLines) {
            ++ev_held;
            return;
        }
        ++ev_lines;
        char line[400];
        va_list ap;
        va_start(ap, fmt);
        std::vsnprintf(line, sizeof(line), fmt, ap);
        va_end(ap);
        log_status("%s", line);
    };
    // The local time of day of a moment of the packets' clock, from the two clocks read together; "?" for none.
    auto ev_clock = [](uint64_t moment, uint64_t mono_now, uint64_t utc_now, char* out, size_t n) {
        if (moment == 0) {
            std::snprintf(out, n, "?");
            return;
        }
        const int64_t back = static_cast<int64_t>(mono_now - moment);  // positive: before now
        unsigned h = 0, m = 0, s = 0, ms = 0;
        plat_local_clock(static_cast<uint64_t>(static_cast<int64_t>(utc_now) - back), &h, &m, &s, &ms);
        std::snprintf(out, n, "%02u:%02u:%02u.%03u", h, m, s, ms);
    };
    auto ev_duration = [](uint64_t frames, uint32_t rate, char* out, size_t n) {
        if (rate == 0) out[0] = 0;
        else if (frames >= rate) std::snprintf(out, n, " (%.3f s)", static_cast<double>(frames) / rate);
        else std::snprintf(out, n, " (%.3f ms)", 1000.0 * static_cast<double>(frames) / rate);
    };
    auto events_to_console = [&](uint64_t t_ms) {
        EventRing* er = &host.control.events;
        if (t_ms - ev_window_ms >= 1000) {  // the second's limit: what it held back is said once it ends
            if (ev_held > 0)
                log_status("%llu more drop or zero-run event(s) in the second before were not written here; the "
                           "streams' counters keep them", static_cast<unsigned long long>(ev_held));
            ev_window_ms = t_ms;
            ev_lines = 0;
            ev_held = 0;
        }
        const uint64_t count = event_count(er);
        if (ev_next >= count) return;
        const uint64_t cap = er->hdr->capacity;
        if (count - ev_next > cap) {  // the ring went round before the console read them
            log_status("%llu event(s) were overwritten before the console read them",
                       static_cast<unsigned long long>(count - ev_next - cap));
            ev_next = count - cap;
        }
        const uint64_t mono_now = plat_monotonic_100ns(), utc_now = plat_utc_100ns();
        auto rate_of = [&](uint32_t stream) -> uint32_t {
            return stream < kMaxStreams && host.slots[stream].open && host.slots[stream].views.hdr != nullptr
                       ? host.slots[stream].views.hdr->sample_rate
                       : 0u;
        };
        auto moment_of = [&](const EventData& e) -> uint64_t {
            uint64_t moment = 0;
            if (const uint32_t rate = rate_of(e.stream)) {
                bool complete = false;
                const uint64_t n = blocks_copy_since(&host.slots[e.stream].views.blocks, e.index, ev_blocks.data(),
                                                     ev_blocks.size(), &complete);
                moment = blocks_time_of(ev_blocks.data(), n, e.index, rate);
            }
            return moment != 0 ? moment : e.qpc_100ns;
        };
        auto flush_zero = [&]() {
            if (!ev_zero.on) return;
            ev_zero.on = false;
            char when[32], dur[32], who[96];
            ev_clock(ev_zero.moment, mono_now, utc_now, when, sizeof(when));
            const size_t k = ev_zero.list.size();
            if (k == 1) {
                std::snprintf(who, sizeof(who), "channel %u", ev_zero.list[0] + 1);
            } else if (ev_zero.channels > 1 && k == ev_zero.channels) {
                std::snprintf(who, sizeof(who), "all %zu channels", k);
            } else {
                size_t used = static_cast<size_t>(std::snprintf(who, sizeof(who), "channels"));
                for (size_t i = 0; i < k && used < sizeof(who); ++i)
                    used += static_cast<size_t>(std::snprintf(who + used, sizeof(who) - used, "%s%u",
                                                              i == 0 ? " " : i + 1 == k ? " and " : ", ",
                                                              ev_zero.list[i] + 1));
            }
            if (ev_zero.length == 0) {
                ev_say("input: %s exactly zero from %s, longer than %u frames so far (frame %llu)", who, when,
                       kZeroRunFlag, static_cast<unsigned long long>(ev_zero.index));
            } else {
                ev_duration(ev_zero.length, ev_zero.rate, dur, sizeof(dur));
                ev_say("input: %s exactly zero from %s for %llu frames%s (frame %llu)", who, when,
                       static_cast<unsigned long long>(ev_zero.length), dur,
                       static_cast<unsigned long long>(ev_zero.index));
            }
            ev_zero.list.clear();
        };
        for (; ev_next < count; ++ev_next) {
            EventData e;
            if (!event_read(er, ev_next, &e)) {  // still being written, or given up: waited for up to 100 ms
                if (ev_stuck_ms == 0) ev_stuck_ms = t_ms;
                if (t_ms - ev_stuck_ms < 100) break;
                ev_stuck_ms = 0;
                continue;
            }
            ev_stuck_ms = 0;
            if (e.code == EV_ZERO_RUN) {
                if (ev_zero.on && (ev_zero.stream != e.stream || ev_zero.index != e.index || ev_zero.length != e.arg1))
                    flush_zero();
                if (!ev_zero.on) {
                    ev_zero.on = true;
                    ev_zero.stream = e.stream;
                    ev_zero.index = e.index;
                    ev_zero.length = e.arg1;
                    ev_zero.rate = rate_of(e.stream);
                    ev_zero.channels = ev_zero.rate != 0 ? host.slots[e.stream].views.ring.channels : 0u;
                    ev_zero.moment = moment_of(e);
                }
                ev_zero.list.push_back(static_cast<uint32_t>(e.arg0));
                continue;
            }
            const bool wanted = e.code == EV_GAP || e.code == EV_LONG_GAP || e.code == EV_POSITION_BACK ||
                                e.code == EV_TIME_MISMATCH || e.code == EV_REFUSED || e.code == EV_REPEAT_DROPPED ||
                                e.code == EV_DISCONTINUITY || e.code == EV_UNDERRUN;
            if (!wanted) continue;
            flush_zero();
            if (e.code == EV_DISCONTINUITY && e.stream == ev_gap_stream && e.index == ev_gap_end) continue;
            const uint32_t rate = rate_of(e.stream);
            const uint64_t moment = moment_of(e);
            char when[48], dur[32];
            ev_clock(moment, mono_now, utc_now, when, sizeof(when));
            if (moment == 0) {  // no time stamp at all: the moment the line is written
                unsigned h = 0, m = 0, s = 0, ms = 0;
                plat_local_clock(utc_now, &h, &m, &s, &ms);
                std::snprintf(when, sizeof(when), "%02u:%02u:%02u.%03u (read then; no time stamp)", h, m, s, ms);
            }
            const auto idx = static_cast<unsigned long long>(e.index);
            switch (e.code) {
            case EV_GAP:
                ev_duration(e.arg0, rate, dur, sizeof(dur));
                ev_say("input: %llu frames%s missing at %s, written as zeros%s (frame %llu)",
                       static_cast<unsigned long long>(e.arg0), dur, when,
                       e.arg1 ? ", after a packet refused" : "", idx);
                ev_gap_stream = e.stream;
                ev_gap_end = e.index + e.arg0;
                break;
            case EV_LONG_GAP:
                ev_duration(e.arg0, rate, dur, sizeof(dur));
                ev_say("input: %llu frames%s missing at %s, more than a gap may be: a new session starts (frame %llu)",
                       static_cast<unsigned long long>(e.arg0), dur, when, idx);
                break;
            case EV_POSITION_BACK:
                ev_say("input: the device's position went back by %llu frames at %s: a new session starts (frame "
                       "%llu)", static_cast<unsigned long long>(e.arg1), when, idx);
                break;
            case EV_TIME_MISMATCH:
                ev_say("input: a packet of %llu frames dropped at %s, its position and time stamp %lld frames apart "
                       "(frame %llu)", static_cast<unsigned long long>(e.arg1), when,
                       static_cast<long long>(static_cast<int64_t>(e.arg0)), idx);
                break;
            case EV_REFUSED:
                ev_say("input: a packet of %llu frames refused at %s, the ring's lossless reader behind (frame %llu)",
                       static_cast<unsigned long long>(e.arg1), when, idx);
                break;
            case EV_REPEAT_DROPPED:
                ev_say("input: a packet of %llu frames that repeated the one before dropped at %s, the first in this "
                       "session (frame %llu)", static_cast<unsigned long long>(e.arg1), when, idx);
                break;
            case EV_DISCONTINUITY:
                ev_say("%s: the driver marked a discontinuity at %s (frame %llu)",
                       e.stream == static_cast<uint32_t>(rslot) ? "output" : "input", when, idx);
                break;
            case EV_UNDERRUN:
                if (e.arg0 > 0) {
                    ev_duration(e.arg0, rate, dur, sizeof(dur));
                    ev_say("output: %llu frames%s skipped at %s, the device ran out of frames (frame %llu)",
                           static_cast<unsigned long long>(e.arg0), dur, when, idx);
                } else {
                    ev_say("output: the device ran out of frames at %s (frame %llu)", when, idx);
                }
                break;
            default:
                break;
            }
        }
        flush_zero();
    };
    while (!g_stop.load() && !shutdown) {
        observe_stop();
        if (pass_cfg.delta != 0.0 && !(fra_keys() == pass_delta_keys)) {  // a stream was opened again (Section 160.7)
            pass_cfg.delta = 0.0;
            if (pass_cfg.latency_s > 0.0) pass_configure(g_pass, &pass_cfg);  // a latency set is chosen anew
            std::printf("a stream was opened again: the pass-through's Delta is 0 until code 35 sets it again\n");
        }
        if (queue != nullptr) {
            gen_commands_accept(queue);  // the FRA's next steps are stamped with the stop applied now (RACE-3)
            const uint64_t d = queue->dropped_by_stop.load(std::memory_order_relaxed);
            if (d > stop_drops_said)
                log_status("Stop overtook %llu start(s) taken before it; the render thread dropped them",
                           static_cast<unsigned long long>(d - stop_drops_said));
            stop_drops_said = d;
        }
        fra_poll(fra, queue, host.results);
        // a refinement pass the FRA's worker asked for, posted as its stepped sine (plan Section 108.10)
        if (queue != nullptr) fra_refine_poll(fra, staging, *queue, &gfbank);
        const uint64_t t = now_ms();
        uint64_t number = 0;
        while (CommandRecord* r = command_next(&cmd, t, 1000, &since, &number)) {
            uint32_t status = CS_DONE;
            const bool settling = observe_stop();
            if (settling && (r->code == CMD_TONE_SET || r->code == CMD_SOURCE_SET ||
                             r->code == CMD_FRA_START || r->code == CMD_FRA_SWEEP_START ||
                             (r->code == CMD_FRA_ALIGN && r->iargs[0] == 1))) {
                fail(r, &status, 6, "Stop still settling. Try again.");
                command_finish(&cmd, r, number, status);
                continue;
            }
            if (queue != nullptr) gen_commands_accept(queue);  // what it posts carries the stop applied now (RACE-3)
            char detail[768] = "";
#define DETAIL(...) detailf(detail, sizeof(detail), __VA_ARGS__)
            switch (r->code) {
            case CMD_PING:
                r->results[0] = static_cast<double>(host.control.hdr->heartbeat.load(std::memory_order_relaxed));
                reply(r, 0, "pong");
                break;
            case CMD_TONE_SET:
            case CMD_TONE_OFF: {
                if (!output_running()) {
                    fail(r, &status, 1, rslot < 0 ? "no output stream" : "output device disconnected");
                    break;
                }
                if (r->target >= kMaxTones) {
                    fail(r, &status, 2, "tone number out of range");
                    break;
                }
                GenCommand c = {};
                c.tone = r->target;
                c.kind = r->code == CMD_TONE_SET ? GC_TONE_SET : GC_TONE_OFF;
                const char* text = r->code == CMD_TONE_SET ? "tone set" : "tone off";
                if (r->code == CMD_TONE_SET) {
                    double f = r->args[0], a = r->args[1];
                    if (!(f > 0.0 && f < 0.5 * rs.rate) || !(a >= 0.0)) {
                        DETAIL("requested: tone %u at %g Hz, amplitude %g FS peak; allowed: above 0 and below %g Hz, "
                               "amplitude 0 or more", r->target, f, a, 0.5 * rs.rate);
                        fail(r, &status, 3, "freq or amplitude out of range");
                        break;
                    }
                    if (a > limit) {
                        DETAIL("clipped: tone %u amplitude %g -> %g FS peak (the level limit, %.2f dBFS)", r->target, a,
                               limit, 20.0 * std::log10(limit));
                        a = limit;
                        text = "held at the level limit";
                    }
                    c.freq_hz = f;
                    c.amplitude = a;
                    c.phase_rad = std::isfinite(r->args[2]) ? r->args[2] : 0.0;  // at output frame 0 (Section 8.6)
                    // iargs[1] bit 0: a change of frequency with the phase running on, a knob's step; the phase in
                    // args[2] is then not used (framework_plan.md, Section 154)
                    c.continuous = (r->iargs[1] & 1) != 0 ? 1u : 0u;
                    // the outputs of the mask that the stream has; 0 plays on none, as a row that only modulates
                    // another (interfaces.md, Section 5; framework_plan.md, Section 119)
                    c.channel_mask = static_cast<uint32_t>(r->iargs[0]) & all_channels;
                    r->results[1] = a;
                }
                // a Stop since the command was taken: the start is refused (race_audit.md, RACE-3)
                if (r->code == CMD_TONE_SET && urgent->stop_requested.load(std::memory_order_acquire) != seen_stop) {
                    fail(r, &status, 6, "Stopped while starting.");
                    break;
                }
                if (!gen_commands_post(queue, &c)) {
                    fail(r, &status, 4, "output queue full");
                    break;
                }
                tone_owner[c.tone] = r->code == CMD_TONE_SET ? static_cast<int>(r->client) : -1;
                r->results[0] = static_cast<double>(
                    host.slots[rslot].views.ring.counts->write_count.load(std::memory_order_acquire));
                reply(r, 0, text);
                break;
            }
            case CMD_SCOPE_SET: {
                if (!live_ready) {
                    fail(r, &status, 1, "no input stream");
                    break;
                }
                LiveScopeSettings s = {};
                const uint64_t span = frames_of(r->args[0], fs_in);
                const uint64_t code = static_cast<uint64_t>(r->iargs[0]);
                const uint32_t type = code & 0xFF, slope = (code >> 8) & 0xFF, mode = (code >> 16) & 0xFF;
                const uint32_t sub = (code >> 24) & 0xFF;
                if (span < 2 || span > max_trace) {
                    DETAIL("requested: span %g s = %llu frames; allowed: 2 to %llu frames", r->args[0],
                           static_cast<unsigned long long>(span), static_cast<unsigned long long>(max_trace));
                    fail(r, &status, 3, "scope span out of range");
                    break;
                }
                if (type > TRIG_GENERATOR || slope > SLOPE_EITHER || mode > TRIG_FREE || sub > PULSE_OUTSIDE) {
                    DETAIL("requested: trigger type %u (0 to %u), slope %u (0 to %u), mode %u (0 to %u), condition %u "
                           "(0 to %u)", type, static_cast<unsigned>(TRIG_GENERATOR), slope,
                           static_cast<unsigned>(SLOPE_EITHER), mode, static_cast<unsigned>(TRIG_FREE), sub,
                           static_cast<unsigned>(PULSE_OUTSIDE));
                    fail(r, &status, 3, "trigger kind out of range");
                    break;
                }
                if (static_cast<uint32_t>(r->iargs[1]) >= live.channels) {
                    DETAIL("requested: trigger channel %lld (from 0); the input stream has %u channels",
                           static_cast<long long>(r->iargs[1]), live.channels);
                    fail(r, &status, 3, "trigger channel not in input");
                    break;
                }
                double pre = r->args[1];
                if (pre < 0.0 || pre > 1.0)
                    DETAIL("clipped: trigger position %g -> %g of the span (0 to 1)", pre, pre < 0.0 ? 0.0 : 1.0);
                pre = pre < 0.0 ? 0.0 : (pre > 1.0 ? 1.0 : pre);
                s.scope.span = span;
                s.scope.pre_frames = static_cast<uint64_t>(std::llround(pre * static_cast<double>(span)));
                s.scope.mode = static_cast<TriggerMode>(mode);
                s.scope.holdoff = frames_of(r->args[4], fs_in);
                s.scope.auto_timeout = frames_of(r->args[5] > 0.0 ? r->args[5] : kAutoTimeoutS, fs_in);
                TriggerConfig* tc = &s.scope.trigger;
                trigger_from_command(r, fs_in, tc);
                if (r->args[3] < 0.0) DETAIL("clipped: hysteresis %g -> 0 FS (0 or more)", r->args[3]);
                s.max_points = static_cast<uint32_t>(r->iargs[2]);
                const char* text = "scope set";
                scope.tone = static_cast<uint32_t>(r->iargs[3] & 0xFF);
                if (type == TRIG_GENERATOR) {
                    // The trigger phase in 1/65536 of a cycle, as a 64-bit phase: phase16 * 2^48.
                    tc->ref_phase = static_cast<uint64_t>((r->iargs[3] >> 8) & 0xFFFF) << 48;
                    if (!fill_generator_reference(queue, scope.tone, delta, tc, &scope))
                        text = "scope set; trigger tone silent";
                }
                if (!live_set_scope(&live, &s)) {
                    DETAIL("requested: span %llu frames, %u points; the results mapping limits both",
                           static_cast<unsigned long long>(s.scope.span), s.max_points);
                    fail(r, &status, 3, "span or points out of range");
                    break;
                }
                scope.set = true;
                scope.s = s;
                r->results[0] = static_cast<double>(span);
                reply(r, 0, text);
                break;
            }
            case CMD_REC_TRIGGER_SET: {  // the recording trigger (recording.md, Section 7; interfaces.md, 15.6)
                if (!live_ready || !live.rectrig_ready) {
                    fail(r, &status, 1, "no input stream");
                    break;
                }
                const uint64_t code = static_cast<uint64_t>(r->iargs[0]);
                const uint32_t type = code & 0xFF, slope = (code >> 8) & 0xFF, sub = (code >> 24) & 0xFF;
                if (type > TRIG_GENERATOR || slope > SLOPE_EITHER || sub > PULSE_OUTSIDE) {
                    DETAIL("requested: trigger type %u (0 to %u), slope %u (0 to %u), condition %u (0 to %u)", type,
                           static_cast<unsigned>(TRIG_GENERATOR), slope, static_cast<unsigned>(SLOPE_EITHER), sub,
                           static_cast<unsigned>(PULSE_OUTSIDE));
                    fail(r, &status, 3, "trigger kind out of range");
                    break;
                }
                if (static_cast<uint64_t>(r->iargs[1]) >= live.channels) {
                    DETAIL("requested: trigger channel %lld (from 0); the input stream has %u channels",
                           static_cast<long long>(r->iargs[1]), live.channels);
                    fail(r, &status, 3, "trigger channel not in input");
                    break;
                }
                const double gap_s = r->args[0] > 0.0 ? r->args[0] : kRecTrigMinGapS;
                if (!std::isfinite(gap_s) || gap_s > 1.0) {
                    DETAIL("requested: minimum gap %g s; allowed: up to 1 s (0 or less: %g s)", r->args[0],
                           kRecTrigMinGapS);
                    fail(r, &status, 3, "minimum gap out of range");
                    break;
                }
                TriggerConfig tc = {};
                trigger_from_command(r, fs_in, &tc);
                if (r->args[3] < 0.0) DETAIL("clipped: hysteresis %g -> 0 FS (0 or more)", r->args[3]);
                const char* text = "recording trigger set";
                rectrig.k.tone = static_cast<uint32_t>(r->iargs[3] & 0xFF);
                if (type == TRIG_GENERATOR) {  // the phase in 1/65536 of a cycle, as for the scope
                    tc.ref_phase = static_cast<uint64_t>((r->iargs[3] >> 8) & 0xFFFF) << 48;
                    if (!fill_generator_reference(queue, rectrig.k.tone, delta, &tc, &rectrig.k))
                        text = "set; trigger tone silent";
                }
                const uint64_t gap = std::max<uint64_t>(1, frames_of(gap_s, fs_in));
                if (!live_set_rec_trigger(&live, &tc, gap, rectrig.generation + 1)) {
                    fail(r, &status, 3, "recording trigger not set");
                    break;
                }
                ++rectrig.generation;
                rectrig.k.set = true;
                rectrig.k.s.scope.trigger = tc;
                rectrig.min_gap = gap;
                r->results[0] = static_cast<double>(rectrig.generation);
                r->results[1] = static_cast<double>(gap);
                reply(r, 0, text);
                break;
            }
            case CMD_ZOOM_SET: {  // the zoom spectrum (framework_plan.md, Section 99; interfaces.md, Section 40)
                if (!live_ready || !live.zoom_ready) {
                    fail(r, &status, 1, "no input stream");
                    break;
                }
                if (r->iargs[0] < 0 || r->iargs[0] > 64 || r->iargs[1] < 0 || r->iargs[1] > (int64_t{1} << 30) ||
                    r->iargs[2] < 0 || r->iargs[2] > 255 || r->iargs[3] < 0 || r->iargs[3] > 0xFFFFFFFFll) {
                    DETAIL("requested: stages %lld, points %lld, window %lld, count %lld",
                           static_cast<long long>(r->iargs[0]), static_cast<long long>(r->iargs[1]),
                           static_cast<long long>(r->iargs[2]), static_cast<long long>(r->iargs[3]));
                    fail(r, &status, 3, "zoom setting out of range");
                    break;
                }
                ZoomSettings s = {};
                s.demod = r->target;
                s.stages = static_cast<uint32_t>(r->iargs[0]);
                s.points = static_cast<uint32_t>(r->iargs[1]);
                s.window = static_cast<WindowKind>(r->iargs[2]);
                s.avg_count = static_cast<uint32_t>(r->iargs[3]);
                s.rate_hz = r->args[0];
                s.tag = r->args[1];
                char zb[200] = "";
                bool restarted = false;
                const char* p = live_zoom_set(&live, &s, zoom_generation + 1, true, &restarted, zb, sizeof(zb));
                if (p) {
                    DETAIL("requested: demodulator %u, stages %u, points %u, window %u, count %u, rate %g /s%s%s",
                           s.demod, s.stages, s.points, static_cast<unsigned>(s.window), s.avg_count, s.rate_hz,
                           zb[0] ? "; " : "", zb);
                    fail(r, &status, 3, p);
                    break;
                }
                if (restarted) ++zoom_generation;
                zoom_keep = s;
                zoom_keep_set = true;
                r->results[0] = static_cast<double>(zoom_generation);
                r->results[1] = fs_in / static_cast<double>(uint64_t{1} << s.stages);
                r->results[2] = live.zoom ? static_cast<double>(live.zoom->chain.tau) : 0.0;
                r->results[3] = zoom_lines(s.points);
                reply(r, 0, restarted ? "zoom set" : "zoom updated");
                break;
            }
            case CMD_ZOOM_OFF: {
                zoom_keep_set = false;
                if (live_ready) live_zoom_off(&live);
                reply(r, 0, "zoom off");
                break;
            }
            case CMD_ZOOM_AVERAGE: {
                const int64_t a = r->iargs[0];
                if (a < ZOOM_AVG_CLEAR || a > ZOOM_AVG_CONTINUE) {
                    fail(r, &status, 3, "average action 0 to 2");
                    break;
                }
                if (!live_ready || live.zoom == nullptr) {
                    fail(r, &status, 1, "zoom is off");
                    break;
                }
                live_zoom_average(&live, static_cast<ZoomAverageAction>(a));
                reply(r, 0, a == ZOOM_AVG_CLEAR ? "average cleared" : a == ZOOM_AVG_STOP ? "average stopped"
                                                                                           : "average continues");
                break;
            }
            case CMD_CORR_ENTRIES: {  // the correlation page's entries, staged (interfaces.md, Section 41)
                const int64_t first = r->iargs[0], load = r->iargs[1], count = r->iargs[2];
                if (first < 0 || count < 1 || count > 8 || first + count > static_cast<int64_t>(kCorrMaxEntries)) {
                    fail(r, &status, 3, "entries out of range");
                    break;
                }
                if (load != corr_stage_load) {  // a new setting's entries: the earlier staged ones go
                    std::fill(corr_staged.begin(), corr_staged.end(), 0);
                    corr_stage_load = load;
                }
                bool ok = true;
                for (int64_t i = 0; i < count; ++i) {
                    const double v = r->args[i];
                    if (!(v >= 0.0 && v < 16777216.0 && v == std::floor(v))) {
                        ok = false;
                        break;
                    }
                    corr_stage[static_cast<size_t>(first + i)] = corr_entry_of(static_cast<uint32_t>(v));
                    corr_staged[static_cast<size_t>(first + i)] = 1;
                }
                if (!ok) {
                    fail(r, &status, 3, "entry out of range");
                    break;
                }
                reply(r, 0, "entries staged");
                break;
            }
            case CMD_CORR_SET: {  // the correlation page's averager (framework_plan.md, Section 145)
                if (!live_ready || !live.corr_ready) {
                    fail(r, &status, 1, "no input stream");
                    break;
                }
                const int64_t nfft = r->iargs[0], entries = r->iargs[1], load = r->iargs[2], bits = r->iargs[3];
                if (nfft < kCorrMinPoints || nfft > kCorrMaxPoints || entries < 1 ||
                    entries > static_cast<int64_t>(kCorrMaxEntries) || bits < 0 || bits > 127 ||
                    !(r->args[0] >= 0.0 && r->args[0] <= kWelchMaxOverlap) || !(r->args[1] >= 0.0) ||
                    r->args[1] > 4294967295.0 || !std::isfinite(r->args[2]) || !(r->args[3] >= 0.0)) {
                    fail(r, &status, 3, "correlation setting out of range");
                    break;
                }
                bool staged = load == corr_stage_load;
                for (int64_t i = 0; staged && i < entries; ++i) staged = corr_staged[static_cast<size_t>(i)] != 0;
                if (!staged) {
                    fail(r, &status, 3, "entries not staged");
                    break;
                }
                CorrSettings cs = {};
                cs.nfft = static_cast<uint32_t>(nfft);
                cs.hop = welch_hop_from_overlap(cs.nfft, r->args[0]);
                cs.estimator = (bits & 1) ? CORR_LINEAR : CORR_CIRCULAR;
                const int64_t avg = (bits >> 1) & 3;
                cs.average = avg == 0 ? AVG_LINEAR : avg == 1 ? AVG_EXPONENTIAL : avg == 3 ? AVG_NONE : AVG_PEAK_HOLD;
                cs.reject_overload = (bits & 8) != 0;
                cs.offset = static_cast<CorrOffsetSource>((bits >> 4) & 3);
                cs.remove_mean = (bits & 64) != 0;  // each record's own mean taken out (Section 149.6)
                cs.average_count = static_cast<uint32_t>(r->args[1]);
                cs.tag = r->args[2];
                cs.entries = static_cast<uint32_t>(entries);
                std::vector<CorrEntry> list(corr_stage.begin(), corr_stage.begin() + entries);
                cs.entry = list.data();
                // the offset in force for its output signals; the main loop follows it from then on
                bool known = true;
                double off = 0.0;
                if (cs.offset == CORR_OFFSET_DELTA) {
                    off = delta;
                } else if (cs.offset == CORR_OFFSET_FRA) {
                    const FraAlignment* a = in.slot >= 0 && rslot >= 0 ? fra_alignment_now(fra, fra_keys()) : nullptr;
                    known = a != nullptr;
                    off = a != nullptr ? a->offset_frames : 0.0;
                }
                char cb[200] = "";
                if (const char* p = live_corr_set(&live, &cs, r->args[3], corr_generation + 1, known, off, cb,
                                                  sizeof(cb))) {
                    DETAIL("requested: points %u, hop %u, estimator %u, average %u, count %u, entries %u",
                           cs.nfft, cs.hop, static_cast<unsigned>(cs.estimator), static_cast<unsigned>(cs.average),
                           cs.average_count, cs.entries);
                    fail(r, &status, 3, p);
                    break;
                }
                ++corr_generation;
                corr_keep = cs;
                corr_keep_entries = std::move(list);
                corr_keep.entry = corr_keep_entries.data();
                corr_keep_min_publish = r->args[3];
                corr_keep_set = true;
                r->results[0] = static_cast<double>(corr_generation);
                r->results[1] = corr_lags(cs.nfft, cs.estimator);
                r->results[2] = corr_max_entries(cs.nfft, cs.estimator);
                r->results[3] = cs.hop;
                reply(r, 0, "correlation set");
                break;
            }
            case CMD_CORR_OFF: {
                corr_keep_set = false;
                if (live_ready) live_corr_off(&live);
                reply(r, 0, "correlation off");
                break;
            }
            case CMD_CORR_AVERAGE: {
                const int64_t a = r->iargs[0];
                if (a < CORR_AVG_CLEAR || a > CORR_AVG_CONTINUE) {
                    fail(r, &status, 3, "average action 0 to 2");
                    break;
                }
                if (!live_ready || live.corr == nullptr) {
                    fail(r, &status, 1, "correlation is off");
                    break;
                }
                live_corr_average(&live, static_cast<CorrAverageAction>(a));
                reply(r, 0, a == CORR_AVG_CLEAR ? "average cleared" : a == CORR_AVG_STOP ? "average stopped"
                                                                                           : "average continues");
                break;
            }
            case CMD_REC_TRIGGER_OFF: {
                // iargs[0]: the setting to switch off (its generation), 0 for whichever is set; a newer one stays
                const uint64_t g = static_cast<uint64_t>(r->iargs[0]);
                r->results[0] = static_cast<double>(rectrig.generation);
                if (g != 0 && g != rectrig.generation) {
                    reply(r, 0, "a newer trigger kept");
                    break;
                }
                rectrig.k.set = false;
                if (live_ready) live_rec_trigger_off(&live);
                reply(r, 0, "recording trigger off");
                break;
            }
            case CMD_PERSIST_SET: {
                if (!live_ready) {
                    fail(r, &status, 1, "no input stream");
                    break;
                }
                PersistConfig c = persist_keep;
                c.width = static_cast<uint32_t>(r->iargs[0]);
                c.height = static_cast<uint32_t>(r->iargs[1]);
                c.flags = static_cast<uint32_t>(r->iargs[2]) & (PERSIST_ON | PERSIST_PER_SAMPLE | PERSIST_SECONDS);
                c.length = r->args[0];
                const uint64_t mask = static_cast<uint64_t>(r->iargs[3]);
                const double rate = r->args[1] > 0.0 ? r->args[1] : 10.0;
                if (c.flags & PERSIST_ON) {
                    if (c.width < kPersistMinSize || c.width > kPersistMaxWidth || c.width % 4 != 0 ||
                        c.height < kPersistMinSize || c.height > kPersistMaxHeight) {
                        DETAIL("requested: %u x %u pixels; allowed: width %u to %u in steps of 4, height %u to %u",
                               c.width, c.height, kPersistMinSize, kPersistMaxWidth, kPersistMinSize,
                               kPersistMaxHeight);
                        fail(r, &status, 3, "persistence size out of range");
                        break;
                    }
                    if (!std::isfinite(c.length)) {
                        fail(r, &status, 3, "persistence length not a number");
                        break;
                    }
                    if (!(rate >= 0.5 && rate <= 100.0)) {
                        DETAIL("requested: %g snapshots per second; allowed: 0.5 to 100", rate);
                        fail(r, &status, 3, "persistence rate out of range");
                        break;
                    }
                    if (mask != 0 && !(r->args[2] < r->args[3] && std::isfinite(r->args[2]) &&
                                       std::isfinite(r->args[3]))) {
                        DETAIL("requested: levels %g to %g FS; the lower must be below the upper", r->args[2],
                               r->args[3]);
                        fail(r, &status, 3, "persistence level range empty");
                        break;
                    }
                }
                for (uint32_t k = 0; k < kPersistMaxChannels; ++k)
                    if (mask & (uint64_t{1} << k)) {
                        c.y_min[k] = static_cast<float>(r->args[2]);
                        c.y_max[k] = static_cast<float>(r->args[3]);
                    }
                if (!live_set_persist(&live, &c, rate, r->args[4])) {
                    fail(r, &status, 3, "persistence could not be set (memory or slot)");
                    break;
                }
                persist_keep = c;
                persist_rate = rate;
                persist_tag = r->args[4];
                r->results[0] = static_cast<double>(live.persist.generation);
                reply(r, 0, (c.flags & PERSIST_ON) ? "persistence set" : "persistence off");
                break;
            }
            case CMD_XY_PERSIST_SET: {
                if (!live_ready) {
                    fail(r, &status, 1, "no input stream");
                    break;
                }
                PersistConfig c = {};
                c.width = static_cast<uint32_t>(r->iargs[0]);
                c.height = static_cast<uint32_t>(r->iargs[1]);
                c.flags = (static_cast<uint32_t>(r->iargs[2]) & PERSIST_ON) ? (PERSIST_ON | PERSIST_XY) : 0u;
                c.length = r->args[0];
                const double rate = r->args[1] > 0.0 ? r->args[1] : 10.0;
                const int64_t pair = r->iargs[3];
                c.x_channel = static_cast<uint32_t>(pair & 255);
                c.y_channel = static_cast<uint32_t>((pair >> 8) & 255);
                c.x_min = static_cast<float>(r->args[2]);
                c.x_max = static_cast<float>(r->args[3]);
                c.y_min[0] = static_cast<float>(r->args[5]);
                c.y_max[0] = static_cast<float>(r->args[6]);
                if (c.flags & PERSIST_ON) {
                    if (c.width < kPersistMinSize || c.width > kPersistMaxWidth || c.width % 4 != 0 ||
                        c.height < kPersistMinSize || c.height > kPersistMaxHeight) {
                        DETAIL("requested: %u x %u pixels; allowed: width %u to %u in steps of 4, height %u to %u",
                               c.width, c.height, kPersistMinSize, kPersistMaxWidth, kPersistMinSize,
                               kPersistMaxHeight);
                        fail(r, &status, 3, "X-Y picture size out of range");
                        break;
                    }
                    if (!std::isfinite(c.length)) {
                        fail(r, &status, 3, "X-Y picture length not a number");
                        break;
                    }
                    if (!(rate >= 0.5 && rate <= 100.0)) {
                        DETAIL("requested: %g pictures per second; allowed: 0.5 to 100", rate);
                        fail(r, &status, 3, "X-Y picture rate out of range");
                        break;
                    }
                    if (pair < 0 || c.x_channel >= live.channels || c.y_channel >= live.channels) {
                        DETAIL("requested: channels %u and %u; the stream has %u", c.x_channel + 1, c.y_channel + 1,
                               live.channels);
                        fail(r, &status, 3, "X-Y picture channel not in the stream");
                        break;
                    }
                    if (!(r->args[2] < r->args[3] && std::isfinite(r->args[2]) && std::isfinite(r->args[3]) &&
                          r->args[5] < r->args[6] && std::isfinite(r->args[5]) && std::isfinite(r->args[6]))) {
                        DETAIL("requested: X %g to %g, Y %g to %g FS; each lower value must be below its upper",
                               r->args[2], r->args[3], r->args[5], r->args[6]);
                        fail(r, &status, 3, "X-Y picture range empty");
                        break;
                    }
                }
                if (!live_set_xy_persist(&live, &c, rate, r->args[4])) {
                    fail(r, &status, 3, "X-Y picture could not be set (memory or slot)");
                    break;
                }
                xy_keep = c;
                xy_rate = rate;
                xy_tag = r->args[4];
                r->results[0] = static_cast<double>(live.xy.generation);
                reply(r, 0, (c.flags & PERSIST_ON) ? "X-Y picture set" : "X-Y picture off");
                break;
            }
            case CMD_SCOPE_AVERAGE: {
                if (!live_ready) {
                    fail(r, &status, 1, "no input stream");
                    break;
                }
                const int64_t action = r->iargs[0], mode = r->iargs[1], count = r->iargs[2];
                if (action < 0 || action > 3) {
                    DETAIL("requested: action %lld; allowed: 0 set, 1 stop, 2 continue, 3 start again",
                           static_cast<long long>(action));
                    fail(r, &status, 3, "average action out of range");
                    break;
                }
                if (action == 0) {
                    if (mode < 0 || mode > SAVG_EXPONENTIAL || count < 0 || count > 4294967295ll ||
                        (mode == SAVG_EXPONENTIAL && count < 1)) {
                        DETAIL("requested: mode %lld (0 off, 1 linear, 2 exponential), count %lld (0 to 4294967295, "
                               "32 bits; the exponential's at least 1)", static_cast<long long>(mode),
                               static_cast<long long>(count));
                        fail(r, &status, 3, "average mode or count out of range");
                        break;
                    }
                    if (!live_scope_average(&live, static_cast<ScopeAverageMode>(mode), static_cast<uint32_t>(count))) {
                        fail(r, &status, 3, "scope average not available");
                        break;
                    }
                    savg_keep.mode = static_cast<ScopeAverageMode>(mode);
                    savg_keep.count = static_cast<uint32_t>(count);
                } else if (action == 3) {
                    live_scope_average_restart(&live);
                } else {
                    live_scope_average_hold(&live, action == 1);
                }
                reply(r, 0, action == 0 ? "scope average set" : action == 1 ? "scope average stopped" :
                                          action == 2 ? "scope average continued" : "scope average started again");
                break;
            }
            case CMD_SCOPE_ARM:
            case CMD_SCOPE_OFF:
                if (!live_ready) {
                    fail(r, &status, 1, "no input stream");
                    break;
                }
                if (r->code == CMD_SCOPE_ARM) live_scope_arm(&live);
                else live_scope_off(&live);
                reply(r, 0, r->code == CMD_SCOPE_ARM ? "scope armed" : "scope off");
                break;
            case CMD_SPECTRUM_SET: {
                if (!live_ready) {
                    fail(r, &status, 1, "no input stream");
                    break;
                }
                WelchConfig c = {};
                c.nfft = static_cast<uint32_t>(r->iargs[0]);
                const double overlap = r->args[0];
                const uint32_t window = static_cast<uint32_t>(r->iargs[1]);
                const uint32_t average = r->iargs[2] & 0xFF, scaling = (r->iargs[2] >> 8) & 0xFF;
                const bool triggered = (r->iargs[2] & (1u << 16)) != 0;
                const bool reject = (r->iargs[2] & (1u << 17)) != 0;  // leave clipped segments out (Section 51)
                const bool vector = (r->iargs[2] & (1u << 18)) != 0;  // the vector average (Section 52)
                if (c.nfft < 16 || c.nfft > kMaxNfft) {
                    DETAIL("requested: FFT length %u; allowed: 16 to %u", c.nfft, static_cast<unsigned>(kMaxNfft));
                    fail(r, &status, 3, "FFT length out of range");
                    break;
                }
                if (!welch_overlap_ok(overlap)) {  // the hop at least nfft/32 frames (plan Section 132)
                    DETAIL("requested: overlap %g; allowed: 0 to 0.96875, a hop of at least nfft/32 frames", overlap);
                    fail(r, &status, 3, "overlap out of range");
                    break;
                }
                if (window >= kWindowKinds || average > AVG_NONE || scaling > SCALE_DENSITY_DB) {
                    DETAIL("requested: window %u (0 to %u), averaging %u (0 to %u), scaling %u (0 to %u)", window,
                           static_cast<unsigned>(kWindowKinds - 1), average, static_cast<unsigned>(AVG_NONE),
                           scaling, static_cast<unsigned>(SCALE_DENSITY_DB));
                    fail(r, &status, 3, "window/averaging out of range");
                    break;
                }
                if (vector && (!triggered || average == AVG_PEAK_HOLD)) {
                    DETAIL("requested: the vector average with averaging %u%s; it needs the triggered spectrum and a "
                           "linear, exponential or latest-frame average", average, triggered ? "" : ", not triggered");
                    fail(r, &status, 3, "vector average needs triggered frames");
                    break;
                }
                if (r->iargs[3] < 0) {
                    DETAIL("requested: averaging count %lld; allowed: 0 or more", static_cast<long long>(r->iargs[3]));
                    fail(r, &status, 3, "averaging count out of range");
                    break;
                }
                c.hop = welch_hop_from_overlap(c.nfft, overlap);
                c.window = static_cast<WindowKind>(window);
                c.detrend_mean = true;
                c.average = static_cast<AverageMode>(average);
                c.average_count = static_cast<uint32_t>(r->iargs[3]);
                c.reject_overload = reject;
                c.vector = vector;
                if (!live_set_spectrum(&live, &c, static_cast<SpectrumScaling>(scaling), frames_of(r->args[1], fs_in),
                                       triggered)) {
                    fail(r, &status, 3, "FFT length too long for results");
                    break;
                }
                r->results[0] = fs_in / c.nfft;
                r->results[1] = c.hop;
                reply(r, 0, "spectrum set");
                break;
            }
            case CMD_SPECTRUM_CLEAR:
            case CMD_SPECTRUM_OFF:
            case CMD_SPECTRUM_HOLD:
                if (!live_ready) {
                    fail(r, &status, 1, "no input stream");
                    break;
                }
                if (r->code == CMD_SPECTRUM_CLEAR) live_spectrum_clear(&live);
                else if (r->code == CMD_SPECTRUM_OFF) live_spectrum_off(&live);
                else live_spectrum_hold(&live, r->iargs[0] != 0);
                reply(r, 0, r->code == CMD_SPECTRUM_CLEAR ? "spectrum cleared"
                            : r->code == CMD_SPECTRUM_OFF ? "spectrum off"
                            : (r->iargs[0] != 0 ? "spectrum held" : "spectrum continues"));
                break;
            case CMD_SPECTRUM_CROSS:
                if (!live_ready) {
                    fail(r, &status, 1, "no input stream");
                    break;
                }
                // forms 3 and 4, the correlation, moved to the correlation page (framework_plan.md, Section 145.9)
                if (r->iargs[0] < 0 || r->iargs[0] > CROSS_REAL_SIGNED ||
                    !cross_form_ok(static_cast<uint32_t>(r->iargs[0]))) {
                    fail(r, &status, 3, "cross form out of range");
                    break;
                }
                if (r->iargs[0] != CROSS_OFF &&
                    (r->iargs[1] < 0 || r->iargs[2] < 0 || static_cast<uint32_t>(r->iargs[1]) >= live.channels ||
                     static_cast<uint32_t>(r->iargs[2]) >= live.channels)) {
                    DETAIL("requested: channels %lld and %lld (from 0); the input stream has %u channels",
                           static_cast<long long>(r->iargs[1]), static_cast<long long>(r->iargs[2]), live.channels);
                    fail(r, &status, 3, "cross channel not in input");
                    break;
                }
                if (r->iargs[0] != CROSS_OFF && r->iargs[1] == r->iargs[2]) {
                    fail(r, &status, 3, "cross pair: the same channel");
                    break;
                }
                // iargs[3] not 0: channel b with the opposite sign (plan Section 85.6)
                if (!live_spectrum_cross(&live, static_cast<CrossForm>(r->iargs[0]), static_cast<uint32_t>(r->iargs[1]),
                                         static_cast<uint32_t>(r->iargs[2]), r->iargs[3] != 0)) {
                    fail(r, &status, 3, "no spectrum, or no room");
                    break;
                }
                reply(r, 0, r->iargs[0] == CROSS_OFF ? "cross-spectrum off" : "cross-spectrum set");
                break;
            case CMD_DELTA_SET:
                // A measurement may finish behind a queued reopen. Check its stream pair at
                // execution time as well as in the gateway. Manual offsets omit these keys.
                if (r->iargs[0] && (in.slot < 0 || rslot < 0 ||
                    host_status(&host, in.slot)->generation != r->iargs[0] ||
                    host_status(&host, in.slot)->session != r->iargs[1] ||
                    host_status(&host, rslot)->generation != r->iargs[2] ||
                    host_status(&host, rslot)->session != r->iargs[3])) {
                    fail(r, &status, 6, "streams changed during burst");
                    break;
                }
                if (!std::isfinite(r->args[0])) {
                    fail(r, &status, 3, "offset out of range");
                    break;
                }
                delta = r->args[0];
                if (live_ready && live.lockin_on) lockin_set_delta(live_lockin(&live), delta);
                fast_set_delta(g_fast, delta);
                pass_cfg.delta = delta;  // a latency set by the user depends on it: L = latency fs - delta
                pass_delta_keys = fra_keys();  // the streams it belongs to (Section 160.7)
                if (pass_cfg.latency_s > 0.0) pass_configure(g_pass, &pass_cfg);
                if (live_ready && scope.set && scope.s.scope.trigger.type == TRIG_GENERATOR) {
                    fill_generator_reference(queue, scope.tone, delta, &scope.s.scope.trigger, &scope);
                    live_scope_follow_generator(&live, &scope.s.scope.trigger);  // Stop and Single stay (RACE-2)
                }
                if (live_ready && rectrig.k.set && rectrig.k.s.scope.trigger.type == TRIG_GENERATOR) {
                    fill_generator_reference(queue, rectrig.k.tone, delta, &rectrig.k.s.scope.trigger, &rectrig.k);
                    live_rec_trigger_reconfigure(&live, &rectrig.k.s.scope.trigger);
                }
                reply(r, 0, "offset set");
                break;
            case CMD_SOURCE_SET: {
                if (!output_running()) {
                    fail(r, &status, 1, rslot < 0 ? "no output stream" : "output device disconnected");
                    break;
                }
                if (r->target >= kMaxSourceSlots) {
                    fail(r, &status, 2, "source number out of range");
                    break;
                }
                SourceRequest q = {};
                const uint64_t code = static_cast<uint64_t>(r->iargs[0]);
                q.kind = code & 0xFF;
                q.sub = (code >> 8) & 0xFF;
                q.channel_mask = static_cast<uint32_t>(r->iargs[1]) & all_channels;  // 0: no output, as for a tone
                switch (q.kind) {
                case SRK_WHITE_NOISE:
                case SRK_PINK_NOISE: q.seed = static_cast<uint64_t>(r->iargs[2]); break;
                case SRK_PERIODIC_NOISE:
                    q.period = static_cast<uint32_t>(r->iargs[2]);
                    q.seed = static_cast<uint64_t>(r->iargs[3]);
                    break;
                case SRK_MULTITONE:
                    q.period = static_cast<uint32_t>(r->iargs[2]);
                    q.n_tones = static_cast<uint32_t>(r->iargs[3]);
                    q.seed = 1;
                    break;
                case SRK_MLS: q.order = static_cast<uint32_t>(r->iargs[2]); break;
                case SRK_PASS: q.input = static_cast<uint32_t>(r->iargs[2]); break;
                case SRK_CONTROL:
                    q.input = static_cast<uint32_t>(r->iargs[2]);
                    q.offset = r->args[0];
                    break;
                default: break;
                }
                if (q.kind == SRK_STREAM) {  // the slot's staged playback ring (CMD_STREAM_OPEN)
                    PlaybackView* v = play_staged[r->target];
                    if (v == nullptr) {
                        fail(r, &status, 3, "no stream opened");
                        break;
                    }
                    if (r->iargs[2] > 0 && v->open_id != r->iargs[2]) {
                        DETAIL("requested: source %u stream %lld; staged is %lld", r->target,
                               static_cast<long long>(r->iargs[2]), static_cast<long long>(v->open_id));
                        fail(r, &status, 3, "stream open mismatch");
                        break;
                    }
                    if (!(std::isfinite(r->args[1]) && r->args[1] >= 0.0)) {  // any gain (plan Section 57)
                        DETAIL("requested: stream gain %g (linear); it must be finite and not negative", r->args[1]);
                        fail(r, &status, 3, "gain not a finite number");
                        break;
                    }
                    q.play = v;
                }
                q.freq = r->args[0];
                q.amplitude = r->args[1];
                // the wave's duty as sent: one outside 0 to 1 is refused with its reason (gen_commands_build), no longer
                // read as the default 0.5 (framework_plan.md, Section 126.7)
                q.duty = r->args[2];
                q.freq2 = r->args[3];
                q.length_s = r->args[4];
                q.fade_s = r->args[5];
                q.period_s = r->args[6];
                q.phase_rad = r->args[7];
                const char* text = "source set";
                // a gain or a scale, not a level (a stream's samples pass the output's level limit one by one)
                const bool passing = q.kind == SRK_PASS || q.kind == SRK_CONTROL || q.kind == SRK_STREAM;
                if (q.kind == SRK_PASS) {
                    if (in.slot < 0) {
                        fail(r, &status, 3, "no input stream");
                        break;
                    }
                    if (q.input >= in.ws.channels) {
                        DETAIL("requested: pass-through of input channel %u; the input has %u", q.input + 1,
                               in.ws.channels);
                        fail(r, &status, 3, "input channel out of range");
                        break;
                    }
                    if (in.ws.rate != rs.rate) {
                        DETAIL("input at %u Hz, output at %u Hz", in.ws.rate, rs.rate);
                        fail(r, &status, 3, "input and output rates differ");
                        break;
                    }
                    const double glim = std::pow(10.0, pass_gain_limit_db / 20.0);
                    if (q.amplitude > glim * (1.0 + 1e-9)) {
                        DETAIL("requested: gain %.2f dB; the gain limit is %.2f dB (command 44)",
                               20.0 * std::log10(q.amplitude), pass_gain_limit_db);
                        fail(r, &status, 3, "gain above the gain limit");
                        break;
                    }
                }
                if (q.kind == SRK_CONTROL && q.input >= kFastDemods) {
                    fail(r, &status, 3, "demodulator out of range");
                    break;
                }
                if (q.kind == SRK_TABLE) {
                    const ArbSlot& slot = arb_slots[r->target];
                    if (slot.samples.size() < 2) {
                        fail(r, &status, 3, "no table loaded");
                        break;
                    }
                    if (r->iargs[2] > 0 && slot.load_id != r->iargs[2]) {
                        DETAIL("requested: source %u table load %lld; staged is %lld", r->target,
                               static_cast<long long>(r->iargs[2]), static_cast<long long>(slot.load_id));
                        fail(r, &status, 3, "table load mismatch");
                        break;
                    }
                    q.table_data = slot.samples.data();
                    q.table_len = static_cast<uint32_t>(slot.samples.size());
                }
                // peak, rms or value: held at the level limit (a multitone's tones are held below, by their sum)
                if (!passing && q.kind != SRK_MULTITONE && std::fabs(q.amplitude) > limit) {
                    DETAIL("clipped: source %u level %g -> %g FS (the level limit, %.2f dBFS)", r->target, q.amplitude,
                           q.amplitude < 0.0 ? -limit : limit, 20.0 * std::log10(limit));
                    q.amplitude = q.amplitude < 0.0 ? -limit : limit;
                    text = "held at the level limit";
                }
                if (q.kind == SRK_MULTITONE) {  // up to four pairs "frequency amplitude" in the text field
                    char buf[sizeof(r->text) + 1];
                    std::memcpy(buf, r->text, sizeof(r->text));
                    buf[sizeof(r->text)] = 0;
                    char* p = buf;
                    const uint32_t n = q.n_tones < 4 ? q.n_tones : 4;
                    for (uint32_t i = 0; i < n; ++i) {
                        q.tone_freq[i] = std::strtod(p, &p);
                        q.tone_amp[i] = std::strtod(p, &p);
                    }
                    // the peak of the tones' sum held at the level limit, and the reply's amplitude that sum as played
                    // (gen_hold_multitone; framework_plan.md, Section 123)
                    double before = 0.0, after = 0.0;
                    if (gen_hold_multitone(q.tone_amp, n, limit, &before, &after)) {
                        DETAIL("clipped: source %u multitone peak %g -> %g FS (the level limit, %.2f dBFS)", r->target,
                               before, after, 20.0 * std::log10(limit));
                        text = "held at the level limit";
                    }
                    q.amplitude = after;
                }
                Source src;
                double info = 0.0;
                const char* why = "";
                if (!gen_commands_build(&staging, &q, queue->ramp_frames, &src, &info, &why)) {
                    DETAIL("requested: source %u kind %u (sub %u), frequency %g Hz, second %g Hz, level %g, length %g s, "
                           "period %u, order %u, tones %u; half the sample rate is %g Hz", r->target, q.kind, q.sub,
                           q.freq, q.freq2, q.amplitude, q.length_s, q.period, q.order, q.n_tones, 0.5 * rs.rate);
                    fail(r, &status, 3, why);
                    break;
                }
                if (src.kind == SRC_STREAM && src.play != nullptr)  // released below if it cannot be posted
                    src.play->users.fetch_add(1, std::memory_order_acq_rel);
                // the filter of the source's slot (interfaces.md, Section 25.3): a streaming kind with a longer FIR
                // than the render thread runs is refused here
                if (const char* refused = gf_bank_prepare(&gfbank, kGfSourceSlot0 + r->target, &src)) {
                    gen_source_release(&src);
                    fail(r, &status, 3, refused);
                    break;
                }
                // a wave in a row modulated in angle, or in amplitude by a signal of known band, plays from its
                // harmonics (gen_mod.h; plan Sections 100.11 and 129)
                if (gfbank.harmonic[kGfSourceSlot0 + r->target]) {
                    if (const char* refused = gf_wave_harmonic(nullptr, &src)) {
                        gen_source_release(&src);
                        fail(r, &status, 3, refused);
                        break;
                    }
                }
                // a Stop while the source was built (up to about 100 ms for a long sequence): the start is refused
                // (race_audit.md, RACE-3)
                if (urgent->stop_requested.load(std::memory_order_acquire) != seen_stop) {
                    gen_source_release(&src);
                    fail(r, &status, 6, "Stopped while starting.");
                    break;
                }
                GenCommand c = {};
                c.kind = GC_SOURCE_SET;
                c.tone = r->target;
                c.source = src;
                if (!gen_commands_post(queue, &c)) {
                    gen_source_release(&src);
                    fail(r, &status, 4, "output queue full");
                    break;
                }
                gf_bank_started(&gfbank, kGfSourceSlot0 + r->target, &q, queue);
                if (q.kind == SRK_STREAM) play_staged[r->target] = nullptr;  // its source holds it from now on
                source_owner[r->target] = static_cast<int>(r->client);
                r->results[0] = static_cast<double>(
                    host.slots[rslot].views.ring.counts->write_count.load(std::memory_order_acquire));
                r->results[1] = q.amplitude;
                r->results[2] = info;
                r->results[3] = host_status(&host, rslot)->generation;
                reply(r, 0, text);
                break;
            }
            case CMD_SOURCE_OFF:
            case CMD_SOURCE_BURST: {
                if (!output_running()) {
                    fail(r, &status, 1, rslot < 0 ? "no output stream" : "output device disconnected");
                    break;
                }
                if (r->target >= kMaxSourceSlots) {
                    fail(r, &status, 2, "source number out of range");
                    break;
                }
                GenCommand c = {};
                c.tone = r->target;
                if (r->code == CMD_SOURCE_OFF) {
                    if (r->iargs[0] && r->iargs[0] != host_status(&host, rslot)->generation) {
                        fail(r, &status, 6, "output changed during burst");
                        break;
                    }
                    c.kind = GC_SOURCE_OFF;
                } else {
                    c.kind = GC_SOURCE_BURST;
                    c.burst_period = frames_of(r->args[0], fs_out);
                    c.burst_on = frames_of(r->args[1], fs_out);
                    if (c.burst_period > 0 && (c.burst_on == 0 || c.burst_on > c.burst_period)) {
                        DETAIL("requested: source %u bursts of %g s every %g s (%llu of %llu frames)", r->target,
                               r->args[1], r->args[0], static_cast<unsigned long long>(c.burst_on),
                               static_cast<unsigned long long>(c.burst_period));
                        fail(r, &status, 3, "burst on time out of range");
                        break;
                    }
                }
                if (!gen_commands_post(queue, &c)) {
                    fail(r, &status, 4, "output queue full");
                    break;
                }
                if (r->code == CMD_SOURCE_OFF) source_owner[r->target] = -1;
                if (r->code == CMD_SOURCE_OFF) gf_bank_stopped(&gfbank, kGfSourceSlot0 + r->target);
                else gf_bank_burst(&gfbank, kGfSourceSlot0 + r->target, c.burst_period, c.burst_on);
                reply(r, 0, r->code == CMD_SOURCE_OFF ? "source off" : "burst set");
                break;
            }
            case CMD_SOURCE_STATUS:
                if (!output_running()) {
                    fail(r, &status, 1, rslot < 0 ? "no output stream" : "output device disconnected");
                    break;
                }
                // with the starts and stops posted but not yet applied (race_audit.md, RACE-4)
                r->results[0] = static_cast<double>(gen_commands_playing(queue));
                r->results[1] = static_cast<double>(queue->dropped.load(std::memory_order_relaxed));
                r->results[2] = static_cast<double>(gf_bank_bits(&gfbank));  // bit f: filter slot f has a filter
                r->results[3] = static_cast<double>(gen_commands_tones_playing(queue));  // bit t: tone t (RACE-5)
                reply(r, 0, "status");
                break;
            case CMD_TABLE_LOAD: {
                if (r->target >= kMaxSourceSlots) {
                    fail(r, &status, 2, "source number out of range");
                    break;
                }
                const int64_t len = r->iargs[0];
                const int64_t load_id = r->iargs[1];
                if (len < 2 || len > static_cast<int64_t>(kMaxArbTable)) {
                    DETAIL("requested: source %u table length %lld (allowed 2 to %u)", r->target,
                           static_cast<long long>(len), kMaxArbTable);
                    fail(r, &status, 3, "table length out of range");
                    break;
                }
                char name[sizeof(r->text) + 1];
                std::memcpy(name, r->text, sizeof(r->text));
                name[sizeof(r->text)] = 0;
                if (name[0] == 0) {
                    fail(r, &status, 3, "no table mapping name");
                    break;
                }
                SharedMapping tm = {};
                char terr[128] = {};
                if (!shm_open_existing(&tm, name, terr, sizeof(terr))) {
                    DETAIL("table mapping '%s': %s", name, terr);
                    fail(r, &status, 3, "table mapping not found");
                    break;
                }
                const uint64_t need = sizeof(ArbTableShmHeader) + static_cast<uint64_t>(len) * sizeof(float);
                bool ok = tm.bytes >= need;
                const ArbTableShmHeader* hdr = ok ? static_cast<const ArbTableShmHeader*>(tm.base) : nullptr;
                ok = ok && std::memcmp(hdr->magic, kMagicArbTable, sizeof(kMagicArbTable)) == 0 &&
                     hdr->version == kArbTableVersion && hdr->length == static_cast<uint32_t>(len);
                if (!ok) {
                    shm_close(&tm);
                    fail(r, &status, 3, "bad table mapping header");
                    break;
                }
                const float* src_samples = reinterpret_cast<const float*>(static_cast<const char*>(tm.base) +
                                                                          sizeof(ArbTableShmHeader));
                bool finite = true;
                for (int64_t i = 0; i < len; ++i) {
                    if (!std::isfinite(src_samples[i])) {
                        finite = false;
                        break;
                    }
                }
                if (!finite) {
                    shm_close(&tm);
                    fail(r, &status, 3, "table contains non-finite value");
                    break;
                }
                arb_slots[r->target].samples.assign(src_samples, src_samples + len);
                arb_slots[r->target].load_id = load_id;
                shm_close(&tm);
                r->results[0] = static_cast<double>(load_id);
                r->results[1] = static_cast<double>(len);
                reply(r, 0, "table loaded");
                break;
            }
            case CMD_STREAM_OPEN: {
                if (r->target >= kMaxSourceSlots) {
                    fail(r, &status, 2, "source number out of range");
                    break;
                }
                const int64_t open_id = r->iargs[0];
                char name[sizeof(r->text) + 1];
                std::memcpy(name, r->text, sizeof(r->text));
                name[sizeof(r->text)] = 0;
                if (open_id <= 0 || name[0] == 0) {
                    fail(r, &status, 3, "no stream number or name");
                    break;
                }
                PlaybackView* v = new PlaybackView();
                char perr[128] = {};
                if (!shm_open_existing(&v->map, name, perr, sizeof(perr))) {
                    DETAIL("playback mapping '%s': %s", name, perr);
                    delete v;
                    fail(r, &status, 3, "stream mapping not found");
                    break;
                }
                if (const char* why = playback_attach(v->map.base, v->map.bytes, &v->ring)) {
                    DETAIL("playback mapping '%s': %s", name, why);
                    shm_close(&v->map);
                    delete v;
                    fail(r, &status, 3, why);
                    break;
                }
                v->hdr = static_cast<PlaybackHeader*>(v->map.base);
                v->users.store(0, std::memory_order_relaxed);
                v->open_id = open_id;
                v->slot = r->target;
                play_views.push_back(v);
                play_staged[r->target] = v;  // a view staged before and never started is closed below
                play_collect();
                r->results[0] = static_cast<double>(open_id);
                r->results[1] = static_cast<double>(v->hdr->capacity);
                r->results[2] = static_cast<double>(v->hdr->channels);
                reply(r, 0, "stream opened");
                break;
            }
            case CMD_GEN_FILTER_LOAD:
            case CMD_GEN_FILTER_TAPS:
            case CMD_GEN_FILTER_APPLY:
            case CMD_GEN_FILTER_OFF: {  // a filter on each generator source (interfaces.md, Section 25.3)
                if (!output_running()) {
                    fail(r, &status, 1, rslot < 0 ? "no output stream" : "output device disconnected");
                    break;
                }
                if (r->target >= kGfSlots) {
                    fail(r, &status, 2, "filter slot out of range");
                    break;
                }
                const char* why = nullptr;
                int code = 3;
                if (r->code == CMD_GEN_FILTER_LOAD) {
                    why = gf_bank_load_section(&gfbank, r->target, r->iargs[0], r->iargs[1], r->args);
                } else if (r->code == CMD_GEN_FILTER_TAPS) {
                    why = gf_bank_load_taps(&gfbank, r->target, r->iargs[0], r->iargs[1], r->args);
                } else {
                    // While an urgent stop settles, the filter is set but nothing is built again: the stop ends what
                    // plays, and a replacement queued now would start it again.
                    const bool fra_runs = fra.worker.joinable();
                    why = r->code == CMD_GEN_FILTER_APPLY
                              ? gf_bank_apply(&gfbank, queue, &staging, r->target, r->args[0], r->iargs[0],
                                              r->iargs[1], r->iargs[2], r->iargs[3], fra_runs, !settling, &code)
                              : gf_bank_off(&gfbank, queue, &staging, r->target, fra_runs, !settling, &code);
                    r->results[0] = static_cast<double>(
                        host.slots[rslot].views.ring.counts->write_count.load(std::memory_order_acquire));
                }
                if (why != nullptr) {
                    if (r->code == CMD_GEN_FILTER_APPLY)
                        DETAIL("requested: filter slot %u, %lld sections (%lld parallel), %lld taps, load %lld, "
                               "designed for %g Hz; the output runs at %g Hz", r->target,
                               static_cast<long long>(r->iargs[0]), static_cast<long long>(r->iargs[2]),
                               static_cast<long long>(r->iargs[3]), static_cast<long long>(r->iargs[1]), r->args[0],
                               fs_out);
                    fail(r, &status, code, why);
                    break;
                }
                reply(r, 0, r->code == CMD_GEN_FILTER_LOAD   ? "section staged"
                            : r->code == CMD_GEN_FILTER_TAPS ? "taps staged"
                            : r->code == CMD_GEN_FILTER_OFF  ? "filter off"
                                                             : "filter applied");
                break;
            }
            case CMD_FRA_REFINE: {  // the next stepped run's automatic refinement (interfaces.md, Section 13.7)
                RefineSettings s;
                s.on = (r->iargs[0] & 1) != 0;
                s.phase = (r->iargs[0] & 2) != 0;
                s.trend = (r->iargs[0] & 4) != 0;
                s.threshold_db = r->args[0];
                s.finest = r->args[1];
                s.k = r->args[2];
                s.phase_deg = r->args[3];
                s.cap = r->iargs[1];
                if (s.on && (!(s.threshold_db > 0.0 && s.threshold_db <= 1e9) || !(s.finest >= 1.0 && s.finest <= 1e6) ||
                             !(s.k >= 0.0 && s.k <= 1e9) || !(s.phase_deg > 0.0 && s.phase_deg <= 180.0) || s.cap < 0)) {
                    fail(r, &status, 3, "Refinement settings invalid.");
                    break;
                }
                fra.refine_next = s.on ? s : RefineSettings{};
                reply(r, 0, s.on ? "refinement set" : "refinement off");
                break;
            }
            case CMD_FRA_AUTO_LEVEL: {  // the next stepped run's automatic level (interfaces.md, Section 13.11)
                AutoLevelSettings s;
                s.on = (r->iargs[0] & 1) != 0;
                s.hold = static_cast<uint32_t>(r->iargs[1] >= 0 && r->iargs[1] <= 2 ? r->iargs[1] : 99);
                s.tries = static_cast<uint32_t>(r->iargs[2] >= 0 && r->iargs[2] <= 100 ? r->iargs[2] : 999);
                s.target_dbfs = r->args[0];
                s.band_db = r->args[1];
                s.ceiling_dbfs = r->args[2];
                s.other_ceiling_dbfs = r->args[3];
                s.start_dbfs = r->args[4];
                if (s.on && !auto_level_valid(s)) {
                    fail(r, &status, 3, "Auto level settings invalid.");
                    break;
                }
                fra.auto_next = s.on ? s : AutoLevelSettings{};
                reply(r, 0, s.on ? "auto level set" : "auto level off");
                break;
            }
            case CMD_GEN_MOD_SET: {  // a row's modulation (gen_mod.h; interfaces.md, Section 42.2)
                if (!output_running()) {
                    fail(r, &status, 1, rslot < 0 ? "no output stream" : "output device disconnected");
                    break;
                }
                const uint32_t row = r->target;
                ModSet set;
                if (const char* why = gen_mod_parse(row, r->args, r->iargs, fs_out, &set)) {
                    DETAIL("requested: row %u modulation, AM %lld (depth %g, %g Hz), angle %lld (depth %g, %g Hz); the "
                           "output runs at %g Hz", row, static_cast<long long>(r->iargs[0]), r->args[0], r->args[1],
                           static_cast<long long>(r->iargs[1]), r->args[4], r->args[5], fs_out);
                    fail(r, &status, row >= kModRows ? 2 : 3, why);
                    break;
                }
                ModSet trial[kModRows];
                std::memcpy(trial, mod_cmd, sizeof(trial));
                trial[row] = set;
                if (gen_mod_loop(trial)) {
                    fail(r, &status, 3, "rows modulate in a loop");
                    break;
                }
                // A wave playing in the row plays from its harmonics while the row's angle part is on, or its
                // amplitude part with a modulating signal of known band, so that the harmonics leave room for the
                // sidebands (gen_filter.h, gf_wave_harmonic; plan Section 129): built again and posted after the
                // setting, to cross-fade with the playing one in phase. A filtered wave already plays from its
                // harmonics.
                const uint32_t f = row;
                const bool harmonic = set.angle.kind != ANGLE_OFF ||
                                      (set.am.kind != AM_OFF && (set.am.from == MOD_OWN || set.am.band > 0.0));
                Source src;
                std::memset(&src, 0, sizeof(src));
                bool rebuilt = false;
                if (f >= kGfSourceSlot0 && harmonic != (gfbank.harmonic[f] != 0) && gfbank.filter[f] == nullptr &&
                    gfbank.active[f] && gfbank.request[f].kind == SRK_WAVE && !settling) {
                    double info = 0.0;
                    const char* why = "";
                    if (!gen_commands_build(&staging, &gfbank.request[f], queue->ramp_frames, &src, &info, &why)) {
                        fail(r, &status, 3, why != nullptr && why[0] != 0 ? why : "source could not be built");
                        break;
                    }
                    src.burst_period = gfbank.burst_period[f];
                    src.burst_on = gfbank.burst_on[f];
                    if (harmonic) {
                        if (const char* why2 = gf_wave_harmonic(nullptr, &src)) {
                            gen_source_release(&src);
                            fail(r, &status, 3, why2);
                            break;
                        }
                    }
                    rebuilt = true;
                }
                const uint64_t head = queue->head.load(std::memory_order_relaxed);
                const uint64_t room = kGenQueue - (head - queue->tail.load(std::memory_order_acquire));
                if (room < (rebuilt ? 2u : 1u)) {
                    if (rebuilt) gen_source_release(&src);
                    fail(r, &status, 4, "output queue full");
                    break;
                }
                GenCommand c = {};
                c.kind = GC_MOD_SET;
                c.tone = row;
                c.mod = set;
                gen_commands_post(queue, &c);  // room was checked; only this thread posts
                if (rebuilt) {
                    GenCommand s = {};
                    s.kind = GC_SOURCE_SET;
                    s.tone = f - kGfSourceSlot0;
                    s.source = src;
                    gen_commands_post(queue, &s);
                    gfbank.posted[f] = queue->head.load(std::memory_order_relaxed);
                }
                gfbank.harmonic[f] = harmonic ? 1u : 0u;
                mod_cmd[row] = set;
                r->results[0] = static_cast<double>(
                    host.slots[rslot].views.ring.counts->write_count.load(std::memory_order_acquire));
                r->results[1] = rebuilt ? 1.0 : 0.0;
                r->results[2] = static_cast<double>(r->iargs[3]);
                reply(r, 0, rebuilt ? "modulation set, wave rebuilt" : "modulation set");
                break;
            }
            case CMD_PASS_SET: {  // the pass-through's settings (interfaces.md, Section 23.2)
                const double margin = r->args[0], latency = r->args[1], glim = r->args[2];
                if (!(margin > 0.0 && margin <= 0.5 * o.ring_seconds)) {  // as the latency (plan Section 57)
                    DETAIL("requested: margin %g s; above 0 and at most half the input ring, %g s", margin,
                           0.5 * o.ring_seconds);
                    fail(r, &status, 3, "margin out of range");
                    break;
                }
                if (!(latency >= 0.0 && latency <= 0.5 * o.ring_seconds)) {
                    DETAIL("requested: latency %g s; the input ring holds %g s", latency, o.ring_seconds);
                    fail(r, &status, 3, "latency out of range");
                    break;
                }
                if (!std::isfinite(glim)) {  // any gain limit (plan Section 57)
                    fail(r, &status, 3, "gain limit not a number");
                    break;
                }
                pass_cfg.margin_s = margin;
                pass_cfg.latency_s = latency;  // pass_cfg.delta stays: code 35 sets it, a reopened stream clears it
                pass_cfg.ramp_max = queue != nullptr ? queue->ramp_frames : 0;
                pass_gain_limit_db = glim;
                pass_configure(g_pass, &pass_cfg);
                reply(r, 0, "pass-through set");
                break;
            }
            case CMD_PASS_STATUS: {
                PassStatus ps;
                if (!pass_status(g_pass, &ps)) {
                    fail(r, &status, 4, "status busy, ask again");
                    break;
                }
                if (r->target == 0) {
                    r->results[0] = ps.state;
                    r->results[1] = static_cast<double>(ps.L);
                    r->results[2] = static_cast<double>(ps.L) + pass_cfg.delta;  // the pass-through's own Delta
                    r->results[3] = static_cast<double>(ps.missing);
                } else {
                    r->results[0] = static_cast<double>(ps.least);
                    r->results[1] = static_cast<double>(ps.headroom);
                    r->results[2] = ps.headroom_min == INT64_MAX ? 0.0 : static_cast<double>(ps.headroom_min);
                    r->results[3] = static_cast<double>(ps.drift);
                }
                reply(r, 0, "status");
                break;
            }
            case CMD_LOCKIN_SET: {
                const uint32_t j = r->target;
                if (!live_ready || !live.lockin_on || j >= kMaxDemods) {
                    fail(r, &status, 1, "no lock-in or no such demod");
                    break;
                }
                DemodConfig c;
                std::memset(&c, 0, sizeof(c));
                const uint64_t i0 = static_cast<uint64_t>(r->iargs[0]), i1 = static_cast<uint64_t>(r->iargs[1]);
                const uint64_t i2 = static_cast<uint64_t>(r->iargs[2]);
                c.input = static_cast<LockinInput>(i0 & 0xFF);
                c.a = static_cast<uint32_t>((i0 >> 8) & 0xFF);
                c.b = static_cast<uint32_t>((i0 >> 16) & 0xFF);
                c.ref = static_cast<LockinRef>(i1 & 0xFF);
                const uint32_t ref_number = static_cast<uint32_t>((i1 >> 8) & 0xFF);
                c.pll = ref_number;
                c.harmonic = static_cast<uint32_t>(i2 & 0xFF);
                c.poles = static_cast<uint32_t>((i2 >> 8) & 0xFF);
                c.sync_periods = static_cast<uint32_t>((i2 >> 16) & 0xFFFF);
                if (c.poles == 0 && c.sync_periods == 0) c.sync_periods = 1;
                c.ratio_to = static_cast<int32_t>(r->iargs[3]);
                c.freq = r->args[0];
                c.phase_offset = r->args[1];
                c.tau = r->args[2];
                c.stats_window = r->args[4] > 0.0 ? r->args[4] : 1.0;
                if (c.ref == REF_GENERATOR) {
                    uint64_t g0 = 0, p0 = 0, st = 0;
                    if (queue != nullptr) gen_commands_tone_reference(queue, ref_number, &g0, &p0, &st);
                    c.gen_index0 = g0;
                    c.gen_phase0 = p0;
                    c.gen_step = st;
                    lockin_set_delta(live_lockin(&live), delta);
                }
                // args[5]: the bank's means before each output, 1 or 2 (0 keeps them); a change starts every filter again
                const double means = r->args[5];
                if (means != 0.0 && means != 1.0 && means != 2.0) {
                    DETAIL("requested: %g means before each output; 1 or 2, or 0 to keep %u", means,
                           live_lockin(&live)->K);
                    fail(r, &status, 3, "means must be 1 or 2");
                    break;
                }
                const char* problem = lockin_demod_problem(live_lockin(&live), j, &c);
                if (!problem && means != 0.0) {
                    lockin_set_means(live_lockin(&live), static_cast<uint32_t>(means));
                    lockin_means_keep = static_cast<uint32_t>(means);
                }
                if (!problem && r->args[3] > 0.0) lockin_set_rate(live_lockin(&live), r->args[3]);
                double enbw = 0.0, settle = 0.0;
                if (problem || !lockin_set_demod(live_lockin(&live), j, &c, &enbw, &settle)) {
                    DETAIL("requested: demodulator %u, input %s, channels A %u and B %u, reference %u (number %u), "
                           "frequency %g Hz, harmonic %u, poles %u, tau %g s, periods %u, ratio to %d; the input "
                           "stream has %u channels", j, c.input == LI_DIFFERENCE ? "difference" : "one channel", c.a,
                           c.b, static_cast<unsigned>(c.ref), ref_number, c.freq, c.harmonic, c.poles, c.tau,
                           c.sync_periods, c.ratio_to, live_lockin(&live)->channels);
                    fail(r, &status, 3, problem ? problem : "demodulator settings out of range");
                    break;
                }
                if (r->args[3] > 0.0 && std::fabs(lockin_rate(live_lockin(&live)) - r->args[3]) > 1e-9)
                    DETAIL("adjusted: output rate %g -> %g Sa/s (the nearest rate that divides the sample rate and "
                           "is fast enough for the shortest filter)", r->args[3], lockin_rate(live_lockin(&live)));
                lockin_keep[j] = {true, c, ref_number};
                lockin_stream_follow(&host, &live, &lockin_stream_rate);
                live_lockin_snapshot(&live);
                r->results[0] = enbw;
                r->results[1] = settle;
                r->results[2] = lockin_rate(live_lockin(&live));
                r->results[3] = live_lockin(&live)->D;
                reply(r, 0, c.ref == REF_GENERATOR && c.gen_step == 0 ? "demodulator set; its tone does not play"
                                                                         : "demodulator set");
                break;
            }
            case CMD_METERS_SET: {
                if (!live_ready || live.meters.fs <= 0.0) {
                    fail(r, &status, 1, "no meters");
                    break;
                }
                meters_interval = r->args[0];
                // Switched on from off (a client that turned the bank off while nobody read it asks for it again,
                // Section 19.3): the bank starts afresh, as at an open of the input, so that no time weighting, filter
                // state, Leq or hold carries what was measured before the pause and no interval spans it; the harmonic
                // readings as they were set, their reference handed over again by the main loop.
                if (!live.meters_on && meters_interval > 0.0 && live_meters_init(&live, kMetersSlot, meters_interval)) {
                    live_meters_peaks(&live, meters_peaks);
                    if (mh.on) live_meters_harmonics(&live, true, mh.window);
                    mh.sent = false;
                } else {
                    live_meters_set(&live, meters_interval);
                }
                r->results[0] = live.meters_on ? live.meters.interval_s : 0.0;
                r->results[1] = static_cast<double>(live.meters.interval_frames);
                reply(r, 0, live.meters_on ? "meters on" : "meters off");
                break;
            }
            case CMD_FILTER_LOAD: {  // one section into the staging area (interfaces.md, Section 20.1)
                const int64_t k = r->iargs[0], id = r->iargs[1];
                if (k < 0 || k >= static_cast<int64_t>(kFilterMaxSections)) {
                    fail(r, &status, 3, "section number out of range");
                    break;
                }
                if (id != fstage.load_id) {
                    fstage.load_id = id;
                    fstage.loaded = 0;
                    std::memset(fstage.taps_loaded, 0, sizeof(fstage.taps_loaded));
                }
                for (int i = 0; i < 5; ++i) fstage.sos[k][i] = r->args[i];
                fstage.loaded |= 1u << k;
                uint32_t staged = 0;
                for (uint32_t b = fstage.loaded; b; b &= b - 1) ++staged;
                r->results[0] = staged;
                reply(r, 0, "section staged");
                break;
            }
            case CMD_FILTER_TAPS: {  // eight FIR taps into the staging area (plan Section 64)
                const int64_t k = r->iargs[0], id = r->iargs[1];
                if (k < 0 || k >= static_cast<int64_t>(kFilterMaxTaps)) {
                    fail(r, &status, 3, "tap number out of range");
                    break;
                }
                if (id != fstage.load_id) {
                    fstage.load_id = id;
                    fstage.loaded = 0;
                    std::memset(fstage.taps_loaded, 0, sizeof(fstage.taps_loaded));
                }
                for (int64_t i = 0; i < 8 && k + i < static_cast<int64_t>(kFilterMaxTaps); ++i) {
                    fstage.taps[k + i] = r->args[i];
                    fstage.taps_loaded[(k + i) / 64] |= uint64_t{1} << ((k + i) % 64);
                }
                uint32_t staged = 0;
                for (uint64_t w : fstage.taps_loaded)
                    for (uint64_t b = w; b; b &= b - 1) ++staged;
                r->results[0] = staged;
                reply(r, 0, "taps staged");
                break;
            }
            case CMD_FILTER_APPLY:
            case CMD_FILTER_OFF: {
                if (!live_ready || in.slot < 0 || !host.slots[in.slot].has_filter) {
                    fail(r, &status, 1, "no input filter");
                    break;
                }
                StreamSlot& sl = host.slots[in.slot];
                const uint32_t C = sl.views.ring.channels < kFilterMaxChannels ? sl.views.ring.channels
                                                                                 : kFilterMaxChannels;
                const uint32_t all = C >= 32 ? 0xFFFFFFFFu : (1u << C) - 1u;
                uint32_t mask = static_cast<uint32_t>(r->iargs[2]) & all;
                if (r->iargs[2] == 0) mask = all;
                FilterChannelConfig chc;
                std::memset(&chc, 0, sizeof(chc));
                double max_pole = 0.0;
                if (r->code == CMD_FILTER_APPLY) {
                    const int64_t n = r->iargs[0], id = r->iargs[1];
                    if (!(std::fabs(r->args[0] - fs_in) < 0.5)) {
                        fail(r, &status, 3, "designed for another sample rate");
                        break;
                    }
                    if (n < 0 || n > static_cast<int64_t>(kFilterMaxSections)) {
                        fail(r, &status, 3, "section count out of range");
                        break;
                    }
                    const uint32_t need = n >= 32 ? 0xFFFFFFFFu : (1u << n) - 1u;
                    if (n > 0 && (id != fstage.load_id || (fstage.loaded & need) != need)) {
                        fail(r, &status, 3, "not every section was staged under this load number");
                        break;
                    }
                    chc.n_sections = static_cast<uint32_t>(n);
                    if (r->iargs[3] < 0 || r->iargs[3] > n) {
                        fail(r, &status, 3, "parallel section count out of range");
                        break;
                    }
                    chc.n_parallel = static_cast<uint32_t>(r->iargs[3]);  // the last of the n are summed
                    std::memcpy(chc.sos, fstage.sos, sizeof(double) * 5 * static_cast<size_t>(n));
                    // args[2]: the staged taps' count (code 98), any taps, in place of the Gaussian (plan Section 64)
                    const double nt_d = r->args[2];
                    if (!(nt_d >= 0.0 && nt_d <= static_cast<double>(kFilterMaxTaps)) || nt_d != std::floor(nt_d)) {
                        fail(r, &status, 3, "tap count out of range");
                        break;
                    }
                    const auto nt = static_cast<uint32_t>(nt_d);
                    if (nt > 0 && r->args[1] > 0.0) {
                        fail(r, &status, 3, "a Gaussian width and taps");
                        break;
                    }
                    if (nt > 0) {
                        bool staged = id == fstage.load_id;
                        for (uint32_t m = 0; staged && m < nt; ++m)
                            staged = (fstage.taps_loaded[m / 64] >> (m % 64)) & 1u;
                        if (!staged) {
                            fail(r, &status, 3, "taps not all staged");
                            break;
                        }
                        chc.n_taps = nt;
                        std::memcpy(chc.taps, fstage.taps, sizeof(double) * nt);
                    }
                    if (r->args[1] > 0.0) {  // the Gaussian FIR, from its width in frames
                        chc.fir_sigma = r->args[1];
                        chc.n_taps = filter_gaussian_taps(r->args[1], chc.taps);
                        if (chc.n_taps == 0) {
                            fail(r, &status, 3, "the Gaussian FIR would need more than 255 taps");
                            break;
                        }
                    }
                    if (const char* why = filter_check(&chc, &max_pole)) {
                        fail(r, &status, 3, why);
                        break;
                    }
                }
                FilterConfig& cfg = *fsubmit;
                cfg.mask = mask;
                cfg.generation = fgeneration + 1;
                cfg.settle_frames = filter_settle_frames(&chc);
                for (uint32_t c = 0; c < C; ++c)
                    if (mask >> c & 1u) cfg.ch[c] = chc;
                if (!filter_submit(&sl.filter, &cfg, 200)) {
                    fail(r, &status, 6, "the input is not running: the filter was not taken");
                    break;
                }
                ++fgeneration;
                const double settle_s = static_cast<double>(cfg.settle_frames) / fs_in;
                for (uint32_t c = 0; c < C; ++c)
                    if (mask >> c & 1u) {
                        fapplied->ch[c] = chc;
                        fchan_gen[c] = cfg.generation;
                        fchan_settle_s[c] = settle_s;
                    }
                fapplied_fs = fs_in;
                frate_mismatch = false;
                live.filtered_active = filter_any();
                // The capture thread starts it at its next packet: wait for that, so that the reply has the index.
                for (int i = 0; i < 300 && sl.filter.applied_generation.load(std::memory_order_acquire) !=
                                               cfg.generation; ++i)
                    plat_sleep_ms(1);
                const bool started = sl.filter.applied_generation.load(std::memory_order_acquire) == cfg.generation;
                r->results[0] = cfg.generation;
                r->results[1] = started ? static_cast<double>(sl.filter.start_index.load(std::memory_order_acquire))
                                        : -1.0;
                r->results[2] = settle_s;
                r->results[3] = max_pole;
                publish_filter();
                reply(r, 0, !started ? "filter queued for the next packet"
                            : r->code == CMD_FILTER_OFF ? "filter off" : "filter applied");
                break;
            }
            case CMD_METERS_RESET:
                if (!live_ready || live.meters.fs <= 0.0) {
                    fail(r, &status, 1, "no meters");
                    break;
                }
                live_meters_reset(&live);
                reply(r, 0, "meters reset");
                break;
            case CMD_METERS_PEAKS: {  // how the meters read their peaks (interfaces.md, Section 19.3)
                // Kept whether or not the bank runs or an input is open, as the interval is, and handed to the bank
                // whenever it starts (above), so that the gateway's one code 100 per engine is enough; only an
                // unknown method is refused.
                if (r->iargs[0] < 0 || r->iargs[0] > MP_OVERSAMPLE) {
                    fail(r, &status, 3, "method: 0 samples, 1 parabola, 2 4x");
                    break;
                }
                meters_peaks = static_cast<uint32_t>(r->iargs[0]);
                if (live_ready) live_meters_peaks(&live, meters_peaks);  // the bank's holds and steps start again
                r->results[0] = static_cast<double>(meters_peaks);
                reply(r, 0, meters_peaks == MP_OVERSAMPLE ? "peaks from four points a frame"
                            : meters_peaks == MP_PARABOLA ? "peaks from a parabola through the samples"
                                                          : "peaks from the samples");
                break;
            }
            case CMD_METERS_HARMONICS: {  // the meters' harmonic readings on or off (interfaces.md, Section 26.6)
                int32_t code = 0;
                const bool have = live_ready && live.meters.fs > 0.0;
                if (const char* why = meters_harmonics_problem(r->iargs[0], r->iargs[1], r->iargs[2], have,
                                                               have && live.meters_on, &code)) {
                    fail(r, &status, code, why);
                    break;
                }
                const bool on = r->iargs[0] != 0;
                if (on) {
                    const uint32_t tone = static_cast<uint32_t>(r->iargs[1]);
                    const auto window = static_cast<HarmonicsWindow>(r->iargs[2]);
                    if (!mh.on || tone != mh.tone) mh.sent = false;  // a reference for the tone asked for
                    mh.tone = tone;
                    mh.window = window;
                }
                mh.on = on;
                live_meters_harmonics(&live, on, mh.window);
                meters_harmonics_follow();
                r->results[0] = on ? 1.0 : 0.0;
                reply(r, 0, on ? "harmonics on" : "harmonics off");
                break;
            }
            case CMD_LOCKIN_OFF:
            case CMD_LOCKIN_AUTOPHASE:
            case CMD_LOCKIN_RESET: {
                if (!live_ready || !live.lockin_on) {
                    fail(r, &status, 1, "no lock-in");
                    break;
                }
                LockinBank* k = live_lockin(&live);
                const int32_t j = static_cast<int32_t>(r->target);
                // a demodulator of the bank that is off is refused by that name, as lockin_set_phase does, and a
                // number beyond the bank as no such demodulator (framework_plan.md, Sections 58.3 and 58.4)
                const char* missing =
                    j >= 0 && j < static_cast<int32_t>(kMaxDemods) ? "demodulator is off" : "no such demodulator";
                if (r->code == CMD_LOCKIN_RESET) {
                    // the target's filters only, or with -1 every filter and every PLL's lock (interfaces.md, 16.4)
                    const char* said = lockin_reset_command(k, j, k->next_index);
                    if (!said) {
                        fail(r, &status, 2, missing);
                        break;
                    }
                    reply(r, 0, said);
                } else if (j < 0 || j >= static_cast<int32_t>(kMaxDemods) || !k->d[j].enabled) {
                    fail(r, &status, 2, missing);
                    break;
                } else if (r->code == CMD_LOCKIN_OFF) {
                    lockin_demod_off(k, static_cast<uint32_t>(j));
                    lockin_keep[j].set = false;
                    lockin_stream_follow(&host, &live, &lockin_stream_rate);
                    reply(r, 0, "demodulator off");
                } else {
                    // Auto phase (interfaces.md, Section 16.4): iargs[0] 0 asks for it, 1 reads how it stands. results:
                    // the phase offset in force (rad), the time a wait still needs (s), the state (LockinAutophase)
                    const uint32_t jj = static_cast<uint32_t>(j);
                    if (r->iargs[0] != 1) lockin_autophase(k, jj);
                    double offset = 0.0, left = 0.0;
                    const LockinAutophase st = lockin_autophase_state(k, jj, &offset, &left);
                    r->results[0] = offset;
                    r->results[1] = left;
                    r->results[2] = static_cast<double>(st);
                    lockin_keep[j].c.phase_offset = offset;  // a stream that starts again sets it with this offset
                    reply(r, 0, st == LOCKIN_AP_APPLIED   ? "phase offset set"
                                : st == LOCKIN_AP_WAITING ? "averaging 10 tau"
                                                          : "no auto phase");
                }
                live_lockin_snapshot(&live);
                break;
            }
            case CMD_COUNTERS_RESET: {  // the streams' health counters, zeroed by each stream's own thread
                const uint64_t which = r->iargs[0] & 3 ? static_cast<uint64_t>(r->iargs[0]) & 3 : 3;
                uint32_t asked = 0;
                for (uint32_t i = 0; i < kMaxStreams; ++i) {
                    StreamSlot* sl = &host.slots[i];
                    if (!sl->open) continue;
                    if (sl->direction == DIR_CAPTURE && (which & 1)) {
                        sl->ingest.counters.reset_request.fetch_add(1, std::memory_order_release);
                        ++asked;
                    } else if (sl->direction != DIR_CAPTURE && (which & 2)) {
                        sl->output.counters.reset_request.fetch_add(1, std::memory_order_release);
                        ++asked;
                    }
                }
                if (asked == 0) {
                    fail(r, &status, 1, "no such stream open");
                    break;
                }
                // the frames the live analysis lost start again with the input's counters (Section 134.4)
                if ((which & 1) != 0 && live_ready) live_reset_missed(&live);
                r->results[0] = asked;
                reply(r, 0, "counters reset at next packet");
                break;
            }
            case CMD_LOCKIN_STATS: {  // every demodulator's statistics window, and a new start of the statistics
                if (!live_ready || !live.lockin_on) {
                    fail(r, &status, 1, "no lock-in");
                    break;
                }
                const double window = r->args[0];
                const bool reset = (r->iargs[0] & 1) != 0;
                if (!(window >= 0.0) || window > 1e6) {
                    DETAIL("requested: statistics window %g s; allowed: 0 (keep) to 1e6 s", window);
                    fail(r, &status, 2, "statistics window out of range");
                    break;
                }
                // iargs[1]: the demodulators whose statistics start again, bit j demodulator j; 0: every one
                const uint32_t mask = static_cast<uint32_t>(r->iargs[1] & 0xFF);
                lockin_set_stats(live_lockin(&live), window, reset, mask ? mask : 0xFFu);
                if (window > 0.0) {  // the window in outputs is held to 2 to 2^20 outputs at the bank's rate
                    const LockinBank* kb = live_lockin(&live);
                    for (uint32_t j = 0; j < kMaxDemods; ++j) {
                        if (!kb->d[j].enabled) continue;
                        const double used = kb->d[j].nw / lockin_rate(kb);
                        if (std::fabs(used - window) > 0.5 / lockin_rate(kb))
                            DETAIL("clipped: statistics window %g -> %g s (%u outputs at %g Sa/s; 2 to 1048576 outputs)",
                                   window, used, kb->d[j].nw, lockin_rate(kb));
                        break;
                    }
                }
                if (window > 0.0)  // a demodulator set again after a stream reopens keeps the window
                    for (uint32_t j = 0; j < kMaxDemods; ++j) lockin_keep[j].c.stats_window = window;
                reply(r, 0, reset ? (window > 0.0 ? "statistics window set and started again" : "statistics started again")
                                  : "statistics window set");
                live_lockin_snapshot(&live);
                break;
            }
            case CMD_GEN_REFERENCE: {  // a tone's or source's phase reference (interfaces.md, Section 8.10)
                const int64_t kind = r->iargs[0], which = r->iargs[1];
                if (queue == nullptr) {
                    fail(r, &status, 1, "no output");
                    break;
                }
                if (kind == 2) {  // the output index of the generator's last applied change (plan Section 89.7)
                    r->results[0] = static_cast<double>(queue->applied_index.load(std::memory_order_acquire));
                    reply(r, 0, "applied index");
                    break;
                }
                if (kind == 3) {  // a row's own modulator (gen_mod.h; interfaces.md, Section 42.2)
                    uint64_t p0 = 0, st = 0;
                    if (which < 0 || which >= static_cast<int64_t>(kModRows) || r->iargs[2] < 0 || r->iargs[2] > 1) {
                        fail(r, &status, 2, "no such row or part");
                        break;
                    }
                    if (!gen_commands_mod_reference(queue, static_cast<uint32_t>(which),
                                                    static_cast<uint32_t>(r->iargs[2]), &p0, &st) || st == 0) {
                        fail(r, &status, 3, "no own modulator there");
                        break;
                    }
                    r->results[0] = 0.0;  // the phase at output frame 0
                    r->results[1] = static_cast<double>(p0 >> 32);
                    r->results[2] = static_cast<double>(p0 & 0xffffffffull);
                    r->results[3] = static_cast<double>(st);
                    reply(r, 0, "modulator reference");
                    break;
                }
                if (kind == 4) {  // a tone's phase at output frame 0 (framework_plan.md, Section 154, Eq. 542)
                    if (which < 0 || which >= static_cast<int64_t>(kMaxTones)) {
                        fail(r, &status, 2, "no such tone");
                        break;
                    }
                    uint64_t i0 = 0, p0 = 0, st = 0;
                    if (!gen_commands_tone_reference(queue, static_cast<uint32_t>(which), &i0, &p0, &st) || st == 0) {
                        fail(r, &status, 3, "no phase: not playing");
                        break;
                    }
                    const uint64_t origin = p0 - i0 * st;  // wrapping: the phase the tone has at frame 0
                    r->results[0] = static_cast<double>(i0);
                    r->results[1] = static_cast<double>(origin >> 32);
                    r->results[2] = static_cast<double>(origin & 0xffffffffull);
                    r->results[3] = static_cast<double>(st);
                    reply(r, 0, "phase at frame 0");
                    break;
                }
                if (!((kind == 0 && which >= 0 && which < kMaxTones) ||
                      (kind == 1 && which >= 0 && which < kMaxSourceSlots))) {
                    fail(r, &status, 2, kind == 0 ? "no such tone" : "no such source");
                    break;
                }
                uint64_t i0 = 0, p0 = 0, st = 0;
                const bool has = kind == 0 ? gen_commands_tone_reference(queue, static_cast<uint32_t>(which), &i0, &p0, &st)
                                           : gen_commands_source_reference(queue, static_cast<uint32_t>(which), &i0, &p0, &st);
                if (!has || st == 0) {
                    fail(r, &status, 3, "no phase: not playing");
                    break;
                }
                r->results[0] = static_cast<double>(i0);
                r->results[1] = static_cast<double>(p0 >> 32);
                r->results[2] = static_cast<double>(p0 & 0xffffffffull);
                r->results[3] = static_cast<double>(st);
                reply(r, 0, "phase reference");
                break;
            }
            case CMD_LOCKIN_RETUNE: {  // a fixed oscillator retuned live (interfaces.md, Section 16.8)
                const uint32_t j = r->target;
                const double freq = r->args[0];
                if (r->iargs[0] == 1) {
                    const char* problem = fast_retune(g_fast, j, freq);
                    if (problem) {
                        DETAIL("requested: fast demodulator %u retuned to %g Hz; half the sample rate is %g Hz", j, freq,
                               0.5 * g_fast->fs);
                        fail(r, &status, 3, problem);
                        break;
                    }
                    r->results[0] = static_cast<double>(nco_step(freq, g_fast->fs)) / kTwoTo64 * g_fast->fs;
                    r->results[1] = 0.0;
                    if (live_ready && live.lockin_on) live_lockin_snapshot(&live);
                    reply(r, 0, "retuned");
                    break;
                }
                if (r->iargs[0] != 0) {
                    fail(r, &status, 2, "kind must be 0 bank or 1 fast");
                    break;
                }
                if (!live_ready || !live.lockin_on) {
                    fail(r, &status, 1, "no lock-in");
                    break;
                }
                LockinBank* k = live_lockin(&live);
                bool restarted = false;
                const char* problem = lockin_retune(k, j, freq, k->next_index, &restarted);
                if (problem) {
                    DETAIL("requested: demodulator %u retuned to %g Hz; half the sample rate is %g Hz", j, freq,
                           0.5 * k->fs);
                    fail(r, &status, 3, problem);
                    break;
                }
                lockin_keep[j].c.freq = freq;  // a stream that starts again sets the demodulator at its new frequency
                if (restarted) lockin_stream_follow(&host, &live, &lockin_stream_rate);
                live_lockin_snapshot(&live);
                r->results[0] = static_cast<double>(k->d[j].osc_step) / kTwoTo64 * k->fs;
                r->results[1] = restarted ? 1.0 : 0.0;
                reply(r, 0, restarted ? "retuned, mean started again" : "retuned");
                break;
            }
            case CMD_LOCKIN_PHASE: {  // a phase offset set live (interfaces.md, Section 16.9)
                const uint32_t j = r->target;
                const double phase = r->args[0];
                if (r->iargs[0] == 1) {
                    const char* problem = fast_rephase(g_fast, j, phase);
                    if (problem) {
                        fail(r, &status, 3, problem);
                        break;
                    }
                    r->results[0] = g_fast->pending.cfg[j].phase_offset;
                    if (live_ready && live.lockin_on) live_lockin_snapshot(&live);
                    reply(r, 0, "phase set");
                    break;
                }
                if (r->iargs[0] != 0) {
                    fail(r, &status, 2, "kind must be 0 bank or 1 fast");
                    break;
                }
                if (!live_ready || !live.lockin_on) {
                    fail(r, &status, 1, "no lock-in");
                    break;
                }
                LockinBank* k = live_lockin(&live);
                const char* problem = lockin_set_phase(k, j, phase);
                if (problem) {
                    fail(r, &status, 3, problem);
                    break;
                }
                // a stream that starts again sets the demodulator with this offset
                lockin_keep[j].c.phase_offset = k->d[j].cfg.phase_offset;
                live_lockin_snapshot(&live);
                r->results[0] = k->d[j].cfg.phase_offset;
                reply(r, 0, "phase set");
                break;
            }
            case CMD_FAST_SET:
            case CMD_FAST_OFF: {
                const uint32_t j = r->target;
                if (j >= kFastDemods) {
                    fail(r, &status, 1, "no such fast demodulator");
                    break;
                }
                if (r->code == CMD_FAST_OFF) {
                    fast_off(g_fast, j);
                    reply(r, 0, "fast demodulator off");
                } else {
                    FastConfig c = {};
                    const uint64_t i0 = static_cast<uint64_t>(r->iargs[0]), i1 = static_cast<uint64_t>(r->iargs[1]);
                    c.input = static_cast<uint32_t>(i0 & 0xFF);
                    c.ref = static_cast<uint32_t>((i0 >> 8) & 0xFF);
                    c.tone = static_cast<uint32_t>((i0 >> 16) & 0xFF);
                    c.harmonic = static_cast<uint32_t>(i1 & 0xFF);
                    c.poles = static_cast<uint32_t>((i1 >> 8) & 0xFF);
                    c.freq = r->args[0];
                    c.phase_offset = r->args[1];
                    c.tau = r->args[2];
                    if (!fast_set(g_fast, j, &c)) {
                        DETAIL("requested: fast demodulator %u, input %u, reference %u, tone %u, frequency %g Hz, "
                               "harmonic %u, poles %u, tau %g s, phase %g rad; half the sample rate is %g Hz", j, c.input,
                               c.ref, c.tone, c.freq, c.harmonic, c.poles, c.tau, c.phase_offset, 0.5 * g_fast->fs);
                        fail(r, &status, 3, fast_problem(g_fast, j, &c) ? fast_problem(g_fast, j, &c) : "fast demodulator settings out of range");
                        break;
                    }
                    // the figures of the filter as set: poles 2, the one-period mean at the reference's frequency now
                    uint64_t L = 1;
                    if (c.poles == 2) {
                        double fd = 0.0;
                        if (c.ref == FAST_OSCILLATOR) {
                            fd = c.freq * c.harmonic;
                        } else {
                            uint64_t g0 = 0, p0 = 0, st = 0;
                            if (queue != nullptr && gen_commands_tone_reference(queue, c.tone, &g0, &p0, &st))
                                fd = static_cast<double>(st) / 18446744073709551616.0 * c.harmonic * g_fast->fs;
                        }
                        L = fast_mean_length(g_fast->fs, fd);
                    }
                    fast_figures(g_fast->fs, c.poles, c.tau, L, &r->results[0], &r->results[1]);
                    reply(r, 0, "fast demodulator set");
                }
                if (live_ready && live.lockin_on) live_lockin_snapshot(&live);
                break;
            }
            case CMD_CTL_SET:
            case CMD_CTL_OFF: {
                if (r->code == CMD_CTL_OFF) {
                    ctl_off(g_ctl);
                    reply(r, 0, "controller off");
                } else {
                    CtlConfig c = {};
                    const uint64_t i0 = static_cast<uint64_t>(r->iargs[0]);
                    c.demod = static_cast<uint32_t>(i0 & 0xFF);
                    c.quantity = static_cast<uint32_t>((i0 >> 8) & 0xFF);
                    c.actuator = static_cast<uint32_t>((i0 >> 16) & 0xFF);
                    c.tone = static_cast<uint32_t>(r->iargs[1]);
                    c.setpoint = r->args[0];
                    c.kp = r->args[1];
                    c.ki = r->args[2];
                    c.out_min = r->args[3];
                    c.out_max = r->args[4];
                    c.slew = r->args[5];
                    if (!output_running()) {
                        fail(r, &status, 1, rslot < 0 ? "no output stream to act on" : "output device disconnected");
                        break;
                    }
                    if (!ctl_set(g_ctl, &c)) {
                        DETAIL("requested: fast demodulator %u, quantity %u, actuator %u, tone %u, setpoint %g, kp %g, "
                               "ki %g, limits %g to %g, slew %g", c.demod, c.quantity, c.actuator, c.tone, c.setpoint,
                               c.kp, c.ki, c.out_min, c.out_max, c.slew);
                        fail(r, &status, 3, ctl_problem(g_ctl, &c) ? ctl_problem(g_ctl, &c) : "controller settings out of range");
                        break;
                    }
                    reply(r, 0, "controller set");
                }
                if (live_ready && live.lockin_on) live_lockin_snapshot(&live);
                break;
            }
            case CMD_PLL_SET:
            case CMD_PLL_OFF: {
                if (!live_ready || !live.lockin_on || r->target >= kMaxPlls) {
                    fail(r, &status, 1, "no lock-in, or no such PLL");
                    break;
                }
                if (r->code == CMD_PLL_OFF) {
                    lockin_pll_off(live_lockin(&live), r->target);
                    reply(r, 0, "PLL off");
                } else {
                    PllConfig pc;
                    pc.channel = static_cast<uint32_t>(r->iargs[0]);
                    pc.f_start = r->args[0];
                    pc.bandwidth = r->args[1] > 0.0 ? r->args[1] : 1.0;
                    pc.lock_phase_rms = r->args[2] > 0.0 ? r->args[2] : 0.05;
                    pc.min_amplitude = r->args[3] > 0.0 ? r->args[3] : 1e-4;
                    if (!(r->args[1] > 0.0)) DETAIL("adjusted: PLL loop bandwidth %g -> 1 Hz (the default)", r->args[1]);
                    if (!(r->args[2] > 0.0)) DETAIL("adjusted: PLL lock limit %g -> 0.05 rad rms (the default)", r->args[2]);
                    if (!(r->args[3] > 0.0)) DETAIL("adjusted: PLL minimum amplitude %g -> 1e-4 FS rms (the default)",
                                                    r->args[3]);
                    if (!lockin_set_pll(live_lockin(&live), r->target, &pc)) {
                        DETAIL("requested: PLL %u on channel %u (from 0), start %g Hz, bandwidth %g Hz; the input stream "
                               "has %u channels", r->target, pc.channel, pc.f_start, pc.bandwidth,
                               live_lockin(&live)->channels);
                        fail(r, &status, 3, lockin_pll_problem(live_lockin(&live), r->target, &pc) ? lockin_pll_problem(live_lockin(&live), r->target, &pc)
                                                                                       : "PLL settings out of range");
                        break;
                    }
                    r->results[0] = pc.f_start;
                    reply(r, 0, pc.f_start > 0.0 ? "PLL started" : "PLL started; finding the frequency");
                }
                live_lockin_snapshot(&live);
                break;
            }
            case CMD_INPUT_REOPEN: {
                if (fra.worker.joinable()) {
                    fail(r, &status, 6, "cancel the FRA sweep first");
                    break;
                }
                const int64_t m = r->iargs[0];
                ShareMode sh = m == 2 ? SHARE_EXCLUSIVE : SHARE_SHARED;
                ProcessingMode pm = m == 1 ? PROC_DEFAULT : PROC_RAW;
                const double rq = r->args[0];  // the exclusive-mode rate to ask (Hz); 0 keeps the one asked so far
                if (rq != 0 && (!(rq >= 8000 && rq <= 768000) || rq != std::floor(rq))) {
                    fail(r, &status, 3, "rate out of range");
                    break;
                }
                // args[1]: the buffer to ask, in ms (frames per half on ASIO); 0 keeps the one asked so far, a negative
                // value asks for the default (framework_plan.md, Section 110.19, D6). Refused only where it would
                // break the arithmetic, as --buffer-ms and --asio-size are.
                const double bq = r->args[1];
                if (!std::isfinite(bq) || bq > (m == 3 ? 1048576.0 : 1e9) || (m == 3 && bq != std::floor(bq))) {
                    fail(r, &status, 3, "buffer out of range");
                    break;
                }
                const double buf = bq > 0 ? bq : (bq < 0 ? o.buffer_ms : g_buffer_req[0]);
                if (m == 3) {  // ASIO: both directions on the driver named (framework_plan.md, Section 110.19)
#ifdef SCM_ASIO
                    asio_command(r, &status, rq, bq);
#else
                    fail(r, &status, 2, "this engine has no ASIO");
#endif
                    break;
                }
#ifdef SCM_ASIO
                if (asio_mode()) {  // the driver is left for a Windows endpoint: the one named, else the one before
                    wchar_t dev[256];
                    const bool named = device_id_of_text(r->text, sizeof(r->text), dev, 256) &&
                                       std::wcsncmp(dev, L"asio:", 5) != 0;
                    const wchar_t* target =
                        named ? dev : (before_asio.have_in ? before_asio.in_id.c_str() : nullptr);
                    const uint32_t old_rate = g_rate_req[0];
                    const double old_buf = g_buffer_req[0];
                    if (rq != 0) g_rate_req[0] = static_cast<uint32_t>(std::llround(rq));
                    g_buffer_req[0] = buf;
                    if (leave_asio(true, target, sh, pm, err, sizeof(err))) {
                        r->results[0] = in.slot;
                        r->results[1] = rslot;
                        reply(r, 0, "input and output reopened");
                    } else {
                        g_rate_req[0] = old_rate;
                        g_buffer_req[0] = old_buf;
                        fail(r, &status, 6,
                             std::strcmp(err, kOutputBusy) == 0 ? kOutputBusy : "reopen failed; ASIO as before");
                    }
                    break;
                }
#endif
                if (in.slot < 0) {  // no input open: open one, on the endpoint named or the default (plan Section 62)
                    wchar_t dev[256];
                    if (!device_id_of_text(r->text, sizeof(r->text), dev, 256)) dev[0] = 0;
                    const uint32_t in_old = g_rate_req[0];
                    const double in_old_buf = g_buffer_req[0];
                    if (rq != 0) g_rate_req[0] = static_cast<uint32_t>(std::llround(rq));  // the rate asked, for it
                    g_buffer_req[0] = buf;
                    if (input_open(&in, &host, o, dev, sh, pm, false, err, sizeof(err))) {
                        input_start(&in, &host);
                        live_attach();
                        pass_attach();
                        devices_mark();
                        controls_update(true, true);
                        host_publish_state(&host);
                        print_stream("input", in.ws);
                        r->results[0] = in.slot;
                        reply(r, 0, m == 2 ? "input exclusive" : (m == 1 ? "input shared, default" : "input shared, raw"));
                    } else {
                        g_rate_req[0] = in_old;
                        g_buffer_req[0] = in_old_buf;
                        std::printf("opening the input: %s\n", err);
                        fail(r, &status, 6, "open failed; no input");
                    }
                    break;
                }
                wchar_t dev[256];
                const bool other = device_id_of_text(r->text, sizeof(r->text), dev, 256) && std::wcscmp(dev, in.ws.id) != 0;
                if (other && sysfx_held) {  // the enhancements were switched off on the endpoint the input leaves
                    if (sysfx_restore(in.ws.id, journal, err, sizeof(err)) == 0) {
                        sysfx_held = false;
                        sysfx_owner = -1;
                    }
                }
                // A new rate on a card that the output also uses in exclusive mode: the output is closed first and
                // opened again after the input at the same rate (same_card); the generator is made again, and the
                // reply "input and output reopened" tells the gateway so.
                const uint32_t rate = static_cast<uint32_t>(std::llround(rq));
                const bool linked = rate != 0 && sh == SHARE_EXCLUSIVE && rslot >= 0 &&
                                    render_share == SHARE_EXCLUSIVE && same_card(other ? dev : in.ws.id, rs.id);
                if (linked) {
                    const std::wstring out_id(rs.id);
                    if (reopen_pair(other ? dev : nullptr, out_id.c_str(), rate, buf)) {
                        r->results[0] = in.slot;
                        reply(r, 0, "input and output reopened");
                    } else {
                        fail(r, &status, 6, "rate change failed, stopped");
                    }
                    break;
                }
                const bool in_ok =
                    reopen_input(other ? dev : nullptr, sh, pm, sysfx_held, err, sizeof(err), rate, buf);
                if (in_ok) {
                    r->results[0] = in.slot;
                    reply(r, 0, m == 2 ? "input exclusive" : (m == 1 ? "input shared, default" : "input shared, raw"));
                } else {
                    std::printf("reopening the input: %s\n", err);
                    fail(r, &status, 6,
                         std::strcmp(err, kOutputBusy) == 0 ? kOutputBusy : "reopen failed; input as before");
                }
                break;
            }
            case CMD_SYSFX_DISABLE:
            case CMD_SYSFX_RESTORE: {
                if (fra.worker.joinable()) {
                    fail(r, &status, 6, "cancel the FRA sweep first");
                    break;
                }
                if (in.slot < 0 || !journal[0]) {
                    fail(r, &status, 1, "no input stream");
                    break;
                }
                if (asio_mode()) {  // the ASIO driver's input passes no Windows enhancement
                    fail(r, &status, 1, "no enhancements on ASIO");
                    break;
                }
                if (r->code == CMD_SYSFX_DISABLE && r->iargs[0] != 1) {
                    fail(r, &status, 7, "needs the user's consent");
                    break;
                }
                if (r->code == CMD_SYSFX_DISABLE) {
                    if (sysfx_disable(in.ws.id, journal, err, sizeof(err)) != 0) {
                        std::printf("switching the enhancements off: %s\n", err);
                        fail(r, &status, 8, std::strstr(err, "administrator") ? "needs administrator rights" : "write refused");
                        break;
                    }
                    sysfx_held = true;
                    sysfx_owner = static_cast<int>(r->client);
                    if (!reopen_input(nullptr, in.share, in.processing, true, err, sizeof(err)) &&
                        std::strcmp(err, kOutputBusy) == 0) {  // nothing reopened: the change is undone (RACE-9)
                        sysfx_restore(in.ws.id, journal, err, sizeof(err));
                        sysfx_held = false;
                        sysfx_owner = -1;
                        fail(r, &status, 6, kOutputBusy);
                        break;
                    }
                    // If the reopened stream still lists effects, the switch did not help on this device: undo it.
                    if (in.ws.share == SHARE_SHARED && in.ws.effects_on != 0) {
                        sysfx_restore(in.ws.id, journal, err, sizeof(err));
                        sysfx_held = false;
                        sysfx_owner = -1;
                        reopen_input(nullptr, in.share, in.processing, false, err, sizeof(err));
                        reply(r, 9, "no effect on device; undone");
                    } else {
                        reply(r, 0, "enhancements off");
                    }
                } else {
                    if (sysfx_restore(in.ws.id, journal, err, sizeof(err)) != 0) {
                        std::printf("putting the enhancements back: %s\n", err);
                        fail(r, &status, 8, "restore refused");
                        break;
                    }
                    sysfx_held = false;
                    sysfx_owner = -1;
                    reopen_input(nullptr, in.share, in.processing, false, err, sizeof(err));
                    reply(r, 0, "enhancements restored");
                }
                r->results[0] = host_status(&host, in.slot)->sysfx_value;
                break;
            }
            case CMD_INPUT_CONTROLS_REFRESH: {
                if (ic_map.base == nullptr) {
                    fail(r, &status, 1, "no input controls mapping");
                    break;
                }
                if (in.slot < 0) {
                    controls_update(true, false);
                    fail(r, &status, 1, "no input");
                    break;
                }
                controls_update(true, true);
                const InputControlsHeader* h = static_cast<const InputControlsHeader*>(ic_map.base);
                r->results[0] = h->count;
                r->results[1] = h->route_count;
                reply(r, 0, "input controls listed");
                break;
            }
            case CMD_INPUT_CONTROL_SET: {
                if (ic_map.base == nullptr || in.slot < 0) {
                    fail(r, &status, 1, "no input");
                    break;
                }
                if (r->iargs[0] < 0 || r->iargs[0] >= kMaxInputControls) {
                    fail(r, &status, 2, "no such control");
                    break;
                }
                if (!std::isfinite(r->args[0])) {
                    fail(r, &status, 2, "the gain is not a number");
                    break;
                }
                char why[32];
                double back = 0.0;
                const int rc = input_control_set(ic_map.base, &in.ws, g_channel_map, static_cast<int>(r->iargs[0]),
                                                 r->args[0], &back, why, sizeof(why));
                r->results[0] = back;
                if (rc != 0) fail(r, &status, rc, why);
                else reply(r, 0, why);
                break;
            }
            case CMD_INPUT_ROUTE_SET: {
                if (ic_map.base == nullptr || in.slot < 0) {
                    fail(r, &status, 1, "no input");
                    break;
                }
                char name[64];
                std::snprintf(name, sizeof(name), "%.*s", static_cast<int>(sizeof(r->text)), r->text);
                char why[32];
                const int rc = input_route_set(ic_map.base, &in.ws, g_channel_map, name, why, sizeof(why));
                if (rc != 0) fail(r, &status, rc, why);
                else reply(r, 0, why);
                break;
            }
            case CMD_INPUT_CHANNELS_SET: {
                const int64_t m = r->iargs[0];
                if (m < 0 || m >= CHMAP_COUNT) {
                    fail(r, &status, 2, "no such channel map");
                    break;
                }
                g_channel_map = static_cast<uint32_t>(m);
                if (in.slot >= 0) host.slots[in.slot].ingest.channel_map.store(g_channel_map, std::memory_order_relaxed);
                controls_update(false, false);
                reply(r, 0, in.slot >= 0 && in.ws.channels != 2 ? "kept; the input is not stereo" : "channels mapped");
                break;
            }
            case CMD_DEVICES_REFRESH: {
                if (dev_map.base == nullptr) {
                    fail(r, &status, 1, "no device list");
                    break;
                }
                const int n = devices_refresh(err, sizeof(err));
                if (n < 0) {
                    std::printf("device list: %s\n", err);
                    fail(r, &status, 6, "could not list the devices");
                    break;
                }
                r->results[0] = n;
                reply(r, 0, "devices listed");
                break;
            }
            case CMD_STREAM_LATENCY: {  // shared streams in AAudio's low-latency mode, or not (command_ring.h)
                const int64_t v = r->iargs[0];
                if (v != 0 && v != 1) {
                    fail(r, &status, 3, "low latency: 0 or 1");
                    break;
                }
                g_low_latency_req = v == 1;
#ifdef __ANDROID__
                // the streams' status says so at once; each shared stream takes it when it next opens
                for (uint32_t i = 0; i < kMaxStreams; ++i) {
                    StreamStatus* s = host_status(&host, static_cast<int>(i));
                    if (s->in_use) s->low_latency_asked = v == 1 ? 1u : 0u;
                }
                host_publish_state(&host);
#endif
                reply(r, 0, v == 1 ? "shared streams in low-latency mode" : "shared streams in the ordinary mode");
                break;
            }
            case CMD_OUTPUT_REOPEN: {
                if (fra.worker.joinable()) {
                    fail(r, &status, 6, "cancel the FRA sweep first");
                    break;
                }
                const int64_t m = r->iargs[0];
                const ShareMode sh = m == 2 ? SHARE_EXCLUSIVE : SHARE_SHARED;
                const double rq = r->args[0];  // the exclusive-mode rate to ask (Hz); 0 keeps the one asked so far
                if (rq != 0 && (!(rq >= 8000 && rq <= 768000) || rq != std::floor(rq))) {
                    fail(r, &status, 3, "rate out of range");
                    break;
                }
                const double bq = r->args[1];  // the buffer, as for code 60
                if (!std::isfinite(bq) || bq > (m == 3 ? 1048576.0 : 1e9) || (m == 3 && bq != std::floor(bq))) {
                    fail(r, &status, 3, "buffer out of range");
                    break;
                }
                const double buf = bq > 0 ? bq : (bq < 0 ? o.buffer_ms : g_buffer_req[1]);
                if (m == 3) {  // ASIO: both directions on the driver named (framework_plan.md, Section 110.19)
#ifdef SCM_ASIO
                    asio_command(r, &status, rq, bq);
#else
                    fail(r, &status, 2, "this engine has no ASIO");
#endif
                    break;
                }
#ifdef SCM_ASIO
                if (asio_mode()) {  // the driver is left for a Windows endpoint: the one named, else the one before
                    wchar_t dev[256];
                    const bool named = device_id_of_text(r->text, sizeof(r->text), dev, 256) &&
                                       std::wcsncmp(dev, L"asio:", 5) != 0;
                    const wchar_t* target =
                        named ? dev : (before_asio.have_out ? before_asio.out_id.c_str() : nullptr);
                    const uint32_t old_rate = g_rate_req[1];
                    const double old_buf = g_buffer_req[1];
                    if (rq != 0) g_rate_req[1] = static_cast<uint32_t>(std::llround(rq));
                    g_buffer_req[1] = buf;
                    if (leave_asio(false, target, sh, PROC_RAW, err, sizeof(err))) {
                        r->results[0] = rslot;
                        r->results[1] = in.slot;
                        reply(r, 0, "output and input reopened");
                    } else {
                        g_rate_req[1] = old_rate;
                        g_buffer_req[1] = old_buf;
                        fail(r, &status, 6,
                             std::strcmp(err, kOutputBusy) == 0 ? kOutputBusy : "reopen failed; ASIO as before");
                    }
                    break;
                }
#endif
                const uint32_t old_rate = g_rate_req[1];
                const double old_buf = g_buffer_req[1];
                if (rslot < 0) {  // no output open: open one, on the endpoint named or the default (plan Section 62)
                    wchar_t dev[256];
                    if (!device_id_of_text(r->text, sizeof(r->text), dev, 256)) dev[0] = 0;
                    for (int& k : tone_owner) k = -1;
                    for (int& k : source_owner) k = -1;
                    if (rq != 0) g_rate_req[1] = static_cast<uint32_t>(std::llround(rq));  // the rate asked, for it
                    g_buffer_req[1] = buf;
                    if (render_open(dev, sh, err, sizeof(err))) {
                        // Replace any existing pass buffers before the new thread can borrow them.
                        pass_attach();
                        render_start();
                        devices_mark();
                        host_publish_state(&host);
                        print_stream("output", rs);
                        r->results[0] = rslot;
                        reply(r, 0, sh == SHARE_EXCLUSIVE ? "output exclusive" : "output shared");
                    } else {
                        g_rate_req[1] = old_rate;
                        g_buffer_req[1] = old_buf;
                        std::printf("opening the output: %s\n", err);
                        fail(r, &status, 6, "open failed; no output");
                    }
                    break;
                }
                wchar_t dev[256], old_id[256];
                std::wcsncpy(old_id, rs.id, 255);
                old_id[255] = 0;
                if (!device_id_of_text(r->text, sizeof(r->text), dev, 256)) std::wcsncpy(dev, old_id, 256);
                const uint32_t rate = static_cast<uint32_t>(rq);
                if (rate && sh == SHARE_EXCLUSIVE && in.slot >= 0 && in.share == SHARE_EXCLUSIVE &&
                    same_card(dev, in.ws.id)) {
                    if (reopen_pair(nullptr, dev, rate, -1.0, buf)) {
                        r->results[0] = rslot;
                        reply(r, 0, "output and input reopened");
                    } else {
                        fail(r, &status, 6, "rate change failed, stopped");
                    }
                    break;
                }
                const ShareMode old_share = render_share;
                for (int& k : tone_owner) k = -1;  // the generator is made again: every tone and source stops
                for (int& k : source_owner) k = -1;
                if (scope.set && scope.s.scope.trigger.type == TRIG_GENERATOR) scope.tone_step = ~0ull;
                if (rectrig.k.set && rectrig.k.s.scope.trigger.type == TRIG_GENERATOR) rectrig.k.tone_step = ~0ull;
                render_close();
                if (rate != 0 || std::wcscmp(dev, old_id) != 0) g_rate_req[1] = rate;
                g_buffer_req[1] = buf;
                bool ok = render_open(dev, sh, err, sizeof(err));
                if (!ok) {
                    std::printf("reopening the output: %s\n", err);
                    g_rate_req[1] = old_rate;  // the output as before, at the rate and the buffer it was asked
                    g_buffer_req[1] = old_buf;
                    char e2[128];
                    if (!render_open(old_id, old_share, e2, sizeof(e2))) std::printf("the output could not be reopened: %s\n", e2);
                }
                if (rslot >= 0) render_start();
                devices_mark();
                host_publish_state(&host);
                if (ok) {
                    r->results[0] = rslot;
                    reply(r, 0, sh == SHARE_EXCLUSIVE ? "output exclusive" : "output shared");
                } else {
                    fail(r, &status, 6, rslot >= 0 ? "reopen failed; output as before" : "reopen failed; no output");
                }
                break;
            }
            case CMD_FRA_START:
            case CMD_FRA_SWEEP_START: {
                // code 89's refinement is this start's alone, refused or not (plan Section 108.10): taken here, given
                // back to fra_start just before it is called, which takes it for a stepped run
                const RefineSettings refine_asked = fra.refine_next;
                fra.refine_next = {};
                const AutoLevelSettings auto_asked = fra.auto_next;  // code 22's, as code 89's (plan Section 143.7)
                fra.auto_next = {};
                const bool swept = r->code == CMD_FRA_SWEEP_START;
                if (swept && (!(r->args[6] >= 0 && r->args[6] <= 6) || std::floor(r->args[6]) != r->args[6])) {
                    fail(r, &status, 3, "Unknown excitation.");
                    break;
                }
                const auto excitation = swept ? static_cast<uint32_t>(r->args[6]) : 0u;
                const bool external = excitation == 6;
                // Command 70's iargs[1] bit 17: no output ticked, the external mode running free (framework_plan.md,
                // Sections 176.8 to 176.10; interfaces.md, Section 13.14), which plays nothing and needs no output; its
                // outputs mask must then be empty. args[6] is its delay from the reference to the response, seconds.
                const bool free_run = !swept && ((static_cast<uint64_t>(r->iargs[1]) >> 17) & 1u) != 0;
                if (free_run && (static_cast<uint64_t>(r->iargs[1]) >> 32) != 0) {
                    fail(r, &status, 3, "Outputs given for a run without outputs.");
                    break;
                }
                const bool no_output = external || free_run;
                if (!live_ready || (!no_output && rslot < 0)) {
                    fail(r, &status, 1, "FRA needs input and output");
                    break;
                }
                if (in.end.load() >= 0 || (!no_output && !output_running())) {
                    fail(r, &status, 1, in.end.load() >= 0 ? "input device disconnected"
                                                           : "output device disconnected");
                    break;
                }
                if (fra.worker.joinable()) {
                    fail(r, &status, 6, "an FRA sweep is running");
                    break;
                }
                // Tones and sources may play beside the excitation (interfaces.md, Section 8.5); the gateway warns when
                // they share its outputs. iargs[1]: the output channel, and in bits 32 to 63 a mask of outputs.
                // The sequence order goes to the run as given when it is a whole number, and the run checks it against
                // its range, the rings and the impulse result (prepare_sweep); a fraction, or a number beyond any order,
                // becomes 0, which the run refuses by name (fra_impulse_review.md, finding 5)
                const double order_arg = r->args[7];
                const auto order = std::isfinite(order_arg) && order_arg == std::floor(order_arg) && order_arg >= 0.0 &&
                                           order_arg <= 31.0
                                       ? static_cast<uint32_t>(order_arg)
                                       : 0u;
                // Command 73's iargs[0]: the periods averaged, and bit 16 set when the level is the rms (interfaces.md,
                // Section 13); command 70's: the point count.
                const int64_t count = swept ? (r->iargs[0] & 0xFFFF) : r->iargs[0];
                FraSettings cfg = {r->args[0], r->args[1], r->args[2], r->args[3], r->args[4],
                                         count, r->iargs[1], r->iargs[2], r->iargs[3], r->args[5] == 1.0,
                                         swept, r->args[3], r->args[4], excitation, order, r->args[5], 0u,
                                         swept && ((r->iargs[0] >> 16) & 1) != 0};
                {
                    const uint64_t packed = static_cast<uint64_t>(r->iargs[1]);
                    const uint32_t mask = static_cast<uint32_t>(packed >> 32);
                    cfg.output = static_cast<int64_t>(packed & 0xFFu);
                    if (mask != 0) {
                        cfg.output_mask = mask;
                        uint32_t lowest = 0;
                        while (!(mask >> lowest & 1u)) ++lowest;
                        cfg.output = lowest;  // the reference channel: the mask's lowest output
                    }
                }
                // Command 73's iargs[0], bits 17 to 26 and 27 to 36: the excitation's margins below and above the
                // analysis band in hundredths of an octave (fra_impulse_review.md, finding 1, option B); the run
                // refuses more than 4 octaves. Command 70 has none.
                if (swept) {
                    const auto packed = static_cast<uint64_t>(r->iargs[0]);
                    cfg.excite_below_oct = static_cast<double>((packed >> 17) & 0x3FFu) / 100.0;
                    cfg.excite_above_oct = static_cast<double>((packed >> 27) & 0x3FFu) / 100.0;
                }
                if (free_run) cfg.delay_s = r->args[6];
                // The External trigger averaged over hits (framework_plan.md, Sections 176.3 and 176.9): command 73's
                // iargs[0] bits 37 to 52, the hits to average (0 or 1: the single hit and its impulse, which a gateway
                // that does not know the field sends), and args[7], in place of the sweep's order, the exponential
                // window's time constant on the response in seconds (0: none; FraSettings::tau_w_s says what it does).
                if (external) {
                    cfg.hits = static_cast<uint32_t>((static_cast<uint64_t>(r->iargs[0]) >> 37) & 0xFFFFu);
                    cfg.tau_w_s = r->args[7];
                }
                const uint64_t search = rcfg.queue_frames + rs.buffer_frames + in.ws.buffer_frames +
                                        static_cast<uint64_t>(0.5 * fs_out);
                auto& capture = host.slots[in.slot];
                // iargs[1] bit 16: measure on the filtered input (interfaces.md, Section 20.4); the result says so.
                const bool use_filtered = ((static_cast<uint64_t>(r->iargs[1]) >> 16) & 1u) && capture.has_filter;
                StreamViews& fra_in = use_filtered ? capture.fviews : capture.views;
                fra.stop_generation = seen_stop;
                fra.results = host.results;  // the worker publishes the result so far into the run's slot (Section 13.2)
                fra.filtered_input = use_filtered;  // before the worker starts: its partial results carry the flag
                // the capture's sample format, for the clip test of a measured window (sample_at_full_scale: a 16-bit
                // input's positive rail reads 32767 / 32768)
                fra.input_format = in.ws.format;
                fra.keys = fra_keys();  // a stepped run without a reference input uses the alignment kept for these
                fra_tie();
                const char* why;
                if (free_run) why = fra_start_free(fra, cfg, fra_in);
                else if (external) why = fra_start_external(fra, cfg, fra_in);
                else {
                    fra.refine_next = refine_asked;
                    fra.auto_next = auto_asked;
                    auto& output = host.slots[rslot];
                    why = fra_start(fra, cfg, staging, *queue, fra_in, output.views,
                                    output.output.counters, limit, search, &gfbank);
                }
                if (why) {
                    // The reply names the cause in 63 characters; the console has what was asked and the streams.
                    if (free_run)
                        DETAIL("requested: external mode running free, %g to %g Hz, minimum dwell %g s, delay %g s",
                               cfg.low_hz, cfg.high_hz, cfg.dwell_s, cfg.delay_s);
                    else if (external)
                        DETAIL("requested: external trigger, %g to %g Hz, timeout %g s, tail %g s, trigger level %g "
                               "FS, %u hits, window time constant %g s", cfg.low_hz, cfg.high_hz, cfg.sweep_s,
                               cfg.tail_s, cfg.trigger_level, cfg.hits, cfg.tau_w_s);
                    else if (swept)
                        DETAIL("requested: excitation %u, %g to %g Hz, %g dBFS %s, sweep %g s, tail %g s, order %u, "
                               "%lld periods averaged, margins %g and %g octaves", excitation, cfg.low_hz,
                               cfg.high_hz, cfg.level_dbfs, cfg.level_rms ? "rms" : "peak", cfg.sweep_s,
                               cfg.tail_s, order, static_cast<long long>(cfg.points), cfg.excite_below_oct,
                               cfg.excite_above_oct);
                    else
                        DETAIL("requested: stepped sine, %g to %g Hz, %g dBFS, %lld points, settle %g s, dwell %g s%s",
                               cfg.low_hz, cfg.high_hz, cfg.level_dbfs, static_cast<long long>(cfg.points),
                               cfg.settle_s, cfg.dwell_s, cfg.normalize && cfg.reference < 0 ? ", normalized at 1 kHz" : "");
                    DETAIL("output %lld, outputs mask 0x%x, response input %lld, reference input %lld; level limit "
                           "%.2f dBFS", static_cast<long long>(cfg.output), cfg.output_mask,
                           static_cast<long long>(cfg.response), static_cast<long long>(cfg.reference),
                           20.0 * std::log10(limit));
                    DETAIL("input stream %u Hz, %u channels, ring %llu frames", fra_in.hdr->sample_rate,
                           fra_in.ring.channels, static_cast<unsigned long long>(fra_in.ring.capacity));
                    if (rslot >= 0) {
                        const StreamViews& ov = host.slots[rslot].views;
                        DETAIL("output stream %u Hz, %u channels, ring %llu frames", ov.hdr->sample_rate,
                               ov.ring.channels, static_cast<unsigned long long>(ov.ring.capacity));
                    }
                    fail(r, &status, 3, why);
                    break;
                }
                fra_owner = static_cast<int>(r->client);
                r->results[0] = static_cast<double>(fra.id);
                r->results[1] = fra.total;
                reply(r, 0, free_run ? kFraAveraging
                                     : external ? kFraWaitTrigger : swept ? kFraWaitExcitation : kFraAligning);
                break;
            }
            case CMD_FRA_ALIGN: {
                // The FRA's delay alignment (framework_plan.md, Section 89; interfaces.md, Section 13.5): iargs[0] 0
                // reads the alignment kept for the streams open now, 1 measures one, 2 forgets it.
                const int64_t action = r->iargs[0];
                if (action == 0) {
                    const FraAlignment* a = live_ready && in.slot >= 0 && rslot >= 0 ? fra_alignment_now(fra, fra_keys())
                                                                                        : nullptr;
                    const double none = std::numeric_limits<double>::quiet_NaN();
                    r->results[0] = a ? a->offset_frames : none;
                    r->results[1] = a ? a->quality : none;
                    r->results[2] = a ? std::chrono::duration<double>(std::chrono::steady_clock::now() - a->at).count()
                                      : none;
                    r->results[3] = a ? static_cast<double>(a->output) + 256.0 * a->response +
                                        65536.0 * (a->filtered ? 1 : 0) + 131072.0 * (a->by_run ? 1 : 0) +
                                        262144.0 * std::llround(1000.0 * a->seconds)
                                      : 0.0;
                    reply(r, 0, a ? "delay kept" : "no delay kept");
                    break;
                }
                if (action == 2) {
                    fra_alignment_forget(fra);
                    reply(r, 0, "delay forgotten");
                    break;
                }
                if (action != 1) {
                    fail(r, &status, 3, "unknown alignment action");
                    break;
                }
                if (!live_ready || rslot < 0) {
                    fail(r, &status, 1, "FRA needs input and output");
                    break;
                }
                if (in.end.load() >= 0 || !output_running()) {
                    fail(r, &status, 1, in.end.load() >= 0 ? "input device disconnected"
                                                           : "output device disconnected");
                    break;
                }
                if (fra.worker.joinable()) {
                    fail(r, &status, 6, "an FRA sweep is running");
                    break;
                }
                FraSettings cfg = {};
                cfg.level_dbfs = r->args[0];
                cfg.response = r->iargs[2];
                cfg.reference = -1;
                {  // iargs[1] as code 70's: the output, a mask of outputs in bits 32 to 63, the filtered input in bit 16
                    const uint64_t packed = static_cast<uint64_t>(r->iargs[1]);
                    const uint32_t mask = static_cast<uint32_t>(packed >> 32);
                    cfg.output = static_cast<int64_t>(packed & 0xFFu);
                    if (mask != 0) {
                        cfg.output_mask = mask;
                        uint32_t lowest = 0;
                        while (!(mask >> lowest & 1u)) ++lowest;
                        cfg.output = lowest;
                    }
                }
                const uint64_t search = rcfg.queue_frames + rs.buffer_frames + in.ws.buffer_frames +
                                        static_cast<uint64_t>(0.5 * fs_out);
                auto& capture = host.slots[in.slot];
                const bool use_filtered = ((static_cast<uint64_t>(r->iargs[1]) >> 16) & 1u) && capture.has_filter;
                StreamViews& fra_in = use_filtered ? capture.fviews : capture.views;
                fra.stop_generation = seen_stop;
                fra.results = host.results;
                fra.filtered_input = use_filtered;
                fra.input_format = in.ws.format;  // as above
                fra.keys = fra_keys();
                fra_tie();
                auto& output = host.slots[rslot];
                const char* why = fra_align_start(fra, cfg, r->args[1], staging, *queue, fra_in, output.views,
                                                  output.output.counters, limit, search, &gfbank);
                if (why) {
                    DETAIL("requested: delay alignment, %g s at %g dBFS; output %lld, outputs mask 0x%x, response "
                           "input %lld; level limit %.2f dBFS", r->args[1], cfg.level_dbfs,
                           static_cast<long long>(cfg.output), cfg.output_mask, static_cast<long long>(cfg.response),
                           20.0 * std::log10(limit));
                    DETAIL("input stream %u Hz, %u channels, ring %llu frames", fra_in.hdr->sample_rate,
                           fra_in.ring.channels, static_cast<unsigned long long>(fra_in.ring.capacity));
                    fail(r, &status, 3, why);
                    break;
                }
                fra_owner = static_cast<int>(r->client);
                r->results[0] = static_cast<double>(fra.id);
                r->results[1] = fra.total;
                reply(r, 0, kFraAligning);
                break;
            }
            case CMD_FRA_CANCEL:
                fra_cancel(fra, queue);
                reply(r, 0, "Cancellation requested.");
                break;
            case CMD_RESUME:
                urgent->stop_resumed.store(seen_stop, std::memory_order_release);
                reply(r, 0, "Output ready.");
                break;
            case CMD_FRA_STATUS: {
                // Publish the data before reporting completion, even if the worker finished during the command loop.
                FraRunState phase = fra.state.load(std::memory_order_acquire);
                if (phase != FRA_ALIGNING && phase != FRA_MEASURING && phase != FRA_ANALYZING)
                    fra_poll(fra, queue, host.results);
                // iargs[0]: 1 + the first column of the stepped table the caller lacks, 0 for none (plan Section 57)
                fra_want(fra, r->iargs[0] > 0 ? r->iargs[0] - 1 : -1, host.results);
                r->results[0] = static_cast<double>(fra.id);
                r->results[1] = phase;
                r->results[2] = fra.done.load(std::memory_order_relaxed);
                r->results[3] = fra.total;
                const bool external = fra.impulse_info.excitation == 6;
                const bool swept = external || fra.impulse_info.sweep_s > 0;
                // the external mode running free measures from its start, and its done counts the segments averaged;
                // averaged hits read as the External trigger's, waiting for each hit and recording it, done counting
                // the hits averaged
                const char* message = phase == FRA_ALIGNING
                    ? (external ? kFraWaitTrigger : swept ? kFraWaitExcitation : kFraAligning)
                    : phase == FRA_MEASURING
                    ? (fra.xmode && !external ? kFraAveraging
                                              : swept ? kFraRecording : fra.passes > 0 ? kFraRefining : kFraStepping)
                    : phase == FRA_ANALYZING ? kFraAnalyzing : fra.message;
                reply(r, 0, message);
                break;
            }
            case CMD_HARMONICS_MEASURE: {  // the harmonics of a range of input frames (interfaces.md, Section 26.2)
                if (!live_ready || in.slot < 0 || host.results == nullptr) {
                    fail(r, &status, 1, "no input stream");
                    break;
                }
                StreamSlot& sl = host.slots[in.slot];
                HarmonicsSources hs = {&sl.views, sl.has_filter ? &sl.fviews : nullptr, filter_any(),
                                       host.results, queue, rslot >= 0 ? fs_out : 0.0, delta};
                // the FRA's delay kept for these streams, for a request that asks for it (bit 21; plan Section 89.7)
                if (rslot >= 0)
                    if (const FraAlignment* a = fra_alignment_now(fra, fra_keys())) hs.kept_delta = a->offset_frames;
                const char* why = "";
                const int32_t code = harmonics_command(&hs, r, &harmonics_requests, &why);
                if (code != 0) {
                    DETAIL("requested: f %g Hz, K %g, first index %lld, %lld frames, mask/window/input %lld, tone %lld; "
                           "the input stream has %u channels at %g Hz, Delta %g", r->args[0], r->args[1],
                           static_cast<long long>(r->iargs[0]), static_cast<long long>(r->iargs[1]),
                           static_cast<long long>(r->iargs[2]), static_cast<long long>(r->iargs[3]),
                           sl.views.ring.channels, fs_in, delta);
                    fail(r, &status, code, why);
                    break;
                }
                reply(r, 0, "harmonics published");
                break;
            }
            case CMD_SHUTDOWN:
                reply(r, 0, "shutting down");
                shutdown = true;
                break;
            default:
                reply(r, 5, "unknown command");
                status = CS_UNKNOWN;
                break;
            }
            // A sweep asks for the harmonics of every step: like the polls, an accepted request is not logged.
            const bool quiet = (r->code == CMD_PING || r->code == CMD_SOURCE_STATUS || r->code == CMD_FRA_STATUS ||
                                r->code == CMD_HARMONICS_MEASURE || (r->code == CMD_FRA_ALIGN && r->iargs[0] == 0)) &&
                               status == CS_DONE;
            if (!quiet) {
                log_status("cmd %s (target %u): %s%s%s", command_code_name(r->code), r->target,
                           status == CS_DONE ? "ok" : "error",
                           r->reply[0] ? " - " : "", r->reply);
                if (detail[0]) {
                    log_status("  %s", detail);
                } else if (status != CS_DONE) {  // a refusal without its own detail: the command's raw arguments
                    log_status("  requested: args %g %g %g %g %g %g %g %g; iargs %lld %lld %lld %lld", r->args[0],
                               r->args[1], r->args[2], r->args[3], r->args[4], r->args[5], r->args[6], r->args[7],
                               static_cast<long long>(r->iargs[0]), static_cast<long long>(r->iargs[1]),
                               static_cast<long long>(r->iargs[2]), static_cast<long long>(r->iargs[3]));
                }
            }
#undef DETAIL
            command_finish(&cmd, r, number, status);
        }
        {
            const FraRunState cur_fra = fra.state.load(std::memory_order_acquire);
            if (cur_fra != last_fra_state) {
                last_fra_state = cur_fra;
                log_status("FRA state -> %s%s%s", fra_state_name(cur_fra),
                           fra.message && fra.message[0] ? ": " : "", fra.message ? fra.message : "");
            }
        }
        if (live_ready) {
            // The generator trigger follows its tone: when the render thread has put the tone on a new grid (a new
            // frequency or phase, or the tone started or stopped), the new grid is written into the running trigger,
            // whose settings, Stop and Single stay; a change of level alone leaves the grid, and the trigger, as they
            // are. A reference that was being written is read again at the next pass (race_audit.md, RACE-2).
            auto follow_tone = [&](ScopeKeep& k, bool rec) {
                uint64_t i0 = 0, p0 = 0, st = 0;
                bool busy = false;
                if (queue == nullptr || !gen_commands_tone_reference(queue, k.tone, &i0, &p0, &st, &busy)) st = 0;
                if (busy || same_grid(k, i0, p0, st)) return;
                switch_generator_reference(&k.s.scope.trigger, &k, i0, p0, st, delta);  // from i0 + Delta (RACE-8)
                if (rec) live_rec_trigger_reconfigure(&live, &k.s.scope.trigger);  // the recording trigger's too
                else live_scope_follow_generator(&live, &k.s.scope.trigger);
            };
            if (scope.set && scope.s.scope.trigger.type == TRIG_GENERATOR) follow_tone(scope, false);
            if (rectrig.k.set && rectrig.k.s.scope.trigger.type == TRIG_GENERATOR) follow_tone(rectrig.k, true);
            if (live.lockin_on) {
                for (uint32_t j = 0; j < kMaxDemods; ++j) {
                    LockinKeep* kp = &lockin_keep[j];
                    if (!kp->set || kp->c.ref != REF_GENERATOR) continue;
                    uint64_t g0 = 0, p0 = 0, st = 0;
                    if (queue == nullptr || !gen_commands_tone_reference(queue, kp->tone, &g0, &p0, &st)) st = 0;
                    if (st != kp->c.gen_step || (st != 0 && (g0 != kp->c.gen_index0 || p0 != kp->c.gen_phase0))) {
                        kp->c.gen_index0 = g0;
                        kp->c.gen_phase0 = p0;
                        kp->c.gen_step = st;
                        lockin_set_demod(live_lockin(&live), j, &kp->c, nullptr, nullptr);
                    }
                }
            }
            meters_harmonics_follow();  // before the poll, so that the meters know of a change before its frames
            if (live.corr != nullptr) {
                // the correlation's output signals: the output stream while it runs at the input's rate, and the offset
                // chosen (framework_plan.md, Section 145.12): none (0), command 35's Delta, or the FRA's delay kept
                live.out = output_running() && std::fabs(fs_out - fs_in) < 0.5 ? &host.slots[rslot].views : nullptr;
                bool known = true;
                double off = 0.0;
                if (live.corr->set.offset == CORR_OFFSET_DELTA) {
                    off = delta;
                } else if (live.corr->set.offset == CORR_OFFSET_FRA) {
                    const FraAlignment* a = in.slot >= 0 && rslot >= 0 ? fra_alignment_now(fra, fra_keys()) : nullptr;
                    known = a != nullptr;
                    off = a != nullptr ? a->offset_frames : 0.0;
                }
                live_corr_offset(&live, known, off);
            }
            live_poll(&live);
            if (in.slot >= 0 && host.slots[in.slot].has_filter) {  // the filter's start and settled breaks
                const InputFilter& flt = host.slots[in.slot].filter;
                const uint64_t st = flt.settled_index.load(std::memory_order_acquire);
                const uint32_t g = flt.applied_generation.load(std::memory_order_acquire);
                if (st != fsettled_seen || g != fgen_seen) {
                    fsettled_seen = st;
                    fgen_seen = g;
                    publish_filter();
                }
            }
        }
        if (queue != nullptr) gen_commands_reclaim(queue);
        play_collect();
        if (t - t_state >= 100) {
            t_state = t;
            host_publish_state(&host);
        }
        if (t - t_clients >= 1000) {  // free the slots of clients that stopped, and ramp out their tones and sources
            t_clients = t;
            for (uint32_t i = 0; i < kClientSlots; ++i) {
                ClientSlot* c = &cmd.clients[i];
                if (c->in_use.load(std::memory_order_acquire) == 0) {
                    if (fra_owner == static_cast<int>(i)) fra_cancel(fra, queue);
                    beat_seen_ms[i] = 0;
                    continue;
                }
                uint64_t beat = c->heartbeat.load(std::memory_order_acquire);
                if (beat_seen_ms[i] == 0) {
                    log_status("client %u (%s, pid %u) connected", i, c->name, c->pid);
                }
                if (beat != last_beat[i] || beat_seen_ms[i] == 0) {
                    last_beat[i] = beat;
                    beat_seen_ms[i] = t;
                }
                if (t - beat_seen_ms[i] > 3000 || !process_alive(c->pid)) {
                    if (fra_owner == static_cast<int>(i)) fra_cancel(fra, queue);
                    log_status("client %u (%s) stopped; its slot is freed", i, c->name);
                    for (uint32_t k = 0; k < kMaxTones; ++k)
                        if (tone_owner[k] == static_cast<int>(i)) {
                            GenCommand off = {};
                            off.kind = GC_TONE_OFF;
                            off.tone = k;
                            gen_commands_post(queue, &off);
                            tone_owner[k] = -1;
                        }
                    for (uint32_t k = 0; k < kMaxSourceSlots; ++k)
                        if (source_owner[k] == static_cast<int>(i)) {
                            GenCommand off = {};
                            off.kind = GC_SOURCE_OFF;
                            off.tone = k;
                            gen_commands_post(queue, &off);
                            gf_bank_stopped(&gfbank, kGfSourceSlot0 + k);
                            source_owner[k] = -1;
                        }
                    if (sysfx_held && sysfx_owner == static_cast<int>(i)) {  // the client that asked has gone
                        if (asio_mode()) {
                            // On a driver the input passes no Windows enhancement, and reopening it would close the
                            // driver's input under its running callback (framework_plan.md, Section 160.6). The hold
                            // ends here; the journal keeps the endpoint's note, which the engine puts back when it
                            // stops (sysfx_restore_all), as it does every note left there.
                            sysfx_held = false;
                            sysfx_owner = -1;
                            std::printf("the client that switched the enhancements off stopped; on the ASIO driver "
                                        "nothing is reopened, and the endpoint's setting is put back when the engine "
                                        "stops\n");
                        } else if (sysfx_restore(in.ws.id, journal, err, sizeof(err)) == 0) {
                            sysfx_held = false;
                            sysfx_owner = -1;
                            reopen_input(nullptr, in.share, in.processing, false, err, sizeof(err));
                            std::printf("the client that switched the enhancements off stopped; put back\n");
                        }
                    }
                    c->in_use.store(0, std::memory_order_release);
                    beat_seen_ms[i] = 0;
                }
            }
            if (live_ready) {
                // The input frames the live analysis lost, its readers having fallen more than the ring behind, and
                // the lag before that, beyond a second (the user's choice), at most once a second each: its results
                // start again after a loss, and while it lags the pages show results that old (Section 134.4)
                constexpr double kLiveLagSaid = 1.0;  // s
                const uint64_t missed = live_missed_frames(&live);
                if (missed < live_missed_said) live_missed_said = missed;  // the counters were reset
                if (missed > live_missed_said) {
                    log_status("live analysis: %llu input frames overwritten before it read them (%llu in all); its "
                               "results start again after them",
                               static_cast<unsigned long long>(missed - live_missed_said),
                               static_cast<unsigned long long>(missed));
                    live_missed_said = missed;
                }
                const double lag_s = static_cast<double>(live_take_lag(&live)) / live.fs;
                if (lag_s > kLiveLagSaid)
                    log_status("live analysis: %.1f s behind the input; its results are that old", lag_s);
            }
            if (live_ready && live.zoom != nullptr) {
                // the zoom's worker fell behind (records overwritten before it read them), or a feed of the zoom held
                // this, the processing thread: the console says so, since the stall may be the bigger problem
                const uint64_t lost = zoom_take_lost(live.zoom);
                if (lost)
                    log_status("zoom spectrum: %llu record(s) overwritten before its worker thread read them",
                               static_cast<unsigned long long>(lost));
                uint64_t slow = 0;
                const uint64_t worst = zoom_take_stall(live.zoom, &slow);
                if (slow)
                    log_status("zoom spectrum: %llu feed(s) held the processing thread longer than %.0f ms (longest "
                               "%.1f ms)", static_cast<unsigned long long>(slow), kZoomStallNs / 1e6, worst / 1e6);
            }
            if (in.slot >= 0) {
                const StreamStatus* st = host_status(&host, in.slot);
                if (st->gap_events != last_gaps || st->repeated_packets != last_repeats ||
                    st->time_mismatches != last_time_mm) {
                    log_status("input warnings: gaps=%llu repeated=%llu time_mismatches=%llu",
                               static_cast<unsigned long long>(st->gap_events),
                               static_cast<unsigned long long>(st->repeated_packets),
                               static_cast<unsigned long long>(st->time_mismatches));
                    last_gaps = st->gap_events;
                    last_repeats = st->repeated_packets;
                    last_time_mm = st->time_mismatches;
                }
            }
            if (rslot >= 0) {
                const uint64_t cl = host.slots[rslot].output.counters.clipped_samples.load(std::memory_order_relaxed);
                if (cl != last_clipped) {
                    log_status("output level limit clipped %llu samples (+%llu)",
                               static_cast<unsigned long long>(cl),
                               static_cast<unsigned long long>(cl - last_clipped));
                    last_clipped = cl;
                }
                // the generator's blocks that took longer to render than they last, at most once a second: the
                // underrun that follows comes from the generator, not from the device (plan Section 133.4)
                OutputCounters& oc = host.slots[rslot].output.counters;
                const uint64_t sr = oc.slow_renders.load(std::memory_order_relaxed);
                if (sr != last_slow_renders && t - t_slow_said >= 1000) {
                    const uint32_t worst = oc.slow_worst_ppm.exchange(0, std::memory_order_relaxed);
                    log_status("generator: %llu block(s) took longer to render than they last (the longest %.0f %% of "
                               "its block, %u harmonics a frame)",
                               static_cast<unsigned long long>(sr - last_slow_renders), worst / 1e4,
                               oc.slow_harmonics.load(std::memory_order_relaxed));
                    last_slow_renders = sr;
                    t_slow_said = t;
                }
            }
        }
        if (t - t_effects >= 1000 && in.slot >= 0 && in.ws.share == SHARE_SHARED) {
            t_effects = t;  // another program or the user can switch an effect while the engine runs
            if (audio_effects_refresh(&in.ws)) {
                set_processing(host_status(&host, in.slot), in.ws, in.processing, sysfx_held);
                event_write(&host.control.events, static_cast<uint32_t>(in.slot), EV_EFFECTS_CHANGED,
                            ring_write_count(&host.slots[in.slot].views.ring), 0, 0, in.ws.effects_on,
                            in.ws.effects_fixed, nullptr);
            }
        }
        if (t - t_volume >= 1000) {
            t_volume = t;  // the user or another program can move Windows' volume while the engine runs
            // The input's controls: their values each second, which ALSA keeps in the engine's memory from the card's
            // events (Windows: the endpoint's level); the codec's description and PipeWire's pw-dump only after an
            // event of the card's controls, or for PipeWire now and then, as the platform's layer decides, which also
            // keeps the rule that a missing, hung or failing tool runs again only at an open or on code 67
            // (input_controls_refresh.h; interfaces.md, Section 28.3).
            controls_update(false, false);
            if (in.slot >= 0)
                poll_volume(host_status(&host, in.slot), &in.ws, &vol_in, &host.control.events,
                            static_cast<uint32_t>(in.slot), ring_write_count(&host.slots[in.slot].views.ring));
            else
                vol_in.valid = false;
            if (rslot >= 0)
                poll_volume(host_status(&host, rslot), &rs, &vol_out, &host.control.events,
                            static_cast<uint32_t>(rslot), ring_write_count(&host.slots[rslot].views.ring));
            else
                vol_out.valid = false;
#if defined(__ANDROID__)
            // Android's devices as the app reports them (framework_plan.md, Section 159.34): when a report has changed
            // them, the engine lists its devices again, as code 63 does and on this same thread, so that the pages'
            // dropdowns follow a plug or an unplug within a second.
            const uint64_t device_changes = android_reports_devices_changes();
            if (dev_map.base != nullptr && device_changes != devices_seen) {
                devices_seen = device_changes;
                char derr[256];
                const int n = devices_refresh(derr, sizeof(derr));
                if (n < 0) std::printf("device list: %s\n", derr);
                else std::printf("devices: listed again after the app's report, %d in both directions\n", n);
                std::fflush(stdout);
            }
#endif
        }
        // The duplex mode's phase (framework_plan.md, Section 110.12): the first second's once the input has joined the
        // output's thread, then once a minute.
        if (in.attached) {
            const uint64_t s0 = seq_read_begin(&g_duplex.phase_seq);
            const DuplexPhase ph = g_duplex.phase;
            if (seq_read_valid(&g_duplex.phase_seq, s0) && ph.count > 0 && ph.windows != duplex_said &&
                (duplex_said == 0 || ph.windows >= duplex_said + 60)) {
                std::printf("duplex: from an input period's event to the next output period's: mean %.3f ms, min %.3f "
                            "ms, max %.3f ms (%u output periods in the last second)\n",
                            ph.mean_ms, ph.min_ms, ph.max_ms, ph.count);
                duplex_said = ph.windows;
            }
        } else {
            duplex_said = 0;
        }
#ifdef SCM_ASIO
        if (asio_mode()) {
            // The driver's requests (asio_stream.h), served on the control thread: a reset opens and starts the driver
            // again with the same slots, which begin new sessions; changed latencies are read again. A driver that
            // cannot be opened again ends both streams as lost, which the code below reports.
            const uint32_t resets = asio_stream.reset_requests.load(std::memory_order_acquire);
            if (resets != asio_resets_served) {
                asio_resets_served = resets;
                fra_cancel(fra, queue);  // the rings' shift may change with the driver's restart: no run spans it
                if (fra.worker.joinable()) fra.worker.join();
                bool again = false;
                asio_ctl.run([&] { again = asio_stream_reopen(&asio_stream, asio_ctl.window(), err, sizeof(err)); });
                if (again) {
                    log_status("ASIO: the driver asked for a reset: opened and started again; the input and the output "
                               "begin new sessions");
                } else {
                    log_status("ASIO: the driver asked for a reset and could not be opened again: %s", err);
                    if (in.slot >= 0 && in.end.load() < 0) in.end.store(LOOP_DEVICE_LOST);
                    if (rslot >= 0 && rend.load() < 0) rend.store(LOOP_DEVICE_LOST);
                }
            }
            const uint32_t latencies = asio_stream.latency_requests.load(std::memory_order_acquire);
            if (latencies != asio_latencies_served) {
                asio_latencies_served = latencies;
                bool read = false;
                asio_ctl.run([&] { read = asio_stream_update_latencies(&asio_stream, err, sizeof(err)); });
                if (read)
                    log_status("ASIO: the driver's latencies changed: input %d, output %d frames", asio_stream.in_latency,
                               asio_stream.out_latency);
                else
                    log_status("ASIO: the driver's latencies changed and could not be read: %s", err);
            }
            // What the callbacks met, in the console as it happens: jumps of the position (frames the driver skipped),
            // positions back, callbacks whose work took longer than a half (a stall of the stream's thread), the
            // driver's resyncs and overloads.
            const AsioCore& ac = asio_stream.core;
            const AsioStreamCounts& ak = asio_stream.counts;
            const uint64_t seen[6] = {ac.jumps.load(), ac.jumped_frames.load(), ac.backs.load(), ak.late.load(),
                                      ak.resyncs.load(), ak.overloads.load()};
            if (std::memcmp(seen, asio_said, sizeof(seen)) != 0) {
                log_status("ASIO since the start: %llu jumps of the position (%llu frames skipped), %llu positions back, "
                           "%llu callbacks longer than a half of %.3f ms (the longest %.3f ms), %llu resyncs, %llu "
                           "overloads",
                           static_cast<unsigned long long>(seen[0]), static_cast<unsigned long long>(seen[1]),
                           static_cast<unsigned long long>(seen[2]), static_cast<unsigned long long>(seen[3]),
                           1000.0 * asio_stream.size / asio_stream.rate, ak.work_max_100ns.load() * 1e-4,
                           static_cast<unsigned long long>(seen[4]), static_cast<unsigned long long>(seen[5]));
                std::memcpy(asio_said, seen, sizeof(seen));
            }
        }
#endif
        events_to_console(t);  // the drops and the runs of zeros, each when it happened
        if (loss_test >= 0 && t >= loss_test_ms) {  // SCM_TEST_DEVICE_LOSS: as the platform's loop does on a lost device
            if (loss_test == 0 && in.slot >= 0 && in.end.load() < 0) {
                in.stop.store(1);
                input_detach(&in, &host);  // in duplex mode the output's thread serves it: it stops serving it
                if (in.thread.joinable()) in.thread.join();
                event_write(&host.control.events, static_cast<uint32_t>(in.slot), EV_DEVICE_LOST,
                            ring_write_count(&host.slots[in.slot].views.ring), 0, 0, 0, 0, nullptr);
                in.end.store(LOOP_DEVICE_LOST);
            } else if (loss_test == 1 && rslot >= 0 && rend.load() < 0) {
                rstop.store(1);
                if (render.joinable()) render.join();
                event_write(&host.control.events, static_cast<uint32_t>(rslot), EV_DEVICE_LOST, 0, 0, 0, 0, 0, nullptr);
                rend.store(LOOP_DEVICE_LOST);
            }
            loss_test = -1;
        }
        // A stream whose device was lost, or that failed, while the engine runs (plan Section 61): its slot stays open
        // in that state with its mappings, the results and the live processing as they were, so that every result can
        // still be read and exported; the engine keeps running, and codes 60 and 64 reopen the stream.
        if (in.slot < 0 || in.end.load() < 0) in_lost_said = false;
        if (rslot < 0 || rend.load() < 0) out_lost_said = false;
        if (in.slot >= 0 && in.end.load() >= 0 && !in_lost_said) {
            const bool lost = in.end.load() == LOOP_DEVICE_LOST;
            if (in.thread.joinable()) in.thread.join();
            host_status(&host, in.slot)->stream_state = lost ? ST_DEVICE_LOST : ST_ERROR;
            fra_cancel(fra, queue);  // a measurement without its input
            if (fra.worker.joinable()) fra.worker.join();
            std::printf("the input %s (%s, code 0x%lx): the engine keeps running with the results it has; reconnect "
                        "the device and reopen the input, or choose another\n",
                        lost ? "device was disconnected" : "stream failed", in.ws.name, static_cast<unsigned long>(in.hr));
            host_publish_state(&host);
            in_lost_said = true;
        }
        if (rslot >= 0 && rend.load() >= 0 && !out_lost_said) {
            const bool lost = rend.load() == LOOP_DEVICE_LOST;
            if (render.joinable()) render.join();
            g_duplex_render = nullptr;
            if (in.attached) {  // the duplex loop stopped its input on the way out: the input goes on in its own thread
                in.attached = false;
                if (in.slot >= 0 && in.end.load() < 0) input_thread_start(&in, &host);
            }
            host_status(&host, rslot)->stream_state = lost ? ST_DEVICE_LOST : ST_ERROR;
            fra_cancel(fra, queue);  // a measurement without its output
            if (fra.worker.joinable()) fra.worker.join();
            for (int& k : tone_owner) k = -1;  // nothing plays until the output is reopened
            for (int& k : source_owner) k = -1;
            std::printf("the output %s (%s, code 0x%lx): the engine keeps running; reconnect the device and reopen the "
                        "output, or choose another\n",
                        lost ? "device was disconnected" : "stream failed", rs.name, static_cast<unsigned long>(rhr));
            host_publish_state(&host);
            out_lost_said = true;
        }
        // 2 ms between rounds while the processing runs, kept to the millisecond also on Windows, whose Sleep would
        // make it 15.6 ms and hold the scope's traces and the persistence's pictures to about 64 a second
        // (performance_review.md, Faster frame rates)
        plat_sleep_ms_precise(live_ready ? 2 : 5);
    }

    // ---- stop ------------------------------------------------------------------------------------------------------
    g_stop.store(1);
    fra_cancel(fra, queue);
    if (fra.worker.joinable()) fra.worker.join();
    if (live_ready) live_free(&live);
    live_ready = false;
#ifdef SCM_ASIO
    // On a driver: its callback renders with the pass-through and writes the input: it stops before either is taken
    // back (pass_detach does not wait for it, as it waits for a render thread)
    if (asio_mode()) asio_halt();
#endif
    // a render thread that still holds the pass-through's input ends first: render_close waits for it (RACE-9)
    const bool pass_free = pass_detach();
    if (pass_free) input_close(&in, &host);
    render_close();
    if (!pass_free) {
        pass_detach();  // the timeout put the input back. The renderer is now joined, so release its buffers.
        input_close(&in, &host);
    }
#ifdef SCM_ASIO
    if (asio_mode()) {  // the slots are closed: the driver's buffers are disposed of and the driver unloaded
        asio_ctl.run([&] { asio_stream_close(&asio_stream); });
        g_asio = nullptr;
    }
    g_asio_ctl = nullptr;
    asio_ctl.stop();  // the control thread ends (it does nothing if it never started)
#endif
    for (PlaybackView* v : play_views) {  // no render thread reads them any more
        shm_close(&v->map);
        delete v;
    }
    play_views.clear();
    gf_bank_free(&gfbank);
    if (journal[0] && sysfx_restore_all(journal, err, sizeof(err)) < 0)  // the engine stops: put every change back
        std::printf("could not put the enhancements back now (%s); the next start will\n", err);
    host_publish_state(&host);
    engine_dir_withdraw(&dir_map, host.pid);  // a stopped engine leaves no directory behind (interfaces.md, Section 3)
    shm_close(&cmd_map);
    if (dev_map.base != nullptr) shm_close(&dev_map);
    input_controls_close();
    if (ic_map.base != nullptr) shm_close(&ic_map);
    host_close(&host);
    plat_done();
    std::printf("stopped\n");
    return 0;
}
