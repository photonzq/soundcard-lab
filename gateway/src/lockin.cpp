// Stub of the part "lockin" (modules.h): its fields of the default state, nothing else, until it is ported.
#include "defaults.h"
#include "gw.h"
#include "modules.h"

void lockin_init() {}

bool lockin_handle(const char* kind, const Msg* m) {
    (void)kind; (void)m;
    return false;
}

void lockin_tick(double t) {
    (void)t;
}

void lockin_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    jset_val(d, m, "lockin", default_copy(d, "lockin"));
    jset_val(d, m, "delta", default_copy(d, "delta"));
}

void lockin_results_closed() {}

void lockin_stream_attached() {}

void lockin_set_delta(double frames, const char* source) {
    (void)frames; (void)source;
}
