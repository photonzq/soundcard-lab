// Stub of the part "gen" (modules.h): its fields of the default state, nothing else, until it is ported.
#include "defaults.h"
#include "gw.h"
#include "modules.h"

void gen_init() {}

bool gen_handle(const char* kind, const Msg* m) {
    (void)kind; (void)m;
    return false;
}

void gen_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    jset_val(d, m, "tone", default_copy(d, "tone"));
    jset_val(d, m, "tones", default_copy(d, "tones"));
    jset_val(d, m, "sources", default_copy(d, "sources"));
    jset_val(d, m, "passthrough", default_copy(d, "passthrough"));
    jset_val(d, m, "fra_out", default_copy(d, "fra_out"));
}

void gen_poll() {}

void gen_check() {}

void gen_engine_lost() {}

void gen_engine_setup() {}

void gen_stop_output() {}

void gen_shutdown() {}

void gen_resolve_tone_freq() {}

bool gen_slot_plays(const char* slot) {
    (void)slot;
    return false;
}

bool gen_tone_on() {
    return false;
}

int gen_fra_outputs() {
    return 0;
}

void gen_tone_nfft_changed() {}
