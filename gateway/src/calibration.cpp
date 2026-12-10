// Stub of the part "calibration" (modules.h): its fields of the default state, nothing else, until it is ported.
#include "defaults.h"
#include "gw.h"
#include "modules.h"

void calibration_init() {}

bool calibration_handle(const char* kind, const Msg* m) {
    (void)kind; (void)m;
    return false;
}

void calibration_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    jset_val(d, m, "calibration", default_copy(d, "calibration"));
}

void calibration_views_added(int page, unsigned added) {
    (void)page; (void)added;
}

bool calibration_needs_reload() {
    return false;
}
