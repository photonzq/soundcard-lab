// The connections between parts (the places where the Python gateway's services call one another through the gateway
// object): each part offers registration functions in its header, and this file connects them once, after every part
// has started (gw_init). A part that is not connected behaves as the Python gateway does without the other part (no
// calibration, no sweep, the FRA idle).
#include <algorithm>
#include <complex>
#include <limits>
#include <string>
#include <vector>

#include "calibration.h"
#include "files.h"
#include "fra.h"
#include "generator.h"
#include "gw.h"
#include "impedance.h"
#include "input_filter.h"
#include "lockin.h"
#include "modules.h"
#include "preview.h"
#include "record_web.h"
#include "sweeper.h"

// The impedance page's spot mode follows every lock-in snapshot (gateway.py, _send_lockin: self.impedance.on_lockin),
// as the pages get it.
static void snapshot_to_impedance(const LockinSnapshot* s) {
    std::string text = lockin_snapshot_json(s);
    yyjson_doc* doc = yyjson_read(text.data(), text.size(), 0);
    if (doc == nullptr) return;
    yyjson_mut_doc* md = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* v = yyjson_val_mut_copy(md, yyjson_doc_get_root(doc));
    impedance_on_lockin(v);
    yyjson_mut_doc_free(md);
    yyjson_doc_free(doc);
}

// The pass-through's delta_measured: the offset was set by hand or measured (gateway.py, _poll_pass: delta source).
static const char* delta_source() { return delta_measured() ? "set" : "none"; }

// ---- sweeper <-> generator & input filter --------------------------------------------------------------------------

static GenSource g_sweep_saved_source = {};

static void sweep_source_stopped(int k) {
    if (k >= 0 && k < kGenSourceSlots) gen_set_source_playing(gen_source_playing() & ~(1u << k));
}

static bool sweep_filter_response(int channel, double f_hz, double* re, double* im) {
    std::complex<double> h(1.0, 0.0);
    filter_correction(channel, &f_hz, 1, &h);
    *re = h.real();
    *im = h.imag();
    return true;
}

static std::string sweep_shared_warning(uint32_t outputs, const char* own_name) {
    auto shared = gen_fra_shared(outputs);
    std::vector<std::pair<int, std::vector<std::string>>> filtered;
    for (const auto& e : shared) {
        std::vector<std::string> names;
        for (const std::string& n : e.second)
            if (!own_name || n != own_name) names.push_back(n);
        if (!names.empty()) filtered.push_back({e.first, std::move(names)});
    }
    // worded as the FRA's (ui_audit.md, SWP-21): "Output 1 also plays the tone generator: the response contains it."
    return gen_shared_sentence(std::move(filtered), "the response contains");
}

static void sweep_save_tone0(SweepSavedTone* out) {
    const GenTone* t = gen_tone_data(0);
    if (t == nullptr) return;
    out->on = t->on;
    out->freq_hz = t->freq_hz;
    out->dbfs = t->dbfs;
    out->phase_deg = t->phase_deg;
    out->channels = t->channels;
}

static void sweep_set_tone0_message(const char* msg) {
    if (GenTone* t = gen_tone_data(0)) t->message = msg ? msg : "";
}

static void sweep_save_source(int k, SweepSavedSource* out) {
    const GenSource* s = gen_source_data(k);
    if (s == nullptr) return;
    g_sweep_saved_source = *s;
    out->on = s->on;
    out->burst_period = s->burst_period;
    out->burst_on = s->burst_on;
    if (s->on) {
        GenCommandArgs cmd = gen_source_command(*s);
        out->cmd_args = std::move(cmd.args);
        out->cmd_iargs = std::move(cmd.iargs);
        out->cmd_text = std::move(cmd.text);
    }
}

static void sweep_restore_source(int k, bool keep_on) {
    GenSource* s = gen_source_data(k);
    if (s == nullptr) return;
    *s = g_sweep_saved_source;
    if (!keep_on) {
        s->on = false;
        s->applied_db = std::numeric_limits<double>::quiet_NaN();
    }
}

static void sweep_set_source_message(int k, const char* msg) {
    if (GenSource* s = gen_source_data(k)) s->message = msg ? msg : "";
}

// A sweep of two tones takes the first of engine sources 0 to 5 that is neither switched on nor playing
// (interfaces.md, Section 26.3).
static bool sweep_source_busy(int k) {
    const GenSource* s = gen_source_data(k);
    return ((gen_source_playing() >> k) & 1u) != 0 || (s != nullptr && s->on);
}

void gw_wire_parts() {
    lockin_set_snapshot_hook(snapshot_to_impedance);
    gen_set_delta_source_hook(delta_source);
    gen_set_fra_phase_hook(fra_phase);
    gen_set_sweep_hooks(sweep_uses_tone0, sweep_uses_source);
    // The Generator page's preview asks for its phase trigger's reference again after every tone or source command
    // (interfaces.md, Section 8.10).
    gen_set_output_command_hook(preview_generator_command);
    static const ImpedanceHooks kImpHooks = {fra_phase, gen_fra_warning};
    impedance_set_hooks(kImpHooks);
    fra_set_sweep_running_hook(sweep_running);
    sweep_set_fra_phase_hook(fra_phase);
    sweep_set_source_stopped_hook(sweep_source_stopped);
    sweep_set_filter_hook(sweep_filter_response);
    static const SweepGeneratorHooks kSweepGenHooks = {
        sweep_shared_warning, sweep_save_tone0, sweep_set_tone0_message,
        sweep_save_source, sweep_restore_source, sweep_set_source_message, sweep_source_busy,
    };
    sweep_set_generator_hooks(kSweepGenHooks);

    static const FilterEqualiserHooks kFilterEqHooks = {
        cal_compensation_on, cal_eq_rows, cal_refresh_for_rate, cal_compensation_state,
    };
    filter_set_equaliser_hooks(&kFilterEqHooks);
    lockin_set_calibration_hooks(cal_lockin_factor, cal_name);
    static const FraCalibrationHooks kFraCalHooks = {
        cal_fra_correct, cal_eq_response_c, cal_gate_correct,
    };
    fra_set_calibration_hooks(&kFraCalHooks);
    static const SweepCalibrationHooks kSweepCalHooks = {
        cal_k_output, cal_eq_response, cal_has_eq, cal_compensate,
    };
    sweep_set_calibration_hooks(kSweepCalHooks);

    // The Files part keeps the lock-in history (gateway.py: self.files.lockin_history.add and set_lockin_history) and
    // lists the snapshots beside the recordings (datafiles.listing).
    lockin_set_history_hooks(files_lockin_history_add, files_lockin_history_seconds, files_lockin_history_clear,
                             files_lockin_history_record);
    record_web_set_snapshots_hook(snapshot_listing);
}
