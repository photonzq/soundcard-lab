// Meters of a capture stream, computed on every frame (notes/framework/interfaces.md, Section 19): per channel the
// true rms, mean, ac rms, peak, maximum, minimum, peak to peak and crest factor of each update interval; the sound
// level with the frequency weightings Z, A and C and the time weightings Fast (125 ms) and Slow (1 s); the
// equivalent continuous level Leq since a reset; and the largest Fast level, peak, maximum and minimum since that reset.
//
// Levels are in dB relative to full scale with a full-scale sine at 0 dB: 10 log10(2 ms) for a mean square ms (AES17).
// A calibration of the channel later adds its offset to them (Pa, V); the meters themselves stay in full scale.
// The convention, in the AES's own words: "AES17 defines a digital Full Scale and 0 dB FS as the level of a sinewave
// whose peaks reach the largest positive digital code", and "Some incorrectly display full scale sinewaves as -3 dB
// FS", which the AES17-2020 revision set out to end (AES Standards News Blog, "AES17 revision to clarify definition
// of 0 dB FS", posted 9 December 2020, https://www.aes.org/standards/blog/2020/12/aes17-revision-to-clarify-0dbfs,
// read through the Internet Archive's capture of 22 January 2021). A sine of peak 1 has the mean square 1/2, so
// 10 log10(2 ms) reads 0 dB for it (plan Section 23, Eq. 36).
//
// Frequency weightings: the analytic A and C curves of IEC 61672-1, Annex E (poles at 20.598997, 107.65265,
// 737.86223 and 12194.217 Hz), as IIR filters: the poles below 1 kHz by the bilinear transform, the double pole at
// 12194.217 Hz by the bilinear transform prewarped to its own frequency (below sample rates of 27.1 kHz, where that
// frequency is not well below fs/2, by the plain transform, which keeps the filter stable), normalised to 0 dB at 1 kHz. At 48 kHz the
// A filter lies within 0.7 dB of the analytic curve up to 12.5 kHz, 3.0 dB low at 16 kHz and 11.8 dB low at 20 kHz;
// at 96 kHz within 0.2 dB up to 12.5 kHz and 1.4 dB low at 20 kHz (meters_checks in the engine diagnostics).
// (plan Section 23, Eqs. 38 and 39, Table 40 and Figure 36.) The boundary of 27.1 kHz is f_4 / 0.45 = 12194.217 /
// 0.45 = 27098 Hz, the threshold kF4 < 0.45 fs in meters.cpp, added by commit 6875e4a9 when the prewarped pole was
// found outside the unit circle at rates up to 2 f_4 = 24.4 kHz.
// An open-source design of the same filters: endolith/waveform-analysis, waveform_analysis/weighting_filters/
// ABC_weighting.py at commit 3875474a60d0744e06c930dc8485663b6a63bd25, MIT licence, ABC_weighting(), lines 67-71 and
// 82-83 (the same four pole frequencies to 14 or more digits, computed by _derive_coefficients(), lines 171-197, from
// the expressions of IEC 61672-1:2002, clauses 5.4.6, 5.4.9 and 5.4.10 as its comments name them), normalised to
// 0 dB at 1 kHz on lines 96-98, and
// A_weighting(), line 141, which maps every pole by SciPy's plain bilinear_zpk (no prewarping, so its double pole at
// f_4 lands where this file's prewarped one does not).
//
// Peaks (interfaces.md, Section 19.1; framework_plan.md, Sections 155.7 and 155.11): the peak, maximum, minimum, peak to
// peak and crest factor of each interval and the three holds come from the samples (MP_SAMPLES, as before), or from an
// estimate of the band-limited waveform's true peak between them, set by meters_set_peaks for every channel:
// MP_PARABOLA refines each local largest or smallest sample by the parabola through it and its two neighbours, a frame
// late; MP_OVERSAMPLE reads four points a frame in two half-band steps, a Kaiser-windowed sinc of 32 taps (H 16, beta
// 5) at the half frames and one of 8 taps (H 4, beta 7) at the half points of that 2x stream, each normalised to pass
// 0 Hz unchanged, and refines each local extreme of the four points by its parabola. Those points come
// kMeterPeakLag frames after the frames they stand for, so an interval's true extremes are those of the points made
// during it; the samples' own extremes are kept beside them, and a reading is the larger, so that a true peak never
// reads below a sample. A break in the data starts the steps again (their first frames give no points; the samples
// cover them), and a new method starts the holds again. Everything else (rms, levels, the Clipped flag) stays the
// samples'. Flag bit 3 marks an interval whose true peak exceeds full scale while no sample reaches it.
// Why a true peak: the samples of a band-limited signal can miss the peak between them, by up to 3 dB for a tone at a
// quarter of the sample rate with an unlucky phase, and the true peak is measured by oversampling, 4x at 48 kHz
// (ITU-R Recommendation BS.1770-5 (11/2023), "Algorithms to measure audio programme loudness and true-peak audio
// level", Annex 2, p. 18, Sections 1 to 3, and its Attachment 1, p. 20; read from the ITU's PDF,
// https://www.itu.int/dms_pubrec/itu-r/rec/bs/R-REC-BS.1770-5-202311-I!!PDF-E.pdf, through the Internet Archive's
// capture of 18 January 2024). BS.1770's printed 48-tap, 4-phase FIR is "one set of filter coefficients" that meets
// its requirements; the plan found it 1.26 dB down at 0.45 fs (Section 155.3) and chose the Kaiser-windowed sincs
// above instead, with the parabola on the points (Section 155.7, Table 371): a single peak then reads between -0.085
// and +0.033 dB of the true peak up to 0.45 fs, against down to -3.06 dB with BS.1770's taps alone. The taps (Section
// 155.3): H = 16, beta = 5 at the half frames stays within 0.019 dB up to 0.40 fs and 0.038 dB up to 0.45 fs; H = 4,
// beta = 7 at the half points of the 2x stream, where the band fills less than 0.225 of its rate, errs by at most
// 7.5e-4. Two half-band steps cost H1 + 2 H2 = 16 + 8 = 24 multiplies a frame (Eq. 551).
// The parabola is Eq. (549) of plan Section 155.2, the vertex of the parabola through three points, as in J. O. Smith
// III, "Spectral Audio Signal Processing", W3K Publishing, 2011, ISBN 978-0-9745607-3-1, section "Quadratic
// Interpolation of Spectral Peaks", https://ccrma.stanford.edu/~jos/sasp/Quadratic_Interpolation_Spectral_Peaks.html
// (meters.cpp, tp_point, gives the mapping).
//
// Harmonic readings (interfaces.md, Section 26.6), only while switched on: each channel of each update interval is read
// at k f, k = 1 to 10 below 0.49 fs, against a generator tone's phase, by the engine's harmonic demodulator
// (harmonics.h) frame by frame, with whole periods from the interval's first frame or a Hann window over the interval.
// While they are off, or while the tone does not play, nothing is computed for them.
//
// One thread feeds and reads a bank (the engine's processing thread in live.cpp); nothing is allocated after init.
#pragma once

#include <cstdint>

#include "demod.h"
#include "harmonics.h"
#include "sample.h"

constexpr uint32_t kMeterMaxChannels = 16;
constexpr uint32_t kMeterColumns = 48;  // 32 before layout version 3 added the harmonic readings

enum MeterWeighting : uint32_t { MW_Z = 0, MW_A = 1, MW_C = 2 };

// How the peaks are read (meters_set_peaks; plan Section 155.11).
enum MeterPeakMethod : uint32_t { MP_SAMPLES = 0, MP_PARABOLA = 1, MP_OVERSAMPLE = 2 };
// H1 = 16 and H2 = 4 with Kaiser's beta 5 and 7 (meters.cpp, meters_init): the choices of plan Section 155.3, header.
// The lag: the half point after sample p needs the samples up to p + H1, so the first step runs H1 = 16 frames
// behind; the second step needs H2 = 4 points of the 2x stream after its half point, 4 / 2 = 2 frames more.
constexpr int kMeterHb1 = 16;          // MP_OVERSAMPLE's first step: taps on either side of a half frame
constexpr int kMeterHb2 = 4;           // its second step, on the 2x stream
constexpr uint32_t kMeterPeakLag = 18;  // frames between a frame and its four points: 16 + 4 / 2

// The columns of one channel's row in a published result (float32 values).
enum MeterColumn : uint32_t {
    MC_FLAGS = 0,       // 1: valid; 2: the interval held a break in the data; 4: a sample reached full scale;
                        // 8: with MP_PARABOLA or MP_OVERSAMPLE, the true peak exceeded full scale while no sample did
    MC_RMS = 1,         // true rms over the interval (FS)
    MC_MEAN = 2,        // mean (FS)
    MC_AC_RMS = 3,      // rms after removing the mean (FS)
    MC_PEAK = 4,        // largest magnitude (FS)
    MC_MAX = 5,
    MC_MIN = 6,
    MC_PKPK = 7,
    MC_CREST = 8,       // peak / rms
    MC_LZF = 9,         // time-weighted levels at the end of the interval (dB re FS sine)
    MC_LZS = 10,
    MC_LAF = 11,
    MC_LAS = 12,
    MC_LCF = 13,
    MC_LCS = 14,
    MC_LZEQ = 15,       // equivalent continuous levels since the reset
    MC_LAEQ = 16,
    MC_LCEQ = 17,
    MC_LZFMAX = 18,     // largest Fast level since the reset
    MC_LAFMAX = 19,
    MC_LCFMAX = 20,
    MC_PEAK_HOLD = 21,  // since the reset (FS)
    MC_MAX_HOLD = 22,
    MC_MIN_HOLD = 23,
    MC_LEQ_SECONDS = 24,  // time integrated since the reset
    MC_INTERVAL_S = 25,   // length of the interval just published
    // the harmonic readings of the interval (Section 26.6); 27 to 35 are 0 when bit 0 of column 26 is clear
    MC_H_FLAGS = 26,      // 1: a reading of this interval; 2: the harmonic readings are on
    MC_H_FREQ = 27,       // the tone's frequency f (Hz)
    MC_H_LEVEL = 28,      // the fundamental, read coherently (dB re a full-scale sine)
    MC_H_PHASE = 29,      // the fundamental's phase against the tone (degrees, -180 to 180)
    MC_H_THD = 30,        // THD from harmonics 2 to 10 below 0.49 fs (dB)
    MC_H2 = 31,           // harmonics 2 to 5 at 31 to 34 (dBc); kMeterNoLevel for one not read (at or above 0.49 fs)
    MC_H_PERIODS = 35,    // periods used (0 for Hann)
    MC_PEAK_METHOD = 36,  // the MeterPeakMethod that read this row's peaks (layout version 15; 0 before)
};
// -999 dB: a sentinel value, a design choice, far below the level of anything a converter delivers (one 24-bit step,
// 2^-23 FS, in a single frame of a one-second mean at 48 kHz reads 10 log10(2 x 2^-46 / 48000) = -182 dB), so a
// reader can tell "no signal" from a reading.
constexpr float kMeterNoLevel = -999.0f;  // a level of no signal at all

// The recursion (meters.cpp, run) is the transposed direct form II of plan Section 27.3, Eq. 60, the structure of
// SciPy's sosfilt (SciPy v1.18.1, scipy/signal/_sosfilt.pyx, _sosfilt_float, lines 37-42; BSD-3-Clause licence).
struct MeterBiquad {
    double b0, b1, b2, a1, a2;  // y = b0 x + b1 x1 + b2 x2 - a1 y1 - a2 y2, transposed direct form II
    double s1, s2;
};

struct MeterChannel {
    MeterBiquad a[3];        // A weighting
    MeterBiquad c[2];        // C weighting
    double ms_fast[3], ms_slow[3];  // exponential mean squares for Z, A, C
    double leq_sum[3];       // sums of squares since the reset
    double max_fast[3];      // largest Fast mean square since the reset
    double peak_hold, max_hold, min_hold;
    // the current interval
    double sum, sumsq, peak, mx, mn;
    bool clipped;
    // the true peak (MP_PARABOLA, MP_OVERSAMPLE): the extremes of the points and parabolas made in this interval
    double tmax, tmin;
    // MP_OVERSAMPLE's steps: the last 2 kMeterHb1 samples, the newest 16 points of the 2x stream, and how many of each
    // came since the steps started (a break or a new method starts them again)
    float tp_x[2 * kMeterHb1];
    double tp_z[16];
    uint64_t tp_n, tp_zn;
    // the parabola's last two points (a sample or a point of the four), and how many it has (0 to 2)
    double tp_a1, tp_a2;
    uint32_t tp_have;
};

struct MeterBank {
    double fs;
    uint32_t channels;
    double k_fast, k_slow;     // 1 - exp(-1 / (fs tau))
    double interval_s;
    uint64_t interval_frames;
    uint64_t interval_n;       // frames in the current interval
    bool interval_break;       // a break fell into the current interval
    uint64_t leq_frames;       // frames since the reset
    uint64_t next_index;       // index after the last frame fed
    uint64_t published_end;    // end index of the interval last completed
    uint64_t completed;        // intervals completed since init
    MeterChannel ch[kMeterMaxChannels];
    float row[kMeterMaxChannels * kMeterColumns];  // the last completed interval
    // the peaks (meters_set_peaks): the method, and MP_OVERSAMPLE's taps at a half point, each symmetric pair's weight
    uint32_t peak_method;
    double hb1[kMeterHb1], hb2[kMeterHb2];
    // the harmonic readings (meters_harmonics_set, meters_harmonics_reference)
    bool h_on;
    HarmonicsWindow h_window;
    bool h_playing;            // the reference tone plays, and h_ref holds its phase on the input's index
    DemodRef h_ref;
    bool h_pending;            // a change of the tone takes over at input index h_switch
    bool h_next_playing;
    DemodRef h_next;
    uint64_t h_switch;
    uint64_t h_quiet;          // an interval that starts before this index holds a change or its ramp: no reading
    bool h_active;             // the current interval is being read
    uint32_t h_harmonics;      // K of the current interval
    uint64_t h_frames;         // frames the window of the current interval reads, from its first frame
    uint64_t h_periods;        // whole periods in them (0 for Hann)
    uint64_t h_used;           // frames read so far in the current interval
    uint64_t h_fed;            // frames read since init, all intervals together (a check that off costs nothing)
    HarmonicsFit h_fit;
    double h_sums[kMeterMaxChannels][kHarmonicsBasis];
};

// fs in Hz; channels at most kMeterMaxChannels; interval_s the update interval (at least 1 ms).
bool meters_init(MeterBank* m, double fs, uint32_t channels, double interval_s);
// A new interval length; the current interval starts again.
void meters_set_interval(MeterBank* m, double interval_s);
// Start Leq, the largest Fast levels and the holds again.
void meters_reset(MeterBank* m);
// How the peaks are read, for every channel (MeterPeakMethod; anything else is taken as MP_SAMPLES): the holds and the
// steps start again, and the interval under way keeps its samples' extremes and gathers the new method's from now on.
// meters_init sets MP_SAMPLES.
void meters_set_peaks(MeterBank* m, uint32_t method);
// Feed frames (interleaved, m->channels per frame) of one continuous piece starting at index first_index;
// after_break marks a piece that follows a break in the data. Returns the number of intervals completed; the last
// completed interval's values are in m->row.
uint32_t meters_feed(MeterBank* m, const sample_t* x, uint64_t first_index, uint64_t frames, bool after_break);

// The harmonic readings on or off, with their window. Switching them on starts without a reference tone (no reading
// until meters_harmonics_reference gives one); switching them off forgets it; a new window takes effect at the next
// interval. An interval gives no reading (column 26 bit 0 clear) while the tone does not play, when it holds a change
// of the tone (a new frequency, level, start or stop, and the ramp after it) or a break in the data, or when it holds
// fewer than two periods of the tone.
void meters_harmonics_set(MeterBank* m, bool on, HarmonicsWindow window);
// The reference tone's phase on the input's index (harmonics_tone_reference), given whenever the tone changes, the
// offset Delta changes, or the readings are switched on: playing false while the tone does not play (ref may then be
// null). change_index is the input index of the change and quiet_frames the ramp after it during which the tone is
// still changing. A change at or before the frames already fed holds at once; a later one takes over at its index, the
// frames before it keeping the reference they had. Ignored while the readings are off.
void meters_harmonics_reference(MeterBank* m, bool playing, const DemodRef* ref, uint64_t change_index,
                                uint64_t quiet_frames);
// Command 82's checks (interfaces.md, Section 26.6): null if the request (iargs[0] on, iargs[1] the tone, iargs[2] the
// window) is accepted, else the reason (at most 63 characters) with *code 1 (no meters, or the meters are off when
// switching on) or 3 (a tone outside 0 to 3 or an unknown window when switching on). Switching off is always accepted
// while the meters exist.
const char* meters_harmonics_problem(int64_t on, int64_t tone, int64_t window, bool have_meters, bool meters_on,
                                     int32_t* code);

// The magnitude of the digital weighting filter w at frequency f (Hz) for the sample rate fs, 1 at 1 kHz; for checks.
double meters_weighting_gain(double fs, MeterWeighting w, double f);
// The level in dB re a full-scale sine of a mean square, or kMeterNoLevel for none.
float meters_level(double ms);
