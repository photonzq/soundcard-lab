// Stub of the part "impedance" (modules.h): its fields of the default state, nothing else, until it is ported.
#include "defaults.h"
#include "gw.h"
#include "modules.h"

void impedance_init() {}

bool impedance_handle(const char* kind, const Msg* m) {
    (void)kind; (void)m;
    return false;
}

void impedance_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    jset_val(d, m, "impedance", default_copy(d, "impedance"));
}

void impedance_views_added(int page, unsigned added) {
    (void)page; (void)added;
}
