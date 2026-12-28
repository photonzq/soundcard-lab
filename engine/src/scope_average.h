// The scope's triggered (time, vector) average: the records of the scope's triggered traces, each resampled to its
// interpolated trigger time and averaged sample by sample, so that what is not locked to the trigger averages away
// while the waveform locked to it stays (framework_plan.md, Section 52; interfaces.md, Section 31).
//
// A record is the span's frames around one trigger: sample i of the average belongs to the fractional input index
// t_trig - pre + i. The input is read at whole frames, so each record is resampled to those times by a windowed sinc
// of kAvgHalf taps on either side (a Kaiser window, beta kAvgBeta), within 0.003 dB of flat up to 0.40 fs and at
// worst -0.39 dB at 0.45 fs, at any fractional shift. The weights are those of the spectrum's averages (spectrum.h):
// a linear mean of up to `count` records (0: until stopped), or an exponential average with time constant `count`
// records, which starts as the mean of the first `count`.
//
// The method and its sources. Averaging time records sample by sample, each aligned to its trigger, is the time (or
// vector) averaging of instruments: an oscilloscope's averaging acquisition mode, which needs a stable trigger
// (Keysight, InfiniiVision 3000 X-Series Oscilloscopes User's Guide, part number 75019-97126, 14th edition, June
// 2022, Chapter 12, "Averaging Acquisition Mode", p. 193), and a dynamic signal analyser's vector averaging, which
// preserves only the signals whose phase repeats from record to record and, on a single channel, needs a trigger
// (Stanford Research Systems, Model SR785 Dynamic Signal Analyzer, Operating Manual and Programming Reference,
// Revision 1.6, September 2023, Chapter 2, "FFT Averaging", "Vector Averaging", pp. 2-24 to 2-25). The noise that is
// not locked to the trigger falls as 1 / sqrt(m) in amplitude after m records (framework_plan.md, Eq. 210).
//
// The resampling is the windowing method of fractional-delay FIR design: the ideal (sinc) interpolator for the delay
// D, truncated by a window whose centre is shifted by the same D, h(n) = w(n - D) sinc(n - D) (V. Valimaki,
// "Discrete-Time Modeling of Acoustic Tubes Using Fractional Delay Filters", doctoral thesis, Helsinki University of
// Technology, Laboratory of Acoustics and Audio Signal Processing, Report 37, December 1995, ISBN 951-22-2880-7,
// Section 3.2.3, "Windowing the Ideal Impulse Response", Eq. (3.39), p. 75; the same section, p. 76, notes that the
// method suits real-time use because the coefficients for a new delay are quickly computed). Here n - D is
// x = j - mu in scope_average.cpp (taps_for), j the frame's offset and mu the record's fractional shift, and the window
// is Kaiser's: w(x) = I0(beta sqrt(1 - (x / H)^2)) / I0(beta) for |x| <= H, H = kAvgHalf (F. J. Harris, "On the use of
// windows for harmonic analysis with the discrete Fourier transform", Proc. IEEE 66(1), 51-83, 1978,
// https://doi.org/10.1109/PROC.1978.10837, Section V-I, "Kaiser-Bessel Window", Eq. (46a), p. 73, which writes
// I0(pi alpha sqrt(1 - (n / (N/2))^2)) / I0(pi alpha): beta = pi alpha and N/2 = H; the same formula is SciPy's
// scipy.signal.windows.kaiser, tag v1.18.1, scipy/signal/windows/_windows.py, function kaiser(), lines 1318-1320,
// BSD-3-Clause licence).
//
// Why H = 16 and beta = 7. A choice of the plan (framework_plan.md, Section 52.6, Table 105: "32 taps, Kaiser
// beta = 7: flat to 0.40 fs"; a flat band nearer 0.5 fs needs more taps and more work per sample). Kaiser's design
// formulas show where the band edge falls. For a lowpass of stopband attenuation and passband ripple A dB Kaiser's
// beta is 0.1102 (A - 8.7) when A > 50, so beta = 7 gives A = 7 / 0.1102 + 8.7 = 72.2 dB, a ripple of
// 10^(-72.2/20) = 2.5e-4; and a filter of N taps and that A has a transition band of
// (A - 7.95) / (2.285 (N - 1) pi) of the Nyquist frequency, (72.2 - 7.95) / (2.285 x 31 x pi) = 0.289 for N = 32, that
// is 0.144 cycles per frame centred on the interpolator's cutoff of 0.5, from 0.428 to 0.572 (SciPy, the same tag,
// scipy/signal/_fir_filter_design.py, kaiser_beta(), lines 38-73, the formula at line 68, and kaiser_atten(), lines
// 76-116, the formula at line 115; SciPy's docstring cites Oppenheim and Schafer, "Discrete-Time Signal Processing",
// pp. 475-476, for them). Below 0.428 cycles per frame the response therefore stays within about the ripple, and
// above it falls off. A port of taps_for and scope_average_gain run over 200 shifts and frequencies up to 0.40 gives
// at most 0.0026 dB (|G - 1| at most 3.0e-4) and at 0.45 at worst -0.386 dB, the figures above, which agree with the
// plan's checks (Section 52.5, Table 104: within 0.0024 dB over 20 shifts; Section 155.3, Table 368: |G - 1| =
// 3.0e-4 up to 0.40 fs and 4.3e-2 up to 0.45 fs). The taps are not normalised to a sum of 1: their sum, the gain at
// 0 Hz, lies between 0.99990 and 1.00000 over the shifts (at most -0.0009 dB), inside that tolerance.
//
// The exponential average takes Average_N = New / N + Average_(N-1) (N - 1) / N, N being the time constant in records,
// the exponential weighting of the SR785 manual (the same Chapter 2, "Exponential Weighting", p. 2-25). Its first N
// records take the weights 1 / m of a plain mean instead (framework_plan.md, Eq. 209), so that the average does not
// start from zero and rise towards the signal over N records.
//
// One thread (the engine's processing thread) calls every function; nothing allocates after scope_average_init.
#pragma once

#include <cstdint>

#include "spectrum.h"

constexpr int kAvgHalf = 16;      // taps on either side of the interpolation point (H; a choice, see above)
constexpr double kAvgBeta = 7.0;  // the Kaiser window's beta (a choice, see above)

enum ScopeAverageMode : uint32_t { SAVG_OFF = 0, SAVG_LINEAR = 1, SAVG_EXPONENTIAL = 2 };

struct ScopeAverage {
    uint32_t channels;
    uint64_t max_frames;
    ScopeAverageMode mode;
    uint32_t count;     // linear: records in a complete average (0: until stopped); exponential: the time constant
    uint64_t span;      // frames in a record (the scope's span)
    uint64_t pre;       // frames before the trigger
    double* acc;        // channels * max_frames, channel c at acc + c * span
    uint64_t records;   // records in the average
    uint64_t skipped;   // records not added: a break in their frames, or their frames overwritten
    bool held;          // stopped by the user: records are not added
    uint64_t generation;  // incremented at every setting and clear
};

bool scope_average_init(ScopeAverage* a, uint32_t channels, uint64_t max_frames);
void scope_average_free(ScopeAverage* a);
// New settings (the average starts again). span at most max_frames, pre at most span.
bool scope_average_set(ScopeAverage* a, ScopeAverageMode mode, uint32_t count, uint64_t span, uint64_t pre);
void scope_average_clear(ScopeAverage* a);
inline bool scope_average_on(const ScopeAverage* a) { return a->mode != SAVG_OFF; }
// A linear average of `count` records is complete and takes no more.
inline bool scope_average_complete(const ScopeAverage* a) {
    return a->mode == SAVG_LINEAR && a->count > 0 && a->records >= a->count;
}
// The frames a record needs: first_frame(t) to first_frame(t) + record_frames() - 1, interleaved, for a trigger at
// fractional index t.
uint64_t scope_average_first_frame(const ScopeAverage* a, double trigger_time);
inline uint64_t scope_average_record_frames(const ScopeAverage* a) { return a->span + 2 * kAvgHalf; }
// Add one record: x holds record_frames() interleaved frames from first_frame(trigger_time). Returns false when the
// average takes no record now (held or complete).
bool scope_average_add(ScopeAverage* a, const float* x, double trigger_time);
// The average as interleaved 32-bit frames (span of them) into out.
void scope_average_frames(const ScopeAverage* a, float* out);
// The interpolation's response at frequency f (cycles per frame) for a shift mu in [0, 1): for the checks.
double scope_average_gain(double f, double mu);
