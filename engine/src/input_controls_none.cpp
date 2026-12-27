// The input's controls where the engine reaches none (input_controls_platform.h): Android, until its layer reads the
// input's gains (framework_plan.md, Section 159.9). The mapping lists no control and no route, every source as not
// used, and the codes 68 and 69 are refused with the replies of interfaces.md, Section 28.4.
#include "input_controls_platform.h"

#include <cstdio>
#include <cstring>
#include <limits>

void input_controls_update(void* base, AudioStream* in, uint32_t channel_map, bool, bool) {
    if (base == nullptr) return;
    InputControlsHeader* h = static_cast<InputControlsHeader*>(base);
    seq_write_begin(&h->seq);
    h->count = 0;
    h->route_count = 0;
    h->mode = CTL_MODE_NONE;
    h->channel_map = channel_map;
    h->base_volume = std::numeric_limits<double>::quiet_NaN();
    h->route_volume = std::numeric_limits<double>::quiet_NaN();
    std::memset(input_statuses(base), 0, kInputControlSources * sizeof(InputSourceStatus));  // SRC_NOT_USED
    std::snprintf(input_card_text(base), 64, "%s", "");
    std::snprintf(input_microphone_text(base), 96, "%s", in != nullptr ? in->name : "");
    h->updates += 1;
    seq_write_end(&h->seq);
}

int input_control_set(void*, AudioStream* in, uint32_t, int, double, double* readback, char* reply, size_t n) {
    *readback = std::numeric_limits<double>::quiet_NaN();
    std::snprintf(reply, n, in == nullptr ? "no input" : "no such control");
    return in == nullptr ? 1 : 2;
}

int input_route_set(void*, AudioStream* in, uint32_t, const char*, char* reply, size_t n) {
    std::snprintf(reply, n, in == nullptr ? "no input" : "not PipeWire's input");
    return in == nullptr ? 1 : 3;
}

void input_controls_close() {}
