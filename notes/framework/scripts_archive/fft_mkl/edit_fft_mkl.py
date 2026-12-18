"""engine/src/fft.h and fft.cpp: oneMKL as a third backend of the double-precision transform (framework_plan.md,
Section 94; the user's choice: possible at build time, FFTW still the default, MKL linked dynamically). Its DFTI
interface through the single dynamic library mkl_rt, the sequential layer chosen before the first call; no planner to
measure, so planning is not configured and no wisdom is kept. Run from the repository's root."""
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


edit("engine/src/fft.h", [
    ("""// numpy.fft. The double-precision transform (FftRealD), which the spectra, the FRA and the filters use, is FFTW 3.3.10
// (GPL-2.0-or-later) in a build that links it (SCM_FFTW: the static FFTW of the dependency folder, BUILDING.md), and
// pocketfft otherwise; the two agree to within a few units of the last bit (framework_plan.md, Section 73).
""",
     """// numpy.fft. The double-precision transform (FftRealD), which the spectra, the FRA and the filters use, is FFTW 3.3.10
// (GPL-2.0-or-later) in a build that links it (SCM_FFTW: the static FFTW of the dependency folder, BUILDING.md),
// oneMKL (Intel Simplified Software License) in a build that links it instead (SCM_MKL: its single dynamic library
// mkl_rt, BUILDING.md; framework_plan.md, Section 94), and pocketfft otherwise; they agree to within a few units of the
// last bit (framework_plan.md, Section 73).
"""),
    ("""// once. Every other plan is estimated: made at once from FFTW's model, and 1.5 to 2 times slower to run. Without
// fft_planning_configure every plan is estimated, so that the checks run quickly and give the same values every run.
""",
     """// once. Every other plan is estimated: made at once from FFTW's model, and 1.5 to 2 times slower to run. Without
// fft_planning_configure every plan is estimated, so that the checks run quickly and give the same values every run.
// oneMKL has no planner to measure: its plans are made at once, and planning and wisdom do not apply to it.
"""),
    ("""// The double-precision backend, for the programs' start message, such as "FFTW 3.3.10 (sse2-avx2-avx2_128), reused
// plans measured" or "pocketfft".
""",
     """// The double-precision backend, for the programs' start message, such as "FFTW 3.3.10 (sse2-avx2-avx2_128), reused
// plans measured", "oneMKL 2025.0.0, sequential" or "pocketfft".
"""),
])

edit("engine/src/fft.cpp", [
    ("""#include <fftw3.h>
#endif
""",
     """#include <fftw3.h>
#elif defined(SCM_MKL)
#include <atomic>
#include <mutex>

#include <mkl_dfti.h>
#include <mkl_service.h>
#endif
"""),
    ("""#else
// ---- double precision: pocketfft (a build without FFTW) --------------------------------------------------------------
""",
     """#elif defined(SCM_MKL)
// ---- double precision: oneMKL ---------------------------------------------------------------------------------------
//
// oneMKL's DFTI through its single dynamic library mkl_rt (BUILDING.md, "oneMKL instead of FFTW"; framework_plan.md,
// Section 94). The sequential layer is chosen before the first call (mkl_set_threading_layer must come before any other
// oneMKL call), so that a transform never starts threads of its own and needs no OpenMP or TBB library. A descriptor is
// made at once, as an FFTW plan is estimated; committed, it is used by several threads at once (the check
// "one plan from four threads at once", engine/diagnostics/fft_checks.cpp). Out of place, the input copied first, so
// that the caller's input is never touched and the output may be the input's array.

namespace {

std::once_flag g_mkl_once;
char g_backend[96] = "oneMKL";

void mkl_setup() {
    std::call_once(g_mkl_once, [] {
        mkl_set_interface_layer(MKL_INTERFACE_LP64);
        mkl_set_threading_layer(MKL_THREADING_SEQUENTIAL);
        MKLVersion v;
        mkl_get_version(&v);
        std::snprintf(g_backend, sizeof(g_backend), "oneMKL %d.%d.%d, sequential", v.MajorVersion, v.MinorVersion,
                      v.UpdateVersion);
    });
}

// A committed descriptor of a real transform of n points, out of place, its half spectrum as n/2 + 1 complex pairs
// (DFTI_COMPLEX_COMPLEX); the backward one scaled by 1/n. Null when oneMKL refuses or memory runs out.
DFTI_DESCRIPTOR_HANDLE make_descriptor(uint32_t n, bool backward) {
    if (static_cast<uint64_t>(n) > static_cast<uint64_t>(INT32_MAX)) return nullptr;  // MKL_LONG is 32 bits on Windows
    DFTI_DESCRIPTOR_HANDLE h = nullptr;
    if (DftiCreateDescriptor(&h, DFTI_DOUBLE, DFTI_REAL, 1, static_cast<MKL_LONG>(n)) != DFTI_NO_ERROR) return nullptr;
    const double scale = 1.0 / static_cast<double>(n);
    const bool ok = DftiSetValue(h, DFTI_PLACEMENT, DFTI_NOT_INPLACE) == DFTI_NO_ERROR &&
                    DftiSetValue(h, DFTI_CONJUGATE_EVEN_STORAGE, DFTI_COMPLEX_COMPLEX) == DFTI_NO_ERROR &&
                    (!backward || DftiSetValue(h, DFTI_BACKWARD_SCALE, scale) == DFTI_NO_ERROR) &&
                    DftiCommitDescriptor(h) == DFTI_NO_ERROR;
    if (!ok) {
        DftiFreeDescriptor(&h);
        return nullptr;
    }
    return h;
}

}  // namespace

struct FftRealD {
    uint32_t n;
    DFTI_DESCRIPTOR_HANDLE fwd;                                // forward, made with the plan
    mutable std::atomic<DFTI_DESCRIPTOR_HANDLE> inv{nullptr};  // backward, made on the first inverse
};

FftRealD* fft_reald_create(uint32_t n) {
    if (n == 0) return nullptr;
    mkl_setup();
    FftRealD* f = new (std::nothrow) FftRealD;
    if (f == nullptr) return nullptr;
    f->n = n;
    f->fwd = make_descriptor(n, false);
    if (f->fwd == nullptr) {
        delete f;
        return nullptr;
    }
    return f;
}

FftRealD* fft_reald_create_reused(uint32_t n) { return fft_reald_create(n); }

void fft_reald_destroy(FftRealD* f) {
    if (f == nullptr) return;
    DftiFreeDescriptor(&f->fwd);
    DFTI_DESCRIPTOR_HANDLE inv = f->inv.load();
    if (inv != nullptr) DftiFreeDescriptor(&inv);
    delete f;
}

int fft_reald_forward(const FftRealD* f, const double* in, double* out, double* work) {
    const uint32_t n = f->n;
    std::memcpy(work, in, n * sizeof(double));
    if (DftiComputeForward(f->fwd, work, out) != DFTI_NO_ERROR) {
        std::memset(out, 0, 2 * (n / 2 + 1) * sizeof(double));
        return -1;
    }
    return 0;
}

int fft_reald_inverse(const FftRealD* f, const double* in, double* out) {
    const uint32_t n = f->n, h = n / 2 + 1;
    DFTI_DESCRIPTOR_HANDLE p = f->inv.load(std::memory_order_acquire);
    if (p == nullptr) {
        DFTI_DESCRIPTOR_HANDLE made = make_descriptor(n, true), none = nullptr;
        if (made != nullptr && !f->inv.compare_exchange_strong(none, made, std::memory_order_acq_rel))
            DftiFreeDescriptor(&made);  // another thread made it first
        p = f->inv.load(std::memory_order_acquire);
    }
    double* X = p != nullptr ? new (std::nothrow) double[2 * static_cast<size_t>(h)] : nullptr;
    if (X == nullptr) {
        std::memset(out, 0, n * sizeof(double));
        return -1;
    }
    std::memcpy(X, in, 2 * static_cast<size_t>(h) * sizeof(double));
    X[1] = 0.0;  // the imaginary parts of X_0 and, for even N, X_{N/2} are ignored (fft.h)
    if (n % 2 == 0) X[n + 1] = 0.0;
    const bool ok = DftiComputeBackward(p, X, out) == DFTI_NO_ERROR;
    delete[] X;
    if (!ok) {
        std::memset(out, 0, n * sizeof(double));
        return -1;
    }
    return 0;
}

bool fft_planning_configure(bool, const char*, char*, unsigned) {
    mkl_setup();
    return true;
}

const char* fft_backend_text() {
    mkl_setup();
    return g_backend;
}

#else
// ---- double precision: pocketfft (a build without FFTW or oneMKL) ---------------------------------------------------
"""),
])
