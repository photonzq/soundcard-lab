// The lock-in part (lockin.cpp, delta.cpp): what other parts and the checks use of it. A port of
// frontend/scm_client/lockin.py (the snapshot decoding, the lock-in stream, the commands) and of the lock-in and offset
// parts of frontend/gateway.py (interfaces.md, Sections 8, 16, 16.6 and 16.7; framework_plan.md, Sections 22 and 24).
//
// This header has the gateway's name for the part; the engine's own lockin.h (the demodulator bank) is a different
// file, which gateway code reaches through its path (see lockin.cpp).
#pragma once

#include <cstdint>
#include <string>

#include "json.h"

struct Result;
struct Msg;

// The engine's lock-in: demodulators, PLLs and the feedback path (engine/src/lockin.h, feedback.h).
constexpr int kLockinDemods = 8;
constexpr int kLockinPlls = 2;
constexpr int kLockinFast = 2;
constexpr int kLockinColumns = 16;  // values per row of the snapshot (interfaces.md, Section 16.5)

// ---- the commands (scm_client/lockin.py) ------------------------------------------------------------------------------

// The arguments of one command: args (doubles) and iargs (integers), as the Python functions return them.
struct LockinArgs {
    double args[8];
    int nargs;
    int64_t iargs[4];
    int niargs;
};

// LOCKIN_SET (code 50) from a demodulator's settings (an object as the page sends it and the gateway keeps it; the
// fields rate and means added): demod_command.
LockinArgs lockin_demod_command(yyjson_mut_val* s);
// FAST_SET (code 56) from a fast demodulator's settings: fast_command.
LockinArgs lockin_fast_command(yyjson_mut_val* s);
// CTL_SET (code 58) from the controller's settings; a phase setpoint is given in degrees: ctl_command.
LockinArgs lockin_ctl_command(yyjson_mut_val* s);
// PLL_SET (code 54) from a PLL's settings: f_start, bandwidth, lock_limit, min_amplitude; iargs the channel.
LockinArgs lockin_pll_command(yyjson_mut_val* s);
// LOCKIN_STATS (code 65): the window (s, 0 keeps it) and bit 0 of iargs[0], a new start of the statistics.
LockinArgs lockin_stats_command(double window, bool reset);

// ---- the snapshot (Section 16.5; scm_client/lockin.py, read_snapshot) -------------------------------------------------

struct LockinDemodRow {
    bool enabled, settled, overload, ref_missing;
    double x, y, r, phase, mean_x, mean_y, std_x, std_y, ref_hz, tau;
    int64_t poles;
    double enbw, rate;
    int64_t index, generation;
    bool has_cal;  // the calibration's factor [re, im] (Section 22.6); null without one
    double cal_re, cal_im;
};

struct LockinPllRow {
    bool enabled, locked;
    double freq_hz, phase_err, amplitude, bandwidth;
    int64_t channel;
    double locked_s;
};

struct LockinFastRow {
    bool enabled, valid;
    double x, y, r, phase;
    int64_t input;
    bool ref_generator;  // "generator" when the row's column 6 is 1, else "oscillator"
    int64_t tone, harmonic;
    double ref_hz, tau;
    int64_t poles;
    double enbw;
    int64_t index;
};

struct LockinCtlRow {
    bool on, acting, held, limited, no_tone, outside;
    double measured, error, output, setpoint, kp, ki;
    int64_t demod, quantity, actuator, tone;  // quantity 0 x, 1 y, 2 r, 3 phase; actuator 0 amplitude, 1 phase, 2 frequency
    double out_min, out_max, slew;
    int64_t index;
};

struct LockinSnapshot {
    LockinDemodRow demods[kLockinDemods];
    LockinPllRow plls[kLockinPlls];
    bool has_feedback;  // an engine with the feedback path (Section 16.6): rows fast and ctl
    LockinFastRow fast[kLockinFast];
    LockinCtlRow ctl;
    std::string stream;  // the lock-in stream's mapping name (bytes 160 to 223 of the buffer header)
    double rate;         // 1 / dx, or 0
    bool has_cal;        // the calibration fields were added (the gateway's message; read_snapshot alone has none)
    std::string calibration;
    uint64_t number;
};

// The snapshot of a lock-in result (10 rows, or 13 with feedback); false if it has fewer than 10 rows.
bool lockin_decode_snapshot(const Result* r, LockinSnapshot* out);
// The snapshot as the pages get it (JSON type "lockin"), with "cal" per demodulator and "calibration" when has_cal.
std::string lockin_snapshot_json(const LockinSnapshot* s);
// The newest snapshot read, or null before the first (Lockin.snapshot; the Files page and the impedance page read it).
const LockinSnapshot* lockin_snapshot();

// ---- the calibration's factor per demodulator (Section 22.6) ---------------------------------------------------------

// The calibration part's factor K_in H_eq(f) of an input channel at f, [re, im]: false where it has none
// (calibrationweb.py, lockin_factor), and the calibration's name. Registered by that part; without it every factor is
// null and the name empty, as the Python gateway gives without a calibration.
typedef bool (*LockinCalFactor)(int channel, double f_hz, double* re, double* im);
typedef std::string (*LockinCalName)();
void lockin_set_calibration_hooks(LockinCalFactor factor, LockinCalName name);
// The factors of a snapshot from the demodulators' settings (calibrationweb.py, lockin_cal) and the name: has_cal set.
void lockin_apply_calibration(LockinSnapshot* s);

// ---- other parts' hooks ----------------------------------------------------------------------------------------------

// The Files part's lock-in history (scm_client/filesweb.py, lockin_history.add and set_lockin_history): new frames of
// the lock-in stream (frames x channels, frame-major float32, the first one's lock-in index and the stream's rate), and
// the history's length in seconds from a page's "history_s" (NaN when that is not a number: the length stays, as
// Python's _num with the history's own length as the default gives).
typedef void (*LockinHistoryAdd)(uint64_t first, uint64_t step, double rate, double index_rate, const float* data,
                                 uint64_t frames, uint32_t channels);
typedef void (*LockinHistorySeconds)(double seconds);
// clear: the Lock-in page's Clear CSV, after its question (plan Section 54); record: its Start saving / Stop saving
// (plan Section 56).
typedef void (*LockinHistoryClear)();
typedef void (*LockinHistoryRecord)(bool on);
void lockin_set_history_hooks(LockinHistoryAdd add, LockinHistorySeconds set_seconds,
                              LockinHistoryClear clear = nullptr, LockinHistoryRecord record = nullptr);
// The impedance page's spot mode (impedanceweb.py, on_lockin): called with each new snapshot.
typedef void (*LockinSnapshotHook)(const LockinSnapshot* s);
void lockin_set_snapshot_hook(LockinSnapshotHook hook);

// A lock-in page message handled as if it came from a page (gateway.py, _lockin_message; the impedance page's spot
// mode sends its demodulator settings this way). Releases the lock while it waits for the engine.
void lockin_message(const Msg* m);
// The settings the gateway keeps (lockin_cfg): demodulator j on, the last message, the statistics window.
bool lockin_demod_on(int j);
// The demodulators the zoom switched on (a `set` marked by "zoom" that turned one on) switched off again, all but
// `keep` (-1 for all), when the zoom moves to another demodulator or goes off (framework_plan.md, Section 99.20).
void lockin_zoom_release(int keep);
std::string lockin_last_message();
double lockin_stats_window();

// ---- the offset Delta (delta.cpp; Section 8) --------------------------------------------------------------------------

void delta_init();
bool delta_handle(const Msg* m);                          // {type: "delta", ...}
void delta_state(yyjson_mut_doc* d, yyjson_mut_val* m);  // the state's field "delta"
// Sets Delta in the engine (code 35) and in the record; false, with the record's message, if the engine refused it.
bool delta_set(double frames, const char* source);
double delta_frames();
bool delta_measured();  // the offset has been set (by hand or measured): the pass-through's delta_measured
