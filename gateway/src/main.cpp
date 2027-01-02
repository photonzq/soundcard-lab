// The compiled gateway's program: its arguments, the server and the main loop (gateway.py, main).
#include <cstdio>
#include <climits>
#include <cmath>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include "gw.h"
#include "crash_report.h"
#include "fft.h"
#include "files.h"
#include "instance.h"
#include "modules.h"
#include "preset.h"  // preset_pick_enable (framework_plan.md, Section 185.17)
#include "record_files.h"  // recorder_set_default_dir, --data-dir (framework_plan.md, Section 185.18)
#include "listen_address.h"
#include "announce.h"
#include "net_addresses.h"
#include "picture_deflate.h"

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
static BOOL WINAPI on_console(DWORD event) {
    gw_lock();
    G->quit = true;
    gw_unlock();
    // Closing the console window, logging off or shutting down ends the process as soon as this handler returns, before
    // the gateway has stopped. The handler waits instead: main's return ends the process, and this thread with it, once
    // the gateway has stopped as on Ctrl+C (Windows ends it anyway after its time-out of about 5 s).
    if (event == CTRL_CLOSE_EVENT || event == CTRL_LOGOFF_EVENT || event == CTRL_SHUTDOWN_EVENT) Sleep(INFINITE);
    return TRUE;
}
#else
#include <csignal>
#include <pthread.h>
#include <signal.h>
#include <thread>
#include <unistd.h>
// SIGINT and SIGTERM are blocked in every thread and taken by a thread of their own, which may lock the gateway's
// state as a signal handler may not. SIGPIPE, from a page that went away while the server wrote to it, is ignored.
static void stop_on_signals() {
    std::signal(SIGPIPE, SIG_IGN);
    sigset_t set;
    sigemptyset(&set);
    sigaddset(&set, SIGINT);
    sigaddset(&set, SIGTERM);
    pthread_sigmask(SIG_BLOCK, &set, nullptr);
    std::thread([set] {
        int sig = 0;
        sigwait(&set, &sig);
        gw_lock();
        G->quit = true;
        gw_unlock();
    }).detach();
}
#endif

// The source tree's frontend/web, compiled in by a developer's build (gateway/CMakeLists.txt, GATEWAY_SOURCE_WEB); a
// packaged build leaves it empty, so that no path of the computer it was built on is in the program.
#ifndef GATEWAY_DEFAULT_WEB
#define GATEWAY_DEFAULT_WEB ""
#endif

// The folder of this program's executable, in UTF-8; empty if it cannot be found.
static std::string exe_folder() {
#ifdef _WIN32
    wchar_t w[32768];
    const DWORD n = GetModuleFileNameW(nullptr, w, 32768);
    if (n == 0 || n >= 32768) return "";
    const int bytes = WideCharToMultiByte(CP_UTF8, 0, w, static_cast<int>(n), nullptr, 0, nullptr, nullptr);
    std::string s(static_cast<size_t>(bytes), '\0');
    WideCharToMultiByte(CP_UTF8, 0, w, static_cast<int>(n), &s[0], bytes, nullptr, nullptr);
    const size_t cut = s.find_last_of("\\/");
#else
    char buf[4096];
    const ssize_t n = readlink("/proc/self/exe", buf, sizeof(buf) - 1);
    if (n <= 0) return "";
    std::string s(buf, static_cast<size_t>(n));
    const size_t cut = s.find_last_of('/');
#endif
    return cut == std::string::npos ? std::string() : s.substr(0, cut);
}

// Whether dir (UTF-8) holds the pages: its index.html exists.
static bool is_web_folder(const std::string& dir) {
    if (dir.empty()) return false;
    const std::string file = dir + "/index.html";
#ifdef _WIN32
    // the wide name, so that a package unpacked under a folder that is not ASCII (a user's name) is found
    const int n = MultiByteToWideChar(CP_UTF8, 0, file.c_str(), -1, nullptr, 0);
    if (n <= 0) return false;
    std::wstring w(static_cast<size_t>(n), L'\0');
    MultiByteToWideChar(CP_UTF8, 0, file.c_str(), -1, &w[0], n);
    const DWORD a = GetFileAttributesW(w.c_str());
    return a != INVALID_FILE_ATTRIBUTES && (a & FILE_ATTRIBUTE_DIRECTORY) == 0;
#else
    return access(file.c_str(), R_OK) == 0;
#endif
}

// The pages when --web is not given: web/ beside the program, then web/ one folder up (a package: bin/gateway beside
// web/), then the source tree's frontend/web of a developer's build; "web" in the working folder if none has them.
static std::string default_web() {
    const std::string here = exe_folder();
    if (!here.empty()) {
        if (is_web_folder(here + "/web")) return here + "/web";
        if (is_web_folder(here + "/../web")) return here + "/../web";
    }
    if (is_web_folder(GATEWAY_DEFAULT_WEB)) return GATEWAY_DEFAULT_WEB;
    return "web";
}

#if defined(SCM_PROGRAM_LIBRARY)
// The app's Stop (framework_plan.md, Section 159.23): what the signal thread of stop_on_signals does on SIGINT or
// SIGTERM. In an app's process the threads that Android started do not block those signals, so a signal sent to the
// process would end it at once, without the gateway's own stop; the gateway's service calls this instead.
extern "C" void scm_gateway_stop() {
    gw_lock();
    G->quit = true;
    gw_unlock();
}
#if defined(__ANDROID__)
// The announcement through the app (announce_android.cpp; framework_plan.md, Section 159.37; interfaces.md, Section
// 27.8): the request standing, which the gateway's service registers with NsdManager, and the registration's outcome.
extern "C" int scm_gateway_announce_request(char* name, int capacity) {
    return announce_android_request(name, capacity);
}
extern "C" void scm_gateway_announce_outcome(int kind, const char* got, const char* reason) {
    announce_android_outcome(kind, got, reason);
}
#endif
#endif

// The help (--help or -h; an option the gateway does not take prints it too, with exit code 2): the options that apply
// on this system, in its terms (framework_plan.md, Section 179). The option of the FFT wisdom shows only where the FFT
// library measures its plans (FFTW), as the library says (fft_backend_measures).
static void print_help() {
    std::fputs(
        "Gateway between the engine's shared memory and the page (notes/framework/interfaces.md, Section 8).\n\n"
        "usage: gateway [--local-only | --host 0.0.0.0] [--ipv6] [--port 8765] [--port-tries 16] [--instance 1]\n"
        "               [--fps 30] [--persist-rate 10] [--series-age 2] [--tcp-unsent 131072] [--web DIR]\n",
        stdout);
    std::fputs(fft_backend_measures() ? "               [--fftw-wisdom FILE|off] [--no-mdns] [--mdns-name NAME]\n\n"
                                      : "               [--no-mdns] [--mdns-name NAME]\n\n",
               stdout);
    static const char* const network =
#if defined(__ANDROID__)
        "  --local-only         the page on this phone only (--host 127.0.0.1)\n"
#else
        "  --local-only         the page on this computer only (--host 127.0.0.1)\n"
#endif
        "  --host H             the address to listen on (default 0.0.0.0: every network interface); an IPv6\n"
        "                       address listens on IPv6, :: on every interface over IPv6 and IPv4\n"
        "  --ipv6               IPv6 as well as IPv4 (IPv4 alone without it): every interface, or with --local-only\n"
        "                       ::1 too\n"
        "  --port N             the first port tried (default 8765)\n"
        "  --port-tries T       the ports tried from --port while another program holds one, 1 to 100 (default 16;\n"
        "                       1: that port or none)\n"
        "  --instance K         serve the engine of instance K, 1 to 100 (default 1), whose directory from 2 on is\n"
#if defined(_WIN32)
        "                       Local\\scm-engine-K; its lock-in history and Meters log go into subfolders K of the\n"
        "                       data folder's; the launcher sets it and --port-tries (framework_plan.md, Section 148)\n"
#elif defined(__ANDROID__)
        "                       /scm-<uid>-engine-K; its lock-in history and Meters log go into subfolders K of the\n"
        "                       data folder's (framework_plan.md, Section 148)\n"
#else
        "                       /scm-<uid>-engine-K; its lock-in history and Meters log go into subfolders K of the\n"
        "                       data folder's; the launcher sets it and --port-tries (framework_plan.md, Section 148)\n"
#endif
        "  --fps F              the gateway's passes per second, each sending the pages what is new (default 30)\n"
        "  --persist-rate R     the persistence pictures per second asked of the engine, 0.5 to 100 (default 10); a\n"
        "                       page gets at most one per pass\n"
        "  --series-age S       the seconds a time series (the spectrogram's rows, the lock-in stream, the\n"
        "                       meters) may wait for a slow page before it is dropped, 0 (no limit) to 3600\n"
        "                       (default 2)\n"
        "  --tcp-unsent B       the bytes a page's socket may hold unsent, 0 (the system's own) to 16777216 (default\n"
        "                       131072)\n"
        "  --web DIR            the pages (default: web/ beside the program, or one folder up)\n"
        "  --data-dir DIR       the data folder, a full path, made if missing: the recordings, presets, calibrations,\n"
        "                       snapshots and logs, and the settings the gateway keeps (default: soundcard-recordings\n"
#if defined(_WIN32)
        "                       in %USERPROFILE%); the checks give each gateway a folder of its own\n";
#else
        "                       in the home folder); the checks give each gateway a folder of its own\n";
#endif
    std::fputs(network, stdout);
    if (fft_backend_measures()) {
        static const char* const wisdom =
            "  --fftw-wisdom FILE|off  the file of FFTW's measured plans, which the launcher fills and the gateway\n"
#if defined(_WIN32)
            "                       only reads (default: the engine's, fftw-wisdom.txt in\n"
            "                       %LOCALAPPDATA%\\soundcard-engine); off: every plan estimated\n";
#else
            "                       only reads (default: the engine's, ~/.cache/soundcard-engine/fftw-wisdom.txt, or\n"
            "                       under $XDG_CACHE_HOME when that is set); off: every plan estimated\n";
#endif
        std::fputs(wisdom, stdout);
    }
    static const char* const mdns =
#if defined(__ANDROID__)
        "  --no-mdns            no announcement; by default the app announces the gateway it runs by mDNS (Android's\n"
        "                       NsdManager) as \"soundcardlab on NAME\", NAME being the phone's name; a gateway run\n"
        "                       from adb's shell has no app to announce it, and says so\n"
        "  --mdns-name NAME     the name the app announces instead (at most 63 bytes, no dot or backslash)\n"
        "  --help, -h           this text\n"
        "The gateway asks no password: every device on the networks it listens on can open the page and control the\n"
        "instrument.\n";
#else
        "  --no-mdns            no announcement; by default the gateway announces itself on the network by mDNS as\n"
        "                       \"soundcardlab on HOST\" (_http._tcp), so that http://HOST.local:PORT/ opens the page\n"
        "  --mdns-name NAME     the name it announces instead (at most 63 bytes, no dot or backslash)\n"
        "  --help, -h           this text\n"
        "The gateway asks no password: every device on the networks it listens on can open the page and control the\n"
        "instrument.\n";
#endif
    std::fputs(mdns, stdout);
}

// The program. Android's app loads the gateway as a shared library, which has no main, and its gateway service calls the
// program as scm_gateway_main on a thread of the gateway's own process (framework_plan.md, Section 159.10); everywhere
// else, the program from adb's shell on Android included, it is main as before.
#if defined(SCM_PROGRAM_LIBRARY)
extern "C" int scm_gateway_main(int argc, char** argv) {
#else
int main(int argc, char** argv) {
#endif
    crash_report_install();  // a crash's exception and stack on the error output, best effort (crash_report.h)
    // Every network interface by default, so that other computers and phones open the page; --local-only (or --host
    // 127.0.0.1) keeps it to this computer (interfaces.md, Section 8.9).
    std::string host = "0.0.0.0", web, fftw_wisdom;
    // --data-dir: the data folder in place of soundcard-recordings in the home folder, so that a gateway the checks
    // start neither reads nor writes the user's files (framework_plan.md, Section 185.18)
    std::string data_dir;
    // mDNS on by default (framework_plan.md, Section 112): --no-mdns switches it off, --mdns-name sets the instance name
    bool no_mdns = false;
    std::string mdns_name;
    bool ipv6 = false;  // --ipv6: IPv6 as well, opt-in (listen_address.h; interfaces.md, Section 8.9)
    int port = 8765;
    // --port-tries: the ports tried from --port, the next one when a port is taken; --instance: the instance served
    // (framework_plan.md, Section 148)
    long port_tries = 16, instance = 1;
    double fps = 30.0, persist_rate = 10.0, series_age = kSeriesMaxAge, tcp_unsent = kTcpUnsent;
    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--host" && i + 1 < argc) host = argv[++i];
        else if (a == "--local-only") host = "127.0.0.1";
        else if (a == "--ipv6") ipv6 = true;
        else if (a == "--no-mdns") no_mdns = true;
        else if (a == "--mdns-name" && i + 1 < argc) {
            mdns_name = argv[++i];
            const std::string problem = announce_name_problem(mdns_name);
            if (!problem.empty()) {
                std::printf("--mdns-name %s: %s\n", mdns_name.c_str(), problem.c_str());
                return 2;
            }
        }
        else if (a == "--port" && i + 1 < argc) {
            // std::strtol, not std::atoi, which is undefined on overflow; a port the server cannot take is refused by it
            const long v = std::strtol(argv[++i], nullptr, 10);
            if (v < INT_MIN || v > INT_MAX) {
                std::printf("--port %s: not a port\n", argv[i]);
                return 2;
            }
            port = static_cast<int>(v);
        }
        else if ((a == "--port-tries" || a == "--instance") && i + 1 < argc) {
            char* end = nullptr;
            const long v = std::strtol(argv[++i], &end, 10);
            if (end == argv[i] || *end != 0 || v < 1 || v > 100) {
                std::printf("%s %s: a whole number from 1 to 100\n", a.c_str(), argv[i]);
                return 2;
            }
            (a == "--port-tries" ? port_tries : instance) = v;
        }
        else if (a == "--fps" && i + 1 < argc) {
            fps = std::atof(argv[++i]);
            if (std::isinf(fps)) {  // a pass period of 0: the loop would spin (NaN and fps <= 0 take 30, gw_init)
                std::printf("--fps %s: the passes per second must be finite\n", argv[i]);
                return 2;
            }
        }
        else if (a == "--persist-rate" && i + 1 < argc) persist_rate = std::atof(argv[++i]);
        else if (a == "--series-age" && i + 1 < argc) series_age = std::atof(argv[++i]);
        else if (a == "--tcp-unsent" && i + 1 < argc) tcp_unsent = std::atof(argv[++i]);
        else if (a == "--web" && i + 1 < argc) web = argv[++i];
        else if (a == "--data-dir" && i + 1 < argc) {
            data_dir = argv[++i];
            if (data_dir.empty() || !fs_path(data_dir).is_absolute()) {
                std::printf("--data-dir %s: the data folder must be a full path\n", data_dir.c_str());
                return 2;
            }
        }
        else if (a == "--fftw-wisdom" && i + 1 < argc) fftw_wisdom = argv[++i];
        else {
            print_help();
            return a == "--help" || a == "-h" ? 0 : 2;
        }
    }
    // The engine takes 0.5 to 100 persistence pictures a second (code 39); the pages get at most one per pass, --fps.
    if (!(persist_rate >= 0.5 && persist_rate <= 100.0)) {
        std::printf("--persist-rate %g: the persistence pictures per second must lie from 0.5 to 100\n", persist_rate);
        return 2;
    }
    main_set_persist_rate(persist_rate);
    // A time series (the spectrogram's rows, the lock-in stream, the meters) that has waited this long for a page is
    // dropped, so that a page on a slow link sees gaps instead of a growing delay (interfaces.md, Section 8.11).
    if (!(series_age >= 0.0 && series_age <= 3600.0)) {
        std::printf("--series-age %g: the seconds a time series may wait for a page must lie from 0 (no limit) to "
                    "3600\n", series_age);
        return 2;
    }
    server_set_series_age(series_age);
    // The bytes a page's socket may hold unsent in the kernel: a slow page's backlog then stays in the gateway's queue,
    // where the age limit and the budget act (interfaces.md, Section 8.11).
    if (!(tcp_unsent >= 0.0 && tcp_unsent <= 16777216.0)) {
        std::printf("--tcp-unsent %g: the bytes a page's socket may hold unsent must lie from 0 (the system's own) to "
                    "16777216\n", tcp_unsent);
        return 2;
    }
    server_set_tcp_unsent(static_cast<int>(tcp_unsent));
    gw_set_instance(static_cast<unsigned>(instance));  // the engine's directory and the logs' folders (instance.h)
    {
        std::string listen, why;  // --host and --ipv6 that do not go together end here, before anything starts
        if (!listen_address::spec(host, ipv6, port, &listen, &why)) {
            std::printf("%s\n", why.c_str());
            return 2;
        }
    }
    if (web.empty()) web = default_web();
    // The data folder before anything reads it: the calibration in force, the kept interface and active channels, the
    // recorder's folder (record.cpp) and every file of the data folder follow it.
    if (!data_dir.empty()) {
        std::string why_dir;
        if (!make_dirs(data_dir, &why_dir)) {
            std::printf("--data-dir %s: the folder cannot be made: %s\n", data_dir.c_str(), why_dir.c_str());
            return 1;
        }
        recorder_set_default_dir(data_dir);
    }
    // The package's FFT library (scmfft in bin/, SCM_FFT_SHARED) must export this gateway's version of fft.h's
    // functions, or it is refused rather than called wrongly (framework_plan.md, Section 178.5); a build with the
    // layer linked in always does.
    if (fft_interface_version() != kFftInterfaceVersion) {
        std::printf("the FFT library (scmfft in bin/) exports version %u of the FFT functions, this gateway needs "
                    "version %u: unpack the package anew\n",
                    static_cast<unsigned>(fft_interface_version()), static_cast<unsigned>(kFftInterfaceVersion));
        return 1;
    }
    // The FFT's planning (fft.h): the spectrogram's and the spectrum's plans from the engine's wisdom file, which
    // the launcher fills; the gateway measures nothing (framework_plan.md, Section 98). Unless off.
    const bool fft_measure = fftw_wisdom != "off";
    char wisdom[1024] = "", why[1200] = "";
    if (fft_measure && !fftw_wisdom.empty()) std::snprintf(wisdom, sizeof(wisdom), "%s", fftw_wisdom.c_str());
    else if (fft_measure) fft_default_wisdom_path("engine", wisdom, sizeof(wisdom));
    const bool wisdom_read = fft_planning_configure(fft_measure, wisdom, why, sizeof(why));
#ifndef _WIN32
    stop_on_signals();  // before the server starts its threads, which inherit the mask
#endif
    gw_init(fps);
    files_lockin_disk_enable(true);  // the lock-in history behind Save CSV on disk (plan Section 54)
    meters_log_enable(true);         // the Meters trend's log on disk (plan Section 55)
    correlation_keep_table(true);    // the active channels kept in the data folder (plan Section 185.17)
    preset_pick_enable(true);        // the interface picked last, kept and reopened (plan Sections 185.13, 185.17)
    char err[1024];
    int taken = port;
    std::vector<std::string> skipped;  // the ports found taken, each with CivetWeb's reason
    const bool listening = server_start_search(host.c_str(), port, static_cast<int>(port_tries), web.c_str(), err,
                                               sizeof(err), ipv6, &taken, &skipped);
    for (const std::string& s : skipped) gw_log("port %s; the next port is tried", s.c_str());
    if (!listening) {
        gw_log("%s", err);
        return 1;
    }
    if (taken != port) gw_log("listening on port %d, the first free one from %d", taken, port);
    port = taken;  // the page's addresses and the mDNS announcement name the port taken
    if (instance > 1) gw_log("instance %ld: the engine's directory %s", instance, gw_directory_name(instance).c_str());
#ifdef _WIN32
    SetConsoleCtrlHandler(on_console, TRUE);
#endif
    gw_log("accent %s (%s)", G->accent_dark1.c_str(), G->accent_source.c_str());
    if (!wisdom_read) gw_log("%s", why);
    if (fft_backend_measures() && fft_measure && wisdom[0] != 0)
        gw_log("FFT: %s, wisdom in %s (measured by the launcher; the gateway measures nothing)", fft_backend_text(),
               wisdom);
    else
        gw_log("FFT: %s", fft_backend_text());
    if (picture_deflate_available())
        gw_log("persistence pictures: zero-run coding, then deflate (zlib-ng %s, level 1)", picture_deflate_version());
    else
        gw_log("persistence pictures: zero-run coding");
    std::vector<std::string> lan;  // the addresses on the network, for a gateway on every interface
    if (host_is_any(host)) {
        lan = lan_ipv4_addresses();
        if (listen_address::takes_ipv6(host, ipv6))
            for (const std::string& a : lan_ipv6_addresses()) lan.push_back(a);
    }
    for (const std::string& line : page_address_lines(host, ipv6, port, lan)) gw_log("%s", line.c_str());
    // The announcement by mDNS once the server listens (announce.h): its outcome comes as lines beginning "mDNS:".
    const AnnouncePlan announce = announce_plan(host, no_mdns);
    if (!announce.announce) {
        gw_log("%s", announce_line_failed(announce.why_not).c_str());
    } else {
        AnnounceRequest req;
        req.host_label = announce_host_label();
        req.name = mdns_name.empty() ? announce_default_name(req.host_label) : mdns_name;
        req.port = port;
        req.address = announce.address;
        std::string announce_why;
        if (!announce_start(req, [](const std::string& line) { gw_log("%s", line.c_str()); }, &announce_why))
            gw_log("%s", announce_line_failed(announce_why).c_str());
    }
    gw_run();
    announce_stop();  // the goodbye before the server stops taking requests
    gw_shutdown();
    server_stop();
    return 0;
}
