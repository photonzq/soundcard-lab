#pragma once

#include "json.h"

void record_web_init();
bool record_web_delete(const Msg* message);
void record_web_state(yyjson_mut_doc* d, yyjson_mut_val* files);
// Called with the gateway lock, to keep this process's starts, exports and deletes consistent.
bool record_busy(const std::string& folder, const std::string& name);
