// Real FFT behind a small C-style interface: make a plan once, transform many blocks with it. The implementation is
// pocketfft (third_party/pocketfft, BSD-3), the same library NumPy uses for numpy.fft, so the engine's spectra can be
// compared with a NumPy reference directly. Another library (FFTW, for example) can replace it behind this interface.
//
// A plan may be used by several threads at once; each thread passes its own work and output arrays.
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
// deconvolution of a sweep, fra.h). Same conventions and array sizes, in doubles.
struct FftRealD;
FftRealD* fft_reald_create(uint32_t n);
void fft_reald_destroy(FftRealD* f);
int fft_reald_forward(const FftRealD* f, const double* in, double* out, double* work);
int fft_reald_inverse(const FftRealD* f, const double* in, double* out);
