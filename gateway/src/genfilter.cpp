// Stub of the part "genfilter" (modules.h): its fields of the default state, nothing else, until it is ported.
#include "defaults.h"
#include "gw.h"
#include "modules.h"

void genfilter_init() {}

bool genfilter_handle(const char* kind, const Msg* m) {
    (void)kind; (void)m;
    return false;
}

void genfilter_check() {}

void genfilter_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    jset_val(d, m, "generator", default_copy(d, "generator"));
}

void genfilter_engine_lost() {}
