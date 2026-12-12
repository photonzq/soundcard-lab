// PipeWire's state as its tool pw-dump prints it (JSON), read for the input's controls (interfaces.md, Section 28.2):
// the default audio source, its node and card, its device's input routes (the microphones), the route in use with
// its base volume and volume. Portable, so that the checks run anywhere from a saved dump.
#pragma once

#include <cstddef>

#include "input_controls.h"

struct PwRoute {
    char name[96];
    char description[96];
    int available;  // 0 no, 1 yes, 2 unknown
    int index;
    int device;     // the card profile device the route is for
    bool active;
};

struct PwInfo {
    int node_id;            // the default source's node (for pw-cli)
    char node_name[128];
    int card;               // api.alsa.pcm.card, -1 when not stated
    int device_id;          // the node's device object
    int profile_device;     // card.profile.device
    int channels;           // channels of the node's volume
    double base_volume;     // the active input route's volumeBase, NaN when not stated
    double route_volume;    // its channelVolumes[0], NaN when not stated
    bool soft_unity;        // all reported software volumes are 0 dB
    PwRoute routes[kMaxInputRoutes];
    int nroutes;
    int active;             // the index into routes of the route in use, -1 when none
    // The engine's capture stream is linked to a node that is not a source (for example an output's monitor):
    // pw_parse then returns false, with the node's name, class and description here.
    bool wrong_source;
    char linked_name[128];
    char linked_class[48];         // media.class, for example "Audio/Sink" (its monitor)
    char linked_description[128];  // node.description, for example "Built-in Audio Analog Stereo"
};

// With capture_pid, resolve the source linked to that process' capture stream. A zero PID reads the default
// source for offline inspection. On failure, problem says what the dump was missing.
bool pw_parse(const char* json, size_t len, PwInfo* out, char* problem, size_t pn, int capture_pid = 0);
