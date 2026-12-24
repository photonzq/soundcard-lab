// Switching an endpoint's Windows enhancements (its system effects) off while measuring, and back on afterwards
// (notes/framework/interfaces.md, Section 17.3). This changes a setting of the system that every program using the
// endpoint sees, so it is done only on the user's explicit consent, and every change goes through the journal of
// sysfx_journal.h first, so that sysfx_restore, the engine's shutdown or its next start puts the value back.
//
// The setting is the endpoint property PKEY_AudioEndpoint_Disable_SysFx (mmdeviceapi.h): ENDPOINT_SYSFX_ENABLED (0) or
// ENDPOINT_SYSFX_DISABLED (1), written through the endpoint's property store with IMMDevice::OpenPropertyStore
// (STGM_READWRITE). Writing an endpoint's properties normally needs administrator rights; without them the write is
// refused and nothing changes. Whether a written value takes effect for streams opened afterwards is to be checked on
// each device by listing the effects of a new stream (wasapi_stream.h).
//
// Windows: wasapi_sysfx.cpp. Linux applies no system effects to a PCM (interfaces.md, Section 27.4): sysfx_none.cpp
// gives no journal, reports every endpoint's value as unknown and refuses every change.
#pragma once

#include <cstddef>
#include <cstdint>

// The journal's default place: %LOCALAPPDATA%\soundcard-engine\sysfx_journal.txt (the folder is created) for instance
// 1, and sysfx_journal-K.txt there for instance K from 2 on (framework_plan.md, Section 148): an engine puts back
// every value of its journal when it starts and when it stops, so that engines of two instances with one journal
// would undo each other's changes.
bool sysfx_default_journal(char* path, size_t len, unsigned instance = 1);

// The endpoint's current value: 0 enabled, 1 disabled, -1 not set (enabled). Returns 0, or -1 with a message.
int sysfx_get(const wchar_t* endpoint_id, int32_t* value, char* err, size_t errlen);

// Switch the endpoint's enhancements off: note the current value in the journal, then write 1. If the write fails the
// note is removed again. Returns 0, or -1 with a message (for example, administrator rights needed).
int sysfx_disable(const wchar_t* endpoint_id, const char* journal, char* err, size_t errlen);

// Put back the value noted for the endpoint (a value that was not set is removed again) and remove the note.
// Returns 0 (also if nothing was noted), or -1.
int sysfx_restore(const wchar_t* endpoint_id, const char* journal, char* err, size_t errlen);

// Put back every value left in the journal, for example after a crash; returns the number restored, or -1 on the
// first failure (the remaining notes stay for a later attempt).
int sysfx_restore_all(const char* journal, char* err, size_t errlen);
