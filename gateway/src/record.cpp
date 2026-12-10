// Stub of the part "record" (modules.h): its fields of the default state, nothing else, until it is ported.
#include "defaults.h"
#include "gw.h"
#include "modules.h"

void record_init() {}

bool record_handle(const char* kind, const Msg* m) {
    (void)kind; (void)m;
    return false;
}

void record_tick(double t) {
    (void)t;
}

void record_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    jset_val(d, m, "record", default_copy(d, "record"));
}

std::string record_folder() { return home_folder() + "/soundcard-recordings"; }
