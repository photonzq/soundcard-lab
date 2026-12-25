// Output signals as functions of the output index (framework plan, Section 18).
//
// A generator is a set of sources. Each source computes the frame of output index n from its settings alone, is
// added to the output channels in its channel mask, and has its own start and stop index with raised-cosine ramps,
// and optionally a burst gate (on for burst_on frames out of every burst_period). Because every frame is a function
// of its index, any client can recompute the stimulus of any frame from the settings, and the lock-in or frequency
// response computes its reference phase the same way.
//
// Sources:
//   SRC_TONE          DDS sine (64-bit phase accumulator); a frequency change at a chosen index keeps the phase
//                     continuous. A multitone of a few tones is several tone sources; a dense one is a table.
//   SRC_STEPPED_SINE  a schedule of tones with settling, a measuring window, ramps and gaps.
//   SRC_NOISE         white noise, uniform or Gaussian, counter-based.
//   SRC_PINK          pink noise, Voss-McCartney with counter-based rows, so still a function of the index.
//   SRC_WAVE          square, pulse, triangle and sawtooth, band-limited: every discontinuity of the waveform or of
//                     its slope gets a windowed-sinc correction placed at its exact time, which the 64-bit phase
//                     gives, so harmonics above fs / 2 fold back only at about -140 dB; the passband reaches about
//                     0.40 fs.
//   SRC_DC            a constant, only on request (plan, Section 18, rule 4).
//   SRC_SWEEP         exponential, synchronized exponential or linear sine sweep, once or repeated.
//   SRC_TABLE         a table played either sample by sample at the table's own rate (exact; periodic noise, a
//                     multitone on FFT bins, a maximum-length sequence) or at any frequency as one cycle of an
//                     arbitrary waveform: by harmonic synthesis (precise, alias-free) or, for previews, by linear
//                     or cubic interpolation.
//   SRC_PASS          the pass-through (framework plan, Section 30): input frames n - L of one input channel, from the
//                     raw or the filtered input ring, times a gain. The render thread copies them for each block into
//                     the generator's pass block (passthrough.h) before gen_render, with a gate that is 0 on missing
//                     frames and ramps at their ends; this source only reads that block.
//   SRC_CONTROL       a control output: a value of a fast lock-in demodulator (X, Y, R or theta) or the feedback
//                     controller's actuator value, times a scale plus an offset, as an output level. The render
//                     thread takes the newest value at each block and the source moves linearly to it over the block.
//
//   SRC_STREAM        frames a client writes ahead into a playback ring (playback.h), such as a long WAV file the
//                     gateway reads from disk: one frame per output frame, up to 8 channels, each onto its own
//                     outputs with its own gain (both set live by the client); a raised-cosine ramp of the source's ramp time when the client pauses, flushes for a
//                     seek, or falls behind (then it resumes by itself once frames are there again), and the source
//                     ends once the client's end of file has been played.
//
// The pass-through, the control outputs and the streams are not functions of the output index: they depend on the
// input or on what a client writes.
// Modulation (gen_mod.h; framework_plan.md, Section 100): each source records the row (filter slot) it plays in, and the
// generator's modulation block, when it has one (gen_mod_attach), holds each row's amplitude and angle parts. While some
// row is modulated, gen_render works in chunks of kGfBlock frames, the rows in the order of gen_mod_order (a row after
// the rows that modulate it): what a row plays after its filter is multiplied by its factor g[n], and a tone or a table
// played as one cycle adds its phase term Phi[n] to its phase after its filter's response at the carrier.
// Precision. Every source is computed in double and rounded once to the float32 output (about -150 dB of the
// amplitude): sines come from std::sin of the 64-bit phase, tables built from spectra use the double-precision
// inverse FFT, and the band-limiting kernel of the waves stops at about -140 dB.
//
// Threading: gen_render is called by the render thread only. Sources are added before the stream starts, or by the
// render thread through the command queue (gen_commands.h) for tones; sources that own a table (SRC_TABLE,
// SRC_STEPPED_SINE) allocate in gen_add_* and must be prepared outside the render thread.
#pragma once

#include <cstdint>

#include "gen_filter.h"
#include "gen_mod.h"
#include "nco.h"

constexpr uint32_t kMaxSources = 16;
// The band-limited edges' kernel: zero crossings on each side, as generator.cpp tabulates it (gen_mod.cpp stretches it).
constexpr int kGenEdgeHalfWidth = 48;
// A cycle-mode table keeps all its harmonics; each frame sums at most this many (the render thread's budget, as the
// 4096-sample table of before allowed; plan Section 57) and none above 0.45 fs.
constexpr uint32_t kMaxCycleHarmonics = 2047;
// The harmonics all the sources together play, a second: 2047 a frame at 192 kHz, 4094 at 96 kHz, 8188 at 48 kHz (the
// user's choice; framework_plan.md, Section 133.4). Fixed, so that the played waveform does not depend on the computer.
constexpr double kHarmonicsPerSecond = 2047.0 * 192000.0;

enum SourceKind : uint32_t {
    SRC_NONE = 0,
    SRC_TONE = 1,
    SRC_STEPPED_SINE = 2,
    SRC_NOISE = 3,
    SRC_PINK = 4,
    SRC_WAVE = 5,
    SRC_DC = 6,
    SRC_SWEEP = 7,
    SRC_TABLE = 8,
    SRC_PASS = 9,
    SRC_CONTROL = 10,
    SRC_STREAM = 11,
};

struct PlaybackView;  // playback.h

enum PassRing : uint32_t { PASS_FILTERED = 0, PASS_RAW = 1 };

// What a control output plays (SRC_CONTROL).
enum ControlQuantity : uint32_t {
    CQ_X = 0,           // a fast demodulator's X, FS rms
    CQ_Y = 1,           // its Y, FS rms
    CQ_R = 2,           // its magnitude, FS rms
    CQ_PHASE = 3,       // its phase, rad
    CQ_CONTROLLER = 4,  // the feedback controller's actuator value, in the actuator's units
};

// The pass-through's frames for the block being rendered, written by the render thread before gen_render
// (passthrough.h). data[r] holds `frames` frames of `channels` input channels from ring r (null: that ring is not
// read), and gate[r] a factor from 0 to 1 per frame (0 on missing frames, raised-cosine ramps at their ends).
struct PassBlock {
    const float* data[2];
    const float* gate[2];
    uint32_t channels;
    uint32_t frames;
};

enum WaveShape : uint32_t {
    WAVE_SQUARE = 0,    // duty sets the pulse width; zero mean: high 2A(1 - duty), low -2A duty
    WAVE_TRIANGLE = 1,  // duty sets the symmetry (the rising fraction of the cycle); from -A to +A
    WAVE_SAWTOOTH = 2,  // rising from -A to +A, then a step down; a falling one has a negative amplitude
};

enum SweepKind : uint32_t {
    SWEEP_EXPONENTIAL = 0,   // phase 2 pi f1 L (exp(t / L) - 1), L = T / ln(f2 / f1)
    SWEEP_SYNCHRONIZED = 1,  // the same with L = round(f1 T / ln(f2 / f1)) / f1, so harmonics stay in phase (Novak)
    SWEEP_LINEAR = 2,        // phase 2 pi (f1 t + (f2 - f1) t^2 / (2 T))
};

enum TablePlay : uint32_t {
    TABLE_NATIVE = 0,    // frame n plays table[(n - start) mod length]: exact, any length
    TABLE_LINEAR = 1,    // DDS phase over one table cycle, linear interpolation: low precision, for previews
                         // (a 64-point sine errs by 1.1e-3, -59 dB)
    TABLE_CUBIC = 2,     // DDS phase, 4-point cubic (Catmull-Rom): low precision, for previews (1.2e-5, -98 dB)
    TABLE_HARMONIC = 3,  // the table's harmonics, synthesised exactly from the DDS phase in double and limited to
                         // 0.45 fs at the current frequency: no aliasing, error near float32 rounding; costs about
                         // two nanoseconds per harmonic per frame. The table's mean is left out (use SRC_DC).
};

enum MultitonePhases : uint32_t { PHASES_SCHROEDER = 0, PHASES_RANDOM = 1, PHASES_ZERO = 2 };

struct ToneState {
    uint64_t index0;  // index at which phase0 holds
    uint64_t phase0;  // 64-bit phase at index0 (2^64 = one cycle)
    uint64_t step;    // phase step per frame, nco_step(f, fs)
    bool pending;     // a change of frequency or phase waits at pending_index
    uint64_t pending_index;
    uint64_t pending_step;
    uint64_t pending_jump;  // phase added at the change (0 for a phase-continuous retune)
};

struct StepSchedule {
    uint32_t n;
    // n frequencies, n 64-bit phase steps, n dwells and n + 1 starts, in the schedule's own allocation (one free)
    double* freq;
    uint64_t* step;
    uint64_t* dwell;           // frames of each step's measuring window: they may differ (framework_plan.md, Section 90)
    uint64_t* begin;           // each step's first frame after the prelude, begin[0] = 0; begin[n] the last step's end
    uint64_t settle;           // frames from the step's start to its measuring window (includes the ramp-up)
    uint64_t ramp;             // frames of each raised-cosine ramp
    uint64_t gap;              // frames of silence after the ramp-down
    uint64_t pilot;            // optional noise burst before the first step
    uint64_t prelude;          // pilot and the following silence
};

struct SweepState {
    SweepKind kind;
    double f1, f2;      // Hz
    double L;           // exponential: the rate constant in seconds
    uint64_t frames;    // sweep length in frames
    uint64_t fade;      // raised-cosine fade at each end, frames
    uint64_t period;    // frames from one sweep's start to the next; 0 = once
};

struct Source {
    SourceKind kind;
    uint32_t channel_mask;  // bit c: added to output channel c
    uint32_t slot;          // the row (filter slot) it plays in, for its modulation (gen_mod.h); kNoSlot: none
    double amplitude;       // peak amplitude, full scale = 1 (noise: rms; DC: the value)
    uint64_t start_index;
    uint64_t stop_index;  // the ramp-out starts here; UINT64_MAX: never
    uint32_t ramp_frames;
    uint64_t burst_period;  // 0: no burst gate
    uint64_t burst_on;      // frames on in each period, ramps included
    ToneState tone;         // SRC_TONE and SRC_WAVE
    WaveShape shape;        // SRC_WAVE
    double duty;            // SRC_WAVE: pulse width or symmetry, 0 < duty < 1
    StepSchedule* steps;    // SRC_STEPPED_SINE; owned by the generator
    uint64_t seed;          // SRC_NOISE, SRC_PINK
    uint32_t gaussian;      // SRC_NOISE: 1 Gaussian, 0 uniform
    SweepState sweep;       // SRC_SWEEP
    float* table;           // SRC_TABLE; owned by the generator
    double* coef;           // SRC_TABLE, TABLE_HARMONIC: C_k = A_k - i B_k for k = 1 .. n_coef (re, im pairs); owned
    uint32_t n_coef;
    uint32_t table_len;
    TablePlay table_play;
    // Phases counted from output frame 0 rather than from the source's start (interfaces.md, Section 8.6): a
    // natively played table reads sample n mod L. Tones and waves carry it in their phase (see gen_commands.cpp).
    uint32_t coherent;
    uint32_t from_start;  // 1: native table starts at sample 0 at start_index rather than frame 0 (SRK_TABLE)
    // The filter of the source's slot (gen_filter.h): a tone's or DC's response, a stepped sine's per step, a streaming
    // kind's filters; the memory it owns travels with the source. All zero: unfiltered.
    GfSource gf;
    // SRC_PASS: the input channel and the ring (PassRing); the gain is the amplitude.
    uint32_t pass_input;
    uint32_t pass_ring;
    // SRC_CONTROL: the quantity (ControlQuantity) and the fast demodulator; the scale (FS per unit) is the amplitude.
    uint32_t ctl_quantity;
    uint32_t ctl_demod;
    double ctl_offset;  // FS, added after the scale
    double ctl_from;    // the value at the start of the block being rendered
    double ctl_to;      // the value at its end (the newest one)
    uint32_t ctl_have;  // a value has been taken
    uint32_t ctl_held;  // the newest value was not valid, so the last one is held
    // SRC_STREAM: the playback ring's view (owned by the engine, counted in its users), each channel's outputs and gain
    // as the last block ended (a change the client makes is faded in over the next block), the pause ramp's length and
    // position in frames (0 silent, play_ramp playing), whether the source holds back because the ring ran low, and
    // the client's last flush it has carried out.
    PlaybackView* play;
    uint32_t play_out[8];
    float play_gain[8];
    uint32_t play_channels;
    uint32_t play_starving;
    uint32_t play_ramp;
    uint32_t play_pos;
    uint64_t play_flush_seen;
    uint32_t play_low_water;  // frames the ring must hold, past a block, for a starved source to resume
    // SRC_TABLE, TABLE_HARMONIC: the band's lowering over fs that the harmonics' budget sets for this block (0: none),
    // used as amplitude modulation's cut is (framework_plan.md, Section 133.4)
    double budget_cut;
};

struct Generator {
    uint32_t channels;
    uint32_t sample_rate;
    uint32_t n_sources;
    Source src[kMaxSources];
    CosTable table;  // interpolated cosine table (nco.h)
    GenMod* mod;     // the rows' modulation (gen_mod.h), null without; made by gen_mod_attach, freed by gen_free
    PassBlock pass;  // the pass-through's frames for the block being rendered (zeros: none)
    uint32_t harmonics_frame;  // the harmonics a frame the sources play in the block being rendered (Section 133.4)
};

void gen_init(Generator* g, uint32_t channels, uint32_t sample_rate);
void gen_free(Generator* g);

// Add a source; each returns the source's number or -1. Times are in frames of output index; ramp in frames.
int gen_add_tone(Generator* g, uint32_t channel_mask, double freq_hz, double amplitude, double phase_rad,
                 uint64_t start_index, uint64_t stop_index, uint32_t ramp_frames);
// Stepped sine: step k starts at start_index + prelude + begin[k], at phase 0, with a raised-cosine ramp-up inside the
// settling time and a ramp-down after its measuring window, begin[k + 1] = begin[k] + settle + dwell_k + ramp + gap.
// The first form gives every step the same dwell; the second each step its own, dwells[k] frames (framework_plan.md,
// Section 90).
int gen_add_stepped_sine(Generator* g, uint32_t channel_mask, const double* freqs, uint32_t n, double amplitude,
                         uint64_t settle, uint64_t dwell, uint64_t ramp, uint64_t gap, uint64_t start_index);
int gen_add_stepped_sine_dwells(Generator* g, uint32_t channel_mask, const double* freqs, const uint64_t* dwells,
                                uint32_t n, double amplitude, uint64_t settle, uint64_t ramp, uint64_t gap,
                                uint64_t start_index);
// The step that frame `rel` after the prelude falls in: k with begin[k] <= rel < begin[k + 1], or n after the last step.
uint32_t gen_step_at(const StepSchedule* st, uint64_t rel);
// The FRA's noise pilot alone (framework_plan.md, Section 89): a stepped sine without steps, whose schedule holds a
// pilot of `pilot` frames with raised-cosine edges of `ramp` frames, followed by `gap` frames of silence, after which
// the source has ended. The caller sets the source's seed, as for a stepped sine's pilot.
int gen_add_pilot(Generator* g, uint32_t channel_mask, double amplitude, uint64_t pilot, uint64_t ramp, uint64_t gap,
                  uint64_t start_index);
int gen_add_noise(Generator* g, uint32_t channel_mask, double rms, uint64_t seed, bool gaussian, uint64_t start_index,
                  uint64_t stop_index, uint32_t ramp_frames);
// Pink noise of the given rms, -3 dB per octave from fs / 2^17 up, as a sum of 16 held random rows and a white one.
int gen_add_pink(Generator* g, uint32_t channel_mask, double rms, uint64_t seed, uint64_t start_index,
                 uint64_t stop_index, uint32_t ramp_frames);
// Band-limited square, triangle or sawtooth; duty in (0, 1) (0.5 for a symmetric square or triangle).
int gen_add_wave(Generator* g, uint32_t channel_mask, WaveShape shape, double freq_hz, double amplitude, double duty,
                 double phase_rad, uint64_t start_index, uint64_t stop_index, uint32_t ramp_frames);
int gen_add_dc(Generator* g, uint32_t channel_mask, double value, uint64_t start_index, uint64_t stop_index,
               uint32_t ramp_frames);
// Sine sweep from f1 to f2 over `frames` (for SWEEP_SYNCHRONIZED the length is rounded, see gen_sweep_frames), with
// raised-cosine fades of `fade` frames inside it; repeated every `period` frames if period > 0.
int gen_add_sweep(Generator* g, uint32_t channel_mask, SweepKind kind, double f1, double f2, uint64_t frames,
                  double amplitude, uint64_t fade, uint64_t period, uint64_t start_index);
// The table is copied. TABLE_NATIVE plays it frame by frame; the others play one table cycle at freq_hz.
int gen_add_table(Generator* g, uint32_t channel_mask, const float* table, uint32_t length, TablePlay play,
                  double freq_hz, double amplitude, uint64_t start_index, uint64_t stop_index, uint32_t ramp_frames,
                  double phase_rad = 0.0);
// Periodic noise of period `length` (a power of two): flat (pink = false) or falling 3 dB per octave between f_lo
// and f_hi, random phases from the seed, scaled to the rms; played natively, so an FFT of `length` frames sees every
// bin of the band and no leakage.
int gen_add_periodic_noise(Generator* g, uint32_t channel_mask, uint32_t length, bool pink, double f_lo, double f_hi,
                           double rms, uint64_t seed, uint64_t start_index, uint64_t stop_index, uint32_t ramp_frames,
                           bool speech = false);
// Periodic noise with the male speech spectrum of IEC 60268-16:2020 Table A.4, the test noise of the speech
// transmission index's levels (framework_plan.md, Section 106.9): each base-10 octave from 125 Hz to 8 kHz holds its
// table level exactly over the period's bins inside f_lo to f_hi, pink within the octave, nothing outside the seven
// octaves; random phases from the seed, scaled to the rms, built once when it is added and played natively.
int gen_add_sti_speech_noise(Generator* g, uint32_t channel_mask, uint32_t length, double f_lo, double f_hi,
                             double rms, uint64_t seed, uint64_t start_index, uint64_t stop_index,
                             uint32_t ramp_frames);
// Multitone on the bins of a period of `length` frames (a power of two): each frequency is moved to the nearest bin
// k fs / length; amplitudes per tone (peak, full scale = 1); phases Schroeder, random or zero. *crest_factor, if not
// null, receives the table's peak over its rms.
int gen_add_multitone(Generator* g, uint32_t channel_mask, uint32_t length, const double* freqs, const double* amps,
                      uint32_t n, MultitonePhases phases, uint64_t seed, uint64_t start_index, uint64_t stop_index,
                      uint32_t ramp_frames, double* crest_factor);
// Maximum-length sequence of order m (2 to 20), period 2^m - 1, values +-amplitude, played natively.
int gen_add_mls(Generator* g, uint32_t channel_mask, uint32_t order, double amplitude, uint64_t start_index,
                uint64_t stop_index, uint32_t ramp_frames);

// The pass-through: input channel `input` of ring `ring` (PassRing) times `gain`, on the output channels of the mask.
int gen_add_pass(Generator* g, uint32_t channel_mask, uint32_t input, uint32_t ring, double gain, uint64_t start_index,
                 uint64_t stop_index, uint32_t ramp_frames);
// A control output: scale * value + offset, the value being `quantity` (ControlQuantity) of fast demodulator `demod`.
int gen_add_control(Generator* g, uint32_t channel_mask, uint32_t quantity, uint32_t demod, double scale,
                    double offset, uint64_t start_index, uint64_t stop_index, uint32_t ramp_frames);

// A stream (SRC_STREAM): the frames of `play`'s ring, each channel on the outputs and with the gain the ring's header
// gives it, times `amplitude`; channel_mask is the outputs the client means to use, for the engine's bookkeeping.
// ramp_frames is also the length of the ramps at a pause, a flush and an underrun (10 ms when it is 0, which starts
// the stream at its first frame without a ramp). The view's users are not counted here (the caller does).
int gen_add_stream(Generator* g, PlaybackView* play, uint32_t channel_mask, double amplitude, uint64_t start_index,
                   uint64_t stop_index, uint32_t ramp_frames);

// Gate a source on for `on` frames out of every `period` frames from its start, with its own ramps inside the on time.
bool gen_set_burst(Generator* g, int source, uint64_t period, uint64_t on);

// Change a tone's or a wave's frequency at output index at_index; the phase continues unless phase_jump_rad is not 0.
// One change can be pending at a time; returns false if one is, or if at_index lies before the source's reference.
bool gen_retune(Generator* g, int source, double freq_hz, double phase_jump_rad, uint64_t at_index);
// The same at once, for a knob's step (framework_plan.md, Section 154): the frequency changes at at_index and the phase
// runs on; a change already reached by then is made the tone's own first, and one still waiting beyond at_index is
// replaced. Returns false for a source without a phase or an index before the tone's reference.
bool gen_retune_now(Generator* g, int source, double freq_hz, uint64_t at_index);

// Render `frames` frames of output index first, first + 1, ... into out (interleaved, channels per frame).
void gen_render(Generator* g, uint64_t first, uint32_t frames, float* out);

// The 64-bit phase of a tone or wave source at output index n (the reference of plan Eq. 15).
uint64_t gen_tone_phase(const Generator* g, int source, uint64_t n);

// The schedule of step k of a stepped-sine source.
bool gen_step_info(const Generator* g, int source, uint32_t k, double* freq_hz, uint64_t* phase_step,
                   uint64_t* step_start, uint64_t* window_start, uint64_t* window_frames);

// The sweep's length in frames after rounding, its rate constant L in seconds, and its instantaneous frequency at t
// seconds from its start; for the deconvolution of a recorded sweep (fra.h).
uint64_t gen_sweep_frames(SweepKind kind, double f1, double f2, uint64_t frames, double fs, double* L);
double gen_sweep_phase(const SweepState* sw, double t, double fs);

// Index after which every source is silent (UINT64_MAX if one never stops).
uint64_t gen_end_index(const Generator* g);

// The windowed-sinc step residual used for band-limited edges, for checks: r(t) = H(t) - u(t), t in frames.
double gen_blep_residual(double t);
// The ramp's residual q(t) = Q(t) - max(t, 0) of the same kernel: a change S of slope per frame at t_e becomes naive +
// S q(n - t_e) (for gen_mod.cpp's band-limited modulating shapes).
double gen_blep_ramp_residual(double t);

// The white noise of a source's seed at index n, rms 1, uniform or Gaussian as the source sets it (the stepped sine's
// pilot plays it divided by sqrt 3); for the filter of the pilot (gen_filter.cpp) and for checks.
double gen_noise_value(const Source* s, uint64_t n);
