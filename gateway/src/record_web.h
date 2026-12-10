#pragma once

#include <string>

#include "json.h"

void record_web_init();
bool record_web_delete(const Msg* message);
void record_web_state(yyjson_mut_doc* d, yyjson_mut_val* files);
// Called with the gateway lock, to keep this process's starts, exports and deletes consistent.
bool record_busy(const std::string& folder, const std::string& name);
// The snapshots' part of the listing (/api/files; the Files part, files_data.h): it appends the data folder's
// snapshots to the array. Called without the gateway lock.
typedef void (*RecordWebSnapshots)(yyjson_mut_doc* d, yyjson_mut_val* snapshots, const std::string& folder);
void record_web_set_snapshots_hook(RecordWebSnapshots fill);
// Forget the last deletion's message, so that a newer message of the Files part shows in the state instead.
void record_web_clear_message();
