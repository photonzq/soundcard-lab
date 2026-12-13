// The sweeper's functions that other parts call (sweeper.cpp, a port of frontend/scm_client/sweeper.py's
// SweepService; interfaces.md, Section 26.3). The core calls the functions of modules.h (sweep_init, sweep_handle,
// sweep_state, sweep_stop, sweep_views_added); the pure functions are in sweep_calc.h.
#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "sweep_calc.h"

// ---- what other parts ask (gateway.py: self.sweeps.running(), uses_tone0(), uses_source(k)) ------------------------

// A sweep runs (the FRA page's start is refused meanwhile).
bool sweep_running();
// A sweep plays tone 0 until it ends: the generator's tone message for tone 0 and the Calibration page's tone are
// refused, with "in use by the sweep on the Sweeps page; the change was not made" in the tone's message.
bool sweep_uses_tone0();
// A sweep plays its twin tone on engine source k until it ends: the generator's source message for slot k is refused.
bool sweep_uses_source(int k);

// The calibration part's measurement of a tone (calibrationweb.py, SW.measure_point) is sweep_measure_point in
// sweep_calc.h: the samples of one input as doubles, the rate, the tone's frequency, the band and the harmonics
// counted; false where Python gives None.

// ---- what the sweeper needs of other parts --------------------------------------------------------------------------
// Each part that keeps what the Python sweeper read from the gateway registers it at its start. Without a hook the
// sweeper does as the Python gateway does without that part's data: the FRA idle, no calibration (no K_out, no
// equaliser), no input filter, and nothing to clear in the generator.

// The FRA's phase as last polled (gateway.py, self.fra_phase): a start is refused while it is "aligning",
// "measuring" or "analyzing".
void sweep_set_fra_phase_hook(const char* (*fra_phase)());

// The generator: engine source k was switched off by the sweeper's code 41 (gateway.py, source_playing &= ~(1 << k)),
// so that the Generator page no longer shows it as playing.
void sweep_set_source_stopped_hook(void (*stopped)(int k));

// Optional richer generator integration (wired once the generator part is present): shared-output warning, tone 0 and
// the two tones' engine source k save/restore, "in use by the sweep" message, and which sources are busy. When
// absent, tone 0 falls back to the store's "tone" object, the source restores via CMD_SOURCE_OFF +
// source_stopped_hook, and every source counts as free.
struct SweepSavedTone {
    bool on;
    double freq_hz, dbfs, phase_deg;
    int64_t channels;
};
struct SweepSavedSource {
    bool on;
    std::vector<double> cmd_args;
    std::vector<int64_t> cmd_iargs;
    std::string cmd_text;
    double burst_period, burst_on;
};
struct SweepGeneratorHooks {
    std::string (*shared_warning)(uint32_t outputs, const char* own_name);
    void (*save_tone0)(SweepSavedTone* out);
    void (*set_tone0_message)(const char* msg);
    void (*save_source)(int k, SweepSavedSource* out);
    void (*restore_source)(int k, bool keep_on);
    void (*set_source_message)(int k, const char* msg);
    // engine source k is switched on or plays: a sweep of two tones takes the first of 0 to 5 that is not
    bool (*source_busy)(int k);
};
void sweep_set_generator_hooks(const SweepGeneratorHooks& hooks);

// The input filter: the applied filter's response H of input channel ch at f (gateway.py, _filter_correction); false
// where no filter applies (H = 1). The sweeper divides the filtered input's amplitudes by |H| (Section 20.4).
typedef bool (*SweepFilterResponse)(int channel, double f_hz, double* re, double* im);
void sweep_set_filter_hook(SweepFilterResponse response);

// The calibration (calibrationweb.py): k_output gives K in V/FS of output c (false where it has none, or 0);
// eq_response the input equaliser's H_eq(f) of input ch (false: 1, no equaliser at the input's rate or the
// compensation off); has_eq whether the input has an equaliser loaded (eq_sos is not None); compensate the block y of
// the raw input run through that equaliser from the steady state of its first frame, the first `pre` frames then
// dropped (null: y from pre on as it is).
struct SweepCalibrationHooks {
    bool (*k_output)(int c, double* k);
    bool (*eq_response)(int ch, double f_hz, double* re, double* im);
    bool (*has_eq)(int ch);
    void (*compensate)(int ch, const std::vector<double>& y, size_t pre, std::vector<double>* out);
};
void sweep_set_calibration_hooks(const SweepCalibrationHooks& hooks);

// ---- for the checks -------------------------------------------------------------------------------------------------

// The monotonic clock and the wait of the step's loop (time.monotonic and asyncio.sleep(0.02)); null for the real
// ones. The sleep stand-in runs with the lock released, as gw_sleep's sleep does.
void sweep_set_clock(double (*now)(), void (*sleep)(double seconds));
// Every message the sweeper sends to pages, also given to this hook: target 0 every page, 1 the pages that show the
// sweep view, 2 the one page `page`.
void sweep_set_send_hook(void (*hook)(int target, int page, const std::string& text));

// Offline environment stand-in for checks (no real engine or shared-memory mappings). Null for real engine/mappings.
struct SweepTestEnv {
    bool engine_present;
    bool stream_present;
    double stream_rate;
    uint32_t stream_channels;
    std::string stream_name;
    bool has_harmonics_slot;
    bool has_output_rate;
    double output_rate;
    uint64_t (*write_count)(bool filtered);
    bool (*copy_range)(bool filtered, uint64_t first, uint64_t end, std::vector<float>* out);
    bool (*read_harmonics)(uint64_t newer_than, Result* out);
};
void sweep_set_test_env(const SweepTestEnv* env);
// Waits (releasing G->mu) until the running sweep task finishes.
void sweep_wait_idle_for_check();
