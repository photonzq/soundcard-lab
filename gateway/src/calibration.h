// The calibration service (calibration.cpp, a port of frontend/scm_client/calibrationweb.py;
// notes/framework/interfaces.md, Section 22): calibration files in the data folder's `calibration` subfolder,
// Calibration page actions, IIR equalisers loaded alongside the input filter, physical-unit factors, FRA / gate /
// lock-in / sweeper corrections, and HTTP routes (/calibration, /calibration/{part}.csv, /calibration/file/{name}.json).
#pragma once

#include <complex>
#include <cstdint>
#include <string>
#include <vector>

#include "calibration_calc.h"
#include "fra_calc.h"
#include "input_filter.h"
#include "json.h"

// ---- cross-part queries (wired in wiring.cpp) ----------------------------------------------------------------------

// Output or input factor K in V/FS; false when unset.
bool cal_k(const char* kind, int ch, double* out);
bool cal_k_output(int ch, double* out);
// Full-scale SPL offset L_FS in dB SPL; false when unset.
bool cal_fs_spl(int ch, double* out);

bool cal_compensation_on();
void cal_eq_rows(int ch, std::vector<FilterRow>* out);
void cal_refresh_for_rate();
void cal_compensation_state(yyjson_mut_doc* d, yyjson_mut_val* obj);

bool cal_eq_response(int ch, double f_hz, double* re, double* im);
std::complex<double> cal_eq_response_c(int ch, double f_hz);
bool cal_has_eq(int ch);
void cal_compensate(int ch, const std::vector<double>& y, size_t pre, std::vector<double>* out);

bool cal_lockin_factor(int ch, double f_hz, double* re, double* im);
std::string cal_name();

bool cal_fra_correct(std::vector<std::vector<double>>* rows, int response, int ref, bool filtered);
void cal_gate_correct(FraGateResult* gr, const FraImpulse& imp);

// The stream's volume settings against the file's (interfaces.md, Section 22.4): each direction apart, so that a page
// that converts only inputs (or only outputs) warns only of that direction's volume, and both together. A message is
// empty while its direction agrees; it begins "Windows' volume differs from the calibration's: " on Windows and "The
// system volume differs from the calibration's: " elsewhere.
struct CalVolumeStatus {
    bool input_ok = true, output_ok = true;
    std::string input_message, output_message;
    std::string message;  // both directions, as cal_volume_status gives it
};
void cal_volume_parts(CalVolumeStatus* out);
// Both directions: true while neither differs; the message names each that does.
bool cal_volume_status(std::string* message);
// The channels of the file's input or output entries, in the file's order, and the calibration frequency (the exports'
// record of the calibration, calexport.info).
void cal_channels(const char* kind, std::vector<int>* out);
double cal_f_cal_hz();
bool cal_csv_part(const std::string& part, std::string* out);

// For the Files page (framework_plan.md, Section 97). The data folder's calibration files appended to arr, sorted by
// name without regard to case, each {file, name, note, created, instruments, bytes, mtime, in_force}: only files
// whose format is scm-calibration-1, as the Calibration page lists them; mtime in seconds since 1970; in_force for
// the file current.txt names. And whether an uploaded file may become calibration/STEM.json: STEM a name the
// Calibration page takes, the text read as Load reads it (why says what is wrong).
void cal_files_listing(yyjson_mut_doc* d, yyjson_mut_val* arr);
bool cal_upload_check(const std::string& stem, const std::string& text, std::string* why);

// ---- for the checks -------------------------------------------------------------------------------------------------

struct CalSlotInfo {
    bool present;
    bool volume_known;
    double volume_db;
    bool volume_mute;
    std::string device_id;
    std::string device_name;
    int64_t sample_rate;
};

struct CalTestEnv {
    bool stream_present;
    double stream_rate;
    uint32_t stream_channels;
    uint64_t (*write_count)();
    bool (*copy_range)(uint64_t first, uint64_t end, std::vector<float>* out);
    bool use_slots;
    CalSlotInfo input_slot;
    CalSlotInfo output_slot;
};

// Override the calibration storage folder for checks (empty resets to record_folder() + "/calibration").
void calibration_set_folder_for_check(const std::string& folder);
void calibration_set_send_hook(void (*hook)(int target, int page, const std::string& text));
void calibration_set_test_env(const CalTestEnv* env);
// A stand-in for whether the Sweeps page's sweep plays tone 0 (null: the sweeper's sweep_uses_tone0).
void calibration_set_sweep_hook_for_check(bool (*uses_tone0)());
