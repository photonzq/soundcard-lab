"""PFFFT in the Android build (framework_plan.md, Section 159.34, the user's choices): the double-precision transforms of
fft.h take PFFFT (third_party/pffft, v1.3.2) for its lengths and pocketfft for the others, in a build with
ENGINE_PFFFT and GATEWAY_PFFFT, which the Android presets turn on. Edits, each an exact text that must occur once:

- engine/src/fft.cpp: the include of pffft_double.h; in the pocketfft branch, a PFFFT setup in the plan for PFFFT's
  lengths up to kFftLongestMeasured, the forward transform with the caller's work array and the inverse with a
  per-thread scratch of kFftLongestMeasured doubles, both repacked to fft.h's layout; the backend's text;
- engine/src/fft.h: the backends named in its header;
- engine/CMakeLists.txt and gateway/CMakeLists.txt: the options ENGINE_PFFFT and GATEWAY_PFFFT through
  engine/cmake/scm_pffft.cmake (written beside this script's run);
- engine/CMakePresets.json and gateway/CMakePresets.json: the options on in android-arm64-release;
- build_android.sh: its header's sentence on what stays out;
- engine/diagnostics/fft_checks.cpp: two lengths that PFFFT takes (480 = 2^5 3 5 and 3072 = 2^10 3) among those
  checked against the direct DFT, and PFFFT named in its header.

Writes nothing unless every text is found exactly once; keeps each file's line endings. Argument: the repository root.
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])

EDITS = {
    "engine/src/fft.cpp": [
        ("""#include <mkl_dfti.h>
#include <mkl_service.h>
#endif
""", """#include <mkl_dfti.h>
#include <mkl_service.h>
#elif defined(SCM_PFFFT)
#include <memory>

#include "pffft_double.h"
#endif
"""),
        ("""#else
// ---- double precision: pocketfft (a build without FFTW or oneMKL) ---------------------------------------------------

struct FftRealD {
    pocketfft::detail::pocketfft_r<double>* plan;
    uint32_t n;
};

FftRealD* fft_reald_create(uint32_t n) {
    if (n == 0) return nullptr;
    FftRealD* f = new (std::nothrow) FftRealD;
    if (f == nullptr) return nullptr;
    f->n = n;
    try {
""", """#else
// ---- double precision: pocketfft (a build without FFTW or oneMKL), and PFFFT for its lengths (SCM_PFFFT) -----------
//
// In a build with SCM_PFFFT (ENGINE_PFFFT and GATEWAY_PFFFT, the Android build; framework_plan.md, Sections 158.5,
// 159.33 and 159.34) a plan for a length that PFFFT transforms, N = 2^a 3^b 5^c with a >= 5 (pffftd_is_valid_size), up
// to kFftLongestMeasured, holds a PFFFT setup, read-only and shared by the threads (pffft_double.h); a plan for any
// other length holds a pocketfft plan, as in a build without it. Both give fft.h's layout. PFFFT's ordered real output
// puts Re X_{N/2} in the slot of Im X_0, so the forward transform moves it to slot N and zeroes the two imaginary
// parts, and the inverse packs the half spectrum back, transforms in place and scales by 1/N, which PFFFT leaves out.
// The forward transform runs in the caller's work array; the inverse, to which fft.h gives none, in a scratch of
// kFftLongestMeasured doubles that each thread allocates at its first inverse and keeps (the user's choice, Section
// 159.34). PFFFT's NEON code reads and writes arrays of any alignment (VREQUIRES_ALIGN 0, pf_neon_double.h), so the
// callers' arrays serve as they are; its AVX code needs 32-byte arrays, so PFFFT is refused off AArch64.

#ifdef SCM_PFFFT
#if !defined(__aarch64__) && !defined(_M_ARM64)
#error "PFFFT serves AArch64 builds only: its NEON code takes arrays of any alignment, its AVX code does not"
#endif

namespace {
// The inverse's scratch: kFftLongestMeasured doubles for each thread that runs an inverse, allocated at its first
// inverse and freed when the thread ends; null if the memory cannot be had.
double* pffft_inverse_scratch() {
    thread_local std::unique_ptr<double[]> scratch;
    if (!scratch) scratch.reset(new (std::nothrow) double[kFftLongestMeasured]);
    return scratch.get();
}
}  // namespace
#endif

struct FftRealD {
    pocketfft::detail::pocketfft_r<double>* plan;  // null where a PFFFT setup transforms the length
    uint32_t n;
#ifdef SCM_PFFFT
    PFFFTD_Setup* setup;  // PFFFT's lengths; null where pocketfft transforms the length
#endif
};

FftRealD* fft_reald_create(uint32_t n) {
    if (n == 0) return nullptr;
    FftRealD* f = new (std::nothrow) FftRealD;
    if (f == nullptr) return nullptr;
    f->n = n;
    f->plan = nullptr;
#ifdef SCM_PFFFT
    f->setup = nullptr;
    if (n <= kFftLongestMeasured && pffftd_is_valid_size(static_cast<int>(n), PFFFT_REAL)) {
        f->setup = pffftd_new_setup(static_cast<int>(n), PFFFT_REAL);
        if (f->setup != nullptr) return f;  // else pocketfft, below
    }
#endif
    try {
"""),
        ("""void fft_reald_destroy(FftRealD* f) {
    if (f == nullptr) return;
    delete f->plan;
    delete f;
}

int fft_reald_forward(const FftRealD* f, const double* in, double* out, double* work) {
    const uint32_t n = f->n;
    std::memcpy(work, in, n * sizeof(double));
""", """void fft_reald_destroy(FftRealD* f) {
    if (f == nullptr) return;
#ifdef SCM_PFFFT
    if (f->setup != nullptr) pffftd_destroy_setup(f->setup);
#endif
    delete f->plan;
    delete f;
}

int fft_reald_forward(const FftRealD* f, const double* in, double* out, double* work) {
    const uint32_t n = f->n;
#ifdef SCM_PFFFT
    if (f->setup != nullptr) {
        // ordered: X_0 and X_{N/2}, both real, in the first pair, then X_1 ... X_{N/2-1}; input and output may alias
        pffftd_transform_ordered(f->setup, in, out, work, PFFFT_FORWARD);
        out[n] = out[1];
        out[n + 1] = 0.0;
        out[1] = 0.0;
        return 0;
    }
#endif
    std::memcpy(work, in, n * sizeof(double));
"""),
        ("""int fft_reald_inverse(const FftRealD* f, const double* in, double* out) {
    const uint32_t n = f->n;
    out[0] = in[0];
    for (uint32_t k = 1; k < (n + 1) / 2; ++k) {
        out[2 * k - 1] = in[2 * k];
        out[2 * k] = in[2 * k + 1];
    }
    if (n % 2 == 0 && n > 1) out[n - 1] = in[n];
    try {
        f->plan->exec(out, 1.0 / static_cast<double>(n), false);
""", """int fft_reald_inverse(const FftRealD* f, const double* in, double* out) {
    const uint32_t n = f->n;
#ifdef SCM_PFFFT
    if (f->setup != nullptr) {
        double* scratch = pffft_inverse_scratch();
        if (scratch == nullptr) {
            std::memset(out, 0, n * sizeof(double));
            return -1;
        }
        // PFFFT's ordered real input: X_0 and X_{N/2} in the first pair, X_1 ... X_{N/2-1} where fft.h has them. X_{N/2}
        // is read first, since out may be in; the imaginary parts of X_0 and X_{N/2} are ignored.
        const double nyquist = in[n];
        if (out != in) std::memcpy(out + 2, in + 2, (n - 2) * sizeof(double));
        out[0] = in[0];
        out[1] = nyquist;
        pffftd_transform_ordered(f->setup, out, out, scratch, PFFFT_BACKWARD);
        const double scale = 1.0 / static_cast<double>(n);
        for (uint32_t i = 0; i < n; ++i) out[i] *= scale;
        return 0;
    }
#endif
    out[0] = in[0];
    for (uint32_t k = 1; k < (n + 1) / 2; ++k) {
        out[2 * k - 1] = in[2 * k];
        out[2 * k] = in[2 * k + 1];
    }
    if (n % 2 == 0 && n > 1) out[n - 1] = in[n];
    try {
        f->plan->exec(out, 1.0 / static_cast<double>(n), false);
"""),
        ("""const char* fft_backend_text() { return "pocketfft"; }
""", """#ifdef SCM_PFFFT
const char* fft_backend_text() {
    static const std::string text =
        std::string("PFFFT 1.3.2 (") + pffftd_simd_arch() + ") for its lengths, pocketfft for the others";
    return text.c_str();
}
#else
const char* fft_backend_text() { return "pocketfft"; }
#endif
"""),
    ],
    "engine/src/fft.h": [
        ("""// mkl_rt, BUILDING.md; framework_plan.md, Section 94), and pocketfft otherwise; they agree to within a few units of the
// last bit (framework_plan.md, Section 73).
""", """// mkl_rt, BUILDING.md; framework_plan.md, Section 94), PFFFT (BSD-style) for its lengths with pocketfft for the
// others in the Android build (SCM_PFFFT: third_party/pffft; framework_plan.md, Section 159.34), and pocketfft
// otherwise. FFTW, oneMKL and pocketfft agree to within a few units of the last bit (framework_plan.md, Section 73).
"""),
    ],
    "engine/CMakeLists.txt": [
        ("""option(ENGINE_MKL "Use oneMKL, dynamically linked, found through MKL_ROOT, instead of FFTW" OFF)
if(ENGINE_FFTW AND ENGINE_MKL)
    message(FATAL_ERROR "ENGINE_FFTW and ENGINE_MKL: the double-precision transform is one or the other")
endif()
""", """option(ENGINE_MKL "Use oneMKL, dynamically linked, found through MKL_ROOT, instead of FFTW" OFF)
# PFFFT for its lengths with pocketfft for the others, the Android build's choice (third_party/pffft, BSD-style licence;
# cmake/scm_pffft.cmake; framework_plan.md, Section 159.34): AArch64 only, where its NEON code takes any alignment.
option(ENGINE_PFFFT "Use PFFFT (AArch64 only) for its lengths and pocketfft for the others" OFF)
if((ENGINE_FFTW AND ENGINE_MKL) OR (ENGINE_PFFFT AND (ENGINE_FFTW OR ENGINE_MKL)))
    message(FATAL_ERROR "ENGINE_FFTW, ENGINE_MKL and ENGINE_PFFFT: the double-precision transform is one of them")
endif()
"""),
        ("""elseif(ENGINE_MKL)
    include(cmake/scm_mkl.cmake)
    scm_link_mkl(engine_core)
else()
    message(STATUS "Engine FFT: pocketfft")
endif()
""", """elseif(ENGINE_MKL)
    include(cmake/scm_mkl.cmake)
    scm_link_mkl(engine_core)
elseif(ENGINE_PFFFT)
    include(cmake/scm_pffft.cmake)
    scm_add_pffft(engine_pffft "${CMAKE_CURRENT_SOURCE_DIR}/third_party/pffft")
    target_compile_definitions(engine_core PUBLIC SCM_PFFFT)
    target_link_libraries(engine_core PUBLIC engine_pffft)
    message(STATUS "Engine FFT: PFFFT 1.3.2 for its lengths, pocketfft for the others")
else()
    message(STATUS "Engine FFT: pocketfft")
endif()
"""),
    ],
    "gateway/CMakeLists.txt": [
        ("""option(GATEWAY_MKL "Use oneMKL, dynamically linked, found through MKL_ROOT, instead of FFTW" OFF)
if(GATEWAY_FFTW AND GATEWAY_MKL)
    message(FATAL_ERROR "GATEWAY_FFTW and GATEWAY_MKL: the double-precision transform is one or the other")
endif()
""", """option(GATEWAY_MKL "Use oneMKL, dynamically linked, found through MKL_ROOT, instead of FFTW" OFF)
# PFFFT for its lengths with pocketfft for the others, as the engine takes it (engine/CMakeLists.txt, ENGINE_PFFFT).
option(GATEWAY_PFFFT "Use PFFFT (AArch64 only) for its lengths and pocketfft for the others" OFF)
if((GATEWAY_FFTW AND GATEWAY_MKL) OR (GATEWAY_PFFFT AND (GATEWAY_FFTW OR GATEWAY_MKL)))
    message(FATAL_ERROR "GATEWAY_FFTW, GATEWAY_MKL and GATEWAY_PFFFT: the double-precision transform is one of them")
endif()
"""),
        ("""elseif(GATEWAY_MKL)
    include("${ENGINE_SRC}/../cmake/scm_mkl.cmake")
    scm_link_mkl(gateway_lib)
else()
    message(STATUS "Gateway FFT: pocketfft")
endif()
""", """elseif(GATEWAY_MKL)
    include("${ENGINE_SRC}/../cmake/scm_mkl.cmake")
    scm_link_mkl(gateway_lib)
elseif(GATEWAY_PFFFT)
    include("${ENGINE_SRC}/../cmake/scm_pffft.cmake")
    scm_add_pffft(gateway_pffft "${ENGINE_SRC}/../third_party/pffft")
    target_compile_definitions(gateway_lib PUBLIC SCM_PFFFT)
    target_link_libraries(gateway_lib PUBLIC gateway_pffft)
    message(STATUS "Gateway FFT: PFFFT 1.3.2 for its lengths, pocketfft for the others")
else()
    message(STATUS "Gateway FFT: pocketfft")
endif()
"""),
    ],
    "engine/CMakePresets.json": [
        ("""        "ANDROID_PLATFORM": "android-28",
        "CMAKE_POSITION_INDEPENDENT_CODE": "ON"
      }""", """        "ANDROID_PLATFORM": "android-28",
        "CMAKE_POSITION_INDEPENDENT_CODE": "ON",
        "ENGINE_PFFFT": "ON"
      }"""),
    ],
    "gateway/CMakePresets.json": [
        ("""        "GATEWAY_HDF5": "OFF",
        "GATEWAY_SOURCE_WEB": "OFF"
      }""", """        "GATEWAY_HDF5": "OFF",
        "GATEWAY_SOURCE_WEB": "OFF",
        "GATEWAY_PFFFT": "ON"
      }"""),
    ],
    "build_android.sh": [
        ("""# FFTW, zlib-ng and HDF5 stay out (pocketfft; raw, WAV and RF64 recordings), and so does the mDNS announcement.
""", """# FFTW, zlib-ng and HDF5 stay out (PFFFT for its lengths and pocketfft for the others, framework_plan.md, Section
# 159.34; raw, WAV and RF64 recordings), and so does the mDNS announcement.
"""),
    ],
    "engine/diagnostics/fft_checks.cpp": [
        ("""// Checks of the double-precision real FFT behind fft.h (framework_plan.md, Sections 73 and 94), FFTW, oneMKL or
// pocketfft as this build has it:
""", """// Checks of the double-precision real FFT behind fft.h (framework_plan.md, Sections 73, 94 and 159.34), FFTW, oneMKL,
// PFFFT for its lengths with pocketfft for the others, or pocketfft, as this build has it:
"""),
        ("""    const uint32_t lengths[] = {1, 2, 3, 4, 5, 7, 8, 15, 16, 17, 64, 97, 100, 127, 128, 1000, 1024, 4096};
""", """    // 480 = 2^5 3 5 and 3072 = 2^10 3 are lengths that PFFFT takes besides its powers of two (Section 159.33)
    const uint32_t lengths[] = {1, 2, 3, 4, 5, 7, 8, 15, 16, 17, 64, 97, 100, 127, 128, 480, 1000, 1024, 3072, 4096};
"""),
    ],
}


def main():
    staged = {}
    for rel, edits in EDITS.items():
        path = ROOT / rel
        raw = path.read_bytes().decode("utf-8")
        nl = "\r\n" if "\r\n" in raw else "\n"
        t = raw.replace("\r\n", "\n")
        for old, new in edits:
            n = t.count(old)
            if n != 1:
                sys.exit(f"{rel}: a text to change occurs {n} times, nothing written:\n{old[:200]}")
            t = t.replace(old, new)
        staged[rel] = (path, t.replace("\n", nl))
    for rel, (path, text) in staged.items():
        path.write_bytes(text.encode("utf-8"))
        print(f"{rel}: edited")


if __name__ == "__main__":
    main()
