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
// Source of the three estimators, with x the analyser's channel A and y its channel B: H. Herlufsen, "Dual Channel
// FFT Analysis (Part I)", Bruel & Kjaer Technical Review No. 1-1984, from p. 3 (Bruel & Kjaer's own PDF,
// https://www.bksv.com/media/doc/bv0013.pdf, also kept by the Internet Archive):
//   - the cross spectrum S_AB(f) = E[A*(f) B(f)], Eq. (2.7), p. 9, the conjugate on the input as in G_xy = conj(X) Y
//     here, and the one-sided G = 2 S for f > 0 and S at f = 0, Eqs. (2.8) and (2.9), p. 10;
//   - the coherence gamma^2(f) = |G_AB(f)|^2 / (G_AA(f) G_BB(f)), p. 16, and, with noise n(t) on the output only,
//     gamma^2 = G_VV / G_BB, Eq. (4.15), p. 30, the share of the output's power linearly related to the input
//     ("Coherent Power = gamma^2(f) G_BB(f)", p. 30);
//   - H1 = G_AB / G_AA, Eq. (4.4), and H2 = G_BB / G_BA, Eq. (4.7), both p. 27, with H1 / H2 = gamma^2, Eq. (4.8);
//   - noise on the output (Section 4.2, p. 29): H1 is unbiased, Eq. (4.12), while H2 = H (1 + G_NN / G_VV)
//     overestimates, Eq. (4.13); noise on the input (Section 4.3, pp. 31-32): H1 = H / (1 + G_MM / G_UU)
//     underestimates, Eq. (4.16), while H2 is unbiased, Eq. (4.17).
// The coherence is the formula of SciPy 1.18.1, scipy/signal/_spectral_py.py, coherence, line 2041,
// Cxy = np.abs(Pxy)**2 / Pxx / Pyy, with Pxx, Pyy from welch and Pxy from csd (lines 2033-2039). It is computed from
// averages: with a single segment it is 1 at every bin whatever the signals, and its bias falls as the equivalent
// count of segments grows.
//
// The caller aligns x with y to a whole frame (the output index n_out = n_in - Delta, plan Eq. 14) and passes the
// remaining fraction of Delta, or any known delay, to xspec_response, which removes it as a linear phase. With a
// periodic stimulus of period nfft (periodic noise or a multitone, generator.h) use the rectangular window and
// hop = nfft: every segment then holds whole periods and there is no leakage. The window, the transforms and the
// averages are in double precision.
// (Why no leakage: a signal of period N is a sum of exp(i 2 pi k n / N) with whole k, and the rectangular window's
// transform over N samples is zero at every other whole bin, so each component lands in its own bin alone; Heinzel's
// report, [H] in spectrum.cpp, Section C.1, p. 30, gives the rectangular window's first zero at 1.00 bin. The
// response y of a linear system to it is periodic too once its transient has died away.)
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
    // The overload rule (xspec_set_overload): a segment in which either input reaches `over` is left out of the
    // average, so that a clipped stretch of signal does not enter it.
    double over;          // the overload level, FS; 0 (the default): no segment is left out
    bool have_over;       // a frame at the overload level has been seen since the last clear
    uint64_t last_over;   // the index of the newest such frame: a segment that holds it is left out
    uint64_t rejected;    // the segments (or records) left out since the last clear
    // The equivalent count (xspec_equivalent): what the linear mean of overlapping segments is worth in independent
    // ones, M = m^2 / D (framework_plan.md, Eq. 578), for the SNR of the averaged estimate (Eq. 575). Two segments j
    // hops apart share frames, and their powers correlate by rho(j hop) = OC(j hop)^2, OC being the window's overlap
    // correlation (spectrum.h); segments one hop after another form a run, and a break, a jump of the index or a
    // segment left out ends the run.
    double* rho_prefix;   // rho_prefix[j] = rho(hop) + rho(2 hop) + ... + rho(j hop), j = 0 .. rho_terms
    uint32_t rho_terms;   // the hops at which two segments still overlap, (nfft - 1) / hop
    uint64_t run_len;     // the segments in the current run so far
    bool have_last;       // a segment has been averaged in the current run (cleared by a break or a segment left out)
    uint64_t last_start;  // the newest segment averaged: its first frame's index (kept across a break)
    double eq_den;        // D, the count's denominator: each segment adds 1 + 2 rho_prefix[min(run_len, rho_terms)]
    uint64_t first_start;  // the first segment averaged since the last clear: its first frame's index
};

bool xspec_init(XSpectrum* s, const WelchConfig* cfg);
void xspec_free(XSpectrum* s);
void xspec_clear(XSpectrum* s);
// The next frames start a new segment, whatever their index (a break in the data that the indices do not show, such
// as a reader's piece after a break, stream_reader.h); the segment being filled is dropped.
void xspec_break(XSpectrum* s);
// Leave out every segment with a frame at or above `fs_level` full scale on either input (0: none left out).
inline void xspec_set_overload(XSpectrum* s, double fs_level) { s->over = fs_level; }
// What the linear mean of the segments so far is worth in independent segments, for white noise: M = m^2 / D with m the
// segments averaged and D = sum over the runs of r segments a hop apart of r + 2 sum_{j=1}^{r-1} (r - j) rho(j hop),
// segments of different runs counted independent. For one run this is the spectrum's count (spectrum.h,
// welch_equivalent_segments; framework_plan.md, Eq. 403), m / (1 + 2 sum_{j>=1} (1 - j/m) rho(j h)); with half overlap
// and the Hann window rho(h) = 1/36 and M tends to 18 m / 19 (framework_plan.md, Eq. 578). Exact where runs are
// separated by more than a segment, as a break or a segment left out separates them at half overlap.
double xspec_equivalent(const XSpectrum* s);

// Feed n frames: x[i * x_stride] and y[i * y_stride] for i < n, aligned, the first at response index first_index
// (a jump in first_index starts a new segment). Returns the segments completed.
uint32_t xspec_feed(XSpectrum* s, const float* x, uint32_t x_stride, const float* y, uint32_t y_stride, uint64_t n,
                    uint64_t first_index);

// One record of n <= nfft frames of each input as a segment of its own (the FRA's per-hit form, framework_plan.md,
// Sections 176.3 and 176.9): x[i * x_stride] weighted by wx[i] and y[i * y_stride] by wy[i] (n values each; null: no
// window), padded with zeros to nfft, transformed and averaged. The configured window and mean removal are not applied
// (the caller removes the inputs' offsets), and the record counts as independent of the others in the equivalent
// count. first_index: the record's first frame (first_start, last_start). False, nothing averaged, if n is 0 or above
// nfft.
bool xspec_add_record(XSpectrum* s, const float* x, uint32_t x_stride, const float* y, uint32_t y_stride, uint32_t n,
                      const double* wx, const double* wy, uint64_t first_index);

inline uint32_t xspec_bins(const XSpectrum* s) { return s->cfg.nfft / 2 + 1; }

// Per bin: H1 (re, im pairs, 2 * bins values), H2 (same), the coherence, and the one-sided power spectral densities
// of x and y in FS^2/Hz. Any pointer may be null. delay_frames is removed: H is multiplied by exp(+2 pi i f d / fs).
// (By the DFT's shift theorem, a y that lags x by d frames carries the factor exp(-2 pi i f d / fs) in every
// cross-spectrum G_xy, f = k fs / nfft at bin k; multiplying by its inverse leaves the response without the delay.
// J. O. Smith III, "Mathematics of the DFT", 2nd ed., section "Shift Theorem", cited in spectrum.h.)
void xspec_response(const XSpectrum* s, double delay_frames, double* h1, double* h2, double* coherence, double* gxx,
                    double* gyy);
