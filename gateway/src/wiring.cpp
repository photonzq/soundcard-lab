// The connections between parts (the places where the Python gateway's services call one another through the gateway
// object): each part offers registration functions in its header, and this file connects them once, after every part
// has started (gw_init). A part that is not connected behaves as the Python gateway does without the other part (no
// calibration, no sweep, the FRA idle).
#include <string>

#include "fra.h"
#include "generator.h"
#include "gw.h"
#include "impedance.h"
#include "lockin.h"
#include "modules.h"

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

void gw_wire_parts() {
    lockin_set_snapshot_hook(snapshot_to_impedance);
    gen_set_delta_source_hook(delta_source);
    gen_set_fra_phase_hook(fra_phase);
    static const ImpedanceHooks kImpHooks = {fra_phase, gen_fra_warning};
    impedance_set_hooks(kImpHooks);
}
