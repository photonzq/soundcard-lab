// The Files part (files.cpp, a port of frontend/scm_client/filesweb.py; interfaces.md, Section 8.2) beyond the hooks of
// modules.h: the lock-in history's functions that the lock-in part calls (registered in wiring.cpp), the traces for
// the checks, and the checks' stand-ins.
#pragma once

#include <cstdint>
#include <string>
#include <utility>
#include <vector>

#include "files_data.h"

// The lock-in history kept for /api/trace/lockin_stream.csv (filesweb.py, lockin_history.add): new frames of the
// lock-in stream, whether or not a page shows the lock-in, at indices first, first + step, ... of index_rate indices
// per second (by capture index: step D and the capture rate; without capture time: step 1 and index_rate 0, the
// lock-in frame's index at the output rate); with the history on disk, written there too (plan Section 54).
void files_lockin_history_add(uint64_t first, uint64_t step, double rate, double index_rate, const float* data,
                              uint64_t frames, uint32_t channels);
// Clear the history behind Save CSV, on disk and in memory (the Lock-in page's Clear CSV; plan Section 54).
void files_lockin_history_clear();
// The history on disk on or off (the gateway program switches it on; the check programs leave it off).
void files_lockin_disk_enable(bool on);
// The Lock-in page's Start saving / Stop saving: the history written to disk or not (plan Section 56).
void files_lockin_history_record(bool on);
// The lock-in history on disk for another export (plan Section 57, the Impedance spot CSV): a view of its files, false
// when it holds none; seconds gets the length kept. Both with the gateway's lock held; release the view when done.
struct LockinDiskView;
bool files_lockin_disk_view(LockinDiskView* v, double* seconds);
// The Unix time of the lock-in history's time zero, capture index 0 (interfaces.md, Section 37); false while unknown.
// With the gateway's lock held.
bool files_lockin_time_zero(double* t0);
void files_lockin_disk_release();
// The length of the lock-in history in seconds (filesweb.py, set_lockin_history): held within 10 to 3600 s in memory,
// or within 10 s and 1000 h with the history on disk; NaN keeps the length (Python's _num with the history's own
// length as the default).
void files_lockin_history_seconds(double seconds);

// ---- for the checks ------------------------------------------------------------------------------------------------

// The traces of the keys that can be made now, annotated with the calibration (FilesService.traces); the lock held.
// What a page's Save CSV asks beyond the key: the spectrum in its density view (?units=density, framework_plan.md
// Section 60), dBFS/sqrt(Hz) instead of dBFS per bin; on its linear level axis (?axis=linear, Section 96), rms
// amplitudes in FS (FS/sqrt(Hz)) instead of levels.
struct TraceOptions {
    bool spectrum_density = false;
    bool spectrum_linear = false;
};
// One value of the spectrum's CSV from the result's value v (dBFS, or for the signed cross row the linear 2 Re G):
// shift is the density view's dB shift (0 in the power view). In dB: v + shift, -300 kept; the signed row 10 log10 of
// its positive part plus shift, -300 where it is not positive. Linear: the rms amplitude 10^(L/20) / sqrt(2) of the
// level L, 0 for -300; the signed row sgn(x) sqrt(|x| / 2) of x = v 10^(shift/10) (framework_plan.md, Eq. 364).
double spectrum_csv_value(double v, double shift, bool linear, bool signed_row);
std::vector<std::pair<std::string, Trace>> files_traces(const std::vector<std::string>& keys,
                                                        const TraceOptions& options = TraceOptions{});
// The snapshot history and the lock-in history as they are.
const SnapshotHistory& files_history();
const StreamHistory& files_lockin_history();
// The wall clock in place of time.time (null for it).
void files_set_clock_for_check(double (*now)());
// Texts in place of what other parts give, so that a check gives the Python reference the same inputs: the readout
// (main_readout), the stepped-sine result (fra_result_json), the gated response (fra_gated_json) and the state message
// a snapshot records (gw_state_message). A null pointer, or an empty text for the FRA's, uses the part's own.
struct FilesCheckTexts {
    const std::string* readout;
    const std::string* fra_result;
    const std::string* fra_gated;
    const std::string* state;
};
void files_set_check_texts(const FilesCheckTexts& texts);
// The answer of POST /api/snapshot as it would be sent ({"message", "level"}), with the action taken; the lock held.
std::string files_snapshot_reply();
