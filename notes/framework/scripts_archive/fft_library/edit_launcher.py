import sys, os
root = sys.argv[1]


def edit(rel, reps):
    p = os.path.join(root, rel)
    s = open(p, encoding="utf-8", newline="").read()
    crlf = "\r\n" in s
    s = s.replace("\r\n", "\n")
    assert "\r" not in s
    for a, b in reps:
        assert s.count(a) == 1, (rel, a[:80])
        s = s.replace(a, b)
    open(p, "w", encoding="utf-8", newline="").write(s.replace("\n", "\r\n") if crlf else s)
    for i, line in enumerate(s.split("\n"), 1):
        if len(line) > 120:
            print(rel, "long", i, len(line))


COMMON = r'''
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
'''

WIN_OLD = r'''// fft_wisdom, in a build with FFTW: measures the FFT lengths not yet measured on this computer into the wisdom file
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
'''

WIN_NEW = r'''// Windows: TerminateProcess, which runs nothing more in the process. ExitProcess would first end the measuring thread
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
    HMODULE lib = LoadLibraryExW(path.c_str(), nullptr, LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32);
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
'''

LIN_OLD = r'''// fft_wisdom, in a build with FFTW: measures the FFT lengths not yet measured on this computer into the wisdom file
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
'''

LIN_NEW = r'''// Linux: _exit, which runs no exit handlers and no destructors, neither the launcher's nor the FFT library's, so that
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
'''

edit("launcher/launcher.cpp", [
    # includes
    ("#include <cstdio>\n#include <cstdlib>\n#include <cstring>\n#include <string>\n#include <vector>\n",
     "#include <atomic>\n#include <cstdio>\n#include <cstdlib>\n#include <cstring>\n#include <string>\n#include <thread>\n"
     "#include <vector>\n"),
    ("#include \"engine_dir.h\"\n#include \"platform.h\"\n#include \"shm.h\"\n",
     "#include \"engine_dir.h\"\n"
     "#include \"fft.h\"  // the FFT library's functions, which the launcher takes from the library itself (measure_fft)\n"
     "#include \"platform.h\"\n#include \"shm.h\"\n"),
    ("#include <cerrno>\n#include <csignal>\n#include <ctime>\n#include <fcntl.h>\n",
     "#include <cerrno>\n#include <csignal>\n#include <ctime>\n#include <dlfcn.h>\n#include <fcntl.h>\n"),
    # the option
    ("    bool browser = true;\n    std::vector<std::string> engine_args;\n};\n",
     "    bool browser = true;\n"
     "    bool measure_fft = false;  // --measure-fft: the FFT plans measured, nothing started (the package checks)\n"
     "    std::vector<std::string> engine_args;\n};\n"),
    ("        \"  --engine-arg ARG  one more option for the engine (repeat it; `bin/engine --help` lists them)\\n\"\n",
     "        \"  --engine-arg ARG  one more option for the engine (repeat it; `bin/engine --help` lists them)\\n\"\n"
     "        \"  --measure-fft     measure the FFT plans this computer lacks, as each start does before the engine\\n\"\n"
     "        \"                    starts, and end without starting anything\\n\"\n"),
    ("        } else if (a == \"--engine-arg\" && i + 1 < argc) {\n",
     "        } else if (a == \"--measure-fft\") {\n"
     "            o->measure_fft = true;\n"
     "        } else if (a == \"--engine-arg\" && i + 1 < argc) {\n"),
    # the common part, after page_host
    ("static std::string page_host(const Options& o) { return listen_address::url_host(o.host); }\n",
     "static std::string page_host(const Options& o) { return listen_address::url_host(o.host); }\n" + COMMON),
    (WIN_OLD, WIN_NEW),
    (LIN_OLD, LIN_NEW),
    # Windows main
    ("    const std::wstring engine_exe = bin + L\"\\\\engine.exe\", gateway_exe = bin + L\"\\\\gateway.exe\";\n"
     "    for (const std::wstring& exe : {engine_exe, gateway_exe}) {\n",
     "    if (o.measure_fft) return measure_fft(bin, o.engine_args) == FftStep::refused ? 1 : 0;\n"
     "    const std::wstring engine_exe = bin + L\"\\\\engine.exe\", gateway_exe = bin + L\"\\\\gateway.exe\";\n"
     "    for (const std::wstring& exe : {engine_exe, gateway_exe}) {\n"),
    ("    HANDLE engine = nullptr;\n    uint32_t other = 0;  // an engine started by hand that this launcher uses (pick_instance)\n"
     "    unsigned instance = 0;\n    std::wstring k;\n",
     "    HANDLE engine = nullptr;\n    uint32_t other = 0;  // an engine started by hand that this launcher uses (pick_instance)\n"
     "    unsigned instance = 0;\n    std::wstring k;\n"
     "    bool fft_measured = false;  // once, before the first engine this launcher starts\n"),
    ("        run_fft_wisdom(bin, o.engine_args, job);\n"
     "        if (WaitForSingleObject(g_stop_event, 0) == WAIT_OBJECT_0) return 0;  // stopped while it measured\n",
     "        if (!fft_measured) {\n"
     "            measure_fft(bin, o.engine_args);  // a stop while it measures ends the launcher there\n"
     "            fft_measured = true;\n"
     "        }\n"
     "        if (WaitForSingleObject(g_stop_event, 0) == WAIT_OBJECT_0) return 0;  // stopped before the engine started\n"),
    # Linux main
    ("    sigprocmask(SIG_BLOCK, &set, &old_mask);\n\n    pid_t engine = -1, gateway = -1;\n",
     "    sigprocmask(SIG_BLOCK, &set, &old_mask);\n"
     "    if (o.measure_fft) return measure_fft(bin, o.engine_args, set) == FftStep::refused ? 1 : 0;\n"
     "\n    pid_t engine = -1, gateway = -1;\n"),
    ("    unsigned instance = 0;\n    std::string k;\n",
     "    unsigned instance = 0;\n    std::string k;\n"
     "    bool fft_measured = false;  // once, before the first engine this launcher starts\n"),
    ("        if (!run_fft_wisdom(bin, o.engine_args, set, old_mask)) return 0;  // stopped while it measured\n",
     "        if (!fft_measured) {\n"
     "            measure_fft(bin, o.engine_args, set);  // a stop while it measures ends the launcher there\n"
     "            fft_measured = true;\n"
     "        }\n"),
])

edit("launcher/CMakeLists.txt", [
    ("if(WIN32)\n    # iphlpapi: the listening sockets and their owners (port_owner.h)\n"
     "    target_link_libraries(launcher PRIVATE ws2_32 shell32 iphlpapi)\nendif()",
     "if(WIN32)\n    # iphlpapi: the listening sockets and their owners (port_owner.h)\n"
     "    target_link_libraries(launcher PRIVATE ws2_32 shell32 iphlpapi)\n"
     "else()\n"
     "    # dlopen, for the FFT library that the launcher measures FFTW's plans with (launcher.cpp, measure_fft): in libdl\n"
     "    # with glibc before 2.34, in libc since\n"
     "    target_link_libraries(launcher PRIVATE ${CMAKE_DL_LIBS})\n"
     "endif()"),
])
print("ok")
