// Stub of the part "main" (modules.h): its fields of the default state, nothing else, until it is ported.
#include "defaults.h"
#include "gw.h"
#include "modules.h"

void main_init() {}

void main_stream_attached() {}

void main_stream_closed() {}

void main_results_closed() {}

void main_engine_setup() {}

void main_read() {}

void main_send_traces() {}

std::string main_readout() {
    return "";
}

bool main_handle(const char* kind, const Msg* m) {
    (void)kind; (void)m;
    return false;
}

void main_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    jset_val(d, m, "scope", default_copy(d, "scope"));
    jset_val(d, m, "spectrum", default_copy(d, "spectrum"));
    jset_val(d, m, "spectrogram", default_copy(d, "spectrogram"));
    jset_val(d, m, "measure", default_copy(d, "measure"));
    jset_val(d, m, "persist", default_copy(d, "persist"));
}

void main_page_opened(int page) {
    (void)page;
}

void main_views_added(int page, unsigned added) {
    (void)page; (void)added;
}

double main_spectrum_nfft() {
    return 0.0;
}

void main_set_delta_value(double frames) {
    (void)frames;
}
