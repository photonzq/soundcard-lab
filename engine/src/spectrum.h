// Streaming averaged spectrum (Welch's method) for interleaved multichannel frames.
//
// Conventions follow scipy.signal.welch, so a Python reference gives the same numbers: periodic ("DFT-even")
// windows, the mean of each segment removed (detrend_mean), segments of nfft samples advanced by hop, and the mean of
// |X_k|^2 over the segments. welch_density gives the one-sided power spectral density in FS^2/Hz, FS being full scale
// (sample value 1); welch_power gives the one-sided power spectrum in FS^2, in which a sine of amplitude A centred on a
// bin reads A^2 / 2.
//
// The SciPy counterpart, line by line (SciPy 1.18.1, BSD-3-Clause, https://github.com/scipy/scipy at tag v1.18.1):
//   - scipy/signal/_spectral_py.py, welch (lines 515-687), returns csd(x, x, ...).real (lines 682-687); its default
//     window is 'hann_periodic' and its default detrend 'constant', the mean (lines 515-516). csd (lines 690-972)
//     cuts segments of nperseg samples starting at 0 and advancing by hop = nperseg - noverlap (lines 932-937; the
//     default noverlap is nperseg // 2, line 912), forms conj(X) Y (its comment at line 934, and
//     ShortTimeFFT.spectrogram returning Sx * Sy.conj() with the arguments swapped, _short_time_fft.py line 1404),
//     doubles every bin but DC and, for even nfft, Nyquist (line 947), and takes the mean over the segments
//     (lines 961-962).
//   - The scaling lives in scipy/signal/_short_time_fft.py: fac_psd = 1 / sqrt(sum(w^2) / T) (lines 1593-1594, with
//     T = 1/fs) for 'density' and fac_magnitude = 1 / |sum(w)| (line 1571) for 'spectrum'; squared, these are the
//     factors 1 / (fs sum w^2) and 1 / (sum w)^2 of welch_density and welch_power.
//   - get_window(window, Nx, fftbins=True) gives the periodic window by default (_windows.py, lines 2388 and 2556,
//     sym = not fftbins), the "DFT-even" window of G. Heinzel et al. ([H] in spectrum.cpp), Eq. 18, p. 12:
//     w_j = w_{N-j}.
//   - The mean removed per segment is procedure 4 of [H], Section 11, p. 20 ("Compute the average of each segment
//     (before applying the window function) and subtract that average from the data points").
// The scalings themselves are [H] Eq. 23, p. 15 (power spectrum, 2 |y_m|^2 / S1^2) and Eq. 24, p. 16 (power
// spectral density, 2 |y_m|^2 / (fs S2)), S1 = sum w and S2 = sum w^2 (Eqs. 19 and 20, p. 12). [H] applies the
// factor 2 to the DC bin as well and explains why it ignores the distinction (pp. 15-16); this code follows SciPy and
// leaves DC and Nyquist undoubled, as the one-sided spectrum G(f) = 2 S(f) for f > 0 and S(f) at f = 0 is defined in
// H. Herlufsen, "Dual Channel FFT Analysis (Part I)", Bruel & Kjaer Technical Review No. 1-1984, Eqs. (2.8) and
// (2.9), p. 10.
// The averaging of segments is Welch's method (P. D. Welch, "The use of fast Fourier transform for the estimation of
// power spectra: A method based on time averaging over short, modified periodograms", IEEE Transactions on Audio and
// Electroacoustics 15(2), 70-73, 1967, https://doi.org/10.1109/TAU.1967.1161901, the reference [1] of SciPy's
// welch, _spectral_py.py lines 609-611; [H], Section 10, p. 17, describes it as "Welch's method of averaging modified
// periodogramms").
//
// Precision: the window, the transform (double-precision FFT) and the averages are in double, so the analysis adds a
// floor far below that of a 24-bit converter; the frames themselves are float32, which holds 24-bit samples exactly.
// (A 24-bit sample is an integer k with |k| <= 2^23 times 2^-23; k needs at most 24 significant bits, and single
// precision has a precision of 24 bits, the 23 stored fraction bits and the implicit integer bit: Intel 64 and IA-32
// Architectures Software Developer's Manual, order no. 325462-093US, September 2026, Vol. 1, Table 4-2, p. 4-5, with
// IEEE 754's single format.)
// Windows (WindowKind; the coefficients and their sources are in spectrum.cpp, window_fill_d): the 4-term
// Blackman-Harris window's sidelobes reach -92 dB, which can hide distortion products near a strong tone; the 7-term
// Blackman-Harris window's stay below -180.05 dB and Albrecht's minimum-sidelobe 7-term window's below -180.47 dB,
// at the cost of a wider main lobe. SciPy's flat top steps at the
// segment's ends (w(0) = -4.21051e-4), so a tone between bins leaks a skirt that falls only 6 dB per octave and
// changes from segment to segment with the tone's phase there; Heinzel's flat tops HFT90D, HFT116D and HFT144D are
// continuous at the ends, so their sidelobes fall 18 dB per octave from -90.2, -116.8 and -144.1 dB
// (framework_plan.md, Section 63).
//
// Averaging (WelchConfig.average): AVG_LINEAR is the mean of the segments since the last clear, and with
// average_count = N > 0 it stops at N segments (welch_complete); AVG_EXPONENTIAL starts as the mean and then weights
// each new segment by 1/N, a time constant of N segments; AVG_PEAK_HOLD keeps the largest value of each bin;
// AVG_NONE shows the latest segment. A zero-initialised configuration gives the unbounded linear mean.
// The reported equivalent segment count (welch_equivalent_segments) is what the average is worth in independent
// segments, 1/q with q = sum_i sum_k v_i v_k rho(t_k - t_i), v_i being the segments' weights (they sum to 1), t_i their
// start indices and rho(s) = OC(s)^2, the square of the overlap correlation of two windows s samples apart,
// OC(s) = sum_n w[n] w[n + s] / sum_n w[n]^2 over the n where both lie in the segment ([H] Eq. 27, p. 19; [H] in
// spectrum.cpp). For white noise the powers |X_k|^2 of two segments, and the products conj(X_a) X_b of two independent
// channels, correlate by rho (Gaussian noise assumed; framework_plan.md, Sections 84.4 and 101). Without overlap, q is
// the sum of squared weights: 1/m for the mean of m segments; and for the exponential mean, whose weights are equal at
// N segments and then take a new-sample weight a = 1/N, a^2 / (1 - (1-a)^2) = 1 / (2N - 1) once settled. Segments
// after a break (welch_break, so every triggered segment of the vector average) are counted independent of those
// before; segments more than kOverlapLagsMax hops apart are counted independent too.
// Why rho = OC^2 (framework_plan.md, Section 101.2, Eqs. 401 to 403): for white noise of variance sigma^2, the
// transforms of one channel's segments s samples apart correlate as E conj(X_k) X'_k = sigma^2 L(s) exp(-i 2 pi k s /
// N), L(s) = sum_n w[n] w[n + s], while E |X_k|^2 = sigma^2 L(0); for jointly Gaussian, circular complex values the
// covariance of the powers is the squared magnitude of that correlation, cov(|X|^2, |X'|^2) = |E conj(X) X'|^2, so
// the powers correlate by (L(s) / L(0))^2 = OC(s)^2, the phase factor dropping out. For the product of two
// independent channels the two correlations multiply, with the same result. The variance of the weighted mean
// sum_i v_i P_i is then var(P) sum_i sum_k v_i v_k rho(t_k - t_i) = var(P) q, the variance of 1/q independent
// segments of equal weight. For m segments of equal weight on the hop grid h this is plan Eq. 403,
// m / (1 + 2 sum_{j>=1} (1 - j/m) rho(j h)). [H] Eq. 27, p. 19, writes OC for the overlap r = 1 - s/N as
// sum_{j=0}^{rN-1} w_j w_{j+(1-r)N} / sum_{j=0}^{N-1} w_j^2, which is OC(s) with s = (1 - r) N.
//
// Holding (welch_hold): while held, segments are still formed on the hop grid but not added, and the average stays as
// it was; continuing adds again, so "until stopped" is a linear average with N = 0 that the user holds and continues.
//
// Cross-spectrum (welch_set_cross): the average of G_ab = conj(X_a) X_b of two of the channels, from the transforms
// already made, with the same weights (peak hold averages it linearly). Noise that the two channels do not share
// averages away as 1 / sqrt(M), M the equivalent count above (Rubiola and Vernotte, arXiv:1003.0113, Sections 3 and 6).
// Precisely: E. Rubiola and F. Vernotte, "The cross-spectrum experimental method", arXiv:1003.0113v1 [physics.ins-det]
// (2010), https://arxiv.org/abs/1003.0113: Section 3, Eq. (11), p. 9, the average of m cross-spectra is the common
// part's spectrum plus cross terms that "decrease proportionally to 1/sqrt(m)", and Eq. (12), the statistical limit
// sqrt(<S_yy>_m <S_xx>_m / m); Section 6.2.1, p. 18, the magnitude of the average for noise the channels do not share,
// E{<Z>_m} = sqrt(pi / (4m)) = 0.886 / sqrt(m) of the geometric mean of the two spectra. The paper writes
// S_yx = (1/T) <Y X*>, the conjugate on the first channel's transform, as G_ab = conj(X_a) X_b does here. Its m counts
// independent spectra; with overlap the equivalent count M above takes its place (plan Section 101.2).
//
// Data must be continuous: welch_feed compares each call's first index with the index expected after the previous
// call and starts a new segment if they differ. The caller starts one as well at a break that the block records show
// (blocks_continuous_from in block_log.h). Welch preallocates its buffers in welch_init. The FFT backend allocates
// transform scratch space on each call (fft.cpp).
#pragma once

#include <cstdint>

#include "fft.h"
#include "sample.h"

enum WindowKind : uint32_t {
    WIN_RECT = 0,
    WIN_HANN = 1,
    WIN_BLACKMAN_HARRIS = 2,    // 4 terms (Harris 1978), sidelobes -92 dB
    WIN_FLATTOP = 3,            // SciPy's flat top (5 terms): its ends step
    WIN_BLACKMAN_HARRIS_7 = 4,  // 7 terms, sidelobes below -180 dB
    WIN_HFT90D = 5,             // Heinzel's flat tops, continuous at the ends: sidelobes -90.2 dB,
    WIN_HFT116D = 6,            // -116.8 dB
    WIN_HFT144D = 7,            // and -144.1 dB (the main page's default)
    WIN_ALBRECHT7 = 8,          // Albrecht's minimum-sidelobe window, 7 terms: sidelobes -180.468 dB
};
constexpr uint32_t kWindowKinds = 9;  // the window codes are 0 to kWindowKinds - 1
// The most earlier segments the equivalent count follows the overlap with: the highest overlap taken, 96.875 %,
// needs 31; a smaller hop would count segments further back as independent.
// (Two segments j hops apart share samples while j h < nfft, so a segment overlaps the (nfft - 1) / h before it; at
// the highest overlap, h = nfft / 32, that is (nfft - 1) / (nfft / 32) = 31 for every power-of-two nfft >= 32. The
// value 256 is a design choice, a bound above that which keeps the count exact for every hop h >= nfft / 256 (plan
// Sections 101.2 and 132.2) and the per-segment loop in process_segment short.)
constexpr uint32_t kOverlapLagsMax = 256;
// The highest overlap the spectrum takes, 31/32, the pages' highest: the hop stays at least nfft/32 frames, which
// bounds the analysis on the engine's command thread and the overlap's copy, and keeps the equivalent count exact
// (framework_plan.md, Section 132). The engine refuses a higher one from any client, and the gateway, which compiles
// this header too, refuses it with the reason.
// 0.96875 = 31/32 = 1 - 1/32 exactly in binary, so welch_hop_from_overlap gives h = round(nfft / 32) = nfft / 32 for
// every power-of-two nfft >= 32, and the comparison in welch_overlap_ok has no rounding at its edge.
constexpr double kWelchMaxOverlap = 0.96875;
inline bool welch_overlap_ok(double overlap) { return overlap >= 0.0 && overlap <= kWelchMaxOverlap; }
enum AverageMode : uint32_t { AVG_LINEAR = 0, AVG_EXPONENTIAL = 1, AVG_PEAK_HOLD = 2, AVG_NONE = 3 };
// CROSS_REAL_SIGNED: the real part with its sign, as linear values rather than dB, for the page's linear level axis
// (framework_plan.md, Section 96). Forms 3 and 4 were the pair's correlation against lag, which moved to the
// correlation page's averager (correlation.h; framework_plan.md, Section 145.9): they are refused as out of range.
enum CrossForm : uint32_t { CROSS_OFF = 0, CROSS_MAGNITUDE = 1, CROSS_REAL = 2, CROSS_REAL_SIGNED = 5 };
inline bool cross_form_ok(uint32_t f) { return f <= CROSS_REAL || f == CROSS_REAL_SIGNED; }

struct WelchConfig {
    uint32_t nfft;
    uint32_t hop;  // samples between segment starts; nfft / 2 for 50 % overlap (see welch_hop_from_overlap)
    uint32_t channels;
    WindowKind window;
    double sample_rate;
    bool detrend_mean;
    AverageMode average;     // AVG_LINEAR when zero-initialised
    uint32_t average_count;  // N: the linear average stops at N segments (0: never); the exponential's time constant
    bool reject_overload;    // leave out of the average a segment holding a sample at or above 0.999 FS
                             // (0.999 FS = 20 log10 0.999 = -0.0087 dBFS: a choice, plan Section 51.2, Eq. 196,
                             // and Table 102 of Section 51.9, which names a user-set threshold as the other case)
    bool vector;             // average the complex spectra, each rotated to its trigger (welch_set_shift), not the
                             // powers: the power of the FFT of the time-averaged frame (Section 52)
};

struct Welch {
    WelchConfig cfg;
    FftRealD* fft;
    double* window;   // nfft
    double sum_w;     // sum of the window
    double sum_w2;    // sum of its squares
    float* segment;   // channels * nfft, channel c at segment + c * nfft
    uint32_t fill;    // samples per channel in the segment
    double* buf;      // nfft: one windowed channel
    double* work;     // nfft
    double* spec;     // nfft + 2: complex spectrum of one channel
    double* spec_a;   // nfft + 2: the spectrum of cross channel a in the current segment
    double* spec_b;   // nfft + 2: of channel b
    double* acc;      // channels * (nfft / 2 + 1): the running average of |X_k|^2
    double* xacc;     // 2 * (nfft / 2 + 1): the running average of conj(X_a) X_b (re, im)
    double* vacc;     // vector average: channels * 2 * (nfft / 2 + 1), the running average of X_k (re, im)
    double* rot;      // vector average only: 2 * (nfft / 2 + 1), the segment's rotation to its trigger (cos, sin),
                      // shared by the channels (performance_review.md, "Suggested optimizations", C21)
    double shift;     // vector average: frames from the trigger to the next segment's start, 0 to 1
    CrossForm cross_form;
    uint32_t cross_a, cross_b;
    bool cross_invert;  // channel b with the opposite sign: G_ab = conj(X_a) (-X_b) (plan Section 85.6)
    bool held;
    uint64_t segments;    // segments in the average (linear: at most average_count)
    uint64_t rejected;    // segments left out since the average started, for a clipped sample (reject_overload)
    uint64_t clip_end;    // reject_overload: 1 + the index of the newest sample at or above 0.999 FS fed since the
                          // last break or clear, 0 for none; a segment clipped when it lies past the segment's first
    uint64_t skip_before; // latest-frame mode: a segment ending before this index is checked for clipping but not
                          // transformed, since a later one is published first; live.cpp sets it before each feed, 0:
                          // none (framework_plan.md, Section 104)
    uint64_t skipped;     // segments so left untransformed since the average started
    bool skip_ahead;      // latest-frame mode published after the feed, without overload rejection: of the segments a
                          // feed completes only the last can stay, so the others are not transformed; live.cpp sets it
    // The equivalent count (above): ovl_extra is q less the sum of squared weights, the overlap's share of q, kept as
    // each segment enters; ovl_w and ovl_t hold the weights and start indices of the newest segments a new one can
    // overlap, oldest first.
    double ovl_extra;
    double* ovl_rho;      // ovl_lags values: OC(j hop)^2, j = 1 .. ovl_lags
    double* ovl_w;        // ovl_lags
    uint64_t* ovl_t;      // ovl_lags
    uint32_t ovl_lags;    // the earlier segments a new one can overlap: (nfft - 1) / hop, at most kOverlapLagsMax
    uint32_t ovl_n;       // segments held in ovl_w and ovl_t
    uint64_t next_index;  // index expected at the next call
    bool have_index;
    uint64_t seg_first_index;  // index of segment[0]
    uint64_t acc_first_index;  // index range of the data in acc
    uint64_t acc_end_index;
};

const char* window_name(WindowKind w);
// Fill w[0 .. n-1] with the periodic window; returns false for an unknown kind.
bool window_fill(WindowKind kind, uint32_t n, float* w);
bool window_fill_d(WindowKind kind, uint32_t n, double* w);

// The hop for an overlap given as a fraction of the segment: round(nfft (1 - overlap)), at least 1 and at most nfft.
// The engine and the page use the same rule, so a count of segments covers the same duration on both sides.
uint32_t welch_hop_from_overlap(uint32_t nfft, double overlap);

bool welch_init(Welch* s, const WelchConfig* cfg);
void welch_free(Welch* s);
// Drop the average and the partial segment.
void welch_clear(Welch* s);
// Drop the partial segment only, because the next data do not follow on.
void welch_break(Welch* s);
// Feed n_frames interleaved frames whose first frame has index first_index; returns the segments added.
uint32_t welch_feed(Welch* s, const sample_t* frames, uint64_t n_frames, uint64_t first_index);
inline uint32_t welch_bins(const Welch* s) { return s->cfg.nfft / 2 + 1; }
inline double welch_bin_hz(const Welch* s) { return s->cfg.sample_rate / s->cfg.nfft; }
// One-sided power spectral density of a channel, FS^2/Hz, welch_bins values. Zero before the first segment.
void welch_density(const Welch* s, uint32_t channel, double* out);
// One-sided power spectrum of a channel, FS^2 (a bin-centred sine of amplitude A reads A^2 / 2).
void welch_power(const Welch* s, uint32_t channel, double* out);

// The linear average has reached its count; further segments are ignored until welch_clear.
bool welch_complete(const Welch* s);

// The equivalent noise bandwidth of the window in bins: N sum(w^2) / (sum w)^2.
// ([H] in spectrum.cpp, Eq. 21, p. 14, "NENBW = N S2 / (S1)^2"; times the bin width fs/N it is the ENBW in Hz, Eq. 22,
// which is also the ratio of welch_power to welch_density.)
double welch_enbw_bins(const Welch* s);

// What the average is worth in independent segments, overlapping segments counted by their overlap (see above); 0
// before the first segment.
double welch_equivalent_segments(const Welch* s);

// Hold (true) or continue (false) the average.
void welch_hold(Welch* s, bool held);
// The vector average: the next segment starts `frames` (0 to 1) after its trigger; its spectrum is rotated by
// exp(-i 2 pi k frames / nfft) before it is averaged, which aligns it to the trigger to a fraction of a frame.
// This is the DFT's shift theorem, DFT_k[x(n - Delta)] = exp(-i 2 pi k Delta / N) X(k) (J. O. Smith III, "Mathematics
// of the Discrete Fourier Transform (DFT), with Audio Applications", 2nd ed., W3K Publishing, 2007, ISBN
// 978-0-9745607-4-8, section "Shift Theorem", https://ccrma.stanford.edu/~jos/mdft/Shift_Theorem.html), applied with
// Delta = `frames`: the segment s[n] = x(t_trig + frames + n) delayed by `frames` is r[n] = x(t_trig + n), the record
// as it would have started at the trigger (plan Section 52.3, Eq. 215; without the rotation the frames would disagree
// by up to a frame, which lowers a tone at frequency f by sin(pi f) / (pi f), f in cycles per frame, Section 52.2,
// Eq. 213). For a fraction of a frame the linear phase is exact for a component on a bin and approximate between bins.
inline void welch_set_shift(Welch* s, double frames) { s->shift = frames; }

// Average the cross-spectrum of channels a and b (form CROSS_MAGNITUDE, CROSS_REAL or CROSS_REAL_SIGNED), or stop
// (CROSS_OFF); the average starts again. With invert, channel b is taken with the opposite sign, G_ab = conj(X_a)
// (-X_b), for an input that inverts the common signal: the real part then sees it in phase (plan Section 85.6).
// Returns false for a form out of range, a channel out of range or a = b.
bool welch_set_cross(Welch* s, CrossForm form, uint32_t a, uint32_t b, bool invert = false);
// The averaged cross-spectrum, one-sided, in the power scaling (density = false: FS^2, so that a sine common to both
// channels of amplitude A reads A^2 / 2) or the density scaling (FS^2/Hz), as welch_bins (re, im) pairs.
// (A bin-centred sine A cos(2 pi k0 n / N + theta) in both channels gives X_a = X_b = (A/2) exp(i theta) sum(w) at k0,
// so conj(X_a) X_b / (sum w)^2 = A^2 / 4, doubled to A^2 / 2 for the one-sided spectrum; the scalings are those of
// welch_power and welch_density, as SciPy's csd scales its cross-spectrum as welch scales a power spectrum.)
void welch_cross(const Welch* s, bool density, double* out);
