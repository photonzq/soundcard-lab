#include "fft.h"

#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <new>
#include <string>

// One-dimensional transforms need no thread pool. pocketfft parallelises only across the other axes of a
// multi-dimensional array: its thread_count divides the array's size by the transformed axis's length
// (pocketfft_hdronly.h at commit 2b80f5e8, lines 702-713), which leaves one thread for a single 1-D transform anyway.
// With POCKETFFT_NO_MULTITHREADING, thread_count returns 1 and thread_map calls its function once (lines 697-700 and
// 719-723), and the header includes no <thread>, <mutex> or <condition_variable> (lines 96-104), so no thread pool is
// created inside the engine.
#define POCKETFFT_NO_MULTITHREADING
#include "pocketfft_hdronly.h"

#ifdef SCM_FFTW
#include <algorithm>
#include <atomic>
#include <filesystem>
#include <mutex>
#include <vector>

#include <fftw3.h>
#elif defined(SCM_MKL)
#include <atomic>
#include <mutex>

#include <mkl_dfti.h>
#include <mkl_service.h>
#elif defined(SCM_PFFFT)
#include <memory>

#include "pffft_double.h"
#endif

#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#endif

// ---- single precision: pocketfft -------------------------------------------------------------------------------------

struct FftReal {
    pocketfft::detail::pocketfft_r<float>* plan;
    uint32_t n;
};

FftReal* fft_real_create(uint32_t n) {
    if (n == 0) return nullptr;
    FftReal* f = new (std::nothrow) FftReal;
    if (f == nullptr) return nullptr;
    f->n = n;
    try {
        f->plan = new pocketfft::detail::pocketfft_r<float>(n);
    } catch (...) {
        delete f;
        return nullptr;
    }
    return f;
}

void fft_real_destroy(FftReal* f) {
    if (f == nullptr) return;
    delete f->plan;
    delete f;
}

uint32_t fft_real_length(const FftReal* f) { return f->n; }

int fft_real_forward(const FftReal* f, const float* in, float* out, float* work) {
    const uint32_t n = f->n;
    std::memcpy(work, in, n * sizeof(float));
    try {
        // In place, in FFTPACK's half-complex order: r0, r1, i1, r2, i2, ..., and r_{N/2} last when N is even.
        // pocketfft allocates a scratch array inside this call.
        //
        // The order is FFTPACK's subroutine rfftf, documented at https://www.netlib.org/fftpack/doc (lines 107-125 of
        // that file), in Fortran's 1-based indexing: r(1) = sum_i r(i); for k = 2 .. l, with l = n/2 for even n and
        // (n+1)/2 for odd n, r(2k-2) = sum_i r(i) cos((k-1)(i-1) 2 pi / n) and r(2k-1) = -sum_i r(i)
        // sin((k-1)(i-1) 2 pi / n); and r(n) = sum_i (-1)^(i-1) r(i) for even n. With 0-based indices and m = k - 1
        // that is work[0] = X_0, work[2m-1] = Re X_m and work[2m] = Im X_m for m = 1 .. ceil(n/2) - 1 (the minus
        // sign makes it the exp(-i ...) transform of fft.h), and work[n-1] = X_{n/2} for even n. The loop below
        // spreads this into fft.h's (re, im) pairs: (n + 1) / 2 in integer arithmetic is ceil(n/2), so the loop covers
        // m = 1 .. n/2 - 1 for even n and 1 .. (n - 1)/2 for odd n, the bins with an imaginary part. pocketfft's
        // rfftp keeps FFTPACK's order (pocketfft_hdronly.h, "real-valued FFTPACK transforms", class rfftp from line
        // 1756); the third argument true of exec selects the forward (real to half-complex) direction and 1.0f is
        // the factor applied to the result, here none. The scratch array is the arr<T> ch(length) of rfftp::exec
        // (line 2435), which is why the call can throw std::bad_alloc and is guarded.
        f->plan->exec(work, 1.0f, true);
    } catch (...) {
        std::memset(out, 0, 2 * (n / 2 + 1) * sizeof(float));
        return -1;
    }
    out[0] = work[0];
    out[1] = 0.0f;
    for (uint32_t k = 1; k < (n + 1) / 2; ++k) {
        out[2 * k] = work[2 * k - 1];
        out[2 * k + 1] = work[2 * k];
    }
    if (n % 2 == 0 && n > 1) {
        out[n] = work[n - 1];
        out[n + 1] = 0.0f;
    }
    return 0;
}

int fft_real_inverse(const FftReal* f, const float* in, float* out) {
    const uint32_t n = f->n;
    // Pack into FFTPACK's half-complex order, then transform backwards with the 1/N normalisation.
    // This is the exact reverse of the forward unpacking above (the order of rfftf, which FFTPACK's rfftb takes as
    // its input). Only the real parts of X_0 and X_{N/2} have a slot in that order, so their imaginary parts are
    // dropped, as fft.h promises. FFTPACK's backward transform is unnormalised ("this transform is unnormalized since
    // a call of rfftf followed by a call of rfftb will multiply the input sequence by n", lines 127-131 of the same
    // documentation), so the factor passed to exec is 1/n; false selects the backward direction.
    out[0] = in[0];
    for (uint32_t k = 1; k < (n + 1) / 2; ++k) {
        out[2 * k - 1] = in[2 * k];
        out[2 * k] = in[2 * k + 1];
    }
    if (n % 2 == 0 && n > 1) out[n - 1] = in[n];
    try {
        f->plan->exec(out, 1.0f / static_cast<float>(n), false);
    } catch (...) {
        std::memset(out, 0, n * sizeof(float));
        return -1;
    }
    return 0;
}

// ---- the interface's version (fft.h) -------------------------------------------------------------------------------

uint32_t fft_interface_version() { return kFftInterfaceVersion; }

// ---- the default wisdom file -----------------------------------------------------------------------------------------

#ifdef _WIN32
static std::string utf8_of(const wchar_t* w) {
    const int n = WideCharToMultiByte(CP_UTF8, 0, w, -1, nullptr, 0, nullptr, nullptr);
    if (n <= 0) return std::string();
    std::string s(static_cast<size_t>(n), '\0');
    WideCharToMultiByte(CP_UTF8, 0, w, -1, &s[0], n, nullptr, nullptr);
    s.resize(static_cast<size_t>(n) - 1);
    return s;
}
#endif

// The folders follow each system's rule for a program's cache: %LOCALAPPDATA% on Windows, and on Linux the XDG Base
// Directory Specification, version 0.8 (https://specifications.freedesktop.org/basedir-spec/0.8/), Section 3:
// "$XDG_CACHE_HOME defines the base directory relative to which user-specific non-essential data files should be
// stored. If $XDG_CACHE_HOME is either not set or empty, a default equal to $HOME/.cache should be used", and
// Section 2: "All paths set in these environment variables must be absolute. If an implementation encounters a
// relative path in any of these variables it should consider the path invalid and ignore it", which is the test
// cache[0] == '/' below.
// The wisdom is a cache in that sense: the launcher can always measure it again.
void fft_default_wisdom_path(const char* program, char* path, unsigned len) {
    std::string base;
#ifdef _WIN32
    const wchar_t* local = _wgetenv(L"LOCALAPPDATA");
    if (local != nullptr && local[0] != 0) base = utf8_of(local) + "\\soundcard-" + program + "\\fftw-wisdom.txt";
#else
    const char* cache = std::getenv("XDG_CACHE_HOME");
    const char* home = std::getenv("HOME");
    if (cache != nullptr && cache[0] == '/')  // the XDG rule: a relative value is ignored
        base = std::string(cache) + "/soundcard-" + program + "/fftw-wisdom.txt";
    else if (home != nullptr && home[0] != 0)
        base = std::string(home) + "/.cache/soundcard-" + program + "/fftw-wisdom.txt";
#endif
    std::snprintf(path, len, "%s", base.size() < len ? base.c_str() : "");
}

#ifdef SCM_FFTW
// ---- double precision: FFTW ------------------------------------------------------------------------------------------
//
// FFTW's new-array execute (fftw_execute_dft_r2c and _c2r) runs one plan on other arrays from several threads at
// once, provided the arrays have the alignment the plan was made for (FFTW manual, Section 4.6). The plans are made
// on arrays from fftw_malloc, alignment 0 by fftw_alignment_of, which new[], malloc and std::vector give on x86-64
// (16 bytes); for arrays of another alignment, such as an offset into a larger array, a second plan is made on first
// use with FFTW_UNALIGNED, which leaves out the SIMD code that needs alignment.
//
// The sources of each step:
//   - Section 4.6 "New-array Execute Functions" lists the conditions under which a plan may be applied to other arrays:
//     the same size and strides, in-place or out-of-place as the plan was made, and "the alignment of the new
//     input/output arrays is the same as that of the input/output arrays when the plan was created, unless the plan
//     was created with the FFTW_UNALIGNED flag"; "two arrays have equivalent alignment (for the purposes of applying
//     a plan) if and only if fftw_alignment_of returns the same value for the corresponding pointers to their data".
//   - In a build with SIMD code, fftw_alignment_of(p) is the address modulo 16: X(alignment_of) in api/apiplan.c
//     (lines 195-198 at the tag fftw-3.3.10) returns X(ialignment_of) of kernel/align.c, which returns
//     (uintptr_t) p % ALGN with ALGN 16 when HAVE_SIMD (lines 24-41). Value 0 therefore means 16-byte aligned, and
//     fftw_malloc returns at least that (Section 3.1 "SIMD alignment and fftw_malloc": the SIMD arrays "must be
//     specially aligned in memory (typically 16-byte aligned)").
//   - The usual allocators give 16-byte alignment on 64-bit systems: Microsoft's documentation of malloc
//     (https://learn.microsoft.com/en-us/cpp/c-runtime-library/reference/malloc): the storage is aligned for any
//     object of fundamental alignment, which "in code that targets 64-bit platforms, it's 16 bytes"; the GNU C
//     Library manual, version 2.44, "Allocating Aligned Memory Blocks": "The address of a block returned by malloc or
//     realloc in GNU systems is always a multiple of eight (or sixteen on 64-bit systems)". new[] and std::vector
//     (through std::allocator and operator new) obtain their memory from the same allocators. An array that starts
//     at an odd double inside a larger array is 8 bytes off and takes the FFTW_UNALIGNED plan.
//   - FFTW_UNALIGNED (Section 4.3.2 "Planner Flags") "specifies that the algorithm may not impose any unusual
//     alignment requirements on the input/output arrays (i.e. no SIMD may be used)"; the manual names exactly this
//     use: executing a plan "on a different array that may not be aligned like the original".

namespace {

std::mutex g_planner;  // FFTW's planner and its wisdom are not thread-safe (FFTW manual, Section 5.4, quoted in fft.h)
bool g_measure = false;
std::string g_wisdom;  // UTF-8; empty: the measurements are not kept
char g_backend[96] = "";

FILE* open_utf8(const std::string& path, bool write) {
#ifdef _WIN32
    const int n = MultiByteToWideChar(CP_UTF8, 0, path.c_str(), -1, nullptr, 0);
    if (n <= 0) return nullptr;
    std::wstring w(static_cast<size_t>(n), L'\0');
    MultiByteToWideChar(CP_UTF8, 0, path.c_str(), -1, &w[0], n);
    return _wfopen(w.c_str(), write ? L"w" : L"r");
#else
    return std::fopen(path.c_str(), write ? "w" : "r");
#endif
}

std::filesystem::path fs_path(const std::string& utf8) {
    return std::filesystem::path(std::u8string(utf8.begin(), utf8.end()));
}

// Write the wisdom anew (under g_planner): into a file beside it, then in its place, so that a reader never sees half
// a file. The folder is made when missing. A failure leaves the measurement in memory for this run only.
// Why the rename gives that guarantee: the new file is complete and closed before it replaces the old one, and the
// replacement itself is a rename within one folder. On Linux std::filesystem::rename is rename(2), which POSIX
// specifies so: "if the directory entry named by new exists, it shall be removed and old renamed to new. In this case,
// a directory entry named new shall remain visible to other threads throughout the renaming operation and refer
// either to the file referred to by new or old before the operation began" (The Open Group Base Specifications
// Issue 8, IEEE Std 1003.1-2024, rename(), https://pubs.opengroup.org/onlinepubs/9799919799/functions/rename.html).
// On Windows the Microsoft STL implements it as MoveFileExW(source, target, MOVEFILE_COPY_ALLOWED |
// MOVEFILE_REPLACE_EXISTING) (https://github.com/microsoft/STL, tag vs-2022-17.14, stl/src/filesystem.cpp,
// __std_fs_rename, lines 720-722; Apache-2.0 with LLVM exception), which replaces an existing file; the copy that
// MOVEFILE_COPY_ALLOWED permits happens only across volumes (MoveFileExW's documentation,
// https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-movefileexw: "If the file is to be moved to
// a different volume, the function simulates the move by using the CopyFile and DeleteFile functions"), and the
// ".tmp" file lies in the target's own folder.
void save_wisdom() {
    if (g_wisdom.empty()) return;
    std::error_code ec;
    const std::filesystem::path target = fs_path(g_wisdom), tmp = fs_path(g_wisdom + ".tmp");
    if (target.has_parent_path()) std::filesystem::create_directories(target.parent_path(), ec);
    FILE* f = open_utf8(g_wisdom + ".tmp", true);
    if (f == nullptr) {
        std::printf("fft: the wisdom file %s.tmp could not be written; the measurement is kept for this run only\n",
                    g_wisdom.c_str());
        std::fflush(stdout);  // each line flushed: in the shared library, a buffer apart from the program's (fft.h)
        return;
    }
    fftw_export_wisdom_to_file(f);
    const bool ok = std::fclose(f) == 0;
    if (ok) std::filesystem::rename(tmp, target, ec);  // replaces the old file (MoveFileEx on Windows)
    if (!ok || ec) {
        std::filesystem::remove(tmp, ec);
        std::printf("fft: the wisdom file %s could not be replaced; the measurement is kept for this run only\n",
                    g_wisdom.c_str());
        std::fflush(stdout);
    }
}

// fftw_version, "fftw-3.3.10-sse2-avx2-avx2_128": "FFTW 3.3.10 (sse2-avx2-avx2_128)"
std::string version_text() {
    std::string v = fftw_version;
    if (v.rfind("fftw-", 0) == 0) v = v.substr(5);
    const size_t dash = v.find('-');
    return dash == std::string::npos ? "FFTW " + v : "FFTW " + v.substr(0, dash) + " (" + v.substr(dash + 1) + ")";
}

}  // namespace

// The wisdom file read again (under g_planner): a launcher may have measured a length since this program read it.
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
    mutable std::atomic<fftw_plan> fwd_any{nullptr};  // r2c with FFTW_UNALIGNED, made on first use
    mutable std::atomic<fftw_plan> inv{nullptr};      // c2r, estimated, made on the first inverse
};

// Every plan is made on arrays of its own (x and y below), freed after planning: the planner may write into the arrays
// it is given ("the planner overwrites the input array during planning unless a saved plan (see Wisdom) is available
// for that problem", FFTW manual, Section 4.3.2), and the plan is later run on the callers' arrays through the
// new-array execute functions (Section 4.6), so the arrays it was made on are not needed afterwards. The limit
// 0x7FFFFFFF = 2^31 - 1 is INT_MAX for a 32-bit int: fftw_plan_dft_r2c_1d takes the length as an int (Section 4.3.3,
// "fftw_plan fftw_plan_dft_r2c_1d(int n0, ...)"), so a longer length could not be passed.
static FftRealD* create(uint32_t n, bool reused) {
    if (n == 0 || n > 0x7FFFFFFFu) return nullptr;
    FftRealD* f = new (std::nothrow) FftRealD;
    if (f == nullptr) return nullptr;
    f->n = n;
    f->from_wisdom = false;
    f->fwd = nullptr;
    double* x = fftw_alloc_real(n);
    fftw_complex* y = fftw_alloc_complex(n / 2 + 1);
    if (x != nullptr && y != nullptr) {
        std::lock_guard<std::mutex> lock(g_planner);
        const int len = static_cast<int>(n);
        if (reused && g_measure) {
            // A length the launcher measured is planned from the wisdom at once; the file is read again once if the
            // wisdom in memory lacks it. Nothing is measured here (framework_plan.md, Section 98): a length still
            // missing is estimated below, and said once on the console.
            // The flags, from the FFTW manual, Section 4.3.2 "Planner Flags": FFTW_WISDOM_ONLY "is a special planning
            // mode in which the plan is only created if wisdom is available for the given problem, and otherwise a
            // NULL plan is returned", and it does not overwrite the arrays; combined with FFTW_MEASURE it takes wisdom
            // made at that rigour or higher ("if wisdom is available for the given problem that was created with
            // equal-or-greater planning rigor, then the more rigorous wisdom is used"), which is what the launcher's
            // measurement made.
            // FFTW_PRESERVE_INPUT "specifies that an out-of-place transform must not change its input array"; it is
            // already r2c's default but is written out, because fft_reald_forward passes the callers' const input.
            // fft_measure_lengths measures with the same FFTW_MEASURE | FFTW_PRESERVE_INPUT, so its wisdom serves here.
            const unsigned flags = FFTW_MEASURE | FFTW_PRESERVE_INPUT | FFTW_WISDOM_ONLY;
            f->fwd = fftw_plan_dft_r2c_1d(len, x, y, flags);
            if (f->fwd == nullptr && import_wisdom()) f->fwd = fftw_plan_dft_r2c_1d(len, x, y, flags);
            f->from_wisdom = f->fwd != nullptr;
            if (f->fwd == nullptr &&
                std::find(g_said_missing->begin(), g_said_missing->end(), n) == g_said_missing->end()) {
                g_said_missing->push_back(n);
                std::printf("fft: %u points are not in the wisdom file, so their plan is estimated (soundcardlab, "
                            "the package's launcher, measures them before it starts the engine)\n", n);
                std::fflush(stdout);
            }
        }
        if (f->fwd == nullptr) f->fwd = fftw_plan_dft_r2c_1d(len, x, y, FFTW_ESTIMATE | FFTW_PRESERVE_INPUT);
    }
    fftw_free(x);
    fftw_free(y);
    if (f->fwd == nullptr) {
        delete f;
        return nullptr;
    }
    return f;
}

FftRealD* fft_reald_create(uint32_t n) { return create(n, false); }
FftRealD* fft_reald_create_reused(uint32_t n) { return create(n, true); }

void fft_reald_destroy(FftRealD* f) {
    if (f == nullptr) return;
    std::lock_guard<std::mutex> lock(g_planner);
    fftw_destroy_plan(f->fwd);
    if (fftw_plan p = f->fwd_any.load()) fftw_destroy_plan(p);
    if (fftw_plan p = f->inv.load()) fftw_destroy_plan(p);
    delete f;
}

// The plan in `slot`, made on first use (`make`, under the planner's lock) when it is not there yet.
// Double-checked locking: the fast path is one acquire load; a thread that finds the slot empty takes the planner's
// lock, looks again (another thread may have made the plan meanwhile, so the second load inside the lock may be
// relaxed: the mutex already orders it after that thread's store), makes the plan and publishes it with a release
// store, so that a thread whose acquire load sees the pointer also sees the plan's contents complete.
template <class Make>
static fftw_plan lazy_plan(std::atomic<fftw_plan>& slot, Make make) {
    fftw_plan p = slot.load(std::memory_order_acquire);
    if (p != nullptr) return p;
    std::lock_guard<std::mutex> lock(g_planner);
    p = slot.load(std::memory_order_relaxed);
    if (p == nullptr) {
        p = make();
        slot.store(p, std::memory_order_release);
    }
    return p;
}

int fft_reald_forward(const FftRealD* f, const double* in, double* out, double* work) {
    const uint32_t n = f->n;
    // The plans are out of place: a call with the output on the input reads the input from work instead.
    // (A plan made out of place may only be executed out of place: FFTW manual, Section 4.6, "the input and output
    // arrays are the same (in-place) or different (out-of-place) if the plan was originally created to be in-place or
    // out-of-place, respectively".)
    if (in == out) {
        std::memcpy(work, in, n * sizeof(double));
        in = work;
    }
    double* x = const_cast<double*>(in);  // not written: the plans preserve their input (FFTW_PRESERVE_INPUT)
    fftw_complex* y = reinterpret_cast<fftw_complex*>(out);
    fftw_plan p = f->fwd;
    if (fftw_alignment_of(x) != 0 || fftw_alignment_of(out) != 0) {
        p = lazy_plan(f->fwd_any, [n] {
            double* a = fftw_alloc_real(n);
            fftw_complex* b = fftw_alloc_complex(n / 2 + 1);
            fftw_plan q = nullptr;
            if (a != nullptr && b != nullptr)
                q = fftw_plan_dft_r2c_1d(static_cast<int>(n), a, b, FFTW_ESTIMATE | FFTW_UNALIGNED | FFTW_PRESERVE_INPUT);
            fftw_free(a);
            fftw_free(b);
            return q;
        });
    }
    if (p == nullptr) {
        std::memset(out, 0, 2 * (n / 2 + 1) * sizeof(double));
        return -1;
    }
    fftw_execute_dft_r2c(p, x, y);
    return 0;
}

int fft_reald_inverse(const FftRealD* f, const double* in, double* out) {
    const uint32_t n = f->n, h = n / 2 + 1;
    fftw_plan p = lazy_plan(f->inv, [n, h] {
        fftw_complex* a = fftw_alloc_complex(h);
        double* b = fftw_alloc_real(n);
        fftw_plan q = nullptr;
        if (a != nullptr && b != nullptr) q = fftw_plan_dft_c2r_1d(static_cast<int>(n), a, b, FFTW_ESTIMATE);
        fftw_free(a);
        fftw_free(b);
        return q;
    });
    // A complex-to-real transform overwrites its input: the half spectrum is copied, with the imaginary parts of X_0
    // and, for even N, X_{N/2} set to zero, as fft.h says they are ignored. The output goes into an array of
    // alignment 0 when out has another.
    // Sources: FFTW manual, Section 4.3.2, FFTW_PRESERVE_INPUT "is ordinarily the default, except for c2r and hc2r
    // (i.e. complex-to-real) transforms for which FFTW_DESTROY_INPUT is the default", so the plan above, made with
    // FFTW_ESTIMATE alone, may write into its input; Section 4.3.3 describes the c2r input as "the non-redundant half
    // of a logically Hermitian array", whose bins 0 and N/2 are real, which is why their imaginary parts are cleared
    // rather than passed on. The scale 1/n afterwards is the one FFTW leaves out (Section 4.3.3: c2r after r2c
    // multiplies by the size of the transform).
    fftw_complex* X = p != nullptr ? fftw_alloc_complex(h) : nullptr;
    double* y = fftw_alignment_of(out) == 0 ? out : (X != nullptr ? fftw_alloc_real(n) : nullptr);
    if (X == nullptr || y == nullptr) {
        fftw_free(X);
        if (y != out) fftw_free(y);
        std::memset(out, 0, n * sizeof(double));
        return -1;
    }
    std::memcpy(X, in, h * sizeof(fftw_complex));
    X[0][1] = 0.0;
    if (n % 2 == 0) X[n / 2][1] = 0.0;
    fftw_execute_dft_c2r(p, X, y);
    const double scale = 1.0 / static_cast<double>(n);
    for (uint32_t i = 0; i < n; ++i) out[i] = y[i] * scale;
    fftw_free(X);
    if (y != out) fftw_free(y);
    return 0;
}

bool fft_planning_configure(bool measure, const char* wisdom, char* err, unsigned errlen) {
    std::lock_guard<std::mutex> lock(g_planner);
    g_measure = measure;
    g_wisdom = measure && wisdom != nullptr ? wisdom : "";
    std::snprintf(g_backend, sizeof(g_backend), "%s, reused plans %s", version_text().c_str(),
                  measure ? "from the wisdom" : "estimated");
    if (g_wisdom.empty()) return true;
    FILE* f = open_utf8(g_wisdom, false);
    if (f == nullptr) return true;  // none yet: the first measurement writes it
    const int ok = fftw_import_wisdom_from_file(f);
    std::fclose(f);
    if (ok) return true;
    if (err != nullptr && errlen > 0)
        std::snprintf(err, errlen, "the FFT wisdom file %s could not be read: plans are estimated until the launcher "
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
        // (FFTW manual, Section 4.3.2: FFTW_MEASURE "tells FFTW to find an optimized plan by actually computing several
        // FFTs and measuring their execution time", writing into the arrays; the first call, with FFTW_WISDOM_ONLY,
        // returns a plan without measuring when the wisdom already holds this length, and NULL otherwise.)
        const int len = static_cast<int>(n);
        fftw_plan p = fftw_plan_dft_r2c_1d(len, x, y, FFTW_MEASURE | FFTW_PRESERVE_INPUT | FFTW_WISDOM_ONLY);
        if (p == nullptr) {
            if (measured == 0)
                std::printf("fft: measuring the fastest transform of each FFT length not yet measured on this computer, "
                            "once, for the engine and the gateway; the first time takes about a minute (about 12 s at "
                            "524288 points alone), later starts skip it\n");
            std::printf("fft: measuring %u points ...\n", n);
            std::fflush(stdout);
            const auto t0 = std::chrono::steady_clock::now();
            p = fftw_plan_dft_r2c_1d(len, x, y, FFTW_MEASURE | FFTW_PRESERVE_INPUT);
            const double s = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
            total += s;
            std::printf("fft: %u points measured in %.2f s\n", n, s);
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
        std::printf("fft: %u lengths measured in %.1f s and kept in %s, which the engine and the gateway read\n",
                    measured, total, g_wisdom.c_str());
        std::fflush(stdout);
    }
    return measured;
}

bool fft_backend_measures() { return true; }

bool fft_reald_planned_from_wisdom(const FftRealD* f) { return f != nullptr && f->from_wisdom; }

void fft_forget_wisdom() {
    std::lock_guard<std::mutex> lock(g_planner);
    fftw_forget_wisdom();
}

const char* fft_backend_text() {
    std::lock_guard<std::mutex> lock(g_planner);
    if (g_backend[0] == 0) std::snprintf(g_backend, sizeof(g_backend), "%s, plans estimated", version_text().c_str());
    return g_backend;
}

#elif defined(SCM_MKL)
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
// The 1/n in the backward scale gives fft.h's convention, inverse(forward(x)) = x, which FFTW and pocketfft reach by
// scaling after their unnormalised backward transforms.
// The length limit: with the LP64 interface chosen in mkl_setup, MKL_LONG is C's long, which is 4 bytes on Windows
// (Microsoft, "Data Type Ranges", https://learn.microsoft.com/en-us/cpp/cpp/data-type-ranges: long, 4 bytes,
// -2,147,483,648 to 2,147,483,647), so a length above INT32_MAX could not be passed there.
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

unsigned fft_measure_lengths(const uint32_t*, unsigned) { return 0; }
bool fft_backend_measures() { return false; }
bool fft_reald_planned_from_wisdom(const FftRealD*) { return false; }
void fft_forget_wisdom() {}

#else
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
//
// The sources in PFFFT v1.3.2 (engine/third_party/pffft, the release's files unchanged):
//   - The lengths: include/pffft/pffft_double.h, lines 68-69, "N=(2^a)*(3^b)*(5^c), a >= 5, b >=0, c >= 0". The test
//     pffftd_is_valid_size (src/pffft_priv_impl.h, FUNC_IS_VALID_SIZE, lines 91-98) divides out factors 5, 3 and 2
//     down to the minimum length, which for a real transform is 2 * SIMD_SZ * SIMD_SZ (FUNC_MIN_FFT_SIZE, lines
//     78-89); the NEON double-precision code holds SIMD_SZ = 4 doubles per vector (src/simd/pf_neon_double.h, line
//     54), so the minimum is 2 * 4 * 4 = 32 = 2^5, hence a >= 5.
//   - The ordered layout: pffft_double.h, lines 177-180: "for real transforms, both 0-frequency and half frequency
//     components, which are real, are assembled in the first entry as F(0)+i*F(n/2+1)" (n/2 in 0-based terms: the
//     Nyquist bin), "Note that the original fftpack did place F(n/2+1) at the end of the arrays".
//   - No scaling: line 149, "Transforms are not scaled: PFFFT_BACKWARD(PFFFT_FORWARD(x)) = N*x".
//   - Sharing: lines 117-119 and 135-137, the setup "is read-only so it can safely be shared by multiple concurrent
//     threads"; input and output "may alias" for pffftd_transform_ordered (line 168).
//   - Alignment: lines 72-74, the pointers "are expected to have an 'simd-compatible' alignment, that is 32 bytes on
//     x86"; VREQUIRES_ALIGN is 0 in src/simd/pf_neon_double.h (line 62) and 1 in pf_avx_double.h (line 62).

#ifdef SCM_PFFFT
#if !defined(__aarch64__) && !defined(_M_ARM64)
#error "PFFFT serves AArch64 builds only: its NEON code takes arrays of any alignment, its AVX code does not"
#endif

namespace {
// The inverse's scratch: kFftLongestMeasured doubles for each thread that runs an inverse, allocated at its first
// inverse and freed when the thread ends; null if the memory cannot be had.
// That is 1048576 * 8 bytes = 8 MiB per such thread, enough for the longest length PFFFT is given here (create()
// hands longer lengths to pocketfft); PFFFT's work area must hold N doubles for a real transform (pffft_double.h,
// lines 152-153, "an area of N (2*N for complex fft) doubles").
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
        f->plan = new pocketfft::detail::pocketfft_r<double>(n);
    } catch (...) {
        delete f;
        return nullptr;
    }
    return f;
}

FftRealD* fft_reald_create_reused(uint32_t n) { return fft_reald_create(n); }

void fft_reald_destroy(FftRealD* f) {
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
    // pocketfft in double precision: the same FFTPACK half-complex order and unpacking as fft_real_forward above.
    std::memcpy(work, in, n * sizeof(double));
    try {
        f->plan->exec(work, 1.0, true);
    } catch (...) {
        std::memset(out, 0, 2 * (n / 2 + 1) * sizeof(double));
        return -1;
    }
    out[0] = work[0];
    out[1] = 0.0;
    for (uint32_t k = 1; k < (n + 1) / 2; ++k) {
        out[2 * k] = work[2 * k - 1];
        out[2 * k + 1] = work[2 * k];
    }
    if (n % 2 == 0 && n > 1) {
        out[n] = work[n - 1];
        out[n + 1] = 0.0;
    }
    return 0;
}

int fft_reald_inverse(const FftRealD* f, const double* in, double* out) {
    const uint32_t n = f->n;
#ifdef SCM_PFFFT
    if (f->setup != nullptr) {
        double* scratch = pffft_inverse_scratch();
        if (scratch == nullptr) {
            std::memset(out, 0, n * sizeof(double));
            return -1;
        }
        // PFFFT's ordered real input: X_0 and X_{N/2} in the first pair, X_1 ... X_{N/2-1} where fft.h has them.
        // X_{N/2} is read first, since out may be in; the imaginary parts of X_0 and X_{N/2} are ignored.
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
    // pocketfft in double precision: packed back into FFTPACK's order and scaled by 1/n, as in fft_real_inverse above.
    out[0] = in[0];
    for (uint32_t k = 1; k < (n + 1) / 2; ++k) {
        out[2 * k - 1] = in[2 * k];
        out[2 * k] = in[2 * k + 1];
    }
    if (n % 2 == 0 && n > 1) out[n - 1] = in[n];
    try {
        f->plan->exec(out, 1.0 / static_cast<double>(n), false);
    } catch (...) {
        std::memset(out, 0, n * sizeof(double));
        return -1;
    }
    return 0;
}

bool fft_planning_configure(bool, const char*, char*, unsigned) { return true; }

#ifdef SCM_PFFFT
const char* fft_backend_text() {
    static const std::string text =
        std::string("PFFFT 1.3.2 (") + pffftd_simd_arch() + ") for its lengths, pocketfft for the others";
    return text.c_str();
}
#else
const char* fft_backend_text() { return "pocketfft"; }
#endif

unsigned fft_measure_lengths(const uint32_t*, unsigned) { return 0; }
bool fft_backend_measures() { return false; }
bool fft_reald_planned_from_wisdom(const FftRealD*) { return false; }
void fft_forget_wisdom() {}
#endif
