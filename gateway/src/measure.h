// Basic measurements of a waveform and of a spectrum (notes/framework/interfaces.md, Section 15): a port of
// frontend/scm_client/measure.py.
//
// Waveform measurements work on the raw frames of a trace (full scale = 1). Spectrum measurements work on the one-sided
// power spectrum P_k of one channel in FS^2 per bin (a sine of peak amplitude A centred on a bin reads A^2/2), with the
// window's equivalent noise bandwidth B in bins: the power of a tone is the sum of P_k over its main lobe divided by B,
// and the power of noise in a band is the sum of P_k over the band divided by B. Levels in dBFS refer to a full-scale
// sine, so a power P reads 10 log10(2 P) and an rms value s reads 20 log10(s sqrt(2)) (AES17).
//
// The sources of these conventions: the scaling of P_k is SciPy's scaling='spectrum' (processing.h gives the file and
// lines); the division by B is Heinzel's: B = NENBW = N S2 / S1^2 (G. Heinzel, A. Ruediger, R. Schilling, "Spectrum
// and spectral density estimation by the Discrete Fourier transform (DFT), ...", MPI fuer Gravitationsphysik, 2002,
// hdl:11858/00-001M-0000-0013-557A-5, Eq. 21, p. 14), and the power spectral density is the power spectrum over the
// noise bandwidth (Eq. 24, p. 16); that the lobe of a tone sums to its power times B follows from Parseval's relation
// (processing.h, spectrum_peak). The dBFS reference: "the full scale amplitude (0 dBFS value) is the rms value of a
// sine wave whose positive peak just reaches positive full scale" (B. Metzler, Audio Measurement Handbook, 2nd ed.,
// Audio Precision, 2005, glossary, p. 146), so 0 dBFS is an rms of 1/sqrt(2) FS or a power of 1/2 FS^2.
//
// Python's None is NaN in the numbers here and `valid == false` for a whole result; the *_json functions write them
// as the Python gateway does (None as null).
#pragma once

#include <cstdint>
#include <vector>

#include "json.h"

// Main-lobe half width in bins of the windows, by the engine's window code, the first zero of each window's response:
// kLobeHalfWidth of processing.cpp, which also holds the sources, for every window (plan Section 83.4):
// rectangular, Hann, Blackman-Harris (4 terms), SciPy's flat top
// (5 terms), Blackman-Harris (7 terms), HFT90D, HFT116D, HFT144D, Albrecht's minimum-sidelobe window (7 terms);
// `def` for any other code (measure.py, LOBE_BY_CODE).
int meas_lobe_by_code(int code, int def);

// Power gain of the A-weighting at f (Hz), 1 at 1 kHz: the analytic expression of IEC 61672-1, Annex E, with the pole
// frequencies 20.598997, 107.65265, 737.86223 and 12194.217 Hz, the values of the standard's expressions for them to
// eight significant figures (measure.cpp gives the expressions, their derivation and the open-source code that
// computes the same numbers; framework_plan.md, Sections 21 and 167.2).
double a_weighting_power(double f);

struct MeasProduct {
    double freq_hz;
    int order;
    double dbc;  // NaN: the product was left out (its lobe leaves the band or overlaps a tone's lobe)
};

enum MeasImdMethod { IMD_MODULATION = 0, IMD_DIFFERENCE = 1, IMD_POWER = 2 };

struct MeasIntermod {
    bool valid;
    double f_low_hz, f_high_hz, level_low_dbfs, level_high_dbfs;
    std::vector<MeasProduct> products;
    int method;  // MeasImdMethod
    double d2_pct, d3_pct, imd_pct, imd_db;
};

struct MeasMultitone {
    bool valid;
    int tones;
    double total_dbfs, tdn_pct, tdn_db;
};

struct MeasDim {
    bool valid;
    double fq_hz, fs_hz, level_q_dbfs, level_s_dbfs;
    std::vector<MeasProduct> products;  // 9 products from 0.75 to 13.35 kHz
    double d2_pct, d3_pct, dim_pct, dim_db;
};

struct MeasCrosstalk {
    bool valid;
    int from_channel;
    double freq_hz, db;
};

struct MeasHarmonic {
    int n;
    double freq_hz, dbc;
};

// One line of the J-test (framework_plan.md, Section 87): the odd harmonic k of the LSB square wave, at k f_t / 48 with
// f_t the tone at f_s/4. dbc: its power over the tone's (NaN where its lobe leaves the spectrum or overlaps the tone's
// or another line's); expected_dbc: Eq. (187) less the tone's level; floor_dbc: the power the floor puts in a line's
// lobe, over the tone's; above: the line exceeds the floor by the margin; jitter_lo_s, jitter_hi_s: Eq. (325)'s bounds
// on a jitter (peak to peak, s) at the line's offset from the tone, jitter_lo_s NaN for a line within the floor.
struct MeasJtestLine {
    int k;
    double freq_hz, dbc, expected_dbc, floor_dbc;
    bool above;
    double jitter_lo_s, jitter_hi_s;
};

// The J-test reading of one channel (interfaces.md, Section 18.1). jitter_s: the largest lower bound over the lines
// above the floor (NaN when none is above it); bound_s: the largest upper bound over the lines read, the most jitter
// the lines allow, for the page to show when none stands above the floor.
struct MeasJtest {
    bool valid;
    int bits;
    double margin_db, tone_hz, tone_dbfs, rate_hz;
    std::vector<MeasJtestLine> lines;
    double jitter_s, bound_s;
};

struct MeasSpectrum {
    bool valid;
    double f1_hz, level_dbfs;
    std::vector<MeasHarmonic> harmonics;
    double thd_pct, thd_db, thdn_pct, thdn_db, sinad_db, snr_db, enob, noise_dbfs, noise_density_db, noise_a_dbfs,
        snr_a_db, dynamic_range_db, dynamic_range_a_db;
    MeasIntermod intermod;
    MeasMultitone multitone;
    MeasDim dim;
    double band_lo_hz, band_hi_hz;
    bool has_crosstalk;  // the gateway's readout adds the crosstalk to a channel's measurements
    MeasCrosstalk crosstalk;
    bool has_jtest;  // the gateway's readout adds the J-test reading while the user has it on
    MeasJtest jtest;
};

struct MeasWaveform {
    double mean, rms, ac_rms, max, min, pp, crest, rms_dbfs, freq_hz;
    // pulse measurements (Section 51; IEEE 181's state levels): the low and high levels, the first rising and falling
    // edges' 10 to 90 % times (s), the overshoot above the high level (% of the step), the width at 50 % of the step
    // from the first rising crossing to the next falling one (s), and that width over the period from freq_hz (%); NaN
    // where the trace holds no such edge
    // (the state levels by the histogram-mode method of 100 bins, as MATLAB's statelevels computes them by default,
    // and the 10, 50 and 90 % reference levels, which MATLAB's code cites as IEEE Std 181-2003, Section 5.3; the
    // details and the file names are at meas_pulse in measure.cpp)
    double low, high, rise_s, fall_s, overshoot_pct, width_s, duty_pct;
};

// The peak of a correlation against lag (values r[0 .. n-1], value i at lag i - center frames), sought among the lags
// from lo_lag to hi_lag frames: its lag to a fraction of a frame by a parabola through the value of largest magnitude
// there (with positive_only, the largest value) and its neighbours, when that value is a local maximum, the delay
// lag / fs, and the height with the peak's sign, negative when one signal inverts the other (framework_plan.md,
// Sections 51, 85.6 and 145.8). Not valid when the lags sought are all zero (with positive_only, none above zero). The
// correlation page's rows (correlation.cpp) and the page itself (correlation.js, a region's peak) use this rule.
// The parabola through three samples alpha, beta, gamma at -1, 0, +1 peaks at p = (alpha - gamma) / (2 (alpha -
// 2 beta + gamma)) with the height beta - (alpha - gamma) p / 4 (J. O. Smith III, Spectral Audio Signal Processing,
// W3K Publishing, 2011, ISBN 978-0-9745607-3-1, "Quadratic Interpolation of Spectral Peaks",
// https://ccrma.stanford.edu/~jos/sasp/Quadratic_Interpolation_Spectral_Peaks.html, the two boxed equations).
struct MeasCorrelation {
    bool valid;
    double lag_frames, delay_s, peak;
};
MeasCorrelation meas_correlation_peak_range(const float* r, uint32_t n, uint32_t center, double fs, double lo_lag,
                                            double hi_lag, bool positive_only);

// Intermodulation of the two largest tones in the band, or invalid when no second tone lies within `within_db` of the
// largest (a harmonic of the largest, 2 to 5 times its frequency, does not count as a second tone). See measure.cpp.
// The defaults of this and the functions below, a band of 20 Hz to 20 kHz (the audio band of the readout) and the
// limits within_db, min_tones, max_tones and min_separation_db, are measure.py's and each a design choice.
MeasIntermod meas_intermod(const double* p, uint32_t n_bins, double fs, double nfft, double enbw_bins, int lobe,
                           double f_lo = 20.0, double f_hi = 20000.0, double within_db = 20.0);
// Total distortion + noise (TD+N) of a multitone signal in the band, or invalid with fewer than min_tones strong tones.
MeasMultitone meas_multitone_tdn(const double* p, uint32_t n_bins, double fs, double nfft, double enbw_bins, int lobe,
                                 double f_lo = 20.0, double f_hi = 20000.0, double within_db = 12.0, int min_tones = 3,
                                 int max_tones = 64);
// Dynamic intermodulation (DIM 30 / DIM 100): 3.15 kHz square wave plus 15 kHz sine (4:1). Detects the square
// fundamental (~3150 Hz) with its 3rd/5th harmonics and the 15 kHz sine, reads the nine products from 0.75 to
// 13.35 kHz (5 fq - fs .. 9 fq - fs and fs - 4 fq .. fs - fq), and returns their root-sum-square over the 15 kHz sine.
// The method as K. Schiffner, "Collection of Setups for Measurements with the R&S UPV and R&S UPP Audio Analyzers",
// Rohde & Schwarz application note 1GA64_1E, 2014, Section 5.5, pp. 20-21 and Fig. 10, describes it after
// IEC 60268-3 (details at meas_dim in measure.cpp).
MeasDim meas_dim(const double* p, uint32_t n_bins, double fs, double nfft, double enbw_bins, int lobe,
                 double f_lo = 20.0, double f_hi = 20000.0);
// Inter-channel crosstalk from the loudest driven channel to each quieter channel at the driven tone's frequency: one
// entry per channel of p (channels x n_bins).
std::vector<MeasCrosstalk> meas_crosstalk(const double* p, uint32_t channels, uint32_t n_bins, double fs, double nfft,
                                          double enbw_bins, int lobe, double f_lo = 20.0, double f_hi = 20000.0,
                                          double min_separation_db = 20.0);
// The J-test reading (framework_plan.md, Section 87): the tone is the largest line of the spectrum above DC's lobe, the
// J-test's rate four times its frequency, and the lines k = 1, 3 and 35 to 61 (odd) are read against their levels for
// a J-test of `bits` (16 or 24) bits and against the floor beside them; `margin_db` sets how far above the floor a line
// must stand to count. Not valid without a tone.
MeasJtest meas_jtest(const double* p, uint32_t n_bins, double fs, double nfft, double enbw_bins, int lobe, int bits,
                     double margin_db);
// The levels of Eq. (187) relative to the tone, dB: the line k of a J-test of `bits` bits.
double jtest_expected_dbc(int k, int bits);
// Frequency of the largest line of y (NaN if none), from a Hann-windowed FFT zero-padded four times, refined by a
// parabola through the logarithms of the three highest bins (Smith's quadratic interpolation, cited above).
double meas_peak_frequency(const double* y, uint64_t n, double fs);
// Frequency of a line of the trace from its rising crossings after the components slower than it are removed (NaN:
// none); f_hint NaN for none.
double meas_crossing_frequency(const double* y, uint64_t n, double fs, double f_hint);
// Per channel of x (frames x channels, float32 as the stream holds them): mean, rms, ac_rms, max, min, pp, crest,
// rms_dbfs, freq_hz. hints (one per channel, NaN for none, may be shorter or null) as in measure.waveform.
std::vector<MeasWaveform> meas_waveform(const float* x, uint64_t frames, uint32_t channels, double fs,
                                        const double* hints, uint32_t n_hints);
// The measurements of one channel's power spectrum p (bins 0 .. nfft/2) in the band f_lo .. f_hi (limited to fs/2).
MeasSpectrum meas_spectrum(const double* p, uint32_t n_bins, double fs, double nfft, double enbw_bins, int lobe,
                           double f_lo = 20.0, double f_hi = 20000.0, int harmonics = 9);

// The results as JSON values in d, as measure.py's dictionaries (None as null; an invalid result is null).
yyjson_mut_val* meas_intermod_json(yyjson_mut_doc* d, const MeasIntermod* m);
yyjson_mut_val* meas_multitone_json(yyjson_mut_doc* d, const MeasMultitone* m);
yyjson_mut_val* meas_dim_json(yyjson_mut_doc* d, const MeasDim* m);
yyjson_mut_val* meas_crosstalk_json(yyjson_mut_doc* d, const MeasCrosstalk* m);
yyjson_mut_val* meas_jtest_json(yyjson_mut_doc* d, const MeasJtest* m);
yyjson_mut_val* meas_spectrum_json(yyjson_mut_doc* d, const MeasSpectrum* m);
yyjson_mut_val* meas_waveform_json(yyjson_mut_doc* d, const MeasWaveform* m);
