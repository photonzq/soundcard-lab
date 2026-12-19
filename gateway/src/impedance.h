// The impedance page's functions that other parts call (impedance.cpp, a port of frontend/scm_client/impedanceweb.py;
// interfaces.md, Section 13.1). The core calls the functions of modules.h; these are for the FRA, the lock-in and the
// Files page, and for the checks.
#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "json.h"

// ---- called by other parts ---------------------------------------------------------------------------------------------

// A stepped-sine result read from the FRA slot (gateway.py, _poll_fra: self.impedance.on_fra_result): the FRA part
// calls it after it has broadcast the fra_result, with the run, the rows exactly as it sends them in fra_result
// (rows[0] the frequencies, rows[1] and rows[2] H1's gain in dB and phase in degrees, rows[5] the coherence; NaN where
// the page gets null) and the result's reference and response inputs. Stored when this page started the run.
// dwell_ms and dwell_max_ms are the run's shortest and longest point's dwell (fra_result's; framework_plan.md, Section
// 90), below 0 when not known; the device's sweep keeps them for the result bar (impedance_plan.md, Section 9.8).
void impedance_on_fra_result(int64_t run, const std::vector<std::vector<double>>& rows, int64_t reference,
                             int64_t response, double dwell_ms = -1.0, double dwell_max_ms = -1.0);
// The FRA's status as the FRA part polls it (gateway.py, _poll_fra: self.impedance.on_fra_status), called whenever the
// fra_status message changes, with that message's text ({"type": "fra_status", "run", "phase", "done", "total",
// "message"}); forwarded to the impedance page with the role.
void impedance_on_fra_status(const std::string& status_json);
// Whether the impedance service started this FRA run (the newest 32 runs it started are kept), so that the FRA part can
// mark the run's status and result with "origin": "impedance" and the FRA page leave them to the Impedance page
// (ui_audit.md, ACT-1).
bool impedance_started_run(int64_t run);
// A partial stepped result of a run (the columns measured so far, as impedance_on_fra_result takes rows): while the
// Impedance page's device sweep measures, its points so far go to the pages as impedance_result with "partial":
// true, corrected with the calibration in force; nothing is stored (impedance_plan.md, Section 9.6). The dwells as
// impedance_on_fra_result takes them.
void impedance_on_fra_partial(int64_t run, const std::vector<std::vector<double>>& rows, int64_t reference,
                              int64_t response, double dwell_ms = -1.0, double dwell_max_ms = -1.0);
// A lock-in snapshot (gateway.py, _send_lockin: self.impedance.on_lockin), called by the lock-in part with each
// snapshot it reads (at most ten times a second), whether or not a page shows the lock-in; null when none was read.
// Fields used: demods[6].enabled, ref_hz, x, y, mean_x, mean_y, std_x, std_y, settled, overload, ref_missing.
void impedance_on_lockin(yyjson_mut_val* snap);

// For the Files page (filesweb.py): whether there is a corrected sweep (gw.impedance.result_arrays is not None), and
// the sweep as a Files-page trace (a table, ImpedanceService.trace), made in d; null without a sweep.
bool impedance_has_result();
// Whether the spot CSV from the lock-in history keeps the frame at capture index `index`: not when it lies within a spot
// run before that run's first settled reading (impedance_plan.md, Section 9.4).
bool impedance_spot_frame_kept(int64_t index);
yyjson_mut_val* impedance_trace(yyjson_mut_doc* d);

// What the page needs of the FRA's side of the gateway that has no function of its own yet: the FRA's phase as last
// polled (gateway.py, self.fra_phase) and the warning of other sources on the driven outputs (gateway.py,
// _fra_warning(mask)). The part that keeps them registers them at its start; without them the phase is "idle" and the
// warning empty.
struct ImpedanceHooks {
    const char* (*fra_phase)();
    std::string (*fra_warning)(uint32_t mask);
};
void impedance_set_hooks(const ImpedanceHooks& hooks);

// For the Files page (framework_plan.md, Section 97). The data folder's fixture calibration sets appended to arr, in
// the order the Impedance page lists them, each {file, name, comment, saved_at, steps, bytes, mtime}: only files whose
// format is a set's; mtime in seconds since 1970. Whether an uploaded file may become impedance_sets/STEM.json: STEM
// a name the page takes, the text a set of this program, of a version Load reads (why says what is wrong). And the
// state's list of the sets read again after the folder changed from outside the page (an upload).
void impedance_sets_listing(yyjson_mut_doc* d, yyjson_mut_val* arr);
bool impedance_upload_check(const std::string& stem, const std::string& text, std::string* why);
void impedance_sets_changed();

// ---- for the checks ----------------------------------------------------------------------------------------------------

void impedance_set_clock(double (*now)());          // the wall clock (time.time), null for the real one
void impedance_set_folder(const std::string& dir);  // the data folder in place of record_folder(), "" for it
void impedance_set_spot_on(bool on);                // the spot mode on or off without the tone and the lock-in
std::string impedance_result_text();                // the impedance_result message as sent last
std::string impedance_ts_text();                    // the impedance_ts message as sent last
// The Thiele-Small fit's settings, as the impedance_ts message's cfg has them, for a preset (plan Section 86.11).
yyjson_mut_val* impedance_ts_settings(yyjson_mut_doc* d);
bool impedance_csv(std::string* text);              // /impedance/result.csv's body; false without a sweep
bool impedance_ts_csv(std::string* text);           // /impedance/ts.csv's body; false without a valid T/S result
bool impedance_zma(std::string* text);              // /impedance/result.zma's body
std::string impedance_current_set_text();           // /impedance/set/current.json's body
std::string impedance_spot_text();                  // the last impedance_spot message, "" if none
std::string impedance_partial_text();               // the last partial impedance_result sent, "" if none (9.6)
std::string impedance_status_text();                // the last impedance_status message, "" if none
