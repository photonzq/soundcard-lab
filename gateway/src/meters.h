// The meters (interfaces.md, Section 19) and their harmonic readings (Section 26.6): the decoding of the engine's
// meters result (a port of frontend/scm_client/meters.py) and what the checks need of the gateway's part
// (meters.cpp).
#pragma once

#include <string>

#include "json.h"

struct Result;

// The message {type: "meters", ...} for the pages from a result of the meters slot (meters.py, decode): per input
// channel the scalars, the levels (None for no signal), the flags and, from results layout version 3 (rows of more
// than 35 columns), the harmonic readings.
std::string meters_decode(const Result& r);

// For checks: replaces the question whether some page shows the meters view (view_wanted(V_METERS)); null restores it.
void meters_set_wanted_hook(bool (*wanted)());
// For checks: forget what code 82 last asked of an engine (meters_harm_sent), as a new gateway starts.
void meters_reset_sent();
