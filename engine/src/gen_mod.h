// Modulation on the generator's rows (framework_plan.md, Section 100; interfaces.md, Section 42).
//
// A row is a filter slot (gen_filter.h: the tones 0 to 3 are rows 0 to 3, the source numbers 0 to 7 rows 4 to 11; the
// FRA's slot 12 is never modulated). Each row has two parts, each with its own modulating signal s[n]:
//
//   the amplitude part    what the row plays after its slot's filter is multiplied by
//                             g[n] = 1 + m s[n]   (AM_ON, plan Eq. 390),   m s[n]   (AM_SUPPRESSED: the
//                             double-sideband product),   1   (off);
//                         a factor below zero is kept as it is (the exact product; plan Section 100.11, item 5);
//                         a wave in the row (or a table played from its harmonics) then plays from its harmonics,
//                         those above the fundamental below 0.45 fs less the part's top line B_m (gen_mod_am_top_hz),
//                         so that the product's sidebands stay below 0.45 fs (plan Eq. 497, Section 129);
//                         (a product with s[n] moves each line of the carrier by up to B_m either way, so a carrier
//                         line at f plus a modulating line at B_m lands at f + B_m, which stays below 0.45 fs when
//                         f <= 0.45 fs - B_m)
//   the angle part       a source that keeps a carrier phase (a tone; a table played as one cycle; a wave, which is
//                         then played from its harmonics) adds Phi[n] to its 64-bit phase, after its filter's response
//                         at the carrier (Eq. 396):
//                             Phi[n] = beta s[n]                       (ANGLE_PM, Eq. 391),
//                             Phi[n] = 2 pi (delta f / f_m) S(x[n])     (ANGLE_FM by the row's own oscillator,
//                                                                       Eq. 392),
//                             Phi[n] = 2 pi sum_{k <= n} delta f (C * s)[k] / fs
//                                                                       (ANGLE_FM by another row or an input: the
//                                                                        running sum of the modulating signal through
//                                                                        the FIR C of gen_mod_coeffs.h, the integral
//                                                                        15 frames late).
//                         Phase modulation adds a phase proportional to s; frequency modulation makes the
//                         instantaneous frequency f_c + delta f s, so its phase is 2 pi delta f times the integral of
//                         s. The same two updates, as open-source code: GNU Radio's phase_modulator_fc
//                         (gr-analog/lib/phase_modulator_fc_impl.cc, tag v3.10.11.0, work, line 47:
//                         phase = sensitivity * in) and frequency_modulator_fc (gr-analog/lib/
//                         frequency_modulator_fc_impl.cc, same tag, work, lines 48 to 52: phase += sensitivity * in,
//                         kept in [-pi, pi)), both GPL-3.0-or-later; their sensitivity is beta for PM and
//                         2 pi delta f / fs for FM. Here the FM integral is either taken in closed form (own
//                         oscillator: x = f_m t, so 2 pi delta f integral s dt = 2 pi (delta f / f_m) S(x) with S the
//                         shape's integral over its phase in cycles) or as a running sum after the FIR C. A running
//                         sum has the response 1 / (1 - e^{-iw}) = e^{iw/2} / (2i sin(w/2)), an exact integrator
//                         1 / (iw); their ratio is (2 sin(w/2) / w) e^{-iw/2}, so C is fitted to 2 sin(w / 2) / w
//                         (least squares from 0 to 0.3 fs, gen_mod_coeffs.h) and the pair integrates exactly in that
//                         band, delayed by C's 15.5 frames less the running sum's half frame, 15 frames.
//
// The modulating signal of a part is one of
//   MOD_OWN    the row's own oscillator, a 64-bit phase x[n] = phase0 + n step (cycles), phase0 being its phase
//              at output frame 0 as the tones' phases are (interfaces.md, Section 8.6): a sine, a triangle, a square
//              or a sawtooth between -1 and 1, in phase with a sine of the same phase (rising through 0 at x = 0).
//              Its lines k f_m are kept below the part's band, `band` Hz (the gateway sends 0.45 fs - f_c for a row
//              with a carrier, 0.45 fs otherwise, and to the amplitude part of a wave's row a band shared with the
//              wave, plan Section 129; the fundamental is always kept): with fewer than kModSeriesMax harmonics
//              below the band the shape is its Fourier series cut there, otherwise its steps and corners are
//              band-limited by the generator's edge kernel (generator.cpp) with its time axis stretched by
//              alpha = band / (0.45 fs). S is the shape's integral over a cycle with zero mean, band-limited the same
//              way for a square or a sawtooth (whose S has corners); the triangle's S has none.
//   MOD_ROW    what another row plays (after its filter and its own modulation), in units of full scale: depth,
//              radians and hertz are per FS. The rows a row depends on are rendered first in each block; a loop of
//              rows is broken, its rows' row inputs giving 0.
//   MOD_INPUT  input channel `src` of the pass-through's filtered or raw ring (passthrough.h), late by the
//              pass-through's offset; frames that are missing or not read give 0.
//   A row's or an input's band is not known to the engine: the amplitude part's `band` is then the one the user
//   states (0: none, and a wave in the row makes no room for the sidebands).
//
// The top line B_m of an amplitude part: f_m for an own sine; the highest harmonic kept, K f_m, for an own shape cut to
// its Fourier series; the band for an own shape whose edges are band-limited (its lines fall from there to -140 dB at
// 1.107 times the band, all below fs/2 beside a wave kept below 0.45 fs - B_m); the stated band for a row or an input.
// (1.107: the edge kernel's stopband begins at 0.498 fs for its cutoff of 0.45 fs, 0.498 / 0.45 = 1.107, from the
// Kaiser design at the top of generator.cpp; stretching the kernel's time axis by alpha scales both by alpha.)
// While a setting fades in, the row's B_m is the larger of the two settings', so the harmonics kept change at the
// fade's start and end, as they do under phase modulation with the deviation.
//
// Changes. A new setting fades in from the one playing over the command queue's ramp (raised cosine): the factor and
// the phase term are the weighted sums of the two settings' (a part that is off gives 1 and 0). A frequency modulation
// by the row's own oscillator, whose phase term is a closed form of the index, fades over at least one period of its
// modulating frequency (at most 10 s): the fade's own term, the weight's slope times the phase term, then adds at most
// (pi / 2) S_max of the deviation set to the instantaneous frequency on a start or an end, S_max being the largest
// |S|: (pi / 2) S_max is a quarter for a sine, 0.20 for a triangle, 0.26 for a sawtooth and 0.39 for a square
// (framework_plan.md, Section 105). A setting that arrives while a fade is under way waits for its end (only the last
// one waiting is kept). An integrating part that fades out leaves its phase as a constant offset of the row's phase
// term.
// Derivation of the bound: the faded phase term is w(t) Phi(t) with Phi = 2 pi (delta f / f_m) S and the raised
// cosine w = 1/2 - (1/2) cos(pi t / T_f). Its frequency, (1 / 2 pi) d(w Phi)/dt, is w delta f s plus the fade's own
// term (dw/dt) (delta f / f_m) S. The slope of w is at most pi / (2 T_f), so with T_f >= 1 / f_m that term is at most
// (pi / 2) delta f S_max. The shapes' S_max (S of gen_mod.cpp's shape_eval, in cycles): 1 / (2 pi) for the sine
// (S = -cos(2 pi x) / (2 pi)), 1/8 for the triangle, 1/4 for the square and 1/6 for the sawtooth, so
// (pi / 2) S_max = 0.25, 0.196, 0.393 and 0.262. (An earlier version of this comment called these products S_max
// itself.) The 10 s cap on the fade is a design choice (interfaces.md, Section 42.1); below 0.1 Hz the fade is
// therefore shorter than one period and the bound above does not hold.
//
// Threads. gen_mod_set and the rendering run in the render thread only (gen_commands.cpp, generator.cpp); the block is
// made and freed outside it (gen_mod_attach).
#pragma once

#include <cmath>
#include <cstdint>

#include "gen_filter.h"
#include "gen_mod_coeffs.h"

struct Generator;
struct ToneReference;

constexpr uint32_t kNoSlot = 0xFFFFFFFFu;  // a source that plays in no row
constexpr uint32_t kModRows = kGfFraSlot;  // rows 0 to 11 can be modulated
// A design choice (framework_plan.md, Sections 105 and 128.2: "Fourier series under 32 harmonics, otherwise the
// stretched edge kernel"). The series costs one complex product per harmonic per frame, the kernel a fixed number of
// table reads per event; the series also has the shape's own overshoot (its peak 4 / pi = 1.273 for a square of one
// harmonic, Section 105), while the kernel's shapes reach 1.
constexpr uint32_t kModSeriesMax = 32;     // below this many harmonics in the band, the Fourier series is used
// The longest fade of an FM by the row's own oscillator (gen_mod.h above, "Changes"), a design choice of
// interfaces.md, Section 42.1.
constexpr double kModFadeMaxSeconds = 10.0;

enum ModShape : uint32_t { MOD_SINE = 0, MOD_TRIANGLE = 1, MOD_SQUARE = 2, MOD_SAWTOOTH = 3 };
enum ModFrom : uint32_t { MOD_OWN = 0, MOD_ROW = 1, MOD_INPUT = 2 };
enum ModAmKind : uint32_t { AM_OFF = 0, AM_ON = 1, AM_SUPPRESSED = 2 };
enum ModAngleKind : uint32_t { ANGLE_OFF = 0, ANGLE_PM = 1, ANGLE_FM = 2 };

// One part as it is set (engine code 88; interfaces.md, Section 42.2).
struct ModPartSet {
    uint32_t kind;   // ModAmKind for the amplitude part, ModAngleKind for the angle part; 0: off
    uint32_t from;   // ModFrom
    uint32_t shape;  // MOD_OWN: ModShape
    uint32_t src;    // MOD_ROW: the modulating row; MOD_INPUT: the input channel
    uint32_t ring;   // MOD_INPUT: PassRing (generator.h)
    uint32_t reserved;
    double depth;    // m (AM), beta in rad (PM), delta f in Hz (FM); per FS for MOD_ROW and MOD_INPUT
    double freq;     // MOD_OWN: the modulating frequency f_m, Hz
    double phase;    // MOD_OWN: its phase at output frame 0, rad
    double band;     // MOD_OWN: its lines are kept below this, Hz (the fundamental always); the amplitude part by
                     // MOD_ROW or MOD_INPUT: the modulating signal's band as stated, Hz (0: none)
};

struct ModSet {
    ModPartSet am;
    ModPartSet angle;
};

// A part as it plays (render thread).
struct ModPart {
    ModPartSet set;
    uint64_t phase0;  // MOD_OWN: the 64-bit phase at output frame 0 (2^64 = one cycle)
    uint64_t step;    // MOD_OWN: per frame
    double period;    // MOD_OWN: frames per cycle
    double alpha;     // MOD_OWN: > 0, the edge kernel's time scale; 0: the Fourier series of K harmonics
    uint32_t K;
    uint32_t hpos;     // ANGLE_FM by a row or an input: where the next input goes in hist
    double hist[kModFirTaps];
    double acc;        // its running sum, cycles, kept within half a cycle of 0
};

struct ModSlot {
    ModPart am[2];     // [0] the setting playing, [1] the one it fades from
    ModPart angle[2];
    uint64_t fade_start;
    uint32_t fade_frames;  // 0: no fade under way
    uint32_t pending;      // a setting waits for the fade's end
    ModSet next;
    double offset;         // cycles: the phase left by integrating parts that have faded out
    double peak_hz;        // the angle parts' largest deviation of the fundamental's frequency (harmonic counts)
    double am_top_hz;      // the amplitude parts' largest top line B_m, Hz (0: none; harmonic tables make room)
    uint32_t on;           // some part on in [0] or [1]
    uint32_t links;        // some part takes another row (bit 0) or an input (bit 1 + its ring)
};

// The block of a generator's modulation, made outside the render thread (about 100 KB).
struct GenMod {
    ModSlot row[kModRows];
    double out[kGfSlots][kGfBlock];  // what each row plays in the chunk being rendered (its sources summed)
    double gain[kModRows][kGfBlock];
    double phi[kModRows][kGfBlock];
    uint32_t ready[kModRows];        // gain and phi of the chunk computed
    uint32_t on;                     // some row is modulated
    uint32_t broken;                 // bit r: row r is in a loop, its row inputs give 0
    uint32_t ramp;                   // the command queue's ramp, frames
    double fs;
};

// A phase term in radians as a 64-bit phase (2^64 = one cycle), to 2^-63 of a cycle.
// c = rad / (2 pi) in cycles, minus the nearest whole number, lies in [-1/2, 1/2]. c 2^63 then lies in
// [-2^62, 2^62], which llround returns exactly as a signed 64-bit integer (c 2^64 could reach 2^63 at c = 1/2, one
// beyond the largest int64). The cast to uint64_t is the two's-complement wrap of a negative value, defined for
// unsigned conversion (ISO/IEC 14882:2017, [conv.integral] paragraph 2: the result is the least unsigned integer
// congruent to the source modulo 2^n), and the shift by one bit multiplies by 2 modulo 2^64, so the result is
// c 2^64 modulo 2^64 with a resolution of 2 units, 2^-63 of a cycle. 9223372036854775808 = 2^63, and the factor
// 1 / 6.283185307179586... is 1 / (2 pi).
inline uint64_t gen_mod_phase64(double rad) {
    double c = rad * (1.0 / 6.283185307179586476925286766559);
    c -= std::nearbyint(c);  // within half a cycle of 0
    return static_cast<uint64_t>(static_cast<int64_t>(std::llround(c * 9223372036854775808.0))) << 1;
}

// ---- outside the render thread --------------------------------------------------------------------------------------

// Give a generator (gen_init'ed) its modulation block, made with new; null on failure. gen_free does not free it:
// gen_mod_detach does.
GenMod* gen_mod_attach(Generator* g, uint32_t ramp_frames);
void gen_mod_detach(Generator* g);

// The command thread's reading of code 88 (interfaces.md, Section 42.2) for row `row`: args[0..3] the amplitude part's
// depth, modulating frequency, phase (rad, at output frame 0) and band (Hz; own: 0 gives 0.45 fs; another row or an
// input: the stated band of the amplitude part, 0 none), args[4..7] the angle part's;
// iargs[0] and iargs[1] the two parts packed as kind + 16 from + 256 shape + 65536 src + 2^24 ring. Returns null with
// *out set, or the reason the setting is refused (at most 63 characters).
const char* gen_mod_parse(uint32_t row, const double* args, const int64_t* iargs, double fs, ModSet* out);
// True if the rows' settings (kModRows of them) take one another in a loop.
bool gen_mod_loop(const ModSet* rows);

// The modulating signal of an own oscillator, as the render thread computes it, for checks and the gateway's band
// rule: s(x) or S(x) at phase x (cycles) of a part set with shape, frequency and band at rate fs.
double gen_mod_shape_at(uint32_t shape, double freq, double band, double fs, double x, bool integral);

// ---- render thread --------------------------------------------------------------------------------------------------

// Row r's new setting from output index n on (gen_commands.cpp, GC_MOD_SET).
void gen_mod_set(Generator* g, uint32_t r, const ModSet* set, uint64_t n);
// Row r's phase references: part 0 the amplitude part's own oscillator, 1 the angle part's; false if that part is off
// or not an own oscillator. phase0 is the 64-bit phase at output frame 0.
bool gen_mod_reference(const Generator* g, uint32_t r, uint32_t part, uint64_t* phase0, uint64_t* step);
// The rings (bit PASS_FILTERED, bit PASS_RAW) that some input part reads, so that the pass-through reads them
// for it (passthrough.cpp).
uint32_t gen_mod_input_rings(const Generator* g);
// Row r's factor and phase term for frames n0 .. n0 + count - 1 of the chunk (count <= kGfBlock), into gm->gain[r] and
// gm->phi[r]; pass_off is the chunk's first frame within the pass block (generator.h, PassBlock).
void gen_mod_chunk(Generator* g, uint32_t r, uint64_t n0, uint32_t count, uint32_t pass_off);
// The rows in the order they must be rendered (a row after those it takes), into order[], and the loop's rows into
// gm->broken; returns the count (every row 0 .. kGfSlots - 1 once).
uint32_t gen_mod_order(Generator* g, uint32_t* order);
// The largest frequency deviation of row r's angle parts, Hz (0: none); a wave's harmonics are counted at the carrier
// plus it.
double gen_mod_peak_hz(const Generator* g, uint32_t r);
// The top line B_m of row r's amplitude parts, Hz (0: none, or no band known): a harmonic table in the row keeps its
// harmonics above the fundamental below 0.45 fs - B_m (plan Eq. 497, Section 129).
double gen_mod_am_top_hz(const Generator* g, uint32_t r);
