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
// FFTW chooses its algorithm by a planner, which can measure: time the candidate algorithms on this computer and keep
// the fastest, about 0.1 s at a few thousand points and 10 to 13 s at 524288. Only the program fft_wisdom measures
// (fft_measure_lengths), every length the pages offer, once per computer, into a wisdom file that the engine and the
// gateway read; the launcher and the start scripts run it before they start the engine (framework_plan.md,
// Section 98). While a program runs nothing is measured: a plan made with fft_reald_create_reused, for a transform run
// segment after segment (the spectrum, the spectrogram), is planned from the wisdom at once, and estimated when the
// wisdom lacks its length; every other plan is estimated, made at once from FFTW's model and 1.17 to 1.36 times slower
// to run (plan Table 149). Without fft_planning_configure every plan is estimated, so that the checks run quickly and
// give the same values every run. oneMKL has no planner to measure: its plans are made at once, and planning and
// wisdom do not apply to it.
//
// A plan may be used by several threads at once; each thread passes its own work and output arrays. Plans may be made
// and destroyed from several threads: FFTW's planner, which is not thread-safe, runs under a lock.
#pragma once

#include <cstdint>

struct FftReal;  // opaque plan

// Plan a forward transform of n real samples. Returns null if n is 0 or memory runs out.
FftReal* fft_real_create(uint32_t n);
void fft_real_destroy(FftReal* f);
uint32_t fft_real_length(const FftReal* f);

// X_k = sum_{n=0}^{N-1} x_n exp(-2 pi i k n / N) for k = 0 ... N/2. out holds 2 * (N/2 + 1) floats as (re, im) pairs;
// work holds N floats. Returns 0, or -1 if the transform could not run (out is then zero).
int fft_real_forward(const FftReal* f, const float* in, float* out, float* work);

// The inverse: x_n = (1/N) sum_k X_k exp(+2 pi i k n / N) from the half spectrum in (re, im) pairs as
// fft_real_forward gives it (the imaginary parts of X_0 and, for even N, X_{N/2} are ignored). out holds N floats.
int fft_real_inverse(const FftReal* f, const float* in, float* out);

// The same in double precision, for long transforms where the float's rounding would limit the dynamic range (the
// deconvolution of a sweep, fra.h). Same conventions and array sizes, in doubles; with FFTW, work is not used.
struct FftRealD;
FftRealD* fft_reald_create(uint32_t n);         // estimated: for a transform run a few times
FftRealD* fft_reald_create_reused(uint32_t n);  // from the wisdom when planning is configured: for many runs
void fft_reald_destroy(FftRealD* f);
int fft_reald_forward(const FftRealD* f, const double* in, double* out, double* work);
int fft_reald_inverse(const FftRealD* f, const double* in, double* out);

// The process's planning, once at the start, before any plan: plan the reused plans from the wisdom file `wisdom`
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

// The default wisdom file of a program (`program`: "engine", whose file fft_wisdom fills and the gateway reads too):
// fftw-wisdom.txt in soundcard-<program> under %LOCALAPPDATA% on Windows, or under $XDG_CACHE_HOME (else ~/.cache) on
// Linux; empty when neither folder is known.
// FFTW's wisdom holds what was measured on this computer and with this build of FFTW: another computer reading it
// would get correct transforms, planned as measured here.
void fft_default_wisdom_path(const char* program, char* path, unsigned len);

// The double-precision backend, for the programs' start message, such as "FFTW 3.3.10 (sse2-avx2-avx2_128), reused
// plans from the wisdom", "oneMKL 2025.0.0, sequential" or "pocketfft".
const char* fft_backend_text();
