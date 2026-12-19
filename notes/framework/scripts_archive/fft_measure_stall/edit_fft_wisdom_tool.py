"""FFTW's plans measured by a program of their own, fft_wisdom, never by the engine or the gateway while they run
(framework_plan.md, Section 98.6, the user's choice): fft_measure_lengths in fft.cpp measures each length the wisdom
lacks and says so on the console; a reused plan is planned from the wisdom (the file read again once when the wisdom
in memory lacks the length) and otherwise estimated, with a console line naming the length once; the gateway reads
the engine's wisdom file; fft_wisdom (engine/apps/fft_wisdom.cpp) is built only with FFTW and installed in a
package's bin/. Run from the repository's root."""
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


# ---- engine/src/fft.h ---------------------------------------------------------------------------------------------
edit("engine/src/fft.h", [
    ("""// FFTW chooses its algorithm by a planner. A plan made with fft_reald_create_reused, for a transform run segment after
// segment (the spectrum, the spectrogram), is measured: FFTW times the candidate algorithms on this computer and keeps
// the fastest. The first time a length is planned that takes about 0.1 s at a few thousand points and about 10 s at
// 524288 points; the result is kept in a wisdom file (fft_planning_configure), so that later runs plan the length at
// once. Every other plan is estimated: made at once from FFTW's model, and 1.5 to 2 times slower to run. Without
// fft_planning_configure every plan is estimated, so that the checks run quickly and give the same values every run.
// oneMKL has no planner to measure: its plans are made at once, and planning and wisdom do not apply to it.
""",
     """// FFTW chooses its algorithm by a planner, which can measure: time the candidate algorithms on this computer and keep
// the fastest, about 0.1 s at a few thousand points and 10 to 13 s at 524288. Only the program fft_wisdom measures
// (fft_measure_lengths), every length the pages offer, once per computer, into a wisdom file that the engine and the
// gateway read; the launcher and the start scripts run it before they start the engine (framework_plan.md,
// Section 98). While a program runs nothing is measured: a plan made with fft_reald_create_reused, for a transform run
// segment after segment (the spectrum, the spectrogram), is planned from the wisdom at once, and estimated when the
// wisdom lacks its length; every other plan is estimated, made at once from FFTW's model and 1.17 to 1.36 times slower
// to run (plan Table 149). Without fft_planning_configure every plan is estimated, so that the checks run quickly and
// give the same values every run. oneMKL has no planner to measure: its plans are made at once, and planning and
// wisdom do not apply to it.
"""),
    ("""FftRealD* fft_reald_create_reused(uint32_t n);  // measured when planning is configured: for one run many times
""",
     """FftRealD* fft_reald_create_reused(uint32_t n);  // from the wisdom when planning is configured: for many runs
"""),
    ("""// The process's planning, once at the start, before any plan: measure the reused plans and keep what was measured in
// the wisdom file `wisdom` (read now, written again after every newly measured length; null or empty: none kept), or
// estimate every plan (measure false). Without FFTW it does nothing. Returns false, with the reason in err, when the
// wisdom file exists but cannot be read; planning is then configured as asked, starting without wisdom.
bool fft_planning_configure(bool measure, const char* wisdom, char* err, unsigned errlen);
""",
     """// The process's planning, once at the start, before any plan: plan the reused plans from the wisdom file `wisdom`
// (read now, and again when a reused plan's length is missing from what was read; null or empty: none), which
// fft_measure_lengths fills, or estimate every plan (measure false). Without FFTW it does nothing. Returns false, with
// the reason in err, when the wisdom file exists but cannot be read; planning is then configured as asked, starting
// without wisdom.
bool fft_planning_configure(bool measure, const char* wisdom, char* err, unsigned errlen);

// The longest transform the pages offer, the gateway's spectrogram (frontend/web/index.html, `sg-nfft`, 1048576); the
// engine's spectrum goes to 524288 (kMaxNfft, engine_main.cpp).
constexpr uint32_t kFftLongestMeasured = 1048576;

// For fft_wisdom, after fft_planning_configure: measure each of the `count` lengths that the wisdom lacks, write the
// wisdom file after each, and say so on the console (a line before the first, a line per length with its time, a line
// at the end). Returns the lengths measured; nothing without FFTW, or when planning is not configured with a file.
unsigned fft_measure_lengths(const uint32_t* lengths, unsigned count);

// For the checks: whether a plan was planned from the wisdom (a measured plan), and the wisdom held in memory dropped,
// as in a program that has not read the file yet. Without FFTW: false, and nothing.
bool fft_reald_planned_from_wisdom(const FftRealD* f);
void fft_forget_wisdom();
"""),
    ("""// The default wisdom file of a program (`program`: "engine", "gateway"): fftw-wisdom.txt in soundcard-<program> under
// %LOCALAPPDATA% on Windows, or under $XDG_CACHE_HOME (else ~/.cache) on Linux; empty when neither folder is known.
""",
     """// The default wisdom file of a program (`program`: "engine", whose file fft_wisdom fills and the gateway reads too):
// fftw-wisdom.txt in soundcard-<program> under %LOCALAPPDATA% on Windows, or under $XDG_CACHE_HOME (else ~/.cache) on
// Linux; empty when neither folder is known.
"""),
    ("""// The double-precision backend, for the programs' start message, such as "FFTW 3.3.10 (sse2-avx2-avx2_128), reused
// plans measured", "oneMKL 2025.0.0, sequential" or "pocketfft".
""",
     """// The double-precision backend, for the programs' start message, such as "FFTW 3.3.10 (sse2-avx2-avx2_128), reused
// plans from the wisdom", "oneMKL 2025.0.0, sequential" or "pocketfft".
"""),
])

# ---- engine/src/fft.cpp ---------------------------------------------------------------------------------------------
edit("engine/src/fft.cpp", [
    ("""struct FftRealD {
    uint32_t n;
    fftw_plan fwd;                                   // r2c on arrays of alignment 0
""",
     """// The wisdom file read again (under g_planner): fft_wisdom may have measured a length since this program read it.
static bool import_wisdom() {
    if (g_wisdom.empty()) return false;
    FILE* f = open_utf8(g_wisdom, false);
    if (f == nullptr) return false;
    const int ok = fftw_import_wisdom_from_file(f);
    std::fclose(f);
    return ok != 0;
}

// The lengths a reused plan found missing from the wisdom, each said once (under g_planner).
static std::vector<uint32_t>* g_said_missing = new std::vector<uint32_t>;

struct FftRealD {
    uint32_t n;
    bool from_wisdom;                                // the forward plan came from the wisdom (a measured plan)
    fftw_plan fwd;                                   // r2c on arrays of alignment 0
"""),
    ("""    f->n = n;
    f->fwd = nullptr;
    double* x = fftw_alloc_real(n);
    fftw_complex* y = fftw_alloc_complex(n / 2 + 1);
    if (x != nullptr && y != nullptr) {
        std::lock_guard<std::mutex> lock(g_planner);
        const int len = static_cast<int>(n);
        if (reused && g_measure) {
            // Planning with FFTW_MEASURE overwrites x and y, which hold nothing yet. A length already in the wisdom is
            // planned from it at once; a new one is measured, and the wisdom written again.
            f->fwd = fftw_plan_dft_r2c_1d(len, x, y, FFTW_MEASURE | FFTW_PRESERVE_INPUT | FFTW_WISDOM_ONLY);
            if (f->fwd == nullptr) {
                std::printf("fft: measuring the fastest transform of %u points on this computer (once per length)\\n",
                            n);
                std::fflush(stdout);
                const auto t0 = std::chrono::steady_clock::now();
                f->fwd = fftw_plan_dft_r2c_1d(len, x, y, FFTW_MEASURE | FFTW_PRESERVE_INPUT);
                const double s = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
                std::printf("fft: %u points measured in %.2f s\\n", n, s);
                std::fflush(stdout);
                if (f->fwd != nullptr) save_wisdom();
            }
        } else {
            f->fwd = fftw_plan_dft_r2c_1d(len, x, y, FFTW_ESTIMATE | FFTW_PRESERVE_INPUT);
        }
    }
""",
     """    f->n = n;
    f->from_wisdom = false;
    f->fwd = nullptr;
    double* x = fftw_alloc_real(n);
    fftw_complex* y = fftw_alloc_complex(n / 2 + 1);
    if (x != nullptr && y != nullptr) {
        std::lock_guard<std::mutex> lock(g_planner);
        const int len = static_cast<int>(n);
        if (reused && g_measure) {
            // A length fft_wisdom measured is planned from the wisdom at once; the file is read again once if the
            // wisdom in memory lacks it. Nothing is measured here (framework_plan.md, Section 98): a length still
            // missing is estimated below, and said once on the console.
            const unsigned flags = FFTW_MEASURE | FFTW_PRESERVE_INPUT | FFTW_WISDOM_ONLY;
            f->fwd = fftw_plan_dft_r2c_1d(len, x, y, flags);
            if (f->fwd == nullptr && import_wisdom()) f->fwd = fftw_plan_dft_r2c_1d(len, x, y, flags);
            f->from_wisdom = f->fwd != nullptr;
            if (f->fwd == nullptr &&
                std::find(g_said_missing->begin(), g_said_missing->end(), n) == g_said_missing->end()) {
                g_said_missing->push_back(n);
                std::printf("fft: %u points are not in the wisdom file, so their plan is estimated (run fft_wisdom, "
                            "as the launcher and the start scripts do, to measure them)\\n", n);
                std::fflush(stdout);
            }
        }
        if (f->fwd == nullptr) f->fwd = fftw_plan_dft_r2c_1d(len, x, y, FFTW_ESTIMATE | FFTW_PRESERVE_INPUT);
    }
"""),
    ("""bool fft_planning_configure(bool measure, const char* wisdom, char* err, unsigned errlen) {
    std::lock_guard<std::mutex> lock(g_planner);
    g_measure = measure;
    g_wisdom = measure && wisdom != nullptr ? wisdom : "";
    std::snprintf(g_backend, sizeof(g_backend), "%s, reused plans %s", version_text().c_str(),
                  measure ? "measured" : "estimated");
""",
     """bool fft_planning_configure(bool measure, const char* wisdom, char* err, unsigned errlen) {
    std::lock_guard<std::mutex> lock(g_planner);
    g_measure = measure;
    g_wisdom = measure && wisdom != nullptr ? wisdom : "";
    std::snprintf(g_backend, sizeof(g_backend), "%s, reused plans %s", version_text().c_str(),
                  measure ? "from the wisdom" : "estimated");
"""),
    ("""        std::snprintf(err, errlen, "the FFT wisdom file %s could not be read; FFTW measures each length again",
                      g_wisdom.c_str());
    return false;
}
""",
     """        std::snprintf(err, errlen, "the FFT wisdom file %s could not be read: plans are estimated until fft_wisdom "
                      "measures the lengths again", g_wisdom.c_str());
    return false;
}

unsigned fft_measure_lengths(const uint32_t* lengths, unsigned count) {
    std::lock_guard<std::mutex> lock(g_planner);
    if (!g_measure || g_wisdom.empty()) return 0;
    unsigned measured = 0;
    double total = 0.0;
    for (unsigned i = 0; i < count; ++i) {
        const uint32_t n = lengths[i];
        if (n == 0 || n > 0x7FFFFFFFu) continue;
        double* x = fftw_alloc_real(n);
        fftw_complex* y = fftw_alloc_complex(n / 2 + 1);
        if (x == nullptr || y == nullptr) {
            fftw_free(x);
            fftw_free(y);
            continue;
        }
        // Planning with FFTW_MEASURE overwrites x and y, which hold nothing.
        const int len = static_cast<int>(n);
        fftw_plan p = fftw_plan_dft_r2c_1d(len, x, y, FFTW_MEASURE | FFTW_PRESERVE_INPUT | FFTW_WISDOM_ONLY);
        if (p == nullptr) {
            if (measured == 0)
                std::printf("fft: measuring the fastest transform of each FFT length not yet measured on this computer, "
                            "once, for the engine and the gateway; the first time takes about a minute (about 12 s at "
                            "524288 points alone), later runs end at once\\n");
            std::printf("fft: measuring %u points ...\\n", n);
            std::fflush(stdout);
            const auto t0 = std::chrono::steady_clock::now();
            p = fftw_plan_dft_r2c_1d(len, x, y, FFTW_MEASURE | FFTW_PRESERVE_INPUT);
            const double s = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
            total += s;
            std::printf("fft: %u points measured in %.2f s\\n", n, s);
            std::fflush(stdout);
            if (p != nullptr) {
                ++measured;
                save_wisdom();  // after each length, so that a run cut short keeps what it measured
            }
        }
        if (p != nullptr) fftw_destroy_plan(p);
        fftw_free(x);
        fftw_free(y);
    }
    if (measured > 0) {
        std::printf("fft: %u lengths measured in %.1f s and kept in %s, which the engine and the gateway read\\n",
                    measured, total, g_wisdom.c_str());
        std::fflush(stdout);
    }
    return measured;
}

bool fft_reald_planned_from_wisdom(const FftRealD* f) { return f != nullptr && f->from_wisdom; }

void fft_forget_wisdom() {
    std::lock_guard<std::mutex> lock(g_planner);
    fftw_forget_wisdom();
}
"""),
    ("""const char* fft_backend_text() {
    mkl_setup();
    return g_backend;
}
""",
     """const char* fft_backend_text() {
    mkl_setup();
    return g_backend;
}

unsigned fft_measure_lengths(const uint32_t*, unsigned) { return 0; }
bool fft_reald_planned_from_wisdom(const FftRealD*) { return false; }
void fft_forget_wisdom() {}
"""),
    ("""const char* fft_backend_text() { return "pocketfft"; }
#endif""",
     """const char* fft_backend_text() { return "pocketfft"; }

unsigned fft_measure_lengths(const uint32_t*, unsigned) { return 0; }
bool fft_reald_planned_from_wisdom(const FftRealD*) { return false; }
void fft_forget_wisdom() {}
#endif"""),
    ("""#ifdef SCM_FFTW
#include <atomic>
#include <filesystem>
#include <mutex>
""",
     """#ifdef SCM_FFTW
#include <algorithm>
#include <atomic>
#include <filesystem>
#include <mutex>
#include <vector>
"""),
])

# ---- engine/apps/engine_main.cpp ------------------------------------------------------------------------------------
edit("engine/apps/engine_main.cpp", [
    ("""        "  --fftw-wisdom FILE|off  with FFTW: the file that keeps the spectrum's measured FFT plans between runs\\n"
        "                       (default fftw-wisdom.txt in soundcard-engine under %%LOCALAPPDATA%% on Windows, ~/.cache\\n"
        "                       on Linux); off: every plan estimated, none measured, no file (engine/src/fft.h)\\n"
""",
     """        "  --fftw-wisdom FILE|off  with FFTW: the file of the measured FFT plans, which fft_wisdom fills (the\\n"
        "                       launcher and the start scripts run it first) and the gateway reads too (default\\n"
        "                       fftw-wisdom.txt in soundcard-engine under %%LOCALAPPDATA%% on Windows, ~/.cache on\\n"
        "                       Linux); a length it lacks is estimated; off: every plan estimated, no file\\n"
"""),
    ("""        if (fftw && measure && wisdom[0] != 0)
            std::printf("FFT: %s, wisdom in %s\\n", fft_backend_text(), wisdom);
""",
     """        if (fftw && measure && wisdom[0] != 0)
            std::printf("FFT: %s, wisdom in %s (measured by fft_wisdom; the engine measures nothing)\\n",
                        fft_backend_text(), wisdom);
"""),
])

# ---- gateway/src/main.cpp ---------------------------------------------------------------------------------------------
edit("gateway/src/main.cpp", [
    ("""                        "beside the program or one folder up.\\nWith FFTW, --fftw-wisdom names the file that keeps "
                        "the spectrogram's measured FFT plans (default fftw-wisdom.txt\\nin soundcard-gateway under "
                        "%%LOCALAPPDATA%% on Windows, ~/.cache on Linux); off estimates every plan and keeps no\\n"
                        "file (engine/src/fft.h).\\n");
""",
     """                        "beside the program or one folder up.\\nWith FFTW, --fftw-wisdom names the file of measured "
                        "FFT plans, which fft_wisdom fills and the gateway only\\nreads (default the engine's: "
                        "fftw-wisdom.txt in soundcard-engine under %%LOCALAPPDATA%% on Windows,\\n~/.cache on Linux); "
                        "off estimates every plan (engine/src/fft.h).\\n");
"""),
    ("""    // The FFT's planning (fft.h): the spectrogram's plans measured and kept in the wisdom file, unless off.
    const bool fft_measure = fftw_wisdom != "off";
    char wisdom[1024] = "", why[1200] = "";
    if (fft_measure && !fftw_wisdom.empty()) std::snprintf(wisdom, sizeof(wisdom), "%s", fftw_wisdom.c_str());
    else if (fft_measure) fft_default_wisdom_path("gateway", wisdom, sizeof(wisdom));
""",
     """    // The FFT's planning (fft.h): the spectrogram's and the spectrum's plans from the engine's wisdom file, which
    // fft_wisdom fills; the gateway measures nothing (framework_plan.md, Section 98). Unless off.
    const bool fft_measure = fftw_wisdom != "off";
    char wisdom[1024] = "", why[1200] = "";
    if (fft_measure && !fftw_wisdom.empty()) std::snprintf(wisdom, sizeof(wisdom), "%s", fftw_wisdom.c_str());
    else if (fft_measure) fft_default_wisdom_path("engine", wisdom, sizeof(wisdom));
"""),
    ("""        gw_log("FFT: %s, wisdom in %s", fft_backend_text(), wisdom);
""",
     """        gw_log("FFT: %s, wisdom in %s (measured by fft_wisdom; the gateway measures nothing)", fft_backend_text(),
               wisdom);
"""),
])

# ---- the build: fft_wisdom with FFTW only, and in a package's bin/ -----------------------------------------------------
edit("engine/CMakeLists.txt", [
    ("""# The check programs and tools (diagnostics/README.md), built on request: the target `diagnostics` or each by name.
""",
     """# fft_wisdom, with FFTW only: measures FFTW's plans into the wisdom file that the engine and the gateway read
# (apps/fft_wisdom.cpp; framework_plan.md, Section 98). oneMKL and pocketfft measure nothing.
if(ENGINE_FFTW)
    add_executable(fft_wisdom apps/fft_wisdom.cpp)
    target_link_libraries(fft_wisdom PRIVATE engine_core)
endif()

# The check programs and tools (diagnostics/README.md), built on request: the target `diagnostics` or each by name.
"""),
])
edit("CMakeLists.txt", [
    ("""install(TARGETS engine gateway recorder RUNTIME DESTINATION bin)
""",
     """install(TARGETS engine gateway recorder RUNTIME DESTINATION bin)
if(ENGINE_FFTW)  # the program that measures FFTW's plans, which the launcher runs first (Section 98)
    install(TARGETS fft_wisdom RUNTIME DESTINATION bin)
endif()
"""),
])
