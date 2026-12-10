// The Python gateway's state at start-up (state_defaults.inc, made by gateway/tools/make_state_defaults.py): each part
// starts its settings from its fields, so that the pages see the same fields with the same values.
#pragma once

#include <string>

#include "json.h"

// The field `key` of the default state (a read-only value), or null.
yyjson_val* state_default(const char* key);
// The store's object `name` set to a copy of the default field `key` (an object), and returned.
yyjson_mut_val* store_default(const char* name, const char* key);
// A copy of the default field `key` into d (a JSON null if there is none).
yyjson_mut_val* default_copy(yyjson_mut_doc* d, const char* key);
// The user's home folder, for "~/..." in the defaults.
std::string home_folder();
