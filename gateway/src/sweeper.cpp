// Stub of the part "sweep" (modules.h): its fields of the default state, nothing else, until it is ported.
#include "defaults.h"
#include "gw.h"
#include "modules.h"

void sweep_init() {}

bool sweep_handle(const char* kind, const Msg* m) {
    (void)kind; (void)m;
    return false;
}

void sweep_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    jset_val(d, m, "sweep", default_copy(d, "sweep"));
}

void sweep_stop(const char* why) {
    (void)why;
}

void sweep_views_added(int page, unsigned added) {
    (void)page; (void)added;
}
