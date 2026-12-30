// The launcher of a packaged program (notes/framework/framework_plan.md, Section 38): starts the engine and the gateway
// from the bin/ folder beside it, opens the page in the default browser (on Linux only in a desktop session), and stops
// both together.
//
// Messages: the engine and the gateway write to the launcher's own console or terminal (they inherit its standard
// handles), so their lines show as they do when each is started by hand, and a redirection of the launcher's output
// takes theirs too.
//
// Stopping: Ctrl+C, Shut down in the pages' Settings (the gateway's POST /shutdown, which stops the engine and the
// gateway), closing the console window and logging off on Windows, or either program ending stops both, each as on its
// own Ctrl+C (the engine ramps its output down and puts back the endpoints' settings; the gateway closes its pages).
// One that has not ended 10 s later is ended outright. On Linux a hang-up does not stop them (below).
// - Windows: the three programs share one console, so Ctrl+C and the closing of the window reach each of them; the
//   launcher only waits. When one program ends by itself, the launcher sends Ctrl+C to the console's programs. A job
//   object ends both outright if the launcher itself is ended without stopping (Task Manager), so none is left behind.
// - Linux: the engine and the gateway run in a process group of their own, so that the terminal's signals (Ctrl+C's
//   SIGINT, SIGQUIT) reach the launcher alone, which sends each program SIGINT, the signal both stop on. Each is also
//   sent SIGTERM by the kernel if the launcher ends without stopping them. SIGHUP, which a closing terminal or an
//   ending SSH session sends, is ignored by the launcher and, as they inherit that, by both programs: the instrument
//   keeps running, and the page's Shut down (or Ctrl+C, SIGINT or SIGTERM to the launcher) stops it
//   (framework_plan.md, Section 38.7).
//
// Several copies on one computer (framework_plan.md, Section 148): each launcher serves an instance of its own, the
// first whose engine's directory mapping names no live engine, with --instance K for both programs from instance 2 on.
// An engine started by hand (as start.ps1 and the checks start one) is found through its directory mapping, used as it
// is and left running, as start.ps1 does; an engine that another launcher started is that launcher's, and the next
// instance is taken. The gateway takes the first free port from --port (--port-tries), and the launcher names the
// page on the port its own gateway holds.

#include <atomic>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <thread>
#include <vector>

#include "../gateway/src/listen_address.h"  // --host and --ipv6 read as the gateway reads them
#include "engine_dir.h"
#include "fft.h"  // the FFT library's functions, which the launcher takes from the library itself (measure_fft)
#include "platform.h"
#include "shm.h"

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#include <shellapi.h>
#include <tlhelp32.h>  // the snapshot of processes: an engine's parent (started_by_launcher)
#else
#include <arpa/inet.h>
#include <cerrno>
#include <csignal>
#include <ctime>
#include <dlfcn.h>
#include <fcntl.h>
#include <netdb.h>
#include <signal.h>
#include <sys/prctl.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <unistd.h>
#endif

#include "port_owner.h"  // after the system's headers: whether the gateway holds the port (plan Section 38.10)

#ifndef SCM_VERSION
#define SCM_VERSION "unknown"
#endif

static const int kStopSeconds = 10;     // how long the programs get to stop before they are ended outright
static const int kBrowserSeconds = 10;  // how long the launcher waits for the page; past it no page is named
static const int kClaimSeconds = 10;    // how long it waits for its engine's lock (Section 161) before going on

struct Options {
    int port = 8765;
    int port_tries = 16;           // --port-tries: the gateway's ports from --port, and the instances (Section 148)
    std::string host = "0.0.0.0";  // every network interface; --local-only: this computer only (interfaces.md, 8.9)
    bool ipv6 = false;             // --ipv6: IPv6 as well, opt-in (listen_address.h)
    bool no_mdns = false;          // --no-mdns: no announcement by mDNS (the gateway's; framework_plan.md, Section 112)
    std::string mdns_name;         // --mdns-name: the gateway's instance name, empty for its default
    bool shared = false;
    bool browser = true;
    bool measure_fft = false;  // --measure-fft: the FFT plans measured, nothing started (the package checks)
    std::vector<std::string> engine_args;
};

static void say(const char* fmt, const char* a = "", const char* b = "") {
    std::printf("[launcher] ");
    std::printf(fmt, a, b);
    std::printf("\n");
    std::fflush(stdout);
}

// The help (--help or -h; an option the launcher does not take prints it too, with exit code 2): what applies on this
// system (framework_plan.md, Section 179). The launcher is built for Windows and Linux.
#ifdef _WIN32
static const char* const kHelpIntro =
    "Starts soundcardlab, the sound-card measurement program: the engine and the gateway from bin\\, and the page\n"
    "in the default browser. Ctrl+C, closing this window, or Shut down in the pages' Settings stops both.\n\n";
static const char* const kHelpShared =
    "  --shared          the input and the output in shared mode, through Windows' audio engine, so that other\n"
    "                    programs keep using them\n"
    "  --no-browser      do not open the page\n"
    "  --engine-arg ARG  one more option for the engine (repeat it; `bin\\engine --help` lists them)\n";
#else
static const char* const kHelpIntro =
    "Starts soundcardlab, the sound-card measurement program: the engine and the gateway from bin/, and the page\n"
    "in the default browser. Ctrl+C, SIGINT or SIGTERM to the launcher, or Shut down in the pages' Settings stops\n"
    "both; closing the terminal or ending the SSH session leaves both running.\n\n";
static const char* const kHelpShared =  // the page opened only in a desktop session (framework_plan.md, Section 141)
    "  --shared          the input and the output through the PCM \"default\", which the sound server (PipeWire or\n"
    "                    PulseAudio) usually serves, so that other programs keep using the card\n"
    "  --no-browser      do not open the page; it is opened only in a desktop session (DISPLAY or\n"
    "                    WAYLAND_DISPLAY set), and elsewhere the launcher prints its address\n"
    "  --engine-arg ARG  one more option for the engine (repeat it; `bin/engine --help` lists them)\n";
#endif

static void usage() {
    std::fputs(kHelpIntro, stdout);
    std::fputs(
        "usage: soundcardlab [--port 8765] [--port-tries 16] [--local-only | --host 0.0.0.0] [--ipv6] [--shared]\n"
        "                    [--no-browser] [--no-mdns] [--mdns-name NAME] [--engine-arg ARG ...]\n"
        "                    [--measure-fft] [--version]\n\n"
        "  --port N          the gateway's first port; the page is http://127.0.0.1:N/ on this computer, or on the\n"
        "                    next free port when another program holds N\n"
        "  --port-tries T    the ports tried from N, 1 to 100 (default 16), and as many copies of the program: each\n"
        "                    copy started while another runs is an instance of its own with its own engine and port;\n"
        "                    an engine started by hand is used instead of a new one, and left running\n"
        "  --local-only      the page on this computer only (--host 127.0.0.1); by default every device on this\n"
        "                    computer's networks can open it and control the instrument, without a password\n"
        "  --host H          the address the gateway listens on (0.0.0.0, the default: every network interface);\n"
        "                    an IPv6 address listens on IPv6, :: on every interface over IPv6 and IPv4\n"
        "  --ipv6            IPv6 as well as IPv4 (the gateway listens on IPv4 alone without it): every interface,\n"
        "                    or with --local-only also http://[::1]:N/\n"
        "  --no-mdns         no announcement on the network; by default the gateway announces itself by mDNS as\n"
        "                    \"soundcardlab on HOST\", so that http://HOST.local:N/ opens the page\n"
        "  --mdns-name NAME  the name it announces instead (at most 63 bytes, no dot or backslash)\n",
        stdout);
    std::fputs(kHelpShared, stdout);
    std::fputs(
        "  --measure-fft     measure the FFT plans this computer lacks, as each start does before the engine\n"
        "                    starts, and end without starting anything\n"
        "  --version         the version of this package\n"
        "  --help, -h        this text\n",
        stdout);
}

static int parse(int argc, char** argv, Options* o) {
    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--port" && i + 1 < argc) {
            const long v = std::strtol(argv[++i], nullptr, 10);  // not std::atoi: undefined on overflow
            o->port = v >= 0 && v <= 65535 ? static_cast<int>(v) : 0;
            if (o->port <= 0 || o->port > 65535) {
                say("the port must be from 1 to 65535");
                return 2;
            }
        } else if (a == "--port-tries" && i + 1 < argc) {
            char* end = nullptr;
            const long v = std::strtol(argv[++i], &end, 10);
            if (end == argv[i] || *end != 0 || v < 1 || v > 100) {
                say("--port-tries takes a whole number from 1 to 100");
                return 2;
            }
            o->port_tries = static_cast<int>(v);
        } else if (a == "--host" && i + 1 < argc) {
            o->host = argv[++i];
        } else if (a == "--local-only") {
            o->host = "127.0.0.1";
        } else if (a == "--ipv6") {
            o->ipv6 = true;
        } else if (a == "--no-mdns") {
            o->no_mdns = true;
        } else if (a == "--mdns-name" && i + 1 < argc) {
            o->mdns_name = argv[++i];  // the gateway checks it and says why it refuses one
        } else if (a == "--shared") {
            o->shared = true;
        } else if (a == "--no-browser") {
            o->browser = false;
        } else if (a == "--measure-fft") {
            o->measure_fft = true;
        } else if (a == "--engine-arg" && i + 1 < argc) {
            o->engine_args.push_back(argv[++i]);
        } else if (a == "--version") {
            std::printf("soundcardlab %s\n", SCM_VERSION);
            return 0;
        } else {
            usage();
            return a == "--help" || a == "-h" ? 0 : 2;
        }
    }
    std::string listen, why;  // --host and --ipv6 that do not go together end here, before a program starts
    if (!listen_address::spec(o->host, o->ipv6, o->port, &listen, &why)) {
        say("%s", why.c_str());
        return 2;
    }
    return -1;  // go on
}

// The process id of the engine of an instance that already runs, or 0: the instance's directory mapping names it
// (interfaces.md, Section 3; framework_plan.md, Section 148).
static uint32_t running_engine(unsigned instance) {
    SharedMapping m = {};
    char err[160], name[64];
    engine_dir_name_for(instance, name, sizeof(name));
    if (!shm_open_existing(&m, name, err, sizeof(err))) return 0;
    uint32_t pid = 0;
    if (m.bytes >= sizeof(EngineDirectory)) {
        const EngineDirectory* d = static_cast<const EngineDirectory*>(m.base);
        if (std::memcmp(d->magic, kMagicDirectory, sizeof(kMagicDirectory)) == 0) pid = d->engine_pid;
    }
    shm_close(&m);
    return pid != 0 && plat_process_alive(pid) ? pid : 0;
}

// Whether the engine of process pid was started by a launcher; each system's below (framework_plan.md, Section 148.7).
static bool started_by_launcher(uint32_t pid);

// The instance this launcher serves (framework_plan.md, Sections 148.4, 148.7 and 161), 0 when every one from 1 to the
// limit is taken: the first whose directory names no live engine and whose lock no engine holds (*reuse 0: a new engine
// is started for it), or whose live engine was started by hand, as start.ps1 and the checks start one (*reuse that
// engine's process: used and left running). A live engine that another launcher started belongs to that launcher, and
// an engine that holds the lock but has not yet named itself in the directory is still starting: the next instance is
// tried in both.
static unsigned pick_instance(unsigned limit, uint32_t* reuse) {
    for (unsigned k = 1; k <= limit; ++k) {
        const uint32_t pid = running_engine(k);
        if (pid != 0 ? !started_by_launcher(pid) : !engine_dir_claimed(k)) {
            *reuse = pid;
            return k;
        }
    }
    return 0;
}

// The port that the gateway of process pid listens on, among those it searches from --port (Section 148.3), or 0.
static int gateway_port(uint32_t pid, const Options& o) {
    const int last = o.port + o.port_tries - 1 < 65535 ? o.port + o.port_tries - 1 : 65535;
    for (int p = o.port; p <= last; ++p)
        if (port_listener_owned_by(pid, p)) return p;
    return 0;
}

// The host in the page's address: the host the gateway listens on, an IPv6 one in brackets, or 127.0.0.1 for every
// interface (listen_address.h, url_host).
static std::string page_host(const Options& o) { return listen_address::url_host(o.host); }

// ---- FFTW's plans, measured before the engine starts ----------------------------------------------------------------
//
// With FFTW, the engine and the gateway plan their reused transforms from a wisdom file of plans measured on this
// computer and estimate a length the file lacks; neither measures while it runs (engine/src/fft.h; framework_plan.md,
// Section 98). The launcher measures the lengths the file lacks before it starts the engine: about a minute the first
// time on a computer, at once afterwards. For that it loads the package's FFT library from bin/ (scmfft.dll,
// libscmfft.so; framework_plan.md, Section 178.6), the one the engine and the gateway load, since FFTW's wisdom holds
// plans of the FFTW build that measured them, and takes its functions by name, so that the launcher links none of the
// FFT code (Section 43.3, item 4). FFTW's planner returns only when a length is measured, up to about 12 s at 524288
// points, so the measurement runs on a thread of its own and a stop meanwhile ends the launcher's process at once
// (end_now), before anything was started; the library writes the wisdom file anew after each length, through a file
// beside it (engine/src/fft.cpp, save_wisdom), so that what was measured is kept whole. A library that does not
// measure (pocketfft, oneMKL, PFFFT) ends the step at once. A build without the shared library (SCM_FFT_SHARED off, a
// developer's build) has none to load, and its engine estimates the plans that its wisdom file lacks.

// The functions of fft.h that the measurement calls, as the library exports them (extern "C"). Their types are those
// of fft.h's declarations, which the launcher only names: it calls them through these pointers.
struct FftFunctions {
    decltype(&fft_interface_version) interface_version = nullptr;
    decltype(&fft_backend_measures) measures = nullptr;
    decltype(&fft_default_wisdom_path) default_wisdom_path = nullptr;
    decltype(&fft_planning_configure) planning_configure = nullptr;
    decltype(&fft_measure_lengths) measure_lengths = nullptr;
};

enum class FftStep { done, refused };

template <class T, class Lookup>
static bool take_function(Lookup lookup, const char* name, T* fn) {
    *fn = reinterpret_cast<T>(lookup(name));
    return *fn != nullptr;
}

// The library's functions, each by its name (lookup: GetProcAddress or dlsym): empty, or why the library is refused.
// The version comes first, so that a library of another version is refused by its version and not by a function it
// lacks (fft.h, kFftInterfaceVersion; Section 178.5).
template <class Lookup>
static std::string take_fft_functions(Lookup lookup, FftFunctions* f) {
    if (!take_function(lookup, "fft_interface_version", &f->interface_version))
        return "it has no function fft_interface_version";
    const uint32_t v = f->interface_version();
    if (v != kFftInterfaceVersion)
        return "its FFT functions are of version " + std::to_string(v) + ", the launcher's of version " +
               std::to_string(kFftInterfaceVersion);
    if (!take_function(lookup, "fft_backend_measures", &f->measures) ||
        !take_function(lookup, "fft_default_wisdom_path", &f->default_wisdom_path) ||
        !take_function(lookup, "fft_planning_configure", &f->planning_configure) ||
        !take_function(lookup, "fft_measure_lengths", &f->measure_lengths))
        return "it lacks some of the FFT functions of version " + std::to_string(kFftInterfaceVersion);
    return "";
}

// The engine's --fftw-wisdom FILE|off among its arguments, the last one given, as the engine reads them; empty when
// none names one (the engine's default file).
static std::string wisdom_argument(const std::vector<std::string>& engine_args) {
    std::string v;
    for (size_t i = 0; i + 1 < engine_args.size(); ++i)
        if (engine_args[i] == "--fftw-wisdom") v = engine_args[i + 1];
    return v;
}

[[noreturn]] static void end_now(int code);  // each system's, below: the process ends at once, nothing more run

// The measurement with the library's functions (above): into the file named by the engine's --fftw-wisdom FILE, else
// the engine's default file; every power of two from 16 to kFftLongestMeasured, the lengths the pages offer (fft.h).
// `stopped(finished)` waits until the thread sets finished, and is true on a stop (each system's, below), which ends
// the process. refused: no folder for the wisdom file is known.
template <class Stopped>
static FftStep measure_with(const FftFunctions& fn, const std::string& wisdom_arg, Stopped stopped) {
    if (!fn.measures()) return FftStep::done;  // a library that makes its plans at once: nothing to measure
    char wisdom[1024] = "";
    if (!wisdom_arg.empty()) std::snprintf(wisdom, sizeof(wisdom), "%s", wisdom_arg.c_str());
    else fn.default_wisdom_path("engine", wisdom, sizeof(wisdom));
    if (wisdom[0] == 0) {
        say("No folder for the FFT wisdom file is known (neither %%LOCALAPPDATA%% nor HOME is set): nothing is "
            "measured, and the engine and the gateway estimate their FFT plans (--engine-arg --fftw-wisdom "
            "--engine-arg FILE names a file).");
        return FftStep::refused;
    }
    char why[1200] = "";
    if (!fn.planning_configure(true, wisdom, why, sizeof(why))) say("%s", why);  // unreadable: measured anew
    std::vector<uint32_t> lengths;
    for (uint32_t n = 16; n <= kFftLongestMeasured; n *= 2) lengths.push_back(n);
    std::atomic<bool> finished{false};
    unsigned measured = 0;
    std::thread worker([&] {
        measured = fn.measure_lengths(lengths.data(), static_cast<unsigned>(lengths.size()));
        finished.store(true);
    });
    if (stopped(finished)) {
        say("Stopped while the FFT plans were measured; the lengths measured so far are kept, and nothing was "
            "started.");
        end_now(0);  // the planner cannot be interrupted: the process ends with the thread inside it
    }
    worker.join();
    if (measured == 0)
        say("FFT plans: every length from 16 to %s points is measured on this computer already (%s).",
            std::to_string(kFftLongestMeasured).c_str(), wisdom);
    return FftStep::done;
}

#ifdef _WIN32
// ---- Windows --------------------------------------------------------------------------------------------------------

static HANDLE g_stop_event = nullptr;  // set by the console handler

static BOOL WINAPI on_console(DWORD event) {
    SetEvent(g_stop_event);
    // The engine and the gateway receive the same event and stop by themselves. Closing the window, logging off or
    // shutting down ends this process as soon as the handler returns: wait instead, so that the launcher outlives its
    // programs (main's return ends it; Windows ends it anyway after its time-out of about 5 s).
    if (event == CTRL_CLOSE_EVENT || event == CTRL_LOGOFF_EVENT || event == CTRL_SHUTDOWN_EVENT) Sleep(INFINITE);
    return TRUE;
}

static std::wstring wide(const std::string& s) {
    const int n = MultiByteToWideChar(CP_UTF8, 0, s.c_str(), -1, nullptr, 0);
    std::wstring w(static_cast<size_t>(n > 0 ? n : 1), L'\0');
    if (n > 0) MultiByteToWideChar(CP_UTF8, 0, s.c_str(), -1, &w[0], n);
    w.resize(w.size() - 1);
    return w;
}

static std::wstring exe_folder() {
    wchar_t w[32768];
    const DWORD n = GetModuleFileNameW(nullptr, w, 32768);
    if (n == 0 || n >= 32768) return L".";
    std::wstring s(w, n);
    const size_t cut = s.find_last_of(L"\\/");
    return cut == std::wstring::npos ? std::wstring(L".") : s.substr(0, cut);
}

static bool file_exists(const std::wstring& p) {
    const DWORD a = GetFileAttributesW(p.c_str());
    return a != INVALID_FILE_ATTRIBUTES && (a & FILE_ATTRIBUTE_DIRECTORY) == 0;
}

static bool dir_exists(const std::wstring& p) {
    const DWORD a = GetFileAttributesW(p.c_str());
    return a != INVALID_FILE_ATTRIBUTES && (a & FILE_ATTRIBUTE_DIRECTORY) != 0;
}

// One argument quoted so that the C runtime reads it back unchanged: backslashes count only before a quote, where
// they are doubled and the quote escaped, and before the closing quote, where they are doubled.
static std::wstring quoted(const std::wstring& a) {
    if (!a.empty() && a.find_first_of(L" \t\n\v\"") == std::wstring::npos) return a;
    std::wstring out = L"\"";
    size_t i = 0;
    for (;;) {
        size_t slashes = 0;
        while (i < a.size() && a[i] == L'\\') {
            ++i;
            ++slashes;
        }
        if (i == a.size()) {
            out.append(slashes * 2, L'\\');
            break;
        }
        if (a[i] == L'"') {
            out.append(slashes * 2 + 1, L'\\');
        } else {
            out.append(slashes, L'\\');
        }
        out += a[i];
        ++i;
    }
    out += L'"';
    return out;
}

// Starts exe with args in this console, with this process's standard handles, inside the job. Returns its handle.
static HANDLE start(const std::wstring& exe, const std::vector<std::wstring>& args, HANDLE job) {
    std::wstring cmd = quoted(exe);
    for (const std::wstring& a : args) cmd += L" " + quoted(a);
    STARTUPINFOW si = {};
    si.cb = sizeof(si);
    si.dwFlags = STARTF_USESTDHANDLES;
    si.hStdInput = GetStdHandle(STD_INPUT_HANDLE);
    si.hStdOutput = GetStdHandle(STD_OUTPUT_HANDLE);
    si.hStdError = GetStdHandle(STD_ERROR_HANDLE);
    for (HANDLE h : {si.hStdInput, si.hStdOutput, si.hStdError})
        if (h != nullptr && h != INVALID_HANDLE_VALUE)
            SetHandleInformation(h, HANDLE_FLAG_INHERIT, HANDLE_FLAG_INHERIT);
    PROCESS_INFORMATION pi = {};
    // No CREATE_NEW_PROCESS_GROUP and no new console: the program shares this console, its Ctrl+C and its closing.
    if (!CreateProcessW(exe.c_str(), &cmd[0], nullptr, nullptr, TRUE, CREATE_SUSPENDED | CREATE_UNICODE_ENVIRONMENT,
                        nullptr, nullptr, &si, &pi))
        return nullptr;
    if (job != nullptr) AssignProcessToJobObject(job, pi.hProcess);  // before it runs, so its own children follow
    ResumeThread(pi.hThread);
    CloseHandle(pi.hThread);
    return pi.hProcess;
}

// Windows: TerminateProcess, which runs nothing more in the process. ExitProcess would first end the measuring thread
// wherever it is, possibly holding the FFT library's heap or its planner's lock, and then run that library's own
// shutdown in the same process (the DLL_PROCESS_DETACH of Microsoft's "Terminating a Process"), which could wait on
// them for ever.
[[noreturn]] static void end_now(int code) {
    std::fflush(stdout);
    TerminateProcess(GetCurrentProcess(), static_cast<UINT>(code));
    for (;;) Sleep(INFINITE);  // not reached: the process has ended
}

// FFTW's plans measured with the package's library (above, measure_with), in this console, before the engine starts:
// nothing when the engine's arguments say --fftw-wisdom off or bin holds no library. Ctrl+C or the window's closing
// (g_stop_event) meanwhile ends the launcher at once. refused: the library is there but cannot be used.
static FftStep measure_fft(const std::wstring& bin, const std::vector<std::string>& engine_args) {
    const std::string wisdom = wisdom_argument(engine_args);
    if (wisdom == "off") return FftStep::done;
    const std::wstring path = bin + L"\\scmfft.dll";
    if (!file_exists(path)) return FftStep::done;
    // its dependencies from its own folder and the system's; it has none but the system's (the static runtime)
    HMODULE lib =
        LoadLibraryExW(path.c_str(), nullptr, LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (lib == nullptr) {
        say("The FFT library bin\\scmfft.dll could not be loaded (Windows error %s): nothing is measured.",
            std::to_string(GetLastError()).c_str());
        return FftStep::refused;
    }
    // Left loaded: the launcher runs on, and the engine and the gateway map the same file.
    FftFunctions fn;
    const std::string why = take_fft_functions([lib](const char* name) { return GetProcAddress(lib, name); }, &fn);
    if (!why.empty()) {
        say("The FFT library bin\\scmfft.dll is refused, as %s: nothing is measured, and the engine and the gateway do "
            "not start with it either; unpack the package anew.", why.c_str());
        return FftStep::refused;
    }
    return measure_with(fn, wisdom, [](std::atomic<bool>& finished) {
        while (!finished.load())
            if (WaitForSingleObject(g_stop_event, 50) == WAIT_OBJECT_0) return true;
        return false;
    });
}

// A process's start time, in 100 ns units since 1601 (GetProcessTimes).
static bool start_time(DWORD pid, ULONGLONG* t) {
    HANDLE h = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, pid);
    if (h == nullptr) return false;
    FILETIME created, exited, kernel, user;
    const bool ok = GetProcessTimes(h, &created, &exited, &kernel, &user) != 0;
    CloseHandle(h);
    if (ok) *t = (static_cast<ULONGLONG>(created.dwHighDateTime) << 32) | created.dwLowDateTime;
    return ok;
}

// Windows: the engine's parent process, from the system's snapshot of processes, runs as soundcardlab.exe and began
// before the engine. A launcher's engine does not outlive its launcher (the job object in main), so a parent that ended
// left no launcher's engine; the start times guard against a process number that a new launcher took after the parent
// of an engine started by hand ended.
static bool started_by_launcher(uint32_t pid) {
    HANDLE snap = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
    if (snap == INVALID_HANDLE_VALUE) return false;
    PROCESSENTRY32W e = {};
    e.dwSize = sizeof(e);
    DWORD parent = 0;
    std::vector<std::pair<DWORD, std::wstring>> programs;
    for (BOOL ok = Process32FirstW(snap, &e); ok; ok = Process32NextW(snap, &e)) {
        if (e.th32ProcessID == pid) parent = e.th32ParentProcessID;
        programs.emplace_back(e.th32ProcessID, e.szExeFile);
    }
    CloseHandle(snap);
    if (parent == 0) return false;
    bool launcher = false;
    for (const auto& p : programs)
        if (p.first == parent) launcher = _wcsicmp(p.second.c_str(), L"soundcardlab.exe") == 0;
    ULONGLONG parent_start = 0, engine_start = 0;
    return launcher && start_time(parent, &parent_start) && start_time(pid, &engine_start) &&
           parent_start <= engine_start;
}

static bool page_answers(const std::string& host, int port) {
    addrinfo hints = {}, *res = nullptr;
    hints.ai_socktype = SOCK_STREAM;
    char ports[16];
    std::snprintf(ports, sizeof(ports), "%d", port);
    const std::string bare = listen_address::bare(host);  // getaddrinfo takes no brackets
    if (getaddrinfo(bare.c_str(), ports, &hints, &res) != 0 || res == nullptr) return false;
    SOCKET s = socket(res->ai_family, res->ai_socktype, res->ai_protocol);
    bool ok = s != INVALID_SOCKET && connect(s, res->ai_addr, static_cast<int>(res->ai_addrlen)) == 0;
    if (s != INVALID_SOCKET) closesocket(s);
    freeaddrinfo(res);
    return ok;
}

static DWORD exit_code(HANDLE h) {
    DWORD c = 0;
    GetExitCodeProcess(h, &c);
    return c;
}

// After its engine starts (framework_plan.md, Section 161, case A): 1 once the engine has taken its instance's lock,
// its first step; 3 when it ended with exit code 3, the lock being held by an engine that another launcher started at
// the same moment; -1 when it ended otherwise (*code its exit code); 0 when neither came within kClaimSeconds, or on a
// stop.
static int wait_claim(HANDLE engine, unsigned instance, int* code) {
    const uint32_t pid = GetProcessId(engine);
    for (int i = 0; i < kClaimSeconds * 100; ++i) {
        if (engine_dir_claimed_by(instance, pid)) return 1;
        if (WaitForSingleObject(engine, 10) == WAIT_OBJECT_0) {
            *code = static_cast<int>(exit_code(engine));
            return *code == 3 ? 3 : -1;
        }
        if (WaitForSingleObject(g_stop_event, 0) == WAIT_OBJECT_0) return 0;
    }
    return 0;
}

int main(int argc, char** argv) {
    Options o;
    const int parsed = parse(argc, argv, &o);
    if (parsed >= 0) return parsed;
    SetConsoleOutputCP(CP_UTF8);
    g_stop_event = CreateEventW(nullptr, TRUE, FALSE, nullptr);
    SetConsoleCtrlHandler(nullptr, FALSE);  // Ctrl+C on, also for the programs, which inherit this setting
    SetConsoleCtrlHandler(on_console, TRUE);
    WSADATA wsa;
    WSAStartup(MAKEWORD(2, 2), &wsa);

    const std::wstring root = exe_folder();
    std::wstring bin = root + L"\\bin";
    if (!file_exists(bin + L"\\engine.exe")) bin = root;  // a build folder: the programs beside the launcher
    if (o.measure_fft) return measure_fft(bin, o.engine_args) == FftStep::refused ? 1 : 0;
    const std::wstring engine_exe = bin + L"\\engine.exe", gateway_exe = bin + L"\\gateway.exe";
    for (const std::wstring& exe : {engine_exe, gateway_exe}) {
        if (!file_exists(exe)) {
            std::printf("[launcher] %ls was not found: the package is incomplete.\n", exe.c_str());
            return 1;
        }
    }

    // Both programs in one job that ends them when its last handle closes: if the launcher is ended outright.
    HANDLE job = CreateJobObjectW(nullptr, nullptr);
    if (job != nullptr) {
        JOBOBJECT_EXTENDED_LIMIT_INFORMATION li = {};
        li.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
        SetInformationJobObject(job, JobObjectExtendedLimitInformation, &li, sizeof(li));
    }

    HANDLE engine = nullptr;
    uint32_t other = 0;  // an engine started by hand that this launcher uses (pick_instance)
    unsigned instance = 0;
    std::wstring k;
    bool fft_measured = false;  // once, before the first engine this launcher starts
    // The pick, the engine's start and the wait for its lock, again from the pick when the engine ends with code 3: the
    // instance was taken by an engine that another launcher started at the same moment (framework_plan.md, Section
    // 161, case A). The gateway starts only once the engine holds the lock, so that nothing else has to be stopped.
    for (int tries = 0;; ++tries) {
        other = 0;
        instance = pick_instance(static_cast<unsigned>(o.port_tries), &other);
        if (instance == 0) {
            say("Every instance from 1 to %s has an engine that another launcher started or one still starting, so "
                "nothing is started (--port-tries sets how many copies may run).",
                std::to_string(o.port_tries).c_str());
            return 1;
        }
        k = std::to_wstring(instance);
        if (other != 0) {
            say("An engine started by hand already runs as instance %s (process %s); the gateway uses it and it is "
                "left running.", std::to_string(instance).c_str(), std::to_string(other).c_str());
            break;
        }
        if (instance > 1)
            say("Instance %s: other copies of the program run on this computer.", std::to_string(instance).c_str());
        if (!fft_measured) {
            measure_fft(bin, o.engine_args);  // a stop while it measures ends the launcher there
            fft_measured = true;
        }
        if (WaitForSingleObject(g_stop_event, 0) == WAIT_OBJECT_0) return 0;  // stopped before the engine started
        std::vector<std::wstring> args;
        if (o.shared) {
            args.push_back(L"--capture-shared");
            args.push_back(L"--render-shared");
        }
        if (instance > 1) {
            args.push_back(L"--instance");
            args.push_back(k);
        }
        for (const std::string& a : o.engine_args) args.push_back(wide(a));
        engine = start(engine_exe, args, job);
        if (engine == nullptr) {
            say("the engine could not be started (Windows error %s).", std::to_string(GetLastError()).c_str());
            return 1;
        }
        int code = 0;
        const int claim = wait_claim(engine, instance, &code);
        if (WaitForSingleObject(g_stop_event, 0) == WAIT_OBJECT_0) {  // stopped while the engine started: it stops too
            if (WaitForSingleObject(engine, kStopSeconds * 1000) == WAIT_TIMEOUT) TerminateProcess(engine, 1);
            CloseHandle(engine);
            return 0;
        }
        if (claim == 3 && tries + 1 < o.port_tries) {
            say("Instance %s was taken by an engine started at the same moment; the next one is tried.",
                std::to_string(instance).c_str());
            CloseHandle(engine);
            engine = nullptr;
            continue;
        }
        if (claim == 3 || claim == -1) {  // the engine ended at its start
            say("The engine has stopped (exit code %s).", std::to_string(code).c_str());
            CloseHandle(engine);
            return code;
        }
        break;
    }

    std::vector<std::wstring> gargs = {L"--port", std::to_wstring(o.port), L"--port-tries",
                                       std::to_wstring(o.port_tries), L"--host", wide(o.host)};
    if (instance > 1) {
        gargs.push_back(L"--instance");
        gargs.push_back(k);
    }
    if (o.ipv6) gargs.push_back(L"--ipv6");
    if (o.no_mdns) gargs.push_back(L"--no-mdns");
    if (!o.mdns_name.empty()) {
        gargs.push_back(L"--mdns-name");
        gargs.push_back(wide(o.mdns_name));
    }
    if (dir_exists(root + L"\\web")) {
        gargs.push_back(L"--web");
        gargs.push_back(root + L"\\web");
    }
    HANDLE gateway = start(gateway_exe, gargs, job);
    if (gateway == nullptr) {
        say("the gateway could not be started (Windows error %s).", std::to_string(GetLastError()).c_str());
        if (engine != nullptr) GenerateConsoleCtrlEvent(CTRL_C_EVENT, 0);
    }

    if (gateway != nullptr) {
        // The page is named, and opened unless asked not to, once this gateway holds a port of its range and answers
        // there (at most kBrowserSeconds): another program on a taken port answers a connection too (Section 38.10),
        // and the gateway takes the first free port from --port (Section 148.3).
        bool up = false;
        int port = 0;
        const DWORD gateway_pid = GetProcessId(gateway);
        for (int i = 0; i < kBrowserSeconds * 10 && !up; ++i) {
            if (WaitForSingleObject(gateway, 0) == WAIT_OBJECT_0) break;
            if (WaitForSingleObject(g_stop_event, 0) == WAIT_OBJECT_0) break;
            port = gateway_port(gateway_pid, o);
            up = port != 0 && page_answers(page_host(o), port);
            if (!up) Sleep(100);
        }
        const std::string url = "http://" + page_host(o) + ":" + std::to_string(port) + "/";
        const std::string named = instance > 1 ? url + "  (instance " + std::to_string(instance) + ")" : url;
        if (up && o.browser) ShellExecuteW(nullptr, L"open", wide(url).c_str(), nullptr, nullptr, SW_SHOWNORMAL);
        if (up) say("Page: %s  (Ctrl+C, closing this window or Shut down in the page's Settings stops the gateway and "
                    "the engine.)", named.c_str());
    }

    // Wait for a stop, or for one program to end by itself.
    int code = 0;
    std::vector<HANDLE> waits = {g_stop_event};
    if (engine != nullptr) waits.push_back(engine);
    if (gateway != nullptr) waits.push_back(gateway);
    if (gateway != nullptr || engine != nullptr) {
        const DWORD w = WaitForMultipleObjects(static_cast<DWORD>(waits.size()), waits.data(), FALSE, INFINITE);
        if (w != WAIT_OBJECT_0) {  // a program ended by itself: stop the other as on Ctrl+C
            HANDLE ended = waits[w - WAIT_OBJECT_0];
            const bool other_ours = ended == engine ? gateway != nullptr : engine != nullptr;
            code = static_cast<int>(exit_code(ended));
            // Also the usual order when the window is closed: Windows gives the console's programs the close event
            // one after another, so one may have stopped before the launcher's turn.
            say(other_ours ? "The %s has stopped (exit code %s); stopping the other program too."
                           : "The %s has stopped (exit code %s).",
                ended == engine ? "engine" : "gateway", std::to_string(code).c_str());
            if (other_ours) GenerateConsoleCtrlEvent(CTRL_C_EVENT, 0);
        }
    }

    // Each program stops by itself; one that has not ended after kStopSeconds is ended outright.
    for (HANDLE h : {gateway, engine}) {
        if (h == nullptr) continue;
        if (WaitForSingleObject(h, kStopSeconds * 1000) == WAIT_TIMEOUT) {
            say("The %s did not stop within %s s; it is ended.", h == engine ? "engine" : "gateway",
                std::to_string(kStopSeconds).c_str());
            TerminateProcess(h, 1);
        }
        CloseHandle(h);
    }
    if (job != nullptr) CloseHandle(job);
    WSACleanup();
    return code;
}

#else
// ---- Linux ----------------------------------------------------------------------------------------------------------

static std::string exe_folder() {
    char buf[4096];
    const ssize_t n = readlink("/proc/self/exe", buf, sizeof(buf) - 1);
    if (n <= 0) return ".";
    std::string s(buf, static_cast<size_t>(n));
    const size_t cut = s.find_last_of('/');
    return cut == std::string::npos ? std::string(".") : s.substr(0, cut);
}

static bool file_exists(const std::string& p) { return access(p.c_str(), X_OK) == 0; }

static bool dir_exists(const std::string& p) { return access((p + "/index.html").c_str(), R_OK) == 0; }

// Starts exe with args in a process group of its own, with this process's standard streams. Returns its pid, or -1.
static pid_t start(const std::string& exe, const std::vector<std::string>& args, const sigset_t& old_mask) {
    pid_t pid = fork();
    if (pid > 0) setpgid(pid, pid);  // set from both sides, so that it holds whichever runs first
    if (pid != 0) return pid;
    setpgid(0, 0);  // the terminal's signals reach the launcher alone, which passes them on
    prctl(PR_SET_PDEATHSIG, SIGTERM);  // stopped if the launcher ends without stopping it
    sigprocmask(SIG_SETMASK, &old_mask, nullptr);
    std::vector<char*> argv;
    argv.push_back(const_cast<char*>(exe.c_str()));
    for (const std::string& a : args) argv.push_back(const_cast<char*>(a.c_str()));
    argv.push_back(nullptr);
    execv(exe.c_str(), argv.data());
    std::fprintf(stderr, "[launcher] %s could not be started: %s\n", exe.c_str(), std::strerror(errno));
    _exit(127);
}

// Linux: _exit, which runs no exit handlers and no destructors, neither the launcher's nor the FFT library's, so that
// nothing waits on what the measuring thread may hold.
[[noreturn]] static void end_now(int code) {
    std::fflush(stdout);
    _exit(code);
}

// FFTW's plans measured with the package's library (above, measure_with) before the engine starts: nothing when the
// engine's arguments say --fftw-wisdom off or bin holds no library. SIGINT, SIGTERM or SIGQUIT meanwhile ends the
// launcher at once; `set` holds them, blocked in every thread (main), so that sigtimedwait takes them here.
// refused: the library is there but cannot be used.
static FftStep measure_fft(const std::string& bin, const std::vector<std::string>& engine_args, const sigset_t& set) {
    const std::string wisdom = wisdom_argument(engine_args);
    if (wisdom == "off") return FftStep::done;
    const std::string path = bin + "/libscmfft.so";
    if (access(path.c_str(), R_OK) != 0) return FftStep::done;
    void* lib = dlopen(path.c_str(), RTLD_NOW | RTLD_LOCAL);  // left loaded: the launcher runs on
    if (lib == nullptr) {
        const char* e = dlerror();
        say("The FFT library bin/libscmfft.so could not be loaded (%s): nothing is measured.", e != nullptr ? e : "");
        return FftStep::refused;
    }
    FftFunctions fn;
    const std::string why = take_fft_functions([lib](const char* name) { return dlsym(lib, name); }, &fn);
    if (!why.empty()) {
        say("The FFT library bin/libscmfft.so is refused, as %s: nothing is measured, and the engine and the gateway "
            "do not start with it either; unpack the package anew.", why.c_str());
        return FftStep::refused;
    }
    return measure_with(fn, wisdom, [&set](std::atomic<bool>& finished) {
        while (!finished.load()) {
            timespec wait = {0, 50 * 1000 * 1000};
            const int sig = sigtimedwait(&set, nullptr, &wait);
            if (sig == SIGINT || sig == SIGTERM || sig == SIGQUIT) return true;
        }
        return false;
    });
}

// Linux: the engine's parent process, from /proc/PID/stat, runs the program soundcardlab (/proc/PPID/exe). A launcher's
// engine does not outlive its launcher (PR_SET_PDEATHSIG in start), and an engine whose parent ended is handed to init
// or a subreaper, which is not a launcher.
static bool started_by_launcher(uint32_t pid) {
    char path[64];
    std::snprintf(path, sizeof(path), "/proc/%u/stat", static_cast<unsigned>(pid));
    FILE* f = std::fopen(path, "r");
    if (f == nullptr) return false;
    char text[1024];
    const size_t n = std::fread(text, 1, sizeof(text) - 1, f);
    std::fclose(f);
    text[n] = 0;
    const char* name_end = std::strrchr(text, ')');  // the program's name, in parentheses, may hold either
    char state = 0;
    long parent = 0;
    if (name_end == nullptr || std::sscanf(name_end + 1, " %c %ld", &state, &parent) != 2 || parent <= 1)
        return false;
    std::snprintf(path, sizeof(path), "/proc/%ld/exe", parent);
    char exe[4096];
    const ssize_t m = readlink(path, exe, sizeof(exe) - 1);
    if (m <= 0) return false;
    std::string program(exe, static_cast<size_t>(m));
    const std::string replaced = " (deleted)";  // the program's file replaced while it runs
    if (program.size() > replaced.size() &&
        program.compare(program.size() - replaced.size(), replaced.size(), replaced) == 0)
        program.resize(program.size() - replaced.size());
    const size_t slash = program.find_last_of('/');
    return program.substr(slash == std::string::npos ? 0 : slash + 1) == "soundcardlab";
}

static bool page_answers(const std::string& host, int port) {
    addrinfo hints = {}, *res = nullptr;
    hints.ai_socktype = SOCK_STREAM;
    char ports[16];
    std::snprintf(ports, sizeof(ports), "%d", port);
    const std::string bare = listen_address::bare(host);  // getaddrinfo takes no brackets
    if (getaddrinfo(bare.c_str(), ports, &hints, &res) != 0 || res == nullptr) return false;
    const int s = socket(res->ai_family, res->ai_socktype, res->ai_protocol);
    const bool ok = s >= 0 && connect(s, res->ai_addr, res->ai_addrlen) == 0;
    if (s >= 0) close(s);
    freeaddrinfo(res);
    return ok;
}

static bool env_set(const char* name) {
    const char* v = std::getenv(name);
    return v != nullptr && v[0] != '\0';
}

// Whether an executable of this name lies in a folder of PATH, as execlp looks for it (glibc's default path when
// PATH is not set).
static bool on_path(const char* name) {
    const char* path = std::getenv("PATH");
    const std::string folders = path != nullptr ? path : "/bin:/usr/bin";
    size_t from = 0;
    for (;;) {
        const size_t to = folders.find(':', from);
        std::string folder = folders.substr(from, to == std::string::npos ? std::string::npos : to - from);
        if (folder.empty()) folder = ".";
        if (access((folder + "/" + name).c_str(), X_OK) == 0) return true;
        if (to == std::string::npos) return false;
        from = to + 1;
    }
}

// The page is opened in the default browser through xdg-open only when the launcher runs in a desktop session, one
// whose programs have DISPLAY (X11) or WAYLAND_DISPLAY (Wayland) set, as start.sh does (framework_plan.md,
// Section 141, case A): started over SSH, by cron or as a service, it opens nothing and says where the page is. Without
// xdg-open it says so too (package xdg-utils).
static void open_browser(const std::string& url) {
    if (!env_set("DISPLAY") && !env_set("WAYLAND_DISPLAY")) {
        say("No desktop session here (neither DISPLAY nor WAYLAND_DISPLAY is set): open %s in a browser.",
            url.c_str());
        return;
    }
    if (!on_path("xdg-open")) {
        say("xdg-open was not found (package xdg-utils), so the page is not opened: open %s in a browser.",
            url.c_str());
        return;
    }
    pid_t pid = fork();
    if (pid == 0) {
        const int null = open("/dev/null", O_RDWR);
        if (null >= 0) {
            dup2(null, 0);  // a browser in text mode cannot take the terminal's input
            dup2(null, 1);
            dup2(null, 2);
        }
        setsid();  // the browser is not one of the programs the launcher stops
        execlp("xdg-open", "xdg-open", url.c_str(), static_cast<char*>(nullptr));
        _exit(127);
    }
}

static const char* signal_name(int sig) {
    switch (sig) {
        case SIGINT: return "Ctrl+C";
        case SIGTERM: return "SIGTERM";
        case SIGQUIT: return "SIGQUIT";
        default: return "a signal";
    }
}

// After its engine starts (framework_plan.md, Section 161, case A): 1 once the engine has taken its instance's lock,
// its first step; 3 when it ended with exit code 3, the lock being held by an engine that another launcher started at
// the same moment; -1 when it ended otherwise (*code its exit code); 0 when neither came within kClaimSeconds. The
// stop signals stay blocked meanwhile and are taken by the loop afterwards.
static int wait_claim(pid_t engine, unsigned instance, int* code) {
    for (int i = 0; i < kClaimSeconds * 100; ++i) {
        if (engine_dir_claimed_by(instance, static_cast<uint32_t>(engine))) return 1;
        int status = 0;
        if (waitpid(engine, &status, WNOHANG) == engine) {
            *code = WIFEXITED(status) ? WEXITSTATUS(status) : 128 + WTERMSIG(status);
            return *code == 3 ? 3 : -1;
        }
        usleep(10 * 1000);
    }
    return 0;
}

int main(int argc, char** argv) {
    Options o;
    const int parsed = parse(argc, argv, &o);
    if (parsed >= 0) return parsed;
    std::signal(SIGPIPE, SIG_IGN);  // a closed terminal must not end the launcher while it stops its programs
    // A hang-up (the terminal closed, the SSH session ended) leaves the instrument running: ignored here and, as the
    // engine and the gateway inherit it, in both programs. Their lines then go to a terminal that is gone, which only
    // loses them; start the launcher with its output in a file to keep them (packaging/README-linux.txt).
    std::signal(SIGHUP, SIG_IGN);

    const std::string root = exe_folder();
    std::string bin = root + "/bin";
    if (!file_exists(bin + "/engine")) bin = root;  // a build folder: the programs beside the launcher
    const std::string engine_exe = bin + "/engine", gateway_exe = bin + "/gateway";
    for (const std::string& exe : {engine_exe, gateway_exe}) {
        if (!file_exists(exe)) {
            std::printf("[launcher] %s was not found: the package is incomplete.\n", exe.c_str());
            return 1;
        }
    }

    // The signals are taken by sigtimedwait in the loop below, not by handlers.
    sigset_t set, old_mask;
    sigemptyset(&set);
    for (int s : {SIGINT, SIGTERM, SIGQUIT, SIGCHLD}) sigaddset(&set, s);
    sigprocmask(SIG_BLOCK, &set, &old_mask);
    if (o.measure_fft) return measure_fft(bin, o.engine_args, set) == FftStep::refused ? 1 : 0;

    pid_t engine = -1, gateway = -1;
    uint32_t other = 0;  // an engine started by hand that this launcher uses (pick_instance)
    unsigned instance = 0;
    std::string k;
    bool fft_measured = false;  // once, before the first engine this launcher starts
    // The pick, the engine's start and the wait for its lock, again from the pick when the engine ends with code 3: the
    // instance was taken by an engine that another launcher started at the same moment (framework_plan.md, Section
    // 161, case A). The gateway starts only once the engine holds the lock, so that nothing else has to be stopped.
    for (int tries = 0;; ++tries) {
        other = 0;
        instance = pick_instance(static_cast<unsigned>(o.port_tries), &other);
        if (instance == 0) {
            say("Every instance from 1 to %s has an engine that another launcher started or one still starting, so "
                "nothing is started (--port-tries sets how many copies may run).",
                std::to_string(o.port_tries).c_str());
            return 1;
        }
        k = std::to_string(instance);
        if (other != 0) {
            say("An engine started by hand already runs as instance %s (process %s); the gateway uses it and it is "
                "left running.", k.c_str(), std::to_string(other).c_str());
            break;
        }
        if (instance > 1) say("Instance %s: other copies of the program run on this computer.", k.c_str());
        if (!fft_measured) {
            measure_fft(bin, o.engine_args, set);  // a stop while it measures ends the launcher there
            fft_measured = true;
        }
        std::vector<std::string> args;
        if (o.shared) {
            args.push_back("--capture-shared");
            args.push_back("--render-shared");
        }
        if (instance > 1) {
            args.push_back("--instance");
            args.push_back(k);
        }
        for (const std::string& a : o.engine_args) args.push_back(a);
        engine = start(engine_exe, args, old_mask);
        int code = 0;
        const int claim = engine > 0 ? wait_claim(engine, instance, &code) : 1;
        if (claim == 3 && tries + 1 < o.port_tries) {
            say("Instance %s was taken by an engine started at the same moment; the next one is tried.", k.c_str());
            engine = -1;
            continue;
        }
        if (claim == 3 || claim == -1) {  // the engine ended at its start
            say("The engine has stopped (exit code %s).", std::to_string(code).c_str());
            return code;
        }
        break;
    }
    std::vector<std::string> gargs = {"--port", std::to_string(o.port), "--port-tries", std::to_string(o.port_tries),
                                      "--host", o.host};
    if (instance > 1) {
        gargs.push_back("--instance");
        gargs.push_back(k);
    }
    if (o.ipv6) gargs.push_back("--ipv6");
    if (o.no_mdns) gargs.push_back("--no-mdns");
    if (!o.mdns_name.empty()) {
        gargs.push_back("--mdns-name");
        gargs.push_back(o.mdns_name);
    }
    if (dir_exists(root + "/web")) {
        gargs.push_back("--web");
        gargs.push_back(root + "/web");
    }
    gateway = start(gateway_exe, gargs, old_mask);

    bool stopping = false, told = false;
    int code = 0;
    time_t page_deadline = time(nullptr) + kBrowserSeconds, stop_deadline = 0;
    bool page_done = false;
    for (;;) {
        // reap the programs that ended
        int status = 0;
        pid_t p;
        while ((p = waitpid(-1, &status, WNOHANG)) > 0) {
            const bool is_engine = p == engine;
            if (p != engine && p != gateway) continue;  // the browser's opener
            const int c = WIFEXITED(status) ? WEXITSTATUS(status) : 128 + WTERMSIG(status);
            if (is_engine) engine = -1;
            else gateway = -1;
            if (!stopping) {
                code = c;
                const bool other_ours = is_engine ? gateway > 0 : engine > 0;
                say(other_ours ? "The %s has stopped (exit code %s); stopping the other program too."
                               : "The %s has stopped (exit code %s).",
                    is_engine ? "engine" : "gateway", std::to_string(c).c_str());
                stopping = true;
            }
        }
        if (engine < 0 && gateway < 0) break;
        if (stopping && !told) {  // ask the programs still running to stop, as on Ctrl+C
            if (engine > 0) kill(engine, SIGINT);
            if (gateway > 0) kill(gateway, SIGINT);
            told = true;
            stop_deadline = time(nullptr) + kStopSeconds;
        }
        if (stopping && time(nullptr) >= stop_deadline) {
            for (pid_t q : {gateway, engine}) {
                if (q > 0) {
                    say("The %s did not stop within %s s; it is ended.", q == engine ? "engine" : "gateway",
                        std::to_string(kStopSeconds).c_str());
                    kill(q, SIGKILL);
                }
            }
            stop_deadline = time(nullptr) + 3600;  // reaped above on the next turns
        }
        // The page is named, and opened unless asked not to, once this gateway holds a port of its range and answers
        // there (at most kBrowserSeconds): another program on a taken port answers a connection too (Section 38.10),
        // and the gateway takes the first free port from --port (Section 148.3).
        if (!page_done && !stopping) {
            const int port = gateway > 0 ? gateway_port(static_cast<uint32_t>(gateway), o) : 0;
            if (port != 0 && page_answers(page_host(o), port)) {
                page_done = true;
                const std::string url = "http://" + page_host(o) + ":" + std::to_string(port) + "/";
                const std::string named = instance > 1 ? url + "  (instance " + k + ")" : url;
                if (o.browser) open_browser(url);
                say("Page: %s  (Ctrl+C, or Shut down in the page's Settings, stops the gateway and the engine; "
                    "closing the terminal does not.)", named.c_str());
            } else if (time(nullptr) >= page_deadline) {
                page_done = true;
            }
        }
        timespec wait = {0, 200 * 1000 * 1000};
        const int sig = sigtimedwait(&set, nullptr, &wait);
        if (sig > 0 && sig != SIGCHLD && !stopping) {
            say("Stopping the gateway and the engine (%s).", signal_name(sig));
            stopping = true;
        }
    }
    return code;
}
#endif
