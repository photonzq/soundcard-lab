// Scope, spectrum and spectrogram computed from the frames a StreamReader returns: a port of
// frontend/scm_client/processing.py with a plain C-style interface (structures and free functions).
//
// The spectrum follows the conventions of engine/src/spectrum.h, which are those of scipy.signal.welch: periodic
// windows, the mean of each segment removed, segments of nfft samples advanced by the hop, and the one-sided power
// spectrum, in which a sine of amplitude A centred on a bin reads A^2 / 2 (full scale = sample value 1). It is shown in
// dB relative to full scale with a full-scale sine at 0 dBFS (AES17), that is 10 log10(P / 0.5).
//
// Where these conventions come from, precisely:
// - The scaling is SciPy's scaling='spectrum'. In SciPy 1.18.1 (BSD-3-Clause licence),
//   scipy/signal/_spectral_py.py, function _spectral_helper (line 2046 on, which scipy.signal.spectrogram calls for
//   mode='psd', lines 1131-1135), sets scale = 1.0 / win.sum()**2 for 'spectrum' (lines 2276-2277), multiplies
//   conj(X) X by it (line 2316) and then doubles every one-sided bin except DC and, for an even nfft, the Nyquist
//   bin (lines 2317-2322). scipy.signal.welch (line 515) calls csd (lines 681-684), which reaches the same numbers
//   by ShortTimeFFT with scale_to='magnitude' (lines 929-933), a window scaled by 1 / |sum(w)|
//   (scipy/signal/_short_time_fft.py, fac_magnitude, line 1571), and the same doubling of bins 1 .. nfft/2 - 1
//   (_spectral_py.py, lines 944-948).
//   The default detrend='constant' of both removes each segment's mean.
// - The same power spectrum in Heinzel's report: PS(f_m) = 2 |y_m|^2 / S1^2 with S1 = sum(w) (G. Heinzel,
//   A. Ruediger, R. Schilling, "Spectrum and spectral density estimation by the Discrete Fourier transform (DFT),
//   including a comprehensive list of window functions and some new flat-top windows", MPI fuer
//   Gravitationsphysik, 15 February 2002, hdl:11858/00-001M-0000-0013-557A-5, Section 9, Eq. 23, p. 15). Heinzel
//   doubles the DC bin too (p. 15, below Eq. 23); SciPy and this code do not, which changes only bin 0 and bin
//   nfft/2.
// - Why a sine reads A^2 / 2: a sine A cos(2 pi k0 n / N) on bin k0 gives X_k0 = (A / 2) sum(w) (half of its
//   amplitude goes to the negative bin), so |X_k0|^2 / sum(w)^2 = A^2 / 4, and the doubling of the one-sided bin
//   gives A^2 / 2, the sine's mean square.
// - dBFS: "the full scale amplitude (0 dBFS value) is the rms value of a sine wave whose positive peak just reaches
//   positive full scale" (B. Metzler, Audio Measurement Handbook, 2nd ed., Audio Precision, 2005, Section 4,
//   glossary entry "dBFS", p. 146). A full-scale sine has mean square 1/2, hence the division by 0.5.
//
// The main page uses the Spectrogram (the engine computes the scope and the spectrum); the Generator page's output
// preview uses the Scope and the Spectrum. Where the Python code takes None for "leave as it is", the configure
// functions take NaN for a number and -1 for a code.
#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "block_log.h"  // DataPiece: a continuous piece of the frames a reader returned

struct FftRealD;

// ---- windows and helpers ------------------------------------------------------------------------------------------------

// The windows by the engine's window code (spectrum.h, WindowKind): rect, hann, blackmanharris (4 terms), flattop
// (SciPy's), blackmanharris7 (7 terms), hft90d, hft116d, hft144d (Heinzel's flat tops), albrecht7 (Albrecht's
// minimum-sidelobe window, 7 terms); the coefficients are
// engine/src/spectrum.cpp's, with their sources in processing.cpp and in full in spectrum.cpp.
constexpr int kProcWindows = 9;
extern const char* const kWindowNames[kProcWindows];
// Main-lobe half width in bins, the first zero of each window's response (sources in processing.cpp):
// processing.py, LOBE_HALF_WIDTH. The tone and harmonic readings (spectrum_peak here, measure.cpp) sum the power of a
// line over the bins k - h .. k + h, h this half width: the main lobe holds nearly all of a tone's power, the
// sidelobes beyond the first zero only a small rest.
extern const int kLobeHalfWidth[kProcWindows];
int window_code(const char* name);  // the code of a window's name, -1 if it is none of WINDOWS
int window_terms(int kind);
const double* window_coefs(int kind);
// Equivalent noise bandwidth of a periodic cosine-sum window, in bins: the closed form
// NENBW = (a0^2 + sum_{k>=1} a_k^2 / 2) / a0^2 of Heinzel's NENBW = N S2 / S1^2 (Eq. 21, p. 14; derivation in
// processing.cpp), exact for every length N > 2 (K - 1), K the number of terms.
double window_enbw_bins(int kind);
// Periodic ("DFT-even") cosine-sum window of n samples: w[i] = sum_k (-1)^k a_k cos(2 pi k i / n), the window of
// scipy.signal.get_window(..., fftbins=True) and of engine/src/spectrum.cpp, cosine_sum.
void window_values(int kind, uint32_t n, std::vector<double>* out);

// The averaging modes, lengths and cross-spectrum forms by their codes (AVERAGE_MODES, LENGTHS, CROSS_KINDS; the
// modes' and forms' codes are the engine's AverageMode and CrossForm, spectrum.h).
extern const char* const kAverageModes[4];  // linear, exponential, peak, none
extern const char* const kLengths[3];       // unbounded, count, seconds
extern const char* const kCrossKinds[4];    // off, magnitude, real, real_signed
// A cross form's code (spectrum.h, CrossForm: 0, 1, 2 or 5) by its name, -1 for none; the name of a code ("off" for
// none).
int cross_form_of(const std::string& name);
const char* cross_name_of(int form);
int name_index(const char* const* names, int n, const char* s);  // -1 if s is null or not among them

// Frames between segment starts: round(nfft (1 - overlap)), at least 1 (welch_hop_from_overlap). The rounding here
// is round_half_even, as Python's round() in processing.py; the engine's welch_hop_from_overlap uses std::round,
// which rounds a half away from zero. The two differ only when nfft (1 - overlap) is exactly k + 1/2.
int64_t hop_from_overlap(int64_t nfft, double overlap);
// Segments whose data lie within `seconds` of continuous data: max(1, floor((T fs - nfft) / hop) + 1). Derivation:
// m segments of nfft frames, each started hop frames after the one before, span (m - 1) hop + nfft frames; the
// largest m with (m - 1) hop + nfft <= T fs is floor((T fs - nfft) / hop) + 1.
int64_t segments_for_seconds(double seconds, double rate, int64_t nfft, int64_t hop);
// Snap a requested tone frequency to the nearest interior FFT bin k fs / nfft (1 <= k <= nfft / 2 - 1); *bin is -1
// (Python's None) when fs, nfft or the frequency do not allow it, and the frequency is returned as it is.
// A tone on a bin centre is coherently sampled in the sense of IEEE Std 1241-2010, clause 3.1, "coherent sampling",
// Eq. (2), p. 12: J f_s = M f_i with J whole cycles in a record of M samples (here M = nfft, J = k), so that its
// power stays in one bin of a rectangular-windowed segment. Bins 0 and nfft/2 are left out: the mean that each
// segment loses empties bin 0, and at the Nyquist bin the samples of a sine, A cos(pi n + phi) = A cos(phi) (-1)^n,
// carry a level that depends on the phase. The nfft < 4 guard leaves at least one interior bin (nfft / 2 - 1 >= 1).
double snap_to_fft_bin(double freq_hz, double fs, int64_t nfft, int64_t* bin);

// Python's round() and numpy.round: to the nearest integer, halves to even. numpy 2.3.5,
// numpy/_core/fromnumeric.py, round, Notes (lines 3656-3658): "For values exactly halfway between rounded decimal
// values, NumPy rounds to the nearest even value" (BSD-3-Clause licence).
double round_half_even(double x);

// ---- the scope ----------------------------------------------------------------------------------------------------------

// The newest frames of one stream, continuous, for the scope; cleared at a break. `epoch` counts the clearings, so
// that a user of the history notices that the data no longer follow on.
// buf holds a quarter of cap more than cap: new frames go after the newest, and only when that slack is full do the
// frames that stay move to the start (framework_plan.md, Section 104), so that an add no longer moves the whole
// history. The quarter is a design choice: with a slack of cap / 4 the frames that stay move at most once every
// cap / 4 frames added, so the copying costs about 4 frames per frame added at worst, against cap per add before,
// for 25 % more memory.
struct ScopeHistory {
    uint32_t channels;
    uint64_t cap;            // frames the history keeps, the newest
    uint64_t room;           // frames buf holds: cap and the slack
    std::vector<float> buf;  // room x channels
    uint64_t w;              // frames written into buf: the newest frame is frame w - 1
    uint64_t n;              // valid frames, the last n before w
    uint64_t end_index;      // engine index one past the newest frame
    uint64_t epoch;
};

void history_init(ScopeHistory* h, uint32_t channels, uint64_t frames);
// The history made to keep at least `frames` frames, with the newest n it holds, on the layout above: room =
// frames + max(frames / 4, 1), the n frames copied to the buffer's start, w = n. It never shrinks (history_init
// does). The Generator page's preview grows it for a span above a second (framework_plan.md, Section 105).
void history_reserve(ScopeHistory* h, uint64_t frames);
void history_clear(ScopeHistory* h);
void history_add(ScopeHistory* h, uint64_t first_index, const float* data, uint64_t frames, bool after_break);
// The newest min(frames, n) frames (frames x channels); *got is how many.
const float* history_newest(const ScopeHistory* h, uint64_t frames, uint64_t* got);

// Minimum-maximum pairs of y (n values x ch channels) over `pixels` columns: out is ch x (2 pixels). This is the
// display decimation of an oscilloscope's peak-detect view: each pixel column shows the full range of the samples it
// covers, so a spike narrower than a column still shows, which taking every m-th sample would lose. The column edges
// and the rule for an empty column are those of processing.py's minmax, numpy.minimum.reduceat and
// numpy.maximum.reduceat over the edges floor(p n / pixels) (see processing.cpp).
void minmax(const float* y, uint64_t n, uint32_t ch, uint32_t pixels, std::vector<float>* out);

// SCOPE_GENERATOR is the Generator page's preview's phase trigger (interfaces.md, Section 8.10); it has no name in
// kScopeModes, which are the main page's modes.
enum ScopeMode { SCOPE_AUTO = 0, SCOPE_NORMAL = 1, SCOPE_FREE = 2, SCOPE_GENERATOR = 3 };
enum ScopeSlope { SCOPE_RISING = 0, SCOPE_FALLING = 1 };
enum ScopeRun { SCOPE_RUNNING = 0, SCOPE_ARMED = 1, SCOPE_STOPPED = 2 };
extern const char* const kScopeModes[3];   // auto, normal, free
extern const char* const kScopeSlopes[2];  // rising, falling
extern const char* const kScopeRuns[3];    // running, armed, stopped

// A trace: x0 (s, the first value's time from the trigger), dx, the values channels x points, and whether they are
// minimum-maximum pairs.
struct RefScopeTrace {
    double x0, dx;
    uint32_t channels, points;
    bool minmax;
    std::vector<float> values;
};

struct ScopeAccepted {
    int64_t k;  // index of the frame after the crossing
    double c;   // crossing time in frames
};

// Triggered scope.
//
// Modes: auto (trigger, else free-running after a third of a second), normal (trigger only, the last trace stays),
// free (no trigger, newest data). A third of a second is 10 calls of scope_trace without a trigger (processing.cpp)
// at the gateway's default 30 passes a second (gw_core.cpp: G->period = 1 / fps, fps 30 unless set), the count
// processing.py uses; at another display rate the time scales with it. The trigger is a crossing of `level` on
// `channel` with the chosen slope, located between samples by linear interpolation and placed at `position`
// (fraction of the span before the trigger).
// Holdoff: after an accepted trigger, crossings within `holdoff` seconds are ignored, as in an oscilloscope; the
// triggers are accepted in time order over all the data, and the newest accepted trigger with a full span of data
// around it is shown. Run states: running, armed (single: waiting for the first trigger after the arming), stopped
// (the last trace stays).
//
// The generator mode triggers on the phase of a tone or source the engine plays, from its phase reference (code 77,
// interfaces.md, Section 8.10): the phase phi0 (in 1/2^64 of a cycle) holds at frame index0 and advances by step per
// frame, so the chosen phase phi recurs at t_m = index0 + ((phi - phi0) mod 2^64) / step + m 2^64 / step, the times of
// the engine's generator trigger with no output-to-input offset (trig_generator_next, engine/src/trigger.cpp). The
// newest t_m with the pre-trigger frames before it and a full span after it is shown; no sample is examined. Without a
// reference, or with no such t_m in the history before a phase-triggered trace was taken for the present reference, it
// behaves as auto without a trigger. After one was taken (a slow tone, whose period is longer than the history less
// the span), that trace stays until the next t_m gives a full trace, and next_trace_s says how long that takes.
struct Scope {
    double rate;
    uint32_t channels;
    double span;  // s
    int mode;     // ScopeMode
    double level;
    int channel;
    int slope;  // ScopeSlope
    double position;
    double holdoff;  // s
    int run_state;   // ScopeRun
    ScopeHistory history;
    bool has_last;
    RefScopeTrace last;
    uint64_t last_id;           // counts the traces made (Python compares the trace objects themselves)
    std::vector<float> last_raw;  // the raw frames of the trace (frames x channels), for the waveform measurements
    bool has_last_raw;
    int64_t last_first_index;  // -1: none
    uint64_t last_seq;
    int untriggered;  // updates without a trigger in auto mode
    bool triggered;
    // the chain of accepted triggers
    uint64_t epoch;
    bool has_scanned;
    int64_t scanned_to;  // engine index up to which crossings were examined
    std::vector<ScopeAccepted> accepted;  // oldest first
    bool has_arm;
    int64_t arm_index;
    // the generator mode's phase reference and the chosen phase (1/2^64 of a cycle)
    bool has_ref;
    uint64_t ref_index0, ref_phase0, ref_step, ref_phase;
    // A phase-triggered trace was taken for the present reference: while no t_m fits, that trace stays (a slow tone)
    // instead of the free-running one. Let go when the reference changes (scope_set_reference) and when the span or the
    // pre-trigger position changes (scope_configure).
    bool gen_held;
    // While the generator mode waits (no t_m fits now), the seconds until the history holds the next full trace; NaN
    // otherwise.
    double next_trace_s;
};

void scope_init(Scope* s, double rate, uint32_t channels);
// The settings; NaN leaves a number as it is, -1 a mode or a slope.
void scope_configure(Scope* s, double span, int mode, double level, double channel, int slope, double position,
                     double holdoff);
// The generator mode's phase reference (has false: none, step 0 counting as none) and the chosen phase. A change of
// has, of the step or of the phase, or a new (index0, phase0) off the old phase line (a phase jump), lets the held
// trace go; the same reference read again (index0 and phase0 moved along the line) keeps it.
void scope_set_reference(Scope* s, bool has, uint64_t index0, uint64_t phase0, uint64_t step, uint64_t phase);
// The first time t_m at or after t of the reference's phase `phase` (the formula above, as trig_generator_next
// computes it); -1 for a step of 0.
double scope_generator_next(uint64_t index0, uint64_t phase0, uint64_t step, uint64_t phase, double t);
void scope_run(Scope* s);
void scope_stop(Scope* s);
void scope_single(Scope* s);
void scope_feed(Scope* s, uint64_t first_index, const float* data, const DataPiece* pieces, uint32_t n_pieces);
// The trace to show, or the previous one if there is nothing new (null before the first). `pixels` columns.
const RefScopeTrace* scope_trace(Scope* s, uint32_t pixels);
// Forget the last trace (new settings: the next trace follows them).
void scope_forget_last(Scope* s);

// ---- the spectrogram ----------------------------------------------------------------------------------------------------

// Rows of the short-time power spectrum of one channel, in dBFS, for the spectrogram: one windowed FFT segment of
// nfft samples every hop = nfft (1 - overlap) samples, with the conventions of Spectrum. When segments come faster
// than max_rows a second, consecutive segments are combined into one row: the mean of their power, or with peak each
// bin's largest power (framework_plan.md, Section 156.7). At a break the partial segment and the partial row are
// dropped, and the next row is flagged as following a break.
// The levels are those of the spectrum (see the scaling above): scipy.signal.spectrogram with scaling='spectrum' and
// mode='psd' gives the same power per row (_spectral_helper, lines cited above).
constexpr int kSgramMaxRowsPerS = 100;   // the default limit (framework_plan.md, Sections 156.7 and 156.8)
extern const uint32_t kSgramMaxRows[5];  // 100, 50, 25, 10, 5: the limits offered, rows a second
// The rows kept for a page that has not taken them yet: a design choice, 20 s of rows at the default 100 a second.
constexpr int kSgramPendingMax = 2000;
// Rows beyond kSgramPendingMax wait until there are this many more, then the oldest go in one move: dropping one
// row per new row moved the whole backlog 93.75 times a second (performance_review.md). 93.75 is the row rate of the
// default settings at 48 kHz: nfft 2048 at an overlap of 0.75 gives a hop of 512 frames, and 48000 / 512 = 93.75.
// The quarter is a design choice, the same slack as the scope's history.
constexpr int kSgramPendingSlack = kSgramPendingMax / 4;
extern const double kSgramOverlaps[4];  // 0, 0.5, 0.75, 0.875: the overlaps offered, a design choice

struct Spectrogram {
    double rate;
    uint32_t channels;
    uint64_t version;
    uint32_t nfft;
    int window_kind;
    double overlap;
    uint32_t channel;
    std::vector<double> w;
    double sum_w;
    uint32_t hop;
    uint32_t average;   // segments in a row
    uint32_t max_rows;  // rows a second at most, one of kSgramMaxRows
    bool peak;          // a row is each bin's largest power over its segments, not their mean
    std::vector<double> seg;
    uint32_t fill;
    bool has_next;
    uint64_t next_index;
    std::vector<double> acc;
    std::vector<double> db;  // a row's powers, floored in place for their logarithm (db_levels.h)
    uint32_t acc_n;
    bool after_break;
    std::vector<float> rows;  // pending rows, bins values each
    std::vector<uint8_t> flags;
    std::vector<double> times;
    FftRealD* plan;
    std::vector<double> x, X, work;
};

void spectrogram_init(Spectrogram* g, double rate, uint32_t channels);
void spectrogram_free(Spectrogram* g);
// NaN leaves nfft, overlap, channel or max_rows as they are (max_rows also when it is not one of kSgramMaxRows), a
// null or unknown window name the window, and a null combine or one other than "mean" and "peak" the combining.
void spectrogram_configure(Spectrogram* g, double nfft, const char* window, double overlap, double channel,
                           double max_rows, const char* combine);
double spectrogram_row_interval(const Spectrogram* g);  // s between rows
uint32_t spectrogram_bins(const Spectrogram* g);
void spectrogram_feed(Spectrogram* g, uint64_t first_index, const float* data, const DataPiece* pieces,
                      uint32_t n_pieces);
// The rows made since the last call (rows x bins float32), their flags (1: after a break) and the time of the first
// row in s; false if there are none.
bool spectrogram_take(Spectrogram* g, std::vector<float>* rows, std::vector<uint8_t>* flags, double* t0);

// ---- the spectrum -------------------------------------------------------------------------------------------------------

// Averaged spectrum of every channel and, if asked, the averaged cross-spectrum of a pair of channels.
//
// Segments of nfft samples advance by the hop, round(nfft (1 - overlap)); at a break the partial segment is dropped and
// the average goes on. The averaging follows engine/src/spectrum.cpp (process_segment, welch_feed) step for step:
//
// - linear: the mean of the segments since the last clear; with a length N > 0 it stops at N segments (complete) and
//   later segments are formed but not added;
// - exponential: the mean up to N segments, then each new segment weighted by 1/N (time constant N segments);
// - peak: the largest value of each bin;
// - none: the latest segment.
//
// The length is unbounded (linear only: the average runs until it is stopped), a number of segments, or a duration
// converted to segments with segments_for_seconds. `hold` stops adding segments without clearing.
//
// The cross-spectrum of channels a and b is G_ab = conj(X_a) X_b, averaged as a complex number with the same weights
// (peak hold averages it linearly, as engine/src/xspectrum.cpp does), in the one-sided power scaling of the spectrum:
// the same sine of amplitude A on both channels reads A^2 / 2. Noise that the two channels do not share averages out
// of it as 1 / sqrt(N) in magnitude, while what they share stays (E. Rubiola, F. Vernotte, "The cross-spectrum
// experimental method", arXiv:1003.0113 (2010), https://arxiv.org/abs/1003.0113, Section 3, Eq. (11), p. 9: the
// cross terms of <S_yx>_m "decrease proportionally to 1/sqrt(m)"; Section 3.1, Eq. (12), the statistical limit).
// It is shown as |G_ab| (the paper's estimator |<S_yx>_m|, Section 6.2, p. 17) or as the real part of the average
// with the negative values set to zero before the logarithm, the estimator "Re{<Syx>m} if > 0, else set to 0" of
// the paper's Figure 12, p. 21 (Section 6.3's Re<S_yx>_m made positive for a logarithmic plot). In spectrum_dbfs
// the zero then meets the dB floor of 0.5e-30 FS^2, -300 dBFS, which plays the part of the paper's "0+" (Section 6.6,
// p. 21). Section 6.6's own estimator, the average of max(Re S_yx, 0+) taken segment by segment, is a different one
// and is not what this code computes.
enum SpecMode { SPEC_LINEAR = 0, SPEC_EXPONENTIAL = 1, SPEC_PEAK = 2, SPEC_NONE = 3 };
enum SpecLength { LEN_UNBOUNDED = 0, LEN_COUNT = 1, LEN_SECONDS = 2 };
enum SpecCross { XS_OFF = 0, XS_MAGNITUDE = 1, XS_REAL = 2 };

struct Spectrum {
    double rate;
    uint32_t channels;
    uint32_t nfft;
    int window_kind;
    double overlap;
    int mode;       // SpecMode
    int length_by;  // SpecLength
    int64_t count;
    double seconds;
    int cross;  // SpecCross
    int pair[2];
    bool invert;  // channel b with the opposite sign: G_ab = conj(X_a) (-X_b) (plan Section 85.6)
    bool hold;
    uint64_t version;
    std::vector<double> w;
    double sum_w, enbw_bins;
    int64_t hop;
    std::vector<double> seg;  // nfft x channels; made at the first frames, so that a spectrum only configured costs
                              // no more than its window
    uint32_t fill;
    bool has_next;
    uint64_t next_index;
    std::vector<double> scale;  // per bin: 2 / sum_w^2, DC and Nyquist 1 / sum_w^2
                                // (SciPy's 'spectrum' scaling and one-sided doubling, cited at the top of this file)
    bool has_acc;
    std::vector<double> acc;  // channels x bins, not yet scaled (as the engine's accumulator)
    bool has_accx;
    std::vector<double> accx;  // bins complex (re, im)
    int64_t segments;
    int64_t total;  // segments added since the last clear (as segments, but counting on in "none")
    FftRealD* plan;
    std::vector<double> x, X, work;  // X: channels x bins complex of the latest segment
};

void spectrum_init(Spectrum* s, double rate, uint32_t channels);
void spectrum_free(Spectrum* s);
// NaN leaves a number as it is, -1 a code; pair is used when has_pair (a and b as numbers).
void spectrum_configure(Spectrum* s, double nfft, int window_kind, int mode, int length_by, double count,
                        double seconds, int cross, bool has_pair, double pair_a, double pair_b, double overlap);
// Channel b of the pair with the opposite sign (plan Section 85.6); a change starts the average again.
void spectrum_set_invert(Spectrum* s, bool invert);
void spectrum_clear(Spectrum* s);  // drop the average (the partial segment is kept, as the data still follow on)
int64_t spectrum_target(const Spectrum* s);  // N, the engine's average_count: 0 for an unbounded linear average
bool spectrum_complete(const Spectrum* s);
double spectrum_equivalent_segments(const Spectrum* s);  // including the exponential average's startup
// (1 / sum of the squared weights of the segments averaged, the count of independent segments that would give the
// same variance; derivation in processing.cpp)
double spectrum_data_seconds(const Spectrum* s);  // the continuous data the averaged segments span
// ((m - 1) hop + nfft frames for m segments, over the rate)
void spectrum_feed(Spectrum* s, uint64_t first_index, const float* data, const DataPiece* pieces, uint32_t n_pieces);
// One exact nfft-frame block (frames x channels) aligned to a scope trigger, as a single segment.
bool spectrum_feed_triggered(Spectrum* s, const float* frames, uint64_t n);
// One-sided power spectrum of every channel, channels x bins (FS^2); false before the first segment.
bool spectrum_power(const Spectrum* s, std::vector<double>* p);
// Averaged cross-spectrum G_ab of the pair, bins complex (re, im), FS^2; false if there is none.
bool spectrum_cross_power(const Spectrum* s, std::vector<double>* g);
// dBFS of every channel and, as a last row, the cross-spectrum if it is on: rows x bins float32; *rows and *cross
// say how many rows and whether the last is the cross-spectrum. False before the first segment.
bool spectrum_dbfs(const Spectrum* s, std::vector<float>* db, uint32_t* rows, bool* cross);
// Largest tone of a channel of p (channels x bins, from spectrum_power) above skip_hz: frequency (power-weighted
// centre of its main lobe) and level in dBFS (the power in the main lobe over the window's equivalent noise bandwidth
// in bins, so that the level does not depend on where the tone falls between bins). False if there is none.
// Why the division by the noise bandwidth gives the tone's power: by Parseval's relation, sum_k |X_k|^2 =
// N sum_n w[n]^2 x[n]^2, the bins of a windowed sine of amplitude A sum to about (A^2 / 4) N S2 on each side of the
// spectrum whatever its offset from a bin centre (S1 = sum w, S2 = sum w^2; the term in cos(2 omega n) that the
// "about" leaves out is small for a tone well away from DC and Nyquist); in this scaling (2 / S1^2) the one-sided
// bins therefore sum to (A^2 / 2) N S2 / S1^2,
// the sine's power A^2 / 2 times NENBW = N S2 / S1^2 (Heinzel, Eq. 21, p. 14), and nearly all of that sum lies in the
// main lobe.
bool spectrum_peak(const Spectrum* s, const std::vector<double>& p, uint32_t channel, double skip_hz, double* freq_hz,
                   double* level_dbfs);

// Integrate one-sided FFT bin powers p (bins 0 .. nfft/2, sine-scaled FS^2) into IEC 61260-1 base-10
// fractional-octave bands (1, 3, 6, 12 or 24 bands per octave): fc, f_lo, f_hi and level_dbfs for all bands whose
// centre >= max(f_min, df) and upper edge <= f_max (NaN: fs / 2). Fractional bin overlap at each band edge conserves
// total power across adjacent bands, so a full-scale sine reads 0 dBFS in its band, white noise rises at
// +3.01 dB/octave, and pink noise is flat.
// The band frequencies are the base-ten ones of IEC 61260-1:2014: G = 10^(3/10), f_m = f_r G^(x/b) for an odd b and
// f_r G^((2x + 1) / (2b)) for an even b, f_r = 1000 Hz, edges f_m G^(-1/(2b)) and f_m G^(1/(2b)). These are the
// expressions of the open-source python-acoustics, v0.2.6, acoustics/standards/iec_61260_1_2014.py (BSD-3-Clause
// licence): OCTAVE_FREQUENCY_RATIO = 10.0**(3.0/10.0), line 46 ("See equation 1"), exact_center_frequency,
// lines 53-74 ("See equation 2 and 3 of the standard"), lower_frequency, lines 77-92 (equation 4), upper_frequency,
// lines 95-110 (equation 5); the equation numbers are that file's.
// The slopes: a band of b bands per octave is fc (G^(1/(2b)) - G^(-1/(2b))) wide, proportional to fc, so white noise
// (constant power per Hz) gains 10 log10 2 = 3.01 dB per octave of fc, and pink noise (power per Hz proportional to
// 1/f) puts the same power in every band.
void fractional_octave_bands(const double* p, uint32_t n_bins, double fs, int64_t nfft, double enbw_bins,
                             int bands_per_octave, double f_min, double f_max, std::vector<double>* fc,
                             std::vector<double>* f_lo, std::vector<double>* f_hi, std::vector<double>* level_dbfs);

// A real FFT plan of n points, double precision, shared by length and kind (made once, kept until the program ends).
// reused: for a transform run segment after segment (the spectrogram, the spectrum), measured when the gateway
// measures its plans (fft.h, fft_reald_create_reused); otherwise estimated, for a transform run once per call.
FftRealD* fft_plan_d(uint32_t n, bool reused = false);
