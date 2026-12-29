// The FRA part's own interface (fra.cpp, a port of frontend/gateway.py's FRA polling, message handling, impulse route,
// and of scm_client/fra.py; interfaces.md, Section 13). The core calls the functions of modules.h; these are for other
// parts (generator, impedance, sweeper, calibration, files) and for the checks.
#pragma once

#include <complex>
#include <cstdint>
#include <string>
#include <vector>

#include "fra_calc.h"

// ---- what other parts read ---------------------------------------------------------------------------------------------

// The FRA's phase as last polled ("idle", "aligning", "measuring", "complete", "cancelled", "failed", "analyzing").
const char* fra_phase();

// Whether an FRA run goes on: aligning, measuring or analyzing, as the Sweeps and Impedance pages count it. A run that
// ended keeps its phase, complete, cancelled or failed, until the next one starts, and does not run.
bool fra_running();

// The newest stepped-sine fra_result JSON text, "" if none (Files page).
const std::string& fra_result_json();

// The newest saved impulse response, null if none (Files page).
const FraImpulse* fra_impulse();

// The newest gated impulse response JSON text (without revision), "" if none (Files page).
const std::string& fra_gated_json();
// fra_harmonics of the impulse kept (interfaces.md, Section 13.3), empty when it has none.
const std::string& fra_harmonics_json();
// fra_room of the impulse kept (interfaces.md, Section 13.4), empty when it has none.
const std::string& fra_room_json();
// fra_sti of the impulse kept (interfaces.md, Section 13.6), and its recomputation when the levels change
// (sti_levels.cpp): the response's transfer kept, the levels applied again.
const std::string& fra_sti_json();
void fra_sti_refresh();

// ---- hooks registered by other parts (wiring.cpp) ----------------------------------------------------------------------

// Whether a sweep runs on the Sweeps page (gateway.py, self.sweeps.running()): FRA start is refused while true.
void fra_set_sweep_running_hook(bool (*running)());

// Calibration hooks (calibrationweb.py, Section 22.2):
// - fra_correct: modifies rows in place for response/ref on raw (!filtered) input; returns true if rows were changed
//   (so normalized results are renormalized at 1 kHz via eq_response).
// - eq_response: equaliser complex response H_eq(f) for channel ch at frequency f_hz (1+0j when none).
// - gate_correct: modifies a gated impulse response in place for raw (!filtered) input.
struct FraCalibrationHooks {
    bool (*fra_correct)(std::vector<std::vector<double>>* rows, int response, int ref, bool filtered);
    std::complex<double> (*eq_response)(int ch, double f_hz);
    void (*gate_correct)(FraGateResult* res, const FraImpulse& imp);
};
void fra_set_calibration_hooks(const FraCalibrationHooks* hooks);

// ---- for the checks ----------------------------------------------------------------------------------------------------

// Record every text message the FRA part sends: target 0 = all, 1 = view V_FRA, 2 = one page, 3 = view V_SWEEP (the
// delay kept and an alignment's status, which the Sweeps page shares; framework_plan.md, Section 89.7).
void fra_set_send_hook(void (*hook)(int target, int page, const std::string& text));

// Test helpers: inject a synthetic stepped-sine or impulse result (as if read from the results mapping) and run one
// synchronous poll pass (without spawning a thread).
void fra_set_test_results(const Result* fra_res, const Result* impulse_res);
// checks only: an external run's result (slot "xresponse") for the next poll_fra_body, as fra_set_test_results
void fra_set_test_xresult(const Result* x_res);
void fra_poll_once_for_check();
void fra_set_impulse_for_check(const FraImpulse* imp);
// A function the gate handler calls while its FFT runs with the lock released (null: none), so that a check can
// replace the impulse or send another gate meanwhile (fra_impulse_review.md, finding 6). It runs unlocked.
void fra_set_gate_hook_for_check(void (*hook)());
// Build the HTTP response for /fra/impulse/{run} (wav = true for ?wav=1); false if 404.
bool fra_impulse_http_body(const std::string& run_str, bool wav, std::string* body, std::string* content_type,
                           std::string* filename);
