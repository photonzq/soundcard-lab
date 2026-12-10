// Stub of the part "preview" (modules.h): its fields of the default state, nothing else, until it is ported.
#include "defaults.h"
#include "gw.h"
#include "modules.h"

void preview_init() {}

bool preview_handle(const char* kind, const Msg* m) {
    (void)kind; (void)m;
    return false;
}

void preview_check() {}

void preview_tick(double t) {
    (void)t;
}

void preview_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    jset_val(d, m, "preview", default_copy(d, "preview"));
}

void preview_engine_lost() {}
