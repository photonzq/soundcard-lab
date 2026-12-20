// The speech transmission index (STI) from a measured impulse response and the levels at the listener
// (framework_plan.md, Section 106; interfaces.md, Section 13.6). The response gives, per octave from 125 Hz to 8 kHz,
// the modulation transfer that reverberation and echoes leave (Eq. 433, computed once per impulse); the background
// noise lowers it by the speech-to-noise ratio of each octave (Eq. 434), and masking from the octave below and the
// absolute reception threshold lower it by levels in dB SPL (Eq. 435); the apparent signal-to-noise ratios, their
// indices and the male weights give the STI (Eq. 436). Plain functions, so that gateway/checks/sti_check.cpp can feed
// them known decays and the published steps of the AIJ benchmark A-21.
#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "filter_design.h"
#include "fra_calc.h"
#include "json.h"

struct RoomResult;

constexpr int kStiBands = 7;   // octaves with base-10 midbands from 125 Hz to 8 kHz
constexpr int kStiMods = 14;   // modulation frequencies 10^(n/10) Hz, n = -2 .. 11 (0.63 to 12.5 Hz)

// IEC 60268-16:2020 Tables A.1 (male weights alpha_k and redundancy factors beta_k), A.3 (absolute speech reception
// threshold A_k, dB SPL) and A.4 (male speech: octave levels relative to the A-weighted speech level, dB), from 125 Hz
// to 8 kHz, as the AIJ benchmark A-21 prints them (https://news-sv.aij.or.jp/kankyo/s24/benchmark/a21/a21.html) and as
// the GPL code of github.com/Cieslar-Simon/STI holds them (fullsti.m, sti_ir.m, generateStipaSignal.m).
extern const double kStiAlpha[kStiBands];
extern const double kStiBeta[kStiBands - 1];
extern const double kStiThresholdDb[kStiBands];
extern const double kStiSpeechDb[kStiBands];

// The modulation frequency of index n (0 .. 13): 10^((n - 2)/10) Hz.
double sti_mod_hz(int n);

// The modulation transfer of the response alone, per octave (Eq. 433), once per impulse.
struct StiMtf {
    bool ok = false;               // computed: a complete impulse with a response to analyse
    uint64_t run = 0;
    int sample_rate = 0;
    double start_ms = 0.0, end_ms = 0.0;  // the part analysed relative to the origin, as the room parameters take it
    double low_hz = 0.0, high_hz = 0.0;   // the band measured
    double centre_hz[kStiBands] = {}, f1_hz[kStiBands] = {}, f2_hz[kStiBands] = {};
    double m[kStiBands][kStiMods] = {};
    double inr_db[kStiBands];      // the room parameters' impulse-to-noise ratio of the octave, NaN when unknown
    std::string note[kStiBands];   // empty, or why the octave's transfer is doubtful
    std::string message;           // empty, or why nothing was computed
    StiMtf();
};

// The levels at the listener per octave, in dB: dB SPL when `absolute`, else dB re a full-scale sine.
struct StiLevels {
    bool has_speech = false;
    double speech_db[kStiBands] = {};  // the speech alone, L_S (Eq. 434)
    bool has_noise = false;
    double noise_db[kStiBands] = {};   // the background noise alone, L_N
    bool absolute = false;             // masking and the reception threshold apply (Eq. 435)
};

struct StiResult {
    bool ok = false;
    double sti = 0.0;
    double mti[kStiBands] = {};
    double c_noise[kStiBands] = {};    // Eq. 434's factor, 1 without noise
    double c_aud[kStiBands] = {};      // Eq. 435's factor, 1 without absolute levels
    double m_eff[kStiBands][kStiMods] = {};
    bool noise_applied = false, auditory_applied = false;
};

// Eq. 433 for the impulse: the part the room parameters analyse (Section 47), each octave filtered on the time-reversed
// response by sti_octave_sos with 0.3 s of zeros before the start, so that the direct sound's band energy, which the
// backward filter moves ahead of the start, is counted at its own times (framework_plan.md, Section 109).
StiMtf sti_mtf(const FraImpulse& imp);

// The room parameters' impulse-to-noise ratio of each octave, and a note where it is under 20 dB.
void sti_attach_room(StiMtf* m, const RoomResult& room);

// Eqs. 434 to 436 for the transfer and the levels.
StiResult sti_result(const StiMtf& mtf, const StiLevels& lv);

// ---- pieces, for the checks -----------------------------------------------------------------------------------------

// An 8th-order Butterworth band-pass from f1 to f2 (16 poles), its edges prewarped for the bilinear transform:
// 52.5 dB down at the next octave's centre (framework_plan.md, Eq. 437).
std::vector<Biquad> sti_octave_sos(double f1, double f2, double fs);

// Eq. 433 on one octave's squared response e[0 .. n), sampled at fs: |sum e[i] exp(-j 2 pi f i/fs)| / sum e[i].
double sti_mtf_of(const double* e, size_t n, double fs, double f);

// Table A.2: the masking slope L_a in dB against the masking octave's level in dB SPL.
double sti_masking_slope_db(double level_db);

// Eqs. 434 and 435: the factors that multiply each octave's transfer.
void sti_factors(const StiLevels& lv, double c_noise[kStiBands], double c_aud[kStiBands]);

// Eq. 436: the STI from the seven modulation transfer indices.
double sti_index(const double mti[kStiBands]);

// The message fra_sti (interfaces.md, Section 13.6). `levels` is null for the response alone; `levels_note` and the
// sources say where the levels came from.
yyjson_mut_val* sti_json(yyjson_mut_doc* d, const StiMtf& mtf, const StiLevels* levels,
                         const std::string& speech_source, const std::string& noise_source,
                         const std::string& levels_note);
