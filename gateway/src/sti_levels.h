// The levels the speech transmission index needs (framework_plan.md, Section 106; interfaces.md, Section 13.6): the
// speech level and the background noise at the listener per octave, each from its source (the speech measured with the
// test noise playing, typed, or IEC 60268-16's speech spectrum at a typed A-weighted level; the noise measured with
// the system silent, typed, analysed from a recording of the data folder, or none), kept in the store's object "sti";
// the octave levels over a set time, of the FRA page's response input or of a file; and the levels the computation
// takes, in dB SPL where the input's calibration gives them.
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
