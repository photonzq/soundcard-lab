// Stub of the part "fra" (modules.h): its fields of the default state, nothing else, until it is ported.
#include "defaults.h"
#include "gw.h"
#include "modules.h"

void fra_init() {}

bool fra_handle(const char* kind, const Msg* m) {
    (void)kind; (void)m;
    return false;
}

void fra_tick(double t) {
    (void)t;
}

void fra_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    jset_val(d, m, "fra_available", default_copy(d, "fra_available"));
    jset_val(d, m, "fra_phase", default_copy(d, "fra_phase"));
}

void fra_results_closed() {}

void fra_views_added(int page, unsigned added) {
    (void)page; (void)added;
}

void fra_stop_output() {}

bool fra_route_init() {
    return false;
}
