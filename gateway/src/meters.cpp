// Stub of the part "meters" (modules.h): its fields of the default state, nothing else, until it is ported.
#include "defaults.h"
#include "gw.h"
#include "modules.h"

void meters_init() {}

bool meters_handle(const char* kind, const Msg* m) {
    (void)kind; (void)m;
    return false;
}

void meters_check() {}

void meters_tick(double t) {
    (void)t;
}

void meters_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    jset_val(d, m, "meters_message", default_copy(d, "meters_message"));
    jset_val(d, m, "meters_interval", default_copy(d, "meters_interval"));
    jset_val(d, m, "meters_harmonics", default_copy(d, "meters_harmonics"));
}

void meters_engine_setup() {}

void meters_shutdown() {}
