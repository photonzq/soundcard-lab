// The input's controls, read and set by the platform's layer (interfaces.md, Section 28): alsa_input_controls.cpp on
// Linux, wasapi_input_controls.cpp on Windows. Called from the engine's main thread only, after the input's capture
// has started (so that the codec shows which converter records). They write the mapping of input_controls.h.
#pragma once

#include <cstddef>
#include <cstdint>

#include "audio.h"
#include "input_controls.h"

// List the controls of the input `in` (null: there is none) into the mapping at `base`. full: run the outside tools
// and read the codec's description again (at an open, on code 67); otherwise (once a second) the values are read
// again, and the slow sources only when the layer has a reason: an event of the card's controls since the last update,
// or, for PipeWire's shared input, the time since pw-dump last ran (input_controls_refresh.h, interfaces.md Section
// 28.3). zero_digital: put the digital controls at 0 dB (at an open, plan Section 37.9 decision 1).
void input_controls_update(void* base, AudioStream* in, uint32_t channel_map, bool full, bool zero_digital);

// Code 68: set control `index` to `db` (the nearest position). Returns 0, or the result code of Section 28.4 with
// `reply` (at most 63 characters) and the status entries saying why; *readback is the value read back.
int input_control_set(void* base, AudioStream* in, uint32_t channel_map, int index, double db, double* readback,
                      char* reply, size_t n);

// Code 69: choose PipeWire's input route `name`. Returns 0 or a result code, as for input_control_set.
int input_route_set(void* base, AudioStream* in, uint32_t channel_map, const char* name, char* reply, size_t n);

// Free what the layer holds (the mixer), at the engine's end.
void input_controls_close();
