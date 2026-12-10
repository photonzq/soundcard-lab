// Stub of the part "files" (modules.h): its fields of the default state, nothing else, until it is ported.
#include "defaults.h"
#include "gw.h"
#include "modules.h"

void files_init() {}

bool files_handle(const char* kind, const Msg* m) {
    (void)kind; (void)m;
    return false;
}

void files_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    jset_val(d, m, "files", default_copy(d, "files"));
}

void files_lockin_history_state(yyjson_mut_doc* d, yyjson_mut_val* lockin) {
    (void)d; (void)lockin;
}
