// Cross-spectral estimate of a frequency response from a stimulus x and a response y (noise correlation).
//
// Both signals are cut into segments of nfft frames advanced by hop, windowed, transformed, and the averages of
// G_xx = |X|^2, G_yy = |Y|^2 and G_xy = conj(X) Y are kept per bin, with the averaging modes of spectrum.h (peak hold
// is not meaningful here and behaves as linear). From them:
//
//   H1 = G_xy / G_xx          the estimate unbiased by noise on y (the usual one when the stimulus is known)
//   H2 = G_yy / G_yx          unbiased by noise on x
//   coherence = |G_xy|^2 / (G_xx G_yy), between 0 and 1: the fraction of y's power that is linear in x
//
// The caller aligns x with y to a whole frame (the output index n_out = n_in - Delta, plan Eq. 14) and passes the
// remaining fraction of Delta, or any known delay, to xspec_response, which removes it as a linear phase. With a
// periodic stimulus of period nfft (periodic noise or a multitone, generator.h) use the rectangular window and
// hop = nfft: every segment then holds whole periods and there is no leakage. The window, the transforms and the
// averages are in double precision.
#pragma once

#include <cstdint>

#include "fft.h"
#include "spectrum.h"

struct XSpectrum {
    WelchConfig cfg;  // channels is ignored: one stimulus and one response
    FftRealD* fft;
    double* window;
    double sum_w2;
    float* xseg;  // nfft frames of x and of y
    float* yseg;
    uint32_t fill;
    double* buf;
    double* work;
    double* xs;  // nfft + 2: spectrum of x
    double* ys;  // nfft + 2: spectrum of y
    double* gxx;  // nfft / 2 + 1
    double* gyy;
    double* gxy;  // 2 * (nfft / 2 + 1): re, im
    uint64_t segments;
    uint64_t next_index;
    bool have_index;
};

bool xspec_init(XSpectrum* s, const WelchConfig* cfg);
void xspec_free(XSpectrum* s);
void xspec_clear(XSpectrum* s);

// Feed n frames: x[i * x_stride] and y[i * y_stride] for i < n, aligned, the first at response index first_index
// (a jump in first_index starts a new segment). Returns the segments completed.
uint32_t xspec_feed(XSpectrum* s, const float* x, uint32_t x_stride, const float* y, uint32_t y_stride, uint64_t n,
                    uint64_t first_index);

inline uint32_t xspec_bins(const XSpectrum* s) { return s->cfg.nfft / 2 + 1; }

// Per bin: H1 (re, im pairs, 2 * bins values), H2 (same), the coherence, and the one-sided power spectral densities
// of x and y in FS^2/Hz. Any pointer may be null. delay_frames is removed: H is multiplied by exp(+2 pi i f d / fs).
void xspec_response(const XSpectrum* s, double delay_frames, double* h1, double* h2, double* coherence, double* gxx,
                    double* gyy);
