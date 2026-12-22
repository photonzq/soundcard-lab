// The main page's part (main_page.cpp) beyond the hooks of modules.h: the pure functions that build the engine
// commands' arguments from the settings (so that checks compare them with the Python gateway's), and what other parts
// read of it (the Files page: the results shown).
//
// The settings live in the store (json.h): "scope", "spectrum", "spectrogram", "measure" and "persist", the Python
// gateway's scope_cfg, spec_cfg, sgram_cfg, meas_cfg and persist_cfg (persist_cfg without its "ranges", which this
// part keeps apart since the state message leaves them out).
#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "engine_link.h"
#include "json.h"

// A command to the engine as the Python gateway sends it: code, args and iargs (target 0).
struct MainCmd {
    uint32_t code;
    std::vector<double> args;
    std::vector<int64_t> iargs;
};

// The scope's command 30 (gateway.py, _scope_args): args (span, position, level, hysteresis, holdoff, auto timeout, a6,
// a7) and iargs (trigger code, channel, points, generator tone + 256 phase16) for the trigger mode `mode` (auto,
// normal, single, free).
MainCmd main_scope_command(yyjson_mut_val* scope_cfg, const char* mode);
// The recording trigger's command 83 (recording.md, Section 7; command_ring.h): the trigger of a record panel's
// settings (the scope's fields: type, channel, slope, level, hysteresis, low, high, window_when, pulse_condition,
// pulse_negative, width_min, width_max, gen_tone, gen_phase_deg) packed as command 30 packs the scope's, without a mode,
// args[0] 0 for the engine's own 10 ms between records.
MainCmd main_record_trigger_command(yyjson_mut_val* trigger_cfg);
// The trigger mode _scope_set asks for: Single is the engine's single mode, or free running stopped after the first
// trace when the scope is free running.
std::string main_scope_mode(yyjson_mut_val* scope_cfg, const std::string& scope_state);
// The scope settings the persistence picture is started under (plan Section 81.4): command 30's arguments for the
// trigger mode chosen (auto, normal or free, not Single's arming), without the points asked for, as text. The gateway
// starts the picture again when they change, not on Single trace, Run or Stop alone.
std::string main_scope_settings_key(yyjson_mut_val* scope_cfg);
// The spectrum's average_count for a stream of rate fs (gateway.py, _spectrum_count).
int64_t main_spectrum_count(yyjson_mut_val* spec_cfg, double fs);
// The spectrum's command 33 (gateway.py, _spectrum_set): args (overlap, the shortest publishing interval) and iargs
// (nfft, window code, average code with bit 16 for a triggered spectrum, count).
MainCmd main_spectrum_command(yyjson_mut_val* spec_cfg, double fs);
// The cross-spectrum's command 37 (form, a, b); false when the cross-spectrum is off.
bool main_spectrum_cross_command(yyjson_mut_val* spec_cfg, MainCmd* out);

struct PersistRange {
    double lo, hi;
};
// The persistence's commands 39 for the settings (gateway.py, _persist_set): one off command, or one per distinct level
// range among the channels with the tag on the last. _persist_set sends them in order and stops at the first refusal.
std::vector<MainCmd> main_persist_commands(yyjson_mut_val* persist_cfg, const std::vector<PersistRange>& ranges,
                                           double tag);

// The X-Y picture's command 49 (interfaces.md, Section 33.5) for the settings `xy_persist`: off (iargs[2] 0), or the
// size, on, the two inputs as x + 256 y in iargs; the length in seconds (0: infinite), the picture rate, X's range,
// the tag and Y's range in args.
MainCmd main_xy_persist_command(yyjson_mut_val* xy_cfg, double tag);

// The level ranges the page sent last (persist_cfg["ranges"]), the scope's run state (running, armed, stopped) and the
// persistence's tag, for checks.
const std::vector<PersistRange>& main_persist_ranges();
const std::string& main_scope_state();
int64_t main_persist_tag();

// The engine's scope trace and spectrum read last (gateway.py, scope_res and spec_res), null when there is none; for
// the Files page.
const Result* main_scope_result();
// The scope's triggered average at full rate (slot 9) while the scope shows it, else null (plan Section 52).
const Result* main_scope_average_result();
MainCmd main_scope_average_command(yyjson_mut_val* scope_average_cfg, int64_t action);
const Result* main_spectrum_result();
// The same for the trace CSVs (framework_plan.md, Section 135.3): the pages' copies while plots run and a page or the
// REST page keeps them current, and under Hold plots; otherwise the engine's newest, read into the Meters log's copies.
const Result* main_files_scope_result();
const Result* main_files_scope_average_result();
const Result* main_files_spectrum_result();
// How often the readout has measured its spectrum rows since the gateway started; a readout of an unchanged spectrum
// with unchanged measurement settings uses the rows' measurements kept (framework_plan.md, Section 104). For the
// checks.
uint64_t main_spectral_measurement_runs();
// How often the readout has made its waveform readings; a readout of the same scope trace with the same frequency hints
// uses the readings kept (framework_plan.md, Section 137). For the checks.
uint64_t main_waveform_measurement_runs();
