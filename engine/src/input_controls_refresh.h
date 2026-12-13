// When the input's controls read their slow sources (interfaces.md, Section 28.3): the codec's description in
// /proc/asound/card<n>/codec#<m>, which the kernel of an Intel HD-Audio card builds by querying the codec over its link
// at every read (20.8 % of the engine's processor time at default settings when it was read every second, measured on a
// mini PC), and PipeWire's pw-dump, a process of its own that dumps PipeWire's whole graph. The card's mixer values are
// not among them: ALSA keeps them in the engine's memory and updates them from the card's events, so reading them every
// second costs nothing outside the engine.
//
// The slow sources are read at an open of the input and on code 67 (full), after an event of the card's controls (a
// jack plugged or pulled, a control changed by the user, by PipeWire or by the driver's automatic microphone switch),
// and, for PipeWire's shared input, now and then without an event, since a change made in PipeWire's software alone
// (its software volume, the source it links to the engine) sends the card no event. Portable, so that the checks run
// on any computer (input_controls_checks in the engine diagnostics); the Linux layer (alsa_input_controls.cpp) keeps
// one ControlsRefresh and asks it at every update.
#pragma once

#include <cstdint>

#include "input_controls.h"

// pw-dump without an event while PipeWire's tools answer and its state is usable: a software-only change in PipeWire
// shows within this time.
constexpr uint64_t kPipeWireRecheckMs = 30000;
// pw-dump without an event while its output could not be read or showed a source that is not a microphone: the state
// the user is asked to fix (plug in or choose a microphone), so that the controls follow the fix within this time.
constexpr uint64_t kPipeWireRetryMs = 5000;
// Reads of the codec's description at the following updates (once a second) after a read in which no converter
// records: the driver sets a converter's stream tag when the capture is prepared, which PipeWire may do a moment after
// the engine's input has opened, and sends no event for it.
constexpr uint32_t kCodecSettleReads = 5;

struct ControlsRefresh {
    bool pw_ran;           // pw-dump has run for the present input
    uint64_t pw_last_ms;   // when it last ran, on the caller's steady clock
    uint32_t settle_left;  // codec reads left while no converter records
    uint64_t codec_reads;  // codec descriptions read since the engine started (a count for the checks)
    uint64_t pw_runs;      // pw-dump runs since the engine started
};

enum CodecRead : uint32_t {
    CODEC_KEEP = 0,    // the description read before holds
    CODEC_READ = 1,    // read it: an open, code 67, an event, another card or a change PipeWire reported
    CODEC_SETTLE = 2,  // read it again because no converter recorded at the last read
};

// The input closed or changed its mode: the next update reads everything again.
inline void controls_refresh_forget(ControlsRefresh* r) {
    r->pw_ran = false;
    r->settle_left = 0;
}

// Whether PipeWire's tools may run without the user's asking, from PipeWire's status entry: after a missing tool, a
// time-out or an error exit (shown in the status) only an open or code 67 runs them again, so that a tool that hangs
// does not hold the engine's main thread again and again.
inline bool controls_tools_fine(int32_t pw_status) {
    return pw_status == SRC_OK || pw_status == SRC_NOT_USED || pw_status == SRC_NOT_APPLIED ||
           pw_status == SRC_BAD_OUTPUT || pw_status == SRC_WRONG_SOURCE;
}

// Whether this update of PipeWire's shared input runs pw-dump. full: an open or code 67; events: the card's control
// events since the slow sources were last read; now_ms: the caller's steady clock.
inline bool controls_pw_due(const ControlsRefresh* r, bool full, uint32_t events, int32_t pw_status, uint64_t now_ms) {
    if (full || !r->pw_ran) return true;
    if (!controls_tools_fine(pw_status)) return false;
    if (events > 0) return true;
    const uint64_t period =
        pw_status == SRC_BAD_OUTPUT || pw_status == SRC_WRONG_SOURCE ? kPipeWireRetryMs : kPipeWireRecheckMs;
    return now_ms - r->pw_last_ms >= period;
}

// pw-dump has run (at an update, or to read back a setting).
inline void controls_pw_ran(ControlsRefresh* r, uint64_t now_ms) {
    r->pw_ran = true;
    r->pw_last_ms = now_ms;
    ++r->pw_runs;
}

// Whether this update reads the codec's description. card_changed: the card is not the one whose description was read
// last (or none was); pw_changed: pw-dump ran at this update and reported another source, route or usability.
inline CodecRead controls_codec_due(const ControlsRefresh* r, bool full, uint32_t events, bool card_changed,
                                    bool pw_changed) {
    if (full || events > 0 || card_changed || pw_changed) return CODEC_READ;
    return r->settle_left > 0 ? CODEC_SETTLE : CODEC_KEEP;
}

// The codec's description was read. why: the reason controls_codec_due gave; found: a description was read; records:
// a converter in it records. A read that finds no converter recording asks for the following updates' reads, at most
// kCodecSettleReads of them.
inline void controls_codec_read(ControlsRefresh* r, CodecRead why, bool found, bool records) {
    ++r->codec_reads;
    if (!found || records)
        r->settle_left = 0;
    else if (why != CODEC_SETTLE)
        r->settle_left = kCodecSettleReads;
    else if (r->settle_left > 0)
        --r->settle_left;
}
