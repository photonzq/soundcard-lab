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
// For checks: false leaves the engine's meter bank as a page's code 80 set it (the Python port's behaviour), true
// lets the gateway switch it off while no page shows the meters (interfaces.md, Section 19.3).
void meters_set_bank_follow(bool follow);
// For checks: sends the pages' meters messages through `send` instead of send_view; null restores it.
void meters_set_send_hook(void (*send)(const std::string&));
// Whether the engine's meter bank runs for the present results mapping: its newest interval is then current. While
// no page shows the meters the gateway switches the bank off, and the slot keeps the last interval measured before.
bool meters_bank_running();
// For checks: forget what code 82 last asked of an engine (meters_harm_sent), as a new gateway starts.
void meters_reset_sent();
