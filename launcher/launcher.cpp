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
// An engine that already runs (started elsewhere) is found through its directory mapping, used as it is and left
// running, as start.ps1 does.

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include "../gateway/src/listen_address.h"  // --host and --ipv6 read as the gateway reads them
#include "engine_dir.h"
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
#else
#include <arpa/inet.h>
#include <cerrno>
#include <csignal>
#include <ctime>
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

struct Options {
    int port = 8765;
    std::string host = "0.0.0.0";  // every network interface; --local-only: this computer only (interfaces.md, 8.9)
    bool ipv6 = false;             // --ipv6: IPv6 as well, opt-in (listen_address.h)
    bool no_mdns = false;          // --no-mdns: no announcement by mDNS (the gateway's; framework_plan.md, Section 112)
    std::string mdns_name;         // --mdns-name: the gateway's instance name, empty for its default
    bool shared = false;
    bool browser = true;
    std::vector<std::string> engine_args;
};

static void say(const char* fmt, const char* a = "", const char* b = "") {
    std::printf("[launcher] ");
    std::printf(fmt, a, b);
    std::printf("\n");
    std::fflush(stdout);
}

#ifdef _WIN32
static const char* const kNoBrowserHelp = "  --no-browser      do not open the page\n";
#else
static const char* const kNoBrowserHelp =  // Linux: opened only in a desktop session (framework_plan.md, Section 141)
    "  --no-browser      do not open the page; it is opened only in a desktop session (DISPLAY or\n"
    "                    WAYLAND_DISPLAY set), and elsewhere the launcher prints its address\n";
#endif

static void usage() {
    std::printf(
        "Starts soundcardlab, the sound-card measurement program: the engine and the gateway from bin/, and the page\n"
        "in the default browser. Ctrl+C, or Shut down in the pages' Settings, stops both; so does closing this\n"
        "window on Windows, while on Linux closing the terminal or ending the SSH session leaves both running.\n\n"
        "usage: soundcardlab [--port 8765] [--local-only | --host 0.0.0.0] [--ipv6] [--shared] [--no-browser]\n"
        "                    [--no-mdns] [--mdns-name NAME] [--engine-arg ARG ...]\n\n"
        "  --port N          the gateway's port; the page is http://127.0.0.1:N/ on this computer\n"
        "  --local-only      the page on this computer only (--host 127.0.0.1); by default every device on this\n"
        "                    computer's networks can open it and control the instrument, without a password\n"
        "  --host H          the address the gateway listens on (0.0.0.0, the default: every network interface);\n"
        "                    an IPv6 address listens on IPv6, :: on every interface over IPv6 and IPv4\n"
        "  --ipv6            IPv6 as well as IPv4 (the gateway listens on IPv4 alone without it): every interface,\n"
        "                    or with --local-only also http://[::1]:N/\n"
        "  --no-mdns         no announcement on the network; by default the gateway announces itself by mDNS as\n"
        "                    \"soundcardlab on HOST\", so that http://HOST.local:N/ opens the page\n"
        "  --mdns-name NAME  the name it announces instead (at most 63 bytes, no dot or backslash)\n"
        "  --shared          the input and the output in shared mode, so that other programs keep using them\n");
    std::printf("%s", kNoBrowserHelp);
    std::printf(
        "  --engine-arg ARG  one more option for the engine (repeat it; `bin/engine --help` lists them)\n"
        "  --version         the version of this package\n");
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

// The process id of an engine that already runs, or 0: its directory mapping names it (interfaces.md, Section 3).
static uint32_t running_engine() {
    SharedMapping m = {};
    char err[160];
    if (!shm_open_existing(&m, engine_dir_name(), err, sizeof(err))) return 0;
    uint32_t pid = 0;
    if (m.bytes >= sizeof(EngineDirectory)) {
        const EngineDirectory* d = static_cast<const EngineDirectory*>(m.base);
        if (std::memcmp(d->magic, kMagicDirectory, sizeof(kMagicDirectory)) == 0) pid = d->engine_pid;
    }
    shm_close(&m);
    return pid != 0 && plat_process_alive(pid) ? pid : 0;
}

// The host in the page's address: the host the gateway listens on, an IPv6 one in brackets, or 127.0.0.1 for every
// interface (listen_address.h, url_host).
static std::string page_host(const Options& o) { return listen_address::url_host(o.host); }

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

// fft_wisdom, in a build with FFTW: measures the FFT lengths not yet measured on this computer into the wisdom file
// that the engine and the gateway read, and ends at once when all are there (framework_plan.md, Section 98). Run before
// the engine, in this console, with the engine's --fftw-wisdom FILE if its arguments name one (off: not run).
static void run_fft_wisdom(const std::wstring& bin, const std::vector<std::string>& engine_args, HANDLE job) {
    const std::wstring exe = bin + L"\\fft_wisdom.exe";
    if (!file_exists(exe)) return;
    std::vector<std::wstring> args;
    for (size_t i = 0; i + 1 < engine_args.size(); ++i) {
        if (engine_args[i] != "--fftw-wisdom") continue;
        if (engine_args[i + 1] == "off") return;
        args = {L"--fftw-wisdom", wide(engine_args[i + 1])};
    }
    HANDLE h = start(exe, args, job);
    if (h == nullptr) {
        say("fft_wisdom could not be started (Windows error %s); the engine and the gateway estimate the FFT plans that "
            "the wisdom file lacks.", std::to_string(GetLastError()).c_str());
        return;
    }
    HANDLE both[2] = {h, g_stop_event};
    WaitForMultipleObjects(2, both, FALSE, INFINITE);  // Ctrl+C reaches it too, in this console
    CloseHandle(h);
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
    const uint32_t other = running_engine();
    if (other != 0) {
        char pid[16];
        std::snprintf(pid, sizeof(pid), "%u", other);
        say("An engine already runs (process %s); the gateway uses it and it is left running.", pid);
    } else {
        run_fft_wisdom(bin, o.engine_args, job);
        if (WaitForSingleObject(g_stop_event, 0) == WAIT_OBJECT_0) return 0;  // stopped while it measured
        std::vector<std::wstring> args;
        if (o.shared) {
            args.push_back(L"--capture-shared");
            args.push_back(L"--render-shared");
        }
        for (const std::string& a : o.engine_args) args.push_back(wide(a));
        engine = start(engine_exe, args, job);
        if (engine == nullptr) {
            say("the engine could not be started (Windows error %s).", std::to_string(GetLastError()).c_str());
            return 1;
        }
    }

    std::vector<std::wstring> gargs = {L"--port", std::to_wstring(o.port), L"--host", wide(o.host)};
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

    const std::string url = "http://" + page_host(o) + ":" + std::to_string(o.port) + "/";
    if (gateway != nullptr) {
        // The page is named, and opened unless asked not to, once this gateway holds the port and answers there (at
        // most kBrowserSeconds): another program on a taken port answers a connection too (Section 38.10).
        bool up = false;
        const DWORD gateway_pid = GetProcessId(gateway);
        for (int i = 0; i < kBrowserSeconds * 10 && !up; ++i) {
            if (WaitForSingleObject(gateway, 0) == WAIT_OBJECT_0) break;
            if (WaitForSingleObject(g_stop_event, 0) == WAIT_OBJECT_0) break;
            up = port_listener_owned_by(gateway_pid, o.port) && page_answers(page_host(o), o.port);
            if (!up) Sleep(100);
        }
        if (up && o.browser) ShellExecuteW(nullptr, L"open", wide(url).c_str(), nullptr, nullptr, SW_SHOWNORMAL);
        if (up) say("Page: %s  (Ctrl+C, closing this window or Shut down in the page's Settings stops the gateway and "
                    "the engine.)", url.c_str());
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

// fft_wisdom, in a build with FFTW: measures the FFT lengths not yet measured on this computer into the wisdom file
// that the engine and the gateway read, and ends at once when all are there (framework_plan.md, Section 98). Run before
// the engine, with the engine's --fftw-wisdom FILE if its arguments name one (off: not run). False when a stop signal
// came while it ran: it is ended, and nothing is started.
static bool run_fft_wisdom(const std::string& bin, const std::vector<std::string>& engine_args, const sigset_t& set,
                           const sigset_t& old_mask) {
    const std::string exe = bin + "/fft_wisdom";
    if (!file_exists(exe)) return true;
    std::vector<std::string> args;
    for (size_t i = 0; i + 1 < engine_args.size(); ++i) {
        if (engine_args[i] != "--fftw-wisdom") continue;
        if (engine_args[i + 1] == "off") return true;
        args = {"--fftw-wisdom", engine_args[i + 1]};
    }
    const pid_t p = start(exe, args, old_mask);
    if (p < 0) {
        say("fft_wisdom could not be started (%s); the engine and the gateway estimate the FFT plans that the wisdom "
            "file lacks.", std::strerror(errno));
        return true;
    }
    for (;;) {
        int st = 0;
        if (waitpid(p, &st, WNOHANG) == p) return true;
        timespec wait = {0, 200000000};
        const int sig = sigtimedwait(&set, nullptr, &wait);
        if (sig == SIGINT || sig == SIGTERM || sig == SIGQUIT) {
            kill(p, SIGTERM);
            waitpid(p, &st, 0);
            return false;
        }
    }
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

    pid_t engine = -1, gateway = -1;
    const uint32_t other = running_engine();
    if (other != 0) {
        say("An engine already runs (process %s); the gateway uses it and it is left running.",
            std::to_string(other).c_str());
    } else {
        if (!run_fft_wisdom(bin, o.engine_args, set, old_mask)) return 0;  // stopped while it measured
        std::vector<std::string> args;
        if (o.shared) {
            args.push_back("--capture-shared");
            args.push_back("--render-shared");
        }
        for (const std::string& a : o.engine_args) args.push_back(a);
        engine = start(engine_exe, args, old_mask);
    }
    std::vector<std::string> gargs = {"--port", std::to_string(o.port), "--host", o.host};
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

    const std::string url = "http://" + page_host(o) + ":" + std::to_string(o.port) + "/";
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
        // The page is named, and opened unless asked not to, once this gateway holds the port and answers there (at
        // most kBrowserSeconds): another program on a taken port answers a connection too (Section 38.10).
        if (!page_done && !stopping) {
            if (gateway > 0 && port_listener_owned_by(static_cast<uint32_t>(gateway), o.port) &&
                page_answers(page_host(o), o.port)) {
                page_done = true;
                if (o.browser) open_browser(url);
                say("Page: %s  (Ctrl+C, or Shut down in the page's Settings, stops the gateway and the engine; "
                    "closing the terminal does not.)", url.c_str());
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
