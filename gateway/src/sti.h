// The speech transmission index (STI) from a measured impulse response and the levels at the listener
// (framework_plan.md, Section 106; interfaces.md, Section 13.6). The response gives, per octave from 125 Hz to 8 kHz,
// the modulation transfer that reverberation and echoes leave (Eq. 433, computed once per impulse); the background
// noise lowers it by the speech-to-noise ratio of each octave (Eq. 434), and masking from the octave below and the
// absolute reception threshold lower it by levels in dB SPL (Eq. 435); the apparent signal-to-noise ratios, their
// indices and the male weights give the STI (Eq. 436). Plain functions, so that gateway/checks/sti_check.cpp can feed
// them known decays and the published steps of the AIJ benchmark A-21.
//
// The method is the indirect method of IEC 60268-16:2020, "Sound system equipment - Part 16: Objective rating of
// speech intelligibility by speech transmission index", 5th edition: the modulation transfer is computed from the
// impulse response instead of being measured with modulated noise. The equation numbers above (433 to 436) are the
// plan's. The steps and constants follow the worked example of the Architectural Institute of Japan, Benchmark
// Problems for Acoustical Parameters, "Basic: A-21, Speech Transmission Index"
// (https://news-sv.aij.or.jp/kankyo/s24/benchmark/a21/a21.html), whose "Calculation Procedure (complying with
// IEC60268-16:2020 Edition 5)" takes Steps 1 to 18 from the measured levels to the STI and prints the standard's
// Tables A.1 to A.4 under them:
//   - Step 3, the modulation transfer from the octave-filtered response (Eq. 433 here);
//   - Steps 4 to 7, the speech level from the level with noise, the speech-to-noise ratio and the noise factor
//     (Eq. 434);
//   - Steps 8 to 14, the masking from the octave below and the absolute reception threshold (Eq. 435);
//   - Steps 15 to 18, the apparent signal-to-noise ratio clipped to +-15 dB, the transmission index, its mean over
//     the fourteen modulation frequencies and the weighted sum with the redundancy terms (Eq. 436).
// Two implementations of the same standard name its clauses for these steps, and are the open counterparts of this
// file (neither was a source of code here; framework_plan.md, Section 106.10):
//   - pyrato v1.1.0 (MIT licence), https://github.com/pyfar/pyrato/blob/v1.1.0/pyrato/parameters.py:
//     modulation_transfer_function, lines 797-944 (clause 6.1 for the transfer, Annex A.2.3 for the noise factor,
//     A.1.4 for the modulation frequencies, A.2.4 for the clip to [0, 1]); _ambient_noise_correction, lines 947-1033
//     (A.4.2 masking, A.4.3 reception threshold, A.2.4 the factor I_k / (I_k + I_am,k + I_rt,k)); _sti_calc, lines
//     1036-1085 (A.2.1 the apparent signal-to-noise ratio, its clip, the transmission index, the MTI and the STI;
//     Table A.1 the weights). pyrato filters with order-14 octave bands, and its lines 1014-1024 take the masking
//     slope from the speech level of the masked octave k itself (and write level - 10 dB from 100 dB on), whereas
//     A-21's Table A.2, followed here, takes it from the speech and noise level L_{k-1} of the octave below and
//     gives -10 dB from 100 dB on.
//   - MATLAB R2026a Audio Toolbox, toolbox/audio/audio/speechTransmissionIndex.m (MathWorks, proprietary):
//     iOctaveFilterBankIndirect, lines 270-297 (A.3.2.2: at least 42 dB at the adjacent octaves' centres and
//     filtering backward, order 24 after Cabrera et al.); iConvertIR2MTF, lines 340-372 (clause 6.1 for Schroeder's
//     formula, A.1.4 for the modulation frequencies, 6.2 for the noise correction of the response).
#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "filter_design.h"
#include "fra_calc.h"
#include "json.h"

struct RoomResult;

// The seven octaves of the STI, 125 Hz to 8 kHz, are those of A-21's Tables A.1 to A.4 and of its Steps 1 to 18; the
// fourteen modulation frequencies are A-21's Step 3 column (0.63, 0.8, 1, 1.25, 1.6, 2, 2.5, 3.15, 4, 5, 6.3, 8, 10
// and 12.5 Hz, nominal values; A-21 misprints 6.3 as 5.3), one third of an octave apart. The program takes their
// exact base-10 values 10^(n/10) Hz, n = -2 .. 11 (0.631 to 12.589 Hz), as MATLAB's speechTransmissionIndex.m does at
// lines 352-353, citing IEC 60268-16:2020 A.1.4 for them; pyrato (parameters.py, lines 919-923) types the nominal
// values instead, citing the same clause.
constexpr int kStiBands = 7;   // octaves with base-10 midbands from 125 Hz to 8 kHz
constexpr int kStiMods = 14;   // modulation frequencies 10^(n/10) Hz, n = -2 .. 11 (0.63 to 12.5 Hz)

// IEC 60268-16:2020 Tables A.1 (male weights alpha_k and redundancy factors beta_k), A.3 (absolute speech reception
// threshold A_k, dB SPL) and A.4 (male speech: octave levels relative to the A-weighted speech level, dB), from 125 Hz
// to 8 kHz, as the AIJ benchmark A-21 prints them (https://news-sv.aij.or.jp/kankyo/s24/benchmark/a21/a21.html, the
// tables "Table A.1 -- MTI octave band weighting factors", "Table A.3 -- Absolute speech reception threshold level in
// octave bands" and "Table A.4 -- Octave band levels (dB) relative to the A-weighted speech level", row "Males", at
// the foot of the page; every value checked again, framework_plan.md, Section 167, Table 391, row 15). The same values
// stand in two open implementations and in MATLAB:
//   - github.com/Cieslar-Simon/STI at commit 1b4a0c33740c52d62b81aad7b667b1f85c522fec (GPL-3.0): fullsti.m, lines 98
//     and 102 (alpha_k, beta_k) and 281 (A_k); STI_IR.m, lines 59, 63 and 276; generateStipaSignal.m, line 62 (the
//     band levels of Table A.4);
//   - pyrato v1.1.0 (MIT), pyrato/parameters.py: _sti_calc, lines 1077-1079 (Table A.1), and
//     _ambient_noise_correction, line 1028 (A_k, cited there to Annex A.4.3);
//   - MATLAB R2026a, speechTransmissionIndex.m, line 83 (Table A.4 at 60 dB(A), its default speech level).
// beta_k has six entries: the redundancy term couples octave k with octave k + 1 (Eq. 436), so the 8 kHz octave
// has none (A-21 prints "-" in its column).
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

// The room parameters' impulse-to-noise ratio of each octave, and a note where it is under 20 dB. The 20 dB is the
// response's signal-to-noise ratio that MATLAB's speechTransmissionIndex.m (lines 355-359) states IEC 60268-16:2020
// clause 6.2 asks of a "noise-free" impulse response in all seven octaves, and below which pyrato warns
// (parameters.py, lines 882-887). The noise in a response fills the troughs of its energy envelope as background
// noise does (Eq. 434) and so lowers the transfer; this file flags it and does not correct it, whereas MATLAB divides
// the transfer by 1 + 10^(-snr/10) when it is given the response's ratio (lines 360 and 371).
void sti_attach_room(StiMtf* m, const RoomResult& room);

// Eqs. 434 to 436 for the transfer and the levels.
StiResult sti_result(const StiMtf& mtf, const StiLevels& lv);

// ---- pieces, for the checks -----------------------------------------------------------------------------------------

// An 8th-order Butterworth band-pass from f1 to f2 (16 poles), its edges prewarped for the bilinear transform:
// 52.5 dB down at the next octave's centre (framework_plan.md, Eq. 437).
// Why order 8: MATLAB's speechTransmissionIndex.m (lines 279-281) states that IEC 60268-16:2020 A.3.2.2 asks for at
// least 42 dB of attenuation at the centres of the adjacent octaves. For the analogue prototype, Eq. 437 is the
// Butterworth magnitude after the low-pass to band-pass transform, A(f) = 10 log10(1 + Omega^(2n)) with
// Omega = (f/f_m - f_m/f) / (10^0.15 - 10^-0.15). Substituting f = 2 f_m: Omega = (2 - 0.5) / (1.41254 - 0.70795)
// = 2.1289, so n = 3 (the room parameters' filters) gives 19.7 dB and n = 8 gives 10 log10(1 + 2.1289^16) = 52.5 dB;
// at the exact base-10 neighbour f = 10^0.3 f_m, Omega = 2.1205 and n = 8 gives 52.2 dB. 2n >= 4.2 / log10(2.129)
// = 12.8 makes n = 7 the least order that passes; the user chose 8 (framework_plan.md, Sections 106.5 and 106.10,
// Table 252). The digital filter differs near half the sample rate, where the bilinear transform compresses the
// frequency axis: at 48 kHz SciPy's butter(8, [f1, f2], 'bandpass', fs=48000) gives 52.0 to 52.5 dB at the
// neighbours of the octaves from 125 Hz to 2 kHz, 51.3 dB below the 4 kHz octave and 48.5 dB below the 8 kHz octave
// (its upper neighbour, 16 kHz, 73 dB), all above the 42 dB (sosfreqz at the base-10 neighbours f_m 10^(+-0.3)).
// The design is SciPy's: see sti.cpp at sti_octave_sos.
std::vector<Biquad> sti_octave_sos(double f1, double f2, double fs);

// Eq. 433 on one octave's squared response e[0 .. n), sampled at fs: |sum e[i] exp(-j 2 pi f i/fs)| / sum e[i].
// This is the integral of A-21's Step 3, m = |int h_k^2(t) exp(-j 2 pi f_m t) dt| / int h_k^2(t) dt, with the
// integrals taken as sums over the samples (the factor 1/fs of each cancels in the ratio). It is the formula that
// MATLAB (speechTransmissionIndex.m, lines 365-370, "Schroeder integral", IEC 60268-16:2020 6.1) and pyrato
// (parameters.py, lines 930-935, "IEC 60268-16:2020, Section 6.1") evaluate in the same way. The magnitude makes the
// result independent of where the time origin lies.
double sti_mtf_of(const double* e, size_t n, double fs, double f);

// Table A.2: the masking slope L_a in dB against the masking octave's level in dB SPL.
// (A-21, "Table A.2 -- Auditory masking as a function of the octave band level", and its Step 9; the four pieces
// are written out at the definition in sti.cpp.)
double sti_masking_slope_db(double level_db);

// Eqs. 434 and 435: the factors that multiply each octave's transfer.
// (A-21, Step 6 for the noise factor I_S,k / I_k = 1 / (1 + 10^(-rho_k/10)), and Step 13 for the hearing factor
// C_k = I_k / (I_k + I_am,k + I_rt,k).)
void sti_factors(const StiLevels& lv, double c_noise[kStiBands], double c_aud[kStiBands]);

// Eq. 436: the STI from the seven modulation transfer indices.
// (A-21, Step 18: STI = sum_k alpha_k MTI_k - sum_k beta_k sqrt(MTI_k MTI_{k+1}).)
double sti_index(const double mti[kStiBands]);

// The message fra_sti (interfaces.md, Section 13.6). `levels` is null for the response alone; `levels_note` and the
// sources say where the levels came from.
yyjson_mut_val* sti_json(yyjson_mut_doc* d, const StiMtf& mtf, const StiLevels* levels,
                         const std::string& speech_source, const std::string& noise_source,
                         const std::string& levels_note);
