"""The launcher (Windows and Linux), start.ps1 and start.sh run fft_wisdom before they start the engine, in a build
with FFTW, where it lies beside the engine (framework_plan.md, Section 98): it measures the FFT lengths not yet
measured on this computer into the wisdom file the engine and the gateway read, and ends at once when all are there.
Not run when an engine already runs, nor with the engine's --fftw-wisdom off; with the engine's --fftw-wisdom FILE it
measures into that file. A stop during it ends it and starts nothing. Run from the repository's root."""
import pathlib


def edit(path, pairs):
    p = pathlib.Path(path)
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            raise SystemExit(f"{path}: found {s.count(old)} times:\n{old[:300]}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(path, len(pairs), "edits")


edit("launcher/launcher.cpp", [
    # Windows: the helper, after start()
    ("""static bool page_answers(const std::string& host, int port) {
    addrinfo hints = {}, *res = nullptr;
    hints.ai_socktype = SOCK_STREAM;
    char ports[16];
    std::snprintf(ports, sizeof(ports), "%d", port);
    const std::string bare = listen_address::bare(host);  // getaddrinfo takes no brackets
    if (getaddrinfo(bare.c_str(), ports, &hints, &res) != 0 || res == nullptr) return false;
    SOCKET s = socket(res->ai_family, res->ai_socktype, res->ai_protocol);
""",
     """// fft_wisdom, in a build with FFTW: measures the FFT lengths not yet measured on this computer into the wisdom file
// that the engine and the gateway read, and ends at once when all are there (framework_plan.md, Section 98). Run before
// the engine, in this console, with the engine's --fftw-wisdom FILE if its arguments name one (off: not run).
static void run_fft_wisdom(const std::wstring& bin, const std::vector<std::string>& engine_args, HANDLE job) {
    const std::wstring exe = bin + L"\\\\fft_wisdom.exe";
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
"""),
    ("""        say("An engine already runs (process %s); the gateway uses it and it is left running.", pid);
    } else {
        std::vector<std::wstring> args;
""",
     """        say("An engine already runs (process %s); the gateway uses it and it is left running.", pid);
    } else {
        run_fft_wisdom(bin, o.engine_args, job);
        if (WaitForSingleObject(g_stop_event, 0) == WAIT_OBJECT_0) return 0;  // stopped while it measured
        std::vector<std::wstring> args;
"""),
    # Linux: the helper, after start()
    ("""    execv(exe.c_str(), argv.data());
    std::fprintf(stderr, "[launcher] %s could not be started: %s\\n", exe.c_str(), std::strerror(errno));
    _exit(127);
}
""",
     """    execv(exe.c_str(), argv.data());
    std::fprintf(stderr, "[launcher] %s could not be started: %s\\n", exe.c_str(), std::strerror(errno));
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
"""),
    ("""        say("An engine already runs (process %s); the gateway uses it and it is left running.",
            std::to_string(other).c_str());
    } else {
        std::vector<std::string> args;
""",
     """        say("An engine already runs (process %s); the gateway uses it and it is left running.",
            std::to_string(other).c_str());
    } else {
        if (!run_fft_wisdom(bin, o.engine_args, set, old_mask)) return 0;  // stopped while it measured
        std::vector<std::string> args;
"""),
])

edit("start.ps1", [
    ("""$engine = $null
$other = Get-Process -Name engine -ErrorAction SilentlyContinue | Select-Object -First 1
""",
     """$engine = $null
$other = Get-Process -Name engine -ErrorAction SilentlyContinue | Select-Object -First 1
# fft_wisdom, in a build with FFTW: measures the FFT lengths not yet measured on this computer, once, into the wisdom
# file the engine and the gateway read, and ends at once when all are there (notes/framework/framework_plan.md, Section
# 98); with the engine's --fftw-wisdom FILE into that file, with off not at all.
$wisdomExe = Join-Path (Split-Path $engineExe) "fft_wisdom.exe"
if (-not $other -and (Test-Path $wisdomExe)) {
    $wisdomArgs = @()
    $i = [Array]::IndexOf([string[]]$EngineArgs, "--fftw-wisdom")
    if ($i -ge 0 -and $i + 1 -lt $EngineArgs.Count) { $wisdomArgs = @("--fftw-wisdom", $EngineArgs[$i + 1]) }
    if ($wisdomArgs.Count -eq 0 -or $wisdomArgs[1] -ne "off") { & $wisdomExe @wisdomArgs }
}
"""),
])

edit("start.sh", [
    ("""    set --
    if [ "$shared" -eq 1 ]; then set -- --capture-shared --render-shared; fi
""",
     """    # fft_wisdom, in a build with FFTW: measures the FFT lengths not yet measured on this computer, once, into the
    # wisdom file the engine and the gateway read, and ends at once when all are there (notes/framework/
    # framework_plan.md, Section 98); with the engine's --fftw-wisdom FILE into that file, with off not at all.
    wisdom_tool=$(dirname "$engine")/fft_wisdom
    if [ -x "$wisdom_tool" ] && [ -z "$stop" ]; then
        wisdom_file=""
        prev=""
        old_ifs=$IFS
        IFS=$nl
        for a in $engine_args; do
            if [ "$prev" = "--fftw-wisdom" ]; then wisdom_file=$a; fi
            prev=$a
        done
        IFS=$old_ifs
        if [ -z "$wisdom_file" ]; then "$wisdom_tool"
        elif [ "$wisdom_file" != off ]; then "$wisdom_tool" --fftw-wisdom "$wisdom_file"
        fi
        if [ -n "$stop" ]; then
            say "stopped ($stop) while fft_wisdom measured; nothing was started."
            exit 0
        fi
    fi
    set --
    if [ "$shared" -eq 1 ]; then set -- --capture-shared --render-shared; fi
"""),
])
