// Physical units in the exported traces (notes/framework/interfaces.md, Section 22.6: "Exports carry both units and the
// calibration's name"); a port of frontend/scm_client/calexport.py. The Files page's traces (files.cpp) stay in full
// scale; calexport_annotate adds the calibration in force to each trace's info and, beside the full-scale columns or
// rows, the same values in physical units where the calibration has what they need:
//
// - a value in FS (a sample, an rms, a peak) times K in V/FS gives V (plan, Eq. 75), and times sqrt(2) p0 10^(L_FS/20)
//   gives Pa, with p0 = 20 uPa and L_FS the level in dB SPL of a full-scale sine (Eq. 79);
// - a level in dBFS, a full-scale sine reading 0 dBFS, plus 20 log10(K/sqrt 2) gives dBV, plus 2.2185 dB more gives dBu
//   (Eq. 76), and plus L_FS gives dB SPL;
// - a density in dBFS/sqrt(Hz), a full-scale sine's power in 1 Hz as 0 dB, takes the level's offsets: dBV/sqrt(Hz)
//   (dB re 1 V/sqrt(Hz)), dBu/sqrt(Hz) and dB SPL/sqrt(Hz) (framework_plan.md, Section 58);
// - a frequency response's gain in dB plus 20 log10(K_response/K_output) gives the gain in V/V against the generator, or
//   plus 20 log10(K_response/K_reference) with a reference input (Eq. 82);
// - the lock-in's X + iY in FS rms times the gateway's factor K_in H_eq(h f_r) gives V rms (Section 22.6).
//
// A channel without the factor gets an empty value. The names of added columns end in the unit (ch1_V, ch1_dBV,
// gain_v_db); added table rows name the unit in brackets as the full-scale rows do.
#pragma once

#include <string>
#include <vector>

#include "files_data.h"

// The calibration in force as calexport reads it (CalibrationService's cal, k, fs_spl, volume_status,
// compensation_on, and the lock-in snapshot's factors per demodulator): calexport_source fills it from the calibration
// part (calibration.h) and the lock-in part (lockin.h); the checks give stand-ins.
struct CalExportEntry {
    int channel;
    double k_v_per_fs;  // NaN where the file has none (None)
    double fs_spl_db;   // NaN where the file has none (None); inputs only
};

struct CalExportFactor {
    bool has;  // the demodulator has a factor [re, im] (not None)
    double re, im;
};

struct CalExportSource {
    std::string name;
    double f_cal_hz;
    bool volume_ok;
    std::string volume_message;
    bool compensation_on;
    std::vector<CalExportEntry> inputs, outputs;  // in the file's order
    std::vector<CalExportFactor> demods;          // the lock-in snapshot's demodulators; empty without a snapshot
};

// The calibration in force and the newest lock-in snapshot's factors (the gateway's lock held).
CalExportSource calexport_source();
// Add the calibration to the trace's info and its values in physical units where it can (calexport.annotate); key is
// the trace's name of the Files page's TRACES.
void calexport_annotate(const CalExportSource& cal, const std::string& key, Trace* t);
