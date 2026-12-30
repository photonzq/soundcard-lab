// Real FFT behind a small C-style interface: make a plan once, transform many blocks with it.
//
// The single-precision transform (FftReal) is pocketfft (third_party/pocketfft, BSD-3), the library NumPy uses for
// numpy.fft. The double-precision transform (FftRealD), which the spectra, the FRA and the filters use, is FFTW 3.3.10
// (GPL-2.0-or-later) in a build that links it (SCM_FFTW: the static FFTW of the dependency folder, BUILDING.md),
// oneMKL (Intel Simplified Software License) in a build that links it instead (SCM_MKL: its single dynamic library
// mkl_rt, BUILDING.md; framework_plan.md, Section 94), PFFFT (BSD-style) for its lengths with pocketfft for the
// others in the Android build (SCM_PFFFT: third_party/pffft; framework_plan.md, Section 159.34), and pocketfft
// otherwise. FFTW, oneMKL and pocketfft agree to within a few units of the last bit (framework_plan.md, Section 73).
//
// The libraries, precisely, so that each statement here and in fft.cpp can be checked against its source:
//   - pocketfft: the C++ header pocketfft_hdronly.h of https://github.com/mreineck/pocketfft at commit
//     2b80f5e8f323e5c5f5aa8f4f579265d9c364728d (recorded in engine/third_party/pocketfft/README.md; the vendored file
//     is byte for byte that commit's), 3-clause BSD licence. Its real transform is the class pocketfft_r (line 2704 of
//     that file), whose exec (lines 2731-2732) runs either the FFTPACK-style rfftp::exec (lines 2431-2477) or, for a
//     length with a large prime factor, Bluestein's algorithm (fftblue). NumPy uses the same header for numpy.fft:
//     numpy/fft/_pocketfft_umath.cpp at NumPy's tag v2.5.5 includes "pocketfft/pocketfft_hdronly.h" (line 24) and
//     plans its real transforms with pocketfft::detail::pocketfft_r (line 172).
//   - FFTW 3.3.10, https://www.fftw.org (GPL-2.0-or-later). The manual sections cited in fft.cpp are those of the
//     3.3.10 manual (doc/reference.texi and doc/threads.texi at the tag fftw-3.3.10 of https://github.com/FFTW/fftw3:
//     chapter 4 "FFTW Reference", chapter 5 "Multi-threaded FFTW"), numbered as in the online manual
//     https://www.fftw.org/fftw3_doc/.
//   - PFFFT: https://github.com/marton78/pffft, release v1.3.2 (commit 74d3570c5f29, recorded in
//     engine/third_party/pffft/README.md), a BSD-style licence that carries FFTPACK's notice from UCAR.
//
// Conventions common to every backend: the forward transform is unnormalised, X_k = sum_n x_n exp(-2 pi i k n / N), as
// FFTW's r2c is (FFTW manual, Section 4.3.3 "Real-data DFTs": "FFTW computes an unnormalized transform: computing an
// r2c followed by a c2r transform (or vice versa) will result in the original data multiplied by the size of the
// transform"), and its output is the N/2 + 1 non-negative frequencies of the complex DFT, X_{N-k} = conj(X_k) being
// redundant for real input (Section 4.3.4 "Real-data DFT Array Format"). The inverse here carries the 1/N, so that
// fft_real_inverse(fft_real_forward(x)) gives x back; every backend in fft.cpp applies that factor itself.
//
// FFTW chooses its algorithm by a planner, which can measure: time the candidate algorithms on this computer and keep
// the fastest, about 0.1 s at a few thousand points and 10 to 13 s at 524288 (measured on this project's computers:
// the first measurement of a length took 0.10 s at 1024 points, 0.25 s at 8192 and 11.61 s at 524288 in plan
// Table 149, and 11.2 s at 524288 with FFTW's SSE2 and AVX2 code in plan Section 73.1). Only the launcher measures
// (fft_measure_lengths), every length the pages offer, once per computer, before it starts the engine, into a wisdom
// file that the engine and the gateway read; it loads the package's FFT library for that (SCM_FFT_SHARED, below), and
// an engine started otherwise, as start.ps1 and start.sh start one, estimates the lengths the file lacks
// (framework_plan.md, Sections 98 and 178.6). While a program runs nothing is measured: a plan made with
// fft_reald_create_reused, for a transform run
// segment after segment (the spectrum, the spectrogram), is planned from the wisdom at once, and estimated when the
// wisdom lacks its length; every other plan is estimated, made at once from FFTW's model and 1.17 to 1.36 times slower
// to run (plan Table 149 and Section 98.3: one spectrum segment of two channels took 6.9 against 5.9 us at 1024
// points and 9700.2 against 7133.9 us at 524288, estimated against measured). Without fft_planning_configure every
// plan is estimated, so that the checks run quickly and give the same values every run (FFTW manual, Section 4.3.2
// "Planner Flags": FFTW_ESTIMATE picks a plan by "a simple heuristic" instead of timing, so it depends on nothing that
// varies from run to run). oneMKL has no planner to measure: its plans are made at once, and planning and wisdom do
// not apply to it.
//
// A plan may be used by several threads at once; each thread passes its own work and output arrays. Plans may be made
// and destroyed from several threads: FFTW's planner, which is not thread-safe, runs under a lock. The source of that
// rule is the FFTW manual, Section 5.4 "Thread safety": "the only thread-safe routine in FFTW is fftw_execute (and the
// new-array variants thereof). All other routines (e.g. the planner) should only be called from one thread at a
// time", and "since the plan is not modified by fftw_execute, it is safe to execute the same plan in parallel by
// multiple threads", provided each thread passes its own arrays through a new-array execute function (Section 4.6).
//
// The layer as a library of its own (framework_plan.md, Sections 178.4 to 178.6 and 178.10): in a build with
// SCM_FFT_SHARED, the packages' build and the Android build, this layer and its double-precision library are one
// shared library, scmfft.dll on Windows and libscmfft.so on Linux and Android, beside the programs (in bin/ in a
// package, among the APK's libraries on Android), which export the functions below and keep the library's own
// names (FFTW's) hidden. The functions have C names (extern "C"), so that a program finds them by name, as the launcher
// does when it loads the library itself to measure, and so that a library of another FFT built behind the same
// functions can take the file's place; fft_interface_version says which version of these functions a library exports.
// Nothing of a runtime crosses between a program and the library: the plans are made and destroyed in the library, the
// arrays and the buffers for text are the caller's, and the backend's name is a string the library keeps. Without
// SCM_FFT_SHARED, the default and the checks' build, the layer is linked into each program as before.
#pragma once

#include <cstdint>

#if defined(SCM_FFT_BUILDING_LIBRARY)  // compiling the shared library itself (engine/CMakeLists.txt, scmfft)
#if defined(_WIN32)
#define SCM_FFT_API extern "C" __declspec(dllexport)
#else
#define SCM_FFT_API extern "C" __attribute__((visibility("default")))
#endif
#elif defined(SCM_FFT_SHARED) && defined(_WIN32)  // a program that links the shared library
#define SCM_FFT_API extern "C" __declspec(dllimport)
#else
#define SCM_FFT_API extern "C"
#endif

// The version of the functions below, which a program compares with what fft_interface_version of the library it runs
// with answers, refusing a library of another version rather than calling it wrongly (Section 178.5). It changes when
// a function is added, removed, or changes its arguments or its meaning.
constexpr uint32_t kFftInterfaceVersion = 1;
SCM_FFT_API uint32_t fft_interface_version();

struct FftReal;  // opaque plan

// Plan a forward transform of n real samples. Returns null if n is 0 or memory runs out.
SCM_FFT_API FftReal* fft_real_create(uint32_t n);
SCM_FFT_API void fft_real_destroy(FftReal* f);
SCM_FFT_API uint32_t fft_real_length(const FftReal* f);

// X_k = sum_{n=0}^{N-1} x_n exp(-2 pi i k n / N) for k = 0 ... N/2. out holds 2 * (N/2 + 1) floats as (re, im) pairs;
// work holds N floats. Returns 0, or -1 if the transform could not run (out is then zero). The layout is that of
// FFTW's r2c output, an array of N/2 + 1 interleaved complex values (FFTW manual, Section 4.3.4), and of
// numpy.fft.rfft; Im X_0 is always 0, and so is Im X_{N/2} for even N, since those two bins of a real signal are real
// (the DFT of a real signal is Hermitian, X_{N-k} = conj(X_k), so X_0 and X_{N/2} equal their own conjugates; J. O.
// Smith III, "Mathematics of the Discrete Fourier Transform (DFT), with Audio Applications", 2nd ed., W3K Publishing,
// 2007, ISBN 978-0-9745607-4-8, section "Symmetry", https://ccrma.stanford.edu/~jos/mdft/Symmetry.html).
SCM_FFT_API int fft_real_forward(const FftReal* f, const float* in, float* out, float* work);

// The inverse: x_n = (1/N) sum_k X_k exp(+2 pi i k n / N) from the half spectrum in (re, im) pairs as
// fft_real_forward gives it (the imaginary parts of X_0 and, for even N, X_{N/2} are ignored). out holds N floats.
SCM_FFT_API int fft_real_inverse(const FftReal* f, const float* in, float* out);

// The same in double precision, for long transforms where the float's rounding would limit the dynamic range (the
// deconvolution of a sweep, fra.h). Same conventions and array sizes, in doubles; with FFTW, work is not used.
struct FftRealD;
SCM_FFT_API FftRealD* fft_reald_create(uint32_t n);         // estimated: for a transform run a few times
SCM_FFT_API FftRealD* fft_reald_create_reused(uint32_t n);  // from the wisdom when planning is configured: many runs
SCM_FFT_API void fft_reald_destroy(FftRealD* f);
SCM_FFT_API int fft_reald_forward(const FftRealD* f, const double* in, double* out, double* work);
SCM_FFT_API int fft_reald_inverse(const FftRealD* f, const double* in, double* out);

// The process's planning, once at the start, before any plan: plan the reused plans from the wisdom file `wisdom`
// (read now, and again when a reused plan's length is missing from what was read; null or empty: none), which
// fft_measure_lengths fills, or estimate every plan (measure false). Without FFTW it does nothing. Returns false, with
// the reason in err, when the wisdom file exists but cannot be read; planning is then configured as asked, starting
// without wisdom.
SCM_FFT_API bool fft_planning_configure(bool measure, const char* wisdom, char* err, unsigned errlen);

// The longest transform the pages offer, the gateway's spectrogram (frontend/web/index.html, `sg-nfft`, 1048576); the
// engine's spectrum goes to 524288 (kMaxNfft, engine/apps/engine_main.cpp, line 203). The launcher measures every
// power of two from 16 up to this length (launcher/launcher.cpp, measure_fft), so that no length a page can ask for
// is left to be measured while the engine runs (framework_plan.md, Sections 98.8 and 178.6). The value is the
// longest option of the `sg-nfft` list (index.html, line 528), not a property of FFTW.
constexpr uint32_t kFftLongestMeasured = 1048576;

// For the launcher, after fft_planning_configure: measure each of the `count` lengths that the wisdom lacks, write
// the wisdom file after each, and say so on the console (a line before the first, a line per length with its time, a
// line at the end), each line flushed as it is written. Returns the lengths measured; nothing without FFTW, or when
// planning is not configured with a file. It returns only when every length is measured: the launcher runs it on a
// thread of its own and ends its process when stopped meanwhile.
SCM_FFT_API unsigned fft_measure_lengths(const uint32_t* lengths, unsigned count);

// Whether the backend measures its plans into a wisdom file (FFTW): true where fft_measure_lengths can measure, false
// where every plan is made at once (oneMKL, PFFFT, pocketfft) and planning and measuring do nothing.
SCM_FFT_API bool fft_backend_measures();

// For the checks: whether a plan was planned from the wisdom (a measured plan), and the wisdom held in memory dropped,
// as in a program that has not read the file yet. Without FFTW: false, and nothing.
SCM_FFT_API bool fft_reald_planned_from_wisdom(const FftRealD* f);
SCM_FFT_API void fft_forget_wisdom();

// The default wisdom file of a program (`program`: "engine", whose file the launcher fills and the gateway reads too):
// fftw-wisdom.txt in soundcard-<program> under %LOCALAPPDATA% on Windows, or under $XDG_CACHE_HOME (else ~/.cache) on
// Linux; empty when neither folder is known.
// FFTW's wisdom holds what was measured on this computer and with this build of FFTW: another computer reading it
// would get correct transforms, planned as measured here.
SCM_FFT_API void fft_default_wisdom_path(const char* program, char* path, unsigned len);

// The double-precision backend, for the programs' start message, such as "FFTW 3.3.10 (sse2-avx2-avx2_128), reused
// plans from the wisdom", "oneMKL 2025.0.0, sequential" or "pocketfft".
SCM_FFT_API const char* fft_backend_text();
