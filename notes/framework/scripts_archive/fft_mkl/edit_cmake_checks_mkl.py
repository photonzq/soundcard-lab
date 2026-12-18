"""The build option for oneMKL (framework_plan.md, Section 94): ENGINE_MKL and GATEWAY_MKL (default OFF) through
engine/cmake/scm_mkl.cmake, refused together with FFTW; and engine/diagnostics/fft_checks.cpp: one plan used by four
threads at once (the spectrum shares its plans), oneMKL's sequential layer (one thread), and the wisdom check's words
for any backend without FFTW. Run from the repository's root."""
import pathlib


def edit(path, pairs):
    p = pathlib.Path(path)
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            raise SystemExit(f"{path}: found {s.count(old)} times:\n{old}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(path, len(pairs), "edits")


edit("engine/CMakeLists.txt", [
    ("""option(ENGINE_FFTW "Use the static FFTW found through FFTW3_ROOT for the double-precision transforms" OFF)
if(ENGINE_FFTW)
    find_package(FFTW3 CONFIG REQUIRED)
    target_compile_definitions(engine_core PUBLIC SCM_FFTW)
    target_link_libraries(engine_core PUBLIC FFTW3::fftw3)
    message(STATUS "Engine FFT: FFTW ${FFTW3_VERSION} from ${FFTW3_DIR}")
else()
""",
     """option(ENGINE_FFTW "Use the static FFTW found through FFTW3_ROOT for the double-precision transforms" OFF)
# oneMKL instead, linked dynamically, found through MKL_ROOT (cmake/scm_mkl.cmake; framework_plan.md, Section 94).
option(ENGINE_MKL "Use oneMKL, dynamically linked, found through MKL_ROOT, instead of FFTW" OFF)
if(ENGINE_FFTW AND ENGINE_MKL)
    message(FATAL_ERROR "ENGINE_FFTW and ENGINE_MKL: the double-precision transform is one or the other")
endif()
if(ENGINE_FFTW)
    find_package(FFTW3 CONFIG REQUIRED)
    target_compile_definitions(engine_core PUBLIC SCM_FFTW)
    target_link_libraries(engine_core PUBLIC FFTW3::fftw3)
    message(STATUS "Engine FFT: FFTW ${FFTW3_VERSION} from ${FFTW3_DIR}")
elseif(ENGINE_MKL)
    include(cmake/scm_mkl.cmake)
    scm_link_mkl(engine_core)
else()
"""),
])

edit("gateway/CMakeLists.txt", [
    ("""option(GATEWAY_FFTW "Use the static FFTW found through FFTW3_ROOT for the double-precision transforms" OFF)
if(GATEWAY_FFTW)
    find_package(FFTW3 CONFIG REQUIRED)
    target_compile_definitions(gateway_lib PUBLIC SCM_FFTW)
    target_link_libraries(gateway_lib PUBLIC FFTW3::fftw3)
    message(STATUS "Gateway FFT: FFTW ${FFTW3_VERSION} from ${FFTW3_DIR}")
else()
""",
     """option(GATEWAY_FFTW "Use the static FFTW found through FFTW3_ROOT for the double-precision transforms" OFF)
# oneMKL instead, as the engine takes it (engine/cmake/scm_mkl.cmake, ENGINE_MKL).
option(GATEWAY_MKL "Use oneMKL, dynamically linked, found through MKL_ROOT, instead of FFTW" OFF)
if(GATEWAY_FFTW AND GATEWAY_MKL)
    message(FATAL_ERROR "GATEWAY_FFTW and GATEWAY_MKL: the double-precision transform is one or the other")
endif()
if(GATEWAY_FFTW)
    find_package(FFTW3 CONFIG REQUIRED)
    target_compile_definitions(gateway_lib PUBLIC SCM_FFTW)
    target_link_libraries(gateway_lib PUBLIC FFTW3::fftw3)
    message(STATUS "Gateway FFT: FFTW ${FFTW3_VERSION} from ${FFTW3_DIR}")
elseif(GATEWAY_MKL)
    include("${ENGINE_SRC}/../cmake/scm_mkl.cmake")
    scm_link_mkl(gateway_lib)
else()
"""),
])

edit("engine/diagnostics/CMakeLists.txt", [
    ("""# The double-precision FFT behind fft.h, FFTW or pocketfft (framework_plan.md, Section 73).
""",
     """# The double-precision FFT behind fft.h, FFTW, oneMKL or pocketfft (framework_plan.md, Sections 73 and 94).
"""),
])

edit("engine/diagnostics/fft_checks.cpp", [
    ("""// Checks of the double-precision real FFT behind fft.h (framework_plan.md, Section 73), FFTW or pocketfft as this build
// has it:
""",
     """// Checks of the double-precision real FFT behind fft.h (framework_plan.md, Sections 73 and 94), FFTW, oneMKL or
// pocketfft as this build has it:
"""),
    ("""//     configuration, a damaged file reported; and plans made, used and destroyed from four threads at once.
""",
     """//     configuration, a damaged file reported; and plans made, used and destroyed from four threads at once;
//   - one plan used by four threads at once, as the spectrum shares its plans;
//   - with oneMKL, its sequential layer: one thread.
"""),
    ("""        check("pocketfft: no wisdom file written (1 = none)", fs::exists(file, ec) ? 0 : 1, 1, 0);
""",
     """        check("without FFTW: no wisdom file written (1 = none)", fs::exists(file, ec) ? 0 : 1, 1, 0);
"""),
    ("""int main() {
    std::printf("FFT: %s\\n", fft_backend_text());
""",
     """// One plan, made once, used by four threads at once on their own arrays (fft.h: "A plan may be used by several threads
// at once"), each comparing its round trips and spectra with those of the plan used alone.
static void check_shared_plan() {
    std::printf("one plan used by four threads at once\\n");
    const uint32_t n = 4096;
    FftRealD* f = fft_reald_create_reused(n);
    std::vector<std::vector<double>> xs, refs;
    for (int t = 0; t < 4; ++t) {
        xs.push_back(noise(n, 500 + t));
        std::vector<double> out(2 * (n / 2 + 1)), work(n);
        fft_reald_forward(f, xs.back().data(), out.data(), work.data());
        refs.push_back(out);
    }
    std::atomic<int> bad{0};
    std::vector<std::thread> threads;
    for (int t = 0; t < 4; ++t) {
        threads.emplace_back([t, f, n, &xs, &refs, &bad] {
            std::vector<double> out(2 * (n / 2 + 1)), work(n), back(n);
            for (int r = 0; r < 200; ++r) {
                fft_reald_forward(f, xs[t].data(), out.data(), work.data());
                fft_reald_inverse(f, out.data(), back.data());
                double e = 0.0;
                for (uint32_t i = 0; i < n; ++i) e = std::fmax(e, std::fabs(back[i] - xs[t][i]));
                if (!(e < 1e-14) || out != refs[t]) ++bad;
            }
        });
    }
    for (std::thread& th : threads) th.join();
    fft_reald_destroy(f);
    check("transforms differing from the plan's alone, or round trips off by more than 1e-14, in 800 (4 x 200)",
          bad.load(), 0, 0);
}

int main() {
    std::printf("FFT: %s\\n", fft_backend_text());
#ifdef SCM_MKL
    check("oneMKL's sequential layer: threads it may use (mkl_get_max_threads)", mkl_get_max_threads(), 1, 0);
#endif
"""),
    ("""    check_threads();
    std::printf("%d of %d checks failed\\n", g_failed, g_count);
""",
     """    check_threads();
    check_shared_plan();
    std::printf("%d of %d checks failed\\n", g_failed, g_count);
"""),
    ("""#define POCKETFFT_NO_MULTITHREADING
#include "pocketfft_hdronly.h"
""",
     """#define POCKETFFT_NO_MULTITHREADING
#include "pocketfft_hdronly.h"

#ifdef SCM_MKL
#include <mkl_service.h>
#endif
"""),
])
