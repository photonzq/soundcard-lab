// The levels the speech transmission index needs (framework_plan.md, Section 106; interfaces.md, Section 13.6): the
// speech level and the background noise at the listener per octave, each from its source (the speech measured with the
// test noise playing, typed, or IEC 60268-16's speech spectrum at a typed A-weighted level; the noise measured with
// the system silent, typed, analysed from a recording of the data folder, or none), kept in the store's object "sti";
// the octave levels over a set time, of the FRA page's response input or of a file; and the levels the computation
// takes, in dB SPL where the input's calibration gives them.
// The procedure is that of A-21's Steps 1 and 2 (https://news-sv.aij.or.jp/kankyo/s24/benchmark/a21/a21.html): the
// speech level is measured at the listener with a test noise of Table A.4's male spectrum playing from the talker's
// place, set to 60 dB(A) at 1 m for normal effort or 66 dB(A) for raised effort, and so includes the background
// noise; the background noise is measured alone; Step 4 then separates the speech power from power
// (sti_levels_current).
#pragma once

#include <string>

#include "json.h"
#include "sti.h"

void sti_levels_init();
// {type: "sti", action: "settings" | "measure" | "cancel" | "clear", ...} (interfaces.md, Section 13.6).
bool sti_levels_handle(const char* kind, const Msg* m);
// The measurement under way: the input's new frames, or the next part of the file.
void sti_levels_tick(double t);
// The state's "sti": the settings and the measurement's status.
void sti_levels_state(yyjson_mut_doc* d, yyjson_mut_val* m);
void sti_levels_stream_closed();
// The last refusal of a request, or what the last measurement gave; empty when there is nothing to say (the presets
// report a refused value with it).
const std::string& sti_levels_message();
// Whether a measurement that the page started is still under way: the REST front end's wait (framework_plan.md,
// Section 50.11).
bool sti_levels_run_going(int page);

// The levels for the computation, from the settings and the calibration of `input` (the response input of the
// impulse). False with a reason in *note when the levels cannot be used together (then the STI is the response's
// alone); *note also gathers what the user should know about the levels used.
bool sti_levels_current(int input, StiLevels* lv, std::string* speech_source, std::string* noise_source,
                        std::string* note);

// The octave levels of one channel's samples, in dB re a full-scale sine (10 log10 of twice the mean square), each
// octave through the forward 8th-order band-pass of sti_octave_sos; the first `skip` frames are filtered but not
// counted. Plain, for the checks.
// Why twice the mean square: a sine of peak 1 (full scale) has the mean square 1/2, so a band's level relative to it
// is 10 log10(ms / (1/2)) = 10 log10(2 ms); a full-scale sine inside an octave reads 0 dB, and a sine of peak 0.5
// reads 20 log10(0.5) = -6.0206 dB, the value sti_check expects (framework_plan.md, Section 106.10, Table 253). The
// calibration's dB SPL of full scale (cal_fs_spl) is referred to the same full-scale sine, so adding it gives dB SPL
// (framework_plan.md, Eq. 79: L_SPL = L_dBFS + L_FS, L_FS = 20 log10((K / sqrt(2)) / (S p_0)), K / sqrt(2) being the
// rms of a full-scale sine).
// The filters run forward here, unlike the impulse response's backward filtering in sti.cpp: a level is a mean
// over seconds of steady sound, which the filters' delay and ringing do not change once they have settled.
struct StiBandMeter {
    double fs = 0.0;
    std::vector<std::vector<Biquad>> sos;
    std::vector<std::vector<double>> zi;
    double sum[kStiBands] = {};
    double count = 0.0, skip = 0.0;
};
void sti_meter_init(StiBandMeter* b, double fs, double skip_frames);
void sti_meter_add(StiBandMeter* b, const float* x, size_t n, size_t stride);
bool sti_meter_levels(const StiBandMeter& b, double out_db[kStiBands]);
