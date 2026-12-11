// The input's controls, in a mapping of their own for clients (notes/framework/interfaces.md, Section 28): the gains
// that act on the engine's input (a card's mixer controls on Linux, the endpoint's level on Windows), each with its
// kind (analog, digital or unknown), its steps and its value; the microphones (PipeWire's input routes) to choose from;
// the input's channel mapping; and, for every outside source the engine reads (PipeWire's tools, the codec's
// description, the card's mixer), its status in words for the user. Behind a sequence count (seqlock.h) like the
// device list (device_list.h). The mapping's name is in the state record (StateFields::input_controls_mapping).
//
// One writer, the engine's main thread (input_controls_platform.h); readers copy from offset 24 under the count.
#pragma once

#include <atomic>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <limits>

#include "seqlock.h"

constexpr char kInputControlsMagic[8] = {'S', 'C', 'M', 'I', 'N', 'C', '0', '1'};
constexpr uint32_t kInputControlsVersion = 1;
constexpr uint32_t kMaxInputControls = 16;
constexpr uint32_t kMaxInputRoutes = 8;
constexpr uint32_t kMaxControlSteps = 128;  // a control with more positions lists none (step_count 0)
constexpr uint32_t kInputControlSources = 3;  // the status entries: kSourcePipeWire, kSourceCodec, kSourceMixer

// What a control does to the signal (plan Section 37.9, decisions 1 and 8).
enum ControlKind : uint32_t {
    KIND_UNKNOWN = 0,  // left as found, shown, offered
    KIND_ANALOG = 1,   // ahead of the converter: real gain, offered
    KIND_DIGITAL = 2,  // scales the samples: kept at 0 dB
};

// Where a control lives.
enum ControlPlace : uint32_t {
    PLACE_CARD = 0,      // a simple element of an ALSA card's mixer
    PLACE_ENDPOINT = 1,  // Windows' endpoint level (IAudioEndpointVolume)
    PLACE_PIPEWIRE = 2,  // PipeWire's volume of the shared input, in dB of the card's gain (0 dB at the base volume)
};

// How the engine reaches the input's gains.
enum ControlsMode : uint32_t {
    CTL_MODE_NONE = 0,      // no input, or nothing to read
    CTL_MODE_CARD = 1,      // a card opened directly (exclusive): the engine writes the mixer
    CTL_MODE_PIPEWIRE = 2,  // PipeWire's shared input: the engine sets PipeWire's volume, the card's mixer is read
    CTL_MODE_ENDPOINT = 3,  // Windows: the endpoint's level
};

// The input's channel mapping: In 1 and In 2 taken from the stream's channels (plan Section 37.9, decision 10).
enum ChannelMap : uint32_t {
    CHMAP_LR = 0,  // In 1 left, In 2 right, as the device gives them
    CHMAP_LL = 1,  // left on both
    CHMAP_RR = 2,  // right on both
    CHMAP_RL = 3,  // swapped
    CHMAP_COUNT = 4,
};

// The status of an outside source the engine reads (feedback rule: name the tool, the failure and the fix).
enum SourceStatus : int32_t {
    SRC_NOT_USED = 0,    // not needed here (for example PipeWire's tools with a card opened directly)
    SRC_OK = 1,
    SRC_MISSING = 2,     // a tool not found on the PATH, or a file that is not there
    SRC_TIMEOUT = 3,     // a tool gave no answer in time and was stopped
    SRC_FAILED = 4,      // a tool ended with an error, or a file could not be read
    SRC_BAD_OUTPUT = 5,  // the output could not be read as expected
    SRC_NOT_APPLIED = 6, // a setting was sent but did not take (read back differs)
};

enum SourceIndex : uint32_t {
    kSourcePipeWire = 0,  // pw-dump and pw-cli
    kSourceCodec = 1,     // /proc/asound/card<n>/codec#<m>
    kSourceMixer = 2,     // the card's ALSA mixer
};

struct InputSourceStatus {
    int32_t code;        // SourceStatus
    uint32_t reserved;
    char tool[56];       // the tool or file, for example "pw-dump" or "/proc/asound/card0/codec#0"
    char message[448];   // a sentence or two for the user: what happened, what the program did instead, the fix
};
static_assert(sizeof(InputSourceStatus) == 512, "InputSourceStatus layout");

struct InputControlRecord {
    char name[64];        // the mixer element's name ("Mic Boost", "Capture"), or "Endpoint level"
    uint32_t kind;        // ControlKind
    uint32_t place;       // ControlPlace
    uint32_t writable;    // the engine can set it in the present mode
    uint32_t db_known;    // min_db, max_db and value_db are known
    int32_t step_count;   // positions listed in step_db (0: none listed; set by dB, the nearest position is taken)
    int32_t value_step;   // the position in use, an index into step_db (-1 when step_count is 0)
    int32_t node;         // the codec node it acts on (HD-Audio), -1 when unknown
    uint32_t set_by_engine;  // the engine put it at its step nearest 0 dB (a digital control)
    double min_db;
    double max_db;
    double value_db;      // the left channel's value
    char where[64];       // what the kind was read from, for example "pin 0x19, analog connection"
    uint32_t in_path;     // it acts on the microphone in use (its gain counts in the input's total)
    uint32_t reserved;
    double step_db[kMaxControlSteps];  // the dB of each position, lowest first
};
static_assert(sizeof(InputControlRecord) == 1216, "InputControlRecord layout");

struct InputRouteRecord {
    char name[96];         // PipeWire's route name, for example "analog-input-mic"
    char description[96];  // its description, for example "Microphone"
    uint32_t available;    // 0 no, 1 yes, 2 unknown (PipeWire's "available")
    uint32_t active;       // the route in use
    int32_t index;         // PipeWire's route index
    int32_t device;        // the route's card profile device
};
static_assert(sizeof(InputRouteRecord) == 208, "InputRouteRecord layout");

struct InputControlsHeader {
    char magic[8];
    uint32_t layout_version;
    uint32_t capacity;           // control records the mapping holds
    std::atomic<uint64_t> seq;   // sequence count over everything after it
    uint32_t count;              // control records in use (offset 24)
    uint32_t route_count;        // route records in use
    uint64_t updates;            // lists written so far
    uint32_t mode;               // ControlsMode
    uint32_t channel_map;        // ChannelMap in use
    double base_volume;          // PipeWire's route base volume (linear: the volume at which the card is at 0 dB), NaN unknown
    double route_volume;         // PipeWire's route volume in use (linear, the left channel), NaN unknown
};
static_assert(sizeof(InputControlsHeader) == 64, "InputControlsHeader layout");

constexpr size_t kInputStatusOffset = 64;
constexpr size_t kInputCardOffset = kInputStatusOffset + kInputControlSources * sizeof(InputSourceStatus);  // 1600
constexpr size_t kInputMicrophoneOffset = kInputCardOffset + 64;                                             // 1664
constexpr size_t kInputControlsOffset = 1792;
constexpr size_t kInputRoutesOffset = kInputControlsOffset + kMaxInputControls * sizeof(InputControlRecord);  // 21248
constexpr size_t kInputControlsEnd = kInputRoutesOffset + kMaxInputRoutes * sizeof(InputRouteRecord);         // 22912
static_assert(kInputMicrophoneOffset + 96 <= kInputControlsOffset, "the microphone text fits before the controls");

inline uint64_t input_controls_bytes() { return 24576; }
static_assert(kInputControlsEnd <= 24576, "the input controls fit their mapping");

inline InputSourceStatus* input_statuses(void* base) {
    return reinterpret_cast<InputSourceStatus*>(static_cast<char*>(base) + kInputStatusOffset);
}
inline char* input_card_text(void* base) { return static_cast<char*>(base) + kInputCardOffset; }        // 64 bytes
inline char* input_microphone_text(void* base) { return static_cast<char*>(base) + kInputMicrophoneOffset; }  // 96
inline InputControlRecord* input_control_records(void* base) {
    return reinterpret_cast<InputControlRecord*>(static_cast<char*>(base) + kInputControlsOffset);
}
inline InputRouteRecord* input_route_records(void* base) {
    return reinterpret_cast<InputRouteRecord*>(static_cast<char*>(base) + kInputRoutesOffset);
}

// Write the header of an empty list into a new, zero-filled mapping of input_controls_bytes().
inline void input_controls_init(void* base) {
    InputControlsHeader* h = static_cast<InputControlsHeader*>(base);
    h->layout_version = kInputControlsVersion;
    h->capacity = kMaxInputControls;
    h->base_volume = std::numeric_limits<double>::quiet_NaN();
    h->route_volume = std::numeric_limits<double>::quiet_NaN();
    std::memcpy(h->magic, kInputControlsMagic, sizeof(h->magic));
}
