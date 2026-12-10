// Stub of the part "filter" (modules.h): its fields of the default state, nothing else, until it is ported.
#include "defaults.h"
#include "gw.h"
#include "modules.h"

void filter_init() {}

bool filter_handle(const char* kind, const Msg* m) {
    (void)kind; (void)m;
    return false;
}

void filter_tick(double t) {
    (void)t;
}

void filter_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    jset_val(d, m, "filter", default_copy(d, "filter"));
}

void filter_stream_attached(double rate) {
    (void)rate;
}

void filter_engine_setup() {}

bool filter_has_name() {
    return false;
}
