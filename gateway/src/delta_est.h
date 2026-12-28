// The offset Delta between the output and input indices, n_in = n_out + Delta (framework_plan.md, Eq. 14 and Sections
// 24.3 to 24.5; interfaces.md, Section 8): a coarse value from the block records of the two rings, and the fine value
// from the cross-correlation of the output frames of a noise burst with the input frames, with the fraction of a frame
// from the slope of the cross-spectrum's phase (a parabola through the peak as the fallback). The method is the loopback
// probe's (engine/diagnostics/loopback_probe.cpp, coarse_offset and fine_offset, with
// engine/src/xcorr.cpp, estimate_delay_curve); a port of frontend/scm_client/delta.py.
//
// The functions on plain arrays and records (delta_correlate, delta_phase_slope_fraction, delta_coarse_from_records,
// delta_output_queue_from_records, delta_loop_estimate) are what the checks compare with the Python code; the ones on
// stream mappings read the rings and call them.
//
// Where the pieces come from: the integer lag is the peak of the plain cross-correlation computed through the FFT
// (the correlation theorem, conj(X) Y transformed back; engine/src/xcorr.cpp cites J. O. Smith III, "Mathematics of
// the Discrete Fourier Transform (DFT)", section "Cross-Correlation", for it, and SciPy's fftconvolve for the zero
// padding); the fraction of a frame is the weighted least-squares slope of the cross-spectrum's phase, derived in
// framework_plan.md, Section 24.6, and in engine/src/delay_fraction.h beside its code; the fallback is the
// three-point parabola through the peak (J. O. Smith III, "Spectral Audio Signal Processing", W3K Publishing, 2011,
// ISBN 978-0-9745607-3-1, section "Quadratic Interpolation of Spectral Peaks",
// https://ccrma.stanford.edu/~jos/sasp/Quadratic_Interpolation_Spectral_Peaks.html: p = (1/2)(alpha - gamma) /
// (alpha - 2 beta + gamma) for the samples alpha, beta, gamma at -1, 0, 1).
#pragma once

#include "delay_fraction.h"

#include <complex>
#include <cstddef>
#include <cstdint>
#include <vector>

#include "block_log.h"

struct StreamMap;

// The result of delta_correlate (scm_client/delta.py, correlate) and, with `delta`, of delta_fine_offset.
struct XcorrResult {
    double lag;              // frames: the integer lag of the peak plus the fraction of a frame
    double peak;             // the correlation at the integer lag of the peak (signed)
    double quality;          // |peak| over sqrt(sum x^2 sum y^2), y over the frames that line up with x
    double ratio;            // |peak| over the largest |r| more than `guard` lags away from it (infinity if none)
    int64_t next_from_peak;  // the lag of that next value minus the peak's
    bool at_edge;            // the peak lies at the first or last lag searched
    double delta;            // delta_fine_offset only: input index minus output index
};

// The newest block records of a stream mapping that cannot have been overwritten, newest first, at most n.
// (64 records by default, a design choice of how many packets' time stamps the medians of the coarse offset and the
// queue take, framework_plan.md, Section 24.5, item 2: "the newest 64 block positions per stream".)
std::vector<BlockRecord> delta_recent_records(StreamMap* s, size_t n = 64);

// Delta from time stamps: an output record says which output index plays at its time (its play position, the output
// ring's index following the device's time line), an input record which input index was recorded at its. The records
// are newest first. The estimate uses the median position of each stream at a common time.
// Empty records, gaps and invalid timestamps are skipped. False if either has no usable record.
bool delta_coarse_from_records(const std::vector<BlockRecord>& out_recs, const std::vector<BlockRecord>& in_recs,
                               double rate, double* coarse);
bool delta_coarse_offset(StreamMap* out_stream, StreamMap* in_stream, double rate, double* coarse);

// The median output queue in seconds over the newest block records: output index minus play position at each write
// (the T_q of framework_plan.md, Eq. 41); false without records.
bool delta_output_queue_from_records(const std::vector<BlockRecord>& out_recs, double rate, double* t_q);
bool delta_output_queue(StreamMap* out_stream, double rate, double* t_q);

// Eq. (41) without the filter's delay, T_q + T_x + T_c + T_p with the two poll intervals (2 ms each by default), and
// Eq. (42), the crossover of an integrating loop with that delay for a phase margin: loop (s) and crossover (Hz).
// The 2 ms polls are the engine's defaults (framework_plan.md, Section 24.1: the capture thread's poll interval,
// --poll-ms, and the processing loop's sleep between passes), so polls = 0.004 s. The margin of 45 degrees is a
// design choice in the middle of the 30 to 60 degrees that K. J. Astrom and R. M. Murray call reasonable ("Feedback
// Systems: An Introduction for Scientists and Engineers", 2nd ed., v3.1.5, 2020, Section 10.3 "Stability Margins",
// p. 10-17, https://www.cds.caltech.edu/~murray/books/AM08/pdf/fbs-loopanal_24Jul2020.pdf); it makes the crossover
// 1 / (8 T).
void delta_loop_estimate(double t_q, double t_x, double* loop_s, double* crossover_hz, double polls = 0.004,
                         double margin_deg = 45.0);

// Cross-correlation r[l] = sum_m x[m] y[m + l] over the lags min_lag .. max_lag (FFT, no circular wrap). The fraction
// of a frame comes from the slope of the cross-spectrum's phase once the integer lag is removed, which a parabola
// through the correlation's peak would bias by up to about a tenth of a frame for broadband noise; the parabola is the
// fallback. False if no lag can be searched.
// (Why the parabola is biased: for white noise filling the band up to half the rate, the expected correlation around a
// delay d = m + delta is sinc(l - d), not a parabola (framework_plan.md, Section 24.6). Smith's three-point vertex
// through sinc(-1 - delta), sinc(-delta) and sinc(1 - delta) gives 0.183 for delta = 0.3, an error of -0.117 frames,
// and its error reaches 0.119 frames at worst over 0 <= delta <= 1/2; Section 24.5 measured 0.12 frames on a
// synthetic delay of 1234.3 frames, against 0.004 for the phase slope.)
bool delta_correlate(const double* x, size_t nx, const double* y, size_t ny, int64_t min_lag, int64_t max_lag,
                     int64_t guard, XcorrResult* out);

// Delta from the burst: output frames start .. start + frames (the burst's middle half is used) against input frames
// around where `coarse` puts them, searching coarse +- window. False if the frames are not (or no longer) in both
// rings; a result with at_edge set means the caller widens the window.
bool delta_fine_offset(StreamMap* out_stream, StreamMap* in_stream, uint32_t out_channel, uint32_t in_channel,
                       int64_t start, int64_t frames, double coarse, int64_t window, int64_t guard, XcorrResult* out);
