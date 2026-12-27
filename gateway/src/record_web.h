#pragma once

#include <map>
#include <string>

#include "json.h"

void record_web_init();
bool record_web_delete(const Msg* message);
// A stream's normalized copy, the files message's action normalize with the stream's sidecar (framework_plan.md,
// Section 164.4): made in a task of its own; the reply goes to the data folder's line.
bool record_web_normalize(const Msg* message);
// The data folder's reply line (interfaces.md, Sections 8 and 8.2; ui_audit.md, FIL-10): the state's
// files.folder_message and files.folder_level, the replies to the deletions in the folder's tables (a recording here, a
// saved snapshot in files.cpp), apart from the Snapshots panel's files.message; absent until the first deletion.
void record_web_state(yyjson_mut_doc* d, yyjson_mut_val* files);
// Called with the gateway lock, to keep this process's starts, exports and deletes consistent.
bool record_busy(const std::string& folder, const std::string& name);
// The Record panel's exports that run now (record.cpp): each sidecar's path (the folder joined with its file name) with
// "wav" or "h5". Called with the gateway lock; the Files page's listing marks those streams as being exported.
std::map<std::string, std::string> record_exports_now();
// The snapshots' part of the listing (/api/files; the Files part, files_data.h): it appends the data folder's
// snapshots to the array. Called without the gateway lock.
typedef void (*RecordWebSnapshots)(yyjson_mut_doc* d, yyjson_mut_val* snapshots, const std::string& folder);
void record_web_set_snapshots_hook(RecordWebSnapshots fill);
// A reply on the data folder's line, tagged with the page whose request it answers (reply.h): a deletion's, at the
// level "error" for a refusal or a failure and "ok" otherwise.
void record_web_folder_say(const std::string& text, bool error);
